"""One profile for every League account that you use on this PC.

Each account has its own folder in "profiles": the match history, the rank, the progress reports, the kept games and your choices
(champions, goal, the rank you compare with). The app opens the right one by itself when you sign in to League. The folder is named
after a number that is made from the account, and only your own name is saved, so you can tell your accounts apart.

The first time, everything that was saved before goes to the account it belongs to. A copy stays in "profiles/before".
"""

import hashlib
import json
import shutil
import time

import kept_games
import match_history
import progress

CHOICES = ("mains", "goal", "goals_done", "compare", "celebrated", "paused")  # The settings that every account has for itself.
MAIN_SHARE = .5  # An account owns the old games when this share of the newest ones is in its own list.
LEFT = "unclaimed"  # Old games of another account, until you sign in to it.
home = None  # The folder of the app.
active = None  # The profile that is open. None: League was never open since there are profiles.
known = {}  # {profile: {"name", "tag", "used"}}


def number_of(puuid):
    return hashlib.sha256(puuid.encode()).hexdigest()[:16]


def begin():
    """Open the profile that was open the last time. Call this before anything is loaded."""
    global home, active, known
    now = match_history.SAVE_FILE.parent
    home, active, known = now.parent.parent if now.parent.name == "profiles" else now, None, {}
    try:
        saved = json.loads((home / "profiles" / "profiles.json").read_text(encoding="utf-8"))
        known = {str(k): {"name": str(v["name"]), "tag": str(v["tag"]), "used": int(v["used"])} for k, v in saved["all"].items()
                 if (home / "profiles" / str(k)).is_dir()}
        last = saved.get("last")
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        last = None
    if last in known:
        use(last)


def folder(number):
    return home / "profiles" / number


def use(number):
    """From now on everything is loaded from this profile and saved in it."""
    global active
    place = folder(number)
    place.mkdir(parents=True, exist_ok=True)
    match_history.SAVE_FILE, match_history.RANK_FILE = place / "match_history.json", place / "rank_history.json"
    progress.SAVE_FILE, kept_games.FOLDER = place / "progress.json", place / "games"
    active = number
    known[number]["used"] = int(time.time())
    write_list()


def write_list():
    match_history.write_file(home / "profiles" / "profiles.json", json.dumps({"last": active, "all": known}, indent=1))


def name(number):
    found = known.get(number)
    return f"{found['name']}#{found['tag']}" if found else None


def read(path, usual):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return usual


def choices(number=None):
    """What was chosen in this profile, as it was saved."""
    found = read(folder(number or active) / "choices.json", {})
    return found if isinstance(found, dict) else {}


def save_choices(settings):
    if active:
        match_history.write_file(folder(active) / "choices.json", json.dumps({part: settings[part] for part in CHOICES}, indent=1))


def summary(number):
    """What the page Profile shows about a profile that is not open: {"games", "wins", "rank", "main"}."""
    games = read(folder(number) / "match_history.json", {}).get("games") or []
    rows = read(folder(number) / "rank_history.json", {})
    row = next((r for r in rows.values() if r), None)
    played = [g["champion"] for g in games]
    return {"games": len(games), "wins": sum(bool(g["win"]) for g in games), "rank": row[-1]["rank"] if row else None,
            "main": max(sorted(set(played)), key=played.count) if played else None}


# ---------- A new account ----------

def sign_in(account, listed, settings):
    """Open the profile of this account, and make it when it is new. listed: [(game, when), ...] from the League client."""
    number, new = account["id"], account["id"] not in known
    if new:
        folder(number).mkdir(parents=True, exist_ok=True)
        claim(number, listed, settings)
    known[number] = {**known.get(number, {"used": 0}), "name": account["name"], "tag": account["tag"]}
    use(number)
    return new


def old_place():
    """Where games without an owner are: (folder, first), or None. first: they are from before there were profiles."""
    left = home / "profiles" / LEFT
    if left.is_dir():
        return left, False
    return None if known or not any((home / n.name).exists() for n in own_files(home)) else (home, True)


