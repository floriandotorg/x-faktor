from pathlib import Path

from xfaktor.cli import resolve_theme


def test_text_and_option_are_combined() -> None:
    assert resolve_theme("Ein Leuchtturm an der Ostsee", "spielt 1987") == "Ein Leuchtturm an der Ostsee\nspielt 1987"


def test_existing_file_is_read(tmp_path: Path) -> None:
    idea = tmp_path / "idee.txt"
    idea.write_text("Eine Frau erbt ein Radio.\n")
    assert resolve_theme(str(idea), "") == "Eine Frau erbt ein Radio."


def test_nothing_given_means_free_choice() -> None:
    assert resolve_theme(None, "") == ""
