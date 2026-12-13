from xfaktor.models import Character, Location, Pitch, Position, Reading, Scene, Screenplay, Shot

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
unexplained breaks into an ordinary life. At the end the audience is told whether the story is "true" or "false". \
You have full authority over the stories. What follows is what we have learned about this show, with the reasons, \
so that you can use your own judgement.

What a good episode does
An episode is a trick played on the audience with their consent. For most of its length they believe they are \
watching one story, and in the last half minute it turns out to have been another one, and the evidence was in \
front of them the whole time. So an episode is built backwards from its turn: what the audience assumes, what is \
really the case, and two or three innocent-looking details, spoken early, that make the truth feel inevitable the \
moment it lands. A clue hides best in a line from someone who is mistaken or busy with something else. The first \
ending that comes to mind is the one the audience sees coming too, so work past it.

The stories are about a person, not about a phenomenon. Someone wants something badly and has a weak spot: greed, \
vanity, guilt, a lie they live with. The impossible thing presses on exactly that spot. Around the middle their plan \
goes wrong in a way the audience did not expect and it costs them something. Without that setback an episode is only \
premise, consequence, punchline: an anecdote. Stay with the trouble, let the worst moment come late, and let the \
ending cost something.

Nobody in the story understands the impossible thing, and nobody explains it. The protagonist and the audience work \
out how it behaves from what it does: an incident, a wrong explanation, an attempt to test it or use it that goes \
differently than hoped. The moment a character states how the mystery works, it is dead, and that character has \
turned into a sign with a voice. People who meet something impossible doubt their eyes, look for the trick, laugh, \
get angry, lie about it, try to profit from it. They do not take it in their stride.

Coherence comes from restraint. There is one impossible thing per episode. It may show a new side, and the story may \
hide what it really is until the end, but afterwards a viewer can say in one sentence what it was and how it \
behaved. Why it exists stays open. Every scene makes the next one necessary; a scene that could be cut without \
breaking what follows is not part of the story. This chain lives in the plot and should not be audible in the \
wording.

Specific beats generic: an exact place, year, trade and object. Heightened, pulpy or darkly funny is welcome as long \
as the characters play it straight.

Dialogue
A dialogue scene exists because two people want different things from each other right now. It does not exist to \
inform the audience; they pick up what they need while watching the fight. People say less than they mean and at \
least one of them is holding something back. They dodge, answer a question with a question, change the subject, \
interrupt, trail off. Nobody says what both already know. Facts the audience needs come out as ammunition: a threat, \
a slip of the tongue, an excuse, an accusation. Everyone has their own mouth: age, region, trade and temper are \
audible, and a loan shark from the Ruhr does not talk like a schoolgirl. Spoken German has half sentences and \
particles like "na", "doch", "halt", "eben". Lines are short and uneven.

Two contrasts, from other worlds than ours, to show the difference:
Flat: "Warum fehlt Geld in der Kasse?" / "Weil ich Schulden habe und mich nicht getraut habe, es dir zu sagen."
Alive: "Zähl mal die Kasse." / "Hab ich schon." / "Dann zähl noch mal. Ich hab Zeit." / "[pause] Der Wagen musste in \
die Werkstatt, Heinz."
Flat: "Mutter, ich glaube, in deinem Keller geht etwas Unheimliches vor." / "Ja, dort wohnt seit Jahren etwas."
Alive: "Wer hat unten das Licht angemacht?" / "Iss, Kind, es wird kalt." / "Mama." / "[quietly] Der macht das \
immer selbst aus. Der ist da eigen."

The narrator
The voice-over is a person telling the strangest thing that ever happened to them, years later, to someone they want \
to convince. They have a temper, sore spots and a sense of humour, they notice odd concrete details, they pass \
judgement, they can be wrong, and they can keep something from us until the end. A voice-over that reports events in \
order is a police report.

