"""python -m cocfarm.check: say what the bot sees right now and save the picture. Clicks nothing."""
import sys

import cv2

from . import screen
from .config import DATA
from .session import open_window


def main() -> int:
    try:
        image = open_window()[0].grab()
    except RuntimeError as error:
        print(error)
        return 1
    reader = screen.Reader()
    seen = screen.classify(reader.words(image))
    DATA.mkdir(parents=True, exist_ok=True)
    cv2.imencode(".png", image)[1].tofile(str(DATA / "last_check.png"))    # imwrite fails on non-English paths
    print(f"Window: {image.shape[1]}x{image.shape[0]}\nScreen: {seen.state} {seen.reason}\nButton: {seen.button}")
    print(f"Loot: {screen.loot(seen.words)}\nStorages: {screen.read_storages(reader, image)}")
    print(f"Troop counters: {list(screen.bar_counts(seen.words).values())}")
    for w in seen.words:
        print(f"  {w.x:.3f} {w.y:.3f} {w.text!a}")
    print(f"Picture: {DATA / 'last_check.png'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
