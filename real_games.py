"""Real ranked games: reads from Riot what players really build, who wins each lane, and what players of your rank reach.

It needs your own free key from https://developer.riotgames.com. The key is saved only on this PC, in riot_key.txt,
and it is only sent to Riot. Do not share that file. A free key works for 24 hours. The games you already have stay.

It reads slowly, never while you play, and in this order:
1. Your own games, for the match history. They are handed over and not saved here.
2. Players to compare you with: games of your rank, of the rank above, of the rank you chose in How to improve, and always
   of Diamond and of Master and higher. First a few of every rank, then more of each.
3. After that these ranks in turn, mostly the ones the items are learned from.
Every game is used for all of it: how the ten players played, who won each lane, and in the ranks the items are learned from
also what everybody built. It never saves player names or ids.
Only official Riot addresses are used: league-v4 to find ranked players, match-v5 to read games, and account-v1 to find
your own games.
"""

import gzip
import json
import random
import re
import sqlite3
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import deque
from contextlib import closing
from pathlib import Path

import ai_score
import early_buys
import item_logic
import match_history

FOLDER = Path(__file__).resolve().parent
KEY_FILE = FOLDER / "riot_key.txt"
DATA_FILE = FOLDER / "real_games.db"
SHARED_FILE = FOLDER / "shared_games.db"  # The games that everybody gets, see shared.py.
DATA_VERSION = 5
ADDRESS = "https://{}.api.riotgames.com"

SERVERS = {  # Name: where ranked players are listed, where their games are.
    "EU West": ("euw1", "europe"), "EU Nordic & East": ("eun1", "europe"), "Korea": ("kr", "asia"),
    "North America": ("na1", "americas"), "Turkey": ("tr1", "europe"), "Brazil": ("br1", "americas"),
}
REGIONS = {"EUW": "europe", "EUNE": "europe", "TR": "europe", "RU": "europe", "ME1": "europe", "NA": "americas",
           "BR": "americas", "LA1": "americas", "LA2": "americas", "KR": "asia", "JP": "asia"}  # Everyone else: sea.
HIGH_RANKS = ("Master and higher", "Diamond")  # Games of these ranks are always read, whatever your rank is.
RANKS = {  # To choose from in the Builds tab: the ranks the items are learned from.
    "Diamond and higher": HIGH_RANKS, "Master and higher": HIGH_RANKS[:1], "Diamond": HIGH_RANKS[1:], "Emerald": ("Emerald",),
    "Platinum": ("Platinum",), "Gold": ("Gold",)}
ALL_RANKS = ("Iron", "Bronze", "Silver", "Gold", "Platinum", "Emerald", "Diamond", "Master and higher")
ROLES = {"TOP": "Top", "JUNGLE": "Jungle", "MIDDLE": "Mid", "BOTTOM": "Bot", "UTILITY": "Support"}

SECONDS_BETWEEN = 1.25  # A personal key allows 100 requests in 2 minutes. This makes 96.
RANKED_SOLO = 420
SHORTEST_GAME = 15 * 60
DAYS_BACK = 14
REFUSALS = 4  # Riot sometimes refuses one request. Only this many in a row mean that the key does not work.
REFUSAL_WAIT = 15
FINISHED_PRICE = 2000  # Every item from this price up is a finished item. All parts are cheaper.
MOST_GAMES = 100_000  # Per patch. With this the file stays below 200 MB per patch.
STANDARD_GAMES = 200  # So many games of a rank are read first, for the AI score and for the comparison, per patch.
STANDARD_ENOUGH = 50  # From so many on they are used.
STANDARD_MOST = 1000  # The players of more games per rank and patch are not saved, so the file stays small.
STANDARD_USED = 500  # The newest games of a rank that the app compares with.
TYPE_ENOUGH = 20  # So many players of one type of champion are needed for an average of their own.
OWN_GAMES = 100
OWN_WAIT = 600  # Look for new own games every 10 minutes, and soon after a match.
ORDER_ENOUGH = 20  # An item order counts from this many games on.
ORDER_PULL = 20  # Orders with few games are ranked as if they had this many average games as well.


class Refused(Exception):
    """Riot refused one request. That can be the key, or only this one player."""


class Closing(Exception):
    """The app is being closed."""


# ---------- The key ----------

def clean_key(text):
    """Return the key without spaces, or None when it does not look like a Riot key."""
    text = text.strip()
    return text if re.fullmatch(r"RGAPI-[0-9A-Fa-f]{8}(-[0-9A-Fa-f]{4}){3}-[0-9A-Fa-f]{12}", text) else None


def load_key():
    try:
        return clean_key(KEY_FILE.read_text(encoding="utf-8")) or ""
    except OSError:
        return ""


def save_key(key):
    try:
        KEY_FILE.write_text(key, encoding="utf-8")
        return True
    except OSError:
        return False


# ---------- Patches and ranks ----------

