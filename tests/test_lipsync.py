import asyncio
from pathlib import Path

import pytest

from xfaktor import render


@pytest.fixture
def talkinghead(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    calls: list[str] = []
    monkeypatch.setattr(render.shutil, "which", lambda _: "/usr/bin/talkinghead")

    async def ffmpeg(*args: str) -> None:
        Path(args[-1]).write_bytes(b"wav")

    monkeypatch.setattr(render, "ffmpeg", ffmpeg)
    return calls


def fake_run(calls: list[str], behaviour: str):
    async def run(*args: str) -> str:
        output = Path(args[-1])
        calls.append(output.name)
        output.write_bytes(b"half a video")
        if behaviour == "hang":
            await asyncio.sleep(60)
        if behaviour == "fail":
            raise RuntimeError("kein Gesicht")
        return ""

    return run


def test_finished_lipsync_lands_in_cache(tmp_path: Path, talkinghead: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(render, "run", fake_run(talkinghead, "ok"))
    cache = tmp_path / "scene-01-line0.mp4"

    assert asyncio.run(render.talking_video(tmp_path / "still.jpg", tmp_path / "voice.mp3", 3.0, cache))

    assert cache.read_bytes() == b"half a video"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["scene-01-line0.mp4"]


def test_interrupted_lipsync_leaves_no_cache(tmp_path: Path, talkinghead: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(render, "run", fake_run(talkinghead, "hang"))
    cache = tmp_path / "scene-01-line0.mp4"

    async def interrupt() -> None:
        task = asyncio.create_task(render.talking_video(tmp_path / "still.jpg", tmp_path / "voice.mp3", 3.0, cache))
        await asyncio.sleep(0.05)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(interrupt())

    assert talkinghead
    assert list(tmp_path.iterdir()) == []


def test_failed_lipsync_is_remembered_without_cache(tmp_path: Path, talkinghead: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(render, "run", fake_run(talkinghead, "fail"))
    cache = tmp_path / "scene-01-line0.mp4"

    assert not asyncio.run(render.talking_video(tmp_path / "still.jpg", tmp_path / "voice.mp3", 3.0, cache))

    assert sorted(p.name for p in tmp_path.iterdir()) == ["scene-01-line0.failed"]
