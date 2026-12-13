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
        description="Narration: exactly one line, a first-person past-tense voice-over by the narrator. "
        "Dialogue: two to six lines between characters present in the scene."
    )


class Screenplay(Stored):
    title: str
    logline: str
    is_true: bool = Field(description="Whether this story is presented as true at the end, as given in the request")
    characters: list[Character]
    locations: list[Location]
    scenes: list[Scene]


class Spine(Stored):
    rule: str = Field(
        description="The one impossible thing and the single rule it follows, in one sentence. Story language"
    )
    want: str = Field(
        description="What the protagonist wants and the flaw or wrong choice that drives the story. Story language"
    )
    beats: list[str] = Field(
        description="Five to seven beats, one sentence each, story language. Every beat after the first begins "
        "with the story language's word for 'therefore' or 'but' and is caused by the beat before it"
    )
    ending: str = Field(
        description="The final turn, how it follows from the rule and from the protagonist's own choice, and "
        "which earlier spoken lines prepare it. Story language"
    )


class Script(Stored):
    spine: Spine
    screenplay: Screenplay


class Pitch(Stored):
    title: str
    logline: str = Field(description="One surprising sentence in the story language")
    rule: str = Field(description="The one impossible thing and the single rule it follows. Story language")
    story: str = Field(
        description="Four to six sentences from setup to ending, each following from the one before. Story language"
    )


class Pitches(Stored):
    pitches: list[Pitch]


class PitchVerdict(Stored):
    chosen: int = Field(description="Index of the pitch to produce")
    reason: str
    keep_simple: str = Field(
        description="What to leave out, merge or simplify so the chosen pitch stays one clear chain of cause and "
        "effect in three to four minutes. No new plot ideas"
    )


class ColdRead(Stored):
    retelling: str = Field(description="What happened and why, in four to six sentences, from the transcript alone")
    rule: str = Field(description="The rule of the uncanny as a first-time listener would state it")
    ending: str = Field(description="What the ending means, as understood from the transcript alone")
    problems: list[str] = Field(
        description="Concrete problems, each naming the scene and what a listener misses there. Empty if none"
    )
    clear: bool = Field(description="True only if a first-time listener can follow the whole story and its ending")


class Shot(Stored):
    visible_characters: list[str] = Field(
        description="Ids of exactly the characters whose face or figure is in this frame. Empty for objects, "
        "places and close-ups of hands or other details"
    )
    keyframe: str = Field(
        description="English image prompt for one static frame: shot size, angle, one subject, composition. Only "
        "what is visible in this frame"
    )
    motion: str = Field(
        description="English. One small continuous movement that can last the whole clip without changing the "
        "picture. The camera does not move"
    )
    ambience: str = Field(
        description="English. Two or three continuous background sounds of what is visible, no music, no voices"
    )


class Position(Stored):
    character: str = Field(description="Character id")
    side: Literal["left", "right"] = Field(
        description="Screen side this character keeps in every image of the scene"
    )
    placement: str = Field(
        description="English. Where the character stands or sits, their posture and what is directly behind them"
    )


class Still(Stored):
    speaker: str = Field(description="Character id of the speaker")
    framing: str = Field(
        description="English. Expression, posture and hands of the speaker, matching what they say in this scene. "
        "Screen side, eyeline and background come from the staging"
    )


class SceneDirection(Stored):
    staging: list[Position] = Field(
        description="Narration: empty. Dialogue: one position per character present in the scene."
    )
    shots: list[Shot] = Field(
        description="Narration: the b-roll shots in the order of the voice-over. Dialogue: exactly one master "
        "shot showing every character in their position."
    )
    stills: list[Still] = Field(description="Narration: empty. Dialogue: exactly one still per distinct speaker.")


class Direction(Stored):
    scenes: list[SceneDirection]


class ImageCheck(Stored):
    ok: bool
    issue: str = Field(description="Empty if ok, otherwise a short English correction for the image prompt")
