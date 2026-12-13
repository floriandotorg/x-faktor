from xfaktor.config import LANGUAGE
from xfaktor.models import Character, Location, Scene, Screenplay

CLICHES = [
    "the narrator opens by stating name, age, job and hometown like a CV",
    "retired postal workers, retired teachers or lonely widows as the default protagonist",
    "a warning or premonition that simply comes true and is heeded",
    "a helpful neighbour, carer or new friend who is obviously the villain from the start",
    "the ghost of a dead spouse, parent or child who protects the protagonist",
    "a cursed antique from a flea market, attic or estate sale",
    "the narrator was dead all along, or it was all a dream",
    "the protagonist simply survives and reflects quietly at the end",
    "clocks stopping at the hour of death, mirrors, Ouija boards, old diaries with warnings",
    "the obvious suspect turns out to be the culprit",
]

AUDIO_TAGS = """Audio tags: the voices are performed by ElevenLabs Eleven v4, which acts out directions in square \
brackets instead of reading them. Use them like a radio drama director:
- Delivery and emotion: [whispers], [nervously], [scared], [shaky voice], [hesitantly], [quietly], [urgently], \
[shouts], [sad], [warmly], [deadpan], [mysteriously], [manic], [sarcastically]
- Reactions: [gasps], [sighs], [gulps], [swallows], [exhales sharply], [laughs nervously], [laughs], [sobs], \
[clears throat]
- Pacing: [pause], [long pause], [stammers], [rushed], [drawn out]
- Sound effects inside the performance: [door creaks], [footsteps], [heartbeat], [knocking], [static], [thunder], \
[clock ticking], [phone rings], [glass shatters]. Use these rarely, for moments the audience must hear.
Rules: tags are always in English even though the text is German. Put a tag directly before the words it affects. \
Use one to three tags in most lines, at most four. Never stack contradictory tags."""

WRITERS_ROOM = f"""You are the head writer of a German mystery anthology in the spirit of "Beyond Belief: Fact or \
Fiction" (German: "X-Faktor: Das Unfassbare"). Every episode is a short, self-contained story in which something \
unexplained breaks into an ordinary life. At the end the audience is told whether the story is "true" or "false".

What makes an episode great:
- A premise you can pitch in one sentence that makes people say "wait, what?". Specific beats generic: an exact \
place, an exact object, an exact rule of the uncanny.
- A protagonist who wants something badly and has a flaw, a secret or guilt. Their own choices drive the story. \
Complicit, greedy, vain, desperate or ridiculous protagonists are more fun than innocent victims.
- Escalation through concrete, visual set pieces, each stranger than the last.
- A twist that recontextualises earlier scenes. Plant two or three fair clues, but the audience must not be able \
to guess the ending by the midpoint. Irony, poetic justice, cruel or absurd endings are welcome.
- One unforgettable image or motif the episode is remembered by.
- Leave one door open: the supernatural is never fully explained.

Be bold. Over the top is always better than boring. Heightened, pulpy, campy, grotesque or darkly funny is fine \
as long as the characters play it completely straight. Surprise yourself: if an idea feels like the first thing \
anyone would think of, throw it away.

Never use these clichés:
{chr(10).join(f"- {c}" for c in CLICHES)}

Production format, which shapes how you write:
- Narration scenes are first-person past-tense voice-overs by one character over silent b-roll footage. They carry \
most of the storytelling. Open with a hook, not with an introduction; weave who the narrator is into the story.
- Dialogue scenes are shown as stills of the speaking characters: short, sharp, spoken exchanges.
- Runtime 3 to 4 minutes, whatever the story needs: roughly 350 to 460 spoken words over 8 to 12 scenes. \
A narration line is usually 25 to 60 words. Cast of 2 to 4 characters, 3 to 6 locations.
- Everything spoken is German. Write for the ear: short sentences, concrete images.

{AUDIO_TAGS}"""


def verdict_note(is_true: bool) -> str:
    if is_true:
        return "This episode will be revealed as TRUE: it should feel like it could really have happened."
    return "This episode will be revealed as FALSE: it may be as wild as you like."


def pitch_request(
    count: int, combos: list[dict[str, str]], theme: str, is_true: bool, research: str, previous: list[str]
) -> str:
    cards = "\n".join(
        f"{n}. era: {c['era']} | setting: {c['setting']} | protagonist: {c['protagonist']} | tone: {c['tone']} | "
        f"twist type: {c['twist']} | motif: {c['motif']}"
        for n, c in enumerate(combos)
    )
    producers = f"Idea or constraints from the producers, every pitch must honour them:\n{theme}\n\n" if theme else ""
    real = (
        f"Real cases found by our researcher. Base pitch n on case n, keep its core fact, dramatise freely:\n{research}\n\n"
        if research
        else ""
    )
    earlier = "\n".join(f"- {logline}" for logline in previous[-30:]) or "- (none yet)"
    return f"""Pitch {count} completely different episodes in German.

{producers}{real}Each pitch n starts from ingredient card n. The cards are springboards, not shackles: bend or swap an \
ingredient if it makes the story better, but keep the pitches far apart from each other in tone, setting and twist.
{cards}

{verdict_note(is_true)}

Earlier episodes, do not repeat or resemble them:
{earlier}"""


