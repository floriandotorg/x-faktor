from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Character(Strict):
    id: str = Field(description="Unique lowercase slug, e.g. 'maria'")
    name: str
    role: str = Field(description="Short description of who this person is in the story, in the story language")
    age: int
    gender: Literal["female", "male"]
    appearance: str = Field(
        description="English. Face, hair, skin, build, ethnicity and distinctive features, written for an image model"
    )
    wardrobe: str = Field(description="English. Default clothing in detail")
    voice: str = Field(
        description="English. Voice description for a voice generator: age, gender, timbre, pace, emotional tone"
    )


class Location(Strict):
    id: str = Field(description="Unique lowercase slug")
    name: str
    look: str = Field(description="English. Visual description of the place, without people, for an image model")


class Line(Strict):
    speaker: str = Field(description="Character id")
    text: str = Field(
        description="Exact spoken text in the story language with English ElevenLabs audio tags in square "
        "brackets where they help the performance, e.g. '[whispers] Hörst du das? [pause] [door creaks]'. "
        "No other stage directions."
    )


class Scene(Strict):
    kind: Literal["narration", "dialogue"]
    location: str = Field(description="Location id")
    time: str = Field(description="English. Time of day, weather and lighting mood")
    characters: list[str] = Field(description="Ids of characters physically present in the scene")
    wardrobe_notes: str = Field(description="English. Clothing changes for this scene, or empty string if default")
    action: str = Field(description="What happens visually in this scene, in the story language")
    lines: list[Line] = Field(
        description="Narration: exactly one line, a first-person past-tense voice-over by the narrating character. "
        "Dialogue: two or more lines between characters present in the scene."
    )


class Screenplay(Strict):
    title: str
    logline: str
    is_true: bool = Field(description="Playful verdict whether this story is presented as true at the end")
    characters: list[Character]
    locations: list[Location]
    scenes: list[Scene]


class Shot(Strict):
    visible_characters: list[str] = Field(description="Character ids visible in the first frame")
    keyframe: str = Field(description="English image prompt for the first frame: framing, subject, composition")
    motion: str = Field(description="English. What moves during the shot and how the camera moves")
    ambience: str = Field(description="English. Diegetic ambient sounds of the place, no music, no voices")


class Still(Strict):
    speaker: str = Field(description="Character id of the speaker")
    framing: str = Field(
        description="English image prompt for the speaker, who will be lip-synced: frontal or slight three-quarter "
        "close-up or medium close-up, face large and sharp, mouth closed, listeners out of frame or only as a blurred "
        "shoulder; describe expression and pose"
    )


class SceneDirection(Strict):
    shots: list[Shot] = Field(
        description="Narration: exactly the requested number of b-roll shots. Dialogue: exactly one intro shot "
        "showing the scene from a distance or from behind, without visible lip movement."
    )
    stills: list[Still] = Field(description="Narration: empty. Dialogue: exactly one still per distinct speaker.")


class Direction(Strict):
    scenes: list[SceneDirection]


class ImageCheck(Strict):
    ok: bool
    issue: str = Field(description="Empty if ok, otherwise a short English correction for the image prompt")


class Pitch(Strict):
    title: str
    logline: str = Field(description="One surprising sentence in the story language")
    story: str = Field(description="Five to eight sentences: setup, escalation, twist, final image. Story language")
    twist: str = Field(description="The twist in one or two sentences, story language")
    why_fresh: str = Field(description="Why an audience will not see this coming, story language")


class Pitches(Strict):
    pitches: list[Pitch]


class PitchScore(Strict):
    index: int
    originality: int = Field(description="1 to 10")
    surprise: int = Field(description="1 to 10, how unguessable the twist is")
    emotional_punch: int = Field(description="1 to 10")
    visual_potential: int = Field(description="1 to 10, memorable images that work as stills and short b-roll")
    comment: str


class PitchVerdict(Strict):
    scores: list[PitchScore]
    chosen: int = Field(description="Index of the pitch to produce")
    reason: str
    improvements: str = Field(description="Concrete ideas to make the chosen pitch bolder and more surprising")
