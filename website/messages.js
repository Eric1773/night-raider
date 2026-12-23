/* What the app tells you in its log, what it means and what you can do. The words are those of the app, of its installer and of Windows. */
const Messages = (() => {
  const GROUPS = [
    ["When you install it", [
      ["Windows protected your PC", "Microsoft Defender SmartScreen shows this for programs without a paid signature that few people have downloaded. If you trust where you got the file from, choose “More info” and “Run anyway”."],
      ["This file isn’t commonly downloaded.", "Browsers say this about files that are new to them. If you trust where you got it from, choose “Keep” in the list of downloads."],
      ["Close Night Raider first, then run this installer again.", "The app is open, so Windows does not let the installer replace its files. Press Stop, close the window of the app and run the setup file again."],
      ["The other parts of Night Raider could not be downloaded. Check the connection to the internet, then press Retry. It goes on where it stopped.", "The setup file is small and gets the libraries of the app from files.pythonhosted.org. If other pages open fine, a firewall or the network of a school or a company may block that server."],
      ["Night Raider is already open.", "Only one can run at a time. Its window is in the taskbar."],
    ]],
    ["When it starts", [
      ["Clash of Clans is not open in Google Play Games. Open it and try again.", "The app looked for the window of the game and found none. Start the game in Google Play Games. Windows of other emulators do not count."],
      ["More than one Clash of Clans window is open. Keep only one.", "It cannot know which village you mean. Close all but the one that should farm."],
      ["Go back to your village and start there, so that I do not use up a ranked attack.", "You started it while the game showed a base that the app had not searched for itself. That can be a ranked battle, and you only have a few of those. Go to your village and press “Start farming” again."],
      ["It is time, so I start by myself.", "It is the time that you set under “Start by itself at” on the Farm page."],
      ["I wanted to start farming, but: Clash of Clans is not open in Google Play Games. Open it and try again.", "It was time to start, but the game was not there. The app writes this into your Discord channel if you set up the reports. Open the game and press “Start farming”."],
      ["Checked: Loading, or a screen I do not know.", "You pressed “Check screen” while the game showed something that the app does not know. Open your village and press it again. The words behind the message are what the app could read."],
      ["Your saved settings had a mistake, so the defaults are loaded.", "The app could not use its settings file and took the values that a new installation has. Look through the settings before you start."],
      ["Your settings could not be saved: PermissionError", "Windows did not let the app write its file. It works with what you set, but forgets it when you close it."],
    ]],
    ["While it looks for a base", [
      ["Attacking: 1,012,554 gold, 846,120 elixir.", "The base has enough for you, so the army goes in."],
      ["Skipping: 540,182 gold, 320,455 elixir.", "The base has less than you asked for, so it presses Next."],
      ["Could not read the loot, skipping this base.", "The numbers were too small, or something covered them. A larger game window helps."],
      ["I cannot read the loot, so I attack without knowing it. A larger game window can help.", "Five bases in a row were unreadable, and it does not want to search all night. Make the game window larger."],
      ["Skipped 60 bases in a row. Lower your loot minimums.", "It stops here, because hardly any base has as much as you ask for. Ask for less, or raise “Stop after skipping this many bases in a row”."],
    ]],
    ["In a battle", [
      ["Picking elixir as the battle reward.", "Some battles let you choose a reward halfway. The app takes gold or elixir."],
      ["Nothing is being destroyed any more, ending the battle.", "The percentage stood still for as long as you set under “End when nothing is destroyed for”. You keep what was taken."],
      ["Only a little loot still comes in, ending the battle.", "A new base brings more loot per second than the rest of this one. The option for it is “End a battle when a new one brings more loot”."],
      ["Battle 12 over: 805,310 gold, 690,220 elixir, bonus included.", "What this attack brought, read from the results screen."],
      ["Battle 12 over: 805,310 gold, 690,220 elixir, at least.", "It could not read the results screen, so it counts what it saw during the battle. The real number can be higher."],
      ["My troops do not land on this base, so I stopped.", "It tried three times and no troop appeared. Look whether your army is ready, and whether something covers the game."],
      ["The battle did not finish, so I stopped.", "After five minutes the game still showed the battle, although it should be over by then. Look what the game shows, then start again."],
    ]],
    ["In the village", [
      ["Emptied your mines and collectors: 109,212 gold, 101,135 elixir.", "What was waiting there. One tap empties all mines, collectors or drills of a kind."],
      ["Upgraded a wall for 3,200,000 gold.", "One piece of the wall is a level higher. It was paid with gold or elixir, never with gems."],
      ["Upgraded 3 walls for 9,600,000 gold.", "There was enough for several pieces of the same level, so the app selected them together with “Upgrade More” in the game and paid once for all."],
      ["Walls: all your builders are busy.", "A wall needs a free builder, if only for a moment. The app looks again after the next battle."],
      ["Walls: not enough loot for the next one yet. It costs 3,200,000.", "One wall is paid with gold or with elixir, never with both together. The app also leaves alone what you always want to keep, 100,000 of each unless you change it. So this wall needs 3,300,000 gold or 3,300,000 elixir in your storages."],
      ["Walls: your settings say to always keep 18,000,000, so there is not enough for the next one. It costs 3,200,000.", "You have enough for this wall, but then less than that would be left. If you want the wall sooner, lower what the app always keeps in the settings."],
      ["Walls: I cannot read your gold and elixir.", "Something covers the numbers at the top right, or they are too small. The app looks again after the next battle. A larger game window helps."],
      ["The account with level 50 is open. I use its own settings.", "You opened another account in the game while the bot was running. Each account has its own settings, and the app knows the account by the level and the name in its village. The Settings page shows whose settings you see."],
      ["An account that is new to me is open. I farm there with the settings of the last one, but I do not spend its gold and elixir. Press Stop and Start farming if I may.", "This account has no settings of its own yet. Stop the bot, change on the Settings page what you like, and press Start farming. From then on the app remembers these settings for this account."],
      ["Left the walls alone: the Build list did not open.", "Something looked different than expected, so it pressed nothing more there. walls_problem.png in the log folder shows what it saw. When that happens three times in a row, it leaves the walls alone for five battles."],
      ["Left the walls alone: I could not select several of them.", "The number behind the name of the wall was not the one that the app wanted, so it pressed nothing more. After two such tries in a row it upgrades one wall at a time, and later it tries several again."],
      ["Left the walls alone: the game says that there is not enough gold for one.", "Your gold was read wrong, so the app chose a wall that you cannot pay for. The game then offers the missing gold for gems. The app closes that offer with the back key, without touching it, and tries again after the next battle."],
      ["Left the walls alone: I found no wall in the Build list.", "The game offered no wall to upgrade. Perhaps all of yours are as high as your Town Hall allows. Then you can switch “Upgrade walls” off."],
    ]],
    ["When it waits", [
      ["The game window is minimized. Open it again and I go on by myself. It can stay behind other windows.", "Windows does not draw a minimized window, so there is nothing to see. The app waits and goes on as soon as the window is open. Your time limit keeps running."],
      ["The game window was closed. Open it again and I go on by myself. It can stay behind other windows.", "The app waits until Clash of Clans is open again, and goes on when your village is loaded."],
      ["The game window shows only black. Open it again and I go on by myself. It can stay behind other windows.", "Windows gave the app an empty picture, perhaps because the PC is locked. It goes on as soon as there is something to see."],
      ["I can see the game again.", "The window is back. The app looks at the screen and goes on from there."],
      ["The game lost its connection. I load it again in 15 seconds.", "It loads the game after 15 seconds, then after one minute, then after five. If the connection still does not hold, that counts as a problem."],
      ["The game is open on another device. I load it here again in 1 minute.", "You opened the village on your phone, for example. The app waits as long as you set and then takes the game back, so your phone is logged out."],
      ["The game cannot be played for a while (maintenance). I go on when that is over.", "Supercell works on its servers, or the game wants you to take a break. The app looks again every few minutes."],
      ["The game shows a login. I press nothing there and go on when you are done.", "You sign in to an account, for example. The app never touches such a page. It looks again every minute and goes on once your village is there."],
      ["I do not recognise this screen, so I stopped. I try again in 3 minutes.", "Something went wrong, and nobody may be there to help. So it waits, looks at the game again and goes on. After five problems without a battle in between it stops for good. You can switch this off in the settings."],
    ]],
    ["When it stops", [
      ["Stopped by you.", "You pressed Stop or F8."],
      ["Stopped after the battle, as you wished.", "You pressed “Stop after this battle”. The battle was finished first, so its loot and its bonus are yours."],
      ["Reached the attack limit.", "That is the number you set under “Stop after”. With 0 there is no limit."],
      ["Reached the time limit.", "That is the time you set under “Stop after”. A battle that has begun is finished first. With 0 there is no limit."],
      ["Storages reached your target.", "Both storages hold as much as you set under “Stop when both storages reach”."],
      ["I do not recognise this screen, so I stopped.", "For a minute and a half the game showed something that the app does not know, such as a new offer. last_problem.png in the log folder shows it. Close it in the game and start again. If the same screen comes back, the app needs a new version."],
      ["The game does not react to clicks on this screen (home), so I stopped.", "The game hangs, or something lies on top of it. Click into the game yourself. If nothing happens, restart it."],
      ["The game shows a message I leave to you (a message about gems or missing resources).", "It is about gems, money, an update or another device, or it says that the account was banned. The app presses nothing there. Read it in the game and decide yourself. When it is about gems or money, the app looks again after 3 minutes, five times at most, and goes on when the message is gone."],
      ["The game keeps losing its connection, so I stopped.", "Look at the internet connection of the PC, then start again."],
      ["The game window was closed.", "The game ended while the bot was at work. Open it again and press “Start farming”."],
      ["Windows refused the input to the game window. Was the game closed?", "The app could not click into the game, usually because the game has just ended. If it is still open, it may run as administrator. Then start the game without that."],
      ["Unexpected problem: OSError", "That is a mistake in the app itself. Starting it again often helps. The line in log.txt says where it happened."],
    ]],
  ];
  const ALL = GROUPS.flatMap(([, list]) => list), words = text => [...new Set(text.toLowerCase().replace(/[^a-z\s]+/g, " ").split(/\s+/).filter(w => w.length > 2))];
  const KNOWN = ALL.map(([says, means]) => [words(says), words(means)]);
  /* The messages that fit what somebody typed or pasted, the best first. Words of the message count more than those of its explanation. */
  const find = text => {
    const asked = words(text.replace(/\s*Attacks: \d+\. Loot taken:.*$/s, ""));        // what a run brought stands behind the reason why it stopped
    if (!asked.length) return [];
    const scores = KNOWN.map(([says, means], k) => [asked.reduce((s, w) => s + (says.some(x => x.startsWith(w)) ? 1 : means.some(x => x.startsWith(w)) ? 0.5 : 0), 0) / asked.length - 0.004 * says.length, k]);
    const best = Math.max(...scores.map(s => s[0]));
    return best < 0.35 ? [] : scores.filter(s => s[0] >= best * 0.8).sort((a, b) => b[0] - a[0]).slice(0, 6).map(s => ALL[s[1]]);
  };
  return { GROUPS, find };
})();