def short_patch(version):
    """"16.24.1" or "16.24.735.1234" becomes "16.24"."""
    return ".".join((version or "").split(".")[:2])


def public_patch(patch):
    """Riot's data says 16.24 for the patch that League itself calls 26.24."""
    major, _, minor = patch.partition(".")
    return f"{int(major) + 10}.{minor}" if major.isdigit() and 15 <= int(major) < 25 else patch


def patch_order(patch):
    return tuple(int(n) for n in re.findall(r"\d+", patch)) or (0,)


def rank_of(tier):
    """"GOLD" from the League client becomes "Gold". Everything from Master up is one group."""
    if not tier:
        return None
    return tier.capitalize() if tier.capitalize() in ALL_RANKS else ALL_RANKS[-1]


def rank_above(rank):
    place = ALL_RANKS.index(rank) + 1 if rank in ALL_RANKS else len(ALL_RANKS)
    return ALL_RANKS[place] if place < len(ALL_RANKS) else None


# ---------- Saved games ----------

TABLES = (
    "CREATE TABLE IF NOT EXISTS games (id TEXT PRIMARY KEY, patch TEXT, used INTEGER)",
    "CREATE TABLE IF NOT EXISTS builds (patch TEXT, champion TEXT, role TEXT, win INTEGER, rival TEXT, rune INTEGER, "
    "boots INTEGER, items TEXT, enemies TEXT)",
    "CREATE INDEX IF NOT EXISTS by_champion ON builds (champion, role, patch)",
    # How often each champion met and beat each lane opponent.
    "CREATE TABLE IF NOT EXISTS lanes (role TEXT, champion TEXT, rival TEXT, patch TEXT, games INTEGER, wins INTEGER, "
    "PRIMARY KEY (role, champion, rival, patch)) WITHOUT ROWID",
    # How single players played, for the AI score. No names.
    f"CREATE TABLE IF NOT EXISTS players (patch TEXT, rank TEXT, role TEXT, champion TEXT, win INTEGER, minutes REAL, "
    f"{', '.join(f'{part} NUMERIC' for part in match_history.PEOPLE[3:])})",
    "CREATE INDEX IF NOT EXISTS by_rank ON players (rank, patch)",
    # Both teams every five minutes and who won, to check what a lead is worth.
    "CREATE TABLE IF NOT EXISTS leads (patch TEXT, rank TEXT, minute INTEGER, gold INTEGER, xp INTEGER, towers INTEGER, dragons INTEGER, "
    "chance INTEGER, win INTEGER)",
    # What everybody started with and bought on the first back: early_buys.py.
    "CREATE TABLE IF NOT EXISTS backs (patch TEXT, champion TEXT, role TEXT, rival TEXT, win INTEGER, start TEXT, buy TEXT, at INTEGER, spent INTEGER, "
    "died INTEGER)",
    "CREATE INDEX IF NOT EXISTS by_back ON backs (champion, role)",
)
BACK_PARTS = ("champion", "role", "rival", "win", "start", "buy", "at", "spent", "died")
BACKS_USED = 3000  # The newest ones of a champion.
PLAYER_PARTS = ("role", "champion", "win", "minutes", *match_history.PEOPLE[3:])
ALL_NUMBERS = "caught IS NOT NULL"  # Players that were read with every number. Older versions of the app knew fewer.


def database():
    db = sqlite3.connect(DATA_FILE, timeout=15)
    if db.execute("PRAGMA user_version").fetchone()[0] < DATA_VERSION:
        db.isolation_level = None
        db.execute("BEGIN IMMEDIATE")  # Only one part of the app does this at a time.
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version < DATA_VERSION:
            if version < 3:  # These players say nothing about objectives, early kills or their champion. They are read again.
                db.execute("DROP TABLE IF EXISTS players")
            for table in TABLES:
                db.execute(table)
            known = {row[1] for row in db.execute("PRAGMA table_info(players)")}
            for part in PLAYER_PARTS:
                if part not in known:  # The players stay. What was not known about them stays empty.
                    db.execute(f"ALTER TABLE players ADD COLUMN {part} NUMERIC")
            if version < 2:  # Files from before the lanes were counted get them from the saved builds.
                db.execute("INSERT INTO lanes SELECT role, champion, rival, patch, COUNT(*), SUM(win) FROM builds "
                           "GROUP BY role, champion, rival, patch")
            db.execute(f"PRAGMA user_version = {DATA_VERSION}")
        db.execute("COMMIT")
        db.isolation_level = ""
    return db


SHARED_TABLES = ("games", "builds", "lanes", "players", "backs")
SHARED_OVERLAP = .5  # When you have read so many of the shared games yourself, they are yours already, and yours count alone.


def have_games():
    return DATA_FILE.exists() or SHARED_FILE.exists()


