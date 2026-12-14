from factories import character, dialogue, narration, screenplay

from xfaktor import prompts
from xfaktor.models import Position, Shot

EPISODE = screenplay([narration(), dialogue([("anna", "Wer sind Sie?"), ("bert", "Das wissen Sie doch.")])])
ANNA, BERT = EPISODE.characters
LADEN = EPISODE.locations[0]
STAGING = [
    Position(character="anna", side="left", placement="behind the counter", backdrop="a wall of shelves"),
    Position(character="bert", side="right", placement="in front of the counter", backdrop="the shop door"),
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


def test_frame_prompt_keeps_the_wide_location_image_from_dictating_the_framing() -> None:
    prompt = prompts.frame_prompt("Close-up of a hand on a till.", EPISODE.scenes[0], LADEN, [], "STYLE")
    assert "do not copy its camera distance" in prompt


def test_master_prompt_is_a_close_two_shot_with_everyone_on_their_screen_side() -> None:
    prompt = prompts.master_description("A long counter between them.", STAGING, EPISODE.characters)
    assert prompt.startswith("Two-shot of a conversation")
    assert "much closer than in the location reference image" in prompt
    assert "Anna is on the left side of the frame, facing right: behind the counter." in prompt
    assert "Behind Anna, at the left edge of the frame: a wall of shelves." in prompt
    assert "Bert is on the right side of the frame, facing left: in front of the counter." in prompt
    assert "Behind Bert, at the right edge of the frame: the shop door." in prompt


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
    assert "reverse-angle close-up of Anna" in prompt
    assert "stands close behind Bert" in prompt
    assert "fill the left two thirds of the frame" in prompt
    assert "looking toward screen right at Bert" in prompt
    assert "back of the head at the right edge of the frame" in prompt
    assert "behind the counter" in prompt
    assert "Tired, arms crossed." in prompt


def test_each_speaker_gets_their_own_end_of_the_room_as_background() -> None:
    anna = prompts.still_description("Tired.", ANNA, BERT, STAGING)
    bert = prompts.still_description("Smiling.", BERT, ANNA, STAGING)
    assert "the background is no longer the wall across the back of image 1" in anna
    assert "at Anna's end: a wall of shelves." in anna
    assert "the shop door" not in anna
    assert "at Bert's end: the shop door." in bert


def test_still_mirrors_for_the_other_speaker() -> None:
    prompt = prompts.still_description("Smiling.", BERT, ANNA, STAGING)
    assert "fill the right two thirds of the frame" in prompt
    assert "looking toward screen left at Anna" in prompt
    assert "back of the head at the left edge of the frame" in prompt


def test_still_without_a_planned_backdrop_still_turns_the_camera() -> None:
    staging = [position.model_copy(update={"backdrop": ""}) for position in STAGING]
    assert "the end of the room that lies behind Anna" in prompts.still_description("Tired.", ANNA, BERT, staging)


def test_still_prompt_references_the_master_and_only_the_speakers_sheet() -> None:
    prompt = prompts.still_prompt("DESCRIPTION", EPISODE.scenes[1], ANNA, "STYLE")
    assert prompt.startswith("DESCRIPTION")
    assert "coat of anna" in prompt
    assert "coat of bert" not in prompt
    assert "Image 1 is the two-shot" in prompt
    assert "Image 2 is the character sheet of Anna" in prompt
    assert "location" not in prompt


def test_video_prompt_leads_with_the_action_and_demands_one_take_without_forbidding_camera_moves() -> None:
    prompt = prompts.video_prompt(Shot(visible_characters=[], keyframe="k", motion="She wipes the counter.", ambience="cloth on wood, fridge hum."))
    assert prompt.startswith("She wipes the counter. The action begins in the first second")
    assert "One continuous shot without cuts" in prompt
    assert "clearly audible as recorded on set: cloth on wood, fridge hum. No speech, no music." in prompt
    for banned in ("locked-off", "tripod", "no zoom", "no pan"):
        assert banned not in prompt


def test_calm_video_prompt_drops_the_action_but_keeps_the_rules() -> None:
    prompt = prompts.calm_video_prompt(Shot(visible_characters=[], keyframe="k", motion="The tentacle drags him away.", ambience="wet slithering."))
    assert "tentacle" not in prompt
    assert "One continuous shot without cuts" in prompt
    assert prompt.endswith("No speech, no music.")


def test_director_may_move_the_camera_transform_things_and_change_the_light() -> None:
    for text in (prompts.DIRECTOR_SYSTEM, Shot.model_fields["motion"].description, prompts.VIDEO_RULES):
        for banned in ("locked-off", "camera never moves", "camera does not move", "nothing transforms",
                       "light does not change", "pure atmosphere", "objects and the room stay"):
            assert banned not in text

def test_character_sheet_prompt_still_names_the_character() -> None:
    assert "Anna" in prompts.sheet_prompt(character("anna"))
