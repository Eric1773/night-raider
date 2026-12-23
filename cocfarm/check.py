"""python -m cocfarm.check: say what the bot sees right now in each window of the game and save a picture. Clicks nothing."""
import sys

import cv2

from . import screen
from .config import DATA
from .session import open_window, open_windows


def look(reader, window, picture) -> None:
    image = open_window(lambda: window)[0].grab()
    seen = screen.classify(reader.words(image))
    cv2.imencode(".png", image)[1].tofile(str(picture))         # imwrite fails on non-English paths
    print(f"Window: {image.shape[1]}x{image.shape[0]}\nScreen: {seen.state} {seen.reason}\nButton: {seen.button}")
    print(f"Loot: {screen.loot(seen.words)}\nStorages: {screen.read_storages(reader, image)}")
    print(f"Troop counters: {list(screen.bar_counts(seen.words).values())}")
    for w in seen.words:
        print(f"  {w.x:.3f} {w.y:.3f} {w.text!a}")
    print(f"Picture: {picture}")


def main() -> int:
    windows, reader = open_windows(), screen.Reader()
    DATA.mkdir(parents=True, exist_ok=True)
    for number, window in enumerate(windows, 1):
        try:
            look(reader, window, DATA / f"last_check{f"_{number}" if number > 1 else ""}.png")
        except RuntimeError as error:
            print(error)
    if not windows:
        print("Clash of Clans is not open in Google Play Games.")
    return 0 if windows else 1


if __name__ == "__main__":
    sys.exit(main())
