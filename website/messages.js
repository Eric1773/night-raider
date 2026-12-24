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
      ["More than one Clash of Clans window is open. Keep only one.", "That is a version before 1.12, which can only work with one window. Close all but the one that should farm, or install the new version: it farms in up to four windows at once."],
      ["Go back to your village and start there, so that I do not use up a ranked attack.", "You started it while the game showed a base that the app had not searched for itself. That can be a ranked battle, and you only have a few of those. Go to your village and press “Start farming” again."],
      ["It is time, so I start by myself.", "It is the time that you set for this account under “Every day” on its page Time."],
      ["It is time for the daily run, so I farm on. The limits count from now on.", "This account was already farming when its daily start came, so it just goes on. “Stop after” and “Or after so many attacks” count from that moment."],
      ["Raven was to start at 10:00 PM, but its game is not open. Open it until 11:00 PM, and the bot starts.", "This account has a daily start, but none of the open windows of the game shows it. Open the game with that account, and the bot starts as soon as its village is there."],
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
      ["There are only 905 gold left, and each search costs some, so I attack the next base whatever it has.", "The game takes some gold for every base that it shows. With so little left, the bot does not press Next any more, and the loot of one attack is enough to search again. Since version 1.12.3 it always leaves 100,000 gold, so this happens only when you have spent the gold yourself."],
      ["There is no gold left to look at another base, so I attack this one.", "The game takes some gold for every base that it shows, and you have less than that. So the bot takes the base that is still on the screen."],
      ["There is not enough gold for a search, since the game takes some for each base. I empty your mines and attack the next base, whatever it has.", "The game wants some gold before it shows a base, and offers to sell you what is missing for gems. The bot closes that. It gets the gold from your mines, and when they are empty, it waits a few minutes until they have some."],
    ]],
    ["In a battle", [
      ["Picking elixir as the battle reward.", "Some battles let you choose a reward halfway. The app takes gold or elixir."],
      ["Nothing is being destroyed any more, ending the battle.", "The percentage stood still for as long as you set under “End when nothing is destroyed for”. You keep what was taken."],
      ["Only a little loot still comes in, ending the battle.", "A new base brings more loot per second than the rest of this one. The option for it is “End a battle when a new one brings more loot”."],
      ["Battle 12 over: 805,310 gold, 690,220 elixir, 7,236 dark elixir, bonus included.", "What this attack brought, read from the results screen."],
      ["Battle 12 over: 805,310 gold, 690,220 elixir, at least.", "It could not read the results screen, so it counts what it saw during the battle. The real number can be higher."],
      ["My troops do not land on this base, so I stopped.", "It tried three times and no troop appeared. Look whether your army is ready, and whether something covers the game."],
      ["The battle did not finish, so I stopped.", "After five minutes the game still showed the battle, although it should be over by then. Look what the game shows, then start again."],
    ]],
    ["In the village", [
      ["Emptied your mines and collectors: 109,212 gold, 101,135 elixir.", "What was waiting there. One tap empties all mines, collectors or drills of a kind. The bot does that once an hour, because the same time brings more in a battle."],
      ["Upgraded a wall for 3,200,000 gold.", "One piece of the wall is a level higher. It was paid with gold or elixir, never with gems."],
      ["Upgraded 3 walls for 9,600,000 gold.", "There was enough for several pieces of the same level, so the app selected them together with “Upgrade More” in the game and paid once for all."],
      ["Walls: all your builders are busy.", "A wall needs a free builder, if only for a moment. The app looks again after the next battle."],
      ["Walls: not enough loot for the next one yet. It costs 3,200,000.", "One wall is paid with gold or with elixir, never with both together. The app also leaves alone what you always want to keep, 100,000 of each unless you change it. So this wall needs 3,300,000 gold or 3,300,000 elixir in your storages."],
      ["Walls: I wait until there is enough loot for 4 at once, because that saves time.", "To buy a wall, the bot has to find it in the Build list, and that takes as long for one as for several. So it waits until there is loot for four of them, or for as many as are left at that level, but for no more than six battles. After the last battle of a run it buys what it can."],
      ["Walls: your settings say to always keep 18,000,000, so there is not enough for the next one. It costs 3,200,000.", "You have enough for this wall, but then less than that would be left. If you want the wall sooner, lower what the app always keeps in the settings."],
      ["Walls: 100,000 gold always stay, since each search for a base costs some, so there is not enough for the next one. It costs 500,000.", "The game takes some gold for every base that it shows. When walls had used up all of it, no search could start any more. So the bot leaves this much gold, whatever you have set."],
      ["Walls: I cannot read your gold and elixir.", "Something covers the numbers at the top right, or they are too small. The app looks again after the next battle. A larger game window helps."],
      ["The account with level 50 is open. I use its own settings.", "You opened another account in the game while the bot was running. Each account has its own settings, and the app knows the account by the level and the name in its village. Its name stands in the list on the left of the window, and its settings are on the pages Attack, Upgrades and Time."],
      ["An account that is new to me is open. I farm there with the standard settings, but I do not spend its gold and elixir. Press Stop and Start farming if I may.", "This account has no settings of its own yet. Stop the bot, change what you like on its pages Attack, Upgrades and Time, and press Start farming. From then on the app remembers these settings for this account."],
      ["Left the walls alone: the Build list did not open.", "Something looked different than expected, so it pressed nothing more there. walls_problem.png in the log folder shows what it saw. When that happens three times in a row, it leaves the walls alone for five battles."],
      ["Left the walls alone: I could not select several of them.", "The number behind the name of the wall was not the one that the app wanted, so it pressed nothing more. After two such tries in a row it upgrades one wall at a time, and later it tries several again."],
      ["Left the walls alone: the game says that there is not enough gold for one.", "Your gold was read wrong, so the app chose a wall that you cannot pay for. The game then offers the missing gold for gems. The app closes that offer with the back key, without touching it, and tries again after the next battle."],
      ["Walls: none is left to upgrade. I look again after 40 battles.", "Twice it went through the whole Build list with plenty of loot and found no wall: all of yours are as high as your Town Hall allows. The builder that stayed free for them can work now, too. Switch “When no wall is left, use all builders” on for that."],
      ["Walls: I found none in the Build list, so I look once more after the next battle.", "One look can miss a wall. When the next one finds none either, the app knows that none is left."],
      ["Walls: I found none in the Build list that there is enough loot for.", "The game writes a price in red when it is too high, and in a small window that can hardly be read. The app looks again when there is a quarter more loot."],
      ["Storages: gold and elixir are full. What the next battles bring of it is lost, until something is bought.", "Three battles in a row brought loot, and the numbers stayed the same. So everything that the loot can go into is done, too expensive for your storages, or waits for a builder. Free the last builder, or let the bot attack with another account. It can also take a break until something can be bought: that is a switch on the page Time."],
      ["Storages: there is room again.", "There is less in your storages than before, although the bot has bought nothing: you have spent something yourself. What the next battles bring fits in again."],
    ]],
    ["When it upgrades", [
      ["Looking for upgrades: heroes.", "Enough gold, elixir or dark elixir has come together for the next upgrade, or a builder has just finished. So the app opens the Build menu and looks through that page."],
      ["Started the upgrade of Archer Queen for 112,000 dark elixir.", "The upgrade is running and has a builder, the laboratory or the Pet House. It was paid with loot, never with gems. A hero does not fight while it is being upgraded."],
      ["Upgraded the equipment Fire Heart for 840 shiny ore and 100 glowy ore.", "Equipment is a level higher at once. It needs only ores, no builder and no loot."],
      ["Builders: none is free for upgrades now. Your settings always keep 1 free.", "Heroes and buildings leave as many builders free as you set under “Builders always free”. The next upgrade starts when one more is free. Walls still work, because they need a builder only for a moment."],
      ["Laboratory: it is busy.", "It can work on one thing at a time. The app looks again as soon as it is free."],
      ["Heroes: 2 of them are being upgraded. Your settings allow no more at the same time.", "A hero does not fight while it is being upgraded, so the app never sends too many away at once. You can change the number under “Heroes at a time, at most”."],
      ["No more reports: Discord does not know this address any more.", "Somebody has deleted the webhook in Discord. Make a new one there and paste its address on the page Reports of the app. The bot goes on farming without it."],
      ["Heroes: the next one costs 80,000 dark elixir. There is not enough yet.", "The app farms on and looks again when there is enough. It also leaves alone what your settings always keep."],
      ["Heroes: the next one costs 9,000,000 elixir. There is enough, but it is kept for what comes first, or because of your settings.", "Something that is higher in your list needs the same loot, or you want to keep that much in your storages. Change the order or that amount on the page Upgrades."],
      ["Buildings: Eagle Artillery comes first, as you wish. It costs 9,000,000 gold, and I wait until there is enough.", "You have named it under “In each of these, start with” on the page Upgrades, so no other building is started before it, and its loot is kept. When a storage is full and still holds less than that, the app goes on with the others."],
      ["Walls: the loot is kept for an upgrade that comes first.", "Something that is higher in your list is close, so walls wait and leave the loot for it. If walls should come first, move them up on the page Upgrades."],
      ["Equipment: not enough ores for the next one yet.", "Ores come from star bonuses, wars and events. The app looks again later."],
      ["Buildings: I stopped here, because the window to upgrade Cannon looks different.", "Something looked different than expected, so it pressed nothing more and spent nothing there. upgrades_problem.png in the log folder shows what it saw. After three such times in a row it leaves upgrades alone for ten battles."],
    ]],
    ["When it waits", [
      ["Your storages are full, and nothing can be bought now. I take a break until Cannon is done, at 3:15 PM.", "What a battle brings would be lost, so the app attacks nobody. As soon as that builder is free it looks for the next upgrade, and then it farms on. It does this only when “Take a break until something can be bought” is on, on the page Time."],
      ["Your storages are full, and nothing can be bought now. I take a break and look at your village again at 3:15 PM.", "The same, but no upgrade is done within an hour. After an hour the app looks at your village anyway: you may have spent something, or changed your settings."],
      ["The game window is minimized. Open it again and I go on by myself. It can stay behind other windows.", "Windows does not draw a minimized window, so there is nothing to see. The app waits and goes on as soon as the window is open. Your time limit keeps running."],
      ["The game window was closed. Open it again and I go on by myself. It can stay behind other windows.", "The app waits until Clash of Clans is open again, and goes on when your village is loaded."],
      ["You use another window of the game, and a press always goes to the one that was used last. I go on here when you use another program, or after a minute without mouse and keyboard.", "Google Play Games gives every click to the window of the game that was used last, whichever one it was meant for. So the bot would press in the village where you are playing. It waits instead. Your time limit keeps running."],
      ["Play Games does not pass my presses on to this window of the game. I go on here when you use another program, or after a minute without mouse and keyboard.", "The app asked Google Play Games for this window, and it did not answer. The app asks again every second."],
      ["It is the turn of this window again.", "You do not use the other window any more, so the bot goes on here, also in the middle of a battle."],
      ["This is the Builder Base. I take the boat to your village.", "The game was left in the Builder Base when the bot started. It only farms in the main village, so it zooms out and takes the boat there."],
      ["I do not get out of the Builder Base. Take the boat to your village, and I go on there.", "The bot did not find the boat in three tries. Tap on it yourself: it lies in the water at the upper right. The bot looks again after a few minutes."],
      ["The game window shows only black. Open it again and I go on by myself. It can stay behind other windows.", "Windows gave the app an empty picture, perhaps because the PC is locked. It goes on as soon as there is something to see."],
      ["I can see the game again.", "The window is back. The app looks at the screen and goes on from there."],
      ["The game lost its connection. I load it again in 15 seconds.", "It loads the game after 15 seconds, then after one minute, then after five. Right after a start it does not wait at all. If the connection still does not hold, that counts as a problem."],
      ["The game is open on another device. I load it here again in 1 minute.", "You opened the village on your phone, for example. The app waits as long as you set and then takes the game back, so your phone is logged out."],
      ["The game cannot be played for a while (maintenance). I go on when that is over.", "Supercell works on its servers, or the game wants you to take a break. The app looks again every few minutes."],
      ["The game shows a login. I press nothing there and go on when you are done.", "You sign in to an account, for example. The app never touches such a page. It looks again every minute and goes on once your village is there."],
      ["I do not recognise this screen, so I stopped. I try again in 3 minutes.", "Something went wrong, and nobody may be there to help. So it waits, looks at the game again and goes on. After five problems without a battle in between it waits 15 minutes each time, and after a night of that it stops for good. You can switch this off on the page Time of the account."],
    ]],
    ["From your phone", [
      ["Your phone says: start.", "Somebody wrote “start” into the channel that the page Phone made for you. The bot starts as if you had pressed Start."],
      ["Your phone says: stop after this battle.", "The battle that is on is finished first. To stop at once, write “stop now”."],
      ["Your phone says: stop now.", "It stops as if you had pressed Stop. If you did not write that, press “New link” on the page Phone: then the old link does nothing any more."],
    ]],
    ["New versions", [
      ["2.9.1 is installed.", "The app has changed to this version and opened itself again. The accounts that farmed before go on for the rest of their time."],
      ["2.9.2 did not work here, so 2.9.1 is back.", "The new version did not open within three minutes, so the app has put the old one back and goes on with it. It does not try that version by itself again. The button on the page App still does."],
    ]],
    ["When it stops", [
      ["Stopped by you.", "You pressed Stop or F8."],
      ["Stopped after the battle, as you wished.", "You pressed “Stop after this battle”. The battle was finished first, so its loot and its bonus are yours."],
      ["Reached the attack limit.", "That is the number you set under “Stop after”. With 0 there is no limit."],
      ["No wall is left to upgrade.", "All walls are as high as your Town Hall allows, and you have set the run to end then, on the page Time of the account."],
      ["Reached the time limit.", "That is the time you set under “Stop after”. A battle that has begun is finished first. With 0 there is no limit. Between a daily start and a daily stop it does not count."],
      ["It is time to stop, as you have set.", "It is the time that you set for this account under “Every day” on its page Time. A battle that has begun was finished first."],
      ["Storages reached your target.", "Both storages hold as much as you set under “Stop when both storages reach”."],
      ["I do not recognise this screen, so I stopped.", "For a minute and a half the game showed something that the app does not know, such as a new offer. last_problem.png in the log folder shows it. Close it in the game and start again. If the same screen comes back, the app needs a new version."],
      ["The game does not react to clicks on this screen (home), so I stopped.", "The game hangs, or something lies on top of it. Click into the game yourself. If nothing happens, restart it."],
      ["I press Attack, but the game does not show me a base, so I stopped.", "Five times in a row the game was back in the village without a base. Look whether it shows a message there, then press “Start farming” again. If “After a problem, wait a little and try again” is on, the bot goes on by itself."],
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
