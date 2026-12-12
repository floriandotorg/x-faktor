import asyncio
import math
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from xfaktor import config
from xfaktor.media import duration, run
from xfaktor.models import Screenplay
from xfaktor.state import EpisodeState

W, H = config.VIDEO_SIZE
VIDEO_OUT = ["-c:v", "libx264", "-preset", "medium", "-crf", "14", "-pix_fmt", "yuv420p", "-r", str(config.FPS)]
AUDIO_OUT = ["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]
FADE = 0.4
VOICE_DELAY = 0.3
LINE_GAP = 0.35
DUCK = "sidechaincompress=threshold=0.02:ratio=6:attack=15:release=400"


async def has_audio(path: Path) -> bool:
    output = await run("ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", str(path))
    return bool(output.strip())


async def ffmpeg(*args: str) -> None:
    await run("ffmpeg", "-y", "-v", "error", *args)


async def clip_segment(clip: Path, seconds: float, ambience_volume: float, target: Path) -> None:
    video = (
        f"[0:v]scale={W}:{H}:flags=lanczos,setsar=1,fps={config.FPS},"
        f"tpad=stop_mode=clone:stop_duration=30,trim=duration={seconds},setpts=PTS-STARTPTS[v]"
    )
    audio_source = "[0:a]" if await has_audio(clip) else "anullsrc=r=48000:cl=stereo,"
    audio = f"{audio_source}aresample=48000,apad,atrim=duration={seconds},volume={ambience_volume},asetpts=PTS-STARTPTS[a]"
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
    frames = math.ceil(seconds * config.FPS)
    source = cover_16_9(Image.open(image).convert("RGB"))
    delay = int(VOICE_DELAY * 1000)
    audio = f"[1:a]aresample=48000,adelay={delay}:all=1,apad,atrim=duration={seconds}[a]"
    process = await asyncio.create_subprocess_exec(
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(config.FPS), "-i", "-",
        "-i", str(voice),
        "-filter_complex", audio, "-map", "0:v", "-map", "[a]",
        *VIDEO_OUT, *AUDIO_OUT, "-t", str(seconds), str(target),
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


async def dialogue_scene(intro: Path, lines: list[tuple[Path, Path, float]], work: Path, target: Path) -> None:
    intro_part = work / f"{target.stem}-intro.mp4"
    await clip_segment(intro, config.INTRO_SHOT_SECONDS, 0.8, intro_part)
    parts = [intro_part]
    for n, (still, voice, seconds) in enumerate(lines):
        part = work / f"{target.stem}-line{n}.mp4"
        await still_segment(still, voice, seconds + VOICE_DELAY + LINE_GAP, n, part)
        parts.append(part)
    raw = work / f"{target.stem}-raw.mp4"
    await concat(parts, raw)
    total = await duration(raw)
    bed_seconds = total - config.INTRO_SHOT_SECONDS
    video_fade, audio_fade = fades(total)
    bed_source = "[1:a]" if await has_audio(intro) else "anullsrc=r=48000:cl=stereo,"
    graph = (
        f"{bed_source}aresample=48000,volume=0.2,atrim=duration={bed_seconds},"
        f"adelay={config.INTRO_SHOT_SECONDS * 1000}:all=1,apad,atrim=duration={total}[bed];"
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


async def render_episode(state: EpisodeState) -> Path:
    screenplay = Screenplay.model_validate(state.get("screenplay"))
    plan = {int(s): durations for s, durations in state.get("shot_plan").items()}
    direction = state.get("direction")
    work = state.file("render")
    work.mkdir(exist_ok=True)
    slots = asyncio.Semaphore(3)

    async def scene(s: int) -> Path:
        target = work / f"scene-{s:02}.mp4"
        item = screenplay.scenes[s]
        async with slots:
            if item.kind == "narration":
                clips = [(state.file(state.artifact(f"video:{s}:{k}")["path"]), seconds) for k, seconds in enumerate(plan[s])]
                await narration_scene(clips, state.file(state.artifact(f"line:{s}:0")["path"]), work, target)
            else:
                lines = [
                    (
                        state.file(state.artifact(f"still:{s}:{line.speaker}")["path"]),
                        state.file(state.artifact(f"line:{s}:{n}")["path"]),
                        state.artifact(f"line:{s}:{n}")["duration"],
                    )
                    for n, line in enumerate(item.lines)
                ]
                await dialogue_scene(state.file(state.artifact(f"video:{s}:0")["path"]), lines, work, target)
        print(f"Szene {s + 1}/{len(screenplay.scenes)} gerendert")
        return target

    if len(direction["scenes"]) != len(screenplay.scenes):
        raise RuntimeError("Regieplan passt nicht zum Drehbuch")
    scenes = await asyncio.gather(*(scene(s) for s in range(len(screenplay.scenes))))
    ending = work / "ending.mp4"
    await ending_segment(screenplay.is_true, ending)
    overlays = []
    for n, (text, start, end) in enumerate([(screenplay.title, config.TITLE_START, config.TITLE_END), *config.CREDITS]):
        overlay = work / f"overlay-{n}.png"
        text_overlay(text, overlay)
        overlays.append((overlay, start, end))
    target = state.file(f"{file_name(screenplay.title)}.mp4")
    await final_mix([*scenes, ending], overlays, target)
    print(f"Fertig: {target}")
    return target
