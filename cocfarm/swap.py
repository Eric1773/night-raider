"""The helper that changes the version of the app while the app is closed. The app starts a copy of this file outside of its
code. It gets the folder of the code, the folder of the new code, the versions of both, and what opens the app."""
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE, NAME = Path(__file__).parent, "Night Raider"
PATIENCE = 60                           # seconds in which Windows lets go of the files of the app
STARTED = 180                           # seconds in which the new version has to work


def note(text: str) -> None:
    with open(HERE / "changes.txt", "a", encoding="utf-8") as f:
        f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {text}\n")


def move(old: Path, new: Path) -> None:
    end = time.monotonic() + PATIENCE
    while True:
        try:
            return os.rename(old, new)
        except OSError:
            if time.monotonic() > end:
                raise
            time.sleep(0.3)


def start(program):
    return subprocess.Popen(program, cwd=Path(program[0]).parent, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)


def works(app) -> bool:
    """Whether the app says so. After a crash it may still be there, with a message that waits for somebody."""
    end = time.monotonic() + STARTED
    while not (HERE / "works").exists():
        if app.poll() is not None or time.monotonic() > end:
            app.kill()
            app.wait()
            return False
        time.sleep(0.2)
    return True


def rename(before: str, version: str, app: Path) -> None:
    """The shortcuts and the list of programs in Windows say the version, too. An app that is missing in that list gets its
    entry again, the same as from the setup file."""
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as key:
        folders = [os.path.expandvars(winreg.QueryValueEx(key, name)[0]) for name in ("Desktop", "Programs")]
    for folder in folders:
        if (link := Path(folder, f"{NAME} {before}.lnk")).exists():
            link.replace(Path(folder, f"{NAME} {version}.lnk"))
    if not (remover := app / "Uninstall.exe").exists():
        return
    path = "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\" + NAME.replace(" ", "")
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, path) as key:
        for name, value in {"DisplayName": NAME, "DisplayVersion": version, "DisplayIcon": str(app / f"{NAME}.exe"),
                            "UninstallString": f'"{remover}"'}.items():
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)


def main(code: str, new: str, before: str, version: str, *program: str) -> int:
    sys.stdin.read()                    # the app holds the other end of it until it has ended
    time.sleep(1)
    code, kept = Path(code), Path(code).with_name("cocfarm.before")
    try:
        if kept.exists():
            shutil.rmtree(kept)
        move(code, kept)
    except OSError as problem:
        note(f"{version} was not installed: {problem}")
        start(program)
        return 1
    try:
        shutil.copytree(new, code, copy_function=shutil.copyfile)
        if not works(start(program)):
            raise OSError("it did not work")
    except OSError as problem:
        note(f"{version} was not installed, {before} is back: {problem}")
        shutil.rmtree(code, ignore_errors=True)
        move(kept, code)
        start(program)
        return 2
    note(f"{version} is installed, after {before}")
    if sys.platform == "win32":
        try:
            rename(before, version, Path(program[0]).parent)
        except OSError as problem:
            note(f"Windows still calls it {before} somewhere: {problem}")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
