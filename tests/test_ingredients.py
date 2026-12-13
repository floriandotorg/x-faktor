import random

from xfaktor.ingredients import CATEGORIES, draw


def test_draw_gives_distinct_combinations_per_pitch() -> None:
    combos = draw(8, random.Random(1))
    assert len(combos) == 8
    for category in CATEGORIES:
        values = [combo[category] for combo in combos]
        assert len(set(values)) == 8, category


def test_draw_is_reproducible_with_same_seed() -> None:
    assert draw(8, random.Random(42)) == draw(8, random.Random(42))


def test_draw_varies_between_seeds() -> None:
    assert draw(8, random.Random(1)) != draw(8, random.Random(2))


def test_no_ingredient_asks_for_a_child_or_teenager() -> None:
    minors = ("teenage", "year-old", "schoolgirl", "schoolboy", "or child")
    values = [value for category in CATEGORIES.values() for value in category]
    assert [value for value in values if any(word in value for word in minors)] == []