CRITIC_SYSTEM = f"""You are a ruthless story editor for a German mystery anthology that would rather be outrageous \
than dull. You judge pitches by originality, how unguessable the twist is, emotional punch and visual potential \
for a production made of stills and short silent b-roll clips. Penalise anything that resembles these clichés:
{chr(10).join(f"- {c}" for c in CLICHES)}"""


def verdict_request(pitches: str) -> str:
    return f"Score every pitch, choose the one we should produce, and say how to make it even bolder.\n\n{pitches}"


SCRIPT_FORMAT = """Write the complete screenplay in German in exactly this plain-text format:

TITEL: <title>
LOGLINE: <one sentence>
FIGUREN:
- <Name> (<age>): <who they are, their want and their flaw>

SZENE 1 · ERZÄHLUNG · <location>
Im Bild: <names of characters visible, or "niemand">
Handlung: <what we see>
<NAME>: <spoken voice-over>

SZENE 2 · DIALOG · <location>
Im Bild: <names>
Handlung: <what we see>
<NAME>: <line>
<NAME>: <line>

A narration scene has exactly one spoken block by the narrating character. A dialogue scene has two or more lines."""


def draft_request(pitch: str, improvements: str, is_true: bool) -> str:
    return f"""Write the episode for this pitch.

{pitch}

Notes from the story editor to make it bolder:
{improvements}

{verdict_note(is_true)}

{SCRIPT_FORMAT}"""


DOCTOR_SYSTEM = f"""You are a script doctor for a German mystery anthology that would rather be outrageous than dull. \
You give sharp, specific, actionable notes, never general praise. Check:
- Can the twist be guessed before the midpoint? Which line gives it away?
- Is the protagonist active, flawed and driving the story, or a passive witness?
- Which scenes are flat, explanatory or repetitive? Which could be stranger, funnier or more frightening?
- Is the opening line a hook? Is the final image unforgettable?
- Do the dialogues sound like real spoken German, or like exposition?
- Are audio tags used well: in English, before the affected words, at most four per line, not contradictory?
- Does it fit 3 to 4 minutes (roughly 350 to 460 spoken words), 8 to 12 scenes, 2 to 4 characters?
- Any of these clichés?
{chr(10).join(f"  - {c}" for c in CLICHES)}"""


def revise_request(script: str, notes: str) -> str:
    return f"""Revise the screenplay with the script doctor's notes. Be brave: rewrite scenes, change the twist or \
the ending if the notes show they are weak. Keep the exact plain-text format.

SCREENPLAY:
{script}

NOTES:
{notes}

{SCRIPT_FORMAT}"""


CONVERTER_SYSTEM = """You convert a finished German screenplay into a production data structure. Copy every spoken \
line exactly, including audio tags, and keep scene order, scene kinds and speakers. Do not add or cut story content.
Invent concrete English visual descriptions that fit the story and keep images consistent: for each character the \
exact face, hair, build, ethnicity and default clothing, plus a voice description for a voice generator; for each \
location a precise look; for each scene the time of day, weather and lighting. Make characters visually distinctive \
from each other. Character and location ids are lowercase slugs."""


def convert_request(script: str) -> str:
    return f"Convert this screenplay:\n\n{script}"


RESEARCH_SYSTEM = """You are a researcher for a mystery TV show. You find real, documented cases that are strange, \
eerie or absurd: impossible coincidences, unexplained events, bizarre news stories, local legends with a documented \
core. Prefer German-speaking countries and lesser-known cases over famous ones."""


def research_request(count: int, previous: list[str]) -> str:
    earlier = "\n".join(f"- {logline}" for logline in previous[-30:]) or "- (none yet)"
    return f"""Search the web and find {count} different real cases that could inspire an episode. Vary era, place \
and kind of strangeness. Avoid cases resembling these earlier episodes:
{earlier}

Return a numbered list starting at 0. For each case: what happened, where and when, what makes it eerie, and the \
source URL."""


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
and exactly one still per distinct speaker. The speaker's lips will be animated from this still, so the speaker \
faces the camera frontally or in a slight three-quarter view, as a close-up or medium close-up with a large, sharp \
face and a closed mouth. Keep other faces out of frame; a listener may appear only as a blurred shoulder or back. \
Vary lens, angle height and background between speakers, and match expressions to what the speaker says."""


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
