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


def test_master_prompt_puts_everyone_on_their_screen_side() -> None:
    prompt = prompts.master_description("Wide shot of the shop.", STAGING, EPISODE.characters)
    assert "Anna is on the left side of the frame, facing right: behind the counter" in prompt
    assert "Bert is on the right side of the frame, facing left: in front of the counter" in prompt


def test_still_prompt_keeps_the_speaker_on_their_side_looking_across() -> None:
    prompt = prompts.still_description("Tired, arms crossed.", ANNA, STAGING)
    assert "left half of the frame" in prompt
    assert "looking toward screen right" in prompt
    assert "behind the counter, shelves behind her" in prompt
    assert "Nobody else is in the frame" in prompt
    assert "Tired, arms crossed." in prompt


def test_still_prompt_mirrors_for_the_other_speaker() -> None:
    prompt = prompts.still_description("Smiling.", BERT, STAGING)
    assert "right half of the frame" in prompt
    assert "looking toward screen left" in prompt


def test_still_references_start_with_the_master_shot() -> None:
    note = prompts.references_note(LADEN, [ANNA], master=True)
    assert note.index("image 1 is the master shot") < note.index("image 2 shows the location") < note.index("image 3 is the character sheet of Anna")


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
