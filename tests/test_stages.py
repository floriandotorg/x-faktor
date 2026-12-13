import asyncio
from pathlib import Path

import pytest

from xfaktor.pipeline import STAGES, Pipeline
from xfaktor.state import EpisodeState


def staged(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failing: str = "") -> tuple[Pipeline, list[str]]:
    for key in ("ANTHROPIC_API_KEY", "OPENROUTER_API_KEY", "ELEVENLABS_API_KEY"):
        monkeypatch.setenv(key, "test")
    instance = Pipeline(EpisodeState(tmp_path / "folge"))
    events: list[str] = []

    def stage(name: str):
        async def step() -> None:
            events.append(f"{name} start")
            await asyncio.sleep(0.02)
            if name == failing:
                raise RuntimeError(f"{name} kaputt")
            events.append(f"{name} end")

        return step

    for name in STAGES:
        setattr(instance, name, stage(name))
    return instance, events


async def run_and_close(instance: Pipeline, stop_after: str) -> None:
    try:
        await instance.run(stop_after)
    finally:
        await instance.close()


def test_design_runs_alongside_voices_record_and_direct(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    instance, events = staged(tmp_path, monkeypatch)

    asyncio.run(run_and_close(instance, "render"))

    assert events.index("design start") < events.index("voices end")
    assert events.index("design end") < events.index("frames start")
    assert events.index("direct end") < events.index("frames start")
    assert all(f"{name} end" in events for name in STAGES)
    assert events.count("design start") == 1


def test_design_waits_when_the_run_stops_before_it(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    instance, events = staged(tmp_path, monkeypatch)

    asyncio.run(run_and_close(instance, "record"))

    assert "design start" not in events
    assert "record end" in events


def test_failed_stage_lets_paid_design_finish(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    instance, events = staged(tmp_path, monkeypatch, failing="voices")

    with pytest.raises(RuntimeError, match="voices kaputt"):
        asyncio.run(run_and_close(instance, "render"))

    assert "design end" in events
    assert "record start" not in events
