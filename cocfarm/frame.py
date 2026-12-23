"""Where the game is inside its window. The game keeps its shape: in a window of another one, black bars are around it."""
import numpy as np

SHAPE = 16 / 9
BLACK = 8               # nothing in a black bar is brighter than this
EDGE = 3                # pixels beside a bar that may belong to the game
TOLERANCE = 0.01        # part of the bars that may show something: a note of Google Play Games, for example


def inside(width: int, height: int, barred: bool = True) -> tuple[int, int, int, int]:
    """Left, top, width and height of the game in a window of this size."""
    if not barred:
        return 0, 0, width, height
    w, h = min(width, round(height * SHAPE)), min(height, round(width / SHAPE))
    return (width - w) // 2, (height - h) // 2, w, h


def barred(picture: np.ndarray) -> bool:
    """Whether everything around the game is black. If not, it fills the window in its own way."""
    height, width = picture.shape[:2]
    x, y, w, h = inside(width, height)
    bars = [bar for bar in (picture[:max(0, y - EDGE)], picture[y + h + EDGE:],
                            picture[:, :max(0, x - EDGE)], picture[:, x + w + EDGE:]) if bar.size]
    bright = sum(np.count_nonzero(bar.max(axis=2) > BLACK) for bar in bars)
    return bright <= TOLERANCE * sum(bar.shape[0] * bar.shape[1] for bar in bars)
