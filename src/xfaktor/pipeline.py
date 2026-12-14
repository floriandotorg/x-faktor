import asyncio
import json
import random
import re
import shutil
import time
from collections.abc import Awaitable, Callable
from functools import partial
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from xfaktor import config, prompts
from xfaktor.claude import Claude, RefusalError
from xfaktor.elevenlabs import BlockedError, ElevenLabs
from xfaktor.ingredients import draw
from xfaktor.media import claude_image, duration
from xfaktor.models import (
    Character, Direction, Guesses, ImageCheck, Location, Pitch, Pitches, PitchVerdict, Reading, Scene, SceneDirection,
    Screenplay,
)
from xfaktor.openrouter import OpenRouter, VideoRejected
from xfaktor.planning import estimate_video_seconds, fit_shots, shot_count_range, shot_durations, usd_to_eur
from xfaktor.progress import WRITE_STEPS
from xfaktor.retry import retry
from xfaktor.state import EpisodeState
from xfaktor.trace import record, scope
from xfaktor.tui import NullUI, ProductionUI

STAGES = ["write", "voices", "record", "direct", "design", "frames", "film", "render"]


MAX_AUDIO_TAGS_PER_LINE = 4
AUDIO_TAG = re.compile(r"\[([^\]]+)\]")
SPOKEN_WORDS = (330, 560)
SCENES = (5, 10)
MAX_CAST = 4
MAX_LOCATIONS = 4
ADAPT_ATTEMPTS = 3
ADULT_AGE = 18
MIN_LINE_WORDS = 4
SENTENCE_END = re.compile(r"(?<=[.!?…])\s+")


def audio_tags(text: str) -> list[str]:
    return [tag.strip() for tag in AUDIO_TAG.findall(text)]


def audio_tag_problems(location: str, text: str) -> list[str]:
    tags = audio_tags(text)
    problems = [f"{location}: audio tag [{tag}] must be written in English" for tag in tags if not tag.isascii()]
    if len(tags) > MAX_AUDIO_TAGS_PER_LINE:
        problems.append(f"{location}: too many audio tags ({len(tags)}), use at most {MAX_AUDIO_TAGS_PER_LINE}")
    return problems


def reference_problems(screenplay: Screenplay) -> list[str]:
    problems = []
    character_ids = {c.id for c in screenplay.characters}
    location_ids = {l.id for l in screenplay.locations}
    for s, scene in enumerate(screenplay.scenes):
        if scene.location not in location_ids:
            problems.append(f"Scene {s}: unknown location '{scene.location}'")
        problems += [f"Scene {s}: unknown character '{c}'" for c in scene.characters if c not in character_ids]
        problems += [f"Scene {s}: unknown speaker '{l.speaker}'" for l in scene.lines if l.speaker not in character_ids]
        if scene.kind == "narration" and len(scene.lines) != 1:
            problems.append(f"Scene {s}: narration needs exactly one line")
        if scene.kind == "dialogue":
            problems += [
                f"Scene {s}: '{speaker}' speaks but is not present in the scene"
                for speaker in sorted({l.speaker for l in scene.lines} - set(scene.characters))
            ]
    return problems


def story_problems(screenplay: Screenplay) -> list[str]:
    problems = []
    for s, scene in enumerate(screenplay.scenes):
        for n, line in enumerate(scene.lines):
            problems += audio_tag_problems(f"Scene {s} line {n}", line.text)
        if scene.kind == "dialogue" and len({l.speaker for l in scene.lines}) < 2:
            problems.append(f"Scene {s}: dialogue needs two different speakers who talk face to face")
    problems += [
        f"'{c.name}' is {c.age}: every character must be an adult, because voices of children cannot be produced"
        for c in screenplay.characters
        if c.age < ADULT_AGE
    ]
    narrators = sorted({scene.lines[0].speaker for scene in screenplay.scenes if scene.kind == "narration" and scene.lines})
    if len(narrators) > 1:
        problems.append(f"The episode needs exactly one narrator, found {narrators}")
    return problems


def validate_screenplay(screenplay: Screenplay) -> list[str]:
    return reference_problems(screenplay) + story_problems(screenplay)


def letters(text: str) -> str:
    return re.sub(r"[\W_]+", "", text.lower())


def unfaithful_lines(screenplay: Screenplay, source: str) -> list[str]:
    written = letters(source)
    problems = []
    for s, scene in enumerate(screenplay.scenes):
        for n, line in enumerate(scene.lines):
            invented = [part for part in SENTENCE_END.split(line.text) if letters(part) not in written]
            if invented:
                problems.append(f"Scene {s} line {n}: not word for word from the script: '{invented[0]}'")
    return problems


def line_words(text: str) -> int:
    return len(AUDIO_TAG.sub(" ", text).split())


def spoken_words(screenplay: Screenplay) -> int:
    return sum(line_words(line.text) for scene in screenplay.scenes for line in scene.lines)


