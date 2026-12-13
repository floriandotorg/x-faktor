from factories import character, dialogue, narration, screenplay

from xfaktor import prompts
from xfaktor.models import Position, Shot

EPISODE = screenplay([narration(), dialogue([("anna", "Wer sind Sie?"), ("bert", "Das wissen Sie doch.")])])
ANNA, BERT = EPISODE.characters
LADEN = EPISODE.locations[0]
STAGING = [
    Position(character="anna", side="left", placement="behind the counter, shelves behind her"),
    Position(character="bert", side="right", placement="in front of the counter, the shop door behind him"),
]


def test_frame_prompt_describes_only_the_visible_characters() -> None:
    prompt = prompts.frame_prompt("Close-up of a hand on a till.", EPISODE.scenes[0], LADEN, [ANNA], "STYLE")
    assert "coat of anna" in prompt
    assert "bert" not in prompt.lower()


def test_frame_prompt_leaves_the_room_inventory_to_the_reference_image() -> None:
    prompt = prompts.frame_prompt("Close-up of a hand on a till.", EPISODE.scenes[0], LADEN, [], "STYLE")
    assert LADEN.look not in prompt
    assert "No people" in prompt
    assert "image 1 shows the location" in prompt


def test_master_prompt_is_a_close_two_shot_with_everyone_on_their_screen_side() -> None:
    prompt = prompts.master_description("A long counter between them.", STAGING, EPISODE.characters)
    assert prompt.startswith("Two-shot of a conversation")
    assert "much closer than in the location reference image" in prompt
    assert "Anna is on the left side of the frame, facing right: behind the counter" in prompt
    assert "Bert is on the right side of the frame, facing left: in front of the counter" in prompt


def test_listener_is_the_speaker_across_the_line() -> None:
    staging = [*STAGING, Position(character="carl", side="right", placement="leaning in the doorway")]
    assert prompts.listener("anna", staging, {"anna", "bert"}).character == "bert"
    assert prompts.listener("bert", staging, {"anna", "bert"}).character == "anna"
    assert prompts.listener("anna", [staging[2], staging[0], staging[1]], {"anna", "bert"}).character == "bert"


def test_listener_falls_back_to_anyone_across_the_line() -> None:
    assert prompts.listener("anna", STAGING, {"anna"}).character == "bert"
    assert prompts.listener("anna", STAGING[:1], {"anna"}) is None


def test_still_is_the_reverse_angle_over_the_listeners_shoulder() -> None:
    prompt = prompts.still_description("Tired, arms crossed.", ANNA, BERT, STAGING)
    assert "over-the-shoulder medium close-up of Anna" in prompt
    assert "directly behind Bert's shoulder" in prompt
    assert "left half of the frame, looking toward screen right at Bert" in prompt
    assert "at the right edge of the frame are Bert's shoulder" in prompt
    assert "behind the counter, shelves behind her" in prompt
    assert "Tired, arms crossed." in prompt


def test_still_mirrors_for_the_other_speaker() -> None:
    prompt = prompts.still_description("Smiling.", BERT, ANNA, STAGING)
    assert "right half of the frame, looking toward screen left at Anna" in prompt
    assert "at the left edge of the frame are Anna's shoulder" in prompt


def test_still_prompt_references_the_master_and_only_the_speakers_sheet() -> None:
    prompt = prompts.still_prompt("DESCRIPTION", EPISODE.scenes[1], ANNA, "STYLE")
    assert prompt.startswith("DESCRIPTION")
    assert "coat of anna" in prompt
    assert "coat of bert" not in prompt
    assert "Image 1 is the master shot" in prompt
    assert "Image 2 is the character sheet of Anna" in prompt
    assert "location" not in prompt


def test_video_prompt_demands_one_unbroken_static_take() -> None:
    prompt = prompts.video_prompt(Shot(visible_characters=[], keyframe="k", motion="Steam rises from the cup.", ambience="fridge hum, rain"))
    assert prompt.startswith("Use this image as the starting frame.")
    assert "single continuous shot" in prompt
    assert "No scene cuts" in prompt
    assert "Steam rises from the cup." in prompt
    assert "Ambience: fridge hum, rain." in prompt
    assert "No dialogue" in prompt


def test_character_sheet_prompt_still_names_the_character() -> None:
    assert "Anna" in prompts.sheet_prompt(character("anna"))
