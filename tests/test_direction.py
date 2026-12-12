from xfaktor.models import Character, Direction, Line, Location, Scene, SceneDirection, Screenplay, Shot, Still
from xfaktor.pipeline import normalize_direction, validate_direction


def shot() -> Shot:
    return Shot(visible_characters=[], keyframe="k", motion="m", ambience="a")


def screenplay() -> Screenplay:
    character = Character(id="a", name="A", role="x", age=30, gender="female", appearance="x", wardrobe="x", voice="x")
    other = character.model_copy(update={"id": "b", "name": "B"})
    narration = Scene(kind="narration", location="l", time="x", characters=["a"], wardrobe_notes="", action="x", lines=[Line(speaker="a", text="x")])
    dialogue = narration.model_copy(update={"kind": "dialogue", "characters": ["a", "b"], "lines": [Line(speaker="a", text="x"), Line(speaker="b", text="y")]})
    return Screenplay(title="t", logline="l", is_true=True, characters=[character, other], locations=[Location(id="l", name="L", look="x")], scenes=[narration, dialogue])


def direction(narration_shots: int, intro_shots: int) -> Direction:
    return Direction(
        scenes=[
            SceneDirection(shots=[shot() for _ in range(narration_shots)], stills=[]),
            SceneDirection(shots=[shot() for _ in range(intro_shots)], stills=[Still(speaker="a", framing="f"), Still(speaker="b", framing="f")]),
        ]
    )


AUDIO = {0: 10.0}


def test_other_shot_counts_than_suggested_are_accepted() -> None:
    assert validate_direction(direction(narration_shots=3, intro_shots=1), screenplay(), AUDIO) == []


def test_too_few_shots_for_a_long_narration_are_rejected() -> None:
    problems = validate_direction(direction(narration_shots=1, intro_shots=1), screenplay(), {0: 40.0})
    assert any("at least 3 shots" in p for p in problems)


def test_missing_intro_shot_is_rejected() -> None:
    problems = validate_direction(direction(narration_shots=2, intro_shots=0), screenplay(), AUDIO)
    assert any("intro shot" in p for p in problems)


def test_normalize_trims_surplus_shots_and_plans_durations() -> None:
    normalized, plan = normalize_direction(direction(narration_shots=6, intro_shots=2), screenplay(), AUDIO, intro_seconds=4)
    assert [len(scene.shots) for scene in normalized.scenes] == [3, 1]
    assert plan == {0: [4, 4, 3], 1: [4]}
