from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
import math
import shutil
import time

from pydantic import ValidationError

from xfaktor import config
from xfaktor.models import Direction, Pitches, PitchVerdict, Screenplay
from xfaktor.planning import usd_to_eur
from xfaktor.state import EpisodeState

STAGE_ORDER = ["write", "voices", "record", "direct", "design", "frames", "film", "render"]

STAGE_META: dict[str, tuple[str, str, str, bool]] = {
    "write": ("Drehbuch", "Autorenraum: Ideen, Auswahl, Buch & Hörprobe", "Fable 5.2 · Opus 5.5", False),
    "voices": ("Stimmen", "Eigene Stimme pro Figur entwerfen", "ElevenLabs Voice Design", False),
    "record": ("Aufnahmen", "Dialoge und Erzählung einsprechen", "ElevenLabs Eleven v4", False),
    "direct": ("Regie", "Einstellungen, Bildseiten und Längen planen", "Claude Sonnet 5.5", False),
    "design": ("Ausstattung", "Character Sheets und Drehorte als Referenz", "Nano Banana 3", True),
    "frames": ("Szenenbilder", "Keyframes & Dialog-Stills mit Bildprüfung", "Nano Banana 3 · Sonnet 5.5", False),
    "lipsync": ("Lip-Sync", "Lippenbewegungen lokal auf Apple Silicon", "talkinghead", True),
    "film": ("B-Roll-Dreh", "Bewegte Einstellungen mit Atmo-Ton", "Gemini Omni 1.2 Flash", False),
    "render": ("Endschnitt", "1080p-Schnitt, Musik-Ducking, Korn & Mischung", "ffmpeg · talkinghead", False),
}

TRACK_WEIGHTS: dict[str, float] = {
    "write": 180.0,
    "voices": 20.0,
    "record": 25.0,
    "direct": 35.0,
    "design": 40.0,
    "frames": 260.0,
    "lipsync": 210.0,
    "film": 90.0,
    "render": 220.0,
}

WRITE_STEP_SECONDS: dict[str, float] = {
    "research": 35.0,
    "ideas": 45.0,
    "choice": 45.0,
    "first_draft": 90.0,
    "listening": 90.0,
    "revision": 130.0,
}

WRITE_STEP_LABELS: dict[str, str] = {
    "research": "Recherche",
    "ideas": "6 Ideen",
    "choice": "Auswahl",
    "first_draft": "Drehbuch",
    "listening": "Hörprobe",
    "revision": "Überarbeitung",
}


