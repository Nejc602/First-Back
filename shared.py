"""Fresh real games for everybody, without a key and without a new version of the app.

Who reads games uploads them with upload.cmd: installer/make_games.py puts them into the folder "data" on GitHub. Every First Back
looks there soon after its start and then every hour, and downloads the file only when it is another one. So everybody has the newest
builds, win rates, matchups and players to compare with. The games you read yourself are never changed.

The file is only data. It has no names, no ids of players and no key.
"""

import gzip
import hashlib
import io
import json
import sqlite3
import threading
from contextlib import closing

import real_games
import updates

PLACE = "https://raw.githubusercontent.com/Nejc602/First-Back/main/data/"
FIRST_LOOK, LOOK_EVERY, AGAIN = 3, 3600, 300  # Seconds.
BIGGEST, BIGGEST_OPEN = 40_000_000, 400_000_000  # Bytes, packed and unpacked.
TABLES = ("games", "builds", "lanes", "players", "backs")


def saved_number():
    """Which file of games this PC has, or 0."""
    if not real_games.SHARED_FILE.exists():
        return 0
    try:
        with closing(sqlite3.connect(real_games.SHARED_FILE, timeout=15)) as db:
            return db.execute("PRAGMA user_version").fetchone()[0]
    except sqlite3.DatabaseError:
        return 0


def unpack(data, about):
    """Check the download and return the tables in it."""
    if len(data) != about["size"] or hashlib.sha256(data).hexdigest() != about["sha256"]:
        raise ValueError("The download was not complete.")
    with gzip.open(io.BytesIO(data)) as file:
        text = file.read(BIGGEST_OPEN + 1)
    if len(text) > BIGGEST_OPEN:
        raise ValueError("The games are bigger than they should be.")
    return json.loads(text)


def put_in(tables, number):
    """Make shared_games.db new. The old one stays when something is wrong with the new games."""
    place = real_games.SHARED_FILE
    new = place.with_name(place.name + ".new")
    try:
        fill(new, tables, number)
        new.replace(place)
    finally:
        new.unlink(missing_ok=True)


def fill(new, tables, number):
    new.unlink(missing_ok=True)
    with closing(sqlite3.connect(new)) as db, db:
        for table in real_games.TABLES:
            db.execute(table)
        for table in TABLES:
            if table == "backs" and table not in tables:
                continue  # Games from before this was saved.
            columns, rows = tables[table]
            known = {row[1] for row in db.execute(f"PRAGMA table_info({table})")}
            if not columns or not set(columns) <= known:
                raise ValueError("These games are for a newer version of the app.")
            db.executemany(f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})", rows)
        db.execute(f"PRAGMA user_version = {int(number)}")


class Shared:
    """Looks for new games in the background. count goes up every time some arrived."""

    def __init__(self, is_busy, on_error):
        self.is_busy, self.on_error, self.stop, self.count = is_busy, on_error, threading.Event(), 0

    def begin(self):
        threading.Thread(target=self.keep_looking, daemon=True).start()

    def keep_looking(self):
        wait = FIRST_LOOK
        while not self.stop.wait(wait):
            wait = 30 if self.is_busy() else LOOK_EVERY if self.look() else AGAIN  # Never during a match.

    def look(self):
        """True when this PC has the newest games now."""
        try:
            about = json.loads(updates.fetch(PLACE + "games.json", 10_000))
            if int(about["number"]) != saved_number():
                put_in(unpack(updates.fetch(PLACE + "games.json.gz", BIGGEST), about), about["number"])
                self.count += 1
            return True
        except OSError:  # No internet, or there are no games yet. It is tried again.
            return False
        except Exception as error:
            self.on_error(type(error), error, error.__traceback__)
            return True  # Not again every few minutes. The next hour may have better ones.
