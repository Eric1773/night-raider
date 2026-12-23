"""New versions: what the app finds in its repository, and how it changes to them. Nothing here is online."""
import io
import json
import os
import shutil
import sys
import time
import zipfile
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import pytest

from cocfarm import VERSION, swap, update

CODE = Path(update.__file__).parent
NEW, COMMIT = "99.1", "c" * 40


def pack(folder, top=f"night-raider-{COMMIT}/cocfarm/", **more):
    """The archive that GitHub makes of the repository."""
    made = io.BytesIO()
    with zipfile.ZipFile(made, "w") as z:
        z.writestr(top.replace("cocfarm/", "README.md"), "It is not the only folder there.")
        for path in folder.rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                z.write(path, top + path.relative_to(folder).as_posix())
        for name, text in more.items():
            z.writestr(name, text)
    return made.getvalue()


class Online:
    """What the app gets to see of the repository."""

    def __init__(self, code):
        self.told = {"version": NEW, "commit": COMMIT, "checksum": update.checksum(code), "libraries": update.LIBRARIES, "says": "More loot."}
        self.pack, self.asked, self.problem = pack(code), [], ""

    def __call__(self, address, most):
        self.asked.append(address)
        if self.problem:
            raise OSError(self.problem)
        if address == update.NEWEST:
            return json.dumps(self.told).encode()
        assert address == update.CODE.format(COMMIT)
        return self.pack


@pytest.fixture(scope="module")
def new_code(tmp_path_factory):
    """This app with another number."""
    made = tmp_path_factory.mktemp("new") / "cocfarm"
    shutil.copytree(CODE, made, ignore=shutil.ignore_patterns("__pycache__"))
    text = (made / "__init__.py").read_text(encoding="utf-8")
    (made / "__init__.py").write_text(text.replace(VERSION, NEW), encoding="utf-8")
    return made


@pytest.fixture
def online(new_code):
    return Online(new_code)


def look(online, folder, **how):
    """What comes out of one look."""
    made, told = update.Updater(folder, online, ["app"]), []
    made.look(tell=told.append, **how)
    made.worker.join()
    assert told == [made.says] and not made.busy
    return made


@pytest.mark.parametrize("version, says, newer", [
    (NEW, f"{NEW} is there. More loot.", NEW), (VERSION, f"{VERSION} is the newest version.", ""), ("1.9.12", f"{VERSION} is the newest version.", "")])
def test_finds_out_whether_there_is_a_new_version(online, tmp_path, version, says, newer):
    online.told["version"] = version
    made = look(online, tmp_path)
    assert (made.says, made.newer, made.new) == (says, newer, None) and online.asked == [update.NEWEST]
    assert update.numbers("2.10") > update.numbers("2.9.4") > update.numbers("2.9")


@pytest.mark.parametrize("wrong", [
    {"version": "3.0; rm"}, {"commit": "../../other"}, {"checksum": 5}, {"version": None}])
def test_believes_no_strange_answer(online, tmp_path, wrong):
    online.told |= wrong
    made = look(online, tmp_path, install=True)
    assert made.says == "I could not look for a new version: I did not understand the answer." and not made.newer
    assert online.asked == [update.NEWEST]


def test_says_what_is_in_the_way(online, tmp_path):
    online.told["libraries"] += 1
    made = look(online, tmp_path, install=True)
    assert made.says == f"{NEW} is there, but it needs the setup file from the website." and not made.newer and not made.new
    online.problem = "no connection (error 12007)"
    assert look(online, tmp_path).says == "I could not look for a new version: no connection (error 12007)."
    source = update.Updater(tmp_path, online)                           # from the source code: git is there for that
    source.look(install=True)
    assert source.worker is None and "source code" in source.says


def test_fetches_the_code_and_lets_it_try_the_libraries(online, new_code, tmp_path):
    made = look(online, tmp_path, install=True)
    assert made.says == f"{NEW} is ready. I install it as soon as the battles are over."
    assert made.new == tmp_path / "cocfarm" and update.checksum(made.new) == update.checksum(new_code) != update.checksum(CODE)
    assert (tmp_path / "swap.py").exists() and not (tmp_path / "README.md").exists()


def broken(code):
    (code / "ui.py").write_text("import a_library_that_nobody_has\n", encoding="utf-8")


def cut_short(code):
    (code / "ui.py").unlink()


@pytest.mark.parametrize("change, listed, why", [
    (broken, True, "it does not start here"), (cut_short, False, "its checksum is wrong")])
def test_takes_no_code_that_does_not_work(online, new_code, tmp_path, change, listed, why):
    code = shutil.copytree(new_code, tmp_path / "other")
    change(code)
    online.pack = pack(code)
    if listed:
        online.told["checksum"] = update.checksum(code)
    made = look(online, tmp_path / "update", install=True)
    assert made.says == f"{NEW} was not installed: {why}." and made.new is None and made.newer == NEW


@pytest.mark.parametrize("name", ["cocfarm/../../evil.py", "cocfarm/a\\..\\evil.py", "cocfarm/C:evil.py"])
def test_no_file_gets_out_of_its_folder(online, new_code, tmp_path, name):
    online.pack = pack(new_code, **{f"night-raider-{COMMIT}/{name}": "print()"})
    assert look(online, tmp_path / "update", install=True).says == f"{NEW} was not installed: its files are not what I expect."
    online.pack = b"<html>"
    assert look(online, tmp_path / "update", install=True).says == f"{NEW} was not installed: the download is broken."


