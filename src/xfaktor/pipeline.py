import asyncio
import json
import random
import re
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from xfaktor import config, prompts
from xfaktor.claude import Claude, RefusalError
from xfaktor.elevenlabs import ElevenLabs
from xfaktor.ingredients import draw
from xfaktor.media import claude_image, duration
from xfaktor.models import Direction, ImageCheck, Location, Pitch, Pitches, PitchVerdict, Scene, Screenplay
from xfaktor.openrouter import OpenRouter
from xfaktor.planning import estimate_video_seconds, fit_shots, shot_count_range, shot_durations, usd_to_eur
from xfaktor.retry import retry
from xfaktor.state import EpisodeState

STAGES = ["write", "voices", "record", "direct", "design", "frames", "film", "render"]


MAX_AUDIO_TAGS_PER_LINE = 4
AUDIO_TAG = re.compile(r"\[([^\]]+)\]")


def audio_tags(text: str) -> list[str]:
    return [tag.strip() for tag in AUDIO_TAG.findall(text)]


def audio_tag_problems(location: str, text: str) -> list[str]:
    tags = audio_tags(text)
    problems = [f"{location}: audio tag [{tag}] must be written in English" for tag in tags if not tag.isascii()]
    if len(tags) > MAX_AUDIO_TAGS_PER_LINE:
        problems.append(f"{location}: too many audio tags ({len(tags)}), use at most {MAX_AUDIO_TAGS_PER_LINE}")
    return problems


def validate_screenplay(screenplay: Screenplay) -> list[str]:
    problems = []
    character_ids = {c.id for c in screenplay.characters}
    location_ids = {l.id for l in screenplay.locations}
    for s, scene in enumerate(screenplay.scenes):
        if scene.location not in location_ids:
            problems.append(f"Scene {s}: unknown location '{scene.location}'")
        problems += [f"Scene {s}: unknown character '{c}'" for c in scene.characters if c not in character_ids]
        problems += [f"Scene {s}: unknown speaker '{l.speaker}'" for l in scene.lines if l.speaker not in character_ids]
        for n, line in enumerate(scene.lines):
            problems += audio_tag_problems(f"Scene {s} line {n}", line.text)
        if scene.kind == "narration" and len(scene.lines) != 1:
            problems.append(f"Scene {s}: narration needs exactly one line")
        if scene.kind == "dialogue" and len(scene.lines) < 2:
            problems.append(f"Scene {s}: dialogue needs at least two lines")
    return problems


def validate_direction(direction: Direction, screenplay: Screenplay, narration_audio: dict[int, float]) -> list[str]:
    if len(direction.scenes) != len(screenplay.scenes):
        return [f"Expected {len(screenplay.scenes)} scenes, got {len(direction.scenes)}"]
    problems = []
    for s, (scene, planned) in enumerate(zip(screenplay.scenes, direction.scenes)):
        if scene.kind == "narration":
            fewest, _ = shot_count_range(narration_audio[s])
            if len(planned.shots) < fewest:
                problems.append(f"Scene {s}: needs at least {fewest} shots, got {len(planned.shots)}")
        elif not planned.shots:
            problems.append(f"Scene {s}: dialogue needs an intro shot")
        speakers = {l.speaker for l in scene.lines} if scene.kind == "dialogue" else set()
        if {still.speaker for still in planned.stills} != speakers:
            problems.append(f"Scene {s}: stills must cover exactly the speakers {sorted(speakers)}")
        for k, shot in enumerate(planned.shots):
            problems += [
                f"Scene {s} shot {k}: '{c}' is not present in the scene"
                for c in shot.visible_characters
                if c not in scene.characters
            ]
    return problems


