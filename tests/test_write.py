import asyncio
from pathlib import Path

import pytest
from factories import dialogue, narration, screenplay

from xfaktor import config
from xfaktor.models import Guesses, Pitch, Pitches, PitchVerdict, Reading, Screenplay
from xfaktor.pipeline import Pipeline, unfaithful_lines, validate_format
from xfaktor.prompts import plan_of
from xfaktor.state import EpisodeState

PITCHES = Pitches(pitches=[Pitch(title="Idee", logline="l", rule="r", story="s")])
PITCH_GUESSES = Guesses(endings=["Er wird selbst gefressen."])
VERDICT = PitchVerdict(chosen=0, reason="gut", trim="Lass den Bruder weg.")
HAPPY = Reading(retelling="verstanden", lost=[], gaps=[], flat=[], clear=True, keep="der Schluss")
PICKY = HAPPY.model_copy(
    update={"flat": ["Szene 2: 'Na, die Gäste' klingt hölzern"], "gaps": ["Wo das Kleingeld bleibt, sagt niemand"], "lost": ["Szene 4: kurz unklar"]}
)
LOST = HAPPY.model_copy(update={"lost": ["Szene 3: unklar, wer die Dame ist"], "clear": False})
CONFUSED = LOST.model_copy(update={"lost": ["Szene 3: unklar", "Szene 5: unklar"], "gaps": ["Das Ende meint etwas anderes"]})
CHOOSING = [PITCHES, PITCH_GUESSES, VERDICT]


def episode(title: str, words: int = 70) -> Screenplay:
    scenes = [narration(" ".join([title] * words) + ".") for _ in range(6)]
    return screenplay(scenes).model_copy(update={"title": title})


def script_of(episode: Screenplay) -> str:
    return "# BAUPLAN\nKette: x\n# DREHBUCH\n" + "\n".join(line.text for scene in episode.scenes for line in scene.lines)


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