def own_files(place):
    """The match history, the ranks and the reports in this folder. The names are the ones that the app uses right now."""
    if place == home and not active:
        return match_history.SAVE_FILE, match_history.RANK_FILE, progress.SAVE_FILE
    return place / "match_history.json", place / "rank_history.json", place / "progress.json"


def claim(number, listed, settings):
    """Give a new profile what belongs to it from the old games. What is not its own waits for the other account."""
    mine, found = folder(number), old_place()
    write = match_history.write_file
    # A new account begins empty. The app takes the champions it really plays until you choose some.
    choices_now = {"mains": {}, "goal": None, "goals_done": [], "compare": None, "celebrated": {}, "paused": None}
    if found:
        place, first = found
        files, kept = own_files(place), kept_games.FOLDER if first else place / "games"
        games = read(files[0], {}).get("games") or []
        ranks, ids = read(files[1], {}), {i for i, _ in listed}
        start = min((when for _, when in listed), default=0)
        inside = [g for g in games if listed and (g["when"] > start + 600_000 or g["id"] in ids)]
        # Until the main account was here, its choices wait next to its games.
        waiting = {part: settings[part] for part in CHOICES} if first else read(place / "choices.json", None)
        main = bool(waiting) and (not inside or sum(g["id"] in ids for g in inside) >= MAIN_SHARE * len(inside))
        older = {g["id"] for g in games if g not in inside} if main else set()
        own, rest = [g for g in games if g["id"] in ids | older], [g for g in games if g["id"] not in ids | older]
        if first:
            backup = home / "profiles" / "before"
            backup.mkdir(exist_ok=True)
            for file in files:
                if file.exists():
                    shutil.copy2(file, backup / file.name)
        my_ranks, left_ranks = {}, {}
        for mode, row in ranks.items():
            took = one_account(row) if main else row if own and not waiting else []
            my_ranks[mode], left_ranks[mode] = took, [r for r in row if r not in took]
        if main and not rest and files[2].exists():
            write(mine / "progress.json", files[2].read_text(encoding="utf-8"))
        elif own:  # The reports are made again without the games of the other account. None of them is new.
            fresh = {"blocks": [], "seen": 0}
            progress.update(fresh, own)
            fresh["seen"] = len(fresh["blocks"])
            write(mine / "progress.json", json.dumps(fresh))
        write(mine / "match_history.json", json.dumps({"format": match_history.SAVE_FORMAT, "games": own}))
        write(mine / "rank_history.json", json.dumps(my_ranks))
        if main:
            choices_now = waiting
        wanted = home / "profiles" / LEFT
        for part, some in ((mine / "games", own), (wanted / "games", rest)):
            for g in some:
                file = kept / f"{g['id']}.json.gz"
                if file.exists() and file.parent != part:
                    part.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(file), str(part / file.name))
        if rest or waiting and not main:
            wanted.mkdir(exist_ok=True)
            write(wanted / "match_history.json", json.dumps({"format": match_history.SAVE_FORMAT, "games": rest}))
            write(wanted / "rank_history.json", json.dumps(left_ranks))
            if waiting and not main:
                write(wanted / "choices.json", json.dumps(waiting))
            else:
                (wanted / "choices.json").unlink(missing_ok=True)
        elif wanted.is_dir():
            shutil.rmtree(wanted, ignore_errors=True)
        if first:
            for file in files:
                file.unlink(missing_ok=True)
    write(mine / "choices.json", json.dumps(choices_now, indent=1))


def one_account(row):
    """The longest line of ranks that one account can have: wins and losses never go down, and LP only moves with games."""
    best = []
    for n, now in enumerate(row):
        before = max((best[k] for k in range(n) if follows(row[k], now)), key=len, default=[])
        best.append([*before, now])
    return max(best, key=len, default=[])


def follows(old, new):
    games = new["wins"] + new["losses"] - old["wins"] - old["losses"]
    return new["wins"] >= old["wins"] and new["losses"] >= old["losses"] and abs(new["points"] - old["points"]) <= 80 * games + 60
