import pytest

from xfaktor.render import ZOOM, ken_burns_box

WIDTH, HEIGHT = 2688, 1512


@pytest.mark.parametrize("variant", range(4))
@pytest.mark.parametrize("progress", [0.0, 0.1, 0.5, 0.9, 1.0])
def test_box_stays_inside_image_with_16_9_ratio(variant: int, progress: float) -> None:
    x0, y0, x1, y1 = ken_burns_box(variant, progress, WIDTH, HEIGHT)
    assert 0 <= x0 < x1 <= WIDTH
    assert 0 <= y0 < y1 <= HEIGHT
    assert (x1 - x0) / (y1 - y0) == pytest.approx(16 / 9, rel=1e-3)


def test_zoom_in_starts_on_full_frame_and_ends_centered() -> None:
    assert ken_burns_box(0, 0.0, WIDTH, HEIGHT) == pytest.approx((0, 0, WIDTH, HEIGHT))
    x0, y0, x1, y1 = ken_burns_box(0, 1.0, WIDTH, HEIGHT)
    assert x1 - x0 == pytest.approx(WIDTH / ZOOM)
    assert (x0 + x1) / 2 == pytest.approx(WIDTH / 2)


def test_zoom_out_is_zoom_in_reversed() -> None:
    assert ken_burns_box(1, 0.3, WIDTH, HEIGHT) == pytest.approx(ken_burns_box(0, 0.7, WIDTH, HEIGHT))


def test_motion_is_eased_and_monotonic() -> None:
    widths = [ken_burns_box(0, n / 100, WIDTH, HEIGHT)[2] - ken_burns_box(0, n / 100, WIDTH, HEIGHT)[0] for n in range(101)]
    steps = [a - b for a, b in zip(widths, widths[1:])]
    assert all(step >= 0 for step in steps)
    assert steps[0] < steps[50] > steps[-1]


def test_pan_moves_horizontally_at_constant_zoom() -> None:
    start = ken_burns_box(2, 0.0, WIDTH, HEIGHT)
    end = ken_burns_box(2, 1.0, WIDTH, HEIGHT)
    assert end[0] > start[0]
    assert end[2] - end[0] == pytest.approx(start[2] - start[0])
    assert end[1] == pytest.approx(start[1])