def test_episode_the_listener_follows_is_used_without_revision(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    draft = episode("Entwurf")
    instance, requests = pipeline(tmp_path, monkeypatch, [*CHOOSING, script_of(draft), draft, HAPPY])

    asyncio.run(instance.write())

    assert instance.state.get("screenplay")["title"] == "Entwurf"
    assert instance.state.get("revision") is None
    assert len(requests) == 6
    assert set(instance.state.get("write_seconds")) == set(instance.ui.tracker.write_steps())
    assert all("Entwurf" not in entry.message and "Idee:" not in entry.message for entry in instance.ui.tracker.logs)
    assert instance.state.total_usd == 3.0
    assert "## Entwurf" in instance.state.file("autorenraum.md").read_text()


def test_editor_sees_the_predicted_endings_and_the_writer_gets_the_trim_note(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    draft = episode("Entwurf")
    instance, requests = pipeline(tmp_path, monkeypatch, [*CHOOSING, script_of(draft), draft, HAPPY])

    asyncio.run(instance.write())

    assert "0. Idee: l" in requests[1]
    assert "s" not in requests[1].split("0. Idee: l")[1]
    assert "Ending predicted from the premise alone: Er wird selbst gefressen." in requests[2]
    assert "Lass den Bruder weg." in requests[3]


def test_listener_hears_the_whole_episode_and_then_reads_the_authors_plan(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    draft = episode("Entwurf")
    instance, requests = pipeline(tmp_path, monkeypatch, [*CHOOSING, script_of(draft), draft, HAPPY])

    asyncio.run(instance.write())

    assert "Scene 6," in requests[5]
    assert requests[5].index("Scene 6,") < requests[5].index("Kette: x")
    assert "Entwurf" not in requests[5].split("THE AUTHOR'S PLAN")[1]


def test_small_remarks_from_a_listener_who_could_follow_do_not_cost_a_rewrite(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    draft = episode("Entwurf")
    instance, requests = pipeline(tmp_path, monkeypatch, [*CHOOSING, script_of(draft), draft, PICKY])

    asyncio.run(instance.write())

    assert instance.state.get("revision") is None
    assert len(requests) == 6


def test_lost_listener_triggers_one_revision_that_keeps_the_story(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    draft, second = episode("Entwurf"), episode("Zweite")
    answers = [*CHOOSING, script_of(draft), draft, LOST, script_of(second), second, HAPPY]
    instance, requests = pipeline(tmp_path, monkeypatch, answers)

    asyncio.run(instance.write())

    assert instance.state.get("screenplay")["title"] == "Zweite"
    assert "unklar, wer die Dame ist" in requests[6]
    assert "Do not add events, characters, strange phenomena or a new ending" in requests[6]
    assert script_of(draft) in requests[6]
    assert "Scene 6," in requests[8]
    log = instance.state.file("autorenraum.md").read_text()
    assert "## Hörprobe" in log
    assert "## Überarbeitung" in log
    assert "## Zweite Hörprobe" in log
    assert "Verwendet: zweite Fassung" in log


def test_revision_that_is_harder_to_follow_is_dropped_for_the_first_draft(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    draft, second = episode("Entwurf"), episode("Zweite")
    answers = [*CHOOSING, script_of(draft), draft, LOST, script_of(second), second, CONFUSED]
    instance, requests = pipeline(tmp_path, monkeypatch, answers)

    asyncio.run(instance.write())

    assert instance.state.get("screenplay")["title"] == "Entwurf"
    assert len(requests) == 9
    assert "Verwendet: erste Fassung" in instance.state.file("autorenraum.md").read_text()
    assert instance.state.file("drehbuch.md").read_text().startswith("# Entwurf")


def test_format_problems_go_into_the_revision_and_then_into_a_repair(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    short, still_short, fine = episode("Kurz", words=5), episode("Knapp", words=6), episode("Passt")
    answers = [
        *CHOOSING, script_of(short), short, HAPPY,
        script_of(still_short), still_short, CONFUSED, script_of(fine), fine,
    ]
    instance, requests = pipeline(tmp_path, monkeypatch, answers)

    asyncio.run(instance.write())

    assert "30 spoken words" in requests[6]
    assert "36 spoken words" in requests[9]
    assert "keep everything else word for word" in requests[9]
    assert instance.state.get("screenplay")["title"] == "Passt"


def test_adaptation_that_changes_the_writers_words_is_redone(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    draft = episode("Entwurf")
    embellished = draft.model_copy(update={"scenes": [*draft.scenes[:5], narration("Das hat der Autor nie geschrieben.")]})
    answers = [*CHOOSING, script_of(draft), embellished, draft, HAPPY]
    instance, requests = pipeline(tmp_path, monkeypatch, answers)

    asyncio.run(instance.write())

    assert "not word for word from the script: 'Das hat der Autor nie geschrieben.'" in requests[5]
    assert instance.state.get("screenplay")["scenes"][5]["lines"][0]["text"].startswith("Entwurf")


def test_episode_that_cannot_be_produced_stops_the_pipeline(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    alone = screenplay([dialogue([("anna", "Hallo?"), ("anna", "Ist da wer?")])])
    answers = [*CHOOSING, script_of(alone), alone, HAPPY, script_of(alone), alone, HAPPY, script_of(alone), alone]
    instance, _ = pipeline(tmp_path, monkeypatch, answers)

    with pytest.raises(RuntimeError, match="nicht produzierbar"):
        asyncio.run(instance.write())


def test_interrupted_write_resumes_without_paying_twice(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    instance, _ = pipeline(tmp_path, monkeypatch, list(CHOOSING))
    with pytest.raises(IndexError):
        asyncio.run(instance.write())
    assert "## Auswahl" in instance.state.file("autorenraum.md").read_text()

    draft = episode("Entwurf")
    resumed, requests = pipeline(tmp_path, monkeypatch, [script_of(draft), draft, HAPPY])
    asyncio.run(resumed.write())

    assert len(requests) == 3
    assert resumed.state.get("screenplay")["title"] == "Entwurf"


def test_faithful_lines_survive_reflowed_whitespace_and_typography() -> None:
    source = "KOWALKE: [laughs] Aussteigen?   Ab heute tippst du\ndas Doppelte, Bellini.\n(Bild: Löffel)\nVierhundert Becher."
    told = screenplay([narration("[laughs] Aussteigen? Ab heute tippst du das Doppelte, Bellini. Vierhundert Becher.")])
    assert unfaithful_lines(told, source) == []


def test_invented_sentence_is_reported_with_its_place() -> None:
    told = screenplay([narration("Ich war dort."), narration("Ich war dort. Und dann kam der Mond.")])
    assert unfaithful_lines(told, "Ich war dort.") == ["Scene 1 line 0: not word for word from the script: 'Und dann kam der Mond.'"]


def test_plan_of_returns_the_writers_plan_without_the_scenes() -> None:
    assert plan_of("# BAUPLAN\nKette: 1. Er stiehlt.\n\n# DREHBUCH\nTitel: X") == "Kette: 1. Er stiehlt."
    assert plan_of("Nur Text ohne Aufbau") == ""


def test_dialogue_made_of_fragments_is_a_format_problem() -> None:
    clipped = dialogue([("anna", "Wo ist die im Regenmantel?"), ("bert", "[rushed] Zum Ausbessern."), ("anna", "Unserer Stadt."), ("bert", "[deadpan] Zufall.")])
    spoken = dialogue([("anna", "Wo ist denn die Figur im Regenmantel geblieben?"), ("bert", "Die habe ich zum Ausbessern weggebracht."), ("anna", "Aha."), ("bert", "Am Samstag steht sie wieder hier.")])
    assert any("Scene 0: 3 of 4 dialogue lines have fewer than 4 words" in p for p in validate_format(screenplay([clipped])))
    assert not any("fewer than" in p for p in validate_format(screenplay([spoken])))


def test_revision_retries_with_lower_effort_after_timeout(tmp_path: Path, monkeypatch) -> None:
    from xfaktor.retry import retry

    instance, _ = pipeline(tmp_path, monkeypatch, [])
    instance.state.set("listening", LOST.model_dump())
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
    assert instance.state.get("listening") == LOST.model_dump()
    assert instance.state.total_usd == 1.0
