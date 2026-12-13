import asyncio
from pathlib import Path

import pytest
from factories import narration, screenplay

from xfaktor import config
from xfaktor.models import ColdRead, Pitch, Pitches, PitchVerdict, Script, Spine
from xfaktor.pipeline import Pipeline
from xfaktor.state import EpisodeState

SPINE = Spine(rule="r", want="w", beats=["Erst.", "Deshalb."], ending="e")
PITCHES = Pitches(pitches=[Pitch(title="Idee", logline="l", rule="r", story="s")])
VERDICT = PitchVerdict(chosen=0, reason="gut", keep_simple="nichts")
CLEAR = ColdRead(retelling="verstanden", rule="r", ending="e", problems=[], clear=True)
LOST = ColdRead(retelling="unklar", rule="?", ending="?", problems=["Scene 2: wer spricht?"], clear=False)


def script(title: str, words: int = 60) -> Script:
    episode = screenplay([narration(" ".join(["Wort"] * words)) for _ in range(6)])
    return Script(spine=SPINE, screenplay=episode.model_copy(update={"title": title}))


def pipeline(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, answers: list) -> tuple[Pipeline, list[str]]:
    monkeypatch.setattr(config, "EPISODES_DIR", tmp_path / "episodes")
    instance = object.__new__(Pipeline)
    instance.state = EpisodeState(tmp_path / "episodes" / "folge")
    requests: list[str] = []

    async def ask(model: str, effort: str, system: str, content: str, output: type, max_tokens: int = 0):
        requests.append(content)
        return answers.pop(0), 0.5

    instance.ask = ask
    return instance, requests


def test_clear_episode_is_used_without_revision(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    instance, requests = pipeline(tmp_path, monkeypatch, [PITCHES, VERDICT, script("Entwurf"), CLEAR])

    asyncio.run(instance.write())

    assert instance.state.get("screenplay")["title"] == "Entwurf"
    assert instance.state.get("revision") is None
    assert len(requests) == 4
    assert instance.state.total_usd == 2.0


def test_listener_problems_trigger_exactly_one_revision(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    instance, requests = pipeline(tmp_path, monkeypatch, [PITCHES, VERDICT, script("Entwurf"), LOST, script("Fassung zwei")])

    asyncio.run(instance.write())

    assert instance.state.get("screenplay")["title"] == "Fassung zwei"
    assert "Scene 2: wer spricht?" in requests[-1]
    assert "Do not add new plot ideas" in requests[-1]
    log = instance.state.file("autorenraum.md").read_text()
    assert "Bestanden: nein" in log
    assert "Entwurf vor der Überarbeitung" in log


def test_script_that_breaks_the_format_is_sent_back_with_the_problems(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    instance, requests = pipeline(tmp_path, monkeypatch, [PITCHES, VERDICT, script("Zu kurz", words=5), script("Passt"), CLEAR])

    asyncio.run(instance.write())

    assert instance.state.get("screenplay")["title"] == "Passt"
    assert "30 spoken words" in requests[3]


def test_interrupted_write_resumes_without_paying_twice(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    instance, _ = pipeline(tmp_path, monkeypatch, [PITCHES, VERDICT])
    with pytest.raises(IndexError):
        asyncio.run(instance.write())
    assert "## Auswahl" in instance.state.file("autorenraum.md").read_text()

    resumed, requests = pipeline(tmp_path, monkeypatch, [script("Entwurf"), CLEAR])
    asyncio.run(resumed.write())

    assert len(requests) == 2
    assert resumed.state.get("screenplay")["title"] == "Entwurf"
