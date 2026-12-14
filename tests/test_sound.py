import pytest

from xfaktor import config
from xfaktor.media import parse_volume
from xfaktor.render import MIN_LINE_SECONDS, ambience_gain, line_seconds


@pytest.mark.parametrize(
    ("measured", "expected"),
    [((-45.0, -30.0), 17.0), ((-58.6, -40.0), 30.0), ((-28.0, -10.0), 0.0), ((-45.0, -12.0), 6.0), ((-20.0, -1.0), 0.0), (None, 0.0)],
)
def test_quiet_ambience_is_lifted_without_clipping_or_blowing_up_noise(measured: tuple[float, float] | None, expected: float) -> None:
    assert ambience_gain(measured) == pytest.approx(expected)


def test_volume_is_read_from_ffmpeg_output() -> None:
    output = "[Parsed_volumedetect_0 @ 0x1] n_samples: 1\n[Parsed_volumedetect_0 @ 0x1] mean_volume: -44.7 dB\n[Parsed_volumedetect_0 @ 0x1] max_volume: -20.1 dB"
    assert parse_volume(output) == (-44.7, -20.1)
    assert parse_volume("Output file does not contain any stream") is None
    assert parse_volume("mean_volume: -inf dB\nmax_volume: -inf dB") is None


def test_one_word_lines_stay_on_screen_long_enough_to_be_seen() -> None:
    assert line_seconds(0.9) == MIN_LINE_SECONDS
    assert line_seconds(4.0) == pytest.approx(4.65)


def test_two_shot_is_filmed_longer_than_it_is_shown() -> None:
    assert config.INTRO_SCREEN_SECONDS < config.INTRO_SHOT_SECONDS
