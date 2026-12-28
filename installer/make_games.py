"""Makes shared_games.py from a real_games.db that First Back has filled, so everybody has real games right after the installation.

There are no names, no ids of players and no key in it: what was built, who won each lane, and the numbers of the players.
The next version of the app brings the games to everybody with the normal update. The games a friend has read are never changed.

Usage: python installer/make_games.py PATH_TO_REAL_GAMES_DB [PLAYERS_PER_RANK]
Then also run installer/make_averages.py with the same file, raise VERSION in updates.py and upload.
"""

import base64
import json
import sqlite3
import sys
import time
import zlib
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import real_games  # noqa: E402
import updates  # noqa: E402

PLAYERS = 3000  # So many players of every rank, which is 300 games. That is enough for a comparison.
START = '''"""{games:,} real ranked games of patch {patch}, without names, ids of players or keys. Made by installer/make_games.py.

real_games.py puts them into shared_games.db at the first start, next to the games you read yourself.
"""

import base64
import json
import zlib

NUMBER = {number}  # Another number means other games.


def load():
    """{{table: (columns, rows)}}"""
    return json.loads(zlib.decompress(base64.b85decode("".join(PACKED))))


PACKED = (
'''


def collect(file, players):
    """Everything of the newest patch, and the numbers of some players of every rank."""
    found = {}
    with closing(sqlite3.connect(f"file:{Path(file).as_posix()}?mode=ro", uri=True)) as db:
        patches = [p for p, in db.execute("SELECT DISTINCT patch FROM games WHERE used = 1")]
        patch = max(patches, key=real_games.patch_order)
        for table in ("games", "builds", "lanes"):
            columns = [row[1] for row in db.execute(f"PRAGMA table_info({table})")]
            where = " AND used = 1" if table == "games" else ""
            found[table] = columns, db.execute(f"SELECT {', '.join(columns)} FROM {table} WHERE patch = ?{where}", (patch,)).fetchall()
        columns = ["patch", "rank", *real_games.PLAYER_PARTS]
        rows = []
        for rank in real_games.ALL_RANKS:
            rows += db.execute(f"SELECT {', '.join(columns)} FROM players WHERE rank = ? AND {real_games.ALL_NUMBERS} ORDER BY rowid DESC LIMIT ?",
                               (rank, players)).fetchall()
        found["players"] = columns, rows
    return found, patch


def main(file, players=PLAYERS):
    found, patch = collect(file, players)
    text = base64.b85encode(zlib.compress(json.dumps(found, separators=(",", ":")).encode(), 9)).decode()
    games = len(found["games"][1])
    lines = [f'    "{text[n:n + 124]}"' for n in range(0, len(text), 124)]
    head = START.format(games=games, patch=real_games.public_patch(patch), number=int(time.time()) % 2_000_000_000)
    (ROOT / "shared_games.py").write_text(head + "\n".join(lines) + ")\n", encoding="utf-8")
    size, ranks = len(text) / 1e6, {}
    for row in found["players"][1]:
        ranks[row[1]] = ranks.get(row[1], 0) + 1
    print(f"shared_games.py: {games:,} games, {size:.1f} MB, players per rank: {ranks}")
    if size * 1e6 > updates.BIGGEST * .7:
        print("That is too big for an update. Use fewer players.")


if __name__ == "__main__":
    main(sys.argv[1], *(int(n) for n in sys.argv[2:3]))
