{
  /* The address of the setup file. While it is empty, the button says that the link is not there yet. */
  const DOWNLOAD = "";
  /* The invitation to the Discord server. While it is empty, the page says that the server opens soon. */
  const DISCORD = "";
  /* The public place of the source code. While it is empty, the page does not call the app open source. */
  const SOURCE = "https://github.com/Eric1773/night-raider";
  /* The setup file itself: its name and its SHA-256, so that visitors can check what they got. */
  const SETUP = "NightRaider-2.15.0-Web-Setup.exe", SHA256 = "329CEADAA1D481D726B2E2E4681FFA9CD1BFD3C82260746612FD682A757D668A";

  const $ = id => document.getElementById(id), fmt = Demo.fmt, { make } = Copy;
  const calm = matchMedia("(prefers-reduced-motion: reduce)");

  /* --- the words that repeat ---------------------------------------------------------------------------------------- */
  const STEPS = [
    ["find", "It looks for a base with enough loot", "The app reads how much gold and elixir the game shows for a base. If that is less than you asked for, it presses Next. It searches with the normal attack button only, never for a ranked battle.", "Two bases: one with little loot next to the button Next, one with a lot of loot next to the button Attack"],
    ["drop", "It drops the army on the side with the loot", "Elixir storages glow pink, so the app can find them in the picture. It picks a side close to them and sends in everything that is loaded: troops, siege machine and heroes.", "Dragons, balloons and a hero lined up along the side of a base that is closest to its elixir storages"],
    ["spells", "It casts spells where the troops fight", "Health bars show where your army is being hit. The spells go there in three waves, and the heroes use their abilities.", "Dragons with health bars fight inside glowing rings"],
    ["leave", "It leaves when the loot dries up", "The app knows how much loot your attacks bring per second. When a battle falls below that, it ends the battle and looks for the next base.", "A base in ruins, dragons that fly away, and a small chart of loot per second that falls below a dashed line"],
    ["home", "It puts the loot into the village", "Back home it starts the upgrades that it can pay for: heroes, laboratory, buildings and walls, in the order you choose. Once an hour it also empties the mines, collectors and drills. Then it starts again.", "A village where coins rise from the mines and a wall changes its colour piece by piece"],
  ];
  const CARES = [
    ["guard", "In the attack", "A small base with a storage of each kind and its loot as two numbers", ["Uses the army that is loaded in the game, with heroes, siege machine and spells", "Takes gold or elixir when the game offers a reward in the middle of a battle", "Opens the star bonus", "Farms the Builder Base, too: both halves of a battle, the elixir cart and the walls"]],
    ["village", "In the village", "Mines with rising coins and a wall that is partly upgraded", ["Empties mines, collectors and drills once an hour", "Upgrades heroes, laboratory, buildings and walls in your order, and leaves as many builders free as you want", "Always keeps as much in the storages as you want", "Never spends gems and presses nothing in a message about money"]],
    ["through", "Through the night", "A phone shows the village while the monitor counts down the seconds", ["Loads the game again when the connection is lost", "Waits for forced breaks and maintenance to end", "Gives way when you open the game on your phone, and goes on later if you want that", "Tries again after a problem and keeps the PC awake while it farms"]],
    ["hands", "In your hands", "A large F8 key", ["F8 stops it from anywhere, your mouse stays free", "Shows the live game in the browser of any other device, with start, stop and all settings", "Stops after a number of attacks, after a time, at full storages or when no wall is left", "Sends reports into your own Discord server, if you want them", "Shows what every hour, day and run brought, and all of it together since the first one"]],
  ];
  const OPTIONS = [
    ["Which bases", [
      ["Gold, at least", "400,000", "What a base must have for an attack."],
      ["Elixir, at least", "400,000", "The same for elixir."],
      ["Enough when it has", "Either one", "One of the two amounts, or both."],
      ["Stop after skipping this many bases in a row", "60", "So that it does not search all night when your amounts are too high."],
    ]],
    ["Attacking", [
      ["Drop troops on", "Loot side", "The side with the most loot, any side, which is picked by chance, or all around the base."],
      ["Cast spells where the troops fight", "On", "Off means that the spells stay unused."],
      ["End a battle when a new one brings more loot", "On", "It compares the battle with what your attacks brought per second so far."],
      ["Use hero abilities after", "12 s", "Counted from the moment the heroes land."],
      ["End when nothing is destroyed for", "25 s", "For an army that is stuck or gone."],
    ]],
    ["Between attacks", [
      ["Empty the mines, collectors and drills", "On", "Once an hour, with one tap for each kind of loot that is ready."],
      ["What the loot goes into", "Walls", "Heroes, laboratory, buildings, walls and pets, in any order, and hero equipment with ores. Only walls are switched on at first."],
      ["In each of these, start with", "Nothing", "Names of upgrades, such as archer, army camp. No other one of the same kind is started before them, and their loot is kept."],
      ["Builders always free", "1", "Heroes and buildings never take these. Walls need one, but only for a moment."],
      ["When no wall is left, use all builders", "Off", "Then no builder has to wait for walls any more."],
      ["Heroes at a time, at most", "2", "A hero does not fight while it is being upgraded."],
      ["Heroes, laboratory, buildings and pets leave at least", "0", "An amount of gold and elixir, and one of dark elixir."],
      ["Pay for walls with", "Either one", "Gold, elixir, or whichever is enough."],
      ["Walls leave at least this much gold and elixir", "100,000", "It is there for the other upgrades. 100,000 gold always stay, because the game takes some for each search."],
    ]],
    ["In the Builder Base", [
      ["Drop troops on", "All around", "On both bases, or on one side."],
      ["Use the hero's ability each time it is ready", "On", "As soon as it has loaded again."],
      ["Play on at 4x speed as soon as the game offers it", "On", "The game shows that button about a minute after the last troop."],
      ["Empty the elixir cart beside the ship", "On", "Between two attacks. Most of the elixir there comes from it."],
      ["Upgrade walls, the cheapest ones first", "Off", "With gold, elixir, or whichever is enough. The Builder Hall is never touched."],
      ["Stop after", "No limit", "Its own times and limits, apart from those of the village."],
    ]],
    ["Starting, stopping and going on", [
      ["Start and stop every day at", "Off", "Two times of day for each account. The app and the game must be open then, and the app keeps the PC awake. If you set both, “Stop after” does not count between them."],
      ["Stop after", "1 h", "You can type 6h, or 6h 30m. 0 means no limit. A battle that has begun is finished first."],
      ["Or after so many attacks", "20", "0 means no limit."],
      ["Or when no wall is left to upgrade", "Off", "When all walls are as high as your Town Hall allows."],
      ["Stop when both storages reach", "Off", "An amount of gold and one of elixir."],
      ["If you play on another device, go on here after", "Never", "Or after as many minutes as you set."],
      ["After a problem, wait a little and try again", "On", "After 3 minutes, and after five times without a battle in between only every 15 minutes."],
      ["Report this account in Discord", "On", "For this, you paste the address of a webhook of your own server once into the page Reports."],
    ]],
  ];
  const ANSWERS = [
    ...SOURCE ? [["What does it cost?", "Nothing. It is free, and its code is open: you may read it, change it and pass it on.", SOURCE, "The code"]] : [],
    ["Can I get banned for this?", "Yes, and for good. Supercell writes that it permanently bans the accounts it recognises as bots. The app does not try to hide, so do not use it with an account that matters to you."],
    ["How does it work?", "It takes pictures of the game window, reads the words and numbers in them, and clicks inside that window. All of this happens on your PC, and it changes nothing in the files of the game.| “Show what the bot reads” above the copy of the app shows it at work."],
    ["Does it want my password?", "No. It works with the game window that is already open on your PC, and it never asks for a password, an account or a payment."],
    ["Does it ever spend gems or money?", "No. It pays for upgrades with gold, elixir, dark elixir and ores, and when a message asks for gems or money, it presses nothing there. An offer to sell you missing gold for gems is closed with the back key of Android, which cannot buy anything."],
    ["Can I use the PC while it farms?", "Yes. It clicks inside the game window without moving your mouse, and other windows can cover the game. While the game is minimized, the bot waits, because Windows stops drawing a minimized window. It goes on by itself as soon as you open it again. When the game is open in several windows and you play in one of them, the bot waits in the others until you use another program, or for a minute without mouse and keyboard. While it farmed on a PC with an Intel Core i7-14700KF, the app took 9 percent of the processor and about 300 MB of memory. On a smaller processor it takes more, up to about half of it."],
    ["Is the file safe?", "Nobody has checked and signed it, so Windows cannot tell you, and you have to trust the one who gave it to you. You can look for yourself: the app is written in Python, all of its code is public, and after the installation it is also in the folder %LOCALAPPDATA%\\Programs\\NightRaider\\app\\cocfarm as text. The setup file gets the libraries that it uses from the official server of the Python packages and compares each of them with a fixed checksum."],
    ["Which army should I use?", "One that needs no steering. The app drops everything within seconds and then only follows with spells and hero abilities. It was tested with ten electro dragons, four balloons, the Grand Warden and six spells."],
    ["How much loot should I ask for?", "That depends on the bases you meet. On one real night the bot attacked from one million gold or elixir on. One million of both would have brought a little more, and 400,000 clearly less.| Open your own log on this page, and it works this out for your bases."],
    ["Does it play ranked battles, clan wars or the Builder Base?", "No ranked battles and no clan wars. The Builder Base, yes: it has pages and a dashboard of its own in the app. Press Start there, and the bot attacks with the army that is loaded, all around both bases, empties the elixir cart between two attacks and upgrades walls, if you want that. It has farmed there for whole nights with Super P.E.K.K.As, and for a few hours with Sneaky Archers."],
    ["Can I use it on another device?", "Yes. The bot and the game stay on your PC, and you open Night Raider in the browser of your phone, tablet or laptop. Turn that on on the page Web of the app and scan the code, or copy the link. You see the game as it looks now, the numbers, the storages and the log of each account, you start and stop them, and you change every setting.| The way there goes through a free tunnel of Cloudflare. For that, the app gets the program cloudflared from GitHub once, 56 MB, and compares its checksum. Whoever has your link can do all of this, so do not post it anywhere. “New key” locks out every device that has the old one. The link changes when the PC starts again."],
    ["Can I control it with short messages?", "Yes, if you turn it on on the page Phone of the app. The app then shows a code that you scan with your phone. It opens a page of ntfy.sh, a free service that passes on short messages, without an account. There you write “status”, “start”, “stop” or “stop 2”, or press a button, and the app answers. Its page Phone in the copy above lets you try that.| Whoever has your link can do the same, so keep it to yourself. The app makes a new one whenever you want. Nothing else can be done through it, apart from installing the newest version: no settings, no upgrades."],
    ["Can it start and stop by itself?", "Yes, every day at the times that you choose for each account on its page Time. If you set both times, it farms from the one to the other, and “Stop after” only counts for what you start during the rest of the day. Before it stops, it finishes the battle that is on. Leave the app and the game open. The app keeps the PC from going to sleep until then, and it tells you on Discord if it could not start, provided that you set up the reports."],
    ["Do I lose trophies, my league or my shield?", "No. Supercell writes about normal battles that nobody can lose trophies in them, that there is no limit to them, and that attacking does not shorten a shield. Trophies and leagues belong to the ranked battles, which the app leaves alone.", "https://supercell.com/en/games/clashofclans/blog/release-notes/get-ready-for-ranked-update", "Supercell’s notes"],
    ["Does it start upgrades?", "Yes, if you want that. Between two attacks it puts the loot into heroes, laboratory, buildings, walls and pets, in the order that you choose for each account on its page Upgrades, and ores into the equipment that your heroes wear. You can also name the ones to start with, such as Archer or Army Camp. One builder always stays free, or as many as you set. It never touches the Town Hall and never spends gems. A hero does not fight while it is being upgraded, so it starts two of them at a time at most. Troops cost nothing in the game, and it uses the army that you have loaded."],
    ["Does it run in BlueStacks, on a Mac or on a phone?", "No. It is made for the window of Google Play Games on a Windows PC, with the game set to English."],
    ["Can it farm with several accounts?", "Yes, with up to four at the same time. Google Play Games can open the game in several windows, each with another Google account. The control page of the app shows them side by side, with what each one is doing and what it has brought, and starts and stops them together or one by one. Every account has all of its settings to itself. The app never switches the account in a window. When you do, it goes on there with the settings that you made for that account, and on one that is new to it, it takes the standard settings and spends no loot until you have pressed Start again.| Each account that a bot plays can be banned."],
    ["What if the game gets an update?", "The app reads the words on the screen, so it does not mind new pictures. If a button gets a new name, the app may no longer know that screen. Then it tries again a few times, stops, and keeps a picture of the screen, and it needs a new version."],
    ["How large must the game window be?", "Large enough that you can read the loot of a base in it. The app skips bases whose loot it cannot read. After five of them in a row it attacks anyway and tells you that a larger window can help."],
    ["What does it store, and does it send anything?", "It keeps your settings, the names and levels of your accounts, a log, a table of your attacks and a few pictures of the game in the folder %APPDATA%\\NightRaider on your PC. It sends nothing anywhere, unless you want reports, control it from your phone or open it to your other devices. For the reports you make a webhook in your own Discord server and paste its address into the app. Then the app writes the numbers of the run into that channel, and what happened last. There are no pictures and no names from the game in it. What it answers to your phone goes through ntfy.sh, with the names of your accounts as the app shows them. What your other devices show goes through Cloudflare, pictures of the game included. When it looks for a new version, it gets a small file from GitHub and says nothing about you."],
    ["How do I update it?", "Press “Look for a new version” on the page App. If there is one, the app takes its code from the public repository, compares its checksum, and installs it once the battles that are on are over. Then your accounts go on farming, with the settings that they have. If the new version does not start, the old one comes back. You can also let the app do all of that by itself.| Up to version 2.1 there is no such button: close the app and run the new setup file. It downloads only what changed."],
    ["How do I remove it?", "Uninstall Night Raider in the Windows settings under Apps. If you also want the log and your settings gone, delete the folder %APPDATA%\\NightRaider."],
  ];
  const FIVE = ["Version of Night Raider: ", "What I wanted to do: ", "What the app said last: ", "Size and shape of the game window: ", "Since when it happens: "].join("\n");
  const CHANGES = [
    ["2.15", "Your accounts in the browser of any other device: the game as it looks now, the numbers, the storages, the log, start, stop and all settings. Turn it on on the new page Web, and scan the code or copy the link. It is off until then, and only your link opens it."],
    ["2.14", "In the Builder Base, small troops such as archers land one by one all around the base, and the hero uses its ability each time it has loaded. The bot cancels a search that finds nobody, waits when a battle was cut off, and buys walls with both kinds of loot. Closes the results of the Raid Weekend, answers “Not now” when the game asks to turn on notifications, takes the free Daily Reward and the free chest of an event, and leaves the Goblin Researcher alone, who wants gems. Switches off a filter in the Build list, which can hide all walls. Goes on after a battle with full storages, where it could stop before."],
    ["2.13", "The Builder Base has pages of its own for attacks, upgrades and times, like the village, and Start attacks in the base that you look at. The bot can upgrade the walls there, the cheapest ones first, and empties the elixir cart beside the ship."],
    ["2.12", "A dashboard with colors of its own for the Builder Base: storages, stars, and what each attack has destroyed. The troops land all around both bases there, and the battle goes on at 4x speed once the game offers it."],
    ["2.10", "Can attack in the Builder Base: now and then between two attacks in the village, or only there. It wants an army of Super P.E.K.K.As, plays both halves of a battle, uses their ability and that of the hero, and comes back when the star bonus is reached. Can also ask your clan for troops before a battle. Both are off until you switch them on."],
    ["2.9.2", "Remembers for each account that its walls are done. With “Stop when no wall is left”, the next start needs one look at the list and ends again before the first battle, unless there are new walls. Before, the daily start farmed on until all storages were full."],
    ["2.9.1", "With all around, the troops land on other places in every battle, still on every side of the base."],
    ["2.9", "“Small window” shows only the big numbers of all accounts, which you can read from far away or on your phone in a stream of your screen. It finds the free quarter beside your games by itself. The control page says when an account is to start by itself, but its game is not open, and the bot still starts if you open it within an hour. A new account can take all settings of another one with one click. Buys several walls at once also when the sign of a building stands right beside the question of the game."],
    ["2.8.1", "Tells the spells on the troop bar from the troops, also when there is only one hero or siege machine between them. Before, the bot tried to drop those spells as troops for three quarters of a minute in each battle, and the heroes came only after that. When the window filled the screen, it does so again after an update."],
    ["2.8", "The page History tells in words what the bot did for each account: how much it brought, what it bought, how much of the loot did not fit into full storages, and how it ended. Write “report” on your phone, and you get the same about the last 24 hours. The page Lifetime shows what all the loot went into. When you use another window of the game in the middle of a battle, the bot goes on with that battle afterwards. Before, it only watched the rest of it. The mines are emptied once an hour now, because the time for that brings more in a battle. After a start, a game that has lost its connection is loaded at once. When the game takes a drag through the Build list for a tap, the bot closes the window that opens, and goes on. If the PC is shut down just while your settings are saved, they stay whole."],
    ["2.7", "Buys walls four at a time. Looking for a wall in the Build list takes as long as looking for several, so it waits until there is loot for four, for up to six battles, and it remembers where in the list they are. In a village with many upgrades left, that saves half a minute after each battle. If you have set a daily start and a daily stop, no time limit ends the farming between them, and an account that already farms when its daily start comes just goes on."],
    ["2.6", "Can take a break while your storages are full and nothing can be bought, because what a battle brings would be lost. It goes on by itself when the next builder is done, or when you have spent something. These breaks do not count in the loot per hour. The numbers of an account go on after an update, after a short pause and when the app is opened again, so in the morning you see what the whole night has brought, and since when."],
    ["2.5", "Goes on as soon as the game does. The bot knows each page again by its button, so it presses that right when it shows up, instead of reading the whole page first. Windows no longer slows it down to save power while other windows are in front, and it uses more of a strong processor, so it reads about twice as fast. Buys walls and starts upgrades with less waiting, too."],
    ["2.4", "The control page has a chart with the loot of each battle of the last hour, in the color of its account. Counts dark elixir, too: in each battle, on every page and in the reports. When the app is missing in the list of installed programs of Windows, the next update puts it back there."],
    ["2.3", "You can name the upgrades that come first, such as Archer or Army Camp: it starts no other one of the same kind before them, and saves the loot for them. Reads your storages right when the time of an upgrade in the village shines through beside the number. Before, it could buy a wall without counting it, and then left the walls alone until after the next battle."],
    ["2.2", "Listens to your phone, if you want that: write “status”, “start” or “stop” from anywhere, for all accounts or for one of them, and it answers and tells you when a bot has stopped. Nothing to sign up for: scan a code, and that is it. New versions are installed from inside the app, between two battles, and your accounts go on farming. A run can also end when no wall is left to upgrade."],
    ["2.1", "Shows how many walls are left and how long they take at the pace of this run, and when the next builder is done. Knows when all your walls are as high as your Town Hall allows, and looks for them much less often then. The builder that stayed free for them can work from then on, too, if you want that. Tells you when your storages are full. Answers the question “End Battle?” also when a number beside it looks like a price: before, it took that for a message about money and waited for three minutes. Every window has the name and the settings of its account from the start."],
    ["2.0", "A control page shows all your accounts at once: the picture of each game, what the bot does there, and what it has brought. It starts and stops them together or one by one. Up to four accounts farm at the same time. Every account has all of its settings to itself, the times of day and the limits too, and a table shows them side by side, so that you can also change one of them everywhere. All pages have a new look. Finds the walls in the Build list faster, because it goes straight to where they were the last time. You can take accounts that you do not need any more off the list."],
    ["1.12.3", "Drops the troops all the way around the base when you choose that. Before, most of them landed on the upper half in a small window. Reads every counter on the troop bar, so nothing stays behind. Always leaves 100,000 gold: the game takes some for each search, and once walls had used up all of it, no search could start any more."],
    ["1.12.2", "Goes on after a problem all night, instead of giving up after five. Finds the Upgrade button of the walls also when a digit of its price looks like a letter. An account whose level was misread is no longer taken for a new one."],
    ["1.12.1", "Knows when an upgrade in the laboratory or of equipment has begun. Before, it said that Confirm did nothing, although it had worked. Closes a Build menu that was left open in a small window, where it could stand still before. Takes the boat back to your village when the game was left in the Builder Base. It never upgrades the Town Hall, and now checks that a second time right before Confirm. When a version brings new settings, each account begins with them turned off."],
    ["1.12", "Farms on several accounts at once: open the game in a window for each, and every window gets a tab with its own settings, start, stop and numbers. Starts upgrades by itself, in the order you choose: heroes, laboratory, buildings, walls and pets, and hero equipment with ores. As many builders stay free as you want. Stops every day at a time that you set, too, and not only starts. Shows the game live, up to ten times a second."],
    ["1.10.1", "Upgrades walls again when only a few of a level are left. The game then shows fewer buttons, and the bot had pressed where one used to be."],
    ["1.10", "Starts by itself at a time of day, if you want that. Stops after the battle that is running, so that no battle is given away. All settings can be changed while it farms, and they count at once. The Farm page tells you which amounts of loot would have brought more on the bases that you met. The Lifetime page takes a goal and says how many hours of farming it still needs. In small game windows it reads your level, your storages and the counter of your spells better: some spells had stayed unused there. It no longer takes the timer of a building for your name."],
    ["1.9", "A History page shows what every hour, day and run brought. A Lifetime page adds up everything since your first run, with your records and the sums of each account. Each of your accounts has its own settings, and they change when you open another one in the game. Leaves the clan war page by itself, and no longer opens it by mistake when a mine lies under that button. Upgrades walls that are on sale one at a time, too: their yellow price had made it mistake elixir for gold. Reads small game windows better: the counters of troops and spells, and the question when it upgrades several walls at once."],
    ["1.8", "Upgrades several walls at once, as many as it can pay for, instead of one after the other. Sends reports to your phone through your own Discord server, if you want them. Reads your gold and elixir until two pictures agree. Closes windows that it does not know, such as offers, with the back key instead of stopping."],
    ["1.7.3", "Upgrades walls while they are on sale too. Before, the old price below the new one stopped it. Claims the star bonus also when its window comes up in front of the village. Presses nothing while the game shows a login, and goes on when you are done."],
    ["1.7.1", "Works in a game window of any shape. Before, the black bars around the game confused it, for example when the window filled half of the screen. Waits while the window is minimized or closed, and goes on by itself when it is back. You can start it from the army screen too."],
    ["1.7", "New name and new colors. Until 1.6.6 the app was called Clash Farm Bot. The new one takes its place and brings your settings and your log along. The setup file has 5 MB instead of 8."],
    ["1.6.6", "Reads your gold and elixir twice before it upgrades a wall. Read with a digit too many, they had made it try walls that it could not pay for. Closes an offer to sell you the missing gold for gems with the back key. Needs much less of the processor."],
    ["1.6.5", "Loot that cannot be right on the results screen is read again. Before that, one such mistake spoiled the sum of the night, and the bot left battles too early."],
    ["1.6.4", "Goes on after an offer or a message about gems. It presses nothing there. It waits until the game wants to be loaded again, and does only that."],
    ["1.6.3", "Player names with a dollar sign or the word gem no longer count as a message about money. Loot with a digit too many is read again."],
    ["1.6.2", "After a problem it no longer takes a ranked battle that you opened yourself for its own search."],
    ["1.6.1", "Tries again by itself after a problem, gets out of a results screen that hangs, waits when the game delays the next attack, and keeps the PC awake while it farms."],
    ["1.6", "Finds the elixir storages and attacks from a side close to them. Casts spells where the troops fight. Ends a battle when a new one brings more loot. Writes a table of all attacks."],
    ["1.5", "Empties mines, collectors and drills. Goes on by itself after you played on another device."],
    ["1.4", "Upgrades walls between attacks with gold or elixir. Attacks from a different side each time."],
    ["1.3", "Drops the army faster and takes the rewards that the game offers during and after a battle."],
    ["1.2", "Goes home by itself and starts the next attack. Counts the loot from the results screen. Leaves ranked battles alone."],
  ];

  STEPS.forEach(([name, title, text, picture]) => {
    const canvas = make("canvas", { ariaLabel: picture }); canvas.setAttribute("role", "img"); canvas.dataset.scene = name;
    $("path").append(make("li", {}, canvas, make("div", {}, make("h3", { textContent: title }), make("p", { textContent: text }))));
  });
  CARES.forEach(([name, title, picture, list]) => {
    const canvas = make("canvas", { ariaLabel: picture }); canvas.setAttribute("role", "img"); canvas.dataset.scene = name;
    $("cares").append(make("article", {}, canvas, make("div", {}, make("h3", { textContent: title }), make("ul", {}, ...list.map(t => make("li", { textContent: t }))))));
  });
  const small = matchMedia("(max-width: 860px)");       // a phone shows the names of the groups first
  OPTIONS.forEach(([title, rows]) => $("list").append(make("details", { open: !small.matches }, make("summary", {}, make("h3", { textContent: title })), make("dl", {}, ...rows.map(([name, now, why]) =>
    make("div", {}, make("dt", { textContent: name }), make("dd", { className: "now", textContent: now }), make("dd", { className: "why", textContent: why })))))));
  let unfolded = [];                                   // for paper everything is opened, and closed again after that
  addEventListener("beforeprint", () => { unfolded = [...document.querySelectorAll("details:not([open])")]; for (const d of unfolded) d.open = true; });
  addEventListener("afterprint", () => { for (const d of unfolded) d.open = false; unfolded = []; });
  const fold = () => { if (!unfolded.length) for (const d of $("list").children) { d.open = !small.matches; d.firstChild.tabIndex = small.matches ? 0 : -1; } };      // to fold on phones, plain lists on a wide screen
  small.addEventListener("change", fold);
  $("list").addEventListener("click", e => { if (!small.matches && e.target.closest("summary")) e.preventDefault(); });
  fold();
  ANSWERS.forEach(([q, a, href, name]) => {               // what comes after | makes no sense on paper
    const [text, screen] = a.split("|");
    $("answers").append(make("details", {}, make("summary", { textContent: q }), make("p", {}, text, ...(screen ? [make("span", { className: "screen", textContent: screen })] : []), ...(href ? [" ", make("a", { href, textContent: name })] : []))));
  });
  const said = list => list.map(([says, means]) => make("div", {}, make("dt", { textContent: `“${says}”` }), make("dd", { textContent: means })));
  Messages.GROUPS.forEach(([title, list]) => $("groups").append(make("details", {}, make("summary", { textContent: title }), make("dl", { className: "said" }, ...said(list)))));
  const find = () => {
    const text = $("find").value.trim(), list = Messages.find(text);
    $("found").hidden = !list.length;
    $("found").replaceChildren(...said(list));
    $("found-text").textContent = !text || list.length ? "" : text.length < 3 ? "" : "I know no message like that. Maybe one of these groups has it.";
  };
  $("find").addEventListener("input", find);
  CHANGES.forEach(([v, text], k) => $(k < 5 ? "changes" : "older").append(make("div", {}, make("dt", { textContent: v }), make("dd", { textContent: text }))));
  $("download").append(...(DOWNLOAD
    ? [make("a", { className: "button", href: DOWNLOAD, textContent: "Download the setup file" }), make("details", { className: "table" }, make("summary", { textContent: "Check that it is the right file" }),
      make("p", { textContent: "When it is in your Downloads folder, type this in PowerShell:" }), make("code", { textContent: `Get-FileHash $HOME\\Downloads\\${SETUP}` }),
      make("p", { textContent: "It must show this value:" }), make("code", { textContent: SHA256 }))]
    : [make("button", { type: "button", className: "button", disabled: true, ariaDisabled: "true", textContent: "Download the setup file" }), make("p", { textContent: "The file is not online yet. As soon as it is, this button leads to it." })]));

  /* --- the app ------------------------------------------------------------------------------------------------------ */
  const player = Copy.accounts[0].player;               // the first account is also on the monitor at the top of the page
  Copy.onFolder(() => {
    why("In the real app this opens the folder with log.txt and attacks.csv. Further down on this page you can open such a log.");
    $("why").scrollIntoView({ block: "nearest", behavior: calm.matches ? "auto" : "smooth" });
  });
  addEventListener("keydown", e => { if (e.key === "F8") { e.preventDefault(); for (const a of Copy.accounts) a.player.stop(); } });
  $("reads").addEventListener("change", () => {
    for (const a of Copy.accounts) a.player.game.reading = $("reads").checked;
    $("reads-text").hidden = !$("reads").checked;
    Copy.draw();
  });
  /* What happens when ... */
  const why = text => { $("why").textContent = text; };
  const event = (id, act) => $(id).addEventListener("click", () => {
    touched = true;
    const a = Copy.current();
    a.start();
    if (Copy.page() !== a) Copy.open("Control"); else if (Copy.tab() !== "Live") Copy.open(a);
    why(act(a));
    Copy.refresh();
    $("app").querySelector("canvas").scrollIntoView({ block: "nearest", behavior: calm.matches ? "auto" : "smooth" });
  });
  event("phone", a => {
    a.player.phone();
    const n = a.cfg.resume_minutes;
    return n ? `The bot gives way there for ${n === 1 ? "one minute" : `${fmt(n)} minutes`}, then it loads the game of ${a.name} again and goes on. The others go on all the time.`
      : `The bot of ${a.name} stops and leaves the game to you. Set a time on the page Time under “If you play on another device, go on here after”, and it comes back by itself.`;
  });
  event("cut", a => {
    const n = Demo.LOST_WAITS[a.bot.lost], wait = n && (n < 60 ? `${n} seconds` : n === 60 ? "one minute" : `${n / 60} minutes`), again = a.bot.lost;
    a.player.cut();
    return wait ? `The bot of ${a.name} waits ${wait} and loads the game again.${again ? "" : " When that happens once more before the next battle, it waits longer."}`
      : a.cfg.keep_trying ? "Three times without a battle in between are too many. The bot stops for three minutes, then it tries again." : "Three times without a battle in between are too many, so the bot stops.";
  });
  event("ahead", () => {
    const sum = key => Copy.accounts.reduce((n, a) => n + a.results[key], 0), before = ["attacks", "gold", "elixir", "walls"].map(sum);
    Copy.ahead(30);
    const [attacks, gold, elixir, walls] = ["attacks", "gold", "elixir", "walls"].map((key, k) => sum(key) - before[k]), over = Copy.accounts.filter(a => !a.farming && a.bot);
    return `${attacks === 1 ? "One attack" : `${fmt(attacks)} attacks`} later: ${Nights.amount(gold)} gold and ${Nights.amount(elixir)} elixir more${walls ? `, ${fmt(walls)} wall${walls === 1 ? "" : "s"} upgraded` : ""}.${over.length ? ` ${over[0].name} has stopped. ${over[0].bot.reason}` : ""}`;
  });
  $("another").addEventListener("click", () => {
    touched = true;
    const a = Copy.add();
    Copy.open("Control");
    a.player.game.reading = $("reads").checked;
    why(`The game is open in one more window, and ${a.name} gets a card and settings of its own. Press “Start the others”, and the bot farms there too.${Copy.accounts.length === Copy.MOST ? " Four accounts at once are the most." : ""}`);
    $("another").disabled = Copy.accounts.length === Copy.MOST;
    $("app").scrollIntoView({ block: "start", behavior: calm.matches ? "auto" : "smooth" });
  });

  /* Other parts of the page can put settings into the app, for all accounts. The fields that changed are marked for a moment. */
  const put = (change, text) => {
    const first = Copy.put(change);
    why(text);
    (small.matches ? first : $("app")).scrollIntoView({ block: small.matches ? "center" : "start", behavior: calm.matches ? "auto" : "smooth" });
  };
  $("whole").addEventListener("click", () => put({ max_attacks: 0, max_minutes: 360, resume_minutes: 1 }, "Set for a whole night, in all accounts: no limit for attacks, six hours, and it goes on one minute after you opened the game on your phone."));

  /* --- the night ---------------------------------------------------------------------------------------------------- */
  const { amount, clock, svg } = Nights, OURS = { ...NIGHT, walls: NIGHT.walls.map(([t, kind]) => [t, kind, NIGHT.price]) };
  let night = OURS, mine = [];
  $("night-span").textContent = `from ${clock(OURS.zero + OURS.battles[0][0])} to ${clock(OURS.zero + OURS.end)}`;
  const nights = () => {                               // all nights of the visitor's log, to compare and to choose from
    $("every").hidden = mine.length < 2;
    if (mine.length < 2) return;
    const facts = mine.map(Nights.facts), sum = k => facts.reduce((s, f) => s + f[k], 0), walls = sum("walls");
    $("every-title").textContent = mine.length > 60 ? "Loot of the last 60 nights, in millions" : "Loot per night, in millions";
    $("every-sum").textContent = `All ${fmt(mine.length)} nights together: ${amount(sum("gold"))} gold and ${amount(sum("elixir"))} elixir from ${fmt(sum("attacks"))} attacks${walls ? `, ${fmt(walls)} walls upgraded` : ""}.`;
    Nights.compare($("every-plot"), mine, mine.indexOf(night), { say: text => { $("every-readout").textContent = text; }, pick: k => { which.value = k; night = mine[k]; tell(); } });
  };
  let until = () => {};
  const chart = () => until = Nights.draw($("plot"), night, { say: text => { $("readout").textContent = text; }, title: $("chart-title"), brick: $("brick"), sign: $("sign") }) || until;
  const list = (id, rows) => $(id).replaceChildren(...rows.map(([n, name]) => make("div", {}, make("dt", { textContent: name }), make("dd", { textContent: n }))));
  const tell = () => {                                 // everything that depends on the night
    const f = Nights.facts(night), own = night !== OURS, wall = f.walls === 1 ? "wall" : "walls";
    $("night-title").textContent = own ? mine.length > 1 ? "Your nights" : "Your night" : "One real night";
    $("night-text").hidden = own;
    $("mine").hidden = !own;
    $("gaps").hidden = own;
    const stop = night.stops?.at(-1);
    $("stopped").hidden = !stop;
    if (stop) {
      const what = make("button", { type: "button", className: "link", textContent: "What that means" });
      what.addEventListener("click", () => { $("find").value = stop[1]; find(); $("messages").scrollIntoView({ behavior: calm.matches ? "auto" : "smooth" }); });
      $("stopped").replaceChildren(`The bot stopped ${night.stops.length === 1 ? "" : `${fmt(night.stops.length)} times, the last time `}at ${clock(stop[0])}: “${stop[1]}” `, what);
    }
    list("totals", [[amount(f.gold), "gold"], [amount(f.elixir), "elixir"], [fmt(f.attacks), `attack${f.attacks === 1 ? "" : "s"} in ${Nights.span(f.length)}`],
      [fmt(f.walls), f.price ? `${wall} upgraded, ${amount(f.price)} each` : f.walls ? `${wall} upgraded for ${amount(f.spent)}` : "walls upgraded"]]);
    film.load(night);
    reel(film.to, false);
    list("facts", [...(f.dark ? [[amount(f.dark), "dark elixir"]] : []), [amount(f.rate), "per hour, with all pauses"], [amount(f.each, 2), "per attack"], [amount(f.best, 2), "best attack"], ...(f.took ? [[`${Math.round(f.took)} seconds`, "per battle"]] : []), [fmt(f.skipped), "bases skipped"]]);
    $("between").hidden = !night.events?.length;
    $("corrected").hidden = !night.battles.some(b => b[6]);
    $("events").replaceChildren(...(night.events || []).flatMap(([t, , words]) => [make("dt", { textContent: clock(night.zero + t) }), make("dd", { textContent: words })]));
    $("attacks").replaceChildren(make("thead", {}, make("tr", {}, ...["Began", "Took", "Gold offered", "Elixir offered", "Gold won", "Elixir won"].map(t => make("th", { textContent: t, scope: "col" })))),
      make("tbody", {}, ...night.battles.map(([t, took, og, oe, g, e, corrected]) => make("tr", {}, ...[clock(night.zero + t) + (corrected ? " *" : ""), took ? `${took} s` : "", ...(og + oe ? [fmt(og), fmt(oe)] : ["", ""]), fmt(g), fmt(e)].map(t => make("td", { textContent: t }))))));
    hide();
    const rate = Math.max(1, Math.round(f.rate / 1e6)), short = f.rate < 1e6;
    if (!asks.rate.dataset.own) asks.rate.value = short ? (f.rate / 1e6).toFixed(2) : rate;
    $("rate-text").textContent = `Gold and elixir together. ${own ? "Your night" : "The night above"} brought ${short ? amount(f.rate) : `${rate} million`} an hour, with all pauses.`;
    nights();
    chart();
    judge();
    reckon();
  };

  /* The night once more in half a minute: the picture, the four numbers above and the bars of the chart follow the same time. */
  const film = new Replay.Film($("film")), knob = $("film-at");
  let playing = false, shown = 0, soonest = false;     // the picture itself waits until somebody comes near it
  const reel = (t, runs = playing) => {
    const over = t >= film.to, sum = film.sum(shown = Math.min(film.to, Math.max(film.from, t))), hour = clock(night.zero + shown), figures = [...$("totals").querySelectorAll("dd")];
    playing = runs && !over;
    if (over) for (const el of figures) el.style.minWidth = "";
    else for (const el of figures) el.style.minWidth ||= `${el.offsetWidth}px`;       // so that nothing moves while they count
    [amount(sum.gold), amount(sum.elixir), fmt(sum.attacks), fmt(sum.walls)].forEach((n, k) => { if (figures[k].textContent !== n) figures[k].textContent = n; });
    if (soonest && (!playing || seenNow.has(film.canvas))) film.draw(shown, calm.matches);
    until(over ? undefined : shown);
    $("film-time").textContent = hour;
    $("film-play").textContent = playing ? "Pause" : over ? "Play the night" : "Continue";
    knob.value = Math.round((shown - film.from) / Math.max(1, film.to - film.from) * 1000);
    knob.style.setProperty("--at", `${knob.value / 10}%`);
    knob.setAttribute("aria-valuetext", `${hour}: ${amount(sum.gold)} gold, ${amount(sum.elixir)} elixir, ${fmt(sum.attacks)} attacks, ${fmt(sum.walls)} walls`);
    const passed = over ? null : (night.events || []).filter(([at]) => at <= shown && at > shown - 3 * film.speed).at(-1);
    $("film-says").textContent = passed ? `${clock(night.zero + passed[0])}: ${passed[2]}.` : playing ? "" : `A coin is about ${fmt(Replay.COIN)} in loot${film.walls.length ? `, a golden piece of the wall is one upgrade${film.walls.length > Replay.RING.length ? `. After ${Replay.RING.length} of them the next colour begins` : ""}` : ""}.`;
  };
  for (const el of [$("film-play"), film.canvas]) el.addEventListener("click", () => {
    reel(shown >= film.to ? film.from : shown, !playing);
    if (playing) film.canvas.scrollIntoView({ block: "nearest", behavior: calm.matches ? "auto" : "smooth" });
  });
  knob.addEventListener("input", () => reel(film.from + (film.to - film.from) * knob.value / 1000, false));

  const picture = $("picture"), blank = picture.src, hide = () => { $("made").hidden = true; $("copied").textContent = ""; picture.src = blank; };
  const present = (src, width, height, what, keep) => {
    const f = Nights.facts(night);
    Object.assign(picture, { src, width, height, alt: `${what}: ${amount(f.gold)} gold, ${amount(f.elixir)} elixir, ${fmt(f.attacks)} attack${f.attacks === 1 ? "" : "s"}${f.walls ? `, ${fmt(f.walls)} wall${f.walls === 1 ? "" : "s"} upgraded` : ""}.` });
    picture.style.maxWidth = `${width}px`;
    $("keep").textContent = keep;
    $("made").hidden = false;
    $("made").scrollIntoView({ block: "nearest", behavior: calm.matches ? "auto" : "smooth" });
  };
  $("make").addEventListener("click", () => {
    $("copied").textContent = "";
    present(Card.draw(night).toDataURL("image/png"), 1200, 675, "One night of farming", "To save or copy it, right-click it or hold your finger on it.");
  });
  let shooting = false;
  $("shoot").addEventListener("click", async () => {
    if (shooting) return;
    shooting = true;
    const button = $("shoot"), words = button.textContent, of = night, seconds = Math.min(14, 5 + of.battles.length * 0.11), film = Card.film(of, seconds), { width, height } = film, count = Math.round(seconds * 10) + 1;
    const tell = part => { button.textContent = `Making the film: ${Math.round(part * 100)}%`; return of === night; };
    button.style.minWidth = `${button.offsetWidth}px`;
    tell(0);
    const gif = await Gif.write({ width, height, count, delay: 10, hold: 400, tell, draw: k => film.data(film.from + (film.to - film.from) * k / (count - 1)) });
    button.textContent = words;
    button.style.minWidth = "";
    shooting = false;
    if (!gif) return;                                  // another night was chosen meanwhile
    const reader = new FileReader();
    reader.onload = () => {
      $("copied").textContent = `The film is ready: ${Math.round(seconds)} seconds, ${(gif.size / 1e6).toFixed(1)} MB.`;
      present(reader.result, width, height, "A short film of one night of farming", "To save it, right-click it and choose “Save image as”, or hold your finger on it.");
    };
    reader.readAsDataURL(gif);
  });

  $("words").addEventListener("click", async () => {
    const f = Nights.facts(night), text = `${Nights.day(night.zero)}, ${clock(night.zero + night.battles[0][0])} to ${clock(night.zero + night.end)}: ${amount(f.gold)} gold and ${amount(f.elixir)} elixir from ${fmt(f.attacks)} attack${f.attacks === 1 ? "" : "s"}${f.walls ? `, ${fmt(f.walls)} wall${f.walls === 1 ? "" : "s"} upgraded` : ""}. ${amount(f.rate)} an hour.`;
    try { await navigator.clipboard.writeText(text); $("copied").textContent = `Copied: ${text}`; }
    catch { $("copied").textContent = text; }
  });

  /* How much a base must have: the limits can be moved in the picture and with the sliders. */
  const form = $("limits").elements, limits = { gold: 0, elixir: 0, rule: "either" };
  let model = null, place = null, moving = 0;
  const weigh = () => {
    const { gold, elixir, rule } = limits, r = model.of(limits), best = model.best(rule), all = night.seen.length, minutes = Math.round(r.fight * 60);
    for (const name of ["gold", "elixir"]) {
      form[name].value = limits[name];
      form[name].style.setProperty("--at", `${100 * limits[name] / model.top}%`);
      form[name].setAttribute("aria-valuetext", fmt(limits[name]));
      $(`least-${name}`).textContent = fmt(limits[name]);
    }
    form.rule.value = rule;
    place?.(limits);
    $("brings").textContent = r.attacks ? amount(r.rate) : "0";
    $("share-taken").textContent = `${fmt(r.attacks)} of ${fmt(all)}`;
    $("brings-each").textContent = r.attacks ? amount(r.each, 2) : "0";
    $("hour").firstElementChild.style.width = `${100 * r.fight}%`;
    $("hour-text").textContent = `In each hour, ${minutes} minutes go to attacks and ${60 - minutes} to searching.`;
    const behind = 1 - r.rate / best.rate, few = r.attacks < Math.max(5, all * 0.04);
    $("verdict").textContent = `${few ? "Almost no base has that much, so the bot would search nearly all the time." : behind < 0.03 ? "These are good limits for the bases of that night." : r.attacks > best.attacks ? "Higher limits would bring more, because the bot also attacks bases with little loot." : "Lower limits would bring more, because the bot searches for too long."} With ${rule === "both" ? "both needed" : "either one enough"}, the best is about ${amount(best.at, 2)} each. ${best.to - best.from > 2 * Limits.STEP ? `Anything from ${amount(best.from, 2)} to ${amount(best.to, 2)} comes close.` : ""}`;
  };
  const glide = to => {                                // moves the limits there, so that the eye can follow
    const from = { ...limits }, began = performance.now(), round = n => Math.round(n / Limits.STEP) * Limits.STEP;
    limits.rule = to.rule;
    const step = now => {
      const k = calm.matches ? 1 : Math.min(1, (now - began) / 500), ease = 1 - (1 - k) ** 3;
      for (const name of ["gold", "elixir"]) limits[name] = round(from[name] + (to[name] - from[name]) * ease);
      weigh();
      if (k < 1) moving = requestAnimationFrame(step);
    };
    cancelAnimationFrame(moving);
    step(began);
  };
  const map = () => {
    if (!model) return;
    place = Limits.draw($("map"), night, model, {
      say: d => { $("map-readout").textContent = d ? `${fmt(d.b[0])} gold and ${fmt(d.b[1])} elixir` : "Point at a dot or tap it to see what the base had."; },
      move: (gold, elixir) => { cancelAnimationFrame(moving); Object.assign(limits, { gold, elixir }); weigh(); },
    });
    place?.(limits);
  };
  const judge = () => {                                // a new night: its bases, and the limits that the bot had
    model = Limits.model(night);
    $("picky").hidden = !model;
    if (!model) return;
    Object.assign(limits, model.began);
    form.gold.max = form.elixir.max = model.top;
    $("picky-text").textContent = `Each dot is one of the ${fmt(night.seen.length)} bases that the bot ${model.skipped ? "looked at" : "attacked"} that night. ${model.skipped ? `The dark part is what it skipped with ${night === OURS ? "the limits it had" : "your limits"}. ` : "attacks.csv does not have the bases that it skipped, log.txt does. "}Move the yellow corner or the sliders to see what other limits would bring.`;
    $("picky-note").textContent = `This is an estimate from that night: an attack takes ${Math.round(model.attack)} seconds with loading and everything between attacks, a skipped base ${Math.round(model.skip)}. An attack brings ${Math.round(model.share * 100)}% of what the base has, plus a bonus of ${fmt(Math.round(model.bonus / 1e4) * 1e4)}.`;
    map();
    weigh();
  };
  $("limits").addEventListener("input", () => { cancelAnimationFrame(moving); Object.assign(limits, { gold: +form.gold.value, elixir: +form.elixir.value, rule: form.rule.value }); weigh(); });
  $("limits").addEventListener("submit", e => e.preventDefault());
  $("best").addEventListener("click", () => { const { at } = model.best(limits.rule); glide({ gold: at, elixir: at, rule: limits.rule }); });
  $("take").addEventListener("click", () => put({ min_gold: limits.gold, min_elixir: limits.elixir, loot_rule: limits.rule }, `The bot now attacks a base when it has at least ${fmt(limits.gold)} gold ${limits.rule === "both" ? "and" : "or"} ${fmt(limits.elixir)} elixir.`));

  /* The visitor's own log. It is read here and goes nowhere. */
  const file = $("file"), which = $("which");
  const back = () => { night = OURS; mine = []; file.value = ""; $("own-text").textContent = ""; tell(); };
  const read = async f => {
    if (!f) return;
    const nights = f.size < 60e6 ? Nights.read(await f.text()) : [];
    if (!nights.length) { $("own-text").textContent = `I found no battle in ${f.name}. Choose log.txt or attacks.csv from the log folder of the app.`; return; }
    mine = nights;
    which.replaceChildren(...mine.map((n, k) => make("option", { value: k, textContent: Nights.name(n) })));
    const older = (a, b) => { const [x, y] = [a, b].map(v => v.split(".").map(Number)), k = [0, 1, 2].find(k => (x[k] || 0) !== (y[k] || 0)); return k !== undefined && (x[k] || 0) < (y[k] || 0); }, had = mine[0].version, now = CHANGES[0][0];
    $("own-text").textContent = `Read ${f.name}: ${mine.length === 1 ? "one night" : `${mine.length} nights`}. The numbers above are yours now.${had && older(had, now) ? ` Your app is version ${had}, the newest is ${now}.` : ""}`;
    night = mine[0];
    tell();
    $("night").scrollIntoView({ behavior: calm.matches ? "auto" : "smooth" });
  };
  $("choose").addEventListener("click", () => file.click());
  file.addEventListener("change", async () => { await read(file.files[0]); file.value = ""; });       // so that the same file can be chosen again when it has grown
  which.addEventListener("change", () => { night = mine[which.value]; tell(); });
  $("back").addEventListener("click", back);
  for (const [type, on] of [["dragenter", true], ["dragover", true], ["dragleave", false], ["drop", false]]) addEventListener(type, e => {      // anywhere on the page
    if (![...(e.dataTransfer?.types || [])].includes("Files")) return;
    e.preventDefault();
    $("own").classList.toggle("over", on);
    if (type === "drop") read(e.dataTransfer.files[0]);
  });

  /* How long it takes: with the rate of that night, or another one. */
  const asks = $("reckon").elements;
  const moon = part => {
    const r = 11, bulge = r * Math.abs(1 - 2 * part), el = svg("svg", { viewBox: "0 0 26 26" });
    svg("circle", { cx: 13, cy: 13, r, fill: "#43337a" }, el);
    svg("path", { d: part >= 1 ? `M13 2a11 11 0 1 1 0 22a11 11 0 1 1 0-22z` : `M13 2A${r} ${r} 0 0 1 13 24A${bulge} ${r} 0 0 ${part < 0.5 ? 0 : 1} 13 2z`, fill: "#e6dbff" }, el);
    return el;
  };
  /* What people type: 2480, 2,480, 2.48 billion, 2.48b, 2,480,000,000 or 3,2. Loot is counted in millions; from "plain" on, a number without a word is meant as it stands. */
  const amountOf = (text, plain = Infinity) => {
    const m = /^([\d.,\s]*\d)\s*(k|thousand|m|mil|millions?|b|bn|billions?)?\.?$/i.exec(text.trim());
    if (!m) return NaN;
    let digits = m[1].replace(/\s/g, "");
    digits = /^\d{1,3}(,\d{3})+(\.\d+)?$/.test(digits) ? digits.replace(/,/g, "") : /^\d{1,3}(\.\d{3}){2,}$/.test(digits) ? digits.replace(/\./g, "") : digits.replace(",", ".");
    const n = Number(digits), word = (m[2] || "").toLowerCase()[0];
    return word ? n * { k: 1e-3, t: 1e-3, m: 1, b: 1e3 }[word] : n >= plain ? n / 1e6 : n;
  };
  const hoursOf = text => { const m = /^(\d{1,2}):([0-5]\d)$/.exec(text.trim()); return m ? +m[1] + m[2] / 60 : amountOf(text.replace(/\s*h(ours?)?\s*$/i, "")); };
  const reckon = () => {
    const walls = asks.by.value === "walls";
    for (const label of $("asks").children) if (label.dataset.by) label.hidden = label.dataset.by !== asks.by.value;
    $("asks").classList.toggle("four", walls);
    const need = walls ? amountOf(asks.walls.value) * amountOf(asks.price.value, 1e3) : amountOf(asks.need.value, 1e5), hours = hoursOf(asks.hours.value), rate = amountOf(asks.rate.value, 1e5);
    if (!(need > 0 && hours > 0 && hours <= 24 && rate > 0)) { $("reckoned").textContent = hours > 24 ? "A day has 24 hours." : "Put a number in each field."; $("moons").replaceChildren(); return; }
    const total = need / rate, nights = total / hours, full = Math.ceil(nights - 1e-9), minutes = Math.round(total * 60), h = Math.floor(minutes / 60), m = minutes % 60, one = (n, word) => `${fmt(n)} ${word}${n === 1 ? "" : "s"}`;
    const { attacks, length } = Nights.facts(night), per = attacks / length * 3600, done = new Date();
    done.setDate(done.getDate() + full);
    $("reckoned").replaceChildren(make("strong", { textContent: one(full, "night") }), `${amount(need * 1e6)} in loot: `, `${h ? one(h, "hour") : ""}${h && m && h < 100 ? " and " : ""}${m && h < 100 ? one(m, "minute") : ""} of farming, about ${one(Math.max(1, Math.round(total * per)), "attack")}.`, full > 1 ? ` Each night brings ${walls ? one(Math.floor(hours * rate / amountOf(asks.price.value, 1e3)), "wall") : amount(hours * rate * 1e6)}.` : "", full < 5000 ? ` Start tonight, and it is done on ${done.toLocaleDateString("en-US", { month: "long", day: "numeric", ...(done.getFullYear() === new Date().getFullYear() ? {} : { year: "numeric" }) })}.` : "");
    $("moons").replaceChildren(...Array.from({ length: Math.min(full, 44) }, (_, k) => moon(Math.min(1, nights - k))), ...(full > 44 ? [make("span", { textContent: `and ${fmt(full - 44)} more` })] : []));
  };
  $("reckon").addEventListener("input", e => { if (e.target === asks.rate) asks.rate.dataset.own = "yes"; reckon(); });
  $("reckon").addEventListener("submit", e => e.preventDefault());
  const ASKED = ["by", "need", "walls", "price", "hours", "rate"];

  /* The way from one step of an attack to the next, where they stand beside each other. */
  const trail = () => {
    const root = $("trail"), home = root.getBoundingClientRect(), at = [...document.querySelectorAll("#path canvas")].map(c => { const r = c.getBoundingClientRect(); return (x, y) => [r.left - home.left + r.width * x, r.top - home.top + r.height * y]; });
    root.replaceChildren();
    if (innerWidth <= 560) return;
    const line = (a, b, c, d) => svg("path", { d: `M${a}C${b} ${c} ${d}` }, root), edge = (home.width + 24) / 2;
    for (const k of [0, 2]) line(at[k](0.97, 0.66), at[k](1.03, 0.8), at[k + 1](0, 0.36), at[k + 1](0.09, 0.44));
    line(at[1](0.13, 0.62), [edge - 66, at[1](0, 0.72)[1]], [edge - 6, at[2](0, 0.12)[1]], at[2](0.93, 0.47));
    line(at[3](0.13, 0.62), [edge - 74, at[3](0, 0.74)[1]], [edge - 8, at[4](0, -0.12)[1]], at[4](0.83, 0.3));
  };

  /* --- pictures and motion ------------------------------------------------------------------------------------------ */
  const room = new Room.Scene($("room")), scenes = [...document.querySelectorAll("canvas[data-scene]")], seenNow = new Set();
  $("room").addEventListener("pointermove", e => { $("room").style.cursor = room.under(e.offsetX, e.offsetY) ? "pointer" : ""; });
  $("room").addEventListener("click", e => {
    const what = room.under(e.offsetX, e.offsetY), paint = () => room.draw(time, player.game.canvas, wall());
    if (what === "monitor") $("try").scrollIntoView({ behavior: calm.matches ? "auto" : "smooth" });
    if (what !== "cat") return;
    room.wake();
    if (calm.matches) { setTimeout(paint, 400); setTimeout(paint, 4400); }
  });
  const size = canvas => {
    const ratio = Math.min(devicePixelRatio || 1, 2), w = Math.round(canvas.clientWidth * ratio), h = Math.round(canvas.clientHeight * ratio);
    if (w && h && (canvas.width !== w || canvas.height !== h)) { canvas.width = w; canvas.height = h; return true; }
    return false;
  };
  const scene = (canvas, t) => { const c = canvas.getContext("2d"); size(canvas); c.setTransform(1, 0, 0, 1, 0, 0); c.clearRect(0, 0, canvas.width, canvas.height); Scenes.DRAW[canvas.dataset.scene](c, canvas.width, canvas.height, t); };
  const strip = () => { const canvas = $("strip"); size(canvas); const c = canvas.getContext("2d"); c.clearRect(0, 0, canvas.width, canvas.height); Scenes.strip(c, canvas.width, canvas.height); };
  const watch = new IntersectionObserver(entries => entries.forEach(e => e.isIntersecting ? seenNow.add(e.target) : seenNow.delete(e.target)), { rootMargin: "80px" });
  [$("app"), $("room"), film.canvas, ...scenes].forEach(c => watch.observe(c));
  new IntersectionObserver(([e], me) => { if (e.isIntersecting) { soonest = true; reel(shown); me.disconnect(); } }, { rootMargin: "100% 0px" }).observe(film.canvas);

  let time = 1.3, before = 0, count = 0, effort = 0, rest = 2;
  const wall = () => { const t = Math.floor(player.clock / 60) % 1440, h = Math.floor(t / 60) % 12 || 12; return `${h}:${String(t % 60).padStart(2, "0")}`; };
  /* Every picture once. Each in a moment of its own, so that a slow phone can react in between. */
  const still = () => {
    scenes.filter(c => c.clientWidth).forEach((c, k) => setTimeout(() => { if (calm.matches || !seenNow.has(c)) scene(c, 0.7); }, 30 * k));
    setTimeout(strip);
    Copy.fit(); room.draw(time, player.game.canvas, wall());
    for (const paint of [trail, nights, chart, () => reel(shown), map, Copy.refresh]) setTimeout(paint);
  };
  const frame = now => {
    const dt = Math.min(0.05, (now - before) / 1000 || 0);
    before = now;
    count++;
    const game = seenNow.has($("app")), hero = seenNow.has($("room")), turn = hero && count % rest === 0, began = performance.now();
    if ((game || hero) && (!calm.matches || touched)) Copy.step(dt);
    if (game) Copy.draw();
    if (turn && !(game && player.game.canvas.isConnected)) player.game.draw();
    if (!calm.matches) {
      time += dt;
      if (turn) room.draw(time, player.game.canvas, wall());
      if (count % 2) for (const c of scenes) if (seenNow.has(c)) scene(c, time);
    }
    if (playing) reel(shown + dt * film.speed);
    if (turn) { effort += (performance.now() - began - effort) * 0.2; rest = effort > 16 ? 5 : effort > 9 ? 3 : 2; }       // a slow device draws the room less often
    if (game && count % 12 === 0) Copy.refresh();
    requestAnimationFrame(frame);
  };
  let touched = false;
  $("app").addEventListener("click", () => { touched = true; }, { once: true });
  if (calm.matches) why("Your device asks for less motion, so the app stands still until you press something in it.");

  /* The help, and the source code. */
  if (SOURCE) for (const at of document.querySelectorAll("[data-source]")) { at.hidden = false; Object.assign(at.matches("a") ? at : at.querySelector("a"), { href: SOURCE, target: "_blank", rel: "noopener" }); }
  $("discord").append(DISCORD ? make("a", { className: "button", href: DISCORD, textContent: "Open Discord" }) : make("p", { className: "soon", textContent: "The server opens soon" }));
  $("five").addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(FIVE); $("five-copied").textContent = "Copied. Paste them into your ticket and fill them in."; }
    catch { $("five-copied").textContent = FIVE; }
  });

  /* The menu of the page: a list behind a button on a phone, and it shows which part is being read. */
  const menu = $("menu"), unfold = on => { menu.setAttribute("aria-expanded", on); $("pages").classList.toggle("open", on); if (on) mark(); };
  menu.addEventListener("click", () => unfold(menu.getAttribute("aria-expanded") !== "true"));
  $("pages").addEventListener("click", () => unfold(false));
  addEventListener("keydown", e => { if (e.key === "Escape" && menu.getAttribute("aria-expanded") === "true") { unfold(false); menu.focus(); } });
  addEventListener("pointerdown", e => { if (!e.target.closest(".top")) unfold(false); });
  const parts = [...$("pages").children].map(a => [a, $(a.hash.slice(1))]);
  const mark = () => {
    const line = innerHeight * 0.4, here = document.elementsFromPoint(innerWidth / 2, line).map(el => el.closest("main > section")).find(Boolean);
    for (const [a, part] of parts) if (part === here) a.setAttribute("aria-current", "true"); else a.removeAttribute("aria-current");
  };
  let soon = 0;
  addEventListener("scroll", () => { soon ||= setTimeout(() => { soon = 0; mark(); }, 120); }, { passive: true });
  addEventListener("scrollend", mark);

  /* Begin in the middle of the third battle, so that there is something to see at once. */
  for (const a of Copy.accounts) a.start();
  const ahead = new Promise(done => {
    const all = Copy.accounts.map(a => a.player), late = p => p.clock >= player.clock && p.game.screen !== "loading";
    const go = () => {
      if (!player.skip(p => p.game.screen === "battle" && p.bot.attacks >= 2 && p.game.percent > 16, 400, 8)) return setTimeout(go);
      for (const p of all.slice(1)) if (!p.skip(late, 400, 8)) return setTimeout(go);
      done();
    };
    go();
  });
  let begun = false;
  const begin = () => { begun = true; ahead.then(() => { for (const a of Copy.accounts) a.player.game.dirty = true; Copy.build(); still(); }); };
  document.fonts?.ready.then(begin);                   // the pictures have words in them, so they wait for the typefaces, but not for long
  setTimeout(() => { if (!begun) begin(); }, 250);
  let late, broad = document.body.clientWidth;
  new ResizeObserver(() => { if (document.body.clientWidth === broad) return; broad = document.body.clientWidth; clearTimeout(late); late = setTimeout(still, 120); }).observe(document.body);
  /* A new version of the page must not lose what somebody typed or set. */
  const keep = () => ({ accounts: Copy.accounts.map(a => a.cfg), reads: $("reads").checked, open: typeof Copy.page() === "string" ? Copy.page() : [Copy.page().number, Copy.tab()], find: $("find").value, limits: { ...limits }, reckon: Object.fromEntries(ASKED.map(n => [n, n === "rate" && !asks.rate.dataset.own ? null : asks[n].value])) });
  const restore = kept => {
    const same = (from, to) => Object.fromEntries(Object.entries(from || {}).filter(([k, v]) => typeof v === typeof to[k]));
    const cfgs = Array.isArray(kept?.accounts) ? kept.accounts : [];
    while (Copy.accounts.length < Math.min(Copy.MOST, cfgs.length)) Copy.add();
    cfgs.slice(0, Copy.accounts.length).forEach((cfg, k) => Object.assign(Copy.accounts[k].cfg, same(cfg, Copy.STANDARD)));
    $("another").disabled = Copy.accounts.length === Copy.MOST;
    const [n, tab] = Array.isArray(kept?.open) ? kept.open : [];
    if (Copy.accounts[n - 1]) Copy.open(Copy.accounts[n - 1], tab); else Copy.open(Copy.PAGES.includes(kept?.open) ? kept.open : "Control");
    if (kept?.reads) $("reads").click();
    for (const [n, v] of Object.entries(kept?.reckon || {})) if (ASKED.includes(n) && typeof v === "string") { asks[n].value = v; if (n === "rate") asks.rate.dataset.own = "yes"; }
    if (kept?.limits && model) Object.assign(limits, same(kept.limits, limits));
    if (typeof kept?.find === "string") $("find").value = kept.find;
    reckon();
    if (model) weigh();
    find();
  };
  const hot = window.claude?.hot;
  hot?.snapshot?.(keep);
  tell();
  if (hot?.ready) hot.ready(restore); else restore(hot?.data);
  requestAnimationFrame(frame);
}
