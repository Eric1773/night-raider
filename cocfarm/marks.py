"""Pieces of the map that the bot knows a place by. They stay on this computer, so a bot that has just started knows them, too."""
import os
import threading
from pathlib import Path

import cv2
import numpy as np

HIGH = 1080                 # they are kept as cut from a picture of this height, since the window can have another size the next time


class Marks:
    def __init__(self, folder: Path | None = None):
        self.folder, self.known = folder, {}

    def find(self, name: str):
        """The piece as it was kept, or None."""
        if name not in self.known and self.folder:
            try:
                self.known[name] = cv2.imdecode(np.fromfile(self.folder / f"{name}.png", np.uint8), cv2.IMREAD_COLOR)
            except (OSError, cv2.error):                    # there is none yet, or it is an empty file
                self.known[name] = None
        return self.known.get(name)

    def keep(self, name: str, piece, high: int) -> None:
        """`high`: of the whole picture that it was cut from."""
        self.known[name] = piece = cv2.resize(piece, None, fx=HIGH / high, fy=HIGH / high)
        if not self.folder:
            return
        half = self.folder / f"{name}.{os.getpid()}.{threading.get_ident()}"    # several windows can keep one at the same time
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            cv2.imencode(".png", piece)[1].tofile(half)
            half.replace(self.folder / f"{name}.png")
        except OSError:
            half.unlink(missing_ok=True)                    # it is kept for as long as the app is open