def format_clock(seconds: float) -> str:
    whole = max(0, int(round(seconds)))
    hours, remainder = divmod(whole, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def smooth_remaining(expected: float, elapsed: float) -> float:
    if expected <= 0.0:
        return 0.0
    if elapsed <= 0.0:
        return expected
    knee = expected * 0.85
    if elapsed <= knee:
        return expected - elapsed
    tail = expected * 0.15
    overtime = elapsed - knee
    return tail / (1.0 + overtime / max(tail * 2.0, 1.0))


@dataclass
class TrackState:
    name: str
    label: str
    subtitle: str
    model: str
    parallel: bool
    enabled: bool = True
    status: str = "pending"
    done: int = 0
    total: int = 0
    submitted: int = 0
    started_at: float | None = None
    finished_at: float | None = None
    completed_in_run: int = 0
    last_item_at: float | None = None
    substep_key: str = ""
    substep_label: str = ""
    substep_started_at: float | None = None

    def elapsed(self, now: float) -> float:
        if self.started_at is None:
            return 0.0
        end = self.finished_at if self.finished_at is not None else now
        return max(0.0, end - self.started_at)

    def fraction(self) -> float:
        if self.status == "done":
            return 1.0
        if self.total <= 0:
            return 0.0
        return min(1.0, max(0.0, self.done / self.total))


@dataclass
class WorkerView:
    worker_id: str
    stage: str
    label: str
    detail: str
    pool: str
    elapsed: float


@dataclass
class _WorkerRecord:
    worker_id: str
    stage: str
    label: str
    detail: str
    pool: str
    started_at: float


@dataclass
class SceneCell:
    number: int
    kind: str
    location_name: str
    audio_done: int
    audio_total: int
    frames_done: int
    frames_total: int
    video_done: int
    video_active: int
    video_total: int
    lipsync_done: int
    lipsync_total: int
    lipsync_enabled: bool
    rendered: bool


@dataclass
class LogEntry:
    timestamp: str
    kind: str
    message: str


class ProductionTracker:
    def __init__(
        self,
        state: EpisodeState,
        stop_after: str = "render",
        start_stage: str = "write",
        clock: Callable[[], float] = time.monotonic,
        talkinghead_available: bool | None = None,
    ) -> None:
        self.state = state
        self.stop_after = stop_after
        self.start_stage = start_stage
        self.clock = clock
        self.started_at = clock()
        self.finished_at: float | None = None
        self.failed_message = ""
        self.talkinghead_available = (
            bool(shutil.which(config.TALKINGHEAD)) if talkinghead_available is None else talkinghead_available
        )
        self.tracks: dict[str, TrackState] = {}
        for key, (label, subtitle, model, parallel) in STAGE_META.items():
            self.tracks[key] = TrackState(name=key, label=label, subtitle=subtitle, model=model, parallel=parallel)
        self._workers: dict[str, _WorkerRecord] = {}
        self._lane_ids: list[str | None] = [None, None, None, None]
        self._display_eta: float | None = None
        self._display_eta_at: float | None = None
        self._rendered_scenes: set[int] = set()
        self._lipsynced_keys: set[str] = set()
        self._final_mix_done = False
        self._voices_cleaned = False
        self._revision_needed = False
        self._max_progress = 0.0
        self.logs: deque[LogEntry] = deque(maxlen=40)
        self.current_stage = start_stage
        self.sync_from_state()

    def reaches(self, stage: str) -> bool:
        if stage == "lipsync":
            return self.reaches("render")
        return STAGE_ORDER.index(self.stop_after) >= STAGE_ORDER.index(stage)

    def is_before_start(self, stage: str) -> bool:
        if stage == "lipsync":
            return False
        return STAGE_ORDER.index(stage) < STAGE_ORDER.index(self.start_stage)

    def write_steps(self) -> list[str]:
        brief = self.state.get("brief") or {}
        is_true = self.state.get("is_true")
        steps: list[str] = []
        if brief.get("research") and is_true is not False:
            steps.append("research")
        steps += ["ideas", "choice", "first_draft", "listening"]
        if self._revision_needed or self.state.get("revision") is not None:
            steps.append("revision")
        return steps

    def _screenplay(self) -> Screenplay | None:
        raw = self.state.get("screenplay")
        if not raw:
            return None
        return Screenplay.model_validate(raw)

    def _direction(self) -> Direction | None:
        raw = self.state.get("direction")
        if not raw:
            return None
        return Direction.model_validate(raw)

    def _shot_plan(self) -> dict[int, list[int]] | None:
        raw = self.state.get("shot_plan")
        if not raw:
            return None
        return {int(key): value for key, value in raw.items()}

    def lipsync_wanted(self) -> bool:
        brief = self.state.get("brief") or {}
        return bool(brief.get("lipsync", config.LIPSYNC)) and self.talkinghead_available and self.reaches("render")

    def sync_from_state(self) -> None:
        for name in STAGE_ORDER:
            track = self.tracks[name]
            track.enabled = self.reaches(name) and not self.is_before_start(name)
            if not self.reaches(name):
                track.status = "paused"
            elif self.is_before_start(name):
                track.status = "done"

        screenplay = self._screenplay()
        direction = self._direction()
        shot_plan = self._shot_plan()

        steps = self.write_steps()
        write_track = self.tracks["write"]
        write_track.total = len(steps)
        if screenplay is not None:
            write_track.done = len(steps)
            self._mark_disk_done(write_track)
        else:
            write_track.done = sum(1 for key in steps if self.state.get(key) is not None)

        if screenplay is not None:
            all_lines = [(s, n, line) for s, scene in enumerate(screenplay.scenes) for n, line in enumerate(scene.lines)]
            recorded = sum(1 for s, n, _ in all_lines if self.state.artifact(f"line:{s}:{n}"))
            record_track = self.tracks["record"]
            record_track.total = len(all_lines)
            record_track.done = recorded
            if len(all_lines) > 0 and recorded == len(all_lines):
                self._mark_disk_done(record_track)

            all_speakers = {line.speaker for _, _, line in all_lines}
            needed_speakers = {
                line.speaker for s, n, line in all_lines if not self.state.artifact(f"line:{s}:{n}")
            }
            missing_voices = {sp for sp in needed_speakers if not self.state.artifact(f"voice:{sp}")}
            voices_track = self.tracks["voices"]
            voices_track.total = len(all_speakers)
            voices_track.done = len(all_speakers) - len(missing_voices)
            if len(all_speakers) > 0 and len(missing_voices) == 0 and (
                recorded == len(all_lines) or any(self.state.artifact(f"voice:{sp}") for sp in all_speakers)
            ):
                self._mark_disk_done(voices_track)

            design_total = len(screenplay.characters) + len(screenplay.locations)
            design_done = sum(1 for c in screenplay.characters if self.state.artifact(f"sheet:{c.id}")) + sum(
                1 for loc in screenplay.locations if self.state.artifact(f"plate:{loc.id}")
            )
            design_track = self.tracks["design"]
            design_track.total = design_total
            design_track.done = design_done
            if design_total > 0 and design_done == design_total:
                self._mark_disk_done(design_track)

        direct_track = self.tracks["direct"]
        direct_track.total = len(screenplay.scenes) if screenplay else 1
        if direction is not None:
            direct_track.done = direct_track.total
            self._mark_disk_done(direct_track)

        if screenplay is not None and direction is not None:
            frames_total = 0
            frames_done = 0
            for s, planned in enumerate(direction.scenes):
                for n in range(len(planned.shots)):
                    frames_total += 1
                    if self.state.artifact(f"keyframe:{s}:{n}"):
                        frames_done += 1
                for still in planned.stills:
                    frames_total += 1
                    if self.state.artifact(f"still:{s}:{still.speaker}"):
                        frames_done += 1
            frames_track = self.tracks["frames"]
            frames_track.total = frames_total
            frames_track.done = frames_done
            if frames_total > 0 and frames_done == frames_total:
                self._mark_disk_done(frames_track)

        if shot_plan is not None:
            film_total = sum(len(durations) for durations in shot_plan.values())
            film_done = 0
            film_submitted = 0
            for s, durations in shot_plan.items():
                for n in range(len(durations)):
                    artifact = self.state.artifact(f"video:{s}:{n}") or {}
                    if artifact.get("path"):
                        film_done += 1
                    elif artifact.get("job_id"):
                        film_submitted += 1
            film_track = self.tracks["film"]
            film_track.total = film_total
            film_track.done = film_done
            film_track.submitted = film_submitted
            if film_total > 0 and film_done == film_total:
                self._mark_disk_done(film_track)

        lipsync_track = self.tracks["lipsync"]
        lipsync_track.enabled = self.lipsync_wanted()
        if screenplay is not None and lipsync_track.enabled:
            dialogue_pairs = [
                (s, n)
                for s, scene in enumerate(screenplay.scenes)
                if scene.kind == "dialogue"
                for n in range(len(scene.lines))
            ]
            lipsync_track.total = len(dialogue_pairs)
            lipsync_dir = self.state.file("lipsync")
            cached = 0
            for s, n in dialogue_pairs:
                mp4 = lipsync_dir / f"scene-{s:02}-line{n}.mp4"
                failed = lipsync_dir / f"scene-{s:02}-line{n}.failed"
                if (mp4.exists() and mp4.stat().st_size > 0) or failed.exists() or f"lipsync:{s}:{n}" in self._lipsynced_keys:
                    cached += 1
            lipsync_track.done = max(lipsync_track.done, cached)
            if len(dialogue_pairs) == 0:
                lipsync_track.enabled = False
            elif lipsync_track.done >= len(dialogue_pairs):
                self._mark_disk_done(lipsync_track)

        render_track = self.tracks["render"]
        scene_count = len(screenplay.scenes) if screenplay else 8
        render_track.total = scene_count + 2
        if self.state.get("output"):
            render_track.done = render_track.total
            self._mark_disk_done(render_track)
        else:
            render_done = len(self._rendered_scenes) + (1 if self._final_mix_done else 0) + (
                1 if self._voices_cleaned else 0
            )
            render_track.done = min(render_track.total, render_done)

    def _mark_disk_done(self, track: TrackState) -> None:
        if track.status == "pending":
            track.status = "done"

    def episode_headline(self) -> tuple[str, str]:
        screenplay = self._screenplay()
        if screenplay is not None:
            return f"„{screenplay.title}“", screenplay.logline
        ideas = self.state.get("ideas")
        choice = self.state.get("choice")
        if ideas and choice:
            try:
                pitches = Pitches.model_validate(ideas).pitches
                verdict = PitchVerdict.model_validate(choice)
                if pitches:
                    chosen = pitches[min(max(verdict.chosen, 0), len(pitches) - 1)]
                    return f"„{chosen.title}“ (Entwurf)", chosen.logline
            except ValidationError:
                pass
        brief = self.state.get("brief") or {}
        if brief.get("theme"):
            return "Neue Mystery-Folge", f"Vorgabe: {brief['theme']}"
        return "Neue Mystery-Folge", "Ideen, roter Faden und Drehbuch entstehen im Autorenraum ..."

    def episode_badges(self) -> list[str]:
        badges = [f"Folge {self.state.directory.name}"]
        is_true = self.state.get("is_true")
        if is_true is not None:
            badges.append("Auflösung: WAHR" if is_true else "Auflösung: FALSCH")
        screenplay = self._screenplay()
        if screenplay is not None:
            badges.append(f"{len(screenplay.characters)} Figuren")
            badges.append(f"{len(screenplay.locations)} Orte")
            badges.append(f"{len(screenplay.scenes)} Szenen")
        spoken = self.spoken_seconds()
        if spoken > 0:
            badges.append(f"{spoken / 60:.1f} min Ton")
        return badges

    def spoken_seconds(self) -> float:
        return sum(
            item.get("duration", 0.0)
            for key, item in self.state.data.get("artifacts", {}).items()
            if key.startswith("line:")
        )

    def projected_usd(self) -> float | None:
        shot_plan = self._shot_plan()
        if shot_plan is None:
            return None
        missing = sum(
            seconds
            for s, durations in shot_plan.items()
            for k, seconds in enumerate(durations)
            if not (self.state.artifact(f"video:{s}:{k}") or {}).get("path")
        )
        return self.state.total_usd + missing * config.VIDEO_USD_PER_SECOND

    def cost_display(self) -> tuple[float, float, float | None]:
        usd = self.state.total_usd
        eur = usd_to_eur(usd, config.USD_PER_EUR)
        projected = self.projected_usd()
        projected_eur = usd_to_eur(projected, config.USD_PER_EUR) if projected is not None else None
        return usd, eur, projected_eur

    def stage_start(self, stage: str) -> None:
        self.sync_from_state()
        now = self.clock()
        track = self.tracks[stage]
        if track.started_at is None:
            track.started_at = now
            track.last_item_at = now
        if track.status != "done":
            track.status = "active"
        if not track.parallel or stage == self.current_stage:
            self.current_stage = stage
        if stage in STAGE_ORDER and not track.parallel:
            self.current_stage = stage

    def stage_foreground(self, stage: str) -> None:
        self.current_stage = stage
        track = self.tracks[stage]
        if track.status != "done":
            if track.started_at is None:
                track.started_at = self.clock()
            track.status = "active"

    def stage_done(self, stage: str) -> None:
        self.sync_from_state()
        now = self.clock()
        track = self.tracks[stage]
        track.status = "done"
        if track.started_at is None:
            track.started_at = now
        track.finished_at = now
        if track.total > 0:
            track.done = track.total
        track.substep_key = ""
        track.substep_label = ""
        for wid in [wid for wid, worker in self._workers.items() if worker.stage == stage]:
            self.worker_done(wid)

    def substep(self, stage: str, key: str, label: str) -> None:
        self.sync_from_state()
        track = self.tracks[stage]
        now = self.clock()
        if track.started_at is None:
            track.started_at = now
        track.status = "active"
        track.substep_key = key
        track.substep_label = label
        track.substep_started_at = now

    def mark_revision_needed(self) -> None:
        self._revision_needed = True
        self.sync_from_state()

    def item_done(self, stage: str, key: str = "") -> None:
        now = self.clock()
        track = self.tracks[stage]
        if track.started_at is None:
            track.started_at = now
        track.completed_in_run += 1
        track.last_item_at = now
        if stage == "lipsync":
            if key:
                self._lipsynced_keys.add(key)
            upper = track.total if track.total > 0 else track.done + 1
            track.done = min(upper, track.done + 1)
            if track.status == "pending":
                track.status = "active"
        self.sync_from_state()
        if stage == "lipsync" and track.total > 0 and track.done >= track.total:
            track.status = "done"
            track.finished_at = now

    def scene_rendered(self, scene_index: int) -> None:
        self._rendered_scenes.add(scene_index)
        self.item_done("render", f"scene:{scene_index}")

    def mark_final_mix_done(self) -> None:
        self._final_mix_done = True
        self.item_done("render", "final_mix")

    def mark_voices_cleaned(self) -> None:
        self._voices_cleaned = True
        self.item_done("render", "voices_cleanup")

    def worker_start(self, worker_id: str, stage: str, label: str, detail: str = "", pool: str = "") -> None:
        now = self.clock()
        track = self.tracks.get(stage)
        if track is not None and track.status == "pending":
            track.status = "active"
            if track.started_at is None:
                track.started_at = now
                track.last_item_at = now
        self._workers[worker_id] = _WorkerRecord(
            worker_id=worker_id,
            stage=stage,
            label=label,
            detail=detail,
            pool=pool or stage,
            started_at=now,
        )
        if worker_id not in self._lane_ids:
            for n in range(len(self._lane_ids)):
                if self._lane_ids[n] is None:
                    self._lane_ids[n] = worker_id
                    break

    def worker_update(self, worker_id: str, detail: str, pool: str | None = None) -> None:
        worker = self._workers.get(worker_id)
        if worker is not None:
            worker.detail = detail
            if pool is not None:
                worker.pool = pool

    def worker_done(self, worker_id: str) -> None:
        self._workers.pop(worker_id, None)
        for n in range(len(self._lane_ids)):
            if self._lane_ids[n] == worker_id:
                waiting = next(
                    (wid for wid in self._workers if wid not in self._lane_ids),
                    None,
                )
                self._lane_ids[n] = waiting

    def worker_lanes(self, count: int = 4) -> tuple[list[WorkerView | None], int]:
        while len(self._lane_ids) < count:
            self._lane_ids.append(None)
        now = self.clock()
        for n in range(count):
            wid = self._lane_ids[n]
            if wid is not None and wid not in self._workers:
                self._lane_ids[n] = None
        for wid in self._workers:
            if wid not in self._lane_ids[:count]:
                for n in range(count):
                    if self._lane_ids[n] is None:
                        self._lane_ids[n] = wid
                        break
        lanes: list[WorkerView | None] = []
        shown = 0
        for n in range(count):
            wid = self._lane_ids[n]
            record = self._workers.get(wid) if wid is not None else None
            if record is None:
                lanes.append(None)
            else:
                shown += 1
                lanes.append(
                    WorkerView(
                        worker_id=record.worker_id,
                        stage=record.stage,
                        label=record.label,
                        detail=record.detail,
                        pool=record.pool,
                        elapsed=max(0.0, now - record.started_at),
                    )
                )
        extra = max(0, len(self._workers) - shown)
        return lanes, extra

    def active_workers(self) -> list[WorkerView]:
        now = self.clock()
        ordered = sorted(self._workers.values(), key=lambda item: item.started_at)
        return [
            WorkerView(
                worker_id=item.worker_id,
                stage=item.stage,
                label=item.label,
                detail=item.detail,
                pool=item.pool,
                elapsed=max(0.0, now - item.started_at),
            )
            for item in ordered
        ]

    def pool_count(self, pool: str) -> int:
        return sum(1 for item in self._workers.values() if item.pool == pool)

    def log(self, message: str, kind: str = "info") -> None:
        stamp = datetime.now().strftime("%H:%M:%S")
        self.logs.append(LogEntry(timestamp=stamp, kind=kind, message=message))

    def fail(self, message: str) -> None:
        self.failed_message = message
        track = self.tracks.get(self.current_stage)
        if track is not None and track.status == "active":
            track.status = "failed"
            track.finished_at = self.clock()
        self.log(message, kind="warn")

    def finish(self) -> None:
        now = self.clock()
        self.finished_at = now
        for name in STAGE_ORDER:
            if self.reaches(name) and not self.is_before_start(name):
                track = self.tracks[name]
                track.status = "done"
                if track.finished_at is None:
                    track.finished_at = now
                if track.total > 0:
                    track.done = track.total
        lipsync = self.tracks["lipsync"]
        if lipsync.enabled and lipsync.status == "active":
            lipsync.status = "done"
            lipsync.finished_at = now
            lipsync.done = lipsync.total
        self._workers.clear()
        self._lane_ids = [None] * len(self._lane_ids)
        self._display_eta = 0.0
        self._max_progress = 1.0

    def elapsed_seconds(self) -> float:
        end = self.finished_at if self.finished_at is not None else self.clock()
        return max(0.0, end - self.started_at)

    def _blended_rate(self, track: TrackState, prior_per_item: float, now: float) -> float:
        if track.completed_in_run <= 0 or track.started_at is None:
            return prior_per_item
        observed_span = max(0.1, (track.last_item_at or now) - track.started_at)
        return (prior_per_item * 2.0 + observed_span) / (2.0 + track.completed_in_run)

    def _batch_remaining(self, track: TrackState, missing: int, prior_per_item: float, now: float) -> float:
        if not track.enabled or track.status == "done" or missing <= 0:
            return 0.0
        rate = self._blended_rate(track, prior_per_item, now)
        expected = missing * rate
        if track.status != "active":
            return expected
        anchor = track.last_item_at or track.started_at or now
        in_flight_elapsed = max(0.0, now - anchor)
        step_window = min(expected, max(rate, prior_per_item))
        return max(0.0, expected - step_window) + smooth_remaining(step_window, in_flight_elapsed)

    def stage_remaining_seconds(self, stage: str) -> float:
        if self.finished_at is not None:
            return 0.0
        now = self.clock()
        track = self.tracks[stage]
        if not track.enabled or track.status in ("done", "paused"):
            return 0.0

        screenplay = self._screenplay()
        direction = self._direction()
        shot_plan = self._shot_plan()

        if stage == "write":
            if screenplay is not None:
                return 0.0
            total = 0.0
            for key in self.write_steps():
                if self.state.get(key) is not None:
                    continue
                expected = WRITE_STEP_SECONDS.get(key, 40.0)
                if track.status == "active" and track.substep_key == key and track.substep_started_at is not None:
                    total += smooth_remaining(expected, now - track.substep_started_at)
                else:
                    total += expected
            return total

        if stage == "voices":
            missing = max(0, track.total - track.done) if screenplay is not None else 3
            if missing == 0:
                return 0.0
            waves = math.ceil(missing / 4)
            expected = waves * 18.0
            return smooth_remaining(expected, track.elapsed(now)) if track.status == "active" else expected

        if stage == "record":
            missing = max(0, track.total - track.done) if screenplay is not None else 16
            return self._batch_remaining(track, missing, 1.2, now)

        if stage == "direct":
            if direction is not None:
                return 0.0
            return smooth_remaining(35.0, track.elapsed(now)) if track.status == "active" else 35.0

        if stage == "design":
            missing = max(0, track.total - track.done) if screenplay is not None else 6
            return self._batch_remaining(track, missing, 5.5, now)

        if stage == "frames":
            if direction is not None:
                missing = max(0, track.total - track.done)
            elif screenplay is not None:
                missing = sum(3 for sc in screenplay.scenes)
            else:
                missing = 26
            return self._batch_remaining(track, missing, 10.0, now)

        if stage == "film":
            if shot_plan is not None:
                missing = max(0, track.total - track.done)
            else:
                missing = 22
            if missing == 0:
                return 0.0
            expected = 45.0 + missing * 1.5
            return smooth_remaining(expected, track.elapsed(now)) if track.status == "active" else expected

        if stage == "lipsync":
            if not track.enabled:
                return 0.0
            if screenplay is not None:
                missing = max(0, track.total - track.done)
                dialogue_seconds = sum(
                    (self.state.artifact(f"line:{s}:{n}") or {}).get("duration", 4.5) + 0.65
                    for s, scene in enumerate(screenplay.scenes)
                    if scene.kind == "dialogue"
                    for n in range(len(scene.lines))
                )
                avg_line_seconds = (dialogue_seconds / max(track.total, 1)) if track.total > 0 else 5.0
                prior = max(45.0, avg_line_seconds * 14.0)
            else:
                missing = 6
                prior = 60.0
            return self._batch_remaining(track, missing, prior, now)

        if stage == "render":
            scene_count = len(screenplay.scenes) if screenplay is not None else 8
            missing_scenes = max(0, scene_count - len(self._rendered_scenes))
            scenes_time = self._batch_remaining(track, missing_scenes, 20.0, now) if missing_scenes > 0 else 0.0
            mix_time = 0.0 if self._final_mix_done else (
                smooth_remaining(40.0, now - (track.substep_started_at or now))
                if track.substep_key == "final_mix"
                else 40.0
            )
            return scenes_time + mix_time

        return 0.0

    def eta_seconds(self) -> float:
        if self.finished_at is not None:
            return 0.0
        rem_write = self.stage_remaining_seconds("write")
        rem_serial = (
            self.stage_remaining_seconds("voices")
            + self.stage_remaining_seconds("record")
            + self.stage_remaining_seconds("direct")
        )
        rem_design = self.stage_remaining_seconds("design")
        pre_frames = max(rem_serial, rem_design) if self.reaches("design") else rem_serial
        rem_frames = self.stage_remaining_seconds("frames")
        rem_film = self.stage_remaining_seconds("film")
        rem_lipsync = self.stage_remaining_seconds("lipsync")
        overlap_window = (
            rem_frames + rem_film if self.tracks["lipsync"].status == "active" else 0.15 * rem_frames + rem_film
        )
        lipsync_spill = max(0.0, rem_lipsync - overlap_window)
        rem_render = self.stage_remaining_seconds("render")
        return max(0.0, rem_write + pre_frames + rem_frames + rem_film + lipsync_spill + rem_render)

    def display_eta_seconds(self) -> float:
        raw = self.eta_seconds()
        if self.finished_at is not None:
            return 0.0
        now = self.clock()
        if self._display_eta is None or self._display_eta_at is None:
            self._display_eta = raw
            self._display_eta_at = now
            return raw
        dt = max(0.0, now - self._display_eta_at)
        self._display_eta_at = now
        projected = max(0.0, self._display_eta - dt)
        alpha = min(1.0, 0.18 + dt * 0.08)
        self._display_eta = projected + (raw - projected) * alpha
        return max(0.0, self._display_eta)

    def _track_smooth_fraction(self, name: str) -> float:
        track = self.tracks[name]
        if track.status == "done":
            return 1.0
        now = self.clock()
        if name == "write":
            steps = self.write_steps()
            if not steps:
                return 1.0
            total_expected = sum(WRITE_STEP_SECONDS.get(key, 40.0) for key in steps)
            done_weight = 0.0
            for key in steps:
                weight = WRITE_STEP_SECONDS.get(key, 40.0)
                if self.state.get(key) is not None:
                    done_weight += weight
                elif track.status == "active" and track.substep_key == key and track.substep_started_at is not None:
                    rem = smooth_remaining(weight, now - track.substep_started_at)
                    done_weight += max(0.0, weight - rem)
            return min(0.99, done_weight / max(total_expected, 1.0))

        if track.total > 0:
            base = track.done / track.total
            if track.status == "active" and track.done < track.total:
                in_flight = min(track.total - track.done, max(1, len([w for w in self._workers.values() if w.stage == name])))
                anchor = track.last_item_at or track.started_at or now
                partial = min(0.85, max(0.0, now - anchor) / 30.0) * (in_flight / track.total)
                return min(0.99, base + partial)
            return min(1.0, base)

        if track.status == "active":
            rem = self.stage_remaining_seconds(name)
            elapsed = track.elapsed(now)
            if elapsed + rem > 0:
                return min(0.95, elapsed / (elapsed + rem))
        return 0.0

    def overall_progress(self) -> float:
        if self.finished_at is not None:
            return 1.0
        active_names = [
            name
            for name in [*STAGE_ORDER, "lipsync"]
            if self.tracks[name].enabled
        ]
        if not active_names:
            return 1.0
        total_weight = sum(TRACK_WEIGHTS[name] for name in active_names)
        earned = sum(TRACK_WEIGHTS[name] * self._track_smooth_fraction(name) for name in active_names)
        raw = min(0.995, max(0.0, earned / max(total_weight, 1.0)))
        self._max_progress = max(self._max_progress, raw)
        return self._max_progress

    def scheduled_stages(self) -> list[str]:
        return [name for name in STAGE_ORDER if self.reaches(name) and not self.is_before_start(name)]

    def stage_position(self) -> tuple[int, int, str]:
        scheduled = [name for name in STAGE_ORDER if self.reaches(name)]
        total = len(scheduled)
        current = self.current_stage if self.current_stage in scheduled else scheduled[0]
        index = scheduled.index(current) + 1
        return index, total, self.tracks[current].label

    def next_foreground_stage(self) -> str | None:
        for name in STAGE_ORDER:
            if not self.reaches(name) or self.is_before_start(name):
                continue
            track = self.tracks[name]
            if track.status == "pending" and name != self.current_stage:
                return name
        return None

    def whats_next(self) -> list[str]:
        if self.finished_at is not None:
            output = self.state.get("output")
            if output:
                return [f"Fertige Folge bereit unter {self.state.file(output)}"]
            return ["Fortsetzen mit: uv run xfaktor"]

        items: list[str] = []
        current = self.tracks.get(self.current_stage)
        screenplay = self._screenplay()
        direction = self._direction()
        shot_plan = self._shot_plan()

        if self.current_stage == "write" and screenplay is None:
            steps = self.write_steps()
            remaining_steps = [key for key in steps if self.state.get(key) is None and key != (current.substep_key if current else "")]
            write_descriptions = {
                "research": "Echte Fälle per Websuche recherchieren (Sonnet 5.5)",
                "ideas": f"{config.PITCH_COUNT} Story-Ideen aus den Zutaten entwerfen (Fable 5.2)",
                "choice": "Enden raten und die Idee mit der größten Überraschung wählen (Opus 5.5)",
                "first_draft": "Bauplan und Drehbuch frei schreiben (Fable 5.2)",
                "listening": "Produktionsfassung, Ende raten und blinde Hörprobe (Sonnet 5.5, Opus 5.5)",
                "revision": "Zweite Fassung nach der Hörprobe (Fable 5.2)",
            }
            for key in remaining_steps[:2]:
                items.append(write_descriptions[key])
        elif self.current_stage == "frames" and current is not None and current.total > current.done:
            left = current.total - current.done
            items.append(f"Noch {left} Szenenbilder erzeugen und per Sonnet prüfen")
        elif self.current_stage == "render" and current is not None:
            lipsync = self.tracks["lipsync"]
            if lipsync.enabled and lipsync.status != "done" and lipsync.total > lipsync.done:
                items.append(f"Noch {lipsync.total - lipsync.done} Dialogzeilen synchronisieren, dann Szenenschnitt")
            elif not self._final_mix_done:
                items.append("1080p-Endmischung mit Musik-Ducking, Titelkarten, Filmkorn & -16 LUFS")
            elif not self._voices_cleaned:
                items.append("Temporäre ElevenLabs-Stimmen aufräumen")

        current_idx = STAGE_ORDER.index(self.current_stage) if self.current_stage in STAGE_ORDER else 0
        for stage in STAGE_ORDER[current_idx + 1 :]:
            if not self.reaches(stage):
                break
            track = self.tracks[stage]
            if track.status == "done":
                continue
            items.append(self._describe_upcoming_stage(stage, screenplay, direction, shot_plan))
            if len(items) >= 4:
                break

        if self.stop_after != "render":
            stop_label = self.tracks[self.stop_after].label
            items.append(f"Halt nach Stufe '{stop_label}' (--stop-after {self.stop_after})")

        if not items:
            items.append("Abschluss und Speichern der fertigen Folge")
        return items[:4]

    def _describe_upcoming_stage(
        self,
        stage: str,
        screenplay: Screenplay | None,
        direction: Direction | None,
        shot_plan: dict[int, list[int]] | None,
    ) -> str:
        track = self.tracks[stage]
        if stage == "voices":
            if screenplay is not None and track.total > 0:
                return f"Stimmen: {track.total - track.done} Figurenstimmen bei ElevenLabs anlegen"
            return "Stimmen: Eigene Stimme pro Figur entwerfen"
        if stage == "record":
            if screenplay is not None and track.total > 0:
                return f"Aufnahmen: {track.total - track.done} Zeilen einsprechen & Längen messen"
            return "Aufnahmen: Alle Zeilen mit Eleven v4 einsprechen"
        if stage == "direct":
            if screenplay is not None:
                return f"Regie: Einstellungen & Bildseiten für {len(screenplay.scenes)} Szenen planen"
            return "Regie: Shot-Liste und Dialog-Positionen planen"
        if stage == "design":
            if track.status == "active":
                return f"Ausstattung: läuft bereits parallel ({track.done}/{track.total} Referenzen)"
            if screenplay is not None:
                return f"Ausstattung: {len(screenplay.characters)} Figuren-Sheets & {len(screenplay.locations)} Ortsbilder"
            return "Ausstattung: Character Sheets & Ortsbilder erzeugen"
        if stage == "frames":
            if direction is not None:
                keyframes = sum(len(sc.shots) for sc in direction.scenes)
                stills = sum(len(sc.stills) for sc in direction.scenes)
                return f"Szenenbilder: {keyframes} Keyframes & {stills} Dialog-Stills mit Prüfung"
            return "Szenenbilder: Keyframes & Sprecher-Stills erzeugen"
        if stage == "film":
            if shot_plan is not None:
                clips = sum(len(d) for d in shot_plan.values())
                seconds = sum(sum(d) for d in shot_plan.values())
                projected = self.projected_usd()
                cost_hint = f", Gesamtprognose ~{usd_to_eur(projected, config.USD_PER_EUR):.2f} €" if projected else ""
                return f"B-Roll-Dreh: {clips} Clips ({seconds}s Video{cost_hint})"
            return "B-Roll-Dreh: Bewegte 360p-Clips mit Atmo-Ton"
        if stage == "render":
            scenes = len(screenplay.scenes) if screenplay is not None else 8
            return f"Endschnitt: {scenes} Szenen + Auflösung in 1080p mischen"
        return f"{track.label}: {track.subtitle}"

    def scene_cells(self) -> list[SceneCell]:
        screenplay = self._screenplay()
        if screenplay is None:
            return []
        direction = self._direction()
        shot_plan = self._shot_plan()
        places = {loc.id: loc.name for loc in screenplay.locations}
        lipsync_on = self.tracks["lipsync"].enabled
        lipsync_dir = self.state.file("lipsync")
        episode_done = bool(self.state.get("output"))

        cells: list[SceneCell] = []
        for s, scene in enumerate(screenplay.scenes):
            audio_total = len(scene.lines)
            audio_done = sum(1 for n in range(audio_total) if self.state.artifact(f"line:{s}:{n}"))

            if direction is not None and s < len(direction.scenes):
                planned = direction.scenes[s]
                frames_total = len(planned.shots) + len(planned.stills)
                frames_done = sum(1 for n in range(len(planned.shots)) if self.state.artifact(f"keyframe:{s}:{n}")) + sum(
                    1 for st in planned.stills if self.state.artifact(f"still:{s}:{st.speaker}")
                )
            else:
                frames_total = 3 if scene.kind == "dialogue" else 2
                frames_done = 0

            if shot_plan is not None and s in shot_plan:
                video_total = len(shot_plan[s])
            else:
                video_total = 1 if scene.kind == "dialogue" else 2
            video_done = 0
            video_active = 0
            for n in range(video_total):
                artifact = self.state.artifact(f"video:{s}:{n}") or {}
                if artifact.get("path"):
                    video_done += 1
                elif artifact.get("job_id"):
                    video_active += 1

            lipsync_total = len(scene.lines) if (scene.kind == "dialogue" and lipsync_on) else 0
            lipsync_done = 0
            if lipsync_total > 0:
                for n in range(lipsync_total):
                    mp4 = lipsync_dir / f"scene-{s:02}-line{n}.mp4"
                    failed = lipsync_dir / f"scene-{s:02}-line{n}.failed"
                    if (
                        (mp4.exists() and mp4.stat().st_size > 0)
                        or failed.exists()
                        or f"lipsync:{s}:{n}" in self._lipsynced_keys
                    ):
                        lipsync_done += 1

            cells.append(
                SceneCell(
                    number=s + 1,
                    kind=scene.kind,
                    location_name=places.get(scene.location, scene.location),
                    audio_done=audio_done,
                    audio_total=audio_total,
                    frames_done=frames_done,
                    frames_total=frames_total,
                    video_done=video_done,
                    video_active=video_active,
                    video_total=video_total,
                    lipsync_done=lipsync_done,
                    lipsync_total=lipsync_total,
                    lipsync_enabled=lipsync_total > 0,
                    rendered=episode_done or (s in self._rendered_scenes),
                )
            )
        return cells
