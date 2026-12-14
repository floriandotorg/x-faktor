import asyncio
import math
import re
import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from xfaktor import config
from xfaktor.media import duration, run, volume
from xfaktor.models import Scene, Screenplay
from xfaktor.state import EpisodeState
from xfaktor.tui import ProductionUI

W, H = config.VIDEO_SIZE
VIDEO_OUT = ["-c:v", "libx264", "-preset", "medium", "-crf", "14", "-pix_fmt", "yuv420p", "-r", str(config.FPS)]
AUDIO_OUT = ["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]
FADE = 0.4
VOICE_DELAY = 0.3
LINE_GAP = 0.35
MIN_LINE_SECONDS = 2.0
AMBIENCE_TARGET_DB = -28.0
AMBIENCE_PEAK_DB = -6.0
MAX_AMBIENCE_GAIN_DB = 30.0
TALKINGHEAD_SLOTS = asyncio.Semaphore(config.LIPSYNC_CONCURRENCY)
DUCK = "sidechaincompress=threshold=0.02:ratio=6:attack=15:release=400"


async def has_audio(path: Path) -> bool:
    output = await run("ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", str(path))
    return bool(output.strip())


async def ffmpeg(*args: str) -> None:
    await run("ffmpeg", "-y", "-v", "error", *args)


def ambience_gain(measured: tuple[float, float] | None) -> float:
    if measured is None:
        return 0.0
    mean, peak = measured
    return max(min(AMBIENCE_TARGET_DB - mean, AMBIENCE_PEAK_DB - peak, MAX_AMBIENCE_GAIN_DB), 0.0)


async def clip_segment(clip: Path, seconds: float, ambience_volume: float, target: Path) -> None:
    video = (
        f"[0:v]scale={W}:{H}:flags=lanczos,setsar=1,fps={config.FPS},"
        f"tpad=stop_mode=clone:stop_duration=30,trim=duration={seconds},setpts=PTS-STARTPTS[v]"
    )
    audio_source = "[0:a]" if await has_audio(clip) else "anullsrc=r=48000:cl=stereo,"
    gain = ambience_gain(await volume(clip))
    audio = (
        f"{audio_source}aresample=48000,volume={gain:.1f}dB,apad,atrim=duration={seconds},"
        f"volume={ambience_volume},asetpts=PTS-STARTPTS[a]"
    )
    await ffmpeg("-i", str(clip), "-filter_complex", f"{video};{audio}", "-map", "[v]", "-map", "[a]", *VIDEO_OUT, *AUDIO_OUT, str(target))


ZOOM = 1.08


def ease(progress: float) -> float:
    progress = min(max(progress, 0.0), 1.0)
    return progress * progress * (3 - 2 * progress)


def ken_burns_box(variant: int, progress: float, width: int, height: int) -> tuple[float, float, float, float]:
    eased = ease(progress)
    if variant % 4 in (0, 1):
        zoom = 1 + (ZOOM - 1) * (eased if variant % 4 == 0 else 1 - eased)
        box_width, box_height = width / zoom, height / zoom
        x0 = (width - box_width) / 2
    else:
        box_width, box_height = width / ZOOM, height / ZOOM
        x0 = (width - box_width) * (eased if variant % 4 == 2 else 1 - eased)
    y0 = (height - box_height) / 2
    return x0, y0, x0 + box_width, y0 + box_height


def cover_16_9(image: Image.Image) -> Image.Image:
    width, height = image.size
    target_width = min(width, round(height * W / H))
    target_height = round(target_width * H / W)
    left, top = (width - target_width) // 2, (height - target_height) // 2
    return image.crop((left, top, left + target_width, top + target_height))


async def still_segment(image: Path, voice: Path, seconds: float, variant: int, target: Path) -> None:
    delay = int(VOICE_DELAY * 1000)
    audio = f"[1:a]aresample=48000,adelay={delay}:all=1,apad,atrim=duration={seconds}[a]"
    await ken_burns(
        image, seconds, variant, target,
        "-i", str(voice), "-filter_complex", audio, "-map", "0:v", "-map", "[a]", *AUDIO_OUT,
    )


async def still_clip(image: Path, seconds: float, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    await ken_burns(image, seconds, 0, target, "-an")


async def ken_burns(image: Path, seconds: float, variant: int, target: Path, *audio: str) -> None:
    frames = math.ceil(seconds * config.FPS)
    source = cover_16_9(Image.open(image).convert("RGB"))
    process = await asyncio.create_subprocess_exec(
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(config.FPS), "-i", "-",
        *audio, *VIDEO_OUT, "-t", str(seconds), str(target),
        stdin=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
    )
    for n in range(frames):
        box = ken_burns_box(variant, n / max(frames - 1, 1), *source.size)
        frame = await asyncio.to_thread(
            source.transform, (W, H), Image.Transform.EXTENT, box, Image.Resampling.BICUBIC
        )
        process.stdin.write(frame.tobytes())
        await process.stdin.drain()
    process.stdin.close()
    stderr = await process.stderr.read()
    if await process.wait() != 0:
        raise RuntimeError(f"ffmpeg fehlgeschlagen für {image.name}:\n{stderr.decode()[-3000:]}")


async def concat(parts: list[Path], target: Path) -> None:
    inputs = [arg for part in parts for arg in ("-i", str(part))]
    streams = "".join(f"[{n}:v][{n}:a]" for n in range(len(parts)))
    graph = f"{streams}concat=n={len(parts)}:v=1:a=1[v][a]"
    await ffmpeg(*inputs, "-filter_complex", graph, "-map", "[v]", "-map", "[a]", *VIDEO_OUT, *AUDIO_OUT, str(target))


def fades(seconds: float) -> tuple[str, str]:
    end = max(seconds - FADE, 0)
    return (
        f"fade=t=in:st=0:d={FADE},fade=t=out:st={end}:d={FADE}",
        f"afade=t=in:st=0:d={FADE},afade=t=out:st={end}:d={FADE}",
    )


async def narration_scene(clips: list[tuple[Path, int]], voice: Path, work: Path, target: Path) -> None:
    parts = []
    for n, (clip, seconds) in enumerate(clips):
        part = work / f"{target.stem}-clip{n}.mp4"
        await clip_segment(clip, seconds, 1.0, part)
        parts.append(part)
    raw = work / f"{target.stem}-raw.mp4"
    await concat(parts, raw)
    total = sum(seconds for _, seconds in clips)
    video_fade, audio_fade = fades(total)
    delay = int(VOICE_DELAY * 1000)
    graph = (
        f"[1:a]aresample=48000,adelay={delay}:all=1,apad,atrim=duration={total},asplit=2[voice][key];"
        f"[0:a]volume=0.35,atrim=duration={total}[ambience];"
        f"[ambience][key]{DUCK}[ducked];"
        f"[ducked][voice]amix=inputs=2:normalize=0,{audio_fade}[a];"
        f"[0:v]trim=duration={total},setpts=PTS-STARTPTS,{video_fade}[v]"
    )
    await ffmpeg("-i", str(raw), "-i", str(voice), "-filter_complex", graph, "-map", "[v]", "-map", "[a]", *VIDEO_OUT, *AUDIO_OUT, str(target))


async def talking_video(
    image: Path,
    voice: Path,
    seconds: float,
    cache: Path,
    ui: ProductionUI | None = None,
    worker_key: str = "",
) -> bool:
    failed = cache.with_suffix(".failed")
    if cache.exists() and cache.stat().st_size > 0:
        if ui is not None:
            ui.item_done("lipsync", worker_key)
        return True
    if failed.exists() or not shutil.which(config.TALKINGHEAD):
        if ui is not None:
            ui.item_done("lipsync", worker_key)
        return False
    cache.parent.mkdir(parents=True, exist_ok=True)
    padded = cache.with_suffix(".wav")
    partial = cache.with_name(f"{cache.stem}.partial{cache.suffix}")
    delay = int(VOICE_DELAY * 1000)
    await ffmpeg("-i", str(voice), "-af", f"adelay={delay}:all=1,apad=whole_dur={seconds}", "-ac", "1", "-ar", "44100", str(padded))
    worker_id = worker_key or f"lipsync:{cache.stem}"
    try:
        async with TALKINGHEAD_SLOTS:
            if ui is not None:
                ui.worker_start(worker_id, "lipsync", f"Lip-Sync {cache.stem}", f"{seconds:.1f}s · talkinghead", pool="lipsync")
            try:
                await run(config.TALKINGHEAD, str(image), str(padded), "-o", str(partial))
            finally:
                if ui is not None:
                    ui.worker_done(worker_id)
        partial.replace(cache)
    except RuntimeError as error:
        failed.write_text(str(error))
        message = "Lip-Sync nicht möglich, verwende Kamerafahrt"
        if ui is not None:
            ui.item_done("lipsync", worker_key)
            ui.log(message, kind="warn")
        else:
            print(message)
        return False
    finally:
        padded.unlink(missing_ok=True)
        partial.unlink(missing_ok=True)
    if ui is not None:
        ui.item_done("lipsync", worker_key)
    return True


def line_seconds(seconds: float) -> float:
    return max(seconds + VOICE_DELAY + LINE_GAP, MIN_LINE_SECONDS)


def lipsync_directory(state: EpisodeState) -> Path | None:
    return state.file("lipsync") if (state.get("brief") or {}).get("lipsync", config.LIPSYNC) else None


def dialogue_lines(state: EpisodeState, s: int, scene: Scene) -> list[tuple[Path, Path, float]]:
    return [
        (
            state.file(state.artifact(f"still:{s}:{line.speaker}")["path"]),
            state.file(state.artifact(f"line:{s}:{n}")["path"]),
            state.artifact(f"line:{s}:{n}")["duration"],
        )
        for n, line in enumerate(scene.lines)
    ]


async def lipsync_scene(
    state: EpisodeState,
    s: int,
    scene: Scene,
    ui: ProductionUI | None = None,
) -> list[Path | None]:
    lines = dialogue_lines(state, s, scene)
    directory = lipsync_directory(state)
    if directory is None:
        return [None] * len(lines)
    caches = [directory / f"scene-{s:02}-line{n}.mp4" for n in range(len(lines))]
    synced = await asyncio.gather(
        *(
            talking_video(
                still,
                voice,
                line_seconds(seconds),
                cache,
                ui=ui,
                worker_key=f"lipsync:{s}:{n}",
            )
            for n, ((still, voice, seconds), cache) in enumerate(zip(lines, caches))
        )
    )
    return [cache if ok else None for cache, ok in zip(caches, synced)]


async def talking_segment(video: Path, voice: Path, seconds: float, target: Path) -> None:
    delay = int(VOICE_DELAY * 1000)
    graph = (
        f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps={config.FPS},"
        f"tpad=stop_mode=clone:stop_duration=5,trim=duration={seconds},setpts=PTS-STARTPTS[v];"
        f"[1:a]aresample=48000,adelay={delay}:all=1,apad,atrim=duration={seconds}[a]"
    )
    await ffmpeg("-i", str(video), "-i", str(voice), "-filter_complex", graph, "-map", "[v]", "-map", "[a]", *VIDEO_OUT, *AUDIO_OUT, str(target))


async def dialogue_scene(
    intro: Path, lines: list[tuple[Path, Path, float]], talking: list[Path | None], work: Path, target: Path
) -> None:
    intro_part = work / f"{target.stem}-intro.mp4"
    await clip_segment(intro, config.INTRO_SCREEN_SECONDS, 0.8, intro_part)
    parts = [intro_part]
    for n, ((still, voice, seconds), video) in enumerate(zip(lines, talking)):
        part = work / f"{target.stem}-line{n}.mp4"
        if video:
            await talking_segment(video, voice, line_seconds(seconds), part)
        else:
            await still_segment(still, voice, line_seconds(seconds), n, part)
        parts.append(part)
    raw = work / f"{target.stem}-raw.mp4"
    await concat(parts, raw)
    total = await duration(raw)
    bed_seconds = total - config.INTRO_SCREEN_SECONDS
    video_fade, audio_fade = fades(total)
    bed_source = "[1:a]" if await has_audio(intro) else "anullsrc=r=48000:cl=stereo,"
    graph = (
        f"{bed_source}aresample=48000,volume=0.2,atrim=duration={bed_seconds},"
        f"adelay={config.INTRO_SCREEN_SECONDS * 1000}:all=1,apad,atrim=duration={total}[bed];"
        f"[0:a]asplit=2[main][key];[bed][key]{DUCK}[ducked];"
        f"[main][ducked]amix=inputs=2:normalize=0,{audio_fade}[a];[0:v]{video_fade}[v]"
    )
    await ffmpeg("-i", str(raw), "-stream_loop", "-1", "-i", str(intro), "-filter_complex", graph, "-map", "[v]", "-map", "[a]", *VIDEO_OUT, *AUDIO_OUT, str(target))


async def ending_segment(is_true: bool, target: Path) -> None:
    video, audio = config.ENDINGS[is_true]
    seconds = await duration(audio)
    graph = (
        f"[0:v]scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={config.FPS}[v];"
        f"[1:a]aresample=48000[a]"
    )
    await ffmpeg("-stream_loop", "-1", "-i", str(video), "-i", str(audio), "-filter_complex", graph, "-map", "[v]", "-map", "[a]", "-t", str(seconds), *VIDEO_OUT, *AUDIO_OUT, str(target))


def text_overlay(text: str, target: Path) -> None:
    image = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype(str(config.TITLE_FONT), 64) if config.TITLE_FONT.exists() else ImageFont.load_default(64)
    left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
    position = ((W - (right - left)) / 2, H - 140 - (bottom - top))
    draw.text((position[0] + 3, position[1] + 3), text, font=font, fill=(0, 0, 0, 160))
    draw.text(position, text, font=font, fill=(255, 255, 255, 255))
    image.save(target)


async def final_mix(parts: list[Path], overlays: list[tuple[Path, float, float]], target: Path) -> None:
    total = sum([await duration(part) for part in parts])
    inputs = [arg for part in parts for arg in ("-i", str(part))]
    music = len(parts)
    inputs += ["-stream_loop", "-1", "-i", str(config.BACKGROUND_MUSIC)]
    for overlay, _, end in overlays:
        inputs += ["-loop", "1", "-t", str(end + 0.5), "-i", str(overlay)]
    streams = "".join(f"[{n}:v][{n}:a]" for n in range(len(parts)))
    graph = [
        f"{streams}concat=n={len(parts)}:v=1:a=1[cv][ca]",
        "[ca]asplit=2[speech][key]",
        f"[{music}:a]aresample=48000,volume=0.3,atrim=duration={total},afade=t=out:st={max(total - 3, 0)}:d=3[music]",
        f"[music][key]sidechaincompress=threshold=0.03:ratio=4:attack=30:release=600[ducked]",
        "[speech][ducked]amix=inputs=2:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[a]",
        "[cv]noise=alls=6:allf=t+u,vignette=PI/6[g0]",
    ]
    for n, (_, start, end) in enumerate(overlays):
        index = music + 1 + n
        graph.append(
            f"[{index}:v]format=rgba,fade=t=in:st={start}:d=1:alpha=1,fade=t=out:st={end - 1}:d=1:alpha=1[t{n}]"
        )
        graph.append(f"[g{n}][t{n}]overlay=0:0:enable='between(t,{start},{end})'[g{n + 1}]")
    video = f"[g{len(overlays)}]"
    await ffmpeg(
        *inputs,
        "-filter_complex", ";".join(graph),
        "-map", video, "-map", "[a]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(config.FPS),
        *AUDIO_OUT, "-movflags", "+faststart", "-t", str(total),
        str(target),
    )


def file_name(title: str) -> str:
    return re.sub(r"[^\w\- ]", "", title).strip().replace(" ", "-").lower() or "episode"


async def render_episode(state: EpisodeState, ui: ProductionUI | None = None) -> Path:
    screenplay = Screenplay.model_validate(state.get("screenplay"))
    plan = {int(s): durations for s, durations in state.get("shot_plan").items()}
    direction = state.get("direction")
    work = state.file("render")
    work.mkdir(exist_ok=True)
    slots = asyncio.Semaphore(3)
    if lipsync_directory(state) and not shutil.which(config.TALKINGHEAD):
        hint = "Hinweis: talkinghead ist nicht installiert, Dialoge bekommen nur Kamerafahrten (siehe README)"
        if ui is not None:
            ui.log(hint, kind="warn")
        else:
            print(hint)

    async def scene(s: int) -> Path:
        target = work / f"scene-{s:02}.mp4"
        item = screenplay.scenes[s]
        talking = await lipsync_scene(state, s, item, ui=ui) if item.kind == "dialogue" else []
        async with slots:
            kind_label = "Erzählung" if item.kind == "narration" else "Dialog"
            worker_id = f"render:scene:{s}"
            if ui is not None:
                ui.worker_start(worker_id, "render", f"Szene {s + 1}/{len(screenplay.scenes)}", f"{kind_label} · ffmpeg", pool="render")
            try:
                if item.kind == "narration":
                    clips = [(state.file(state.artifact(f"video:{s}:{k}")["path"]), seconds) for k, seconds in enumerate(plan[s])]
                    await narration_scene(clips, state.file(state.artifact(f"line:{s}:0")["path"]), work, target)
                else:
                    intro = state.file(state.artifact(f"video:{s}:0")["path"])
                    await dialogue_scene(intro, dialogue_lines(state, s, item), talking, work, target)
            finally:
                if ui is not None:
                    ui.worker_done(worker_id)
        if ui is not None:
            ui.scene_rendered(s)
            ui.log(f"Szene {s + 1}/{len(screenplay.scenes)} gerendert", kind="done")
        else:
            print(f"Szene {s + 1}/{len(screenplay.scenes)} gerendert")
        return target

    if len(direction["scenes"]) != len(screenplay.scenes):
        raise RuntimeError("Regieplan passt nicht zum Drehbuch")
    ending = work / "ending.mp4"
    scenes, _ = await asyncio.gather(
        asyncio.gather(*(scene(n) for n in range(len(screenplay.scenes)))),
        ending_segment(screenplay.is_true, ending),
    )
    overlays = []
    for n, (text, start, end) in enumerate([(screenplay.title, config.TITLE_START, config.TITLE_END), *config.CREDITS]):
        overlay = work / f"overlay-{n}.png"
        text_overlay(text, overlay)
        overlays.append((overlay, start, end))
    target = state.file(f"{file_name(screenplay.title)}.mp4")
    if ui is not None:
        ui.substep("render", "final_mix", "1080p-Endmischung")
        ui.worker_start("render:mix", "render", "1080p-Endmischung", "Musik-Ducking, Filmkorn & -16 LUFS", pool="render")
    try:
        await final_mix([*scenes, ending], overlays, target)
    finally:
        if ui is not None:
            ui.worker_done("render:mix")
    if ui is not None:
        ui.mark_final_mix_done()
        ui.log("Fertige Folge gespeichert", kind="milestone")
    else:
        print(f"Fertig: {target}")
    return target
