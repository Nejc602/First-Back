"""What to buy with the gold you have: two or three ways to spend it, all of them on the way to the item you are building.

Everything is counted with the prices of the game and the parts you own. You decide, nothing is bought by the app.
"""

import item_logic

BOOTS, CONTROL_WARD, REFILLABLE, POTION = 1001, 2055, 2031, 2003
POTIONS = {REFILLABLE, 2033}
EARLY = 14 * 60  # Until then a potion that fills up again is worth its gold.
BEGIN = 90  # Seconds. Before that you have only bought your first items.
SLOTS = 6


def choices(item, pool, items):
    """Every way to buy this item or only parts of it, as lists of items. pool: the parts you own that are not counted yet."""
    if item in pool:
        pool.remove(item)
        return [[]]
    found = [[]]
    for part in (int(p) for p in items[str(item)]["from"] if str(p) in items):
        found = [one + two for one in found for two in choices(part, pool, items)]
    return [*found, [item]]


def buy(some, own, items):
    """Buy these one after the other, the expensive ones first, like the shop counts it: (gold, what you own after that)."""
    pool, paid = list(own), 0
    for item in sorted(some, key=lambda i: -items[str(i)]["gold"]):
        cost, used = item_logic.cost_left(item, pool, items)
        paid += cost
        for part in used:
            pool.remove(part)
        pool.append(item)
    return paid, pool


def slots(pool, items):
    return len([i for i in pool if items[str(i)]["gold"]])


def first_back(game, items):
    """True as long as you only own what you bought at the very beginning."""
    own = [items[str(i)] for i in game["me"]["ids"] if str(i) in items]
    return not any(i["from"] for i in own) and sum(i["gold"] for i in own) <= 650 and game["time"] < 10 * 60


def baskets(game, items):
    """What you could buy right now: {"first", "options": [...], "item", "next"}, or None when this is not the time for it.

    An option has "title", "buy" (items), "cost", "rest" (gold you keep), "left" (what your item costs after that) and "why".
    next: (item, gold) is the next bigger part, and how much gold is missing for it.
    """
    advice, me, gold = game["advice"], game["me"], game["gold"]
    if not me or not advice or not advice["options"] or game["map"] != 11 or game["time"] < BEGIN:
        return None
    target = advice["options"][0]
    own = [i for i in me["ids"] if str(i) in items]
    item = target["id"]
    if item in own:
        return None
    every = choices(item, list(own), items)
    name = items[str(item)]["name"]

    def option(title, extra, why):
        """extra: what is bought besides the parts of your item."""
        fits = []
        for some in every:
            paid, pool = buy([*some, *extra], own, items)
            if paid <= gold and slots(pool, items) <= SLOTS:
                left = 0 if item in some else item_logic.cost_left(item, pool, items)[0]
                fits.append((left, len(some), paid, some))
        if not fits:
            return None
        left, _, paid, some = min(fits)
        return {"title": title, "buy": [*sorted(some, key=lambda i: -items[str(i)]["gold"]), *extra], "cost": paid, "rest": gold - paid, "left": left,
                "why": why}

    found = [option("Most for your item", [], "You have the item as early as possible.")]
    if not found[0] or not found[0]["buy"]:
        found = []
    boots = advice["boots"]
    some = [boots["id"]] if boots and BOOTS in own else [BOOTS] if not any(
        items[str(i)]["boots"] for i in own) and me["key"].lower() != "cassiopeia" and str(BOOTS) in items else None
    if some:
        found.append(option("With boots", some, "You move faster in lane, and it is easier to dodge."))
    ward = [CONTROL_WARD] if str(CONTROL_WARD) in items and CONTROL_WARD not in own else []
    potion = [REFILLABLE] if game["time"] < EARLY and str(REFILLABLE) in items and not POTIONS & set(own) else []
    if ward and potion:
        found.append(option("Safer in lane", ward + potion, "The ward shows the enemy jungler, and the potion fills up again at every back.")
                     or option("With a ward", ward, "The ward shows the enemy jungler."))
    elif ward:
        found.append(option("With a ward", ward, "You see who comes, and it counts for your vision."))
    found = [o for o in found if o]
    seen, clear = [], []
    for o in found:
        if sorted(o["buy"]) not in seen:
            seen.append(sorted(o["buy"]))
            clear.append(o)

    # The next bigger part. Parts of parts count only when nothing bigger is missing.
    prices = {i: item_logic.cost_left(i, own, items)[0] for some in every for i in some}
    more = [(cost - gold, i) for i, cost in prices.items() if cost > gold]
    need = min([m for m in more if items[str(m[1])]["from"]] or more, default=None)
    return {"first": first_back(game, items), "options": clear[:3], "item": name, "next": (need[1], need[0]) if need else None}
