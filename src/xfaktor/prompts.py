from xfaktor.models import Character, ColdRead, Location, Position, Scene, Screenplay, Shot, Spine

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
CLICHE_LIST = "\n".join(f"- {c}" for c in CLICHES)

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

Bold premise, simple story. An episode is one strange idea followed through to its consequence:
- Premise: one sentence that makes people say "wait, what?". Specific beats generic: an exact place, an exact \
object, an exact year.
- One rule: exactly one impossible thing happens, and it follows one rule that a viewer could state in a sentence \
afterwards. Everything uncanny in the episode is that same thing going one step further. Never add a second \
phenomenon, and never bend the rule to get a twist.
- Protagonist: wants something badly and has a flaw, a secret or guilt. Complicit, greedy, vain or desperate is \
more fun than innocent. In every scene they do something because of what just happened, and it costs them.
- Chain: every scene follows from the one before with "therefore" or "but", never with "and then". A scene that \
could be cut without breaking the next one does not belong in the episode.
- Ending: a final turn that is the consequence of the rule and of the protagonist's own choice. At least two \
earlier spoken lines prepare it, so it surprises in the moment and feels inevitable a second later. Never introduce \
a new idea, character or rule in the last two scenes.
- One image or motif the episode is remembered by. It returns in the last scene.
- Leave one door open: why the impossible thing exists is never explained. What happened is always completely clear.

Heightened, pulpy or darkly funny is welcome as long as the characters play it straight. But strangeness never \
replaces sense: someone who hears the episode once must be able to retell it.

Never use these clichés:
{CLICHE_LIST}

Production format. These limits are hard, because of how the episode is made:
- The audience follows the story with their ears. Narration scenes are first-person past-tense voice-overs over \
short silent b-roll clips, and one narrator, the protagonist, tells the whole episode. Everything the audience needs \
in order to follow the plot is said out loud: who, where, when, what happened and what it meant. The pictures only \
illustrate. Never let a visual detail, a prop or written text carry a plot point on its own.
- When time or place jumps, the narration says so in its first sentence.
- The narrator reports what other people said in indirect speech and never acts out their voices. If someone else \
has to be heard, it is a dialogue scene.
- Dialogue scenes are two characters, at most three, talking face to face in one place, shown as stills of the \
speakers: two to six short, sharp lines. No phone calls, no voices from off screen.
- Open with a hook, not with an introduction; weave who the narrator is into the story.
- Runtime 3 to 4 minutes: 350 to 460 spoken words in 6 to 9 scenes, of which 2 or 3 are dialogue scenes. A \
narration line is usually 40 to 70 words.
- Cast of 2 to 4 characters, silent ones included. Every person who is seen is one of them: no extras, no crowds, \
no groups. People who are only mentioned stay off screen.
- Every character is an adult of 18 or older, because voices and pictures of children cannot be produced. A child \
may be talked about, but is never seen or heard.
- 2 to 4 locations, each one concrete room or place. Each character wears one outfit for the whole episode.
- Everything spoken is German. Write for the ear: short sentences, concrete images.

{AUDIO_TAGS}"""


def verdict_note(is_true: bool) -> str:
    if is_true:
        return "This episode will be revealed as TRUE: it should feel like it could really have happened."
    return "This episode will be revealed as FALSE: the premise may be as wild as you like."


def pitch_request(
    count: int, combos: list[dict[str, str]], theme: str, is_true: bool, research: str, previous: list[str]
) -> str:
    cards = "\n".join(
        f"{n}. " + " | ".join(f"{category}: {value}" for category, value in combo.items())
        for n, combo in enumerate(combos)
    )
    producers = f"Idea or constraints from the producers, every pitch must honour them:\n{theme}\n\n" if theme else ""
    real = (
        f"Real cases found by our researcher. Base pitch n on case n, keep its core fact, dramatise freely:\n{research}\n\n"
        if research
        else ""
    )
    earlier = "\n".join(f"- {logline}" for logline in previous[-30:]) or "- (none yet)"
    return f"""Pitch {count} completely different episodes in German.

