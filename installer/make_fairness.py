"""Makes fairness.py from a real_games.db that First Back has filled: what the champion, the opponent and the length of a game change.

Some champions always have fewer kills or more deaths than others of their type, some opponents are harder, and in a short game nobody has
much damage. This measures all three for every number of the AI score, at the same time, so none of them takes the blame for another one.
The result of the game is a part of the measuring too, so a champion who wins a lot is not punished for that.
Few games are pulled towards zero. Run it after a big patch, and make_averages.py after it.
Usage: python installer/make_fairness.py PATH_TO_REAL_GAMES_DB
"""

import base64
import json
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import ai_score  # noqa: E402
import fairness  # noqa: E402
import real_games  # noqa: E402

PULL_CHAMPION, PULL_RIVAL, PULL_LENGTH = 40, 80, 20  # So many average games are added.
LEAST = 15  # A champion or an opponent needs so many games in the role.
ROUNDS = 6
START = '''"""What the champion, the opponent and the length change in the numbers of a player, from {games:,} real ranked games (patch {patch}).

Made by installer/make_fairness.py. ai_score.py takes these parts out, so the score only says how you played.
"""

import base64
import json
import zlib

LENGTHS = {lengths}  # Minutes. In between it changes evenly.
GAMES = {games}


def load():
    """{{role: {{"parts": [numbers], "champion": {{name: [hundredths, ...]}}, "kit": the same for few players of the champion, "rival": the same for the
    opponent, "length": [[hundredths, ...] for every one of LENGTHS], "size": {{name: players}}, "team": how much the other eight change the score}}}}"""
    return json.loads(zlib.decompress(base64.b85decode("".join(PACKED))))


PACKED = (
'''


def read_games():
    """[(rank, [ten players]), ...]. The players of a game are saved one after the other, first one team and then the other."""
    with real_games.closing(real_games.reading()) as db:
        rows = db.execute(f"SELECT rank, patch, {', '.join(real_games.PLAYER_PARTS)} FROM players WHERE {real_games.ALL_NUMBERS} ORDER BY rowid").fetchall()
    games, n = [], 0
    while n + 10 <= len(rows):
        ten = [dict(zip(real_games.PLAYER_PARTS, row[2:])) for row in rows[n:n + 10]]
        roles = [p["role"] for p in ten]
        if len({(row[0], row[2 + real_games.PLAYER_PARTS.index("minutes")]) for row in rows[n:n + 10]}) == 1 and sorted(roles[:5]) == sorted(roles[5:]) == sorted(
                ai_score.WEIGHTS) and len({p["win"] for p in ten[:5]}) == 1:
            games.append((rows[n][0], rows[n][1], ten))
            n += 10
        else:
            n += 1
    return games


def points_of(games, standards):
    """Every number of every player as points, next to the same rank, role and type. Without any fairness."""
    found = {role: [] for role in ai_score.WEIGHTS}
    for rank, _, ten in games:
        for n, p in enumerate(ten):
            other = next(q for q in ten[5 * (n < 5):5 * (n < 5) + 5] if q["role"] == p["role"])
            group = standards[rank]["groups"][p["role"], ai_score.type_of(p["champion"])]
            numbers = ai_score.measures(p, p["minutes"])
            kit = {part: ai_score.better_than(numbers[part], group.numbers[part]) for part in ai_score.KIT - ai_score.NEEDS_SAME if part in numbers}
            found[p["role"]].append((p["champion"], other["champion"], fairness.weights(p["minutes"]), p["win"] - .5,
                                     group.points(numbers, p["champion"]), kit))
    return found


def measure(rows, part, which=4):
    """({champion: share}, {opponent: share}, [share for every length]) for one number in one role."""
    rows = [(c, o, k, w, r[part] - .5) for c, o, k, w, *both in rows if part in (r := both[which - 4])]
    champion, rival, length, won = {}, {}, [0] * len(fairness.LENGTHS), 0

    def rest(c, o, k, w, y, skip):
        return (y - (0 if skip == "c" else champion.get(c, 0)) - (0 if skip == "o" else rival.get(o, 0)) - (0 if skip == "w" else w * won)
                - (0 if skip == "l" else sum(length[i] * share for i, share in k)))

    for _ in range(ROUNDS):
        won = sum(w * rest(c, o, k, w, y, "w") for c, o, k, w, y in rows) / max(1, .25 * len(rows))
        for i in range(len(length)):
            some = [(row, share) for row in rows for place, share in row[2] if place == i]
            change = sum(share * rest(*row, "") for row, share in some) / (sum(share * share for _, share in some) + PULL_LENGTH)
            length[i] += change
        for name, found, pull in (("c", champion, PULL_CHAMPION), ("o", rival, PULL_RIVAL)):
            sums = {}
            for row in rows:
                entry = sums.setdefault(row[name == "o"], [0, 0])
                entry[0] += rest(*row, name)
                entry[1] += 1
            found.clear()
            found.update({key: total / (n + pull) for key, (total, n) in sums.items() if n >= LEAST})
    return champion, rival, length


