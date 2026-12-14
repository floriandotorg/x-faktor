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
What follows is what we have learned about this show, with the reasons, so that you can use your own judgement.

What matters most
The audience hears an episode once, at speaking pace, and cannot go back. An episode works when someone who heard it \
once can retell it to a friend in three sentences and the friend says "no way". An episode nobody can retell has \
failed, however clever it is. Our recent episodes failed in exactly this way: too much plot for four minutes, \
squeezed into hints, note-form narration and one-word dialogue until nobody could follow. So being understood comes \
first, and everything below serves it.

A small story, told fully
An episode has about 450 spoken words. That is room for one strange idea and four or five things that happen because \
of it. Choose a story that small, and then tell it with room to breathe. When you notice that you are shortening \
sentences to make everything fit, the story is too big: cut an event, never the words that make an event \
understandable.

What an episode is made of
- One impossible thing with one way of behaving, which a viewer could state in a sentence afterwards. Everything \
strange in the episode is that same thing going one step further. What it does is said out loud in plain words at \
least once, usually by the narrator. Why it exists stays open.
- One person who wants something badly and has a weak spot: greed, vanity, guilt, a lie they live with. Flawed is \
more fun than innocent. The impossible thing presses on that spot.
- A chain: every scene happens because of the one before. The protagonist does something about what just happened, \
and it makes things worse or costs them something. A scene that could be cut without breaking the next one is not \
part of the story.
- An ending that lands: the last consequence of the impossible thing and of what the protagonist chose to do. It can \
be a turn, a punishment, a dark joke or a last image. The audience understands it in the moment it happens, without \
thinking back or working anything out. A surprising ending that has to be decoded is worse than an expected one that \
lands. Nothing new appears in the last two scenes: no new rule, person or fact.
- People react like people. Someone who meets something impossible doubts their eyes, looks for the trick, laughs, \
gets scared or tries to profit from it. They are welcome to say plainly what they saw and what they think is going \
on, because the audience needs that to follow. Only a lecture on why it happens kills the mystery.

Specific beats generic: an exact place, year, trade and object. Heightened, pulpy or darkly funny is welcome as long \
as the characters play it straight.

The narrator
The voice-over is the protagonist telling the strangest thing that ever happened to them, years later, to someone \
across a kitchen table. They tell it in whole sentences and in order, and they say plainly what happened, where, \
when and who was there. They have a temper and a sense of humour, they notice odd concrete details and they pass \
judgement. They never talk in note form ("Pleite. Vierzig Euro. Ein Dienstag."), and they never skip a step the \
listener needs. When time or place changes, the first sentence of the narration says so. The last sentence before a \
dialogue scene tells us who is about to meet whom.

Dialogue
A dialogue scene shows a moment that is too good to be summarised: two people face to face, one wants something from \
the other, and at the end of the scene something has changed: a decision, a threat, a refusal, a discovery. It has \
to work for someone who only listens:
- The first line makes clear what the two are talking about.
- Every line answers the line before it. People may lie, dodge or be rude, but in a way the audience sees through at \
once. A listener never has to wonder what a line refers to.
- People speak in complete sentences of natural spoken German, usually 8 to 25 words per line. One-word answers and \
fragments are rare exceptions. They lose the listener, and they cannot be filmed, because every line becomes its own \
close-up and a close-up of one second is only a flicker.
- Whatever matters for the plot is said in plain words by someone: what they see, what they want, what they are \
going to do.
- Everyone has their own mouth: age, region, trade and temper are audible.

This exchange from a completely different kind of show has the plainness and the pull we are after. Take the \
register from it, nothing else:
"Sie haben meinen Hund überfahren, Herr Brandt. Ich hab es vom Küchenfenster aus gesehen."
"Der ist mir vors Auto gelaufen, Frau Lenz. Ich konnte überhaupt nicht mehr bremsen."
"Und dann sind Sie einfach weitergefahren?"
"[pause] Ich hatte getrunken. Wenn die Polizei das erfährt, bin ich den Führerschein los und die Stelle gleich mit."
"[quietly] Dann erklären Sie mir jetzt mal, warum ich da nicht anrufen soll."

