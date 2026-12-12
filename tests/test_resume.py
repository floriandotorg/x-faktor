import asyncio
import json
from pathlib import Path

import pytest

from xfaktor.retry import retry
from xfaktor.state import latest_unfinished


def make_episode(root: Path, name: str, finished: bool) -> Path:
    directory = root / name
    directory.mkdir(parents=True)
    data = {"artifacts": {}, "costs": []}
    if finished:
        data["output"] = "folge.mp4"
    (directory / "state.json").write_text(json.dumps(data))
    return directory


def test_latest_unfinished_picks_newest_open_episode(tmp_path: Path) -> None:
    make_episode(tmp_path, "2026-12-01-1000-aaaa", finished=False)
    newest_open = make_episode(tmp_path, "2026-12-02-1000-bbbb", finished=False)
    make_episode(tmp_path, "2026-12-03-1000-cccc", finished=True)

    assert latest_unfinished(tmp_path) == newest_open


def test_latest_unfinished_is_none_when_everything_is_done(tmp_path: Path) -> None:
    make_episode(tmp_path, "2026-12-01-1000-aaaa", finished=True)

    assert latest_unfinished(tmp_path) is None
    assert latest_unfinished(tmp_path / "missing") is None


class Fatal(RuntimeError):
    pass


def test_retry_repeats_until_success() -> None:
    calls = []

    async def flaky() -> str:
        calls.append(1)
        if len(calls) < 3:
            raise RuntimeError("temporär")
        return "ok"

    assert asyncio.run(retry(flaky, "test", attempts=3, base_delay=0)) == "ok"
    assert len(calls) == 3


def test_retry_gives_up_after_last_attempt() -> None:
    async def broken() -> None:
        raise RuntimeError("kaputt")

    with pytest.raises(RuntimeError, match="kaputt"):
        asyncio.run(retry(broken, "test", attempts=2, base_delay=0))


def test_retry_does_not_repeat_fatal_errors() -> None:
    calls = []

    async def refused() -> None:
        calls.append(1)
        raise Fatal("abgelehnt")

    with pytest.raises(Fatal):
        asyncio.run(retry(refused, "test", attempts=3, base_delay=0, fatal=(Fatal,)))
    assert len(calls) == 1
