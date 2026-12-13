from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EPISODES_DIR = ROOT / "episodes"
ASSETS_DIR = ROOT / "assets"

WRITER_MODEL = "claude-fable-5-2"
CRITIC_MODEL = "claude-opus-5-5"
CONVERTER_MODEL = "claude-sonnet-5-5"
RESEARCH_MODEL = "claude-sonnet-5-5"
DIRECTOR_MODEL = "claude-sonnet-5-5"
CHECKER_MODEL = "claude-sonnet-5-5"
IMAGE_MODEL = "google/gemini-nano-banana-3"
VIDEO_MODEL = "google/gemini-omni-1.2-flash"
VIDEO_RESOLUTION = "360p"
VOICE_DESIGN_MODEL = "eleven_ttv_v3"
TTS_MODEL = "eleven_v4"
LANGUAGE = "German"
LANGUAGE_CODE = "de"

CLAUDE_PRICES_USD_PER_MTOK = {
    "claude-fable-5-2": (8.0, 40.0),
    "claude-opus-5-5": (4.0, 20.0),
    "claude-sonnet-5-5": (2.0, 10.0),
}
WEB_SEARCH_USD = 0.01
WEB_SEARCH_TOOL = {"type": "web_search_20260318", "name": "web_search", "max_uses": 10}
PITCH_COUNT = 8
VIDEO_USD_PER_SECOND = 0.023172
TTS_USD_PER_1K_CHARS = 0.08
USD_PER_EUR = 1.15

INTRO_SHOT_SECONDS = 4
LIPSYNC = True
TALKINGHEAD = "talkinghead"
MAX_IMAGE_ATTEMPTS = 3
MAX_CHARACTERS_PER_IMAGE = 4

STYLE = (
    "Cinematic frame from a 1990s mystery TV drama, shot on 35mm film, practical lighting, "
    "slightly muted colors, photorealistic, 16:9 widescreen, no text, no subtitles, no letterboxing."
)
AMBIENCE_RULES = (
    "Audio: only diegetic ambient sound of the location. Absolutely no music, no musical score, "
    "no melodic drones, no singing, no speech, no voices."
)

VIDEO_SIZE = (1920, 1080)
FPS = 25
TITLE_START = 3.0
TITLE_END = 8.0
CREDITS = [("Fabian Neundorf", 13.0, 18.0), ("Florian Kaiser", 23.0, 28.0)]
TITLE_FONT = Path("/System/Library/Fonts/Supplemental/Times New Roman.ttf")
BACKGROUND_MUSIC = ASSETS_DIR / "background.mp3"
ENDINGS = {
    True: (ASSETS_DIR / "true.mp4", ASSETS_DIR / "true.mp3"),
    False: (ASSETS_DIR / "false.mp4", ASSETS_DIR / "false.mp3"),
}
