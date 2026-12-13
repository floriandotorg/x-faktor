import asyncio
from pathlib import Path

import pytest
from factories import dialogue, narration, screenplay

from xfaktor import config
from xfaktor.models import Guesses, Pitch, Pitches, PitchVerdict, Reading, Screenplay
from xfaktor.pipeline import Pipeline, unfaithful_lines
from xfaktor.prompts import transcript
from xfaktor.state import EpisodeState

PITCHES = Pitches(pitches=[Pitch(title="Idee", logline="l", rule="r", story="s")])
PITCH_GUESSES = Guesses(endings=["Er wird selbst gefressen."])
VERDICT = PitchVerdict(chosen=0, reason="gut")
ENDING_GUESSES = Guesses(endings=["Sie war es selbst.", "Alles nur geträumt."])
HAPPY = Reading(retelling="verstanden", lost=[], flat=[], ending="überraschend", predictable=False, keep="der Schluss")
BORED = HAPPY.model_copy(update={"flat": ["Szene 2: 'Die essen alles, was du eintippst' erklärt das Rätsel"]})
SPOILED = HAPPY.model_copy(update={"predictable": True})
CHOOSING = [PITCHES, PITCH_GUESSES, VERDICT]


def episode(title: str, words: int = 70) -> Screenplay:
    scenes = [narration(" ".join([title] * words) + ".") for _ in range(6)]
    return screenplay(scenes).model_copy(update={"title": title})


def script_of(episode: Screenplay) -> str:
    return "# BAUPLAN\nAnnahme: x\n# DREHBUCH\n" + "\n".join(line.text for scene in episode.scenes for line in scene.lines)


def pipeline(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, answers: list) -> tuple[Pipeline, list[str]]:
    monkeypatch.setattr(config, "EPISODES_DIR", tmp_path / "episodes")
    instance = object.__new__(Pipeline)
    instance.state = EpisodeState(tmp_path / "episodes" / "folge")
    requests: list[str] = []

    async def ask(model: str, effort: str, system: str, content: str, output: type, max_tokens: int = 0):
        requests.append(content)
        answer = answers.pop(0)
        assert isinstance(answer, output)
        return answer, 0.5

    async def say(model: str, effort: str, system: str, content: str, tools: list | None = None):
        requests.append(content)
        answer = answers.pop(0)
        assert isinstance(answer, str)
        return answer, 0.5

    instance.ask = ask
    instance.say = say
    return instance, requests


