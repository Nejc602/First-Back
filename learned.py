"""What real players build, learned from the saved real games. No lists made by hand.

For every item the app counts how often it is built, and how often that would be normal: for this champion, in this role, as the first, second,
third item. Then it counts again only the games with a certain enemy. Mortal Reminder against Soraka: 2.3 times as often as normal. The same is
done for every item the enemies have finished (Randuin's Omen against Infinity Edge: 1.5 times), for the lane opponent, for the items somebody already has, for the keystone rune and for a lane that goes well or badly.
Items that never come together although both are usual are kept apart. Boots are learned in the same way.

With few games every number stays close to 1. It is worked out again when there are clearly more games or a new patch, in the background.
"""

import json
import threading
from contextlib import closing
from math import exp, log
from pathlib import Path

import real_games
from match_history import write_file

SAVE_FILE = Path(__file__).resolve().parent / "item_model.json"
FORMAT = 2
LOOK_EVERY = 900  # Seconds.
ENOUGH = 1000  # Games. With fewer the usual builds of the list decide alone.
PATCH_ENOUGH = 5000  # With fewer games of the newest patch the patch before counts too.
SLOTS = 5  # The first five items. Later ones are mostly whatever is left.
PULL = {"enemy": 25, "item": 40, "rival": 40, "own": 40, "rune": 40, "lane": 40, "boots": 40}  # So many normal builds are added to every number.
# How much each fact counts. Chosen on 22,670 builds that were not used for learning.
WEIGHT = {"enemy": 1, "item": .5, "rival": .5, "own": .3, "rune": .7, "lane": 1}
SEEN = 8  # A number is only kept when so many builds were expected.
APART, APART_SHARE = 12, .03  # So often two items should have come together, and the share below which they never do.
BEFORE = 1.5  # Minutes. What an enemy finished later than that before your item did not change your plan any more.


def facts_of(row, number):
    """What was known when somebody finished item so and so."""
    items, at = row["items"], row["items"][number][1] - BEFORE
    return ([("item", i[0]) for foe in row.get("foes", ()) for i in foe["items"] if i[1] <= at] +
            [("enemy", e) for e in row["enemies"]] + [("rival", row["rival"]), ("rune", f"{row['champion']} {row['rune']}"),
            ("lane", items[number][2] or 0)] + [("own", i[0]) for i in items[:number]])


def count_all(rows):
    """Everything in one go: {"effect": {kind: {"item fact": log of how many times as often}}, "apart": [[a, b]], "boots": ..., "games": ...}"""
    groups, seen = {}, {}
    for row in rows:
        for n, item in enumerate(row["items"][:SLOTS]):
            group = groups.setdefault((row["champion"], row["role"], n), [0, {}, {}])
            group[0] += 1
            group[1][item[0]] = group[1].get(item[0], 0) + 1
            for fact in facts_of(row, n):
                group[2][fact] = group[2].get(fact, 0) + 1
                seen[item[0], fact] = seen.get((item[0], fact), 0) + 1
    normal = {}
    for total, items, facts in groups.values():
        for item, times in items.items():
            for fact, many in facts.items():
                normal[item, fact] = normal.get((item, fact), 0) + times / total * many
    # Late in a game everybody has more items. That alone is no reaction to one of them, so it is taken out.
    late = {}
    for (item, (kind, name)), usual in normal.items():
        if kind == "item":
            some = late.setdefault(item, [0, 0])
            some[0] += seen.get((item, (kind, name)), 0)
            some[1] += usual
    effect = {kind: {} for kind in WEIGHT}
    for (item, (kind, name)), usual in normal.items():
        if kind == "item":
            usual *= late[item][0] / late[item][1]
        if usual >= SEEN:
            effect[kind][f"{item} {name}"] = round(log((seen.get((item, (kind, name)), 0) + PULL[kind]) / (usual + PULL[kind])), 3)
    times = {}
    for total, items, _ in groups.values():
        for item, n in items.items():
            times[item] = times.get(item, 0) + n
    return {"effect": effect, "items": sorted(i for i, n in times.items() if n >= 20), "apart": never_together(rows), **boots_of(rows)}


