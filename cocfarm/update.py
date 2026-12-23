"""New versions of the app. It takes them from its public repository, and only if the player wants that. First it checks the
code and lets it try the libraries that are there. Once nothing farms any more, the app closes, and a helper (swap.py) puts
the new code in the place of the old one and opens the app again. If the new version does not work, the old one comes back."""
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path

from . import NAME, VERSION, web

NEWEST = "https://raw.githubusercontent.com/Eric1773/night-raider/main/newest.json"
CODE = "https://codeload.github.com/Eric1773/night-raider/zip/{}"
LIBRARIES = 1                           # goes up when a version needs others than the setup files have brought so far
FORMS = {"version": r"\d+(\.\d+){1,3}", "commit": "[0-9a-f]{40}", "checksum": "[0-9a-f]{64}"}
LARGEST = 40_000_000                    # bytes, packed or not
EVERY = 1800                            # seconds from one look for a new version to the next, if the app looks by itself
LATE = 900                              # seconds after which nobody expects any more that the farming goes on
TRY = ("import sys; sys.path.insert(0, sys.argv[1]); import cocfarm.ui, cocfarm.swap; sys.platform == 'win32' and "
       "__import__('cocfarm.window'); print(cocfarm.VERSION)")
QUIET = {"creationflags": 0x08000000} if sys.platform == "win32" else {}        # without the window of a console


@dataclass(frozen=True)
class Found:
    version: str
    commit: str                         # the state of the repository that has it
    checksum: str                       # of its folder cocfarm
    libraries: int
    says: str                           # what is new in it