{producers}{real}Pitch n starts from ingredient card n. Take the setting or the protagonist from the card; everything \
else on it is optional inspiration, so drop whatever does not fit naturally. A premise made of two things that belong \
together beats one that welds five together. Keep the pitches far apart from each other in tone, setting and ending.
{cards}

{verdict_note(is_true)}

Earlier episodes, do not repeat or resemble them:
{earlier}"""


EDITOR_SYSTEM = f"""You are the story editor of a German mystery anthology that is made of voice-over, stills and \
short silent b-roll clips. You decide which pitch gets produced. The show wants bold premises told as simple, clear \
stories. Judge every pitch on:
- Hook: would the one-sentence premise make someone stop and listen?
- One rule: is there exactly one impossible thing with one rule, or a pile of unrelated strange events?
- Chain: does every step follow from the one before, and does the ending follow from the rule and from the \
protagonist's own choice?
- Retellable: could someone who heard it once retell it in three sentences?
- Producible: at most four characters and four locations, no crowds, no phone calls, nothing that only works as \
written text on screen.
A wild pitch that fails on rule or chain loses against a simpler one that holds together. Penalise these clichés:
{CLICHE_LIST}"""


def verdict_request(pitches: str) -> str:
    return (
        "Choose the pitch we should produce. Then say what to leave out, merge or simplify so that it stays one "
        f"clear chain of cause and effect in three to four minutes. Do not suggest new plot ideas.\n\n{pitches}"
    )


def script_request(pitch: str, keep_simple: str, is_true: bool) -> str:
    return f"""Write the episode for this pitch.

{pitch}

The story editor's note on what to leave out or simplify:
{keep_simple}

{verdict_note(is_true)} Set is_true accordingly.

Fix the spine first, then write the scenes so that every beat of the spine is said out loud. The pitch is a starting \
point, not a checklist: drop every set piece the chain does not need."""


def fix_request(script: str, problems: list[str]) -> str:
    listed = "\n".join(f"- {p}" for p in problems)
    return f"""This episode breaks hard limits of the production format. Fix exactly these problems and keep \
everything else word for word:
{listed}

EPISODE:
{script}"""


LISTENER_SYSTEM = """You are the test listener of a German mystery anthology. You experience an episode exactly once \
and only through what is spoken: the narrator's voice-over and the dialogue. You never see the stage directions, and \
the pictures only illustrate.

You get the transcript of everything that is spoken, with the place of each scene, and after it the spine the author \
intended. Read the transcript first and retell the story from it alone. Then compare it with the spine and list every \
concrete problem:
- a moment where a first-time listener does not know who is speaking, where or when we are, or what just happened
- an event without a cause in what was said before, or a scene that could be cut without breaking anything
- a second, unrelated strange phenomenon, or a rule that changes on the way
- an ending whose preparation was never said out loud, or a setup that is never paid off
- a beat of the spine that nobody says out loud

Be strict about comprehension and silent about taste. Do not ask for more strangeness and do not propose new plot \
ideas. Set clear to true only if a first-time listener can follow the whole story and understand its ending."""


def transcript(screenplay: Screenplay) -> str:
    names = {c.id: c.name for c in screenplay.characters}
    places = {l.id: l.name for l in screenplay.locations}
    lines = []
    for s, scene in enumerate(screenplay.scenes):
        heading = f"Scene {s + 1}, {places.get(scene.location, scene.location)}."
        voice = " (voice-over)" if scene.kind == "narration" else ""
        lines += [f"{heading} {names.get(l.speaker, l.speaker)}{voice}: {l.text}" for l in scene.lines]
    return "\n".join(lines)


def listener_request(screenplay: Screenplay, spine: Spine) -> str:
    beats = "\n".join(f"- {beat}" for beat in spine.beats)
    return f"""TRANSCRIPT:
{transcript(screenplay)}

THE AUTHOR'S INTENDED SPINE:
Rule: {spine.rule}
Want: {spine.want}
{beats}
Ending: {spine.ending}"""


def revise_request(script: str, report: ColdRead) -> str:
    problems = "\n".join(f"- {p}" for p in report.problems)
    return f"""A test listener heard this episode once and got lost. Revise it so that every problem is solved.

