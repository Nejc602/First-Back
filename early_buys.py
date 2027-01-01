"""What real players start with and buy on their first back.

read() takes it out of a game: for all ten players the items they started with, and what they had more after their first visit to the shop.
The rest counts it: what players of your champion bought with the same gold, above all against the same opponent.
"""

import item_logic
from match_history import BACK_FROM

VISIT = 45  # Seconds. What is bought within this time is one visit.
LATEST = 12 * 60  # A first back later than this says nothing about the lane.
SMALL = {2003, 2010, 2055, 2138, 2139, 2140}  # Potions, wards and elixirs are not what makes a first back.
NEAR = 350  # Players who spent up to so much less than your gold had the same choice.


def read(timeline, items):
    """{number of the player: {"start": [items], "buy": [items], "at": seconds, "spent": gold, "died": bool}, ...}"""
    events = sorted((e for f in timeline["info"]["frames"] for e in f.get("events") or []), key=lambda e: e.get("timestamp", 0))
    found = {}
    for who in range(1, 11):
        mine = [e for e in events if e.get("participantId") == who and e.get("type") in ("ITEM_PURCHASED", "ITEM_UNDO", "ITEM_SOLD")]
        begin = next((e["timestamp"] / 1000 for e in mine if e["type"] == "ITEM_PURCHASED" and e["timestamp"] >= 1000 * BACK_FROM), None)
        if begin is None or begin > LATEST:
            continue
        start = after([e for e in mine if e["timestamp"] < 1000 * BACK_FROM], [], items)[0]
        end, spent = after([e for e in mine if 1000 * begin <= e["timestamp"] <= 1000 * (begin + VISIT)], start, items)
        bought = list(end)
        for item in start:
            if item in bought:
                bought.remove(item)
        deaths = [e["timestamp"] / 1000 for e in events if e.get("type") == "CHAMPION_KILL" and e.get("victimId") == who]
        found[who] = {"start": sorted(start), "buy": sorted(bought), "at": round(begin), "spent": spent,
                      "died": any(0 <= begin - d < 60 for d in deaths)}
    return found


def after(events, own, items):
    """(what a player owns after these events, gold spent). An undo takes the last purchase or sale back."""
    steps = [(list(own), 0)]
    for event in events:
        pool, spent = list(steps[-1][0]), steps[-1][1]
        if event["type"] == "ITEM_UNDO":
            if len(steps) > 1:
                steps.pop()
            continue
        item = event.get("itemId")
        if str(item) not in items or not items[str(item)]["gold"]:
            continue  # Trinkets and what the game gives for free.
        if event["type"] == "ITEM_SOLD":
            if item in pool:
                pool.remove(item)
        else:
            cost, used = item_logic.cost_left(item, pool, items)
            for part in used:
                pool.remove(part)
            pool.append(item)
            spent += cost
        steps.append((pool, spent))
    return steps[-1]


def core(buy):
    """A purchase without potions and wards, to compare it with others."""
    return tuple(sorted(i for i in buy if i not in SMALL))


# ---------- Counting ----------

SAME_RIVAL, LIKE_YOU = 3, .15  # How much a player counts who had your opponent, and one who only plays a champion like yours.
ALIKE = .35  # How much a purchase counts for another one that is partly the same.
RULES = 4, 2.4, 1.6  # Our own three suggestions count like so many players. Real players soon count more than that.
LEAST = 2  # So many players of your champion have to buy something before it can be suggested.


def price(pool, items):
    return sum(items[str(i)]["gold"] for i in pool if str(i) in items)


def likeness(one, two, items):
    """How much of two purchases is the same, by gold, from 0 to 1."""
    if one == two:
        return 1
    rest, same = list(two), []
    for item in one:
        if item in rest:
            rest.remove(item)
            same.append(item)
    whole = max(price(one, items), price(two, items))
    return ALIKE * price(same, items) / whole if whole else 0


def near(rows, gold):
    return [r for r in rows if gold - NEAR <= r["spent"] <= gold + 25]


def support(mine, like, rival, gold):
    """{purchase: points} of everybody who had your gold: more for your opponent, less for champions that are only like yours."""
    points = {}
    for some, much in ((mine, 1), (like, LIKE_YOU)):
        for r in near(some, gold):
            buy = core(r["buy"])
            if buy:
                points[buy] = points.get(buy, 0) + much * (SAME_RIVAL if r["rival"] == rival else 1)
    return points


def worth(buy, points, items):
    """How much real players speak for this purchase. One that is partly the same counts a little."""
    return sum(much * likeness(core(buy), other, items) for other, much in points.items())


def counted(mine, buy, gold):
    """(players with your gold, how many of them bought exactly this, how many of those won)."""
    mine = near(mine, gold)
    same = [r for r in mine if core(r["buy"]) == buy]
    return len(mine), len(same), sum(r["win"] for r in same)


def starts(mine, least=.05):
    """What your champion starts with: [(items, players, won, all players), ...], the most usual first."""
    found = {}
    for r in mine:
        if r["start"]:
            entry = found.setdefault(tuple(r["start"]), [0, 0])
            entry[0] += 1
            entry[1] += r["win"]
    whole = sum(n for n, _ in found.values())
    return [(start, n, won, whole) for start, (n, won) in sorted(found.items(), key=lambda f: -f[1][0]) if n >= least * whole]