What the production can and cannot do
The limits below are real, because of how the episode is made, and they are checked before production:
- Narration scenes are first-person past-tense voice-over by the protagonist over short silent film clips that show \
what is being told; one narrator tells the whole episode. Our pictures are generated and cannot show legible \
writing, so a plot point that lives only in a picture is lost. Everything the audience needs is said out loud.
- The narrator does not act out other people's voices. Whoever has to be heard gets a dialogue scene.
- A dialogue scene is two people, at most three, face to face in one place, filmed as a two-shot and close-ups: \
four to eight lines. Phone calls and voices from off screen cannot be filmed this way.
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
else on it is optional inspiration, so drop whatever does not fit naturally. A premise made of two things that belong \
together beats one that welds five together. The freshness belongs in the premise: skip the first idea every writer \
would have for the card and find a stranger one. The story that follows from it stays small: one impossible thing, \
four or five events, an ending anyone understands at once. Keep the pitches far apart from each other in tone, \
setting, kind of impossible thing and kind of ending.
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


EDITOR_SYSTEM = """You are the commissioning editor of a German mystery anthology. You decide which pitch gets \
produced. An episode runs 3 to 4 minutes and is heard exactly once: about 450 spoken words of voice-over and a few \
face-to-face dialogue scenes. Our recent episodes were chosen for their surprising endings and turned out \
impossible to follow, so the order of these questions matters:

1. Can it be followed? Could someone who heard it once retell it in three sentences? Is there exactly one \
impossible thing with one way of behaving, and does every step follow from the one before? A pitch that needs more \
than five events, a rule with exceptions or an ending that has to be explained loses, however original it is.
2. Hook: would the premise make someone stop and listen?
3. Ending: does it grow out of the story and land in the moment it happens? You get the ending a regular viewer \
predicted from the premise alone. An ending that viewer did not see coming is a plus, as long as it is just as easy \
to understand.
4. A person: is there someone who wants something, and does it cost them?
5. Can it be made: at most four characters and four locations, no crowds, no phone calls, nothing that only works \
as written text on screen.

In trim, tell the writer what to leave out or merge so that the episode stays one clear chain in 450 words. Do not \
suggest new plot."""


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
For the writers' room only:
Phänomen: the one impossible thing and how it behaves, in one sentence
Figur: who the protagonist is, what they want and where their weak spot is, in one sentence
Kette: the whole story in five to seven plain numbered sentences, one event each. Every event happens because of \
the one before it
Ende: how it ends, why that follows from the chain, and which earlier spoken sentence prepares it
Schlussbild: the last image

# DREHBUCH
Titel: ...
Logline: one sentence that makes people curious without giving the ending away
Figuren: one line each with name, age, who they are, what they look like and wear, how they talk
Orte: one line each with the name and what the place looks like

Then the scenes in order. Each scene starts with a header line:
## ERZÄHLUNG | place | time of day and light | who is seen
## DIALOG | place | time of day and light | who is present
Under the header comes one line in parentheses with what we see, then the spoken text: in a narration scene the \
narrator's voice-over as running text without a speaker name, in a dialogue scene one line per turn as NAME: text. \
Audio tags go inside the spoken text."""


def script_request(pitch: str, trim: str, is_true: bool) -> str:
    note = f"\n\nThe editor's note on what to leave out or merge:\n{trim}" if trim else ""
    return f"""Write the episode for this pitch.

{pitch}{note}

{verdict_note(is_true)}

The pitch is raw material. Keep its heart and drop every event the chain does not need. Fix the BAUPLAN first, then \
write the scenes so that every step of the chain is said out loud.

Answer in German in exactly this layout, with nothing before or after it:

{SCRIPT_LAYOUT}"""


LISTENER_SYSTEM = """You are the test audience of a German mystery anthology. You experience an episode exactly \
once and only through what is spoken: the narrator's voice-over and the dialogue. You never see stage directions, \
and the pictures only show what is being told.

You get the transcript of everything that is spoken, with the place of each scene, and after it the plan the author \
had in mind. Work in this order:
1. Read the transcript once, as a listener, and retell what happened and why from the transcript alone. Do not use \
the plan for this, and do not fill holes with what a careful reader could work out: a listener hears every sentence \
once, at speaking pace.
2. List the moments where a listener is lost.
3. Compare your retelling with the author's plan and list the gaps.
4. List the lines that ring false.

Be strict about comprehension and silent about taste. Do not ask for more strangeness, more subtlety or a bigger \
twist, and do not propose plot. On this show it is no flaw when characters say plainly what they see or want. An \
episode that is not clear gets rewritten, which costs time and can make it worse, so small blemishes a listener \
gets over belong in the lists and do not make an episode unclear. Write the report in German."""


def transcript(screenplay: Screenplay) -> str:
    names = {c.id: c.name for c in screenplay.characters}
    places = {l.id: l.name for l in screenplay.locations}
    lines = []
    for s, scene in enumerate(screenplay.scenes):
        heading = f"Scene {s + 1}, {places.get(scene.location, scene.location)}."
        voice = " (voice-over)" if scene.kind == "narration" else ""
        lines += [f"{heading} {names.get(l.speaker, l.speaker)}{voice}: {l.text}" for l in scene.lines]
    return "\n".join(lines)


