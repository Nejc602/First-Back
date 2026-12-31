"""What to play to climb, when you play best, and when a break is a good idea. Everything from the games of this profile.

Your own games are few, so they are put together with what real players win with the same champion in the same role. That keeps three
lucky or unlucky games from deciding everything.
"""

import time
from datetime import datetime

import champ_select
import match_history

GAMES = 100
OWN_ENOUGH = 3  # From so many own games on, the app says something about a champion.
PULL = 12  # The real players count like this many games of your own.
SCORE_WORTH = .0025  # One point of AI score above or below 50 changes what we expect by a quarter percent.
MORE, LESS = .52, .47
NEW_ENOUGH, NEW_LEAST = 100, .515
SESSION = 2 * 3600  # A longer pause between two games is a break.
FRESH = 45 * 60  # Only losses that just happened are worth a message.
ROW = 3  # So many losses in a row.
AFTER_ENOUGH = 10
DAY = (("Morning, 6 to 12", 6, 12), ("Afternoon, 12 to 18", 12, 18), ("Evening, 18 to 23", 18, 23), ("Night, 23 to 6", 23, 30))


def end_of(game):
    return game["when"] / 1000 + (game.get("seconds") or game["minutes"] * 60)


def on_rift(games):
    return [g for g in games if not g["aram"] and g["role"]][:GAMES]


def champions_of(games, role, lanes):
    """Your champions in this role: [{"champion", "games", "wins", "score", "real", "expect", "say"}, ...], the best one first.

    say: "more", "keep", "less" or "few". expect: how many percent we think you win, None with too few games.
    """
    own = [g for g in on_rift(games) if g["role"] == role]
    rows = []
    for key in dict.fromkeys(g["champion"] for g in own):
        some = [g for g in own if g["champion"] == key]
        wins, score = sum(g["win"] for g in some), sum(g["score"] for g in some) / len(some)
        real = champ_select.add_up(lanes, key)
        usual = champ_select.careful(*real) + (score - 50) * SCORE_WORTH
        expect = (wins + PULL * usual) / (len(some) + PULL)
        few = len(some) < OWN_ENOUGH
        rows.append({"champion": key, "games": len(some), "wins": wins, "score": score, "real": real, "expect": None if few else expect,
                     "say": "few" if few else "more" if expect >= MORE else "less" if expect <= LESS else "keep"})
    return sorted(rows, key=lambda r: (r["expect"] is None, -(r["expect"] or 0), -r["games"]))


def worth_a_try(games, role, lanes, champions, most=3):
    """Champions you do not play yet: they win with real players in your role, and play like the ones you are good with."""
    mine = champions_of(games, role, lanes)
    known = {r["champion"] for r in mine}
    good = [r for r in mine if r["say"] in ("more", "keep")] or mine
    styles = {champ_select.style_of(r["champion"], champions) for r in good[:4] if r["champion"] in champions}
    found = []
    for key in {c for c, _ in lanes} - known:
        played, wins = champ_select.add_up(lanes, key)
        if key in champions and played >= NEW_ENOUGH and champ_select.careful(played, wins) >= NEW_LEAST:
            found.append((champ_select.style_of(key, champions) in styles, champ_select.careful(played, wins), key, played, wins))
    return [(key, played, wins, alike) for alike, _, key, played, wins in sorted(found, reverse=True)[:most]]


def sessions(games):
    """[(game, losses in a row before it in the same session), ...], the oldest game first."""
    found, row, last = [], 0, None
    for g in sorted(games, key=lambda g: g["when"]):
        if last is None or g["when"] / 1000 - end_of(last) > SESSION:
            row = 0
        found.append((g, row))
        row, last = 0 if g["win"] else row + 1, g
    return found


def after_losses(games):
    """How you play right after losses: [(words, games, wins, average AI score), ...]."""
    played = sessions(games[:2 * GAMES])
    groups = (("Fresh, or after a win", lambda n: n == 0), ("After 1 loss", lambda n: n == 1), ("After 2 or more losses in a row", lambda n: n >= 2))
    return [summary(words, [g for g, row in played if fits(row)]) for words, fits in groups]


def by_hour(games):
    def hour(g):
        found = datetime.fromtimestamp(g["when"] / 1000).hour
        return found + 24 if found < 6 else found
    return [summary(words, [g for g in games[:2 * GAMES] if start <= hour(g) < end]) for words, start, end in DAY]


def summary(words, some):
    return words, len(some), sum(g["win"] for g in some), sum(g["score"] for g in some) / len(some) if some else None


def time_for_a_break(games, now=None):
    """(losses in a row, number of the last game, the sentence) when you just lost several games in a row, otherwise None."""
    games = sorted(games, key=lambda g: -g["when"])
    if not games or not 0 <= (now or time.time()) - end_of(games[0]) < FRESH:
        return None
    before = dict((g["id"], row) for g, row in sessions(games[:50]))
    row = 0 if games[0]["win"] else before[games[0]["id"]] + 1
    if row < ROW or (row - ROW) % 2:  # At 3, 5, 7 losses, not after every one.
        return None
    lost = [g.get("lp") for g in games[:row]]
    text = f"{match_history.signed(sum(lp['change'] for lp in lost))} LP. " if all(lost) else ""
    fresh, _, after = after_losses(games[1:])  # Without the last game, which is the reason for this message.
    if after[1] >= AFTER_ENOUGH and fresh[1] >= AFTER_ENOUGH:
        text += f"After 2 or more losses in a row you won {after[2]} of {after[1]} games. Otherwise {fresh[2]} of {fresh[1]}."
    else:
        text += "Stand up, drink something, and start the next game with a clear head."
    return row, games[0]["id"], text


def played_most(games, role, most=5):
    """The champions you really play in this role, for everybody who did not choose any in My champions."""
    own = [g["champion"] for g in on_rift(games) if g["role"] == role]
    found = sorted(set(own), key=lambda c: (-own.count(c), own.index(c)))
    return [c for c in found if own.count(c) >= 2][:most] or found[:most]