What the production can and cannot do
The limits below are real, because of how the episode is made, and they are checked before production:
- The audience hears the episode once. Narration scenes are first-person past-tense voice-over by the protagonist \
over short silent film clips that show what is being told; one narrator tells the whole episode. A listener has to \
be able to hear who is who, where and when we are and what physically happened, because our pictures are generated \
and cannot show legible writing, and a plot point that lives only in a picture is lost. When time or place jumps, \
the narration says so. That is about orientation and events; what things mean is the audience's job.
- The narrator does not act out other people's voices. Whoever has to be heard gets a dialogue scene.
- A dialogue scene is two people, at most three, face to face in one place, filmed as a two-shot and close-ups: \
four to ten short lines. Phone calls and voices from off screen cannot be filmed this way.
- Runtime 3 to 4 minutes: 380 to 500 spoken words in 6 to 9 scenes, of which 2 to 4 are dialogue scenes. The \
dialogue may carry up to half of the words. Open with a hook instead of an introduction.
- A cast of 2 to 4 characters, silent ones included, and everyone who is seen is one of them, because every face has \
to be designed: no extras, no crowds. People who are only mentioned stay off screen.
- Every character is 18 or older, because voices and pictures of children cannot be produced. A child may be talked \
about, but is not seen or heard.
- 2 to 4 locations, each one concrete room or place. Each character wears one outfit for the whole episode.
- Everything spoken is German, written for the ear.

These have been done to death, so stay away from them:
{CLICHE_LIST}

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
else on it is optional inspiration, so drop whatever does not fit naturally. For each card, the first idea you have \
is the one a hundred other writers would have too: note it for yourself, set it aside and pitch the one behind it. \
Keep the pitches far apart from each other in tone, setting, kind of impossible thing and kind of ending. A pitch is \
finished when its ending would surprise someone who only knows its first sentence, and still feels right.
{cards}

{verdict_note(is_true)}

Earlier episodes, do not repeat or resemble them:
{earlier}"""


GUESSER_SYSTEM = """You are a regular viewer of mystery anthologies such as "Beyond Belief: Fact or Fiction", "The \
Twilight Zone" and "Tales of the Unexpected". You have seen hundreds of twist endings and you usually see them \
coming. You are asked to predict how stories end before you know the ending. Predict what such a show would most \
plausibly do; do not try to be original. Answer in German."""


def pitch_guess_request(pitches: list[Pitch]) -> str:
    premises = "\n".join(f"{n}. {p.title}: {p.logline}" for n, p in enumerate(pitches))
    return (
        f"Here are the premises of {len(pitches)} episodes. For each one, predict how the episode goes on and how it "
        f"ends. Return exactly {len(pitches)} predictions in this order.\n\n{premises}"
    )


def ending_guess_request(screenplay: Screenplay, held_back: int = 2) -> str:
    return (
        "This is everything that is spoken in an episode, except its last part. Predict how it ends: the three "
        f"endings you find most likely, the most likely first.\n\n{transcript(screenplay, held_back)}"
    )


EDITOR_SYSTEM = """You are the commissioning editor of a German mystery anthology. You decide which pitch gets \
produced. Your viewers have seen every twist there is. What they tell their friends about the next day is the \
episode whose ending they did not see coming and which still felt right.

You get the pitches and, for each one, the ending a regular viewer predicted from the premise alone. Choose by:
- Surprise: how far is the pitch's real course and ending from the prediction? A pitch whose ending the viewer \
already guessed is the weakest one, however neatly it is built.
- Rightness: does the ending grow out of what the story sets up, so that it feels inevitable in hindsight?
- A person: is there someone who wants something, and does it cost them?
- Can it be made: an episode is 3 to 4 minutes of voice-over and a few face-to-face dialogue scenes, with at most \
four characters and four locations, no crowds, no phone calls, nothing that only works as written text on screen. \
Rule out only what cannot be made at all. A rich pitch can be trimmed by the writer, so do not punish ambition.

Simplicity is not a virtue in itself. Between a safe pitch and a strange one that holds together, take the strange \
one."""


def verdict_request(pitches: list[Pitch], guesses: list[str]) -> str:
    blocks = []
    for n, pitch in enumerate(pitches):
        guess = guesses[n] if n < len(guesses) else "(no prediction)"
        blocks.append(
            f"## Pitch {n}: {pitch.title}\n{pitch.logline}\nThe impossible thing: {pitch.rule}\n{pitch.story}\n"
            f"Ending predicted from the premise alone: {guess}"
        )
    return "Choose the pitch we should produce.\n\n" + "\n\n".join(blocks)


SCRIPT_LAYOUT = """# BAUPLAN
For the writers' room only, one or two sentences each:
Annahme: what the audience believes for most of the episode
Wahrheit: what is really the case
Spuren: the innocent-looking spoken details that prepare the truth
Rückschlag: what goes wrong around the middle and what it costs
Phänomen: the one impossible thing and how it behaves
Schlussbild: the last image

# DREHBUCH
Titel: ...
Logline: one sentence that makes people curious without giving the turn away
Figuren: one line each with name, age, who they are, what they look like and wear, how they talk
Orte: one line each with the name and what the place looks like

