from xfaktor.models import Character, Line, Location, Scene, Screenplay
from xfaktor.pipeline import audio_tags, validate_screenplay


def screenplay_with_line(text: str) -> Screenplay:
    character = Character(
        id="maria", name="Maria", role="x", age=32, gender="female", appearance="x", wardrobe="x", voice="x"
    )
    scene = Scene(
        kind="narration",
        location="dorf",
        time="x",
        characters=["maria"],
        wardrobe_notes="",
        action="x",
        lines=[Line(speaker="maria", text=text)],
    )
    return Screenplay(
        title="x",
        logline="x",
        is_true=True,
        characters=[character],
        locations=[Location(id="dorf", name="Dorf", look="x")],
        scenes=[scene],
    )


def test_audio_tags_are_extracted_in_order() -> None:
    assert audio_tags("[whispers] Hörst du das? [pause] [door creaks] Da!") == ["whispers", "pause", "door creaks"]


def test_english_tags_in_moderation_are_valid() -> None:
    assert validate_screenplay(screenplay_with_line("[nervously] Ich weiß nicht. [gasps] Da war jemand.")) == []


def test_german_tags_are_rejected() -> None:
    problems = validate_screenplay(screenplay_with_line("[flüstert] Hörst du das?"))
    assert any("flüstert" in p for p in problems)


def test_too_many_tags_in_one_line_are_rejected() -> None:
    problems = validate_screenplay(screenplay_with_line("[sighs] Ja. [pause] Nein. [gasps] Doch. [laughs] Vielleicht. [whispers] Gut."))
    assert any("too many audio tags" in p for p in problems)
