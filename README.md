# First Back

A desktop companion for League of Legends. It runs in its own window next to the game, suggests your next item from the live match, helps in champ select, scores your finished games by role and champion, and shows you what to improve.

The name comes from the first time you go back to base in a match: the moment when you decide what to buy.

## What it does

**In champ select**
- Suggests one of the champions you play, with runes and summoner spells, for the enemies and teammates you have.
- Shows bans and how you do against your opponent, with real win rates from ranked games.

**In the match**
- Reads every player's items, level, kills, deaths, assists and CS, and works out how strong everybody is.
- Shows 2 to 3 items to build next, each with a short reason. The strongest enemies count most.
- You decide: pick another item, and the app works with your choice.

**After the match**
- Match history with an AI score from 0 to 100. It looks at 59 numbers in 16 areas: farm, levels and gold against your own opponent, 1v1 kills, team fights, what every death cost, dragons, stolen monsters, towers, vision and more. You are compared with real players of your rank who play the same role and the same type of champion.
- Plus and minus: every kill, death, tower and big monster with what it was worth for your team, and your team's chance to win minute by minute. So you also see who carried the game.
- What was good, what was bad and what to improve, with the numbers of your own game.
- A progress report after every 5 games: what got better and what got worse.
- How to improve: your biggest problems with examples, clear steps and one goal at a time.
- A map of where and when you die.

## Start it (Windows)

1. Install [Python](https://www.python.org/downloads/) 3.9 or newer.
2. Download this repository (green **Code** button, then **Download ZIP**) and unpack it.
3. Start `first_back.py`. Nothing else has to be installed.
4. In **My champions**, choose the champions you play. At the bottom of that page you can also put an icon on your desktop.

**Optional: learn from real ranked games.** The app can read ranked games from Riot to compare you with real players and to see what they build. For this you need your own free key from [developer.riotgames.com](https://developer.riotgames.com). Paste it on the **Builds** page. It is saved only on your PC, in `riot_key.txt`. Never share that file.

## What it does not do

- It never reads the game's memory and never plays for you. It does not buy items, pick champions or press keys.
- No alerts for power spikes, enemy ultimates or summoner spells, and it does not tell you where to go.
- It does not save the names of other players.

It only uses Riot's official APIs, the data of your own League client, and Data Dragon.

## Your files

Your games, your settings and your key stay in the folder of the app. The `.gitignore` keeps them out of this repository. What Riot told about your own games is kept in the folder `games`, about 40 KB for each one, without the names of other players. So a new version of the app can score them again without reading them again.

## Fonts and icons

The title font is [El Messiri](https://github.com/Gue3bara/El-Messiri) (SIL Open Font License). The small icons are from [Lucide](https://lucide.dev) (ISC license). Both licenses are in the `fonts` folder.

## Legal

First Back isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games and all associated properties are trademarks or registered trademarks of Riot Games, Inc.
