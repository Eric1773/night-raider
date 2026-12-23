"""The game in windows of other shapes: numbers from Google Play Games on a real PC."""
import numpy as np

from cocfarm.frame import barred, inside


def window(width, height, game):
    """A black window with something bright at `game`: left, top, width, height."""
    picture = np.zeros((height, width, 3), np.uint8)
    x, y, w, h = game
    picture[y:y + h, x:x + w] = 114
    return picture


def test_half_a_screen_has_bars_above_and_below():
    picture = window(963, 999, (1, 229, 958, 541))
    assert barred(picture) and inside(963, 999) == (0, 228, 963, 542)
    picture[100:120, 400:430] = 200                                     # a small note in a bar does not matter
    assert barred(picture)


def test_the_whole_screen_has_bars_on_both_sides():
    assert barred(window(1920, 996, (75, 0, 1770, 996))) and inside(1920, 996) == (74, 0, 1771, 996)


def test_a_wide_window_stays_as_it_is():
    assert inside(1240, 697, barred(window(1240, 697, (0, 0, 1236, 693)))) == (0, 0, 1239, 697)
    assert inside(1280, 720, barred(window(1280, 720, (0, 0, 1280, 720)))) == (0, 0, 1280, 720)


def test_a_game_that_fills_another_shape_is_not_cut():
    assert inside(1200, 900, barred(window(1200, 900, (0, 0, 1200, 900)))) == (0, 0, 1200, 900)