def normalize_direction(
    direction: Direction, screenplay: Screenplay, narration_audio: dict[int, float], intro_seconds: int
) -> tuple[Direction, dict[int, list[int]]]:
    scenes = []
    plan = {}
    for s, (scene, planned) in enumerate(zip(screenplay.scenes, direction.scenes)):
        if scene.kind == "narration":
            plan[s] = fit_shots(narration_audio[s], len(planned.shots))
        else:
            plan[s] = [intro_seconds]
        scenes.append(planned.model_copy(update={"shots": planned.shots[: len(plan[s])]}))
    return Direction(scenes=scenes), plan


async def gather_all(tasks: list[Awaitable[None]], label: str) -> None:
    results = await asyncio.gather(*tasks, return_exceptions=True)
    errors = [r for r in results if isinstance(r, BaseException)]
    for error in errors:
        print(f"FEHLER ({label}): {error}")
    if errors:
        raise RuntimeError(f"{len(errors)} Fehler in Stufe '{label}'")


class Pipeline:
    def __init__(self, state: EpisodeState) -> None:
        self.state = state
        self.claude = Claude()
        self.openrouter = OpenRouter()
        self.elevenlabs = ElevenLabs()
        self.image_slots = asyncio.Semaphore(4)
        self.video_slots = asyncio.Semaphore(8)
        self.voice_slots = asyncio.Semaphore(4)

    async def close(self) -> None:
        await self.openrouter.close()
        await self.elevenlabs.close()

    @property
    def screenplay(self) -> Screenplay:
        return Screenplay.model_validate(self.state.get("screenplay"))

    @property
    def direction(self) -> Direction:
        return Direction.model_validate(self.state.get("direction"))

    async def run(self, stop_after: str) -> None:
        steps: dict[str, Callable[[], Awaitable[None]]] = {
            "write": self.write,
            "voices": self.voices,
            "record": self.record,
            "direct": self.direct,
            "design": self.design,
            "frames": self.frames,
            "film": self.film,
            "render": self.render,
        }
        for stage in STAGES:
            print(f"\n== {stage} ==")
            await steps[stage]()
            print(f"Kosten bisher: {self.state.total_usd:.2f} $ ({usd_to_eur(self.state.total_usd, config.USD_PER_EUR):.2f} €)")
            if stage == stop_after:
                print("Angehalten. Weiter mit: uv run xfaktor")
                return

    async def say(self, model: str, effort: str, system: str, content: str, tools: list[dict] | None = None):
        return await retry(
            lambda: self.claude.text(model, effort, system, content, tools),
            f"Claude {model}",
            fatal=(RefusalError,),
        )

    async def ask(self, model: str, effort: str, system: str, content, output, max_tokens: int = 64000):
        return await retry(
            lambda: self.claude.structured(model, effort, system, content, output, max_tokens),
            f"Claude {model}",
            fatal=(RefusalError,),
        )

    async def render(self) -> None:
        from xfaktor.render import render_episode

        output = await render_episode(self.state)
        self.state.set("output", str(output.relative_to(self.state.directory)))

    async def checkpoint(self, key: str, label: str, produce: Callable[[], Awaitable[tuple[Any, float]]]) -> Any:
        if (saved := self.state.get(key)) is not None:
            return saved
        print(f"{label} ...")
        value, cost = await produce()
        stored = value.model_dump() if isinstance(value, BaseModel) else value
        self.state.add_cost("write", key, cost)
        self.state.set(key, stored)
        return stored

    async def write(self) -> None:
        if self.state.get("screenplay"):
            return
        brief = self.state.get("brief") or {}
        rng = random.Random()
        if self.state.get("is_true") is None:
            self.state.set("is_true", rng.random() < 0.5)
        is_true = self.state.get("is_true")
        if self.state.get("ingredients") is None:
            self.state.set("ingredients", draw(config.PITCH_COUNT, rng))
        previous = previous_loglines()

        research = ""
        if brief.get("research") and is_true:
            research = await self.checkpoint(
                "research",
                "Recherche echter Fälle",
                lambda: self.say(
                    config.RESEARCH_MODEL, "medium", prompts.RESEARCH_SYSTEM,
                    prompts.research_request(config.PITCH_COUNT, previous), tools=[config.WEB_SEARCH_TOOL],
                ),
            )

        pitches = Pitches.model_validate(
            await self.checkpoint(
                "pitches",
                f"{config.PITCH_COUNT} Pitches",
                lambda: self.ask(
                    config.WRITER_MODEL, "high", prompts.WRITERS_ROOM,
                    prompts.pitch_request(
                        config.PITCH_COUNT, self.state.get("ingredients"), brief.get("theme", ""), is_true, research, previous
                    ),
                    Pitches,
                ),
            )
        )
        listing = pitches_markdown(pitches)
        verdict = PitchVerdict.model_validate(
            await self.checkpoint(
                "verdict",
                "Auswahl",
                lambda: self.ask(config.CRITIC_MODEL, "high", prompts.CRITIC_SYSTEM, prompts.verdict_request(listing), PitchVerdict),
            )
        )
        chosen = pitches.pitches[min(max(verdict.chosen, 0), len(pitches.pitches) - 1)]
        self.state.file("autorenraum.md").write_text(writers_room_markdown(pitches, verdict, is_true))
        print(f"Gewählt: „{chosen.title}“: {chosen.logline}")

        draft = await self.checkpoint(
            "draft",
            "Erster Entwurf",
            lambda: self.say(
                config.WRITER_MODEL, "high", prompts.WRITERS_ROOM,
                prompts.draft_request(pitch_markdown(chosen), verdict.improvements, is_true),
            ),
        )
        notes = await self.checkpoint(
            "notes",
            "Script Doctor",
            lambda: self.say(config.CRITIC_MODEL, "high", prompts.DOCTOR_SYSTEM, f"Give your notes on this screenplay:\n\n{draft}"),
        )
        script = await self.checkpoint(
            "script",
            "Überarbeitung",
            lambda: self.say(config.WRITER_MODEL, "high", prompts.WRITERS_ROOM, prompts.revise_request(draft, notes)),
        )
        with self.state.file("autorenraum.md").open("a") as file:
            file.write(f"\n## Erster Entwurf\n\n{draft}\n\n## Notizen des Script Doctors\n\n{notes}\n")

        request = prompts.convert_request(script)
        for attempt in range(3):
            screenplay, cost = await self.ask(config.CONVERTER_MODEL, "medium", prompts.CONVERTER_SYSTEM, request, Screenplay)
            self.state.add_cost("write", f"convert:{attempt}", cost)
            problems = validate_screenplay(screenplay)
            if not problems:
                break
            print("Umwandlung hat Fehler, neuer Versuch:", *problems, sep="\n- ")
            request += "\n\nA previous conversion had these problems, fix them:\n" + "\n".join(problems)
        else:
            raise RuntimeError("Drehbuch ließ sich auch nach drei Versuchen nicht sauber umwandeln")
        screenplay = screenplay.model_copy(update={"is_true": is_true})
        self.state.set("screenplay", screenplay.model_dump())
        self.state.file("drehbuch.md").write_text(screenplay_markdown(screenplay))
        print(f"„{screenplay.title}“: {screenplay.logline}")

    async def voices(self) -> None:
        screenplay = self.screenplay
        speaking = {l.speaker for scene in screenplay.scenes for l in scene.lines}

        async def design(character_id: str) -> None:
            key = f"voice:{character_id}"
            if self.state.artifact(key):
                return
            character = next(c for c in screenplay.characters if c.id == character_id)
            spoken = " ".join(l.text for scene in screenplay.scenes for l in scene.lines if l.speaker == character_id)
            sample = re.sub(r"\s+", " ", AUDIO_TAG.sub("", spoken)).strip()
            voice_id = await retry(
                lambda: self.elevenlabs.design_voice(
                    name=f"xfaktor {self.state.directory.name} {character.name}",
                    description=f"{character.voice} Native {config.LANGUAGE} speaker without accent.",
                    sample_text=sample,
                    labels={"project": "xfaktor", "episode": self.state.directory.name},
                ),
                f"Stimme {character.name}",
            )
            self.state.set_artifact(key, {"voice_id": voice_id})
            print(f"Stimme für {character.name} angelegt")

        await gather_all([design(c) for c in sorted(speaking)], "voices")

    async def record(self) -> None:
        screenplay = self.screenplay

        async def speak(s: int, n: int) -> None:
            key = f"line:{s}:{n}"
            if self.state.artifact(key):
                return
            lines = screenplay.scenes[s].lines
            line = lines[n]
            relative = f"audio/line-{s:02}-{n:02}.mp3"
            async with self.voice_slots:
                cost = await retry(
                    lambda: self.elevenlabs.speak(
                        self.state.artifact(f"voice:{line.speaker}")["voice_id"],
                        line.text,
                        lines[n - 1].text if n > 0 else "",
                        lines[n + 1].text if n + 1 < len(lines) else "",
                        self.state.file(relative),
                    ),
                    f"Zeile {s}:{n}",
                )
            self.state.add_cost("record", key, cost)
            self.state.set_artifact(key, {"path": relative, "duration": await duration(self.state.file(relative))})

        await gather_all(
            [speak(s, n) for s, scene in enumerate(screenplay.scenes) for n in range(len(scene.lines))], "record"
        )
        seconds = sum(a["duration"] for k, a in self.state.data["artifacts"].items() if k.startswith("line:"))
        print(f"Gesprochene Zeit: {seconds / 60:.1f} min")

    def narration_audio(self) -> dict[int, float]:
        return {
            s: self.state.artifact(f"line:{s}:0")["duration"]
            for s, scene in enumerate(self.screenplay.scenes)
            if scene.kind == "narration"
        }

    def shot_plan(self) -> dict[int, list[int]]:
        return {int(s): durations for s, durations in self.state.get("shot_plan").items()}

    async def direct(self) -> None:
        if self.state.get("direction"):
            return
        screenplay = self.screenplay
        audio = self.narration_audio()
        suggested = {s: len(shot_durations(seconds)) for s, seconds in audio.items()}
        request = prompts.director_request(screenplay, suggested)
        for attempt in range(3):
            direction, cost = await self.ask(config.DIRECTOR_MODEL, "medium", prompts.DIRECTOR_SYSTEM, request, Direction)
            self.state.add_cost("direct", f"direction:{attempt}", cost)
            problems = validate_direction(direction, screenplay, audio)
            if not problems:
                break
            print("Regieplan hat Fehler, neuer Versuch:", *problems, sep="\n- ")
            request += "\n\nA previous attempt had these problems, avoid them:\n" + "\n".join(problems)
        else:
            raise RuntimeError("Regieplan ist auch nach drei Versuchen fehlerhaft")
        direction, plan = normalize_direction(direction, screenplay, audio, config.INTRO_SHOT_SECONDS)
        self.state.set("shot_plan", {str(s): d for s, d in plan.items()})
        self.state.set("direction", direction.model_dump())

    async def design(self) -> None:
        screenplay = self.screenplay
        tasks = [
            self.image(f"sheet:{c.id}", f"images/sheet-{c.id}.jpg", prompts.sheet_prompt(c), [], "1K", [])
            for c in screenplay.characters
        ]
        tasks += [
            self.image(f"plate:{l.id}", f"images/plate-{l.id}.jpg", prompts.plate_prompt(l), [], "1K", [])
            for l in screenplay.locations
        ]
        await gather_all(tasks, "design")

    async def frames(self) -> None:
        screenplay = self.screenplay
        direction = self.direction
        tasks = []
        for s, (scene, planned) in enumerate(zip(screenplay.scenes, direction.scenes)):
            location = next(l for l in screenplay.locations if l.id == scene.location)
            for k, shot in enumerate(planned.shots):
                ids = shot.visible_characters[: config.MAX_CHARACTERS_PER_IMAGE]
                tasks.append(self.scene_image(f"keyframe:{s}:{k}", f"images/keyframe-{s:02}-{k:02}.jpg", shot.keyframe, scene, location, ids, "1K"))
            for still in planned.stills:
                others = [c for c in scene.characters if c != still.speaker]
                ids = ([still.speaker] + others)[: config.MAX_CHARACTERS_PER_IMAGE]
                tasks.append(self.scene_image(f"still:{s}:{still.speaker}", f"images/still-{s:02}-{still.speaker}.jpg", still.framing, scene, location, ids, "2K"))
        await gather_all(tasks, "frames")

    async def scene_image(
        self, key: str, relative: str, description: str, scene: Scene, location: Location, character_ids: list[str], resolution: str
    ) -> None:
        characters = [c for c in self.screenplay.characters if c.id in character_ids]
        prompt = prompts.frame_prompt(description, scene, location, characters, config.STYLE)
        references = [self.state.file(self.state.artifact(f"plate:{location.id}")["path"])]
        sheets = [self.state.file(self.state.artifact(f"sheet:{c.id}")["path"]) for c in characters]
        await self.image(key, relative, prompt, references + sheets, resolution, sheets)

    async def image(
        self, key: str, relative: str, prompt: str, references: list[Path], resolution: str, check_against: list[Path]
    ) -> None:
        if self.state.artifact(key):
            return
        target = self.state.file(relative)
        issue = ""
        attempts = 0
        for attempts in range(1, config.MAX_IMAGE_ATTEMPTS + 1):
            attempt_prompt = f"{prompt} Correction: {issue}" if issue else prompt
            async with self.image_slots:
                cost = await retry(
                    lambda: self.openrouter.image(attempt_prompt, references, resolution, target), f"Bild {key}"
                )
            self.state.add_cost("images", f"{key}:{attempts}", cost)
            if not check_against:
                break
            check = await self.check(target, attempt_prompt, check_against, key)
            if check.ok:
                issue = ""
                break
            issue = check.issue
            print(f"Bildprüfung {key} Versuch {attempts}: {issue}")
        if issue:
            print(f"WARNUNG: {key} nach {attempts} Versuchen nicht einwandfrei, wird trotzdem verwendet")
        self.state.set_artifact(key, {"path": relative, "attempts": attempts, "issue": issue})
        print(f"Bild fertig: {key}")

    async def check(self, candidate: Path, prompt: str, sheets: list[Path], key: str) -> ImageCheck:
        content: list[dict] = []
        for sheet in sheets:
            content += [{"type": "text", "text": "Character reference sheet:"}, claude_image(sheet)]
        content += [
            {"type": "text", "text": "Candidate frame:"},
            claude_image(candidate),
            {"type": "text", "text": f"Prompt of the candidate:\n{prompt}"},
        ]
        result, cost = await self.ask(
            config.CHECKER_MODEL, "low", prompts.CHECKER_SYSTEM, content, ImageCheck, max_tokens=4000
        )
        self.state.add_cost("check", key, cost)
        return result

    def projected_usd(self) -> float:
        plan = self.shot_plan()
        missing = sum(
            seconds
            for s, durations in plan.items()
            for k, seconds in enumerate(durations)
            if not (self.state.artifact(f"video:{s}:{k}") or {}).get("path")
        )
        return self.state.total_usd + missing * config.VIDEO_USD_PER_SECOND

    async def film(self) -> None:
        print(f"Hochrechnung inklusive Videos: {usd_to_eur(self.projected_usd(), config.USD_PER_EUR):.2f} €")
        direction = self.direction
        plan = self.shot_plan()

        async def shoot(s: int, k: int) -> None:
            await retry(lambda: shoot_once(s, k), f"Video {s}:{k}", base_delay=20)

        async def shoot_once(s: int, k: int) -> None:
            key = f"video:{s}:{k}"
            artifact = self.state.artifact(key) or {}
            if artifact.get("path"):
                return
            relative = f"video/shot-{s:02}-{k:02}.mp4"
            shot = direction.scenes[s].shots[k]
            if "job_id" not in artifact:
                prompt = f"{shot.motion} {config.STYLE} {config.AMBIENCE_RULES} Ambience: {shot.ambience}."
                keyframe = self.state.file(self.state.artifact(f"keyframe:{s}:{k}")["path"])
                async with self.video_slots:
                    artifact = {"job_id": await self.openrouter.submit_video(prompt, keyframe, plan[s][k])}
                self.state.set_artifact(key, artifact)
                print(f"Video gestartet: Szene {s} Shot {k} ({plan[s][k]} s)")
            try:
                cost = await self.openrouter.wait_for_video(artifact["job_id"], self.state.file(relative))
            except RuntimeError:
                self.state.forget(key)
                raise
            self.state.add_cost("film", key, cost)
            self.state.set_artifact(key, {**artifact, "path": relative})
            print(f"Video fertig: Szene {s} Shot {k}")

        await gather_all([shoot(s, k) for s, durations in plan.items() for k in range(len(durations))], "film")