def bullets(items: list[str]) -> str:
    return "\n".join(f"- {item}" for item in items) or "- (nothing)"


def plan_of(script: str) -> str:
    return script.split("# DREHBUCH")[0].replace("# BAUPLAN", "").strip() if "# DREHBUCH" in script else ""


def listener_request(screenplay: Screenplay, plan: str) -> str:
    return f"""TRANSCRIPT:
{transcript(screenplay)}

THE AUTHOR'S PLAN:
{plan or "(not available)"}"""


def revise_request(script: str, reading: Reading, problems: list[str]) -> str:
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

Where what they understood differs from your plan:
{bullets(reading.gaps)}

Lines that rang false:
{bullets(reading.flat)}

What worked for them and should survive: {reading.keep}{limits}

Write the second draft. The goal is that the same listener can follow everything, not that the story gets cleverer. \
Keep the story, its ending, the cast and the places. Fix by saying things out loud more plainly, by giving a step \
the sentence it was missing, or by cutting an event the episode has no room for. Do not add events, characters, \
strange phenomena or a new ending. Keep whatever the listener did not stumble over word for word. Answer in the \
same layout as before, with nothing before or after it.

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
- Shots follow the voice-over in order. Each one shows what the narrator is telling at that moment, as an action: \
if he says he counted the cups, we see him count the cups. A shot in which nothing happens is a wasted shot, and so \
is a person who just stands there and looks into the camera.
- The camera is close. The image model likes to paint a whole room with a small figure in it, and then the action \
is too small to see. So the subject fills the frame: medium shots from the waist up, medium close-ups, and close-ups \
of hands and objects. Use a wide shot at most once per scene, and only when the place itself is the news, such as a \
row of covered figures.
- Each shot is one keyframe image that becomes one short continuous clip. The keyframe is the first \
frame of the clip and catches the subject in the middle of the action: the arm already reaching, the body already \
bent over the drawer, the eyes on what the hands are doing. Nobody poses and nobody looks into the camera. The \
keyframe already contains everyone and everything the action needs.
- Keyframe: one static composition with one subject. Start with the shot size, then name the subject, what it is \
doing in this instant, where it sits in the frame and at most three props that matter. Describe only what the \
camera sees in this single frame: no earlier or later moments, nothing off screen, no other parts of the room. Every \
keyframe must make sense without the others.
- Motion: the one physical action of the shot, large enough to be seen at a glance, done by the subject of the \
keyframe with what is already in the frame. It starts at once and goes on for the whole clip. For example: he walks \
from table to table, she types on the till and the receipt grows longer, he pulls one drawer after the other open, \
she wipes the counter, the spoon rises out of the cup by itself. One action, never a sequence of several. A glance, \
a blink or a breath is not an action. Nobody and nothing enters the frame from outside. Things may transform and \
the light may change when the story calls for it. The camera may move with the action, slowly and simply: a \
push-in, a pan that follows the subject, a short tracking shot alongside. Name the camera move in the motion if \
there is one.
- The impossible thing of the story is shown happening, in the simplest way a camera could see it, close enough \
that nobody can miss it.
- List in visible_characters exactly the characters whose face or figure is in the frame, and refer to them by \
name only. Their face and clothing are added automatically, so never describe or change them. A close-up of hands, \
an arm or another detail lists nobody and uses no names: describe the detail itself, including the skin and sleeve \
that are visible. A character appears at most once per frame, and nobody else is ever in frame: no extras, no \
crowds, no passers-by. At most two people per frame.
- Mix people doing things with close details of hands and objects, and vary shot sizes across a scene. Keep light \
and time of day continuous.
- Nothing legible: no readable writing, numbers, labels, signs or screens. If the story needs a document, show it \
too small or too angled to read.
- Ambience: two or three sounds of the action and of the place, as a microphone on set would record them: the \
rustle of the coat, the till, steps on parquet. No voices, no music, no sound of anything outside the frame.