Fix by clarifying, cutting, merging or reordering. Do not add new plot ideas, characters, locations or strange \
events; when in doubt, cut. Keep everything that already works word for word, and keep the spine and the scenes in \
agreement.

What the listener understood:
{report.retelling}
The rule as they understood it: {report.rule}
The ending as they understood it: {report.ending}

Where they got lost:
{problems}

EPISODE:
{script}"""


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
screenplay into precise English prompts for an image model and an image-to-video model. The voice-over tells the \
story; your pictures illustrate it with simple, calm b-roll.

B-roll shots in narration scenes:
- Each shot is one keyframe image that becomes one short silent clip from a locked-off camera. Think of a photograph \
that breathes.
- Keyframe: one static composition with one subject. Name shot size, angle, the subject, where it sits in the frame \
and at most three props that matter. Describe only what the camera sees in this single frame: no earlier or later \
moments, nothing off screen, no other parts of the room. Every keyframe must make sense without the others.
- List in visible_characters exactly the characters whose face or figure is in the frame, and refer to them by \
name only. Their face and clothing are added automatically, so never describe or change them. A close-up of hands, \
an arm or another detail lists nobody and uses no names: describe the detail itself, including the skin and sleeve \
that are visible. A character appears at most once per frame, and nobody else is ever in frame: no extras, no \
crowds, no passers-by.
- Prefer objects, details, hands, backs and empty places to faces. Use at most two people per frame, and no people \
at all in at least every second shot.
- Nothing legible: no readable writing, numbers, labels, signs or screens. If the story needs a document, show it \
too small or too angled to read.
- Motion: one small continuous movement that suits the still frame and can go on for the whole clip without \
changing the picture: steam rising, rain on a window, a hand slowly stirring, breathing, a curtain moving, a lamp \
swaying. No completed actions such as picking something up, opening, entering, turning around or standing up. \
Nothing enters or leaves the frame, nothing is revealed, the light does not change. The camera never moves: no \
push-in, pan, tilt, zoom or focus pull.
- Ambience: two or three continuous background sounds of what is visible. No voices, no music, no sound of anything \
outside the frame.
- Shots follow the voice-over in order and show what is being said at that moment. Vary shot sizes across a scene \
and keep light and time of day continuous.

Dialogue scenes:
- Staging: decide once where everyone is and keep it for the whole scene. The camera stays on one side of the line \
between the speakers (180-degree rule), so every character keeps one screen side, left or right. Two speakers are \
always on opposite sides. The placement says where the character stands or sits, their posture and what is directly \
behind them.
- Exactly one shot, the master shot: a wide or medium-wide view from the side that shows every character of the \
scene in their position, seen in profile or from three-quarter behind so that no mouth is clearly visible. \
visible_characters lists all of them. Describe the room and the props between them; the screen sides are added \
automatically. Its motion is as minimal as in b-roll.
- Exactly one still per distinct speaker. It becomes a medium close-up of the speaker alone, whose lips are animated \
afterwards. Screen side, eyeline and background are added automatically from the staging, so write only expression, \
posture and hands, matching what the speaker says in this scene."""


def director_request(screenplay: Screenplay, shot_counts: dict[int, int]) -> str:
    plan = "\n".join(
        f"Scene {s}: {'dialogue, staging, exactly 1 master shot and 1 still per speaker' if scene.kind == 'dialogue' else f'narration, about {shot_counts[s]} shots'}"
        for s, scene in enumerate(screenplay.scenes)
    )
    return f"""Screenplay:
{screenplay.model_dump_json(indent=2)}

Shots per scene (narration counts are a suggestion, use what the voice-over needs). Return one entry per scene in this order:
{plan}"""


