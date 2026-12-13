from factories import character, dialogue, narration, screenplay

from xfaktor.models import Location
from xfaktor.pipeline import audio_tags, spoken_words, validate_format, validate_screenplay
from xfaktor.prompts import transcript

TALK = [("anna", "Wer sind Sie?"), ("bert", "Das wissen Sie doch.")]


def test_audio_tags_are_extracted_in_order() -> None:
    assert audio_tags("[whispers] Hörst du das? [pause] [door creaks] Da!") == ["whispers", "pause", "door creaks"]


def test_english_tags_in_moderation_are_valid() -> None:
    assert validate_screenplay(screenplay([narration("[nervously] Ich weiß nicht. [gasps] Da war jemand.")])) == []


def test_german_tags_are_rejected() -> None:
    problems = validate_screenplay(screenplay([narration("[flüstert] Hörst du das?")]))
    assert any("flüstert" in p for p in problems)


def test_too_many_tags_in_one_line_are_rejected() -> None:
    text = "[sighs] Ja. [pause] Nein. [gasps] Doch. [laughs] Vielleicht. [whispers] Gut."
    assert any("too many audio tags" in p for p in validate_screenplay(screenplay([narration(text)])))


def test_narration_and_face_to_face_dialogue_are_valid() -> None:
    assert validate_screenplay(screenplay([narration(), dialogue(TALK), narration()])) == []


def test_speaker_who_is_not_in_the_room_is_rejected() -> None:
    problems = validate_screenplay(screenplay([dialogue(TALK, characters=["anna"])]))
    assert any("'bert' speaks but is not present" in p for p in problems)


def test_dialogue_needs_two_different_speakers() -> None:
    problems = validate_screenplay(screenplay([dialogue([("anna", "Hallo?"), ("anna", "Ist da wer?")])]))
    assert any("two different speakers" in p for p in problems)


def test_a_second_narrator_is_rejected() -> None:
    problems = validate_screenplay(screenplay([narration(speaker="anna"), narration(speaker="bert")]))
    assert any("one narrator" in p for p in problems)


def test_narrator_may_tell_a_scene_without_being_in_it() -> None:
    assert validate_screenplay(screenplay([narration(speaker="anna", characters=["bert"])])) == []


def test_spoken_words_ignore_audio_tags() -> None:
    assert spoken_words(screenplay([narration("[whispers] Eins zwei. [long pause] Drei."), dialogue(TALK)])) == 10


def test_format_accepts_an_episode_of_normal_size() -> None:
    scenes = [narration(" ".join(["Wort"] * 60)) for _ in range(6)]
    assert validate_format(screenplay(scenes)) == []


def test_format_rejects_too_short_too_long_and_too_many_scenes() -> None:
    assert any("spoken words" in p for p in validate_format(screenplay([narration()] * 6)))
    assert any("spoken words" in p for p in validate_format(screenplay([narration(" ".join(["Wort"] * 100))] * 6)))
    assert any("scenes" in p for p in validate_format(screenplay([narration(" ".join(["Wort"] * 30))] * 13)))


def test_format_rejects_too_many_characters_and_locations() -> None:
    crowded = screenplay([narration(" ".join(["Wort"] * 60))] * 6).model_copy(
        update={
            "characters": [character(f"c{n}") for n in range(5)],
            "locations": [Location(id=f"l{n}", name="L", look="x") for n in range(5)],
        }
    )
    problems = validate_format(crowded)
    assert any("characters" in p for p in problems)
    assert any("locations" in p for p in problems)


def test_transcript_contains_only_what_the_audience_hears() -> None:
    episode = screenplay([narration("Es begann im Laden."), dialogue(TALK)])
    text = transcript(episode)
    assert "Scene 1, Laden. Anna (voice-over): Es begann im Laden." in text
    assert "Bert: Das wissen Sie doch." in text
    assert episode.scenes[0].action not in text


def test_children_are_rejected_because_their_voices_cannot_be_produced() -> None:
    with_child = screenplay([narration()]).model_copy(update={"characters": [character("anna"), character("kind", age=7)]})
    assert any("'Kind' is 7" in p and "adult" in p for p in validate_screenplay(with_child))