def test_episode_the_listener_likes_is_used_without_revision(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    draft = episode("Entwurf")
    instance, requests = pipeline(tmp_path, monkeypatch, [*CHOOSING, script_of(draft), draft, ENDING_GUESSES, HAPPY])

    asyncio.run(instance.write())

    assert instance.state.get("screenplay")["title"] == "Entwurf"
    assert instance.state.get("revision") is None
    assert len(requests) == 7
    assert set(instance.state.get("write_seconds")) == set(instance.ui.tracker.write_steps())
    assert all("Entwurf" not in entry.message and "Idee:" not in entry.message for entry in instance.ui.tracker.logs)
    assert instance.state.total_usd == 3.5
    assert "## Entwurf" in instance.state.file("autorenraum.md").read_text()


def test_editor_sees_the_ending_a_viewer_predicted_for_each_pitch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    draft = episode("Entwurf")
    instance, requests = pipeline(tmp_path, monkeypatch, [*CHOOSING, script_of(draft), draft, ENDING_GUESSES, HAPPY])

    asyncio.run(instance.write())

    assert "0. Idee: l" in requests[1]
    assert "s" not in requests[1].split("0. Idee: l")[1]
    assert "Ending predicted from the premise alone: Er wird selbst gefressen." in requests[2]


def test_listener_guesses_the_ending_without_hearing_the_last_two_scenes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    draft = episode("Entwurf")
    instance, requests = pipeline(tmp_path, monkeypatch, [*CHOOSING, script_of(draft), draft, ENDING_GUESSES, HAPPY])

    asyncio.run(instance.write())

    assert "Scene 4," in requests[5]
    assert "Scene 5," not in requests[5]
    assert "Scene 6," in requests[6]
    assert "Sie war es selbst." in requests[6]


def test_flat_moments_trigger_exactly_one_revision(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    draft, second = episode("Entwurf"), episode("Zweite")
    answers = [*CHOOSING, script_of(draft), draft, ENDING_GUESSES, BORED, script_of(second), second]
    instance, requests = pipeline(tmp_path, monkeypatch, answers)

    asyncio.run(instance.write())

    assert instance.state.get("screenplay")["title"] == "Zweite"
    assert "erklärt das Rätsel" in requests[7]
    assert "The ending surprised them" in requests[7]
    assert script_of(draft) in requests[7]
    log = instance.state.file("autorenraum.md").read_text()
    assert "## Hörprobe" in log
    assert "## Überarbeitung" in log


def test_predictable_ending_sends_the_writer_back_for_a_new_turn(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    draft, second = episode("Entwurf"), episode("Zweite")
    answers = [*CHOOSING, script_of(draft), draft, ENDING_GUESSES, SPOILED, script_of(second), second]
    instance, requests = pipeline(tmp_path, monkeypatch, answers)

    asyncio.run(instance.write())

    assert "They saw the ending coming" in requests[7]
    assert "Alles nur geträumt." in requests[7]


def test_format_problems_go_into_the_revision_and_then_into_a_repair(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    short, still_short, fine = episode("Kurz", words=5), episode("Knapp", words=6), episode("Passt")
    answers = [
        *CHOOSING, script_of(short), short, ENDING_GUESSES, HAPPY,
        script_of(still_short), still_short, script_of(fine), fine,
    ]
    instance, requests = pipeline(tmp_path, monkeypatch, answers)

    asyncio.run(instance.write())

    assert "30 spoken words" in requests[7]
    assert "36 spoken words" in requests[9]
    assert "keep everything else word for word" in requests[9]
    assert instance.state.get("screenplay")["title"] == "Passt"


def test_adaptation_that_changes_the_writers_words_is_redone(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    draft = episode("Entwurf")
    embellished = draft.model_copy(update={"scenes": [*draft.scenes[:5], narration("Das hat der Autor nie geschrieben.")]})
    answers = [*CHOOSING, script_of(draft), embellished, draft, ENDING_GUESSES, HAPPY]
    instance, requests = pipeline(tmp_path, monkeypatch, answers)

    asyncio.run(instance.write())

    assert "not word for word from the script: 'Das hat der Autor nie geschrieben.'" in requests[5]
    assert instance.state.get("screenplay")["scenes"][5]["lines"][0]["text"].startswith("Entwurf")


def test_episode_that_cannot_be_produced_stops_the_pipeline(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    alone = screenplay([dialogue([("anna", "Hallo?"), ("anna", "Ist da wer?")])])
    answers = [*CHOOSING, script_of(alone), alone, ENDING_GUESSES, HAPPY, script_of(alone), alone, script_of(alone), alone]
    instance, _ = pipeline(tmp_path, monkeypatch, answers)

    with pytest.raises(RuntimeError, match="nicht produzierbar"):
        asyncio.run(instance.write())


def test_interrupted_write_resumes_without_paying_twice(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    instance, _ = pipeline(tmp_path, monkeypatch, list(CHOOSING))
    with pytest.raises(IndexError):
        asyncio.run(instance.write())
    assert "## Auswahl" in instance.state.file("autorenraum.md").read_text()

    draft = episode("Entwurf")
    resumed, requests = pipeline(tmp_path, monkeypatch, [script_of(draft), draft, ENDING_GUESSES, HAPPY])
    asyncio.run(resumed.write())

    assert len(requests) == 4
    assert resumed.state.get("screenplay")["title"] == "Entwurf"


def test_faithful_lines_survive_reflowed_whitespace_and_typography() -> None:
    source = "KOWALKE: [laughs] Aussteigen?   Ab heute tippst du\ndas Doppelte, Bellini.\n(Bild: Löffel)\nVierhundert Becher."
    told = screenplay([narration("[laughs] Aussteigen? Ab heute tippst du das Doppelte, Bellini. Vierhundert Becher.")])
    assert unfaithful_lines(told, source) == []


def test_invented_sentence_is_reported_with_its_place() -> None:
    told = screenplay([narration("Ich war dort."), narration("Ich war dort. Und dann kam der Mond.")])
    assert unfaithful_lines(told, "Ich war dort.") == ["Scene 1 line 0: not word for word from the script: 'Und dann kam der Mond.'"]


def test_transcript_can_hold_back_the_last_scenes() -> None:
    told = screenplay([narration("Eins."), narration("Zwei."), narration("Drei.")])
    assert "Drei." in transcript(told)
    assert transcript(told, held_back=2).splitlines() == ["Scene 1, Laden. Anna (voice-over): Eins."]


def test_revision_retries_with_lower_effort_after_timeout(tmp_path: Path, monkeypatch) -> None:
    from xfaktor.retry import retry

    instance, _ = pipeline(tmp_path, monkeypatch, [])
    instance.state.set("listening", BORED.model_dump())
    instance.ui.mark_revision_needed()
    calls = []

    class SlowWriter:
        async def text(self, model, effort, system, content, tools):
            calls.append(effort)
            if len(calls) == 1:
                raise TimeoutError("ohne Fortschritt")
            return "Fassung", 1.0

    instance.claude = SlowWriter()
    instance.say = Pipeline.say.__get__(instance)
    monkeypatch.setattr("xfaktor.pipeline.retry", lambda *args, **kwargs: retry(*args, base_delay=0, **kwargs))
    asyncio.run(instance.draft("revision", "Bitte überarbeiten"))
    assert calls == ["high", "medium"]
    assert instance.state.get("revision") == "Fassung"
    assert instance.state.get("listening") == BORED.model_dump()
    assert instance.state.total_usd == 1.0
