"""How a run ends. The message of these exceptions is what the player reads."""


class Stop(Exception):
    """End of the run; the message says why."""


class Problem(Stop):
    """An end nobody asked for. The app keeps a picture of the screen. Most problems are over after a while, but it does
    not help to try again after a `lasting` one."""

    def __init__(self, message: str, lasting: bool = False):
        super().__init__(message)
        self.lasting = lasting


class Unseen(RuntimeError):
    """There is no picture of the game now and no click arrives: its window is minimized or closed."""
    advice = "Open it again and I go on by myself. It can stay behind other windows."


class NotItsTurn(Unseen):
    """No click arrives in this window of the game now, but in another one."""
    advice = "I go on here when you use another program, or after a minute without mouse and keyboard."
