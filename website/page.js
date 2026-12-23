{
  /* The address of the setup file. While it is empty, the button says that the link is not there yet. */
  const DOWNLOAD = "";
  /* The invitation to the Discord server. While it is empty, the page says that the server opens soon. */
  const DISCORD = "";
  /* The public place of the source code. While it is empty, the page does not call the app open source. */
  const SOURCE = "https://github.com/Eric1773/night-raider";
  /* The setup file itself: its name and its SHA-256, so that visitors can check what they got. */
  const SETUP = "NightRaider-1.12.1-Web-Setup.exe", SHA256 = "4D63A47DF9D27305C8DBFB1291B298DD2BB0E756319DC7FD5813F2365749B93E";

  const $ = id => document.getElementById(id), fmt = Demo.fmt;
  const make = (tag, props = {}, ...children) => {
    const el = Object.assign(document.createElement(tag), props);
    el.append(...children.filter(c => c !== undefined && c !== null));
    return el;
  };
  const calm = matchMedia("(prefers-reduced-motion: reduce)");

  /* --- the words that repeat ---------------------------------------------------------------------------------------- */
  const STEPS = [
    ["find", "It looks for a base with enough loot", "The app reads how much gold and elixir the game shows for a base. If that is less than you asked for, it presses Next. It searches with the normal attack button only, never for a ranked battle.", "Two bases: one with little loot next to the button Next, one with a lot of loot next to the button Attack"],
    ["drop", "It drops the army on the side with the loot", "Elixir storages glow pink, so the app can find them in the picture. It picks a side close to them and sends in everything that is loaded: troops, siege machine and heroes.", "Dragons, balloons and a hero lined up along the side of a base that is closest to its elixir storages"],
    ["spells", "It casts spells where the troops fight", "Health bars show where your army is being hit. The spells go there in three waves, and the heroes use their abilities.", "Dragons with health bars fight inside glowing rings"],
    ["leave", "It leaves when the loot dries up", "The app knows how much loot your attacks bring per second. When a battle falls below that, it ends the battle and looks for the next base.", "A base in ruins, dragons that fly away, and a small chart of loot per second that falls below a dashed line"],
    ["home", "It puts the loot into the village", "Back home it empties the mines, collectors and drills, and starts the upgrades that it can pay for: heroes, laboratory, buildings and walls, in the order you choose. Then it starts again.", "A village where coins rise from the mines and a wall changes its colour piece by piece"],
  ];
  const CARES = [
    ["guard", "In the attack", "A small base with a storage of each kind and its loot as two numbers", ["Uses the army that is loaded in the game, with heroes, siege machine and spells", "Takes gold or elixir when the game offers a reward in the middle of a battle", "Opens the star bonus", "Counts what each attack brought, the bonus included"]],
    ["village", "In the village", "Mines with rising coins and a wall that is partly upgraded", ["Empties mines, collectors and drills between two attacks", "Upgrades heroes, laboratory, buildings and walls in your order, and leaves as many builders free as you want", "Always keeps as much in the storages as you want", "Never spends gems and presses nothing in a message about money"]],
    ["through", "Through the night", "A phone shows the village while the monitor counts down the seconds", ["Loads the game again when the connection is lost", "Waits for forced breaks and maintenance to end", "Gives way when you open the game on your phone, and goes on later if you want that", "Tries again after a problem and keeps the PC awake while it farms"]],
    ["hands", "In your hands", "A large F8 key", ["F8 stops it from anywhere, your mouse stays free", "Stops after a number of attacks, after a time or at full storages", "Sends reports to your phone through your own Discord server, if you want them", "Shows what every hour, day and run brought, and all of it together since the first one"]],
  ];
  const OPTIONS = [
    ["Which bases", [
      ["Gold, at least", "400,000", "What a base must have for an attack."],
      ["Elixir, at least", "400,000", "The same for elixir."],
      ["Either one, or both", "Either one", "Whether one of the two amounts is enough."],
      ["Stop after skipping this many bases in a row", "60", "So that it does not search all night when your amounts are too high."],
    ]],
    ["Attacking", [
      ["Drop troops on", "The side with the loot", "You can also choose any side, which is picked by chance, or all four sides."],
      ["Cast spells where the troops fight", "On", "Off means that the spells stay unused."],
      ["End a battle when a new one brings more loot", "On", "It compares the battle with what your attacks brought per second so far."],
      ["Use hero abilities after", "12 s", "Counted from the moment the heroes land."],
      ["End when nothing is destroyed for", "25 s", "For an army that is stuck or gone."],
    ]],
    ["Between attacks", [
      ["Empty the mines, collectors and drills", "On", "One tap for each kind of loot that is ready."],
      ["What the loot goes into", "Walls", "Heroes, laboratory, buildings, walls and pets, in any order, and hero equipment with ores. Only walls are switched on at first."],
      ["Builders always free", "1", "Heroes and buildings never take these. Walls need one, but only for a moment."],
      ["Heroes at a time, at most", "2", "A hero does not fight while it is being upgraded."],
      ["Heroes, laboratory, buildings and pets leave at least", "0", "An amount of gold and elixir, and one of dark elixir."],
      ["Pay for walls with", "Either one", "Gold, elixir, or whichever is enough."],
      ["Walls leave at least this much gold and elixir", "100,000", "It is there for the other upgrades."],
    ]],
    ["Starting, stopping and going on", [
      ["Start and stop by itself every day at", "Off", "Two times of day, for all windows of the game. The app and the game must be open then, and the app keeps the PC awake."],
      ["Stop after attacks", "20", "0 means no limit."],
      ["Stop after a time", "60 min", "0 means no limit. A battle that has begun is finished first."],
      ["Stop when both storages reach", "Off", "An amount of gold and one of elixir."],
      ["When you open the game on another device, go on after", "Never", "Or after as many minutes as you set."],
      ["When something goes wrong, try again after 3 minutes", "On", "Up to five times without a battle in between, then it stops."],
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
    ["Does it play ranked battles, clan wars or the Builder Base?", "No. It plays normal battles from the main village and nothing else."],
    ["Can it start and stop by itself?", "Yes, every day at the times that you choose on the Farm page, in all windows of the game. Before it stops, it finishes the battle that is on. Leave the app and the game open. The app keeps the PC from going to sleep until then, and it tells you on Discord if it could not start, provided that you set up the reports."],
    ["Do I lose trophies, my league or my shield?", "No. Supercell writes about normal battles that nobody can lose trophies in them, that there is no limit to them, and that attacking does not shorten a shield. Trophies and leagues belong to the ranked battles, which the app leaves alone.", "https://supercell.com/en/games/clashofclans/blog/release-notes/get-ready-for-ranked-update", "Supercell’s notes"],
    ["Does it start upgrades?", "Yes, if you want that. Between two attacks it puts the loot into heroes, laboratory, buildings, walls and pets, in the order that you choose on the Upgrades page, and ores into the equipment that your heroes wear. One builder always stays free, or as many as you set. It never touches the Town Hall and never spends gems. A hero does not fight while it is being upgraded, so it starts two of them at a time at most. Troops cost nothing in the game, and it uses the army that you have loaded."],
    ["Does it run in BlueStacks, on a Mac or on a phone?", "No. It is made for the window of Google Play Games on a Windows PC, with the game set to English."],
    ["Can it farm with several accounts?", "Yes, at the same time. Google Play Games can open the game in up to four windows, each with another Google account. Every window gets a tab in the app with its own settings, start, stop and numbers. The app never switches the account in a window. When you do, it goes on there with the settings that you made for that account, and on one that is new to it, it spends no loot until you have pressed Start again.| Each account that a bot plays can be banned."],
    ["What if the game gets an update?", "The app reads the words on the screen, so it does not mind new pictures. If a button gets a new name, the app may no longer know that screen. Then it tries again a few times, stops, and keeps a picture of the screen, and it needs a new version."],
    ["How large must the game window be?", "Large enough that you can read the loot of a base in it. The app skips bases whose loot it cannot read. After five of them in a row it attacks anyway and tells you that a larger window can help."],
    ["What does it store, and does it send anything?", "It keeps your settings, the names and levels of your accounts, a log, a table of your attacks and a few pictures of the game in the folder %APPDATA%\\NightRaider on your PC. It sends nothing anywhere, unless you want reports. For them you make a webhook in your own Discord server and paste its address into the app. Then the app writes the numbers of the run into that channel, and what happened last. There are no pictures and no names from the game in it."],
    ["How do I update it?", "Close the app and run the new setup file. It downloads only what changed, and your settings stay as they are."],
    ["How do I remove it?", "Uninstall Night Raider in the Windows settings under Apps. If you also want the log and your settings gone, delete the folder %APPDATA%\\NightRaider."],
  ];
  const FIVE = ["Version of Night Raider: ", "What I wanted to do: ", "What the app said last: ", "Size and shape of the game window: ", "Since when it happens: "].join("\n");
  const CHANGES = [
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
  const cfg = { min_gold: 400_000, min_elixir: 400_000, loot_rule: "either", max_skips: 60, deploy: "loot_side", spells: true, hero_ability_seconds: 12,
    end_when_idle_seconds: 25, end_early: true, collect: true, walls: true, walls_with: "either", walls_keep: 100_000, max_attacks: 20, max_minutes: 60,
    resume_minutes: 0, keep_trying: true, stop_at_gold: 0, stop_at_elixir: 0, heroes: false, lab: false, buildings: false, pets: false, equipment: false,
    builders_free: 1, heroes_at_once: 2, upgrades_keep: 0, dark_keep: 0 };

  const shows = [], apply = change => { Object.assign(cfg, change); shows.forEach(show => show()); };
  const field = (name, label, step, high, { zero = "", suffix = "", low = 0 } = {}) => {
    const input = make("input", { type: "text", inputMode: "numeric", autocomplete: "off", spellcheck: false });
    input.name = name;
    const show = () => { input.value = cfg[name] === 0 && zero ? zero : fmt(cfg[name]) + suffix; };
    const take = text => { const n = parseFloat(text.replace(/[^\d.]/g, "")); return Math.min(high, Math.max(low, Number.isFinite(n) ? Math.round(n) : cfg[name])); };
    input.addEventListener("focus", () => { input.value = String(cfg[name]); input.select(); });
    input.addEventListener("blur", () => { cfg[name] = take(input.value); show(); });
    input.addEventListener("input", () => { if (/\d/.test(input.value)) cfg[name] = take(input.value); });
    input.addEventListener("keydown", e => {
      if (e.key === "Enter") { e.preventDefault(); input.blur(); }
      const by = { ArrowUp: step, ArrowDown: -step }[e.key];
      if (by) { e.preventDefault(); cfg[name] = Math.min(high, Math.max(low, take(input.value) + by)); input.value = String(cfg[name]); }
    });
    show();
    shows.push(show);
    return make("label", { className: "field" }, make("span", { textContent: label }), input);
  };
  const segments = (name, title, options, hidden = false) => {
    const row = make("div", { className: "segments" }, ...options.map(([value, text]) => {
      const input = make("input", { type: "radio", name, value, checked: cfg[name] === value });
      input.addEventListener("change", () => { cfg[name] = value; });
      shows.push(() => { input.checked = cfg[name] === value; });
      return make("label", {}, input, make("span", { textContent: text }));
    }));
    row.setAttribute("role", "radiogroup");
    row.setAttribute("aria-label", title);
    return hidden ? row : make("div", { className: "field" }, make("span", { textContent: title }), row);
  };
  const tick = (name, text) => {
    const input = make("input", { type: "checkbox", checked: cfg[name], name });
    input.addEventListener("change", () => { cfg[name] = input.checked; });
    shows.push(() => { input.checked = cfg[name]; });
    return make("label", { className: "tick" }, input, make("span", { textContent: text }));
  };
  const title = text => make("h3", { textContent: text }), muted = text => make("p", { textContent: text });
  const panel = (...children) => make("div", { className: "panel" }, ...children), pair = (...children) => make("div", { className: "pair" }, ...children);

  const check = make("button", { type: "button", className: "app-button", textContent: "Check screen", title: "Look at the game once without clicking anything" });
  const finish = make("button", { type: "button", className: "app-button", textContent: "Stop after this battle", hidden: true }); finish.setAttribute("aria-pressed", "false");
  const go = make("button", { type: "button", className: "go", textContent: "Start farming" });
  $("side").append(title("Attack a base when it has"), field("min_gold", "Gold, at least", 50_000, 20_000_000), field("min_elixir", "Elixir, at least", 50_000, 20_000_000),
    segments("loot_rule", "How many of the two", [["either", "Either one"], ["both", "Both"]], true), make("hr"), title("Stop after"),
    field("max_attacks", "Attacks", 5, 10_000, { zero: "No limit" }), field("max_minutes", "Time", 15, 10_000, { zero: "No limit", suffix: " min" }),
    make("div", { className: "push" }), check, finish, go, make("p", { className: "hint", textContent: "F8 stops the bot from anywhere" }));
  $("side").addEventListener("submit", e => e.preventDefault());

  const folder = make("button", { type: "button", className: "app-button folder", textContent: "Open log folder" });
  folder.addEventListener("click", () => {
    why("In the real app this opens the folder with log.txt and attacks.csv. Further down on this page you can open such a log.");
    $("why").scrollIntoView({ block: "nearest", behavior: calm.matches ? "auto" : "smooth" });
  });
  /* What the loot goes into, in the order that the player chooses. The made-up village has only walls to upgrade. */
  const KINDS = { heroes: ["Heroes", "A hero does not fight while it is being upgraded."], lab: ["Laboratory", "Troops, spells and siege machines."],
    buildings: ["Buildings", "Traps too, but never the Town Hall."], walls: ["Walls", "The cheapest first, several at once."], pets: ["Pets", "The Pet House needs dark elixir, like most heroes."] };
  const order = make("ol", { className: "order" }), ends = () => [...order.children].forEach((row, k, all) => {
    row.querySelector(".up").disabled = !k; row.querySelector(".down").disabled = k === all.length - 1;
  });
  for (const [name, [text, about]] of Object.entries(KINDS)) {
    const arrow = (way, words) => {
      const button = make("button", { type: "button", className: `app-button ${way}`, ariaLabel: `${text}: one ${words}`, textContent: way === "up" ? "↑" : "↓" });
      button.addEventListener("click", () => {
        const row = button.closest("li");
        if (way === "up") row.previousElementSibling.before(row); else row.nextElementSibling.after(row);
        ends();
        (button.disabled ? row.querySelector(way === "up" ? ".down" : ".up") : button).focus();
      });
      return button;
    };
    order.append(make("li", {}, make("div", {}, tick(name, text), make("small", { textContent: about })), arrow("up", "up"), arrow("down", "down")));
  }
  ends();
  $("page-upgrades").append(
    panel(title("What the loot goes into"), muted("Between two attacks, the bot goes down this list and starts what it can pay for. It never spends gems. In this copy there are only walls to upgrade."),
      order, make("hr"), tick("equipment", "Hero equipment, with ores"), muted("It needs no builder and no loot, so it has no place in the list.")),
    make("div", { className: "both" },
      panel(title("Builders and storages"), pair(field("builders_free", "Builders always free", 1, 6, { zero: "None" }), field("heroes_at_once", "Heroes at a time, at most", 1, 6, { zero: "No limit" })),
        muted("Heroes and buildings never take these builders. Walls need one, but only for a moment."), muted("Heroes, laboratory, buildings and pets leave at least"),
        pair(field("upgrades_keep", "Gold and elixir", 500_000, 100_000_000), field("dark_keep", "Dark elixir", 10_000, 1_000_000))),
      panel(title("Walls"), segments("walls_with", "Pay for them with", [["gold", "Gold"], ["elixir", "Elixir"], ["either", "Either one"]]),
        field("walls_keep", "Walls leave at least this much gold and elixir", 500_000, 100_000_000), muted("What they leave is there for the other upgrades."))));
  $("page-setup").append(
    make("p", { className: "muted whose", innerHTML: "These are the settings for <b>Raider</b>, level 120. Each of your accounts has its own, and they change when you open another one in the game." }),
    panel(title("Attacking"), muted("The bot uses the army that is loaded in the game."), segments("deploy", "Drop troops on", [["loot_side", "The side with the loot"], ["one_side", "Any side"], ["all_sides", "All sides"]]),
      tick("spells", "Cast spells where the troops fight"), tick("end_early", "End a battle when a new one brings more loot"),
      pair(field("hero_ability_seconds", "Use hero abilities after", 1, 120, { zero: "Never", suffix: " s" }), field("end_when_idle_seconds", "End when nothing is destroyed for", 5, 180, { zero: "Never", suffix: " s" }))),
    panel(title("Between attacks"), tick("collect", "Empty the mines, collectors and drills"),
      muted("What the loot goes into, and how much of it stays in your storages, is on the page Upgrades.")),
    panel(title("Stopping"), field("max_skips", "Stop after skipping this many bases in a row", 10, 1000, { low: 1 }), muted("Stop when both storages reach"),
      pair(field("stop_at_gold", "Gold", 500_000, 100_000_000, { zero: "Off" }), field("stop_at_elixir", "Elixir", 500_000, 100_000_000, { zero: "Off" })),
      field("resume_minutes", "When you open the game on another device, go on after", 5, 1440, { zero: "Never, just stop", suffix: " min" }), tick("keep_trying", "When something goes wrong, try again after 3 minutes")),
    panel(title("Good to know"), muted("Supercell can permanently ban accounts that use bots, and this one does not hide. Use an account you can afford to lose."),
      muted("The game must be in English. Its window can have any shape and be behind others. While it is minimized, the bot waits."),
      muted("The log folder has a table of all your attacks (attacks.csv), and a picture of the screen if the bot stops where it should not."), folder));

  /* The reports: what the app writes into a channel. Here it has the numbers of the run above, or made-up ones before it. */
  const report = make("div", { className: "report" }), news = { text: "Battle 33 over: 1,240,000 gold, 1,185,000 elixir, bonus included.", at: -120 };
  $("page-reports").append(
    panel(title("Reports in Discord"), muted("The bot can write into a channel of your own Discord server, so you see on your phone how it is doing."),
      make("ol", {}, ...["In Discord, open the settings of a channel: the gear beside its name.", "Choose “Integrations”, then “Webhooks”, then “New Webhook”.", "Press “Copy Webhook URL” and paste it into the app."].map(text => make("li", { textContent: text }))),
      muted("Whoever has this address can write into that channel. The app keeps it on your PC and gives it to nobody but Discord. Without an address, nothing is sent.")),
    panel(title("What you get"), muted("One message that keeps itself up to date while the bot farms:"), report,
      muted("And a new one, which your phone announces, when the bot has reached a limit, when a problem does not go away, or when the game window is minimized or closed.")));
  const some = (n, one, many) => `${fmt(n)} ${n === 1 ? one : many}`;
  const hour = s => { const h = Math.floor(s / 3600) % 24; return `${h % 12 || 12}:${String(Math.floor(s / 60) % 60).padStart(2, "0")} ${h < 12 ? "AM" : "PM"}`; };
  const write = () => {
    const bot = player.bot || { gold: 34_250_000, elixir: 35_810_000, attacks: 33, skipped: 45, walls: 6, seconds: 0 }, [gold, elixir] = player.bot ? player.game.stored : [17_600_000, 18_100_000];
    const ago = Math.floor((bot.seconds - news.at) / 60), line = (...parts) => make("p", {}, ...parts), much = n => make("b", { textContent: fmt(n) });
    report.classList.toggle("over", !!player.bot && !player.running);
    report.replaceChildren(make("strong", { textContent: player.bot && !player.running ? "Stopped" : "Farming" }), line(much(bot.gold), " gold"), line(much(bot.elixir), " elixir"),
      line([some(bot.attacks, "attack", "attacks"), some(bot.skipped, "base skipped", "bases skipped"), some(bot.walls, "wall upgraded", "walls upgraded")].join(", ")),
      ...(player.bot && bot.seconds < 600 ? [] : [line(`Loot an hour: ${Nights.amount((bot.gold + bot.elixir) / (player.bot ? bot.seconds : 4800) * 3600)}`)]),
      line(`In your storages: ${fmt(gold)} gold, ${fmt(elixir)} elixir`), make("p", { className: "news", textContent: `${ago < 1 ? "just now" : ago === 1 ? "a minute ago" : `${ago} minutes ago`}: ${news.text}` }),
      make("small", { textContent: `Night Raider ${Demo.VERSION}, started today at ${hour(player.began ?? 81_900)}` }));
  };

  /* The history: the run above, and before it the real night from further down on this page. Times count from the midnight before the run above. */
  const DAY = 86_400, TITLES = ["Started", "Farmed for", "Attacks", "Gold", "Elixir", "Walls", "Loot an hour", "Stopped because"];
  const lasted = s => `${Math.floor(s / 3600)}:${String(Math.floor(s / 60) % 60).padStart(2, "0")}:${String(Math.floor(s) % 60).padStart(2, "0")}`;
  const past = { period: "hours", key: "", now: { battles: [], walls: [] }, night: { start: 81_900 - DAY, end: 81_900 - DAY + NIGHT.end, reason: "Reached the time limit.",
    battles: NIGHT.battles.map(b => [81_900 - DAY + b[0] + b[1], b[4], b[5]]), walls: NIGHT.walls.map(([t]) => [81_900 - DAY + t, 1]) } };
  const date = t => new Date((NIGHT.zero - 81_900 + DAY + t) * 1000).toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" }), hourOf = t => { const h = Math.floor(t / 3600 + 24) % 24; return `${h % 12 || 12} ${h < 12 ? "AM" : "PM"}`; };
  const sums = (runs, a = -Infinity, b = Infinity) => {
    const s = { gold: 0, elixir: 0, attacks: 0, walls: 0, seconds: 0 };
    for (const r of runs) {
      for (const [t, g, e] of r.battles) if (t >= a && t < b) { s.gold += g; s.elixir += e; s.attacks++; }
      for (const [t, n] of r.walls) if (t >= a && t < b) s.walls += n;
      s.seconds += Math.max(0, Math.min(r.end, b) - Math.max(r.start, a));
    }
    return { ...s, rate: s.seconds ? (s.gold + s.elixir) / s.seconds * 3600 : 0 };
  };
  const pick = make("div", { className: "segments" }, ...[["hours", "24 hours"], ["week", "7 days"], ["all", "All"]].map(([value, text]) => {
    const input = make("input", { type: "radio", name: "period", value, checked: value === "hours" });
    input.addEventListener("change", () => { past.period = value; remember(); });
    return make("label", {}, input, make("span", { textContent: text }));
  }));
  pick.setAttribute("role", "radiogroup"); pick.setAttribute("aria-label", "Show");
  const made = make("dl", { className: "stats" }), bars = make("div", { className: "bars" }), about = make("p", { className: "about" }), rows = make("tbody");
  const chartTitle = make("h3"), legend = make("span", { className: "legend" }, ...["Gold", "Elixir"].map(name => make("span", {}, make("i", { className: name.toLowerCase() }), name)));
  const runsTable = make("div", { className: "runs", tabIndex: 0 }, make("table", {}, make("thead", {}, make("tr", {}, ...TITLES.map(text => make("th", { scope: "col", textContent: text })))), rows));
  runsTable.setAttribute("role", "region"); runsTable.setAttribute("aria-label", "All runs");
  $("page-history").append(pick, made, make("div", { className: "panel" }, make("div", { className: "head" }, chartTitle, legend), bars, about), make("div", { className: "panel" }, runsTable));
  const remember = () => {
    const bot = player.bot, now = player.clock, runs = [past.night], hours = past.period === "hours";
    if (bot) runs.push({ ...past.now, start: player.began, end: player.began + bot.seconds, reason: player.running ? "It is still farming." : bot.reason });
    const step = hours ? 3600 : DAY, last = Math.floor(now / step) * step, edges = Array.from({ length: hours ? 25 : 8 }, (_, k) => last + step * (k + 2 - (hours ? 25 : 8)));
    const slots = edges.slice(0, -1).map((a, k) => ({ a, b: edges[k + 1], ...sums(runs, a, edges[k + 1]) })), all = sums(runs, edges[0]);
    const amount = Nights.amount, most = Math.max(1e6, ...slots.map(s => s.gold + s.elixir)), grid = [1e6, 2e6, 5e6, 1e7, 2e7, 5e7, 1e8, 2e8, 5e8, 1e9].map(n => n / 5).find(n => most / n <= 5) ?? 1e9, top = Math.ceil(most / grid) * grid;
    made.replaceChildren(...[["Gold taken", fmt(all.gold), "g"], ["Elixir taken", fmt(all.elixir), "e"], ["Attacks", fmt(all.attacks), ""], ["Walls upgraded", fmt(all.walls), ""], ["Farmed for", lasted(all.seconds), ""], ["Loot an hour", amount(all.rate), ""]]
      .map(([name, value, className]) => make("div", {}, make("dt", { textContent: name }), make("dd", { textContent: value, className }))));
    chartTitle.textContent = `Loot of each ${hours ? "hour" : "day"}, in millions`;
    const says = s => `${hours ? `${hourOf(s.a)} to ${hourOf(s.b)}` : date(s.a)}: ${s.attacks ? `${some(s.attacks, "attack", "attacks")}, ${fmt(s.gold)} gold and ${fmt(s.elixir)} elixir` : "no attack"}`;
    const lines = Array.from({ length: Math.round(top / grid) + 1 }, (_, k) => { const line = make("i", { textContent: String(+(k * grid / 1e6).toFixed(1)) }); line.style.bottom = `${k * grid / top * 100}%`; return line; });
    bars.replaceChildren(make("div", { className: "grid" }, ...lines), ...slots.map((s, k) => {
      const part = (n, name) => { const el = make("b", { className: name }); el.style.height = `${n / top * 100}%`; return n ? el : null; };
      const bar = make("div", { className: "bar" }, part(s.elixir, "elixir"), part(s.gold, "gold"), make("small", { className: (hours ? k % 6 === 2 : k % 2) ? "roomy" : "", textContent: hours ? k % 3 === 2 ? hourOf(s.a) : "" : date(s.a) }));
      bar.addEventListener("pointerenter", () => { about.textContent = says(s); });
      return bar;
    }));
    bars.setAttribute("role", "img"); bars.setAttribute("aria-label", slots.filter(s => s.attacks).map(says).join(". "));
    if (!about.textContent || !bars.matches(":hover")) about.textContent = says(slots.reduce((a, s) => s.gold + s.elixir > a.gold + a.elixir ? s : a));
    rows.replaceChildren(...[...runs].reverse().filter(r => r.end >= edges[0]).map(r => { const s = sums([r]); return make("tr", {}, ...[`${date(r.start)}, ${hour(r.start + DAY)}`, lasted(s.seconds), fmt(s.attacks), fmt(s.gold), fmt(s.elixir), fmt(s.walls), amount(s.rate), r.reason].map(text => make("td", { textContent: text }))); }));
  };
  const history = () => {                              // only when a number has changed
    const bot = player.bot, key = [past.period, past.now.battles.length, past.now.walls.length, player.running, bot && player.began, Math.floor(player.clock / 60)].join();
    if (key !== past.key) { past.key = key; remember(); }
  };

  /* Lifetime: everything since the first run, which is the real night here. */
  const life = { key: "", since: make("p", { className: "about" }), ever: make("p", { className: "ever" }), share: make("div", { className: "share" }, make("i", { className: "gold" }), make("i", { className: "elixir" })), kinds: make("p", { className: "kinds" }), sums: make("dl", { className: "stats" }), curve: make("div", { className: "bars curve" }), records: make("dl", { className: "records" }), rows: make("tbody") };
  life.table = make("div", { className: "runs", tabIndex: 0 }, make("table", {}, make("thead", {}, make("tr", {}, ...["Account", "Attacks", "Gold", "Elixir", "Walls", "Farmed for", "Loot an hour", "Last open"].map(text => make("th", { scope: "col", textContent: text })))), life.rows));
  life.table.setAttribute("role", "region"); life.table.setAttribute("aria-label", "Your accounts");
  $("page-lifetime").append(make("div", { className: "total" }, make("div", {}, life.since, life.ever, life.share, life.kinds), life.sums),
    make("div", { className: "middle" }, make("div", { className: "panel" }, make("div", { className: "head" }, make("h3", { textContent: "All loot so far, in millions" }), legend.cloneNode(true)), life.curve), make("div", { className: "panel" }, make("h3", { textContent: "Records" }), life.records)), make("div", { className: "panel" }, life.table));
  const lifetime = () => {
    const bot = player.bot, now = player.clock, key = [past.now.battles.length, past.now.walls.length, bot && player.began, Math.floor(now / 60)].join();
    if (key === life.key) return;
    life.key = key;
    const runs = [past.night], amount = Nights.amount;
    if (bot) runs.push({ ...past.now, start: player.began, end: player.began + bot.seconds });
    const all = sums(runs), loot = all.gold + all.elixir, battles = runs.flatMap(r => r.battles), from = runs[0].start, to = Math.max(...runs.map(r => r.end));
    const most = (list, name) => { const by = new Map(); for (const [k, n] of list) by.set(k, (by.get(k) || 0) + n); return [...by].reduce((a, b) => b[1] > a[1] ? b : a, [0, 0]); };
    const day = t => Math.floor(t / DAY) * DAY, hours = t => Math.floor(t / 3600) * 3600, clocked = t => `${date(t)}, ${hour(t + DAY)}`;
    life.since.textContent = `Loot since ${date(from)}`; life.ever.textContent = fmt(loot);
    life.share.firstChild.style.width = `${all.gold / loot * 100}%`;
    life.kinds.replaceChildren(make("span", { className: "g", textContent: `${fmt(all.gold)} gold` }), make("span", { className: "e", textContent: `${fmt(all.elixir)} elixir` }));
    life.sums.replaceChildren(...[["Attacks", fmt(all.attacks)], ["Walls upgraded", fmt(all.walls)], ["Farmed for", lasted(all.seconds)], ["Loot an attack", amount(loot / all.attacks)], ["Loot an hour", amount(all.rate)], ["Bases skipped", fmt(NIGHT.skipped + (bot ? bot.skipped : 0))]].map(([name, value]) => make("div", {}, make("dt", { textContent: name }), make("dd", { textContent: value }))));
    const attack = most(battles.map(([t, g, e]) => [t, g + e])), best = most(battles.map(([t, g, e]) => [hours(t), g + e])), today = most(battles.map(([t, g, e]) => [day(t), g + e])), walls = most(runs.flatMap(r => r.walls).map(([t, n]) => [day(t), n])), longest = runs.reduce((a, r) => r.end - r.start > a.end - a.start ? r : a);
    life.records.replaceChildren(...[["Best attack", clocked(attack[0]), amount(attack[1])], ["Best hour", `${date(best[0])}, ${hourOf(best[0])} to ${hourOf(best[0] + 3600)}`, amount(best[1])], ["Best day", date(today[0]), amount(today[1])], ["Most walls in a day", date(walls[0]), fmt(walls[1])], ["Longest run", clocked(longest.start), lasted(longest.end - longest.start)]]
      .map(([name, when, value]) => make("div", {}, make("dt", {}, name, make("small", { textContent: when })), make("dd", { textContent: value }))));
    /* The curve: two areas on each other, 200 points wide. */
    const grid = [1e8, 2e8, 5e8].map(n => n).find(n => loot / n <= 5) ?? 1e9, top = Math.ceil(loot / grid) * grid, steps = 200, line = [];
    for (let k = 0, n = 0, g = 0, e = 0; k <= steps; k++) { const t = from + (to - from) * k / steps; while (n < battles.length && battles[n][0] <= t) { g += battles[n][1]; e += battles[n++][2]; } line.push([k / steps * 600, 150 - g / top * 150, 150 - (g + e) / top * 150]); }
    const path = k => line.map(p => `${p[0].toFixed(1)},${p[k].toFixed(1)}`).join("L"), back = [...line].reverse().map(p => `${p[0].toFixed(1)},${p[1].toFixed(1)}`).join("L");
    const labels = Array.from({ length: Math.round(top / grid) + 1 }, (_, k) => { const el = make("i", { textContent: fmt(k * grid / 1e6) }); el.style.bottom = `${k * grid / top * 100}%`; return el; });
    const every = to - from > 1.5 * DAY ? 43_200 : 21_600, names = [];
    for (let t = Math.ceil(from / every) * every; t < to; t += every) { const part = (t - from) / (to - from); if (part > 0.04 && part < 0.96) { const el = make("small", { textContent: t % DAY ? hourOf(t) : date(t) }); el.style.left = `${part * 100}%`; names.push(el); } }
    life.curve.innerHTML = `<svg viewBox="0 0 600 150" preserveAspectRatio="none" aria-hidden="true"><path class="gold" d="M${path(1)}L600,150L0,150Z"/><path class="elixir" d="M${path(2)}L${back}Z"/><path class="gold edge" d="M${path(1)}"/><path class="elixir edge" d="M${path(2)}"/></svg>`;
    life.curve.prepend(make("div", { className: "grid" }, ...labels)); life.curve.append(...names);
    life.curve.setAttribute("role", "img"); life.curve.setAttribute("aria-label", `The loot grew to ${amount(all.gold)} gold and ${amount(all.elixir)} elixir from ${clocked(from)} to ${clocked(to)}.`);
    life.rows.replaceChildren(make("tr", {}, ...["Raider, level 120", fmt(all.attacks), fmt(all.gold), fmt(all.elixir), fmt(all.walls), lasted(all.seconds), amount(all.rate), date(to)].map(text => make("td", { textContent: text }))));
  };

  const TABS = ["farm", "upgrades", "history", "lifetime", "setup", "reports"], tabs = TABS.map(n => $(`tab-${n}`)), pages = TABS.map(n => $(`page-${n}`));
  const open = n => {
    tabs.forEach((t, k) => { t.setAttribute("aria-selected", k === n); t.tabIndex = k === n ? 0 : -1; pages[k].hidden = k !== n; });
    if (TABS[n] === "farm") player.game.fit();
    if (TABS[n] === "history") { past.key = ""; history(); }
    if (TABS[n] === "lifetime") { life.key = ""; lifetime(); }
    if (TABS[n] === "reports") write();
  };
  tabs.forEach((t, k) => {
    t.addEventListener("click", () => open(k));
    t.addEventListener("keydown", e => { if (e.key === "ArrowRight" || e.key === "ArrowLeft") { const to = (k + (e.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length; open(to); tabs[to].focus(); } });
  });

  const STATS = [["gold", "Gold taken", "g"], ["elixir", "Elixir taken", "e"], ["attacks", "Attacks", ""], ["skipped", "Bases skipped", ""], ["walls", "Walls upgraded", ""], ["time", "Running for", ""]];
  const cells = {};
  STATS.forEach(([key, name, colour]) => { cells[key] = make("dd", { className: colour, textContent: key === "time" ? "0:00:00" : "0" }); $("stats").append(make("div", {}, make("dt", { textContent: name }), cells[key])); });
  const box = $("log");
  const log = (time, text) => {
    if (player.bot && !/^(Skipping|Could not read the loot|Checked)/.test(text)) Object.assign(news, { text, at: player.bot.seconds });
    if (player.bot !== past.bot) Object.assign(past, { bot: player.bot, now: { battles: [], walls: [] } });
    const over = /^Battle \d+ over: ([\d,]+) gold, ([\d,]+) elixir/.exec(text), built = /^Upgraded (a|\d+) walls? for/.exec(text), num = n => Number(n.replace(/,/g, ""));
    if (over) past.now.battles.push([player.clock, num(over[1]), num(over[2])]);
    if (built) past.now.walls.push([player.clock, built[1] === "a" ? 1 : +built[1]]);
    box.querySelector(".empty")?.remove();
    const low = box.scrollHeight - box.scrollTop - box.clientHeight < 30;
    box.append(make("p", {}, make("time", { textContent: time }), make("span", { textContent: text })));
    while (box.children.length > 120) box.firstChild.remove();
    if (low) box.scrollTop = box.scrollHeight;
  };
  const refresh = () => {
    const bot = player.bot, on = player.running, secs = bot ? Math.floor(bot.seconds) : 0;
    for (const key of ["gold", "elixir", "attacks", "skipped", "walls"]) cells[key].textContent = fmt(bot ? bot[key] : 0);
    cells.time.textContent = `${Math.floor(secs / 3600)}:${String(Math.floor(secs / 60) % 60).padStart(2, "0")}:${String(secs % 60).padStart(2, "0")}`;
    $("status").textContent = on ? "Farming" : "Not running";
    $("seen").textContent = `The bot sees: ${player.seen}`;
    go.textContent = on ? "Stop" : "Start farming";
    go.classList.toggle("on", on);
    check.hidden = on; finish.hidden = !on;
    finish.setAttribute("aria-pressed", !!(on && bot.enough));
    if (!$("page-reports").hidden) write();
    if (!$("page-history").hidden) history();
    if (!$("page-lifetime").hidden) lifetime();
  };
  const player = new Demo.Player($("game"), cfg, { log, change: () => refresh() });
  go.addEventListener("click", () => player.running ? player.stop() : player.start());
  check.addEventListener("click", () => player.check());
  finish.addEventListener("click", () => { player.bot.enough = !player.bot.enough; refresh(); });
  addEventListener("keydown", e => { if (e.key === "F8") { e.preventDefault(); player.stop(); } });
  $("reads").addEventListener("change", () => {
    $("reads-text").hidden = !(player.game.reading = $("reads").checked);
    if (!$("page-farm").hidden) player.game.draw();
  });
  /* What happens when ... */
  const why = text => { $("why").textContent = text; };
  const event = (id, act) => $(id).addEventListener("click", () => {
    touched = true;
    if (!player.running) player.start();
    open(0);
    why(act(player.bot));
    refresh();
    $("page-farm").firstElementChild.scrollIntoView({ block: "nearest", behavior: calm.matches ? "auto" : "smooth" });
  });
  event("phone", () => {
    player.phone();
    const n = cfg.resume_minutes;
    return n ? `The app gives way for ${n === 1 ? "one minute" : `${fmt(n)} minutes`}, then it loads the game again and goes on.`
      : "The app stops and leaves the game to you. Set a time in Settings under “When you open the game on another device, go on after”, and it comes back by itself.";
  });
  event("cut", bot => {
    const n = Demo.LOST_WAITS[bot.lost], wait = n && (n < 60 ? `${n} seconds` : n === 60 ? "one minute" : `${n / 60} minutes`);
    player.cut();
    return wait ? `The app waits ${wait} and loads the game again.${bot.lost ? "" : " When that happens once more before the next battle, it waits longer."}`
      : cfg.keep_trying ? "Three times without a battle in between are too many. The app stops for three minutes, then it tries again." : "Three times without a battle in between are too many, so the app stops.";
  });
  event("ahead", bot => {
    const before = { ...bot };
    player.ahead(30);
    const [attacks, gold, elixir, walls] = ["attacks", "gold", "elixir", "walls"].map(k => bot[k] - before[k]);
    if (!attacks && bot.reason) return `The app has stopped. ${bot.reason}`;
    return `${attacks === 1 ? "One attack" : `${fmt(attacks)} attacks`} later: ${Nights.amount(gold)} gold and ${Nights.amount(elixir)} elixir more${walls ? `, ${fmt(walls)} wall${walls === 1 ? "" : "s"} upgraded` : ""}.${bot.reason ? ` The app has stopped. ${bot.reason}` : ""}`;
  });

  /* Other parts of the page can put settings into the app. The fields that changed are marked for a moment. */
  const put = (change, text) => {
    apply(change);
    open(0);
    why(text);
    const fields = Object.keys(change).map(name => document.querySelector(`#side [name=${name}]`)?.closest(".field, .segments")).filter(Boolean);
    for (const f of fields) f.classList.add("set");
    setTimeout(() => { for (const f of fields) f.classList.remove("set"); }, 3500);
    (small.matches ? fields[0] : $("app")).scrollIntoView({ block: small.matches ? "center" : "start", behavior: calm.matches ? "auto" : "smooth" });
  };
  $("whole").addEventListener("click", () => put({ max_attacks: 0, max_minutes: 360, resume_minutes: 1 }, "Set for a whole night: no limit for attacks, six hours, and it goes on one minute after you opened the game on your phone."));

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
    list("facts", [[amount(f.rate), "per hour, with all pauses"], [amount(f.each, 2), "per attack"], [amount(f.best, 2), "best attack"], ...(f.took ? [[`${Math.round(f.took)} seconds`, "per battle"]] : []), [fmt(f.skipped), "bases skipped"]]);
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
  [$("game"), $("room"), film.canvas, ...scenes].forEach(c => watch.observe(c));
  new IntersectionObserver(([e], me) => { if (e.isIntersecting) { soonest = true; reel(shown); me.disconnect(); } }, { rootMargin: "100% 0px" }).observe(film.canvas);

  let time = 1.3, before = 0, count = 0, effort = 0, rest = 2;
  const wall = () => { const t = Math.floor(player.clock / 60) % 1440, h = Math.floor(t / 60) % 12 || 12; return `${h}:${String(t % 60).padStart(2, "0")}`; };
  /* Every picture once. Each in a moment of its own, so that a slow phone can react in between. */
  const still = () => {
    scenes.filter(c => c.clientWidth).forEach((c, k) => setTimeout(() => { if (calm.matches || !seenNow.has(c)) scene(c, 0.7); }, 30 * k));
    setTimeout(strip);
    player.game.fit(); player.game.draw(); room.draw(time, player.game.canvas, wall());
    for (const paint of [trail, nights, chart, () => reel(shown), map, refresh]) setTimeout(paint);
  };
  const frame = now => {
    const dt = Math.min(0.05, (now - before) / 1000 || 0);
    before = now;
    count++;
    const game = seenNow.has($("game")) && !$("page-farm").hidden, hero = seenNow.has($("room")), turn = hero && count % rest === 0, began = performance.now();
    if ((game || hero || $("page-farm").hidden) && player.running && (!calm.matches || touched)) { player.step(dt); if (!player.running) refresh(); }
    if (game || turn) player.game.draw();
    if (!calm.matches) {
      time += dt;
      if (turn) room.draw(time, player.game.canvas, wall());
      if (count % 2) for (const c of scenes) if (seenNow.has(c)) scene(c, time);
    }
    if (playing) reel(shown + dt * film.speed);
    if (turn) { effort += (performance.now() - began - effort) * 0.2; rest = effort > 16 ? 5 : effort > 9 ? 3 : 2; }       // a slow device draws the room less often
    if (count % 12 === 0) refresh();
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
  player.start();
  const ahead = new Promise(done => {
    const go = () => { if (!player.skip(p => p.game.screen === "battle" && p.bot.attacks >= 2 && p.game.percent > 16, 400, 8)) return setTimeout(go); box.scrollTop = box.scrollHeight; done(); };
    go();
  });
  let begun = false;
  const begin = () => { begun = true; ahead.then(() => { player.game.dirty = true; still(); }); };
  document.fonts?.ready.then(begin);                   // the pictures have words in them, so they wait for the typefaces, but not for long
  setTimeout(() => { if (!begun) begin(); }, 250);
  let late, broad = document.body.clientWidth;
  new ResizeObserver(() => { if (document.body.clientWidth === broad) return; broad = document.body.clientWidth; clearTimeout(late); late = setTimeout(still, 120); }).observe(document.body);
  /* A new version of the page must not lose what somebody typed or set. */
  const keep = () => ({ cfg, reads: $("reads").checked, tab: pages.findIndex(page => !page.hidden), find: $("find").value, limits: { ...limits }, reckon: Object.fromEntries(ASKED.map(n => [n, n === "rate" && !asks.rate.dataset.own ? null : asks[n].value])) });
  const restore = kept => {
    const same = (from, to) => Object.fromEntries(Object.entries(from || {}).filter(([k, v]) => typeof v === typeof to[k]));
    apply(same(kept?.cfg, cfg));
    if (pages[kept?.tab]) open(kept.tab);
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
