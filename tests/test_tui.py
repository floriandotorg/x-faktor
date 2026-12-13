from pathlib import Path

from factories import dialogue, narration, screenplay

from xfaktor.models import Direction, Position, SceneDirection, Shot, Still
from xfaktor.progress import ProductionTracker, format_clock
from xfaktor.state import EpisodeState
from xfaktor.tui import render_text


class FakeClock:
    def __init__(self, now: float = 1000.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def sample_direction() -> Direction:
    shot = Shot(visible_characters=[], keyframe="k", motion="m", ambience="a")
    master = Shot(visible_characters=["anna", "bert"], keyframe="k", motion="m", ambience="a")
    staging = [
        Position(character="anna", side="left", placement="left"),
        Position(character="bert", side="right", placement="right"),
    ]
    stills = [Still(speaker="anna", framing="f"), Still(speaker="bert", framing="f")]
    return Direction(
        scenes=[
            SceneDirection(staging=[], shots=[shot, shot], stills=[]),
            SceneDirection(staging=staging, shots=[master], stills=stills),
        ]
    )


def populated_state(tmp_path: Path, lipsync: bool = True) -> EpisodeState:
    state = EpisodeState(tmp_path / "2026-12-13-1640-abcd")
    episode = screenplay(
        [
            narration("Es geschah an einem regnerischen Dienstag."),
            dialogue([("anna", "Haben Sie das gehört?"), ("bert", "Da war niemand.")]),
        ]
    ).model_copy(update={"title": "Das offene Fenster", "logline": "Ein Fenster schließt sich nur von außen."})
    state.set("brief", {"theme": "", "research": False, "lipsync": lipsync})
    state.set("is_true", True)
    state.set("screenplay", episode.model_dump())
    state.set("direction", sample_direction().model_dump())
    state.set("shot_plan", {"0": [5, 5], "1": [4]})
    state.set_artifact("line:0:0", {"path": "audio/line-00-00.mp3", "duration": 9.0})
    state.set_artifact("line:1:0", {"path": "audio/line-01-00.mp3", "duration": 3.2})
    state.set_artifact("line:1:1", {"path": "audio/line-01-01.mp3", "duration": 2.8})
    state.set_artifact("sheet:anna", {"path": "images/sheet-anna.jpg", "attempts": 1, "issue": ""})
    state.set_artifact("sheet:bert", {"path": "images/sheet-bert.jpg", "attempts": 1, "issue": ""})
    state.set_artifact("plate:laden", {"path": "images/plate-laden.jpg", "attempts": 1, "issue": ""})
    state.add_cost("write", "first_draft:0", 0.85)
    state.add_cost("record", "lines", 0.15)
    return state


def test_format_clock_handles_seconds_and_hours() -> None:
    assert format_clock(0) == "00:00"
    assert format_clock(65.4) == "01:05"
    assert format_clock(3661) == "1:01:01"


def test_fresh_episode_starts_at_zero_and_scopes_to_stop_after(tmp_path: Path) -> None:
    clock = FakeClock()
    state = EpisodeState(tmp_path / "folge")
    state.set("brief", {"theme": "Leuchtturm", "research": False, "lipsync": True})

    full = ProductionTracker(state, stop_after="render", clock=clock, talkinghead_available=True)
    write_only = ProductionTracker(state, stop_after="write", clock=clock, talkinghead_available=True)

    assert full.overall_progress() == 0.0
    assert write_only.overall_progress() == 0.0
    assert write_only.eta_seconds() < full.eta_seconds() * 0.4
    assert any("stop-after write" in item for item in write_only.whats_next())


def test_eta_counts_down_smoothly_and_keeps_positive_tail_on_slow_call(tmp_path: Path) -> None:
    clock = FakeClock()
    state = EpisodeState(tmp_path / "folge")
    tracker = ProductionTracker(state, stop_after="write", clock=clock, talkinghead_available=False)

    tracker.stage_start("write")
    tracker.substep("write", "ideas", "6 Ideen entwerfen")
    eta_start = tracker.eta_seconds()

    clock.advance(20.0)
    eta_mid = tracker.eta_seconds()
    assert eta_mid < eta_start

    clock.advance(300.0)
    eta_overtime = tracker.eta_seconds()
    assert 0.0 < eta_overtime < eta_mid


def test_parallel_design_does_not_double_count_pre_frames_eta(tmp_path: Path) -> None:
    clock = FakeClock()
    state = EpisodeState(tmp_path / "folge")
    episode = screenplay([narration(), dialogue([("anna", "Hallo"), ("bert", "Tag")])])
    state.set("screenplay", episode.model_dump())

    tracker = ProductionTracker(state, stop_after="design", clock=clock, talkinghead_available=False)
    eta_with_parallel_design = tracker.eta_seconds()

    for character in episode.characters:
        state.set_artifact(f"sheet:{character.id}", {"path": "x"})
    for location in episode.locations:
        state.set_artifact(f"plate:{location.id}", {"path": "x"})
    tracker.sync_from_state()
    eta_without_design = tracker.eta_seconds()

    assert eta_with_parallel_design < eta_without_design + 15.0


def test_resumed_state_populates_counts_storyboard_and_monotonic_progress(tmp_path: Path) -> None:
    clock = FakeClock()
    state = populated_state(tmp_path, lipsync=False)
    tracker = ProductionTracker(state, stop_after="render", clock=clock, talkinghead_available=False)

    initial_progress = tracker.overall_progress()
    assert 0.2 < initial_progress < 0.8

    frames_track = tracker.tracks["frames"]
    assert frames_track.total == 5
    assert frames_track.done == 0

    tracker.stage_start("frames")
    state.set_artifact("keyframe:0:0", {"path": "images/keyframe-00-00.jpg", "attempts": 1, "issue": ""})
    clock.advance(8.0)
    tracker.item_done("frames", "keyframe:0:0")

    after_one = tracker.overall_progress()
    assert after_one > initial_progress

    cells = tracker.scene_cells()
    assert len(cells) == 2
    assert cells[0].audio_done == 1 and cells[0].audio_total == 1
    assert cells[0].frames_done == 1 and cells[0].frames_total == 2
    assert cells[1].kind == "dialogue"
    assert cells[1].frames_total == 3

    tracker.finish()
    assert tracker.overall_progress() == 1.0
    assert tracker.eta_seconds() == 0.0


def test_lipsync_eta_respects_brief_and_talkinghead_availability(tmp_path: Path) -> None:
    clock = FakeClock()
    state_with = populated_state(tmp_path / "a", lipsync=True)
    state_without = populated_state(tmp_path / "b", lipsync=False)

    with_sync = ProductionTracker(state_with, stop_after="render", clock=clock, talkinghead_available=True)
    no_binary = ProductionTracker(state_with, stop_after="render", clock=clock, talkinghead_available=False)
    disabled = ProductionTracker(state_without, stop_after="render", clock=clock, talkinghead_available=True)

    assert with_sync.tracks["lipsync"].enabled
    assert not no_binary.tracks["lipsync"].enabled
    assert not disabled.tracks["lipsync"].enabled
    assert with_sync.eta_seconds() > disabled.eta_seconds()


def test_workers_slots_and_whats_next_reflect_live_activity(tmp_path: Path) -> None:
    clock = FakeClock()
    state = populated_state(tmp_path, lipsync=True)
    tracker = ProductionTracker(state, stop_after="render", clock=clock, talkinghead_available=True)

    tracker.stage_start("frames")
    tracker.worker_start("img:0", "frames", "keyframe:00:00", "Generiere 1K", pool="image")
    tracker.worker_start("img:1", "frames", "still:01:anna", "Bildprüfung · Sonnet", pool="check")
    clock.advance(12.0)

    workers = tracker.active_workers()
    assert len(workers) == 2
    assert workers[0].elapsed == 12.0
    assert tracker.pool_count("image") == 1
    assert tracker.pool_count("check") == 1

    next_items = tracker.whats_next()
    assert any("B-Roll-Dreh" in item and "3 Clips" in item for item in next_items)
    assert any("Endschnitt" in item for item in next_items)

    tracker.worker_done("img:0")
    assert tracker.pool_count("image") == 0


def test_dashboard_renders_cleanly_across_sizes_without_em_or_en_dashes(tmp_path: Path) -> None:
    clock = FakeClock()
    fresh = EpisodeState(tmp_path / "fresh")
    fresh.set("brief", {"theme": "Das Radio im Keller", "research": True, "lipsync": True})
    fresh.set("ingredients", ["Nachtschicht", "Kassette"])
    fresh_tracker = ProductionTracker(fresh, stop_after="render", clock=clock, talkinghead_available=True)
    fresh_tracker.stage_start("write")
    fresh_tracker.substep("write", "ideas", "6 Ideen entwerfen")
    fresh_tracker.worker_start("w", "write", "6 Ideen", "Fable 5.2", pool="llm")
    fresh_tracker.log("Recherche abgeschlossen", kind="done")

    writers_view = render_text(fresh_tracker, width=120, height=36)
    assert "X-FAKTOR" in writers_view
    assert "Ideen" in writers_view
    assert "Als Nächstes" in writers_view
    assert "\u2014" not in writers_view
    assert "\u2013" not in writers_view

    state = populated_state(tmp_path / "full", lipsync=True)
    tracker = ProductionTracker(state, stop_after="render", clock=clock, talkinghead_available=True)
    tracker.stage_start("frames")
    tracker.worker_start("img:0", "frames", "keyframe:00:01", "Generiere 1K", pool="image")
    tracker.log("Bildprüfung Versuch 1: Hand unklar", kind="retry")

    for width, height in [(140, 42), (110, 30), (80, 24), (90, 18)]:
        rendered = render_text(tracker, width=width, height=height)
        lines = rendered.splitlines()
        assert len(lines) <= height
        assert "Das offene Fenster" in rendered
        assert "\u2014" not in rendered
        assert "\u2013" not in rendered


def test_pipeline_drives_ui_through_parallel_design_and_completion(tmp_path: Path, monkeypatch) -> None:
    import asyncio
    from xfaktor.pipeline import STAGES, Pipeline
    from xfaktor.tui import ProductionUI

    for key in ("ANTHROPIC_API_KEY", "OPENROUTER_API_KEY", "ELEVENLABS_API_KEY"):
        monkeypatch.setenv(key, "test")

    clock = FakeClock()
    state = populated_state(tmp_path, lipsync=False)
    tracker = ProductionTracker(state, stop_after="render", clock=clock, talkinghead_available=False)
    ui = ProductionUI(tracker)
    pipeline = Pipeline(state, ui=ui)

    snapshots: list[tuple[str, str]] = []

    def stub(name: str):
        async def step() -> None:
            clock.advance(5.0)
            await asyncio.sleep(0.01)
            snapshots.append((name, tracker.tracks["design"].status))

        return step

    for name in STAGES:
        setattr(pipeline, name, stub(name))

    async def execute() -> None:
        try:
            await pipeline.run("render")
        finally:
            await pipeline.close()

    asyncio.run(execute())

    assert tracker.overall_progress() == 1.0
    assert tracker.eta_seconds() == 0.0
    assert all(tracker.tracks[name].status == "done" for name in STAGES)
    assert any(stage in ("voices", "record", "direct") and design_state in ("active", "done") for stage, design_state in snapshots)


def test_run_demo_completes_without_api_calls() -> None:
    import asyncio
    from xfaktor.tui import run_demo

    asyncio.run(run_demo(step_delay=0.0))


def test_worker_lanes_keep_running_tasks_pinned_without_row_jumping(tmp_path: Path) -> None:
    clock = FakeClock()
    tracker = ProductionTracker(EpisodeState(tmp_path / "folge"), clock=clock, talkinghead_available=False)
    tracker.worker_start("a", "frames", "keyframe:00:00", "Generiere")
    tracker.worker_start("b", "frames", "keyframe:00:01", "Generiere")

    lanes, extra = tracker.worker_lanes(4)
    assert [slot.worker_id if slot else None for slot in lanes] == ["a", "b", None, None]
    assert extra == 0

    tracker.worker_done("a")
    lanes_after_a, _ = tracker.worker_lanes(4)
    assert [slot.worker_id if slot else None for slot in lanes_after_a] == [None, "b", None, None]

    tracker.worker_start("c", "frames", "keyframe:00:02", "Generiere")
    lanes_after_c, _ = tracker.worker_lanes(4)
    assert [slot.worker_id if slot else None for slot in lanes_after_c] == ["c", "b", None, None]

    for n in range(5):
        tracker.worker_start(f"x{n}", "frames", f"extra:{n}", "Generiere")
    lanes_full, extra_full = tracker.worker_lanes(4)
    assert all(slot is not None for slot in lanes_full)
    assert lanes_full[1].worker_id == "b"
    assert extra_full == 3


def test_dashboard_row_coordinates_never_jump_across_lifecycle(tmp_path: Path) -> None:
    clock = FakeClock()
    fresh = EpisodeState(tmp_path / "fresh")
    t_write = ProductionTracker(fresh, stop_after="render", clock=clock, talkinghead_available=True)
    t_write.stage_start("write")
    frame_empty = render_text(t_write, width=120, height=34).splitlines()

    t_write.substep("write", "ideas", "6 Ideen")
    t_write.worker_start("w1", "write", "6 Ideen", "Fable 5.2")
    t_write.log("Start", kind="info")
    frame_writing = render_text(t_write, width=120, height=34).splitlines()

    state = populated_state(tmp_path / "full", lipsync=True)
    t_busy = ProductionTracker(state, stop_after="render", clock=clock, talkinghead_available=True)
    t_busy.stage_start("frames")
    for n in range(7):
        t_busy.worker_start(f"i{n}", "frames", f"keyframe:00:0{n}", "Generiere 1K", pool="image")
        t_busy.log(f"Ereignis {n}", kind="info")
    frame_busy = render_text(t_busy, width=120, height=34).splitlines()

    t_busy.finish()
    frame_done = render_text(t_busy, width=120, height=34).splitlines()

    assert len(frame_empty) == len(frame_writing) == len(frame_busy) == len(frame_done)

    def row_of(lines: list[str], needle: str) -> int:
        for n, line in enumerate(lines):
            if needle in line:
                return n
        raise AssertionError(f"{needle} missing")

    assert row_of(frame_empty, "Ablauf") == row_of(frame_writing, "Ablauf") == row_of(frame_busy, "Ablauf") == row_of(frame_done, "Ablauf")
    assert row_of(frame_empty, "Protokoll") == row_of(frame_writing, "Protokoll") == row_of(frame_busy, "Protokoll") == row_of(frame_done, "Protokoll")



