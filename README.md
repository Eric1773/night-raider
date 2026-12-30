<p align="center"><img src="website/preview.png" alt="Night Raider: a purple room at night, the game farms on the monitor while its player sleeps" width="720"></p>

# Night Raider

Night Raider is a free Windows app that farms gold and elixir in Clash of Clans. It works with the game in **Google Play
Games on PC**: it takes pictures of the game window, reads the words and numbers in them, and clicks inside that window.
It changes nothing in the files of the game and never asks for a password.

> **Your account can be banned for good.** Supercell forbids bots, and this one does not try to hide. Do not use it with an
> account that matters to you. Night Raider is not made, endorsed or supported by Supercell.

## What it does

- It looks for bases with as much gold and elixir as you ask for and drops your whole army all around the base, or on the
  side closest to the elixir storages. It casts spells where the troops fight, and leaves when a new battle would bring more.
- Between two attacks it puts the loot into the upgrades you choose, in this order: heroes, laboratory, buildings, walls and pets,
  and hero equipment with ores. It never spends gems. It buys walls four at a time, which takes as long as one, and says how
  many are left and how long they take. One builder always stays free. Once an hour it also
  empties the mines, collectors and drills.
- It can attack in the Builder Base instead: press Start on the page of that base. It uses the army that is loaded there: all around both bases, four
  times as fast once the game offers that, and it empties the elixir cart between the attacks. It stops when both storages there are full,
  after the time you set, or when no wall is left. It can turn the loot there into walls, buildings and upgrades of the Star Laboratory, with one builder always free.
  It has a dashboard of its own: how full both
  storages are and after how many attacks they will be, the stars, and what each attack has destroyed. The window turns from
  black and purple to orange there, so one look tells you which base you see.
- It farms on up to four accounts at once, when the game is open in a window for each. One page controls them all: it shows
  every village live and the loot of each battle of the last hour, starts and stops all of them or just one, and counts what
  they bring, over a whole night. While you play in one of the windows, the bot waits in the others, and then goes on with
  the battles there.
- There are only 20 settings, on one page for each base. The bot decides the rest by itself. Every account has its own. A table shows them side by side, and only what you change in its column
  "All" is changed for all of them.
- Each account has a schedule: on which days, from when to when, and in which of its two bases it plays. The page Schedule shows
  the week of all accounts, what they have played, what comes, and what that brings in a month if it goes on like that.
- An account can play by itself: it starts all upgrades that it can, notes when each of them is done, and leaves. It comes back early
  enough to fill both storages by then, about an hour before, starts the next ones, and puts what is left into walls. The games
  have to stay open for that.
- A run that you start yourself can end after a time, when your storages have as much as you want, or when no wall is left. It loads the game again when the connection is
  lost.
- It opens in the browser of any other device, if you want that: scan a code, and there are the game as it looks now, the
  numbers, the log, start and stop, and all settings. The way there goes through a free tunnel of Cloudflare, and only the
  link with its long key opens the page.
