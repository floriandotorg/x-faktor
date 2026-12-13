import json
from pathlib import Path

import pytest

from xfaktor.cli import confirm_new_episode
from xfaktor.state import unfinished


def make_episode(root: Path, name: str, finished: bool, title: str = "") -> None:
    directory = root / name
    directory.mkdir(parents=True)
    data: dict = {"artifacts": {}, "costs": []}
    if finished:
        data["output"] = "folge.mp4"
    if title:
        data["screenplay"] = {"title": title}
    (directory / "state.json").write_text(json.dumps(data))


def refuse_to_ask(question: str) -> str:
    raise AssertionError("darf nicht fragen")


def test_unfinished_lists_open_episodes_newest_first(tmp_path: Path) -> None:
    make_episode(tmp_path, "2026-12-01-1000-aaaa", finished=False)
    make_episode(tmp_path, "2026-12-02-1000-bbbb", finished=True)
    make_episode(tmp_path, "2026-12-03-1000-cccc", finished=False)
    assert [path.name for path in unfinished(tmp_path)] == ["2026-12-03-1000-cccc", "2026-12-01-1000-aaaa"]


def test_no_question_when_nothing_is_in_the_oven(tmp_path: Path) -> None:
    make_episode(tmp_path, "2026-12-01-1000-aaaa", finished=True)
    confirm_new_episode(tmp_path, assume_yes=False, ask=refuse_to_ask)


def test_no_question_with_yes_flag(tmp_path: Path) -> None:
    make_episode(tmp_path, "2026-12-01-1000-aaaa", finished=False)
    confirm_new_episode(tmp_path, assume_yes=True, ask=refuse_to_ask)


@pytest.mark.parametrize("answer", ["j", "J", "ja", " y "])
def test_yes_starts_a_new_episode(tmp_path: Path, answer: str) -> None:
    make_episode(tmp_path, "2026-12-01-1000-aaaa", finished=False)
    confirm_new_episode(tmp_path, assume_yes=False, ask=lambda question: answer)


@pytest.mark.parametrize("answer", ["", "n", "nein", "was?"])
def test_anything_else_keeps_the_oven_as_it_is(tmp_path: Path, answer: str, capsys: pytest.CaptureFixture[str]) -> None:
    make_episode(tmp_path, "2026-12-01-1000-aaaa", finished=False, title="Unter die Haut")
    with pytest.raises(SystemExit):
        confirm_new_episode(tmp_path, assume_yes=False, ask=lambda question: answer)
    shown = capsys.readouterr().out
    assert "Unter die Haut" in shown
    assert "uv run xfaktor --episode 2026-12-01-1000-aaaa" in shown


def test_without_a_terminal_nothing_new_is_started(tmp_path: Path) -> None:
    make_episode(tmp_path, "2026-12-01-1000-aaaa", finished=False)

    def no_terminal(question: str) -> str:
        raise EOFError

    with pytest.raises(SystemExit, match="--yes"):
        confirm_new_episode(tmp_path, assume_yes=False, ask=no_terminal)