CHECKER_SYSTEM = """You check generated film frames before they are used. You get the character reference sheets of \
the people who should be in the frame, then the candidate frame and the description it was made from.

Reject the frame only for problems a viewer would notice:
- a referenced character looks like a different person (face, age, hair) or wears clearly different clothing
- a person appears twice, or people are in the frame who are not in the description
- a split screen, collage, inset picture or several panels instead of one photograph
- extra limbs, distorted faces or hands, legible text, captions, watermarks or letterbox bars
- the subject or the shot size of the description is clearly missed
- the description names a screen side or a direction of gaze and the frame shows the opposite

Minor differences in lighting, angle, expression, props or background are fine, and anything the description does \
not mention is fine. If you reject, write a short English correction that can be appended to the image prompt."""

VIDEO_RULES = (
    "Use this image as the starting frame. In a single continuous shot from a locked-off camera on a tripod. "
    "No scene cuts, no zoom, no pan, no camera movement. Keep everything else the same as in the starting frame: "
    "the same people, faces, clothing, objects and room. Nothing new appears and nobody enters or leaves the frame. "
    "Nobody speaks or moves their lips. Natural motion at normal speed."
)
AMBIENCE_RULES = "Audio: only quiet ambient sound of this place. No dialogue, no music, no extra sound effects."


def video_prompt(shot: Shot) -> str:
    return f"{VIDEO_RULES} {shot.motion} {AMBIENCE_RULES} Ambience: {shot.ambience.rstrip('.')}."


def character_block(characters: list[Character]) -> str:
    return " ".join(f"{c.name} ({c.age}-year-old {c.gender}): {c.appearance}. Wearing {c.wardrobe}." for c in characters)


def references_note(location: Location | None, characters: list[Character], master: bool = False) -> str:
    parts = ["is the master shot of this scene"] if master else []
    if location:
        parts.append(f"shows the location '{location.name}'")
    parts += [f"is the character sheet of {c.name}" for c in characters]
    if not parts:
        return ""
    listed = "; ".join(f"image {n + 1} {part}" for n, part in enumerate(parts))
    rules = []
    if location:
        rules.append(
            "Match the architecture, materials, colours and light of the location, but show only what this framing "
            "would see and do not add its other furniture or props."
        )
    if characters:
        rules.append("Keep faces, hair and clothing exactly as in the character sheets.")
    return f"Reference images: {listed}. {' '.join(rules)}"


def sheet_prompt(character: Character) -> str:
    return (
        f"Character reference sheet of {character_block([character])} "
        "Three views side by side: front, three-quarter and profile, head and upper body, neutral expression, "
        "empty hands, plain light-grey background, soft even studio light. Photorealistic, 35mm film look, no text."
    )


def plate_prompt(location: Location) -> str:
    return f"Establishing reference photo of {location.look}. No people. Photorealistic, 35mm film look, no text."


def opposite(side: str) -> str:
    return "right" if side == "left" else "left"


def master_description(keyframe: str, staging: list[Position], characters: list[Character]) -> str:
    names = {c.id: c.name for c in characters}
    positions = " ".join(
        f"{names[p.character]} is on the {p.side} side of the frame, facing {opposite(p.side)}: {p.placement}."
        for p in staging
        if p.character in names
    )
    return f"{keyframe} {positions}".strip()


def still_description(framing: str, speaker: Character, staging: list[Position]) -> str:
    position = next((p for p in staging if p.character == speaker.id), None)
    if position is None:
        return f"Medium close-up of {speaker.name} alone, face large and sharp, mouth closed. {framing}"
    return (
        f"Medium close-up of {speaker.name} alone, in the same room, light and moment as the master shot, exactly "
        f"where the master shot places them: {position.placement}. {speaker.name} is in the {position.side} half of "
        f"the frame in three-quarter view, body turned and looking toward screen {opposite(position.side)}, at "
        "someone just outside the frame. Both eyes visible, face large and sharp, mouth closed. Nobody else is in "
        f"the frame. {framing}"
    )


def frame_prompt(
    description: str, scene: Scene, location: Location, characters: list[Character], style: str, master: bool = False
) -> str:
    people = (
        f"{character_block(characters)} Each person appears exactly once and nobody else is in the frame."
        if characters
        else "No people in the frame."
    )
    return (
        f"{description} Time and light: {scene.time}. {people} {style} "
        f"{references_note(location, characters, master)}"
    ).strip()
