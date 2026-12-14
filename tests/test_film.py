import asyncio
from pathlib import Path
from unittest.mock import AsyncMock

import httpx
import pytest

from xfaktor.models import Direction, SceneDirection, Shot
from xfaktor.openrouter import VideoRejected
from xfaktor.pipeline import Pipeline
from xfaktor.state import EpisodeState

MOTION = "The tentacle drags him across the floor."


def film_pipeline(tmp_path: Path, monkeypatch, outcomes: list[BaseException | None]) -> tuple[Pipeline, list[str], list[Path]]:
    monkeypatch.setattr("xfaktor.retry.asyncio.sleep", AsyncMock())
    pipeline = object.__new__(Pipeline)
    pipeline.state = EpisodeState(tmp_path / "folge")
    shot = Shot(visible_characters=[], keyframe="k", motion=MOTION, ambience="wet slithering.")
    pipeline.state.set("direction", Direction(scenes=[SceneDirection(staging=[], shots=[shot], stills=[])]).model_dump())
    pipeline.state.set("shot_plan", {"0": [3]})
    pipeline.state.set_artifact("keyframe:0:0", {"path": "images/keyframe-00-00.jpg"})
    pipeline.video_slots = asyncio.Semaphore(1)
    prompts: list[str] = []
    stills: list[Path] = []
    remaining = list(outcomes)

    async def submit(prompt: str, first_frame: Path, seconds: int) -> str:
        prompts.append(prompt)
        return f"job-{len(prompts)}"

    async def wait(job_id: str, target: Path) -> float:
        outcome = remaining.pop(0)
        if outcome is not None:
            raise outcome
        return 0.1

    async def still(image: Path, seconds: float, target: Path) -> None:
        stills.append(target)

    pipeline.openrouter = AsyncMock()
    pipeline.openrouter.submit_video.side_effect = submit
    pipeline.openrouter.wait_for_video.side_effect = wait
    monkeypatch.setattr("xfaktor.render.still_clip", still)
    return pipeline, prompts, stills


def test_a_rejected_shot_is_filmed_again_with_a_calm_prompt(tmp_path: Path, monkeypatch) -> None:
    rejected = VideoRejected("failed")
    pipeline, prompts, stills = film_pipeline(tmp_path, monkeypatch, [rejected, rejected, None])
    asyncio.run(pipeline.film())

    assert [MOTION.rstrip(".") in prompt for prompt in prompts] == [True, True, False]
    assert stills == []
    assert pipeline.state.artifact("video:0:0") == {"job_id": "job-3", "path": "video/shot-00-00.mp4", "fallback": "calm"}


def test_a_shot_the_provider_never_films_becomes_a_moving_still(tmp_path: Path, monkeypatch) -> None:
    rejected = VideoRejected("failed")
    pipeline, prompts, stills = film_pipeline(tmp_path, monkeypatch, [rejected] * 4)
    asyncio.run(pipeline.film())

    assert len(prompts) == 4
    assert stills == [pipeline.state.file("video/shot-00-00.mp4")]
    assert pipeline.state.artifact("video:0:0") == {"path": "video/shot-00-00.mp4", "fallback": "still"}
    assert any(log.kind == "warn" and "Standbild" in log.message for log in pipeline.ui.tracker.logs)


def test_network_errors_stop_the_stage_instead_of_degrading_the_shot(tmp_path: Path, monkeypatch) -> None:
    outage = httpx.ConnectError("offline")
    pipeline, prompts, stills = film_pipeline(tmp_path, monkeypatch, [outage] * 3)
    with pytest.raises(RuntimeError, match="film"):
        asyncio.run(pipeline.film())

    assert stills == []
    assert all(MOTION.rstrip(".") in prompt for prompt in prompts)
    assert not (pipeline.state.artifact("video:0:0") or {}).get("path")
