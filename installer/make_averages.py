"""Makes averages.py from a real_games.db that First Back has filled: the numbers of real players in every role, without any names.

Everybody who has no Riot key, or has not read enough games yet, is compared with these players.
Usage: python installer/make_averages.py PATH_TO_REAL_GAMES_DB
"""

import base64
import json
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import ai_score  # noqa: E402
import real_games  # noqa: E402

RANKS = ("Platinum", "Emerald")
HELP = ("Diamond", "Master and higher")  # They help out where the first ones have too few players of a type.
STEPS = 40  # Every number is kept as 41 values: the lowest one, the one that 2.5 % do not reach, and so on up to the highest one.
START = '''"""The numbers of {players:,} real players from {games} ranked games ({who}, patch {patch}), without any names.

They came with the app. Everybody who has no Riot key, or has not read enough games of the own rank yet, is compared with them.
Made by installer/make_averages.py. Every number is there as {values} values, from the lowest to the highest one.
"""

import base64
import json
import zlib

WHO, GAMES, PATCH = "{who}", {games}, "{patch}"


def load():
    """{{"Mid mage": {{"size": players, "numbers": {{name: values}}, "means": {{name: average}}, "areas": {{area: values}}, "totals": {{type: values}}}}}}.

    A type that hardly anybody plays in a role is missing. Then "Mid" has all players of that role.
    """
    return json.loads(zlib.decompress(base64.b85decode("".join(PACKED))))


PACKED = (
'''


class Small(ai_score.SavedGroup):
    """A group of real players that only keeps 41 values of each number, and already works with them for the areas and the score."""

    def __init__(self, *what):
        ai_score.Group.__init__(self, *what)

    def kept(self, values):
        last = len(values) - 1
        return [ai_score.rounded(values[round(last * step / STEPS)]) for step in range(STEPS + 1)] if values else []


def collect(file):
    """Returns (what averages.load() gives, games, newest patch)."""
    real_games.DATA_FILE, real_games.STANDARD_USED = Path(file), 10 ** 6
    found, games = {}, 0
    for rank in RANKS:
        players, count = real_games.players_of(rank)
        games += count
        for key, some in players.items():
            found.setdefault(key, []).extend(some)
    helpers = [(rank, real_games.players_of(rank)[0]) for rank in HELP]
    saved = {}
    for (role, kind), group in ai_score.make_groups([("", found), *helpers], make=Small).items():
        row = saved.setdefault(f"{role} {kind}" if kind in group.who else role, {"totals": {}})
        row.update(size=group.size, means={part: ai_score.rounded(value) for part, value in sorted(group.means.items())},
                   numbers={part: values for part, values in sorted(group.numbers.items()) if part not in ai_score.NEEDS_SAME},
                   areas={area: values for area, values in group.areas.items() if values})
        row["totals"][kind] = group.totals  # Every type counts the areas in its own way.
    with real_games.closing(real_games.database()) as db:
        patches = [row[0] for row in db.execute("SELECT DISTINCT patch FROM players")]
    return saved, games, max(patches, key=lambda p: [int(n) for n in p.split(".")])


def main(file):
    saved, games, patch = collect(file)
    text = base64.b85encode(zlib.compress(json.dumps(saved, separators=(",", ":")).encode(), 9)).decode()
    head = START.format(players=10 * games, games=games, who=ai_score.rank_names(RANKS), patch=real_games.public_patch(patch), values=STEPS + 1)
    lines = [f'    "{text[n:n + 124]}"' for n in range(0, len(text), 124)]
    (ROOT / "averages.py").write_text(head + "\n".join(lines) + ")\n", encoding="utf-8")
    print(f"averages.py: {games} games, {len(text):,} letters, {({key: data['size'] for key, data in saved.items()})}")


if __name__ == "__main__":
    main(sys.argv[1])
