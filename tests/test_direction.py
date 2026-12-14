from factories import dialogue, narration, screenplay

from xfaktor.models import Direction, Position, SceneDirection, Shot, Still
from xfaktor.pipeline import normalize_direction, validate_direction

TALK = [("anna", "Wer sind Sie?"), ("bert", "Das wissen Sie doch.")]
EPISODE = screenplay([narration(), dialogue(TALK)])
AUDIO = {0: 10.0}
OPPOSITE = [Position(character="anna", side="left", placement="p"), Position(character="bert", side="right", placement="p")]


def shot(visible: list[str] | None = None) -> Shot:
    return Shot(visible_characters=visible or [], keyframe="k", motion="m", ambience="a")


def direction(narration_shots: int = 2, master_shots: int = 1, staging: list[Position] | None = None, master: Shot | None = None) -> Direction:
    return Direction(
        scenes=[
            SceneDirection(staging=[], shots=[shot() for _ in range(narration_shots)], stills=[]),
            SceneDirection(
                staging=OPPOSITE if staging is None else staging,
                shots=[master or shot(["anna", "bert"]) for _ in range(master_shots)],
                stills=[Still(speaker="anna", framing="f"), Still(speaker="bert", framing="f")],
            ),
        ]
    )


def test_other_shot_counts_than_suggested_are_accepted() -> None:
    assert validate_direction(direction(narration_shots=3), EPISODE, AUDIO) == []


def test_too_few_shots_for_a_long_narration_are_rejected() -> None:
    problems = validate_direction(direction(narration_shots=1), EPISODE, {0: 40.0})
    assert any("at least 7 shots" in p for p in problems)


def test_missing_master_shot_is_rejected() -> None:
    problems = validate_direction(direction(master_shots=0), EPISODE, AUDIO)
    assert any("master shot" in p for p in problems)


def test_dialogue_without_staging_is_rejected() -> None:
    problems = validate_direction(direction(staging=[]), EPISODE, AUDIO)
    assert any("staging must place exactly" in p for p in problems)


def test_speakers_on_the_same_screen_side_are_rejected() -> None:
    same_side = [position.model_copy(update={"side": "left"}) for position in OPPOSITE]
    problems = validate_direction(direction(staging=same_side), EPISODE, AUDIO)
    assert any("opposite screen sides" in p for p in problems)


def test_master_shot_must_show_everyone_in_the_scene() -> None:
    problems = validate_direction(direction(master=shot(["anna"])), EPISODE, AUDIO)
    assert any("master shot must show" in p for p in problems)


def test_normalize_trims_surplus_shots_and_plans_durations() -> None:
    normalized, plan = normalize_direction(direction(narration_shots=6, master_shots=2), EPISODE, AUDIO, intro_seconds=4)
    assert [len(scene.shots) for scene in normalized.scenes] == [3, 1]
    assert plan == {0: [4, 4, 3], 1: [4]}
