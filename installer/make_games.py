"""Puts the real games that First Back has read on this PC into the folder "data", so everybody gets them. upload.cmd starts it.

There are no names, no ids of players and no key in them: what was built, who won each lane, and the numbers of the players.
shared.py in every First Back downloads the file by itself, also without a new version of the app.

Usage: python installer/make_games.py [PATH_TO_REAL_GAMES_DB]
"""

import gzip
import hashlib
import json
import sqlite3
import sys
import time
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import real_games  # noqa: E402
import shared  # noqa: E402

PLAYERS = 3000  # So many players of every rank, which is 300 games. That is enough for a comparison.
MOST = 60_000  # Games of the newest patch. More would make the download too big.
BEFORE = 10_000  # Games of the patch before.
BACKS = 200_000  # First backs of a patch, which is 20,000 games.
WORTH_IT = 300  # So many more games than on GitHub are needed for a new upload.


def about():
    """What is in the folder "data" already, or {}."""
    try:
        return json.loads((ROOT / "data" / "games.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def count(file):
    """(newest patch, games of it) in this database."""
    with closing(sqlite3.connect(f"file:{Path(file).as_posix()}?mode=ro", uri=True)) as db:
        found = dict(db.execute("SELECT patch, COUNT(*) FROM games WHERE used = 1 GROUP BY patch"))
    patch = max(found, key=real_games.patch_order, default="")
    return patch, found.get(patch, 0)


def is_better(file):
    """True when this PC has clearly more games than GitHub, or a newer patch. So nobody replaces many games with a few."""
    (patch, games), old = count(file), about()
    old_patch = real_games.patch_order(old.get("patch") or "")
    now = real_games.patch_order(patch)
    return bool(games >= WORTH_IT and (now > old_patch or now == old_patch and games >= old.get("games", 0) + WORTH_IT))


def collect(file):
    found = {table: ([], []) for table in shared.TABLES}
    with closing(sqlite3.connect(f"file:{Path(file).as_posix()}?mode=ro", uri=True)) as db:
        counts = dict(db.execute("SELECT patch, COUNT(*) FROM games WHERE used = 1 GROUP BY patch"))
        patches = sorted(counts, key=real_games.patch_order, reverse=True)
        patches = patches[:2]  # The patch before comes along, to see what the new one changed.
        for table in ("games", "builds", "lanes", "backs"):
            columns, rows = [row[1] for row in db.execute(f"PRAGMA table_info({table})")], []
            for n, patch in enumerate(patches):
                most = BACKS if table == "backs" else (MOST if n == 0 else BEFORE) * (10 if table == "builds" else 1)
                newest = f" ORDER BY rowid DESC LIMIT {most}" if table != "lanes" else ""
                rows += db.execute(f"SELECT {', '.join(columns)} FROM {table} WHERE patch = ?{' AND used = 1' if table == 'games' else ''}{newest}",
                                   (patch,)).fetchall()
            if columns:
                found[table] = columns, rows
        columns, rows = ["patch", "rank", *real_games.PLAYER_PARTS], []
        for rank in real_games.ALL_RANKS:
            rows += db.execute(f"SELECT {', '.join(columns)} FROM players WHERE rank = ? AND {real_games.ALL_NUMBERS} ORDER BY rowid DESC LIMIT ?",
                               (rank, PLAYERS)).fetchall()
        found["players"] = columns, rows
    return found, patches[0]


def main(file=ROOT / "real_games.db"):
    real_games.DATA_FILE = Path(file)
    real_games.database().close()  # A file from an older version gets what is new.
    found, patch = collect(file)
    data = gzip.compress(json.dumps(found, separators=(",", ":")).encode(), 9, mtime=0)
    if len(data) > shared.BIGGEST:
        sys.exit("These are too many games for one download. Lower MOST in installer/make_games.py.")
    _, games = count(file)
    ranks = {}
    for row in found["players"][1]:
        ranks[row[1]] = ranks.get(row[1], 0) + 1
    (ROOT / "data").mkdir(exist_ok=True)
    (ROOT / "data" / "games.json.gz").write_bytes(data)
    (ROOT / "data" / "games.json").write_text(json.dumps({
        "number": int(time.time()) % 2_000_000_000, "patch": patch, "games": games, "players": ranks, "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest()}, indent=1), encoding="utf-8")
    print(f"{games:,} games of patch {real_games.public_patch(patch)}, {len(data) / 1e6:.1f} MB. Players per rank: {ranks}")


if __name__ == "__main__":
    main(*(Path(p) for p in sys.argv[1:2]))
