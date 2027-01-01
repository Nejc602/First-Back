"""New versions: the app looks on GitHub for one and puts it in with one click.

Nothing is downloaded before you click. The new files first go into the folder "update". They replace the old ones only when all of
them arrived complete, and when the new version has started once on this PC with a copy of your games and settings. So an update
that does not work changes nothing. Your games, settings, pictures and your Riot key are never replaced.

To send out a new version: raise VERSION, write NEWS, and push it to GitHub. GitHub builds the installer, tests everything on a
clean Windows PC (.github/workflows/release.yml), and from then on every app offers it.
"""

import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import urllib.request
import zipfile
from pathlib import Path

VERSION = "1.2"
NEWS = (
    "Smarter items: the suggestions are learned from real games of this patch, for your champion, your rune, your items and every enemy. A new patch or new games change them by themselves.",
    "First back: two or three ways to spend your gold, from what real players of your champion bought with the same gold. It gets better with every game that is read.",
    "Your plan: as soon as your champion is locked in, you see what to look out for, what you build first and your goal on one screen.",
    "What to watch in the replay: the exact times of your most expensive deaths, and what to look at there.",
    "Share: one game as a picture to copy into Discord or to save.",
    "A fairer AI score: your champion, your opponent and the length of the game are taken into account. You see how every point came together.",
    "Matchups: your champion against one enemy, with the win rate, the items that win most there and what to look out for.",
    "What to play: which of your champions to play more or less, what else could suit you, and when you play best.",
    "New patch: what it changed for the champions you play and the items they build.",
    "A quiet screen when you were demoted, and one that tells you to take a break after 3 losses in a row.",
    "Everybody gets fresh real games by themselves, without a key: builds, win rates, matchups and players of most ranks to compare with.",
    "Every League account has its own profile. It changes by itself when you sign in with another one.",
    "How to improve is new: your game part by part, with the moments that cost you the most and what to do.",
    "Post game opens after every match, and Profile shows your climb, champions and records.",
    "Ranks of your enemies, and what they are good and bad at.",
    "An overlay on top of the game, with Ctrl+X.",
)

PAGE = "https://github.com/Nejc602/First-Back/releases"
NEWEST = PAGE + "/latest/download/update.json"  # Always from the newest version.
FILES = PAGE + "/download/v{}/update.zip"
FOLDER = Path(__file__).resolve().parent
WORK = FOLDER / "update"
FIRST_LOOK, LOOK_EVERY = 5, 30 * 60  # Seconds.
BIGGEST = 40_000_000  # Bytes.
# Only files like these belong to the app. Games, settings and the key have other names, so an update can never touch them.
PART_OF_APP = re.compile(r"[A-Za-z0-9_-]+\.(py|ico)|fonts/[A-Za-z0-9_-]+\.(ttf|txt)")
COPIES = ("settings.json", "match_history.json", "rank_history.json", "progress.json", "items_cache.json")
TRY_SECONDS = 120
# Without the settings of another Python that may be on the PC.
CLEAN = ("-E", "-s")


def number(version):
    """"1.10" as (1, 10), so it is newer than "1.9"."""
    return tuple(int(part) for part in version.split("."))


