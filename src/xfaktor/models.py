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
        description="English image prompt: shot size and angle on the speaker in the scene, e.g. close-up, "
        "over-the-shoulder; describe expression and pose"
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
