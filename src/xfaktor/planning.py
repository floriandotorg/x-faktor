import math

TAIL_SECONDS = 0.5
TARGET_SHOT_SECONDS = 6
MIN_SHOT_SECONDS = 3
MAX_SHOT_SECONDS = 15


def scene_seconds(audio_seconds: float) -> int:
    return max(math.ceil(audio_seconds + TAIL_SECONDS), MIN_SHOT_SECONDS)


def shot_count_range(audio_seconds: float) -> tuple[int, int]:
    total = scene_seconds(audio_seconds)
    return math.ceil(total / MAX_SHOT_SECONDS), total // MIN_SHOT_SECONDS


def distribute(total: int, count: int) -> list[int]:
    base, extra = divmod(total, count)
    return [base + (1 if n < extra else 0) for n in range(count)]


def fit_shots(audio_seconds: float, count: int) -> list[int]:
    fewest, most = shot_count_range(audio_seconds)
    return distribute(scene_seconds(audio_seconds), min(max(count, fewest), most))


def shot_durations(audio_seconds: float) -> list[int]:
    return fit_shots(audio_seconds, round(scene_seconds(audio_seconds) / TARGET_SHOT_SECONDS))


def estimate_video_seconds(narration_audio: list[float], dialogue_scenes: int, intro_seconds: int) -> int:
    return sum(sum(shot_durations(seconds)) for seconds in narration_audio) + dialogue_scenes * intro_seconds


def usd_to_eur(usd: float, usd_per_eur: float) -> float:
    return usd / usd_per_eur