def reading():
    """All saved games to read from: your own and the ones that everybody gets, as if they were in one file."""
    db = database()
    if SHARED_FILE.exists():
        try:
            db.execute("ATTACH ? AS shared", (str(SHARED_FILE),))
            theirs = db.execute("SELECT COUNT(*) FROM shared.games").fetchone()[0]
            both = db.execute("SELECT COUNT(*) FROM shared.games WHERE id IN (SELECT id FROM main.games)").fetchone()[0]
            if theirs and both < SHARED_OVERLAP * theirs:
                for table in SHARED_TABLES:
                    columns = ", ".join(row[1] for row in db.execute(f"PRAGMA shared.table_info({table})"))
                    if not columns:
                        continue  # Shared games from before this was saved.
                    number = ", rowid AS rowid" if table == "players" else ""
                    db.execute(f"CREATE TEMP VIEW {table} AS SELECT {columns}{number} FROM main.{table} UNION ALL "
                               f"SELECT {columns}{', -rowid AS rowid' if number else ''} FROM shared.{table}")
                db.commit()
        except sqlite3.DatabaseError:
            pass  # A broken file: your own games are enough.
    return db


def champion_average(champion, role, least=15):
    """What real players of exactly this champion reach in this role, or None when fewer than that many are saved."""
    if not have_games():
        return None
    with closing(reading()) as db:
        rows = db.execute(f"SELECT {', '.join(PLAYER_PARTS)} FROM players WHERE champion = ? AND role = ? AND {ALL_NUMBERS} LIMIT 3000",
                          (champion, role)).fetchall()
    if len(rows) < least:
        return None
    found = [dict(zip(PLAYER_PARTS, row)) for row in rows]
    return averages([ai_score.measures(p, p["minutes"]) for p in found])


def count_games(patch):
    """How many real games are saved for this patch."""
    if not have_games():
        return 0
    with closing(reading()) as db:
        return db.execute("SELECT COUNT(*) FROM games WHERE used = 1 AND patch = ?", (patch,)).fetchone()[0]


def games_of(champion, role, patch):
    """Return (games, patch) for one champion and role: this patch, or the newest one before it with enough games.

    With None as the role, the games of all roles come together.
    """
    if not have_games():
        return [], patch
    with closing(reading()) as db:
        where, who = "champion = ? AND role = ?", (champion.lower(), role)
        if role is None:
            where, who = "champion = ?", who[:1]
        counts = dict(db.execute(f"SELECT patch, COUNT(*) FROM builds WHERE {where} GROUP BY patch", who).fetchall())
        if counts.get(patch, 0) < item_logic.REAL_ENOUGH:
            older = [p for p, n in counts.items() if n >= item_logic.REAL_ENOUGH and patch_order(p) < patch_order(patch)]
            patch = max(older, key=patch_order) if older else patch
        found = db.execute(f"SELECT role, win, rival, rune, boots, items, enemies FROM builds WHERE {where} AND patch = ?",
                           (*who, patch)).fetchall()
    return [{"role": played, "win": bool(win), "rival": rival, "rune": rune, "boots": boots, "enemies": enemies.split(","),
             "items": [tuple(i) for i in json.loads(items)]} for played, win, rival, rune, boots, items, enemies in found], patch


def count_builds(patch):
    """How many builds of this patch are saved."""
    if not have_games():
        return 0
    with closing(reading()) as db:
        return db.execute("SELECT COUNT(*) FROM builds WHERE patch = ?", (patch,)).fetchone()[0]


def backs_of(champions, role):
    """The newest first backs of these champions in this role."""
    if not have_games() or not champions:
        return []
    with closing(reading()) as db:
        rows = db.execute(f"SELECT {', '.join(BACK_PARTS)} FROM backs WHERE role = ? AND champion IN ({', '.join('?' * len(champions))}) "
                          "ORDER BY patch DESC LIMIT ?", (role, *champions, BACKS_USED)).fetchall()
    found = [dict(zip(BACK_PARTS, row)) for row in rows]
    return [{**b, "start": json.loads(b["start"]), "buy": json.loads(b["buy"])} for b in found]


def by_patch(champion, role):
    """{patch: (games, wins, {first item: games})} for one champion in this role, to see what a patch changed."""
    if not have_games():
        return {}
    with closing(reading()) as db:
        rows = db.execute("SELECT patch, win, items FROM builds WHERE champion = ? AND role = ?", (champion, role)).fetchall()
    found = {}
    for patch, win, items in rows:
        games, wins, first = found.get(patch, (0, 0, {}))
        items = json.loads(items)
        if items:
            first[items[0][0]] = first.get(items[0][0], 0) + 1
        found[patch] = games + 1, wins + bool(win), first
    return found