def fragment_problems(screenplay: Screenplay) -> list[str]:
    problems = []
    for s, scene in enumerate(screenplay.scenes):
        short = sum(1 for line in scene.lines if line_words(line.text) < MIN_LINE_WORDS)
        if scene.kind == "dialogue" and short * 3 > len(scene.lines):
            problems.append(
                f"Scene {s}: {short} of {len(scene.lines)} dialogue lines have fewer than {MIN_LINE_WORDS} words. "
                "People speak in complete sentences, fragments are rare exceptions"
            )
    return problems


def validate_format(screenplay: Screenplay) -> list[str]:
    problems = []
    words = spoken_words(screenplay)
    if not SPOKEN_WORDS[0] <= words <= SPOKEN_WORDS[1]:
        problems.append(f"The episode has {words} spoken words, it needs 380 to 500")
    if not SCENES[0] <= len(screenplay.scenes) <= SCENES[1]:
        problems.append(f"The episode has {len(screenplay.scenes)} scenes, it needs 6 to 9")
    if len(screenplay.characters) > MAX_CAST:
        problems.append(f"The episode has {len(screenplay.characters)} characters, at most {MAX_CAST} are allowed")
    if len(screenplay.locations) > MAX_LOCATIONS:
        problems.append(f"The episode has {len(screenplay.locations)} locations, at most {MAX_LOCATIONS} are allowed")
    return problems + fragment_problems(screenplay)


def production_problems(screenplay: Screenplay) -> list[str]:
    return validate_screenplay(screenplay) + validate_format(screenplay)


def trouble(reading: Reading) -> tuple[bool, int]:
    return not reading.clear, len(reading.lost) + len(reading.gaps)



def staging_problems(s: int, scene: Scene, planned: SceneDirection) -> list[str]:
    problems = []
    if not planned.shots:
        return [f"Scene {s}: dialogue needs a master shot"]
    present = set(scene.characters)
    if {p.character for p in planned.staging} != present or len(planned.staging) != len(present):
        problems.append(f"Scene {s}: staging must place exactly the characters {sorted(present)}, each once")
    speakers = {l.speaker for l in scene.lines}
    if {p.side for p in planned.staging if p.character in speakers} != {"left", "right"}:
        problems.append(f"Scene {s}: the speakers must be on opposite screen sides")
    if set(planned.shots[0].visible_characters) != present:
        problems.append(f"Scene {s}: the master shot must show exactly the characters {sorted(present)}")
    if {still.speaker for still in planned.stills} != speakers or len(planned.stills) != len(speakers):
        problems.append(f"Scene {s}: stills must cover exactly the speakers {sorted(speakers)}, one each")
    return problems


def validate_direction(direction: Direction, screenplay: Screenplay, narration_audio: dict[int, float]) -> list[str]:
    if len(direction.scenes) != len(screenplay.scenes):
        return [f"Expected {len(screenplay.scenes)} scenes, got {len(direction.scenes)}"]
    problems = []
    for s, (scene, planned) in enumerate(zip(screenplay.scenes, direction.scenes)):
        if scene.kind == "dialogue":
            problems += staging_problems(s, scene, planned)
        else:
            fewest, _ = shot_count_range(narration_audio[s])
            if len(planned.shots) < fewest:
                problems.append(f"Scene {s}: needs at least {fewest} shots, got {len(planned.shots)}")
            if planned.stills:
                problems.append(f"Scene {s}: narration has no stills")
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


async def gather_all(
    tasks: list[Awaitable[None]], label: str, ui: ProductionUI | None = None,
    trace: Callable[..., None] | None = None,
) -> None:
    results = await asyncio.gather(*tasks, return_exceptions=True)
    errors = [r for r in results if isinstance(r, BaseException)]
    for error in errors:
        if trace is not None:
            trace("error", stage=label, error=type(error).__name__, message=str(error))
        if ui is not None:
            ui.log(f"Fehler in {label} ({type(error).__name__})", kind="warn")
        else:
            print(f"FEHLER ({label}): {error}")
    if errors:
        detail = " (Details in debug/calls.jsonl)" if trace is not None else ""
        raise RuntimeError(f"{len(errors)} Fehler in Stufe '{label}'{detail}")