def numbers(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def checksum(folder: Path) -> str:
    """Of the names and the contents of all files, without what Python itself has written there."""
    total = hashlib.sha256()
    for path in sorted((p for p in folder.rglob("*") if p.is_file() and "__pycache__" not in p.parts),
                       key=lambda p: p.relative_to(folder).as_posix()):
        total.update(f"{path.relative_to(folder).as_posix()} {hashlib.sha256(path.read_bytes()).hexdigest()}\n".encode())
    return total.hexdigest()


def look(get=web.get) -> Found:
    """The newest version there is. An OSError says why nobody can tell."""
    try:
        told = json.loads(get(NEWEST, 100_000))
        found = Found(*(told[name] for name in Found.__dataclass_fields__))
        if any(not re.fullmatch(form, getattr(found, name)) for name, form in FORMS.items()):
            raise ValueError
        return found
    except (ValueError, KeyError, TypeError) as wrong:
        raise OSError("I did not understand the answer") from wrong


def fetch(found: Found, folder: Path, get=web.get) -> Path:
    """The code of that version in a folder of its own, checked. An OSError says what is wrong with it."""
    top, new = f"night-raider-{found.commit}/", folder / "cocfarm"
    shutil.rmtree(new, ignore_errors=True)
    try:
        with zipfile.ZipFile(io.BytesIO(get(CODE.format(found.commit), LARGEST))) as pack:
            files = [one for one in pack.infolist() if one.filename.startswith(top + "cocfarm/") and not one.is_dir()]
            if sum(one.file_size for one in files) > LARGEST or any(re.search(r"\.\.|[\\:]", one.filename) for one in files):
                raise OSError("its files are not what I expect")
            for one in files:
                path = folder / one.filename.removeprefix(top)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(pack.read(one))
    except zipfile.BadZipFile as broken:
        raise OSError("the download is broken") from broken
    if checksum(new) != found.checksum:
        raise OSError("its checksum is wrong")
    try:
        tried = subprocess.run([python(), "-I", "-B", "-c", TRY, str(folder)], capture_output=True, text=True, timeout=180, **QUIET)
    except subprocess.TimeoutExpired as slow:
        raise OSError("it does not start here") from slow
    if tried.returncode or tried.stdout.strip() != found.version:
        raise OSError("it does not start here")
    return new


def python() -> str:
    """The program of the app is a window without a console. For the helper there is one of Python itself beside it."""
    beside = Path(sys.executable).with_name("python.exe")
    return str(beside) if beside.exists() else sys.executable


class Updater:
    """`says` is for the player. `new`: the code of a new version, once it is there and has been checked. All that takes time
    happens in the background. `program` opens the app, and is empty if it runs from its source code: that is not changed."""

    def __init__(self, folder: Path, get=web.get, program=()):
        self.folder, self.get, self.code = folder, get, Path(__file__).parent
        self.program = program or ([sys.executable] if Path(sys.executable).stem == NAME else [])
        self.found: Found | None = None
        self.new: Path | None = None
        self.worker = self.helper = self.line = None
        self.asked, self.says = -EVERY, "" if self.program else "It runs from its source code here, so new versions come with git."

    @property
    def busy(self) -> bool:
        return self.worker is not None and self.worker.is_alive()

    @property
    def newer(self) -> str:
        """The number of a newer version that can be installed."""
        there = self.found and numbers(self.found.version) > numbers(VERSION) and self.found.libraries == LIBRARIES
        return self.found.version if there else ""

    # --- before the change ---------------------------------------------------------------------------------------
    def look(self, install: bool = False, by_itself: bool = False, tell=lambda says: None) -> None:
        """Whether there is a new one. With `install`, it is fetched at once. `tell` gets what has come out of it."""
        def job():
            try:
                self.found = look(self.get)
            except OSError as problem:
                self.says = f"I could not look for a new version: {problem}."
                return
            if numbers(self.found.version) <= numbers(VERSION):
                self.says = f"{VERSION} is the newest version."
            elif not self.newer:
                self.says = f"{self.found.version} is there, but it needs the setup file from the website."
            elif by_itself and self.found.version == self._failed():
                self.says = f"{self.found.version} is there, but it did not work here."
            else:
                self.says = f"{self.found.version} is there. {self.found.says[:300]}"
                if install:
                    self._fetch()
        self.asked = time.monotonic()
        self._work("Looking for a new version...", job, tell)

    def install(self) -> None:
        if self.newer:
            self._work("", self._fetch)

    def _work(self, says: str, job, tell=lambda says: None) -> None:
        def work():
            job()
            tell(self.says)
        if self.program and not self.busy and not self.new:
            self.says, self.worker = says, threading.Thread(target=work, daemon=True)
            self.worker.start()

    def _fetch(self) -> None:
        version = self.found.version
        self.says = f"Fetching {version}..."
        try:
            self.new = fetch(self.found, self.folder, self.get)
            shutil.copy(self.code / "swap.py", self.folder)
            self.says = f"{version} is ready. I install it as soon as the battles are over."
        except OSError as problem:
            self.new, self.says = None, f"{version} was not installed: {problem}."

    # --- the change itself ---------------------------------------------------------------------------------------
    def change(self, farming: dict[int, tuple[int, float]]) -> bool:
        """The helper begins as soon as the app has ended. `farming`: the accounts that shall go on farming then, and how
        many attacks and seconds their runs have had. False if there is no helper."""
        new, self.new = self.new, None
        away = {"creationflags": 0x08000000 | 0x00000200} if sys.platform == "win32" else {"start_new_session": True}
        told = {"at": time.time(), "to": self.found.version, "farming": farming}
        try:
            (self.folder / "works").unlink(missing_ok=True)
            (self.folder / "change.json").write_text(json.dumps(told), encoding="utf-8")
            self.helper = subprocess.Popen(
                [python(), "-I", "-B", str(self.folder / "swap.py"), str(self.code), str(new), VERSION, self.found.version,
                 *self.program], cwd=self.folder, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **away)
            self.line = os.dup(self.helper.stdin.fileno())      # nothing closes it but the end of the app
        except OSError as problem:
            self.says = f"{self.found.version} was not installed: {problem}."
        return self.helper is not None

    def arrived(self) -> dict[int, tuple[int, float]] | None:
        """The app is open again and works, which the helper wants to know. Returns the accounts that shall go on farming, or
        None if there was no change."""
        try:
            told = json.loads((self.folder / "change.json").read_text(encoding="utf-8"))
            (self.folder / "works").write_text(VERSION, encoding="utf-8")
            (self.folder / "change.json").unlink()
            if told["to"] == VERSION:
                self.says = f"{VERSION} is installed."
            else:
                self.says = f"{told["to"]} did not work here, so {VERSION} is back."
                (self.folder / "failed").write_text(told["to"], encoding="utf-8")
            return {int(number): tuple(spent) for number, spent in told["farming"].items()} if time.time() - told["at"] < LATE else {}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return None

    def _failed(self) -> str:
        """The version that was tried last and did not work."""
        try:
            return (self.folder / "failed").read_text(encoding="utf-8")
        except (OSError, ValueError):
            return ""