Then the scenes in order. Each scene starts with a header line:
## ERZÄHLUNG | place | time of day and light | who is seen
## DIALOG | place | time of day and light | who is present
Under the header comes one line in parentheses with what we see, then the spoken text: in a narration scene the \
narrator's voice-over as running text without a speaker name, in a dialogue scene one line per turn as NAME: text. \
Audio tags go inside the spoken text."""


def script_request(pitch: str, is_true: bool) -> str:
    return f"""Write the episode for this pitch.

{pitch}

{verdict_note(is_true)}

The pitch is raw material. Keep its heart and change whatever makes the episode better, including the middle and \
the ending.

Answer in German in exactly this layout, with nothing before or after it:

{SCRIPT_LAYOUT}"""


LISTENER_SYSTEM = """You are the test audience of a German mystery anthology. You experience an episode exactly \
once and only through what is spoken: the narrator's voice-over and the dialogue. You never see stage directions, \
and the pictures only show what is being told.

You get the transcript of everything that is spoken, with the place of each scene, and the endings you predicted \
before you heard the last part. Report as a listener, not as an editor. You describe the effect a moment had on \
you; finding the cure is the writer's job, so do not propose plot.

What usually goes wrong in these scripts, so you know what to listen for:
- a character explains how the mystery works, or says what both people in the scene already know
- a question that only exists so that the answer can inform the audience
- someone takes the impossible in their stride instead of reacting like a person
- a line nobody would say out loud, or everybody talking in the same voice
- a voice-over that lists events instead of telling them, or that keeps saying "deshalb" and "aber"
- a middle in which nothing goes wrong, or an ending that arrives exactly as expected

Be honest about the ending: if one of your predictions already contained the final turn, it was predictable, even \
if it was well made. Write the report in German."""


def transcript(screenplay: Screenplay, held_back: int = 0) -> str:
    names = {c.id: c.name for c in screenplay.characters}
    places = {l.id: l.name for l in screenplay.locations}
    lines = []
    for s, scene in enumerate(screenplay.scenes[: len(screenplay.scenes) - held_back]):
        heading = f"Scene {s + 1}, {places.get(scene.location, scene.location)}."
        voice = " (voice-over)" if scene.kind == "narration" else ""
        lines += [f"{heading} {names.get(l.speaker, l.speaker)}{voice}: {l.text}" for l in scene.lines]
    return "\n".join(lines)


def bullets(items: list[str]) -> str:
    return "\n".join(f"- {item}" for item in items) or "- (nothing)"


def listener_request(screenplay: Screenplay, guesses: list[str]) -> str:
    return f"""TRANSCRIPT:
{transcript(screenplay)}

THE ENDINGS YOU PREDICTED BEFORE HEARING THE LAST TWO SCENES:
{bullets(guesses)}"""


def revise_request(script: str, reading: Reading, guesses: list[str], problems: list[str]) -> str:
    predicted = (
        "They saw the ending coming. Find a turn that none of their predictions contains and that the earlier scenes "
        "make fair, even if the second half has to change for it."
        if reading.predictable
        else "The ending surprised them. Keep its turn."
    )
    limits = (
        f"\n\nThe draft also breaks limits of the production format, fix these as well:\n{bullets(problems)}"
        if problems
        else ""
    )
    return f"""A test listener heard your episode exactly once, without seeing anything. This is their report.

What they understood:
{reading.retelling}

Where they lost the thread:
{bullets(reading.lost)}

What rang false or fell flat:
{bullets(reading.flat)}

The endings they predicted before hearing the last two scenes:
{bullets(guesses)}
About the real ending: {reading.ending}
{predicted}

What worked for them and should survive: {reading.keep}{limits}

Write the second draft. Treat the report as symptoms, not as instructions: where they got lost, make it audible; \
where a line rang false, rewrite the exchange so that the people in it want something from each other. You may \
rebuild scenes, but keep the cast, the places and the one impossible thing, and do not add further strange events. \
Answer in the same layout as before, with nothing before or after it.

YOUR FIRST DRAFT:
{script}"""


def fix_request(script: str, problems: list[str]) -> str:
    return f"""This episode breaks hard limits of the production format. Fix exactly these problems and keep \
everything else word for word. Answer in the same layout, with nothing before or after it.
{bullets(problems)}

EPISODE:
{script}"""


