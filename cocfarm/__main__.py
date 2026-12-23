"""Starts the app. The packaged app has no console, so a crash is written to crash.txt."""
import os
import sys
import traceback

from .config import DATA


def start() -> int:
    if sys.stderr is None:          # libraries that log or print expect somewhere to write
        sys.stdout = sys.stderr = open(os.devnull, "w", encoding="utf-8")
    try:
        from .ui import main
        return main()
    except Exception:
        DATA.mkdir(parents=True, exist_ok=True)
        (DATA / "crash.txt").write_text(traceback.format_exc(), encoding="utf-8")
        return 1


if __name__ == "__main__":
    sys.exit(start())