def item_orders(games, length):
    """Return (orders, games that got this far). An order is (items, games, wins). The best one is first.

    Only players who finished at least this many items are compared with each other. Orders with few games are pulled
    towards the average, so a few lucky games cannot win.
    """
    far = [g for g in games if len(g["items"]) >= length]
    if not far:
        return [], 0
    average, counted = sum(g["win"] for g in far) / len(far), {}
    for g in far:
        entry = counted.setdefault(tuple(i[0] for i in g["items"][:length]), [0, 0])
        entry[0] += 1
        entry[1] += g["win"]
    orders = [(items, n, wins) for items, (n, wins) in counted.items()]
    enough = [o for o in orders if o[1] >= ORDER_ENOUGH]
    enough.sort(key=lambda o: (-(o[2] + ORDER_PULL * average) / (o[1] + ORDER_PULL), -o[1]))
    rest = sorted((o for o in orders if o[1] < ORDER_ENOUGH), key=lambda o: (-o[1], -o[2]))
    return enough + rest, len(far)


def lane_results(role):
    """{(champion, opponent): (games, wins)} for everyone in this role."""
    if not role or not have_games():
        return {}
    with closing(reading()) as db:
        found = db.execute("SELECT champion, rival, SUM(games), SUM(wins) FROM lanes WHERE role = ? "
                           "GROUP BY champion, rival", (role,)).fetchall()
    return {(champion, rival): (games, wins) for champion, rival, games, wins in found}


def roles_played():
    """{champion: {role: games}}: how often every champion was played in each role."""
    if not have_games():
        return {}
    found = {}
    with closing(reading()) as db:
        for champion, role, games in db.execute("SELECT champion, role, SUM(games) FROM lanes GROUP BY champion, role"):
            found.setdefault(champion, {})[role] = games
    return found


def standard_games(patch, where=ALL_NUMBERS):
    """{rank: games} that were read for the AI score."""
    if not have_games():
        return {}
    with closing(reading()) as db:
        return {rank: rows // 10 for rank, rows in
                db.execute(f"SELECT rank, COUNT(*) FROM players WHERE patch = ? AND {where} GROUP BY rank", (patch,))}


def players_of(rank, role=None):
    """{(role, type of champion): [the numbers of one player, ...]} of the newest saved games of one rank, and how many games.

    With a role also players that were read by an older version of the app, with fewer numbers.
    """
    if not rank or not have_games():
        return {}, 0
    where, who, each = (f"rank = ? AND {ALL_NUMBERS}", (rank,), 10) if role is None else ("rank = ? AND role = ?", (rank, role), 2)
    with closing(reading()) as db:
        rows = db.execute(f"SELECT {', '.join(PLAYER_PARTS)} FROM players WHERE {where} ORDER BY rowid DESC LIMIT ?",
                          (*who, each * STANDARD_USED)).fetchall()
    found = {}
    for row in rows:
        p = dict(zip(PLAYER_PARTS, row))
        found.setdefault((p["role"], ai_score.type_of(p["champion"])), []).append(
            {**ai_score.measures(p, p["minutes"]), "champion": p["champion"]})
    return found, len(rows) // each


def neighbours(rank):
    """The other ranks, the closest ones first. The better one comes before the weaker one."""
    place = ALL_RANKS.index(rank)
    return sorted((r for r in ALL_RANKS if r != rank), key=lambda r: (abs(ALL_RANKS.index(r) - place), -ALL_RANKS.index(r)))


def standards(rank):
    """Real players of this rank, and of the rank above, in every role and with every type of champion.

    None when too few games of this rank are read. See ai_score.py for how they are used.
    """
    if not rank or games_per_rank(ALL_NUMBERS).get(rank, 0) < STANDARD_ENOUGH:
        return None
    found = {r: players_of(r) for r in ALL_RANKS}
    above, same = rank_above(rank), {}
    for players, _ in found.values():  # What a champion can do hardly depends on the rank.
        for (role, _), some in players.items():
            for p in some:
                same.setdefault((role, p["champion"]), []).append(p)
    if above and found[above][1] < STANDARD_ENOUGH:
        above = None

    def groups(first):
        others = [r for r in neighbours(first) if found[r][1] >= STANDARD_ENOUGH]
        return ai_score.make_groups([(r, found[r][0]) for r in (first, *others)], same)

    return {"rank": rank, "above": above, "games": found[rank][1], "above_games": found[above][1] if above else 0,
            "groups": groups(rank), "targets": groups(above) if above else {}}


def average_player(rank, role):
    """What players of one rank reach on average in one role: {"rank", "games", "means": {type of champion: numbers}}.

    A type that hardly anybody plays there gets the average of the whole role. None when too few games are read.
    """
    if games_per_rank().get(rank, 0) < STANDARD_ENOUGH:
        return None
    found, games = players_of(rank, role)
    everyone = averages([p for some in found.values() for p in some])
    return {"rank": rank, "games": games, "means": {
        kind: averages(found.get((role, kind), ())) if len(found.get((role, kind), ())) >= TYPE_ENOUGH else everyone
        for kind in ai_score.TYPES}}


def averages(players):
    parts = {part for p in players for part in p} - {"champion"}
    return {part: sum(values) / len(values) for part in parts if (values := [p[part] for p in players if part in p])}


