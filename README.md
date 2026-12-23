<p align="center"><img src="website/preview.png" alt="Night Raider: a purple room at night, the game farms on the monitor while its player sleeps" width="720"></p>

# Night Raider

Night Raider is a free Windows app that farms gold and elixir in Clash of Clans. It works with the game in **Google Play
Games on PC**: it takes pictures of the game window, reads the words and numbers in them, and clicks inside that window.
It changes nothing in the files of the game and never asks for a password.

> **Your account can be banned for good.** Supercell forbids bots, and this one does not try to hide. Do not use it with an
> account that matters to you. Night Raider is not made, endorsed or supported by Supercell.

## What it does

- It looks for bases with as much gold and elixir as you ask for and drops your whole army on the side closest to the
  elixir storages. It casts spells where the troops fight, and leaves when a new battle would bring more.
- Between two attacks it empties the mines, collectors and drills, and upgrades walls with gold or elixir, several at once.
  It always keeps as much as you want and never spends gems.
- It keeps settings for each of your accounts, starts at a time of day, and stops after a number of attacks, after a time
  or at full storages. It loads the game again when the connection is lost.
- It shows what every hour, day and run brought, and sends reports to your own Discord server if you want them.

It plays normal battles from the main village: no ranked battles, no clan wars, no Builder Base.

## Install it

1. You need Windows 10 or 11, and Clash of Clans in Google Play Games on PC with the game set to English.
2. Download a setup file from the [latest release](https://github.com/Eric1773/night-raider/releases/latest). The small one
   has 5 MB and downloads 116 MB of libraries while it installs. The large one has everything in it.
3. Nobody has signed the file, so Windows may warn you. If you would rather not trust it, build it yourself, see below.
4. Load your army in the game, open Night Raider, choose how much loot a base must have, and press **Start farming**.
   F8 stops it from anywhere.

The [website](https://night-raider.bustling-mollusk.workers.dev) has a copy of the app that you can try, and explains the
settings and the messages.

## How it is made

Python 3.13 with PySide6, OpenCV and RapidOCR.

- `cocfarm/ui.py`: the window. `session.py`: runs the bot behind it. `bot.py`: the farming loop. `battle.py`: one attack.
  `walls.py`: wall upgrades between two attacks.
- `cocfarm/screen.py`: turns text on the screen into a state, a button and numbers. `window.py`: pictures and input.
  `frame.py`: where the game is in a window of another shape.
- `cocfarm/accounts.py`: settings for each account, known by the level and the name in its village.
- `cocfarm/history.py`: all runs so far with their loot, read from `log.txt`, for the History and Lifetime pages.
- `cocfarm/limits.py`: which loot limits would have brought the most, from the bases that the bot saw.
- `cocfarm/reports.py`: one message with the numbers of a run in a Discord channel, kept up to date, through a webhook
  that the player makes there. Nothing is sent without its address. `web.py`: sends it with what Windows has for that.
- `website/`: the website. `python3 website/build.py [address of the site] [address of the setup file]` puts it into one file.

Settings, `log.txt`, `crash.txt` and pictures of screens that it did not understand are in `%APPDATA%\NightRaider`. In the
install folder, `python -m cocfarm.check` prints everything that the bot sees, without clicking.

## Test and build it

    pip install -r requirements.txt pytest
    python -m pytest

The tests play whole battles against a made-up game, on Linux too, and take a few minutes.

`packaging/build.sh WORK_DIR OUTPUT.exe [SMALL_OUTPUT.exe]` builds the setup files on Linux. The small one downloads the
libraries from the Python package server while it installs (`packaging/fetch.py`), and an update only gets those that
changed. Name and version are in `cocfarm/__init__.py`.

## Problems and ideas

Open an issue. The last lines of `log.txt` help most. Pictures of your game show your name and your clan, so cut them out
first.

## License

[MIT](LICENSE). The setup files also contain Python and libraries under their own licenses, among them PySide6 (LGPL),
OpenCV and RapidOCR (Apache 2.0), ONNX Runtime (MIT) and NumPy (BSD). Their texts are in the install folder.