def fetch(address, most):
    request = urllib.request.Request(address, headers={"User-Agent": f"First-Back/{VERSION}", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(request, timeout=30) as reply:
        data = reply.read(most + 1)
    if len(data) > most:
        raise ValueError("The download is bigger than it should be.")
    return data


# ---------- Putting it in ----------

def unpack(data, found):
    """Check the download and put it into the folder "update/new". Returns that folder."""
    if len(data) != found["size"] or hashlib.sha256(data).hexdigest() != found["sha256"]:
        raise ValueError("The download was not complete.")
    clean()
    new = WORK / "new"
    with zipfile.ZipFile(io.BytesIO(data)) as pack:
        names = pack.namelist()
        if not {"first_back.py", "updates.py"} <= set(names) or not all(PART_OF_APP.fullmatch(name) for name in names):
            raise ValueError("The download has other files in it than it should.")
        for name in names:
            place = new / name
            place.parent.mkdir(parents=True, exist_ok=True)
            place.write_bytes(pack.read(name))
    return new


def try_out(new, version):
    """Start the new version once, invisible and with a copy of your games, to see whether it works on this PC."""
    for name in COPIES:
        if (FOLDER / name).exists():
            shutil.copy2(FOLDER / name, new / name)
    if (FOLDER / "profiles").is_dir():
        shutil.copytree(FOLDER / "profiles", new / "profiles", ignore=shutil.ignore_patterns("games", "before"), dirs_exist_ok=True)
    quiet = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
    done = subprocess.run([sys.executable, *CLEAN, str(new / "first_back.py"), "--try", str(FOLDER)], cwd=new, timeout=TRY_SECONDS,
                          stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, **quiet)
    if done.returncode:
        raise Broken(f"Version {version} did not start on this PC, so nothing was changed.", done.stderr.decode(errors="replace")[-4000:])


class Broken(ValueError):
    """The new version does not work here. The second part is what it said about that."""


def put_in(new):
    """Replace the files of the app. When one of them cannot be written, all old ones come back."""
    names = sorted((p.relative_to(new).as_posix() for p in new.rglob("*") if p.is_file()), key=lambda n: n == "updates.py")
    names = [n for n in names if PART_OF_APP.fullmatch(n) and not same(new / n, FOLDER / n)]
    old = WORK / "old"
    for name in names:
        if (FOLDER / name).exists():
            (old / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(FOLDER / name, old / name)
    try:
        for name in names:  # updates.py is the last one: only then the app has the new number.
            (FOLDER / name).parent.mkdir(exist_ok=True)
            os.replace(new / name, FOLDER / name)
    except OSError:
        for name in names:
            if (old / name).exists():
                shutil.copy2(old / name, FOLDER / name)
        raise


def same(one, two):
    try:
        return one.read_bytes() == two.read_bytes()
    except OSError:
        return False


def clean():
    """Remove what is left of an earlier update."""
    shutil.rmtree(WORK, ignore_errors=True)


def start_again():
    """Start the app again. Call this after its window is closed, because there is only one window at a time."""
    alone = {"creationflags": subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP} if sys.platform == "win32" else {
        "start_new_session": True}
    subprocess.Popen([sys.executable, *CLEAN, str(FOLDER / "first_back.py")], cwd=FOLDER, close_fds=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **alone)


# ---------- Looking for it ----------

class Updates:
    """state: None (nothing new), "new" (one click away), "working", "done" (the app has to start again) or "failed"."""

    def __init__(self, write_error):
        self.write_error, self.state, self.found, self.note, self.step = write_error, None, None, "", ""
        self.stop = threading.Event()

    def begin(self):
        threading.Thread(target=self.keep_looking, daemon=True).start()

    def keep_looking(self):
        clean()
        wait = FIRST_LOOK
        while not self.stop.wait(wait):
            if self.state in (None, "new", "failed"):
                self.look()
            wait = LOOK_EVERY

    def look(self):
        """Ask GitHub for the newest version. Returns what came out, in words."""
        try:
            found = json.loads(fetch(NEWEST, 100_000))
            if number(found["version"]) <= number(VERSION):
                return f"You have the newest version, {VERSION}."
            found = {"version": str(found["version"]), "size": int(found["size"]), "sha256": str(found["sha256"]),
                     "news": [str(text) for text in found.get("news") or []]}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):  # No internet, for example. It is tried again later.
            return "GitHub did not answer. The app tries it again by itself."
        if self.state is None or self.state == "failed" and found != self.found:
            self.state = "new"
        self.found = found
        return f"Version {self.found['version']} is here. Click the gold button in the menu."

    def install(self):
        """Put the new version in, in the background."""
        if self.state in ("new", "failed"):
            self.state, self.note, self.step = "working", "", "Downloading"
            threading.Thread(target=self.work, daemon=True).start()

    def work(self):
        try:
            self.look()  # Maybe there is an even newer one by now.
            version = self.found["version"]
            new = unpack(fetch(FILES.format(version), BIGGEST), self.found)
            self.step = "Testing it"
            try_out(new, version)
            put_in(new)
            self.step, self.state = "Starting again", "done"
        except Broken as error:
            self.note, self.state = error.args[0], "failed"
            self.write_error(type(error), Broken("\n".join(error.args)), None)
        except (OSError, ValueError, KeyError, zipfile.BadZipFile, subprocess.SubprocessError) as error:
            self.note, self.state = "That did not work, so nothing was changed. Click to try it again.", "failed"
            self.write_error(type(error), error, error.__traceback__)