class Pipeline:
    def __init__(self, state: EpisodeState, ui: ProductionUI | None = None) -> None:
        self.state = state
        self._ui = ui
        self.claude = Claude(
            progress=self.ui.tracker.stream_progress, signal=self.ui.tracker.stream_signal, record=self.trace
        )
        self.openrouter = OpenRouter()
        self.elevenlabs = ElevenLabs()
        self.image_slots = asyncio.Semaphore(config.IMAGE_CONCURRENCY)
        self.video_slots = asyncio.Semaphore(8)
        self.voice_slots = asyncio.Semaphore(4)
        self.stop_after = STAGES[-1]
        self.paid_tasks: list[asyncio.Task] = []
        self.lipsync_tasks: list[asyncio.Task] = []

    @property
    def ui(self) -> ProductionUI:
        current = getattr(self, "_ui", None)
        if current is None:
            current = NullUI(getattr(self, "state", None))
            self._ui = current
        return current

    def trace(self, kind: str, **fields: Any) -> None:
        record(self.state.directory, kind, **fields)

    async def close(self) -> None:
        for task in self.lipsync_tasks:
            task.cancel()
        await asyncio.gather(*self.paid_tasks, *self.lipsync_tasks, return_exceptions=True)
        await self.claude.client.close()
        await self.openrouter.close()
        await self.elevenlabs.close()

    @property
    def screenplay(self) -> Screenplay:
        return Screenplay.model_validate(self.state.get("screenplay"))

    @property
    def direction(self) -> Direction:
        return Direction.model_validate(self.state.get("direction"))

    def reaches(self, stage: str) -> bool:
        return STAGES.index(self.stop_after) >= STAGES.index(stage)

    async def run(self, stop_after: str) -> None:
        self.stop_after = stop_after
        self.ui.tracker.stop_after = stop_after
        self.ui.sync()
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

        async def run_ahead(name: str, action: Callable[[], Awaitable[None]]) -> None:
            self.ui.stage_start(name)
            await action()
            self.ui.stage_done(name)

        ahead: dict[str, asyncio.Task] = {}
        for stage in STAGES:
            if stage in ahead:
                self.ui.stage_foreground(stage)
                await ahead.pop(stage)
            else:
                self.ui.stage_start(stage)
                await steps[stage]()
            self.ui.stage_done(stage)
            if stage == "write" and self.reaches("design"):
                self.ui.log(
                    "Character Sheets und Ortsbilder entstehen parallel zu Stimmen und Regie",
                    kind="info",
                )
                ahead["design"] = asyncio.create_task(run_ahead("design", steps["design"]))
                self.paid_tasks.append(ahead["design"])
            if stage == stop_after:
                self.ui.finish()
                if stage != STAGES[-1]:
                    self.ui.log("Angehalten. Weiter mit: uv run xfaktor", kind="milestone")
                return
        self.ui.finish()

    def _retry_notify(self, message: str) -> None:
        self.ui.log(message, kind="retry")

    def _claude_retry_notify(self, message: str) -> None:
        if self.ui.tracker.current_stage in ("write", "direct"):
            self.ui.tracker.stream_retries += 1
            self.ui.tracker.stream_progress("Warte auf neuen Versuch", 0)
        self.ui.log(message, kind="retry")

    async def say(self, model: str, effort: str, system: str, content: str, tools: list[dict] | None = None):
        self.ui.tracker.stream_retries = 0

        async def send():
            nonlocal effort
            try:
                return await self.claude.text(model, effort, system, content, tools)
            except TimeoutError:
                if model == config.WRITER_MODEL and effort == "high":
                    effort = "medium"
                    self.ui.log("Zeitlimit erreicht. Nächster Versuch mit mittlerem Denkaufwand.", kind="retry")
                raise

        return await retry(
            send,
            f"Claude {model}",
            fatal=(RefusalError,),
            notify=self._claude_retry_notify, trace=self.trace,
        )

    async def ask(self, model: str, effort: str, system: str, content, output, max_tokens: int = 128000):
        self.ui.tracker.stream_retries = 0
        return await retry(
            lambda: self.claude.structured(model, effort, system, content, output, max_tokens),
            f"Claude {model}",
            fatal=(RefusalError,),
            notify=self._claude_retry_notify, trace=self.trace,
        )

    async def render(self) -> None:
        from xfaktor.render import render_episode

        if self.lipsync_tasks:
            if any(not task.done() for task in self.lipsync_tasks):
                self.ui.substep("render", "wait_lipsync", "Warte auf Lip-Sync")
                self.ui.log("Warte auf Lip-Sync ...", kind="info")
            await asyncio.gather(*self.lipsync_tasks)
        self.ui.substep("render", "scenes", "Szenenschnitt")
        output = await render_episode(self.state, ui=self.ui)
        self.state.set("output", str(output.relative_to(self.state.directory)))
        self.ui.substep("render", "cleanup", "Stimmen aufräumen")
        try:
            deleted = await delete_voices(self.state, self.elevenlabs)
            self.ui.mark_voices_cleaned()
            self.ui.log(f"{deleted} Stimmen bei ElevenLabs gelöscht", kind="done")
        except Exception as error:
            self.ui.log(
                f"Stimmen nicht gelöscht ({type(error).__name__}). Nachholen: uv run xfaktor cleanup-voices {self.state.directory.name}",
                kind="warn",
            )

    async def checkpoint(
        self, key: str, produce: Callable[[], Awaitable[tuple[Any, float]]]
    ) -> Any:
        if (saved := self.state.get(key)) is not None:
            self.ui.sync()
            return saved
        step = "ideas" if key == "research" else key
        label = WRITE_STEPS[step][0]
        track = self.ui.tracker.tracks["write"]
        if track.done and not track.substep_key:
            self.ui.log(f"Fortgesetzt · {track.done} gespeicherte Schritte übernommen", kind="done")
        self.ui.substep("write", step, label)
        started = time.monotonic()
        worker_id = f"write:{key}"
        self.ui.worker_start(worker_id, "write", label, "Autorenraum", pool="llm")
        try:
            with scope(worker_id):
                value, cost = await produce()
        finally:
            self.ui.worker_done(worker_id)
        stored = value.model_dump() if isinstance(value, BaseModel) else value
        self.state.data.setdefault("write_seconds", {})[key] = time.monotonic() - started
        self.state.add_cost("write", key, cost)
        self.state.set(key, stored)
        self.ui.item_done("write", key)
        return stored

    async def draft(self, key: str, request: str) -> str:
        return await self.checkpoint(
            key, lambda: self.say(config.WRITER_MODEL, "high", prompts.WRITERS_ROOM, request)
        )

    async def adapt(self, key: str, script: str, is_true: bool) -> Screenplay:
        async def produce() -> tuple[Screenplay, float]:
            request = prompts.adapt_request(script, is_true)
            spent = 0.0
            for n in range(ADAPT_ATTEMPTS):
                screenplay, cost = await self.ask(
                    config.ADAPTER_MODEL, "medium", prompts.ADAPTER_SYSTEM, request, Screenplay
                )
                spent += cost
                problems = reference_problems(screenplay) + unfaithful_lines(screenplay, script)
                if not problems:
                    return screenplay.model_copy(update={"is_true": is_true}), spent
                self.ui.log("Produktionsfassung weicht ab, erneuter Abgleich", kind="retry")
                request = prompts.adapt_request(script, is_true, problems)
            self.state.add_cost("write", f"{key}:failed", spent)
            raise RuntimeError("Produktionsfassung weicht auch nach drei Versuchen vom Drehbuch ab")

        return Screenplay.model_validate(await self.checkpoint(key, produce))

    async def write(self) -> None:
        if self.state.get("screenplay"):
            return
        try:
            await self.write_screenplay()
        finally:
            self.state.file("autorenraum.md").write_text(writers_room_markdown(self.state))

    async def choose(self, pitches: Pitches) -> tuple[Pitch, str]:
        guesses = Guesses.model_validate(
            await self.checkpoint(
                "pitch_guesses",
                lambda: self.ask(
                    config.EDITOR_MODEL, "medium", prompts.GUESSER_SYSTEM, prompts.pitch_guess_request(pitches.pitches), Guesses
                ),
            )
        )
        verdict = PitchVerdict.model_validate(
            await self.checkpoint(
                "choice",
                lambda: self.ask(
                    config.EDITOR_MODEL, "high", prompts.EDITOR_SYSTEM,
                    prompts.verdict_request(pitches.pitches, guesses.endings), PitchVerdict,
                ),
            )
        )
        chosen = pitches.pitches[min(max(verdict.chosen, 0), len(pitches.pitches) - 1)]
        self.ui.sync()
        return chosen, verdict.trim

    async def listen(self, key: str, screenplay: Screenplay, script: str) -> Reading:
        return Reading.model_validate(
            await self.checkpoint(
                key,
                lambda: self.ask(
                    config.EDITOR_MODEL, "high", prompts.LISTENER_SYSTEM,
                    prompts.listener_request(screenplay, prompts.plan_of(script)), Reading,
                ),
            )
        )

    async def write_screenplay(self) -> None:
        brief = self.state.get("brief") or {}
        rng = random.Random()
        if self.state.get("is_true") is None:
            self.state.set("is_true", rng.random() < 0.5)
        is_true = self.state.get("is_true")
        if self.state.get("ingredients") is None:
            self.state.set("ingredients", draw(config.PITCH_COUNT, rng))
        ingredients = self.state.get("ingredients")
        self.ui.sync()
        previous = previous_loglines()

        research = ""
        if brief.get("research") and is_true:
            research = await self.checkpoint(
                "research",
                lambda: self.say(
                    config.RESEARCH_MODEL, "medium", prompts.RESEARCH_SYSTEM,
                    prompts.research_request(len(ingredients), previous), tools=[config.WEB_SEARCH_TOOL],
                ),
            )

        pitches = Pitches.model_validate(
            await self.checkpoint(
                "ideas",
                lambda: self.ask(
                    config.WRITER_MODEL, "high", prompts.WRITERS_ROOM,
                    prompts.pitch_request(len(ingredients), ingredients, brief.get("theme", ""), is_true, research, previous),
                    Pitches,
                ),
            )
        )
        chosen, trim = await self.choose(pitches)

        script = await self.draft("first_draft", prompts.script_request(pitch_markdown(chosen), trim, is_true))
        screenplay = await self.adapt("first_adaptation", script, is_true)
        reading = await self.listen("listening", screenplay, script)
        problems = production_problems(screenplay)
        if not reading.clear or problems:
            self.ui.mark_revision_needed()
            revised = await self.draft("revision", prompts.revise_request(script, reading, problems))
            second = await self.adapt("adaptation", revised, is_true)
            again = await self.listen("second_listening", second, revised)
            if problems or trouble(again) <= trouble(reading):
                script, screenplay = revised, second
            else:
                self.ui.log("Die erste Fassung war verständlicher und wird verwendet", kind="info")
            self.state.set("used_draft", "revision" if screenplay is second else "first_draft")
            problems = production_problems(screenplay)
            if problems:
                self.ui.log("Drehbuch wird nachgebessert", kind="retry")
                script = await self.draft("repair", prompts.fix_request(script, problems))
                screenplay = await self.adapt("repair_adaptation", script, is_true)
        if validate_screenplay(screenplay):
            raise RuntimeError("Drehbuch ist auch nach der Nachbesserung nicht produzierbar")
        self.state.set("screenplay", screenplay.model_dump())
        self.state.file("drehbuch.md").write_text(screenplay_markdown(screenplay))
        self.ui.sync()
        self.ui.log(f"Drehbuch fertig · {len(screenplay.scenes)} Szenen", kind="milestone")

    async def voices(self) -> None:
        screenplay = self.screenplay

        async def design(character_id: str) -> None:
            key = f"voice:{character_id}"
            if self.state.artifact(key):
                return
            character = next(c for c in screenplay.characters if c.id == character_id)
            spoken = " ".join(l.text for scene in screenplay.scenes for l in scene.lines if l.speaker == character_id)
            sample = re.sub(r"\s+", " ", AUDIO_TAG.sub("", spoken)).strip()
            self.ui.worker_start(key, "voices", "Figurenstimme", "ElevenLabs Voice Design", pool="voice")
            try:
                voice_id = await retry(
                    lambda: self.elevenlabs.design_voice(
                        name=f"xfaktor {self.state.directory.name} {character.name}",
                        description=f"{character.voice} Native {config.LANGUAGE} speaker without accent.",
                        sample_text=sample,
                        labels={"project": "xfaktor", "episode": self.state.directory.name},
                    ),
                    "Stimme",
                    fatal=(BlockedError,),
                    notify=self._retry_notify, trace=self.trace,
                )
            finally:
                self.ui.worker_done(key)
            self.state.set_artifact(key, {"voice_id": voice_id})
            with scope(key):
                self.trace("voice", description=character.voice, sample=sample, voice_id=voice_id)
            self.ui.item_done("voices", key)
            self.ui.log("Figurenstimme angelegt", kind="done")

        await gather_all([design(c) for c in speakers_to_record(screenplay, self.state)], "voices", ui=self.ui, trace=self.trace)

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
                self.ui.worker_start(
                    key, "record", f"Szene {s + 1} Zeile {n + 1}", "Eleven v4", pool="voice"
                )
                try:
                    cost = await retry(
                        lambda: self.elevenlabs.speak(
                            self.state.artifact(f"voice:{line.speaker}")["voice_id"],
                            line.text,
                            lines[n - 1].text if n > 0 else "",
                            lines[n + 1].text if n + 1 < len(lines) else "",
                            self.state.file(relative),
                        ),
                        f"Zeile {s}:{n}",
                        notify=self._retry_notify, trace=self.trace,
                    )
                finally:
                    self.ui.worker_done(key)
            self.state.add_cost("record", key, cost)
            seconds = await duration(self.state.file(relative))
            self.state.set_artifact(key, {"path": relative, "duration": seconds})
            with scope(key):
                self.trace("speech", speaker=line.speaker, text=line.text, seconds=seconds, usd=cost, path=relative)
            self.ui.item_done("record", key)

        await gather_all(
            [speak(s, n) for s, scene in enumerate(screenplay.scenes) for n in range(len(scene.lines))],
            "record",
            ui=self.ui,
            trace=self.trace,
        )
        seconds = sum(a["duration"] for k, a in self.state.data["artifacts"].items() if k.startswith("line:"))
        self.ui.log(f"Gesprochene Zeit: {seconds / 60:.1f} min", kind="milestone")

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
            self.ui.sync()
            return
        screenplay = self.screenplay
        audio = self.narration_audio()
        suggested = {s: len(shot_durations(seconds)) for s, seconds in audio.items()}
        request = prompts.director_request(screenplay, suggested)
        self.ui.substep("direct", "direction", "Shot-Liste & Staging")
        for n in range(3):
            self.ui.worker_start("direct:plan", "direct", "Regieplan", f"Sonnet 5.5 · Versuch {n + 1}/3", pool="llm")
            try:
                with scope(f"direct:{n + 1}"):
                    direction, cost = await self.ask(config.DIRECTOR_MODEL, "medium", prompts.DIRECTOR_SYSTEM, request, Direction)
            finally:
                self.ui.worker_done("direct:plan")
            self.state.add_cost("direct", f"direction:{n}", cost)
            problems = validate_direction(direction, screenplay, audio)
            if not problems:
                break
            self.ui.log("Regieplan wird korrigiert", kind="retry")
            request += "\n\nA previous attempt had these problems, avoid them:\n" + "\n".join(problems)
        else:
            raise RuntimeError("Regieplan ist auch nach drei Versuchen fehlerhaft")
        direction, plan = normalize_direction(direction, screenplay, audio, config.INTRO_SHOT_SECONDS)
        self.state.set("shot_plan", {str(s): d for s, d in plan.items()})
        self.state.set("direction", direction.model_dump())
        self.ui.sync()
        clips = sum(len(d) for d in plan.values())
        secs = sum(sum(d) for d in plan.values())
        self.ui.log(f"Regieplan fertig: {clips} Einstellungen ({secs}s Video)", kind="milestone")

    async def design(self) -> None:
        screenplay = self.screenplay
        tasks = [
            self.image(f"sheet:{c.id}", f"images/sheet-{c.id}.jpg", prompts.sheet_prompt(c), [], "1K", label="Figurenbild")
            for c in screenplay.characters
        ]
        tasks += [
            self.image(f"plate:{l.id}", f"images/plate-{l.id}.jpg", prompts.plate_prompt(l), [], "1K", label="Ortsbild")
            for l in screenplay.locations
        ]
        await gather_all(tasks, "design", ui=self.ui, trace=self.trace)

    async def frames(self) -> None:
        scenes = zip(self.screenplay.scenes, self.direction.scenes)
        await gather_all([self.scene_frames(s, scene, planned) for s, (scene, planned) in enumerate(scenes)], "frames", ui=self.ui, trace=self.trace)

    async def scene_frames(self, s: int, scene: Scene, planned: SceneDirection) -> None:
        screenplay = self.screenplay
        cast = {c.id: c for c in screenplay.characters}
        location = next(l for l in screenplay.locations if l.id == scene.location)
        shots = []
        for k, shot in enumerate(planned.shots):
            visible = [cast[c] for c in shot.visible_characters[: config.MAX_CHARACTERS_PER_IMAGE]]
            description = (
                prompts.master_description(shot.keyframe, planned.staging, visible)
                if scene.kind == "dialogue"
                else shot.keyframe
            )
            shots.append(
                self.scene_image(s, k, description, scene, location, visible)
            )
        await gather_all(shots, f"frames, Szene {s}", ui=self.ui, trace=self.trace)
        if not planned.stills:
            return
        master = self.state.file(self.state.artifact(f"keyframe:{s}:0")["path"])
        speakers = {line.speaker for line in scene.lines}
        stills = []
        for n, still in enumerate(planned.stills):
            across = prompts.listener(still.speaker, planned.staging, speakers)
            description = prompts.still_description(
                still.framing, cast[still.speaker], cast.get(across.character) if across else None, planned.staging
            )
            stills.append(self.still_image(s, n, cast[still.speaker], description, scene, master))
        await gather_all(stills, f"frames, Szene {s}", ui=self.ui, trace=self.trace)
        if self.reaches("render"):
            from xfaktor.render import lipsync_scene

            if self.ui.tracker.tracks["lipsync"].enabled:
                self.ui.stage_start("lipsync")
            self.lipsync_tasks.append(asyncio.create_task(lipsync_scene(self.state, s, scene, ui=self.ui)))

    async def scene_image(
        self, s: int, k: int, description: str, scene: Scene, location: Location, characters: list[Character],
    ) -> None:
        key = f"keyframe:{s}:{k}"
        relative = f"images/keyframe-{s:02}-{k:02}.jpg"
        prompt = prompts.frame_prompt(description, scene, location, characters, config.STYLE)
        plate = self.state.file(self.state.artifact(f"plate:{location.id}")["path"])
        sheets = [self.state.file(self.state.artifact(f"sheet:{c.id}")["path"]) for c in characters]
        target = self.state.file(relative)
        await self.image(
            key, relative, prompt, [plate, *sheets], "1K",
            lambda: self.check(target, description, list(zip(characters, sheets)), key),
            label=f"Szene {s + 1} · Bild {k + 1}",
        )

    async def still_image(self, s: int, n: int, speaker: Character, description: str, scene: Scene, master: Path) -> None:
        key = f"still:{s}:{speaker.id}"
        relative = f"images/still-{s:02}-{speaker.id}.jpg"
        sheet = self.state.file(self.state.artifact(f"sheet:{speaker.id}")["path"])
        target = self.state.file(relative)
        await self.image(
            key, relative, prompts.still_prompt(description, scene, speaker, config.STYLE), [master, sheet], "2K",
            lambda: self.check(target, description, [(speaker, sheet)], key, master),
            label=f"Szene {s + 1} · Dialogbild {n + 1}",
        )

    async def image(
        self, key: str, relative: str, prompt: str, references: list[Path], resolution: str,
        verify: Callable[[], Awaitable[ImageCheck]] | None = None, *, label: str,
    ) -> None:
        if self.state.artifact(key):
            return
        stage_name = "frames" if verify else "design"
        target = self.state.file(relative)
        issue = ""
        attempts = 0
        for n in range(1, config.MAX_IMAGE_ATTEMPTS + 1):
            attempts = n
            attempt_prompt = f"{prompt} Correction: {issue}" if issue else prompt
            detail = f"Versuch {n}/{config.MAX_IMAGE_ATTEMPTS} · {resolution}" if n > 1 else f"Generiere {resolution}"
            with scope(f"{key}:{n}"):
                async with self.image_slots:
                    self.ui.worker_start(f"img:{key}", stage_name, label, detail, pool="image")
                    try:
                        cost = await retry(
                            lambda: self.openrouter.image(attempt_prompt, references, resolution, target),
                            label,
                            notify=self._retry_notify, trace=self.trace,
                        )
                    finally:
                        self.ui.worker_done(f"img:{key}")
                self.state.add_cost("images", f"{key}:{n}", cost)
                self.trace(
                    "image", prompt=attempt_prompt, resolution=resolution, usd=cost, path=relative,
                    references=[str(path.relative_to(self.state.directory)) for path in references],
                )
                if not verify:
                    break
                self.ui.worker_start(f"chk:{key}", stage_name, label, f"Bildprüfung {n} · Sonnet", pool="check")
                try:
                    check = await verify()
                finally:
                    self.ui.worker_done(f"chk:{key}")
                self.trace("check", ok=check.ok, category=check.category, issue=check.issue)
            if check.ok:
                issue = ""
                if n > 1:
                    self.ui.log(f"{label} · Versuch {n} bestanden", kind="done")
                break
            keep_rejected(target, self.state.file(f"debug/rejected/{target.stem}-{n}{target.suffix}"))
            issue = check.issue.strip() or "Match the original shot description more closely."
            category = check.category or "Sonstiges"
            if n < config.MAX_IMAGE_ATTEMPTS:
                self.ui.log(f"{label} · {category} · neuer Versuch {n + 1}/{config.MAX_IMAGE_ATTEMPTS}", kind="retry")
            else:
                self.ui.log(f"{label} · {category} · nach {n} Versuchen mit Mangel übernommen", kind="warn")
        self.state.set_artifact(key, {"path": relative, "attempts": attempts, "issue": issue})
        self.ui.item_done(stage_name, key)

    async def check(
        self, candidate: Path, description: str, sheets: list[tuple[Character, Path]], key: str,
        master: Path | None = None,
    ) -> ImageCheck:
        content: list[dict] = []
        if master:
            content += [{"type": "text", "text": "Master shot of the scene:"}, claude_image(master)]
        for character, sheet in sheets:
            content += [{"type": "text", "text": f"Character reference sheet of {character.name}:"}, claude_image(sheet)]
        if not sheets:
            content.append({"type": "text", "text": prompts.UNREFERENCED_FRAME})
        content += [
            {"type": "text", "text": "Candidate frame:"},
            claude_image(candidate),
            {"type": "text", "text": f"Description of the frame:\n{description}"},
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
        self.ui.log(f"Hochrechnung inklusive Videos: {usd_to_eur(self.projected_usd(), config.USD_PER_EUR):.2f} €", kind="milestone")
        direction = self.direction
        plan = self.shot_plan()

        async def shoot(s: int, k: int) -> None:
            shot = direction.scenes[s].shots[k]
            label = f"Szene {s + 1} Shot {k + 1}"
            takes = [(prompts.video_prompt(shot), None), (prompts.calm_video_prompt(shot), "calm")]
            for prompt, fallback in takes:
                if fallback:
                    self.ui.log(f"{label} · Video abgelehnt, drehe ruhige Fassung", kind="retry")
                try:
                    await retry(
                        partial(shoot_once, s, k, prompt, fallback), f"Video {s}:{k}", attempts=2, base_delay=20,
                        notify=self._retry_notify, trace=self.trace,
                    )
                    return
                except VideoRejected:
                    continue
            await shoot_still(s, k, label)

        async def shoot_still(s: int, k: int, label: str) -> None:
            from xfaktor.render import still_clip

            key = f"video:{s}:{k}"
            relative = f"video/shot-{s:02}-{k:02}.mp4"
            keyframe = self.state.file(self.state.artifact(f"keyframe:{s}:{k}")["path"])
            await still_clip(keyframe, plan[s][k], self.state.file(relative))
            with scope(key):
                self.trace("video", fallback="still", keyframe=str(keyframe), seconds=plan[s][k], path=relative)
            self.state.set_artifact(key, {"path": relative, "fallback": "still"})
            self.ui.log(f"{label} · Video wiederholt abgelehnt, nutze Standbild mit Kamerafahrt", kind="warn")
            self.ui.item_done("film", key)

        async def shoot_once(s: int, k: int, prompt: str, fallback: str | None) -> None:
            key = f"video:{s}:{k}"
            artifact = self.state.artifact(key) or {}
            if artifact.get("path"):
                return
            relative = f"video/shot-{s:02}-{k:02}.mp4"
            label = f"Szene {s + 1} Shot {k + 1}"
            if "job_id" not in artifact:
                keyframe = self.state.artifact(f"keyframe:{s}:{k}")["path"]
                async with self.video_slots:
                    self.ui.worker_start(key, "film", label, f"Sende Auftrag ({plan[s][k]}s)", pool="video")
                    try:
                        job_id = await self.openrouter.submit_video(prompt, self.state.file(keyframe), plan[s][k])
                    finally:
                        self.ui.worker_done(key)
                with scope(key):
                    self.trace("video", prompt=prompt, keyframe=keyframe, seconds=plan[s][k], job_id=job_id)
                artifact = {"job_id": job_id}
                self.state.set_artifact(key, artifact)
                self.ui.sync()
            self.ui.worker_start(f"poll:{key}", "film", label, f"Dreht in Cloud ({plan[s][k]}s)", pool="cloud_video")
            try:
                cost = await self.openrouter.wait_for_video(artifact["job_id"], self.state.file(relative))
            except RuntimeError:
                self.state.forget(key)
                self.ui.sync()
                raise
            finally:
                self.ui.worker_done(f"poll:{key}")
            self.state.add_cost("film", key, cost)
            fallback_note = {"fallback": fallback} if fallback else {}
            self.state.set_artifact(key, {**artifact, "path": relative, **fallback_note})
            self.ui.item_done("film", key)

        await gather_all([shoot(s, k) for s, durations in plan.items() for k in range(len(durations))], "film", ui=self.ui, trace=self.trace)
        self.ui.log("Alle B-Roll-Videos fertig geladen", kind="done")


def keep_rejected(image: Path, target: Path) -> None:
    if image.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(image, target)


def speakers_to_record(screenplay: Screenplay, state: EpisodeState) -> list[str]:
    return sorted(
        {
            line.speaker
            for s, scene in enumerate(screenplay.scenes)
            for n, line in enumerate(scene.lines)
            if not state.artifact(f"line:{s}:{n}")
        }
    )


async def delete_voices(state: EpisodeState, client: ElevenLabs) -> int:
    keys = sorted(k for k in state.data["artifacts"] if k.startswith("voice:"))
    for key in keys:
        await client.delete_voice(state.artifact(key)["voice_id"])
        state.forget(key)
    return len(keys)


def previous_loglines() -> list[str]:
    loglines = []
    for path in sorted(config.EPISODES_DIR.glob("*/state.json")):
        screenplay = json.loads(path.read_text()).get("screenplay")
        if screenplay:
            loglines.append(screenplay["logline"])
    return loglines


def pitch_markdown(pitch: Pitch) -> str:
    return f"### {pitch.title}\n\n{pitch.logline}\n\nPhänomen: {pitch.rule}\n\n{pitch.story}"


def pitches_markdown(pitches: Pitches) -> str:
    return "\n\n".join(f"## Idee {n}\n\n{pitch_markdown(p)}" for n, p in enumerate(pitches.pitches))


def listed(items: list[str]) -> str:
    return "\n".join(f"- {item}" for item in items) or "- keine"


def reading_markdown(reading: Reading) -> str:
    return (
        f"Verstanden: {reading.retelling}\n\nKonnte folgen: {'ja' if reading.clear else 'nein'}\n\n"
        f"Faden verloren:\n{listed(reading.lost)}\n\nAbweichungen vom Bauplan:\n{listed(reading.gaps)}\n\n"
        f"Schwache Stellen:\n{listed(reading.flat)}\n\nBehalten: {reading.keep}"
    )


def writers_room_markdown(state: EpisodeState) -> str:
    parts = [f"# Autorenraum\n\nAuflösung am Ende: {'wahr' if state.get('is_true') else 'falsch'}"]
    if ideas := state.get("ideas"):
        parts.append(pitches_markdown(Pitches.model_validate(ideas)))
    if guesses := state.get("pitch_guesses"):
        expected = [f"Idee {n}: {ending}" for n, ending in enumerate(Guesses.model_validate(guesses).endings)]
        parts.append(f"## Erwartete Enden\n\nNur aus Titel und Logline geraten:\n{listed(expected)}")
    if choice := state.get("choice"):
        verdict = PitchVerdict.model_validate(choice)
        trim = f"\n\nWeglassen: {verdict.trim}" if verdict.trim else ""
        parts.append(f"## Auswahl\n\nGewählt: Idee {verdict.chosen}. {verdict.reason}{trim}")
    if draft := state.get("first_draft"):
        parts.append(f"## Entwurf\n\n{draft}")
    if report := state.get("listening"):
        parts.append(f"## Hörprobe\n\n{reading_markdown(Reading.model_validate(report))}")
    if revision := state.get("revision"):
        parts.append(f"## Überarbeitung\n\n{revision}")
    if report := state.get("second_listening"):
        parts.append(f"## Zweite Hörprobe\n\n{reading_markdown(Reading.model_validate(report))}")
    if used := state.get("used_draft"):
        parts.append(f"Verwendet: {'zweite' if used == 'revision' else 'erste'} Fassung")
    if repair := state.get("repair"):
        parts.append(f"## Nachbesserung\n\n{repair}")
    return "\n\n".join(parts) + "\n"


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
