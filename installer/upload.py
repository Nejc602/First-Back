"""Puts this folder on GitHub, under your own name. Double-click upload.cmd to start it.

It shows what is new, asks for a short text and uploads everything. When updates.py has a new version number, GitHub checks that
version on a clean Windows PC and then sends it out: every First Back gets the gold Update button.
The key, the games and the settings are never uploaded. The first time, it also connects this folder with GitHub.
"""

import os
import re
import subprocess
import sys
from pathlib import Path

FOLDER = Path(__file__).resolve().parent.parent
PAGE = "https://github.com/Nejc602/First-Back"
ADDRESS = PAGE + ".git"
NAME, EMAIL = "Nejc602", "153195736+Nejc602@users.noreply.github.com"  # GitHub's own address for this account.
PRIVATE = re.compile(r"riot_key|settings\.json|match_history.*\.json|rank_history|progress\.json|real_games\.db|error_log|items_cache|patch_changes|item_model|shared_games|^profiles/|^games/|^pictures/")
OLD = ("windows-build", "pictures-of-the-test")  # Branches from the first tests. Nobody needs them any more.
GIT = next((place for place in (r"C:\Program Files\Git\cmd\git.exe",) if Path(place).exists()), "git")


class Stop(Exception):
    """Something is not right. Nothing was uploaded."""


def git(*what, text=None, env=None, show=False):
    """Run git in this folder and return what it says. show: git talks to you directly, for example to ask who you are."""
    done = subprocess.run([GIT, "-c", "safe.directory=*", "-C", str(FOLDER), *what], input=text, env={**os.environ, **(env or {})},
                          stdout=None if show else subprocess.PIPE, stderr=None if show else subprocess.PIPE, encoding="utf-8")
    if done.returncode:
        raise Stop(f"git {what[0]} did not work." + (f"\n{done.stderr.strip()}" if done.stderr else ""))
    return (done.stdout or "").strip()


def yes(question):
    return input(f"{question} [Enter = yes, n = no] ").strip().lower() not in ("n", "no", "ne")


def connect():
    """Make this folder a git folder that belongs to the repository on GitHub. None of your files are changed."""
    if not (FOLDER / ".git").exists():
        print("This is the first time, so the folder is connected with GitHub now.")
        git("init", "-q")
        git("symbolic-ref", "HEAD", "refs/heads/main")
        git("remote", "add", "origin", ADDRESS)
    for setting, value in (("user.name", NAME), ("user.email", EMAIL), ("core.autocrlf", "false"), ("core.safecrlf", "false")):
        git("config", setting, value)
    git("fetch", "-q", "origin", "main")
    branch = git("branch", "--show-current") or "main"
    if branch != "main":
        raise Stop(f'This folder is on the branch "{branch}", and only main is uploaded here.\nMerge the branch on GitHub first ({PAGE}/pulls), '
                   "then open a terminal in this folder and run:\n  git stash\n  git switch main\n  git pull origin main\n  git stash pop")
    if has("HEAD") and has("HEAD", "origin/main") is False:
        raise Stop("Somebody else has uploaded something that you do not have yet. If you uploaded now, it would be lost.\n"
                   "Open a terminal in this folder, run this, and then start upload.cmd again:\n  git pull origin main")
    git("reset", "-q", "--mixed", "origin/main")  # Compare the folder with GitHub, whatever happened before.
    return git("rev-parse", "origin/main")


def has(place, other=None):
    """True when this commit exists, or when it already has everything of the other one."""
    try:
        git("merge-base", "--is-ancestor", other or place, place)
        return True
    except Stop:
        return False


def share_games():
    """Put the real games of this PC into the folder "data", when they are clearly more or newer than the ones on GitHub."""
    file = FOLDER / "real_games.db"
    if not file.exists():
        return
    sys.path.insert(0, str(FOLDER / "installer"))
    import make_games
    try:
        if not make_games.is_better(file):
            return
        old, (patch, games) = make_games.about(), make_games.count(file)
        print(f"\nYour app has read {games:,} real games of patch {make_games.real_games.public_patch(patch)}. On GitHub are {old.get('games', 0):,}.")
        if yes("Give them to everybody who has First Back? There are no names and no key in them."):
            make_games.main(file)
    except (make_games.sqlite3.Error, ValueError) as error:
        print(f"The real games could not be put together, so the ones on GitHub stay: {error}")


