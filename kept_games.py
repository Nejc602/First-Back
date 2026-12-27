"""Keeps what Riot told about your own games in the folder "games", so a better score can be worked out later without asking again.

The names and ids of all players are removed first, and what the app does not need. One game takes about 40 KB.
"""

import gzip
import json
import zlib
from pathlib import Path

FOLDER = Path(__file__).resolve().parent / "games"
WHO = {"puuid", "riotIdGameName", "riotIdTagline", "riotIdName", "summonerName", "summonerId", "profileIcon", "summonerLevel"}
NOT_NEEDED = {"ITEM_DESTROYED"}  # Events.
PER_MINUTE = ("participantId", "level", "xp", "totalGold", "currentGold", "minionsKilled", "jungleMinionsKilled", "position",
              "timeEnemySpentControlled")


def place(number):
    return FOLDER / f"{number}.json.gz"


def numbers():
    """The numbers of all games that are kept."""
    return {int(p.name.split(".")[0]) for p in FOLDER.glob("*.json.gz") if p.name.split(".")[0].isdigit()}


def save(match, timeline, mine):
    """Keep one game. mine is your number in it, from 1 to 10. Nothing happens when it cannot be written."""
    info, minutes = match["info"], timeline["info"]
    people = [{k: v for k, v in p.items() if k not in WHO} for p in info["participants"]]
    frames = [{"timestamp": f.get("timestamp"), "events": [e for e in f.get("events") or [] if e.get("type") not in NOT_NEEDED],
               "participantFrames": {n: {k: p.get(k) for k in PER_MINUTE if k in p} for n, p in (f.get("participantFrames") or {}).items()}}
              for f in minutes.get("frames") or []]
    data = {"mine": mine, "match": {"info": {**info, "participants": people}}, "timeline": {"info": {"frames": frames}}}
    try:
        FOLDER.mkdir(exist_ok=True)
        new = place(info["gameId"]).with_suffix(".new")
        new.write_bytes(gzip.compress(json.dumps(data, separators=(",", ":")).encode(), 6))
        new.replace(place(info["gameId"]))
    except OSError:
        pass  # The game is read from Riot again when it is needed.


def load(number):
    """(match, timeline, your number) of a game that is kept, or None."""
    try:
        data = json.loads(gzip.decompress(place(number).read_bytes()))
        return data["match"], data["timeline"], data["mine"]
    except FileNotFoundError:
        return None
    except (OSError, EOFError, ValueError, KeyError, zlib.error):
        forget_one(number)  # Broken. The game is read from Riot again.
        return None


def forget_one(number):
    try:
        place(number).unlink()
    except OSError:
        pass


def forget(keep):
    """Remove the games that are not in the match history any more."""
    for number in numbers() - set(keep):
        forget_one(number)