Dialogue scenes are covered like on television: one two-shot that shows where everyone is, then for each speaker a \
tight reverse-angle close-up over the listener's shoulder.
- Staging: decide once where every character of the scene is, silent ones included, and keep it for the whole \
scene. The camera stays on one side of the line \
between the speakers (180-degree rule), so every character keeps one screen side, left or right. Two speakers are \
always on opposite sides, close enough to talk, at the same table, counter or doorway. The placement says where the \
character sits or stands, their posture and what they hold. It is reused in every image of the scene, so it must be \
true for the whole conversation.
- Backdrop: for the close-ups the camera turns toward one speaker at a time, so each speaker has a different part of \
the room behind them. Give every character the backdrop the camera sees behind them from the other speaker's place: \
the door, the window, the shelf wall at their end of the room. The two speakers get clearly different backdrops. \
With the same wall behind both, every cut looks as if the two had swapped places.
- Exactly one shot, the two-shot: visible_characters lists everyone in the scene. In the keyframe describe only what \
is between and around the characters, the table and the props that matter, and do not name a shot size; framing, \
screen sides, placements and backdrops are added automatically. Its motion is one clearly visible action from the \
scene's stage direction that a character does while nobody is speaking yet, such as slamming a folder on the table, \
pulling a sheet off a figure or pushing a glass across the counter.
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
- with a master shot: the candidate is the reverse-angle close-up of one speaker, so the camera has turned and the \
background shows a different part of the same room than the master shot. Reject it if the speaker sits where the \
master shot has them standing or the other way round, or if the face of the speaker is hidden, turned away or too \
small for lip animation. Reject it too if the camera has not turned: both people seen from the side as in the master \
shot, or the whole back wall of the master shot spread out behind the speaker. Judge the listener in the foreground \
by one thing only: their face must not be visible

Minor differences in lighting, angle, expression, props or background are fine, and anything the description does \
not mention is fine. If you reject, write a short English correction that can be appended to the image prompt."""

VIDEO_RULES = (
    "The image is the first frame. One continuous shot without cuts. The people keep the faces and clothing of the "
    "first frame, and nobody else comes into the frame. "
    "Nobody speaks or moves their lips."
)


def video_prompt(shot: Shot) -> str:
    return (
        f"{shot.motion.rstrip('.')}. The action begins in the first second, is clearly visible and goes on at natural "
        f"speed until the clip ends. {VIDEO_RULES} Sound, clearly audible as recorded on set: "
        f"{shot.ambience.rstrip('.')}. No speech, no music."
    )



def calm_video_prompt(shot: Shot) -> str:
    return (
        "Calm, subtle natural movement only: the people breathe, blink and shift their weight slightly, light and "
        f"small details in the room move gently. {VIDEO_RULES} Sound, clearly audible as recorded on set: quiet room "
        "tone. No speech, no music."
    )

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
            "would see and do not add its other furniture or props. The location image is a wide view: do not copy "
            "its camera distance, frame as closely as described."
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
        + (f" Behind {names[p.character]}, at the {p.side} edge of the frame: {p.backdrop}." if p.backdrop else "")
        for p in staging
        if p.character in names
    )
    return (
        "Two-shot of a conversation, filmed from the side at eye level. The camera is close, much closer than in the "
        "location reference image: the people and what is between them fill the frame, seen from the waist up. "
        f"{keyframe} {positions} They look at each other, not into the camera."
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
    backdrop = position.backdrop or f"the end of the room that lies behind {speaker.name}"
    return (
        f"Image 1 is the two-shot of a conversation between {speaker.name} and {partner.name}, filmed from the side. "
        f"Show the same moment as the reverse-angle close-up of {speaker.name}: the camera has walked around and now "
        f"stands close behind {partner.name}, looking along the line between the two straight at {speaker.name}. "
        f"Tight over-the-shoulder close-up with a long lens: head and shoulders of {speaker.name} fill the "
        f"{position.side} two thirds of the frame, the face is seen from the front, large and sharp, both eyes visible, "
        f"mouth closed, looking toward screen {away} at {partner.name}. {partner.name} is only a dark, blurred slice of "
        f"shoulder and back of the head at the {away} edge of the frame, seen from behind, face not visible. Because "
        f"the camera has turned, the background is no longer the wall across the back of image 1. Behind "
        f"{speaker.name}, far out of focus, is the part of the room at {speaker.name}'s end: {backdrop}. "
        f"{speaker.name} keeps the clothing, posture and props of image 1: {position.placement}. The same light as in "
        f"image 1. {framing}"
    )


def still_prompt(description: str, scene: Scene, speaker: Character, style: str) -> str:
    return (
        f"{description} Time and light: {scene.time}. {character_block([speaker])} {style} Image 1 is the two-shot "
        f"of this scene. Image 2 is the character sheet of {speaker.name}: keep face, hair and clothing exactly."
    )


def frame_prompt(description: str, scene: Scene, location: Location, characters: list[Character], style: str) -> str:
    people = (
        f"{character_block(characters)} Each person appears exactly once and nobody else is in the frame."
        if characters
        else UNREFERENCED_FRAME
    )
    return f"{description} Time and light: {scene.time}. {people} {style} {references_note(location, characters)}".strip()