def own_name():
    """Put your name on everything on GitHub that somebody else has uploaded. Returns True when something changed."""
    commits = [line.split(" ") for line in git("log", "--reverse", "--format=%H %T %ae %P", "origin/main").splitlines()]
    others = [c for c in commits if "anthropic" in c[2]]
    if not others or any(len(c) > 4 for c in commits):
        return False
    print(f"\n{len(others)} of the {len(commits)} uploads on GitHub have somebody else's name. The files stay the same, only the name changes.")
    if not yes("Put your own name on them?"):
        return False
    newest, changed = None, False
    for commit, tree, email, *_ in commits:
        if email == EMAIL and not changed:
            newest = commit
            continue
        changed = True
        date = git("show", "-s", "--format=%aI", commit)
        who = {f"GIT_{role}_{part}": value for role in ("AUTHOR", "COMMITTER") for part, value in (("NAME", NAME), ("EMAIL", EMAIL), ("DATE", date))}
        newest = git("commit-tree", tree, *(["-p", newest] if newest else []), text=git("show", "-s", "--format=%B", commit), env=who)
    if git("rev-parse", f"{newest}^{{tree}}") != git("rev-parse", "origin/main^{tree}"):
        raise Stop("The files would not be the same afterwards.")
    git("reset", "-q", "--mixed", newest)
    return True


def changes():
    """Everything that is different from GitHub: [(letter, file)].

    Two things stay the way they are on GitHub: the folder .github, which says what happens with a new version, and the pictures of
    the installer. To change them, use the website of GitHub.
    """
    git("add", "-A", "--", ".", ":(exclude).github", ":(exclude)installer/*.png")
    ignored = git("ls-files", "-z", "-c", "-i", "--exclude-standard").split("\0")
    for name in filter(None, ignored):  # Uploaded before .gitignore had it. It leaves GitHub, but stays in this folder.
        git("rm", "-q", "--cached", "--", name)
    private = [name for name in git("ls-files").splitlines() if PRIVATE.search(name)]
    if private:
        git("reset", "-q")
        raise Stop(f"These files are private and would be uploaded: {', '.join(private)}\nCheck the file .gitignore.")
    return [tuple(line.split("\t", 1)) for line in git("diff", "--cached", "--no-renames", "--name-status", "HEAD").splitlines()]


def clean_up():
    """Remove the old test branches from GitHub, when they are still there."""
    there = [line.rsplit("/", 1)[-1] for line in git("ls-remote", "--heads", "origin", *(f"refs/heads/{name}" for name in OLD)).splitlines()]
    if there and yes(f"\nOld test branches are still on GitHub: {', '.join(there)}. Nobody needs them. Remove them?"):
        git("push", "-q", "origin", "--delete", *there)


def main():
    print(f"First Back: upload to {PAGE}\n")
    version = re.search(r'^VERSION = "([\d.]+)"', (FOLDER / "updates.py").read_text(encoding="utf-8"), re.M).group(1)
    before = connect()
    named = own_name()
    share_games()
    found = changes()
    if not found and not named:
        print("GitHub has everything already. There is nothing to upload.")
        return
    if found:
        print("\nThis is different from GitHub:")
        for letter, name in found:
            print(f"  {({'A': 'new', 'D': 'REMOVED'}).get(letter, 'changed'):<8} {name}")
    if any(letter == "D" for letter, _ in found) and not yes("\nREMOVED: these are not in this folder any more, or .gitignore has them. Remove them from GitHub? Your folder stays the same."):
        raise Stop("Nothing was uploaded.")
    is_out = bool(git("ls-remote", "--tags", "origin", f"refs/tags/v{version}"))
    print(f"\nThe version number is {version}. " + ("That one is out already, so nobody gets an update. Real games reach everybody anyway, within an hour." if is_out else
                                                   "That one is new, so everybody who has First Back gets the update."))
    if not yes("Upload it now?"):
        raise Stop("Nothing was uploaded.")
    if found:
        text = input(f"What is new, in a few words? [Enter = First Back {version}] ").strip() or f"First Back {version}"
        git("commit", "-q", "-m", text)
    print("\nUploading. The first time, a window asks you to sign in to GitHub.")
    git("push", *([f"--force-with-lease=main:{before}"] if named else []), "origin", "HEAD:main", show=True)
    clean_up()
    print(f"\nDone. GitHub checks everything on a clean Windows PC now: {PAGE}/actions")
    if not is_out:
        print(f"When the mark there is green, version {version} is out.")


if __name__ == "__main__":
    try:
        main()
    except (Stop, OSError) as problem:
        print(f"\n{problem}")
        sys.exit(1)