def games_per_rank(where="1"):
    """{rank: games} that a comparison with this rank can use. With ALL_NUMBERS only the ones for the AI score."""
    if not have_games():
        return {}
    with closing(reading()) as db:
        return {rank: min(STANDARD_USED, rows // 10) for rank, rows in
                db.execute(f"SELECT rank, COUNT(*) FROM players WHERE {where} GROUP BY rank")}


def save_game(match_id, patch, builds=(), players=(), rank=None, leads=(), backs=()):
    """Save one game. A game without rows is only remembered, so it is not read again. Returns True when it was new.

    With a rank the numbers of the players are kept for the AI score. Who won each lane is always counted.
    """
    rows = builds or players
    with closing(database()) as db, db:
        if not db.execute("INSERT OR IGNORE INTO games VALUES (?, ?, ?)", (match_id, patch, int(bool(rows)))).rowcount:
            return False
        if builds:
            db.executemany("INSERT INTO builds VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", [
                (patch, r["champion"], r["role"], int(r["win"]), r["rival"], r["rune"], r["boots"],
                 json.dumps(r["items"]), ",".join(r["enemies"])) for r in builds])
        if players and rank:
            db.executemany(f"INSERT INTO players (patch, rank, {', '.join(PLAYER_PARTS)}) VALUES (?, ?{', ?' * len(PLAYER_PARTS)})",
                           [(patch, rank, *(p[part] for part in PLAYER_PARTS)) for p in players])
            db.executemany("INSERT INTO leads VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", [(patch, rank, *row) for row in leads])
        db.executemany("INSERT INTO backs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", [(patch, *(b[part] for part in BACK_PARTS)) for b in backs])
        db.executemany("INSERT INTO lanes VALUES (?, ?, ?, ?, 1, ?) ON CONFLICT (role, champion, rival, patch) "
                       "DO UPDATE SET games = games + 1, wins = wins + excluded.wins",
                       [(r["role"], r["champion"], r["rival"], patch, int(r["win"])) for r in rows])
    return True


def forget_old(patch):
    """Keep this patch and the two before it, so the file stays small."""
    with closing(database()) as db:
        known = sorted({p for p, in db.execute("SELECT DISTINCT patch FROM games")}, key=patch_order)
        old = [p for p in known if patch_order(p) < patch_order(patch)][:-2]
        with db:
            for gone in old:
                for table in ("games", "builds", "lanes", "players", "leads", "backs"):
                    db.execute(f"DELETE FROM {table} WHERE patch = ?", (gone,))
        if old:
            try:
                db.execute("VACUUM")  # Gives the space back to the PC.
            except sqlite3.OperationalError:
                pass  # Another part of the app is reading right now. The space is used again anyway.


# ---------- Reading one game ----------

def finished_items(items):
    """The numbers of all finished items on Summoner's Rift."""
    return {int(i) for i, item in items.items()
            if item["gold"] >= FINISHED_PRICE and not item["boots"] and "11" in item["maps"]}


def read_players(match, timeline, by_number):
    """The ten players of one game with their numbers, and the lead of the blue team every five minutes.

    Both are empty when something important is missing.
    """
    info = match["info"]
    if len(info["participants"]) != 10 or not all(ROLES.get(p.get("teamPosition")) for p in info["participants"]):
        return [], []
    players, story = match_history.read_people(match_history.from_riot(match)[0], by_number, timeline["info"])
    for p in players:
        rivals = [q for q in players if q["role"] == p["role"] and q["team"] != p["team"]]
        if len(rivals) != 1 or p["champion"] == "?":
            return [], []
        p["rival"], p["minutes"] = rivals[0]["champion"], round(info["gameDuration"] / 60, 2)
    won = next((p["win"] for p in players if p["team"] == 100), False)
    return players, [(*row, int(won)) for row in story.leads()] if story else []


def read_backs(timeline, players, items):
    """What the ten players started with and bought on their first back, as rows for the table "backs"."""
    found = early_buys.read(timeline, items)
    return [{"champion": p["champion"], "role": p["role"], "rival": p["rival"], "win": int(p["win"]), "start": json.dumps(back["start"]),
             "buy": json.dumps(back["buy"]), "at": back["at"], "spent": back["spent"], "died": int(back["died"])}
            for p in players for back in [found.get(p["number"])] if back]


def read_game(match, timeline, items, by_number):
    """Turn a game into ten small rows with what each player built. Returns [] when something important is missing."""
    people = {p["participantId"]: p for p in match["info"]["participants"]}
    role = {i: ROLES.get(p.get("teamPosition")) for i, p in people.items()}
    champion = {i: by_number.get(p["championId"]) for i, p in people.items()}
    if len(people) != 10 or not all(role.values()) or not all(champion.values()):
        return []
    rival = {i: next((j for j in people if role[j] == role[i] and people[j]["teamId"] != people[i]["teamId"]), None)
             for i in people}
    if not all(rival.values()):
        return []

    finished = finished_items(items)
    built = {i: [] for i in people}
    score = {i: [0, 0, 0] for i in people}
    strength = {i: 800 for i in people}  # Everyone starts with 500 gold at level 1.
    for frame in timeline["info"]["frames"]:
        # The events of a frame happen before its picture of the players, so they are compared with the one before.
        for event in sorted(frame.get("events", []), key=lambda e: e.get("timestamp", 0)):
            kind, who = event.get("type"), event.get("participantId")
            if kind == "ITEM_PURCHASED" and event.get("itemId") in finished and who in people:
                level = item_logic.lane_level(strength[who], strength[rival[who]])
                built[who].append((event["itemId"], round(event["timestamp"] / 60000, 1), (level > 0) - (level < 0)))
            elif kind == "ITEM_UNDO" and who in people and built[who] and built[who][-1][0] == event.get("beforeId"):
                built[who].pop()
            elif kind == "CHAMPION_KILL":
                for person, place in ((event.get("killerId"), 0), (event.get("victimId"), 1),
                                      *((helper, 2) for helper in event.get("assistingParticipantIds") or [])):
                    if person in score:
                        score[person][place] += 1
        for number, now in (frame.get("participantFrames") or {}).items():
            i = int(number)
            if i in people:
                kills, deaths, assists = score[i]
                creeps = now.get("minionsKilled", 0) + now.get("jungleMinionsKilled", 0)
                strength[i] = (now.get("totalGold", 0) + 300 * now.get("level", 1) + 5 * creeps
                               + 150 * kills - 100 * deaths + 75 * assists)

    rows = []
    for i, p in people.items():
        once = {}
        for item in built[i]:
            once.setdefault(item[0], item)  # An item that was sold and bought again counts once.
        owned = [p.get(f"item{n}", 0) for n in range(7)] + [p.get("roleBoundItem", 0)]
        boots = next((n for n in owned if items.get(str(n), {}).get("boots") and n not in (1001, 2422)), 0)  # Not the free ones.
        styles = (p.get("perks") or {}).get("styles") or [{}]
        rune = ((styles[0].get("selections") or [{}])[0]).get("perk", 0)
        rows.append({
            "champion": champion[i], "role": role[i], "win": bool(p["win"]), "rival": champion[rival[i]], "rune": rune,
            "boots": item_logic.BOOT_UPGRADES.get(boots, boots),
            "items": list(once.values()),
            "enemies": [champion[j] for j in people if people[j]["teamId"] != p["teamId"]]})
    return rows


# ---------- Reading many games ----------

class Source:
    """One rank whose games are read."""

    def __init__(self, server, rank):
        self.server, self.rank = server, rank
        self.players, self.waiting = deque(), deque()


class Reader(threading.Thread):
    """Reads real games in the background: slowly, and never while you play.

    my_rank() returns your rank like "Gold", and wanted() the rank you want to be compared with, or None. who() returns your
    (name, tag, region) while League is open, known() the numbers of your games that are complete, and
    found(match, timeline, id, left) takes one of your games.
    """

    def __init__(self, info, is_busy, on_error=None, my_rank=lambda: None, who=lambda: None, known=lambda: (), found=None,
                 wanted=lambda: None):
        super().__init__(daemon=True)
        self.items, self.champions = info["items"], info["champions"]
        self.patch = short_patch(info["patch"])
        self.by_number = {int(c["number"]): key for key, c in self.champions.items()}
        self.is_busy, self.on_error = is_busy, on_error
        self.my_rank, self.who, self.known, self.found, self.wanted = my_rank, who, known, found, wanted
        self.reading, self.closed = threading.Event(), threading.Event()
        self.note, self.key, self.server, self.rank = "", "", "EU West", next(iter(RANKS))
        self.sources, self.turn, self.next_request = {}, 0, 0
        self.since = int(time.time()) - DAYS_BACK * 86400
        self.games, self.refused, self.standard, self.with_players = 0, 0, {}, 0
        self.own_waiting, self.own_seen, self.own_time, self.own_left = deque(), set(), 0, 0
        self.own_name, self.own_id, self.own_area = None, None, None

    # ----- For the window -----

    def begin(self, key, server, rank):
        self.key, self.server, self.rank, self.refused = key, server, rank, 0
        self.own_time = 0
        self.note = "Starting..."
        self.reading.set()

    def pause(self, note="Stopped. Your games are saved."):
        self.reading.clear()
        self.note = note

    def close(self):
        self.closed.set()
        self.reading.set()

    def count_again(self):
        """New games arrived from outside."""
        self.games, self.standard = count_games(self.patch), standard_games(self.patch)
        self.with_players = sum(standard_games(self.patch, "1").values())

    def other_account(self):
        """You use another League account now, so other games are your own."""
        self.own_waiting.clear()
        self.own_seen.clear()
        self.own_left, self.own_time = 0, 0

    def look_again(self):
        """A match just ended. Riot needs a moment until it lists the game."""
        self.own_time = time.time() + 60

    def only_for_items(self):
        """Saved games without the numbers of every player: an older version of the app read them, or there are enough already."""
        return max(0, self.games - self.with_players)

    def say(self, text):
        if self.reading.is_set():
            self.note = text

    # ----- In the background -----

    def run(self):
        try:
            if have_games():
                forget_old(self.patch)
                self.count_again()
        except sqlite3.Error as error:
            self.note = f"Could not open the saved games - {error}"
        while True:
            self.reading.wait()
            if self.closed.is_set():
                return  # close() sets both, so this is always reached.
            if self.is_busy():
                self.say("Waiting while you play.")
                self.closed.wait(5)
                continue
            try:
                self.step()
                self.refused = 0
            except Closing:
                return
            except Refused as answer:
                self.refused += 1
                if self.refused >= REFUSALS:
                    self.pause(f"Riot does not accept this key ({answer}). Free keys end after 24 hours. Click Regenerate "
                               "API Key on Riot's page, copy the new key and paste it here. Your saved games stay.")
                else:  # The refused player or game is skipped.
                    self.say(f"Riot refused one request ({answer}). Going on in {REFUSAL_WAIT} seconds, "
                             f"try {self.refused + 1} of {REFUSALS}.")
                    self.closed.wait(REFUSAL_WAIT)
            except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError, EOFError) as error:
                self.say(f"Riot did not answer ({getattr(error, 'reason', None) or error}). Trying again in 30 seconds.")
                self.closed.wait(30)
            except Exception as error:  # Show the problem instead of silently stopping.
                if self.on_error:
                    self.on_error(type(error), error, error.__traceback__)
                self.pause(f"Stopped because of a problem - {type(error).__name__}: {error}")

    def step(self):
        """One small piece of work: find players, find their games, or read one game. Your own games come first."""
        if self.step_own():
            return
        if self.games >= MOST_GAMES:
            self.say(f"That is enough for this patch: the app stops at {MOST_GAMES:,} games, so the file stays small.")
            self.closed.wait(30)
            return
        source = self.choose()
        if source.waiting:
            self.read_one(source, source.waiting.popleft())
        elif source.players:
            self.find_games(source, source.players.popleft())
        else:
            self.find_players(source)

    def choose(self):
        """Whose games to read next. First a few of every rank you are compared with, then more of each, then all in turn.

        The rank you chose for the comparison always comes first, because you are waiting for it.
        """
        mine = self.my_rank()
        first = dict.fromkeys(r for r in (self.wanted(), mine, rank_above(mine), *reversed(HIGH_RANKS)) if r)
        for enough in (STANDARD_ENOUGH, STANDARD_GAMES):
            for rank in first:
                if self.standard.get(rank, 0) < enough:
                    return self.source(rank)
        # Two of three games are from the ranks the items are learned from.
        self.turn += 1
        learn, rest = RANKS[self.rank], [r for r in first if r not in RANKS[self.rank]]
        some = rest if rest and self.turn % 3 == 0 else learn
        return self.source(some[self.turn // 3 % len(some) if some is rest else self.turn % len(some)])

    def source(self, rank):
        key = (self.server, rank)
        if key not in self.sources:
            self.sources[key] = Source(*key)
        return self.sources[key]

    def ask(self, server, path):
        """Read one thing from Riot. Returns None when it does not exist."""
        while not self.closed.is_set():
            if self.closed.wait(max(0, self.next_request - time.time())):
                break
            self.next_request = time.time() + SECONDS_BETWEEN
            request = urllib.request.Request(ADDRESS.format(server) + path, headers={
                "X-Riot-Token": self.key, "Accept-Encoding": "gzip", "User-Agent": "First-Back/1.0 (personal use)"})
            try:
                with urllib.request.urlopen(request, timeout=20) as reply:
                    body = reply.read()
                    if reply.headers.get("Content-Encoding") == "gzip":
                        body = gzip.decompress(body)
                    return json.loads(body)
            except urllib.error.HTTPError as error:
                if error.code in (401, 403):
                    raise Refused(f"{error.code} {error.reason}") from None
                if error.code == 404:
                    return None
                if error.code != 429:
                    raise
                seconds = min(300, int(error.headers.get("Retry-After") or 10)) + 1
                self.say(f"Riot asks us to wait {seconds} seconds.")
                self.next_request = time.time() + seconds
        raise Closing

    def find_players(self, source):
        self.say(f"Looking for players: {source.server}, {source.rank}...")
        server = SERVERS[source.server][0]
        if source.rank == ALL_RANKS[-1]:
            found = [self.ask(server, f"/lol/league/v4/{group}leagues/by-queue/RANKED_SOLO_5x5")
                     for group in ("challenger", "grandmaster", "master")]
            people = [entry["puuid"] for league in found if league for entry in league["entries"]]
        else:
            path = f"/lol/league/v4/entries/RANKED_SOLO_5x5/{source.rank.upper()}/{random.choice(('I', 'II', 'III', 'IV'))}"
            listed = self.ask(server, f"{path}?page={random.randint(1, 8)}") or self.ask(server, f"{path}?page=1") or []
            people = [entry["puuid"] for entry in listed]
        random.shuffle(people)
        source.players.extend(people)
        if not people:
            self.say("No players found there right now. Trying again in 30 seconds.")
            self.closed.wait(30)

    def find_games(self, source, player):
        # At first only a few games per player are read, so the averages come from many different players.
        most = 5 if self.standard.get(source.rank, 0) < STANDARD_GAMES else 20
        found = self.ask(SERVERS[source.server][1], f"/lol/match/v5/matches/by-puuid/{player}/ids?queue={RANKED_SOLO}"
                                                    f"&startTime={self.since}&count={most}") or []
        with closing(reading()) as db:
            source.waiting.extend(i for i in found if i not in source.waiting
                                  and not db.execute("SELECT 1 FROM games WHERE id = ?", (i,)).fetchone())

    def read_one(self, source, match_id):
        where = SERVERS[source.server][1]
        path = f"/lol/match/v5/matches/{match_id}"
        match = self.ask(where, path)
        info = (match or {}).get("info") or {}
        patch, new = short_patch(info.get("gameVersion")), False
        if info and patch_order(patch) < patch_order(self.patch):
            # Older patch: skip it, and do not ask for games this old again.
            self.since = max(self.since, int(info.get("gameCreation", 0) / 1000))
            source.waiting.clear()
            save_game(match_id, patch)
            return
        good = (info.get("queueId") == RANKED_SOLO and info.get("gameDuration", 0) >= SHORTEST_GAME
                and len(info.get("participants") or []) == 10)
        timeline = self.ask(where, path + "/timeline") if good else None
        if timeline:
            counts = self.standard.get(source.rank, 0) < STANDARD_MOST
            players, leads = read_players(match, timeline, self.by_number)
            rows = read_game(match, timeline, self.items, self.by_number) if source.rank in RANKS[self.rank] else []
            new = save_game(match_id, patch, rows, players, source.rank if counts else None, leads,
                            read_backs(timeline, players, self.items)) and bool(players)
            if new and counts and patch == self.patch:
                self.standard[source.rank] = self.standard.get(source.rank, 0) + 1
                self.with_players += 1
        else:
            save_game(match_id, patch)
        if new and patch == self.patch:
            self.games += 1
        done = self.standard.get(source.rank, 0)
        self.say(f"Reading {source.rank}: {done} of {STANDARD_GAMES} games to compare you with."
                 if done < STANDARD_GAMES else f"Reading {source.rank}, {source.server}.")

    # ----- Your own games -----

    def step_own(self):
        """Read one of your own games. Returns False when there is nothing to do."""
        if not self.found:
            return False
        try:
            if self.own_waiting:
                self.read_own(self.own_waiting.popleft())
                return True
            return time.time() >= self.own_time and self.find_own()
        except Refused:
            # Maybe the key may not look for single players. If it does not work at all, the next request shows it.
            self.own_waiting.clear()
            self.own_time = time.time() + OWN_WAIT
            return True
        finally:
            self.own_left = len(self.own_waiting)

    def find_own(self):
        """Ask Riot for the list of your games. Your name comes from the open League client and is not saved."""
        who = self.who()
        self.own_time = time.time() + (OWN_WAIT if who else 60)
        if not who:
            return False
        if who != self.own_name:
            name, tag, region = who
            self.own_area = REGIONS.get(region.upper(), "sea")
            account = self.ask("asia" if self.own_area == "sea" else self.own_area, "/riot/account/v1/accounts/by-riot-id/"
                               f"{urllib.parse.quote(name, safe='')}/{urllib.parse.quote(tag, safe='')}")
            self.own_name, self.own_id = who, (account or {}).get("puuid")
        if self.own_id:
            listed = self.ask(self.own_area, f"/lol/match/v5/matches/by-puuid/{self.own_id}/ids?start=0&count={OWN_GAMES}") or []
            done = set(self.known()) | self.own_seen
            self.own_waiting.extend(i for i in listed if int(i.rpartition("_")[2]) not in done)
        return True

    def read_own(self, match_id):
        self.say(f"Reading your own games: {len(self.own_waiting) + 1} left.")
        self.own_seen.add(int(match_id.rpartition("_")[2]))
        path = f"/lol/match/v5/matches/{match_id}"
        match, timeline = self.ask(self.own_area, path), None
        info = (match or {}).get("info") or {}
        if info.get("queueId") in match_history.QUEUES and info.get("gameDuration", 0) >= 300:  # No other modes, no remakes.
            timeline = self.ask(self.own_area, path + "/timeline")
        self.found(match, timeline, self.own_id, len(self.own_waiting))