def previous_loglines() -> list[str]:
    loglines = []
    for path in sorted(config.EPISODES_DIR.glob("*/state.json")):
        screenplay = json.loads(path.read_text()).get("screenplay")
        if screenplay:
            loglines.append(screenplay["logline"])
    return loglines


def pitch_markdown(pitch: Pitch) -> str:
    return f"### {pitch.title}\n\n{pitch.logline}\n\n{pitch.story}\n\nWendung: {pitch.twist}\n\nWarum neu: {pitch.why_fresh}"


def pitches_markdown(pitches: Pitches) -> str:
    return "\n\n".join(f"## Pitch {n}\n\n{pitch_markdown(p)}" for n, p in enumerate(pitches.pitches))


def writers_room_markdown(pitches: Pitches, verdict: PitchVerdict, is_true: bool) -> str:
    scores = "\n".join(
        f"- Pitch {s.index}: Originalität {s.originality}, Überraschung {s.surprise}, Wucht {s.emotional_punch}, "
        f"Bilder {s.visual_potential}. {s.comment}"
        for s in verdict.scores
    )
    return (
        f"# Autorenraum\n\nAuflösung am Ende: {'wahr' if is_true else 'falsch'}\n\n{pitches_markdown(pitches)}\n\n"
        f"## Bewertung\n\n{scores}\n\nGewählt: Pitch {verdict.chosen}. {verdict.reason}\n\n"
        f"Verbesserungen: {verdict.improvements}\n"
    )


