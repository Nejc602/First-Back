# First Back

A desktop companion for League of Legends. It runs in its own window next to the game or as an overlay on top of it, suggests your next item from the live match, helps in champ select, scores your finished games by role and champion, and shows you what to improve.

The name comes from the first time you go back to base in a match: the moment when you decide what to buy.

## What it does

**In champ select**
- Suggests one of the champions you play, with runes and summoner spells, for the enemies and teammates you have. It says what your team still needs.
- Plans your first items. The match begins with the same plan.
- Shows bans and how you do against your opponent, with real win rates from ranked games.

**In the match**
- Reads every player's items, level, kills, deaths, assists and CS, and works out how strong everybody is.
- Shows 2 to 3 items to build next, each with a short reason. The strongest enemies count most.
- Learns its items from real games: what players of your champion build next with your items and your rune, and what they build more often against each enemy.
- Zhonya's Hourglass and Banshee's Veil only come up when an enemy makes them necessary.
- Shows the rank of your enemies, how their last games went, and what they are good and bad at. You can turn this off in **My champions**.
- You decide: pick another item, and the app works with your choice.

**On top of the game**
- **Ctrl + X** opens and closes the page In match as an overlay, so you do not need a second screen.
- On the page **Overlay** you change the key, how solid it is, whether clicks go through to the game, and its place. Drag the bar at its top to move it, and the corner at the bottom right to change its size.
- It is only there while you look at the game, and the key is only taken during that time. The game keeps the keyboard.
- League has to run in Borderless or Windowed (Settings, Video, Window Mode).

**After the match**
- **Post game** opens by itself: what went well, what hurt most, the moments that mattered and one thing for the next game.
- **Profile** shows your climb, your champions, roles, records and style. Every League account has its own profile, with its own games, rank, goal and champions. It opens by itself when you sign in.
- Match history with an AI score from 0 to 100. It looks at 59 numbers in 16 areas: farm, levels and gold against your own opponent, 1v1 kills, team fights, what every death cost, dragons, stolen monsters, towers, vision and more. You are compared with real players who play the same role and the same type of champion: with your own rank as soon as enough of its games are there, and until then with 20,000 players that came with the app. Your champion, your opponent and the length of the game are taken into account, and you see how every point came together.
- Plus and minus: every kill, death, tower and big monster with what it was worth for your team, and your team's chance to win minute by minute. So you also see who carried the game.
- What was good, what was bad and what to improve, with the numbers of your own game.
- A progress report after every 5 games: what got better and what got worse.
- How to improve: what you already do well, then your game part by part, for your role: the lane, first back, waves, vision, objectives and fights. With the exact moments that cost you the most, steps for the next game, and tips for every champion.
- A map of where and when you die.
- First back: two or three ways to spend your gold on the way to your item.
- Your plan for the match on one screen, before it begins.
- What to watch in the replay, with exact times, and a picture of every game to share.
- Matchups: your champion against one enemy, from real games.
- What to play: which of your champions win, and what else could suit you.
- New patch: what it changed for your champions and items.
- Fireworks when you reach a new division or a new rank. A quiet screen when you were demoted, or lost 3 games in a row.

## Get it (Windows)

1. Download **[First-Back-Setup.exe](https://github.com/Nejc602/First-Back/releases/latest/download/First-Back-Setup.exe)** and open it.
2. Windows may say "Windows protected your PC", because it does not know the file. Click **More info**, then **Run anyway**.
3. Click **Install**. First Back opens, and from now on there is an icon on your desktop.
4. In **My champions**, choose the champions you play.

You do not need Python or anything else. When there is a new version, a gold **Update** button appears in the menu. Click it, and First Back starts again with the new version. Your games and settings stay.

**Real ranked games come by themselves.** The app looks every hour for new real games on this page and downloads them: what people build, win rates, matchups, and players to compare with. Nobody needs a key for that.

**Optional: read games yourself.** For this you need your own free key from [developer.riotgames.com](https://developer.riotgames.com). Paste it on the **Builds** page. It is saved only on your PC, in `riot_key.txt`. Never share that file.

**Something does not work?** Click **Copy a problem report** at the bottom of **My champions** and send it to the person who gave you the app. There are no names and no key in it.

## What it does not do

- It never reads the game's memory and never plays for you. It does not buy items, pick champions or press keys.
- The overlay is a normal window that Windows keeps above the game. Nothing is put into the game.
- No alerts for power spikes, enemy ultimates or summoner spells, and it does not tell you where to go.
- It does not save the names of other players, and it does not look up anybody who hides the name in the game.

It only uses Riot's official APIs, the data of your own League client, and Data Dragon.

## Your files

Your games, your settings and your key stay on your PC, in the folder of the app (`%LOCALAPPDATA%\Programs\First Back\app` when you used the installer). The `.gitignore` keeps them out of this repository. What Riot told about your own games is kept in the folder `profiles`, one folder for each account, about 40 KB for each one, without the names of other players. So a new version of the app can score them again without reading them again.

## Without the installer

If Smart App Control blocks the installer, or if you want to change the code: install [Python](https://www.python.org/downloads/) 3.9 or newer, download this repository (green **Code** button, then **Download ZIP**), unpack it, and start `first_back.py`. Updates work the same way.

## New versions

1. Change the files. For a new version, raise `VERSION` in `updates.py` and write `NEWS`.
2. Double-click `upload.cmd`. It shows what is different, and puts the folder on GitHub ([installer/upload.py](installer/upload.py)).
   - When this PC has read clearly more real games than GitHub has, it asks whether everybody should get them ([installer/make_games.py](installer/make_games.py)). They go into the folder `data`, and every First Back downloads them within an hour, also without a new version. There are no names and no key in them.
3. GitHub puts everything together and checks it on a clean Windows PC: it is installed, started, updated and removed like a friend would do it ([installer/check.py](installer/check.py)).
4. When all of that worked and the number is new, that version is sent out, and every First Back offers the update.

## Fonts and icons

The title font is [El Messiri](https://github.com/Gue3bara/El-Messiri) (SIL Open Font License). The small icons are from [Lucide](https://lucide.dev) (ISC license). Both licenses are in the `fonts` folder.

## Legal

First Back isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games and all associated properties are trademarks or registered trademarks of Riot Games, Inc.
