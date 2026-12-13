import asyncio
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from factories import narration, screenplay

from xfaktor import prompts
from xfaktor.models import ImageCheck
from xfaktor.pipeline import Pipeline
from xfaktor.state import EpisodeState


@pytest.mark.parametrize("accepted", [False, True])
def test_frame_checks_keep_details_and_report_one_outcome_per_attempt(tmp_path: Path, monkeypatch, accepted) -> None:
    pipeline = object.__new__(Pipeline)
    pipeline.state = EpisodeState(tmp_path / "folge")
    pipeline.state.set_artifact("plate:laden", {"path": "plate.jpg"})
    pipeline.openrouter = AsyncMock()
    pipeline.openrouter.image.return_value = 0.1
    pipeline.image_slots = asyncio.Semaphore(1)
    monkeypatch.setattr("xfaktor.pipeline.claude_image", lambda path: {})
    rejected = ImageCheck(ok=False, issue="Missing secret object", category="Motiv")
    final = ImageCheck(ok=True, issue="") if accepted else rejected
    pipeline.ask = AsyncMock(side_effect=[(check, 0.01) for check in (rejected, rejected, final)])
    scene = narration()
    location = screenplay([scene]).locations[0]
    asyncio.run(pipeline.scene_image(2, 1, "Close-up of a hand.", scene, location, []))

    prompt = pipeline.openrouter.image.call_args.args[0]
    checker = pipeline.ask.call_args.args[3]
    assert prompts.UNREFERENCED_FRAME in prompt
    assert prompts.UNREFERENCED_FRAME in str(checker)
    assert "Missing secret object" in prompt
    assert "No people should be in this frame" not in str(checker)
    logs = list(pipeline.ui.tracker.logs)
    assert len(logs) == 3
    assert all("Szene 3" in log.message and "Bild 2" in log.message for log in logs)
    assert all("secret" not in log.message for log in logs)
    assert "Motiv" in logs[0].message
    assert logs[-1].kind == ("done" if accepted else "warn")
    artifact = pipeline.state.artifact("keyframe:2:1")
    assert artifact["issue"] == ("" if accepted else rejected.issue)