def screenplay_markdown(screenplay: Screenplay) -> str:
    names = {c.id: c.name for c in screenplay.characters}
    places = {l.id: l.name for l in screenplay.locations}
    parts = [f"# {screenplay.title}", "", screenplay.logline, "", f"Wahr: {'ja' if screenplay.is_true else 'nein'}", "", "## Figuren", ""]
    parts += [f"- **{c.name}** ({c.age}): {c.role}" for c in screenplay.characters]
    for s, scene in enumerate(screenplay.scenes):
        parts += ["", f"## Szene {s + 1}: {'Erzählung' if scene.kind == 'narration' else 'Dialog'} · {places[scene.location]}", "", f"_{scene.action}_", ""]
        parts += [f"**{names[l.speaker]}:** {l.text}" for l in scene.lines]
    return "\n".join(parts) + "\n"


def estimate_summary(state: EpisodeState) -> str:
    screenplay = Screenplay.model_validate(state.get("screenplay"))
    narration = [
        state.artifact(f"line:{s}:0")["duration"]
        for s, scene in enumerate(screenplay.scenes)
        if scene.kind == "narration" and state.artifact(f"line:{s}:0")
    ]
    dialogue = sum(1 for scene in screenplay.scenes if scene.kind == "dialogue")
    seconds = estimate_video_seconds(narration, dialogue, config.INTRO_SHOT_SECONDS)
    return f"{seconds} s Video, ca. {seconds * config.VIDEO_USD_PER_SECOND:.2f} $"
