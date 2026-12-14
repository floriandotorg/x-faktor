import asyncio
import json
from pathlib import Path
from unittest.mock import AsyncMock

from factories import narration, screenplay

from xfaktor.models import ImageCheck
from xfaktor.pipeline import Pipeline
from xfaktor.state import EpisodeState
from xfaktor.trace import record, scope


def calls(directory: Path) -> list[dict]:
    return [json.loads(line) for line in (directory / "debug" / "calls.jsonl").read_text().splitlines()]


def test_record_appends_one_line_per_call_with_the_current_scope(tmp_path: Path) -> None:
    with scope("write:first_draft"):
        record(tmp_path, "claude", model="m", response="Äpfel")
    record(tmp_path, "video", prompt="p")

    first, second = calls(tmp_path)
    assert (first["kind"], first["key"], first["response"]) == ("claude", "write:first_draft", "Äpfel")
    assert (second["kind"], second["key"], second["prompt"]) == ("video", "", "p")
    assert first["time"]


def test_record_leaves_image_bytes_out(tmp_path: Path) -> None:
    content = [{"type": "text", "text": "Candidate frame:"}, {"type": "image", "source": {"data": "A" * 5000}}]
    record(tmp_path, "claude", content=content)

    assert calls(tmp_path)[0]["content"] == [{"type": "text", "text": "Candidate frame:"}, {"type": "image"}]


def test_scopes_of_parallel_tasks_do_not_mix(tmp_path: Path) -> None:
    async def work(key: str) -> None:
        with scope(key):
            await asyncio.sleep(0)
            record(tmp_path, "image", name=key)

    async def both() -> None:
        await asyncio.gather(work("a"), work("b"))

    asyncio.run(both())
    assert all(call["key"] == call["name"] for call in calls(tmp_path))


def test_every_image_attempt_is_traced_and_rejected_frames_are_kept(tmp_path: Path, monkeypatch) -> None:
    pipeline = object.__new__(Pipeline)
    pipeline.state = EpisodeState(tmp_path / "folge")
    pipeline.state.set_artifact("plate:laden", {"path": "plate.jpg"})
    pipeline.image_slots = asyncio.Semaphore(1)
    monkeypatch.setattr("xfaktor.pipeline.claude_image", lambda path: {})
    attempts = []

    async def paint(prompt: str, references: list[Path], resolution: str, target: Path) -> float:
        attempts.append(prompt)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(f"Bild {len(attempts)}")
        return 0.1

    pipeline.openrouter = AsyncMock()
    pipeline.openrouter.image.side_effect = paint
    rejected = ImageCheck(ok=False, issue="Hand fehlt", category="Motiv")
    pipeline.ask = AsyncMock(side_effect=[(rejected, 0.01), (ImageCheck(ok=True, issue=""), 0.01)])
    scene = narration()
    asyncio.run(pipeline.scene_image(2, 1, "Close-up of a hand.", scene, screenplay([scene]).locations[0], []))

    directory = pipeline.state.directory
    images = [call for call in calls(directory) if call["kind"] == "image"]
    checks = [call for call in calls(directory) if call["kind"] == "check"]
    assert [call["key"] for call in images] == ["keyframe:2:1:1", "keyframe:2:1:2"]
    assert images[0]["prompt"] == attempts[0]
    assert images[0]["references"] == ["plate.jpg"]
    assert [(call["ok"], call["issue"]) for call in checks] == [(False, "Hand fehlt"), (True, "")]
    assert (directory / "debug" / "rejected" / "keyframe-02-01-1.jpg").read_text() == "Bild 1"
    assert (directory / "images" / "keyframe-02-01.jpg").read_text() == "Bild 2"
