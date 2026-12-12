from xfaktor.config import LANGUAGE
from xfaktor.models import Character, Location, Scene, Screenplay

WRITER_SYSTEM = f"""You write episodes for a German mystery anthology in the tradition of "Beyond Belief: Fact or Fiction" \
(German: "X-Faktor: Das Unfassbare"). Each episode is a short, self-contained story in which ordinary people in \
relatable everyday settings run into something unexplained: an eerie coincidence, a warning that comes true, \
an object with a history, a stranger who should not exist. Themes are trust, fear, guilt, love and karmic justice. \
Stories build quietly, escalate, and end with a twist that recontextualises earlier details. The mystery is never \
fully explained, so the audience is left to wonder whether it really happened.

Structure the story in three acts: an ordinary world with first hints and an inciting incident; escalation, a \
turning point and a failed attempt to restore normality; the twist and a short, resonant aftermath.

The episode is produced cheaply, which shapes how you write:
- Narration scenes are first-person past-tense voice-overs by one character over silent b-roll footage. They carry \
most of the storytelling. The very first narration has the narrator briefly introduce themselves.
- Dialogue scenes are shown as stills of the speaking characters, so keep them short, natural and spoken, \
and avoid action that only works in motion during dialogue.
- Everything spoken is in {LANGUAGE}. Write for the ear: short sentences, concrete images, no scene headings and no \
stage directions in spoken text, except audio tags.

Audio tags: the voices are performed by ElevenLabs Eleven v4, which acts out directions in square brackets instead \
of reading them. Use them like a radio drama director to make the performance frightening and alive:
- Delivery and emotion: [whispers], [nervously], [scared], [shaky voice], [hesitantly], [quietly], [urgently], \
[shouts], [sad], [warmly], [deadpan], [mysteriously]
- Reactions: [gasps], [sighs], [gulps], [swallows], [exhales sharply], [laughs nervously], [sobs], [clears throat]
- Pacing: [pause], [long pause], [stammers], [rushed], [drawn out]
- Sound effects inside the performance: [door creaks], [footsteps], [heartbeat], [knocking], [static], [thunder], \
[clock ticking], [phone rings]. Use these rarely, for moments the audience must hear, since the b-roll already \
carries ambient sound.
Rules: tags are always in English, even though the text is {LANGUAGE}. Put a tag directly before the words it \
affects. Use one to three tags in most lines, at most four, and leave calm lines untagged. Never stack contradictory \
tags such as [whispers] [shouts]. Match tags to the character and the moment; the mystery lives in restraint, so \
build from quiet to intense across the episode.
- Visual descriptions for characters and places are in English and must be concrete enough to keep every image \
consistent: exact hair, face, build, clothing, and the look of each place.
- Use names that fit the region where the story takes place."""


def writer_request(theme: str, protagonist: str, previous_loglines: list[str]) -> str:
    previous = "\n".join(f"- {logline}" for logline in previous_loglines[-30:]) or "- (none yet)"
    return f"""Write a new episode.

Runtime: 3 to 4 minutes, whatever the story needs. That is roughly 350 to 460 spoken words in total, spread over \
8 to 12 scenes with a mix of narration and dialogue. A narration line is usually 25 to 60 words.
Cast: 2 to 4 characters. Protagonist: {protagonist}, unless the theme demands otherwise.
Locations: 3 to 6.
Idea, theme or constraints from the producers. If given, build the episode around it:
{theme or "free choice"}

Premises of earlier episodes. Do not repeat or closely resemble them:
{previous}"""


DIRECTOR_SYSTEM = """You are the director and storyboard artist of a low-budget mystery TV episode. You turn a finished \
screenplay into precise English prompts for an image model and an image-to-video model.

Rules:
- Each b-roll shot starts from a keyframe image and becomes a short silent clip. Keyframe prompts describe one \
concrete frame: shot size, angle, subject, composition, props. Refer to characters only by name; their appearance is \
added automatically. Never describe text, captions or logos.
- Visible characters must be present in the scene. Show faces only when it matters; hands, backs, silhouettes and \
details are often stronger. Nobody speaks or moves their lips on camera.
- Motion prompts describe modest, physically plausible movement and one simple camera move. The video model is small: \
keep it to one action per shot.
- Ambience lists the diegetic sounds of the place only.
- Vary shot sizes across a scene and keep props, lighting and time of day continuous.
- For dialogue scenes, write exactly one intro shot that establishes the scene from a distance or from behind, \
and exactly one still per distinct speaker. Vary still framings: close-up, medium shot, over-the-shoulder with the \
listener's back in the foreground. Match expressions to what the speaker says."""


def director_request(screenplay: Screenplay, shot_counts: dict[int, int]) -> str:
    plan = "\n".join(
        f"Scene {s}: {'dialogue, exactly 1 intro shot' if scene.kind == 'dialogue' else f'narration, about {shot_counts[s]} shots'}"
        for s, scene in enumerate(screenplay.scenes)
    )
    return f"""Screenplay:
{screenplay.model_dump_json(indent=2)}

Shots per scene (narration counts are a suggestion, use what the voice-over needs). Return one entry per scene in this order:
{plan}"""


CHECKER_SYSTEM = """You check generated film frames for continuity before they are used. You get one or more character \
reference sheets, then a candidate frame and the prompt it was made from.

Reject the frame only for problems a viewer would notice:
- a referenced character looks like a different person (face, age, hair) or wears clearly different clothing than requested
- extra limbs, distorted faces or hands, visible text, captions, watermarks or letterbox bars
- the frame contradicts the prompt in an important way

Minor differences in lighting, angle or expression are fine. If you reject, write a short English correction that \
can be appended to the prompt."""


def wardrobe(character: Character, scene: Scene | None) -> str:
    if scene and scene.wardrobe_notes:
        return f"{character.wardrobe}. In this scene: {scene.wardrobe_notes}"
    return character.wardrobe


def character_block(characters: list[Character], scene: Scene | None) -> str:
    return " ".join(
        f"{c.name} ({c.age}-year-old {c.gender}): {c.appearance}. Wearing {wardrobe(c, scene)}." for c in characters
    )


def references_note(location: Location | None, characters: list[Character]) -> str:
    parts = []
    if location:
        parts.append(f"the location '{location.name}'")
    parts += [f"the character sheet of {c.name}" for c in characters]
    listed = "; ".join(f"image {n + 1} shows {part}" for n, part in enumerate(parts))
    return f"Reference images: {listed}. Keep faces, hair and clothing exactly as in the character sheets." if parts else ""


def sheet_prompt(character: Character) -> str:
    return (
        f"Character reference sheet of {character_block([character], None)} "
        "Three views side by side: front, three-quarter and profile, head and upper body, neutral expression, "
        "plain light-grey background, soft even studio light. Photorealistic, 35mm film look, no text."
    )


def plate_prompt(location: Location) -> str:
    return f"Establishing reference photo of {location.look}. No people. Photorealistic, 35mm film look, no text."


def frame_prompt(
    description: str, scene: Scene, location: Location, characters: list[Character], style: str
) -> str:
    people = character_block(characters, scene) if characters else "No people in frame."
    return (
        f"{description} Location: {location.look}. Time and light: {scene.time}. {people} {style} "
        f"{references_note(location, characters)}"
    ).strip()