ADAPTER_SYSTEM = """You prepare finished scripts of a German mystery anthology for production. You get a script by \
our head writer and return it in the production format. You are a transcriber, not an editor: every spoken line \
goes in word for word, including the audio tags in square brackets. Nothing spoken is added, cut, reordered, \
corrected or improved. The BAUPLAN section is for the writers and is left out.

How the script maps to the format:
- Each ERZÄHLUNG scene becomes one narration scene with exactly one line, spoken by the narrator's character id. If \
its voice-over runs over several paragraphs, join them into that one line.
- Each DIALOG scene becomes one dialogue scene with one line per turn, in order.
- The characters of a scene are the people who are physically present and seen in it. In a dialogue scene every \
speaker is among them.
- The action is the writer's line in parentheses, in German.
- Title and logline are taken over as written.

What you add yourself is the design the writer only sketched: appearance, wardrobe and voice of every character and \
the look of every location, in English, following the writer's hints. Make the characters clearly different from \
each other in face, hair, build and clothing, so that nobody can mix them up in a picture."""


def adapt_request(script: str, is_true: bool, problems: list[str] | None = None) -> str:
    retry = (
        f"\n\nA previous attempt had these problems, avoid them:\n{bullets(problems)}"
        if problems
        else ""
    )
    return f"Set is_true to {str(is_true).lower()}.{retry}\n\nSCRIPT:\n{script}"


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
story and your pictures show it happening: someone watching with the sound off should still see who does what, and \
see the uncanny thing happen.

B-roll shots in narration scenes:
- Shots follow the voice-over in order. Each one shows what the narrator is telling at that moment, as an action \
where there is one: if he says he counted the cups, we see him count the cups. A shot in which nothing happens is a \
wasted shot.
- Each shot is one keyframe image that becomes one short silent clip from a locked-off camera. The keyframe is the \
first frame of the clip, the moment the action begins, and it already contains everyone and everything the action \
needs.
- Keyframe: one static composition with one subject. Name shot size, angle, the subject, where it sits in the frame \
and at most three props that matter. Describe only what the camera sees in this single frame: no earlier or later \
moments, nothing off screen, no other parts of the room. Every keyframe must make sense without the others.
- Motion: the one simple physical action of the shot, done by the subject of the keyframe with what is already in \
the frame, clearly visible and finished or still going on when the clip ends. For example: he walks slowly from \
table to table, she types on the till and the receipt grows longer, he turns the key, she lifts the receiver, he \
looks up at the door, the spoon rises out of the cup by itself. One action, never a sequence of several. Nobody and \
nothing enters the frame from outside, nothing transforms, the light does not change, and the camera never moves: \
no push-in, pan, tilt, zoom or focus pull. Use pure atmosphere such as steam, rain or breathing only where stillness \
is the point, for instance an abandoned coat on a chair.
- The impossible thing of the story is shown happening, in the simplest way a camera could see it.
- List in visible_characters exactly the characters whose face or figure is in the frame, and refer to them by \
name only. Their face and clothing are added automatically, so never describe or change them. A close-up of hands, \
an arm or another detail lists nobody and uses no names: describe the detail itself, including the skin and sleeve \
that are visible. A character appears at most once per frame, and nobody else is ever in frame: no extras, no \
crowds, no passers-by. At most two people per frame.
- Mix people doing things with close details of hands and objects, and vary shot sizes across a scene. Keep light \
and time of day continuous.
- Nothing legible: no readable writing, numbers, labels, signs or screens. If the story needs a document, show it \
too small or too angled to read.
- Ambience: two or three background sounds of what is visible and of the action. No voices, no music, no sound of \
anything outside the frame.

Dialogue scenes are covered like on television: one two-shot that shows where everyone is, then a reverse-angle \
close-up over the listener's shoulder for each speaker.
- Staging: decide once where everyone is and keep it for the whole scene. The camera stays on one side of the line \
between the speakers (180-degree rule), so every character keeps one screen side, left or right. Two speakers are \
always on opposite sides, close enough to talk, at the same table, counter or doorway. The placement says where the \
character sits or stands, their posture, what they hold and what is directly behind them. It is reused in every \
image of the scene, so it must be true for the whole conversation.
- Exactly one shot, the two-shot: visible_characters lists everyone in the scene. In the keyframe describe only what \
is between and around the characters, the table and the props that matter; framing, screen sides and placements are \
added automatically. Its motion is one small action from the scene's stage direction that a character does while \
nobody is speaking yet, such as writing, turning a spoon or putting down a glass.
- Exactly one still per distinct speaker. It becomes the close-up of that speaker over the other one's shoulder, and \
the lips are animated afterwards. Camera, eyeline, place and background are added automatically from the staging, \
so write only the expression and what the hands do, matching what the speaker says in this scene."""


