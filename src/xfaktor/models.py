from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Stored(BaseModel):
    model_config = ConfigDict(extra="ignore")


class Character(Stored):
    id: str = Field(description="Unique lowercase slug, e.g. 'maria'")
    name: str
    role: str = Field(description="Short description of who this person is in the story, in the story language")
    age: int
    gender: Literal["female", "male"]
    appearance: str = Field(
        description="English. Face, hair, skin, build, ethnicity and distinctive features, written for an image "
        "model. Clearly different from the other characters. No clothing, no props"
    )
    wardrobe: str = Field(
        description="English. The one outfit this character wears in the whole episode, in detail. Clothing only: "
        "no props and nothing held in the hands"
    )
    voice: str = Field(
        description="English. Voice description for a voice generator: age, gender, timbre, pace, emotional tone"
    )


class Location(Stored):
    id: str = Field(description="Unique lowercase slug")
    name: str
    look: str = Field(description="English. Visual description of the place, without people, for an image model")


class Line(Stored):
    speaker: str = Field(description="Character id")
    text: str = Field(
        description="Exact spoken text in the story language with English ElevenLabs audio tags in square "
        "brackets where they help the performance, e.g. '[whispers] Hörst du das? [pause] [door creaks]'. "
        "No other stage directions."
    )


class Scene(Stored):
    kind: Literal["narration", "dialogue"]
    location: str = Field(description="Location id")
    time: str = Field(description="English. Time of day, weather and lighting mood")
    characters: list[str] = Field(
        description="Ids of every character who is physically present and seen in this scene. Nobody else appears"
    )
    action: str = Field(
        description="What we see in this one place, in the story language: a few simple, concrete images for the "
        "director. Nothing the audience needs in order to follow the story may exist only here"
    )
    lines: list[Line] = Field(
        description="Narration: exactly one line, the first-person voice-over of the narrator. Dialogue: one line "
        "per turn between characters present in the scene."
    )


class Screenplay(Stored):
    title: str
    logline: str
    is_true: bool = Field(description="Whether this story is presented as true at the end, as given in the request")
    characters: list[Character]
    locations: list[Location]
    scenes: list[Scene]


class Pitch(Stored):
    title: str
    logline: str = Field(description="One sentence that makes someone stop and listen. Story language")
    rule: str = Field(description="The one impossible thing and how it behaves, in one sentence. Story language")
    story: str = Field(
        description="Five to seven sentences, story language: the setup, what the protagonist does with the impossible "
        "thing, what goes wrong, and the final turn with what it reveals"
    )


class Pitches(Stored):
    pitches: list[Pitch]


class Guesses(Stored):
    endings: list[str] = Field(description="The predicted endings in the requested order, one or two sentences each")


class PitchVerdict(Stored):
    chosen: int = Field(description="Index of the pitch to produce")
    reason: str


class Reading(Stored):
    retelling: str = Field(description="What happened and why, in four to six sentences, from the transcript alone")
    lost: list[str] = Field(
        description="Moments where a first-time listener does not know who is speaking, where or when we are, what "
        "just happened or why someone acts. Each names the scene and what is missing. Empty if none"
    )
    flat: list[str] = Field(
        description="The moments that ring false or fall flat, at most six, most damaging first. Each quotes the "
        "line and says in one clause what is wrong with it. Empty if none"
    )
    ending: str = Field(
        description="How the real ending compares with the guesses made before hearing it, and which earlier spoken "
        "lines prepare it, in two or three sentences"
    )
    predictable: bool = Field(description="True if one of the guesses already contains the final turn")
    keep: str = Field(description="What works best and has to survive a revision, in one or two sentences")


class Shot(Stored):
    visible_characters: list[str] = Field(
        description="Ids of exactly the characters whose face or figure is in this frame. Empty for objects, "
        "places and close-ups of hands or other details"
    )
    keyframe: str = Field(
        description="English image prompt for the first frame of the clip: shot size, angle, one subject, "
        "composition. Only what is visible in this frame"
    )
    motion: str = Field(
        description="English. The one simple physical action of this shot, done by the subject of the keyframe "
        "with what is already in the frame. The camera does not move"
    )
    ambience: str = Field(
        description="English. Two or three background sounds of what is visible and of the action, no music, no voices"
    )


class Position(Stored):
    character: str = Field(description="Character id")
    side: Literal["left", "right"] = Field(
        description="Screen side this character keeps in every image of the scene"
    )
    placement: str = Field(
        description="English. Where the character sits or stands, their posture, what they hold and what is "
        "directly behind them. True for the whole conversation"
    )


class Still(Stored):
    speaker: str = Field(description="Character id of the speaker")
    framing: str = Field(
        description="English. Expression of the speaker and what the hands do, matching what they say in this "
        "scene. Camera, eyeline, place and background come from the staging"
    )


class SceneDirection(Stored):
    staging: list[Position] = Field(
        description="Narration: empty. Dialogue: one position per character present in the scene."
    )
    shots: list[Shot] = Field(
        description="Narration: the b-roll shots in the order of the voice-over. Dialogue: exactly one two-shot "
        "showing every character in their position."
    )
    stills: list[Still] = Field(description="Narration: empty. Dialogue: exactly one still per distinct speaker.")


class Direction(Stored):
    scenes: list[SceneDirection]


class ImageCheck(Stored):
    ok: bool
    category: Literal["Motiv", "Position", "Aussehen", "Anatomie", "Bildaufbau", "Schrift", "Sonstiges"] | None = Field(
        default=None, description="If rejected, select the main visual defect category. Otherwise null."
    )
    issue: str = Field(description="Empty if ok, otherwise a short English correction for the image prompt")
