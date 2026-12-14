import pytest

from xfaktor.planning import estimate_video_seconds, fit_shots, shot_count_range, shot_durations, usd_to_eur


@pytest.mark.parametrize(
    ("audio_seconds", "expected"),
    [
        (10.0, [6, 5]),
        (2.0, [3]),
        (0.5, [3]),
        (40.0, [6, 5, 5, 5, 5, 5, 5, 5]),
        (14.4, [5, 5, 5]),
        (15.2, [6, 5, 5]),
    ],
)
def test_shot_durations(audio_seconds: float, expected: list[int]) -> None:
    assert shot_durations(audio_seconds) == expected


@pytest.mark.parametrize("audio_seconds", [0.1, 3.0, 7.7, 12.2, 29.9, 61.0, 95.5])
def test_shot_durations_cover_audio_within_model_limits(audio_seconds: float) -> None:
    durations = shot_durations(audio_seconds)
    assert sum(durations) >= audio_seconds + 0.5
    assert all(3 <= d <= 6 for d in durations)


def test_estimate_video_seconds_counts_narration_shots_and_dialogue_intros() -> None:
    assert estimate_video_seconds(narration_audio=[10.0, 2.0], dialogue_scenes=3, intro_seconds=4) == 6 + 5 + 3 + 12


def test_usd_to_eur() -> None:
    assert usd_to_eur(11.5, usd_per_eur=1.15) == pytest.approx(10.0)


def test_shot_count_range_respects_model_limits() -> None:
    assert shot_count_range(10.0) == (2, 3)
    assert shot_count_range(40.0) == (7, 13)


@pytest.mark.parametrize(("audio_seconds", "count", "expected"), [(10.0, 3, [4, 4, 3]), (10.0, 1, [6, 5]), (40.0, 4, [6, 6, 6, 6, 6, 6, 5])])
def test_fit_shots_distributes_scene_over_requested_count(audio_seconds: float, count: int, expected: list[int]) -> None:
    assert fit_shots(audio_seconds, count) == expected


def test_fit_shots_clamps_to_possible_counts() -> None:
    assert len(fit_shots(10.0, 8)) == 3
    assert len(fit_shots(40.0, 1)) == 7