def put_together(rows):
    """Both teams of a game are saved one after the other. Every player gets the five enemies as "foes"."""
    at = 0
    while at + 10 <= len(rows):
        one, two = rows[at:at + 5], rows[at + 5:at + 10]
        if all({r["champion"] for r in a} == set(b[0]["enemies"]) for a, b in ((one, two), (two, one))):
            for row in one:
                row["foes"] = two
            for row in two:
                row["foes"] = one
            at += 10
        else:
            at += 1
    return rows


def never_together(rows):
    """Pairs of items that should have come together at least APART times and nearly never did."""
    groups, both, normal = {}, {}, {}
    for row in rows:
        built = frozenset(i[0] for i in row["items"])
        if 2 <= len(built) <= SLOTS:
            groups.setdefault((row["champion"], row["role"], len(built)), []).append(built)
    for (_, _, size), some in groups.items():
        times = {}
        for built in some:
            for a in built:
                times[a] = times.get(a, 0) + 1
                for b in built:
                    if a < b:
                        both[a, b] = both.get((a, b), 0) + 1
        for a in times:
            for b in times:
                if a < b:
                    normal[a, b] = normal.get((a, b), 0) + times[a] * times[b] / len(some) * (size - 1) / size
    return [list(pair) for pair, n in normal.items() if n >= APART and both.get(pair, 0) < APART_SHARE * n]


def boots_of(rows):
    usual, enemies, seen, normal = {}, {}, {}, {}
    for row in rows:
        if row["boots"]:
            who = f"{row['champion']} {row['role']}"
            some = usual.setdefault(who, {})
            some[row["boots"]] = some.get(row["boots"], 0) + 1
            for enemy in row["enemies"]:
                met = enemies.setdefault(who, {})
                met[enemy] = met.get(enemy, 0) + 1
                seen[row["boots"], enemy] = seen.get((row["boots"], enemy), 0) + 1
    for who, some in usual.items():
        total = sum(some.values())
        for boots, times in some.items():
            for enemy, many in enemies[who].items():
                normal[boots, enemy] = normal.get((boots, enemy), 0) + times / total * many
    return {"boots": {who: {str(b): n for b, n in some.items() if n >= 2} for who, some in usual.items()},
            "boots_effect": {f"{b} {e}": round(log((seen.get((b, e), 0) + PULL["boots"]) / (n + PULL["boots"])), 3)
                             for (b, e), n in normal.items() if n >= SEEN}}


class Model:
    """Everything that was learned, ready to ask."""

    def __init__(self, saved):
        self.effects, self.games, self.items = saved["effect"], saved["games"], set(saved["items"])
        self.apart = {frozenset(pair) for pair in saved["apart"]}
        self.boots, self.boots_effect = saved["boots"], saved["boots_effect"]

    def times(self, item, kind, name):
        """How many times as often as normal this item is built with this fact."""
        return exp(self.effects[kind].get(f"{item} {name}", 0))

    def effect(self, item, champion, enemies, rival, own, rune, lane, foes=()):
        """(all facts together as a logarithm, {enemy: logarithm of this enemy alone}, {enemy item: the same}).

        enemies: {champion: how strong this enemy is right now, 1 is average}. lane: from -2 far behind to 2 far ahead. foes: all items the
        enemies have finished, twice when two of them have it.
        """
        found = self.effects
        alone = {e: strong * WEIGHT["enemy"] * found["enemy"].get(f"{item} {e}", 0) for e, strong in enemies.items()}
        if rival in alone:
            alone[rival] += WEIGHT["rival"] * found["rival"].get(f"{item} {rival}", 0)
        more = WEIGHT["own"] * sum(found["own"].get(f"{item} {i}", 0) for i in own)
        more += WEIGHT["rune"] * found["rune"].get(f"{item} {champion} {rune}", 0)
        state = (lane > 0) - (lane < 0)
        more += WEIGHT["lane"] * max(1, abs(lane)) * found["lane"].get(f"{item} {state}", 0)
        answers = {}
        for i in foes:
            answers[i] = answers.get(i, 0) + WEIGHT["item"] * found["item"].get(f"{item} {i}", 0)
        return sum(alone.values()) + sum(answers.values()) + more, alone, answers

    def fits(self, item, own):
        """False when players who have one of these items never build this one."""
        return not any(frozenset((item, i)) in self.apart for i in own)

    def best_boots(self, champion, role, enemies):
        """(boots, how often of how many, {enemy: times as often}) or None."""
        some = self.boots.get(f"{champion} {role}")
        if not some or sum(some.values()) < 20:
            return None

        def now(boots):
            return log(some[boots]) + sum(strong * self.boots_effect.get(f"{boots} {e}", 0) for e, strong in enemies.items())
        best = max(some, key=now)
        return int(best), some[best], sum(some.values()), {e: exp(self.boots_effect.get(f"{best} {e}", 0)) for e in enemies}