# --- the change ----------------------------------------------------------------------------------------------------
APP = """
import sys, time
from pathlib import Path
code, here = Path(sys.argv[1]), Path(sys.argv[2])
version = (code / "version").read_text()
with open(here / "opened", "a") as f:
    f.write(version + " ")
if version == "works":
    (here / "works").write_text("")
time.sleep({"works": 0, "waits": 60}.get(version, 0))
"""


@pytest.fixture
def installed(tmp_path):
    """(the code of an app, a folder for the change, what opens the app)"""
    code, here = tmp_path / "app" / "cocfarm", tmp_path / "update"
    for folder, version in ((code, "old"), (here / "cocfarm", "works")):
        folder.mkdir(parents=True)
        (folder / "version").write_text(version)
    (tmp_path / "app.py").write_text(APP)
    return code, here, [sys.executable, str(tmp_path / "app.py"), str(code), str(here)]


def opened(here, times, seconds=20):
    end = time.time() + seconds
    while len(names := (here / "opened").read_text().split() if (here / "opened").exists() else []) < times and time.time() < end:
        time.sleep(0.05)
    return names


@pytest.mark.parametrize("version, code, order, stays", [
    ("works", 0, ["works"], "works"), ("ends", 2, ["ends", "old"], "old"), ("waits", 2, ["waits", "old"], "old")])
def test_a_version_that_does_not_work_goes_away_again(installed, monkeypatch, version, code, order, stays):
    folder, here, program = installed
    (here / "cocfarm" / "version").write_text(version)
    for name, value in (("HERE", here), ("STARTED", 3)):
        monkeypatch.setattr(swap, name, value)
    monkeypatch.setattr(sys, "stdin", io.StringIO())
    for times in (1, 2):                                                # also when a version before that is still there
        (here / "works").unlink(missing_ok=True)
        assert swap.main(str(folder), str(here / "cocfarm"), "1.0", NEW, *program) == code
        assert opened(here, times * len(order)) == order * times and (folder / "version").read_text() == stays
    assert (here / "changes.txt").read_text().count(f"{NEW} is installed" if code == 0 else f"{NEW} was not installed, 1.0 is back") == 2


def test_windows_knows_the_new_version(tmp_path, monkeypatch):
    desktop, menu, app = folders = [tmp_path / name for name in ("Desktop", "Programs", "NightRaider")]
    for folder in folders:
        folder.mkdir()
    (desktop / "Night Raider 1.0.lnk").write_text("")                   # somebody threw away the one in the Start menu
    version = "Software\\Microsoft\\Windows\\CurrentVersion\\"
    keys, listed = {version + "Explorer\\User Shell Folders": {f.name: str(f) for f in folders}}, version + "Uninstall\\NightRaider"
    monkeypatch.setitem(sys.modules, "winreg", SimpleNamespace(
        HKEY_CURRENT_USER=0, REG_SZ=1, OpenKey=lambda _, path: nullcontext(keys[path]),
        CreateKey=lambda _, path: nullcontext(keys.setdefault(path, {})), QueryValueEx=lambda key, name: (key[name], 1),
        SetValueEx=lambda key, name, _, kind, value: key.update({name: value})))
    swap.rename("1.0", NEW, app)
    assert [f.name for f in (*desktop.iterdir(), *menu.iterdir())] == [f"Night Raider {NEW}.lnk"]
    assert listed not in keys                                           # it did not come from the setup file
    (app / "Uninstall.exe").write_text("")
    for now in (NEW, "99.1"):                                           # missing in the list of programs, then there
        swap.rename("1.0", now, app)
        assert keys[listed] == {"DisplayName": "Night Raider", "DisplayVersion": now, "UninstallString": f'"{app / "Uninstall.exe"}"',
                                "DisplayIcon": str(app / "Night Raider.exe")}


def test_waits_until_the_app_is_closed(installed, online):
    folder, here, program = installed
    made = update.Updater(here, online, program)
    made.code, made.new, made.found = folder, here / "cocfarm", update.Found(**online.told)
    shutil.copy(CODE / "swap.py", here)
    assert made.change({1: (12, 900.5), 3: (0, 1.0)}) and made.new is None
    time.sleep(1)
    assert not (here / "opened").exists() and (folder / "version").read_text() == "old"
    made.helper.stdin.close()
    os.close(made.line)                                                 # which happens when the app ends
    assert opened(here, 1) == ["works"] and made.helper.wait(20) == 0 and (folder / "version").read_text() == "works"


def test_what_farmed_goes_on(online, tmp_path, monkeypatch):
    made = update.Updater(tmp_path, online, ["app"])
    assert made.arrived() is None and made.says == ""                   # an ordinary start

    def change(to, ago=5):
        (tmp_path / "works").unlink(missing_ok=True)
        (tmp_path / "change.json").write_text(json.dumps({"at": time.time() - ago, "to": to, "farming": {"1": [12, 900.5]}}))
    change(VERSION)
    assert made.arrived() == {1: (12, 900.5)} and made.says == f"{VERSION} is installed."
    assert (tmp_path / "works").exists() and made.arrived() is None     # only once
    change(VERSION, ago=7200)
    assert made.arrived() == {}                                         # too late to farm on
    change(NEW)                                                         # this is the old one, which has come back
    assert made.arrived() == {1: (12, 900.5)} and made.says == f"{NEW} did not work here, so {VERSION} is back."
    assert look(online, tmp_path, install=True, by_itself=True).says == f"{NEW} is there, but it did not work here."
    assert look(online, tmp_path, install=True).new                     # if the player wants it, it tries again