def team_part(games, standards):
    """{role: how many points the score grows for every point that your four teammates are better than the four enemies who are not your opponent}."""
    sums = {role: [0, 0] for role in ai_score.WEIGHTS}
    for rank, _, ten in games:
        ai_score.use_standards(standards[rank])
        fronts = ai_score.only_fronts([{**p, "team": n // 5} for n, p in enumerate(ten)])
        scores = [ai_score.study(p, p["minutes"], False, n in fronts, ai_score.rival_of([{**q, "team": m // 5} for m, q in enumerate(ten)], n))["score"]
                  for n, p in enumerate(ten)]
        for n, p in enumerate(ten):
            ahead = ai_score.team_ahead([{**q, "team": m // 5} for m, q in enumerate(ten)], scores, n)
            sums[p["role"]][0] += ahead * (scores[n] - 50)
            sums[p["role"]][1] += ahead * ahead
    return {role: round(a / b, 3) for role, (a, b) in sums.items()}


def write(saved, games, patch):
    text = base64.b85encode(zlib.compress(json.dumps(saved, separators=(",", ":")).encode(), 9)).decode()
    lines = [f'    "{text[n:n + 124]}"' for n in range(0, len(text), 124)]
    head = START.format(games=games, patch=real_games.public_patch(patch), lengths=tuple(fairness.LENGTHS))
    (ROOT / "fairness.py").write_text(head + "\n".join(lines) + ")\n" + END, encoding="utf-8")
    return len(text)


END = '''

def weights(minutes):
    """Between which of LENGTHS this game is: [(place, share), ...]."""
    minutes = max(LENGTHS[0], min(LENGTHS[-1], minutes))
    n = next(n for n in range(1, len(LENGTHS)) if minutes <= LENGTHS[n])
    late = (minutes - LENGTHS[n - 1]) / (LENGTHS[n] - LENGTHS[n - 1])
    return [(n - 1, 1 - late), (n, late)]
'''


def main(file):
    real_games.DATA_FILE, real_games.STANDARD_USED = Path(file), 10 ** 6
    ai_score.FAIR = {}
    games = read_games()
    standards = {rank: real_games.standards(rank) for rank in {rank for rank, _, _ in games}}
    games = [g for g in games if standards[g[0]]]
    print(f"{len(games):,} games")

    def whole(values):
        return [round(100 * v) for v in values]
    saved = {}
    for role, rows in points_of(games, standards).items():
        parts = [part for part in ai_score.NUMBERS if role in ai_score.ONLY.get(part, (role,))]
        found = [measure(rows, part) for part in parts]
        kits = {part: measure(rows, part, 5)[0] for part in parts if part in ai_score.KIT - ai_score.NEEDS_SAME}
        sizes = {}
        for row in rows:
            sizes[row[0]] = sizes.get(row[0], 0) + 1
        champions = sorted(c for c, n in sizes.items() if n >= LEAST)
        rivals = sorted({c for _, rival, _ in found for c in rival})
        saved[role] = {"parts": parts, "size": {c: sizes[c] for c in champions}, "champion": {c: whole(f[0].get(c, 0) for f in found) for c in champions},
                       "kit": {c: {part: round(100 * kits[part].get(c, 0)) for part in kits} for c in champions},
                       "rival": {c: whole(f[1].get(c, 0) for f in found) for c in rivals},
                       "length": [whole(f[2][i] for f in found) for i in range(len(fairness.LENGTHS))], "team": 0}
        print(role, len(champions), "champions,", len(rivals), "opponents")
    ai_score.FAIR = saved
    for part, value in team_part(games, {rank: real_games.standards(rank) for rank in standards}).items():
        saved[part]["team"] = value
    print({role: s["team"] for role, s in saved.items()}, write(saved, len(games), max((g[1] for g in games), key=real_games.patch_order)), "letters")


if __name__ == "__main__":
    main(sys.argv[1])