# ---------- Saved on the PC ----------

def read_rows(patch):
    """All saved builds of this patch, and of the one before when there are few."""
    if not real_games.have_games():
        return []
    with closing(real_games.reading()) as db:
        counts = dict(db.execute("SELECT patch, COUNT(*) FROM games WHERE used = 1 GROUP BY patch"))
        known = sorted((p for p in counts if real_games.patch_order(p) <= real_games.patch_order(patch)), key=real_games.patch_order, reverse=True)
        use = known[:1 if known and counts[known[0]] >= PATCH_ENOUGH else 2]
        rows = db.execute(f"SELECT champion, role, rival, rune, boots, items, enemies FROM builds WHERE patch IN ({', '.join('?' * len(use))})", use)
        return put_together([{"champion": c, "role": r, "rival": v, "rune": u, "boots": b, "items": json.loads(i), "enemies": e.split(",")} for c, r, v, u, b, i, e in rows])


def load():
    """The saved model, or None."""
    try:
        saved = json.loads(SAVE_FILE.read_text(encoding="utf-8"))
        return (Model(saved), saved) if saved["format"] == FORMAT else (None, None)
    except (OSError, ValueError, KeyError, TypeError):
        return None, None


def renew(patch, saved):
    """Learn again when it is worth it: (model, what is saved), or None when nothing changed."""
    builds = real_games.count_builds(patch)
    if saved and saved["patch"] == patch and builds < 1.1 * saved["builds"] + 2000:
        return None
    rows = read_rows(patch)
    if len(rows) < 10 * ENOUGH:
        return None
    fresh = {"format": FORMAT, "patch": patch, "builds": builds, "games": len(rows) // 10, **count_all(rows)}
    write_file(SAVE_FILE, json.dumps(fresh, separators=(",", ":")))
    return Model(fresh), fresh


class Learner:
    """Learns in the background, never during a match. count goes up every time there is something new."""

    def __init__(self, use, is_busy, on_error):
        self.use, self.is_busy, self.on_error, self.count = use, is_busy, on_error, 0
        self.stop, self.look_now, self.saved = threading.Event(), threading.Event(), None

    def begin(self, patch):
        model, self.saved = load()
        if model:
            self.use(model)
        threading.Thread(target=self.work, args=(patch,), daemon=True).start()

    def work(self, patch):
        wait = 2
        while not self.stop.is_set():
            self.look_now.wait(wait)
            self.look_now.clear()
            wait = LOOK_EVERY
            if self.stop.is_set():
                return
            if self.is_busy():
                wait = 60
                continue
            try:
                found = renew(patch, self.saved)
                if found:
                    model, self.saved = found
                    self.use(model)
                    self.count += 1
            except Exception as error:  # The suggestions go on with what was learned before.
                self.on_error(type(error), error, error.__traceback__)

    def look(self):
        """There may be many new games right now."""
        self.look_now.set()

    def close(self):
        self.stop.set()
        self.look_now.set()