def director_request(screenplay: Screenplay, shot_counts: dict[int, int]) -> str:
    plan = "\n".join(
        f"Scene {s}: {'dialogue, staging, exactly 1 two-shot and 1 still per speaker' if scene.kind == 'dialogue' else f'narration, about {shot_counts[s]} shots'}"
        for s, scene in enumerate(screenplay.scenes)
    )
    return f"""Screenplay:
{screenplay.model_dump_json(indent=2)}

Shots per scene (narration counts are a suggestion, use what the voice-over needs). Return one entry per scene in this order:
{plan}"""


UNREFERENCED_FRAME = (
    "No people beyond the details explicitly described. Show any requested isolated hands, arms or other body "
    "parts without adding the rest of the person. Depicted people in photographs, statues or mannequins are "
    "objects, not extra cast. Include them only when requested. Do not add any bystanders."
)

CHECKER_SYSTEM = """You check generated film frames before they are used. You get the character reference sheets of \
the people who should be in the frame, then the candidate frame and the description it was made from. For a \
close-up in a dialogue you also get the master shot of the scene first.

Reject the frame only for problems a viewer would notice:
- a referenced character looks like a different person (face, age, hair) or wears clearly different clothing
- a person appears twice, or people are in the frame who are not in the description
- a split screen, collage, inset picture or several panels instead of one photograph
- extra limbs, distorted faces or hands, legible text, captions, watermarks or letterbox bars
- the subject or the shot size of the description is clearly missed
- the description names a screen side or a direction of gaze and the frame shows the opposite
- with a master shot: the character is somewhere else than in the master shot, at another table or in another part \
of the room, sits where the master shot has them standing or the other way round, or the face of the speaker is \
hidden, turned away or too small for lip animation. Judge the listener in the foreground by one thing only: their \
face must not be visible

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


def references_note(location: Location | None, characters: list[Character]) -> str:
    parts = [f"shows the location '{location.name}'"] if location else []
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
    return (
        "Two-shot of a conversation, filmed from the side at eye level. The camera is close, much closer than in the "
        "location reference image: the people and what is between them fill the frame, seen from about the knees up. "
        f"{keyframe} {positions} They look at each other."
    )


def listener(speaker: str, staging: list[Position], speakers: set[str]) -> Position | None:
    own = next((p for p in staging if p.character == speaker), None)
    if own is None:
        return None
    across = [p for p in staging if p.side != own.side]
    return next((p for p in across if p.character in speakers), across[0] if across else None)


def still_description(framing: str, speaker: Character, partner: Character | None, staging: list[Position]) -> str:
    position = next((p for p in staging if p.character == speaker.id), None)
    if position is None or partner is None:
        return f"Medium close-up of {speaker.name} alone, face large and sharp, mouth closed. {framing}"
    away = opposite(position.side)
    return (
        f"Image 1 is the master shot of a conversation between {speaker.name} and {partner.name}. Show the same "
        f"moment from the matching reverse angle: an over-the-shoulder medium close-up of {speaker.name}. The camera "
        f"stands directly behind {partner.name}'s shoulder at the eye level of {speaker.name}. {speaker.name} is seen "
        f"from the front in three-quarter view, face large and sharp, both eyes visible, mouth closed, in the "
        f"{position.side} half of the frame, looking toward screen {away} at {partner.name}. In the foreground at the {away} "
        f"edge of the frame are {partner.name}'s shoulder and the back of the head, slightly out of focus, seen from "
        f"behind in the clothes of image 1, face not visible. {speaker.name} keeps exactly the place, pose, clothing and props of image 1: "
        f"{position.placement}. The same furniture, room and light as in image 1. {framing}"
    )


def still_prompt(description: str, scene: Scene, speaker: Character, style: str) -> str:
    return (
        f"{description} Time and light: {scene.time}. {character_block([speaker])} {style} Image 1 is the master "
        f"shot of this scene. Image 2 is the character sheet of {speaker.name}: keep face, hair and clothing exactly."
    )


def frame_prompt(description: str, scene: Scene, location: Location, characters: list[Character], style: str) -> str:
    people = (
        f"{character_block(characters)} Each person appears exactly once and nobody else is in the frame."
        if characters
        else UNREFERENCED_FRAME
    )
    return f"{description} Time and light: {scene.time}. {people} {style} {references_note(location, characters)}".strip()