- It listens to your phone, if you want that: scan a code, and then write “status”, “report”, “start” or “stop 2” from
  anywhere. The messages go through [ntfy.sh](https://ntfy.sh), in a channel with a long random name that only you know.
- It installs new versions from inside the app, if you want that: it takes the code from here, compares its checksum, waits
  until the battles that are on are over, and goes on farming with the new version. If that one does not start, the old one
  comes back.
- It says what every hour, day and run brought in gold, elixir and dark elixir, for each account and for all together, what
  all of it was spent on and how much did not fit into full storages, in numbers and in words. It sends reports to your own
  Discord server if you want them.

It plays normal battles from the main village: no ranked battles and no clan wars. Since 2.10 it can also attack in the Builder
Base, with an army of Super P.E.K.K.As. That is off until you switch it on.

## Install it

1. You need Windows 10 or 11, and Clash of Clans in Google Play Games on PC with the game set to English.
2. Download the setup file from the [website](https://night-raider.bustling-mollusk.workers.dev/#install). It has 5 MB and
   downloads 116 MB of libraries while it installs.
3. Nobody has signed the file, so Windows may warn you. If you would rather not trust it, build it yourself, see below.
4. Load your army in the game, open Night Raider, choose how much loot a base must have, and press **Start farming**, or
   **Start all** with several accounts. F8 stops all of them from anywhere.

The [website](https://night-raider.bustling-mollusk.workers.dev) has a copy of the app that you can try, and explains the
settings and the messages.

## How it is made

Python 3.13 with PySide6, OpenCV and RapidOCR.

- `cocfarm/ui.py`: the window, with the accounts on its left. Its pages: `control.py` for all accounts, with the table of
  their settings, `village.py` for one account, `past.py` for the history, `remote.py` for the phone, and `about.py` for the
  app itself. `fields.py`: every setting with its title and its field. `forge.py`: the dashboard of the Builder Base. `look.py`: colors, buttons and panels. `plots.py`:
  charts and tables.
- `cocfarm/session.py`: runs the bot behind it, one for each window of the game. `farm.py`: what the pages know about one of
  them. `bot.py`: the farming loop. `pages.py`: goes from one page of the game to the next as fast as the game does.
  `battle.py`: one attack. `builder.py`: the attacks in the Builder Base.
- `cocfarm/upgrades.py` and `walls.py`: what the loot goes into between two attacks. `buildlist.py`: the Build menu of the
  game.
- `cocfarm/screen.py`: turns text on the screen into a state, a button and numbers. `window.py`: pictures and input.
  `frame.py`: where the game is in a window of another shape.
- `cocfarm/accounts.py`: settings for each account, known by the level and the name in its village. `config.py`: all
  settings and what they start with.
- `cocfarm/history.py`: all runs so far with their loot, read from `log.txt`, for the History and Lifetime pages. `story.py`:
  the same in words.
- `cocfarm/limits.py`: which loot limits would have brought the most, from the bases that the bot saw.
- `cocfarm/reports.py`: one message with the numbers of a run in a Discord channel, kept up to date, through a webhook
  that the player makes there. Nothing is sent without its address. `phone.py`: what the player writes on their phone, and
  the answers. `web.py`: sends and receives with what Windows has for that.
- `cocfarm/anywhere.py`: the page for the browser of other devices (`page.html`), who gets in, and the tunnel that leads there.
  `online.py`: its page in the app.
- `cocfarm/update.py`: finds a new version and gets its code. `swap.py`: puts it in the place of the old one while the app is
  closed.
- `website/`: the website. `python3 website/build.py [address of the site] [address of the setup file]` puts it into one file.

Settings, `log.txt`, `crash.txt` and pictures of screens that it did not understand are in `%APPDATA%\NightRaider`. In the
install folder, `python -m cocfarm.check` prints everything that the bot sees, without clicking.

## Test and build it

    pip install -r requirements.txt pytest
    python -m pytest

The tests play whole battles against a made-up game, on Linux too, and take a few minutes.

`packaging/build.sh WORK_DIR OUTPUT.exe [SMALL_OUTPUT.exe]` builds the setup files on Linux. The small one downloads the
libraries from the Python package server while it installs (`packaging/fetch.py`), and an update only gets those that
changed. Name and version are in `cocfarm/__init__.py`. `packaging/newest.py` writes `newest.json`, in which the app finds
out that there is a new version.

## Problems and ideas

Open an issue. The last lines of `log.txt` help most. Pictures of your game show your name and your clan, so cut them out
first.

## License

[MIT](LICENSE). The setup files also contain Python and libraries under their own licenses, among them PySide6 (LGPL),
OpenCV and RapidOCR (Apache 2.0), ONNX Runtime (MIT) and NumPy (BSD). Their texts are in the install folder. The font
Oxanium has the SIL Open Font License, its text is in `cocfarm/fonts`.
