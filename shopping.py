"""What to buy with the gold you have: two or three ways to spend it, the one that fits your lane best first.

One is always the way to the item you are building. The others are what good players buy early: Dark Seal on a mage, anti-heal against a
champion who heals in lane, one cheap defensive part against somebody who kills you, boots, a ward. The rest of the gold goes into your item. For the first back real players decide: what they bought with your champion, your gold
and above all against your opponent (early_buys.py). Our rules only begin, and count less with every real game.
Everything is counted with the prices of the game and the parts you own. You decide, nothing is bought by the app.
"""

import builds
import champ_select
import early_buys
import item_logic
from item_logic import name_set

BOOTS, CONTROL_WARD, REFILLABLE = 1001, 2055, 2031
DARK_SEAL, TEAR, CLOTH, MANTLE, BRAMBLE = 1082, 3070, 1029, 1033, 3076
MEJAI = 3041  # Never suggested.
POTIONS = {REFILLABLE, 2033}
EARLY = 14 * 60  # Until then a potion that fills up again is worth its gold.
BEGIN = 90  # Seconds. Before that you have only bought your first items.
SLOTS = 6
WHOLE = .15  # A finished part, like Lost Chapter, is stronger than single pieces for the same gold, so it may cost this share more.
BIG_PART = 900  # Gold. A part of this size, like Lost Chapter, comes before everything else.
MAGES = {"mage", "battlemage", "aphit"}
# Who heals so much in lane that anti-heal is worth it early, and who only does when you are behind: everybody else in HEALERS.
LANE_HEALERS = name_set("Aatrox Briar Fiora Illaoi Olaf Soraka Sona Swain Sylas Vladimir Warwick Yuumi")
# Bramble Vest works only against attacks, so it does nothing against healers who use abilities.
BITERS = name_set("Aatrox Belveth Briar Darius Fiora Gwen Illaoi Irelia Nasus Olaf Trundle Warwick")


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


def inside(item, part, items):
    """True when this part is anywhere in the item."""
    return any(int(p) == part or inside(p, part, items) for p in items[str(item)]["from"] if str(p) in items)


def later(key, role, part, items):
    """The name of an item this champion usually builds that needs the part, or None."""
    found = sorted(builds.BUILDS_OF.get(key, ()), key=lambda b: (b["role"] != role, -b["games"]))
    return next((items[str(i)]["name"] for b in found for i in b["items"] if str(i) in items and inside(i, part, items)), None)


def in_lane(game):
    """The enemies you meet in lane: your opponent first, and on the bottom lane both of them."""
    me, lane = game["me"], game["advice"].get("lane")
    found = [p for p in game["enemies"] if lane and p["key"] == lane["key"]]
    if me["role"] in ("Bot", "Support"):
        found += [p for p in game["enemies"] if p["role"] in ("Bot", "Support") and p not in found]
    return found


def tricks(game, items, own):
    """What fits this lane besides your item: [(how much, title, [items], why), ...]. 1 is the most."""
    me, lane = game["me"], game["advice"].get("lane")
    key, role, style = me["key"].lower(), me["role"], me["style"]
    enemies = in_lane(game) if role != "Jungle" else []  # A jungler has no lane to win.
    level, killed = lane["level"] if lane else 0, game.get("killed_by") or {}
    names, found = {i: items[str(i)]["name"] for i in (DARK_SEAL, TEAR, CLOTH, MANTLE) if str(i) in items}, []

    def deaths(enemy):
        return killed.get(enemy["key"].lower(), 0)

    # Anti-heal, in the form this champion can use
    wounds = BRAMBLE if style == "support tank" else item_logic.ANTI_HEAL.get(style, item_logic.ORB)
    partner = any(items[str(i)]["wounds"] for p in game["my_team"] if not p["me"] and p["role"] in ("Bot", "Support") and role in ("Bot", "Support")
                  for i in p["ids"] if str(i) in items)
    if str(wounds) in items and not partner and not any(items[str(i)]["wounds"] for i in own):
        for enemy in enemies:
            who, much = enemy["key"].lower(), 0
            if who in LANE_HEALERS:
                much = .8
            elif who in item_logic.HEALERS and (level < 0 or deaths(enemy)):
                much = .72
            if much and (wounds != BRAMBLE or who in BITERS):
                how = "when they attack you" if wounds == BRAMBLE else "with every hit of yours"
                found.append((much, f"Anti-heal for {enemy['champion']}", [wounds], f"{enemy['champion']} heals a lot in lane. This takes away 40% of it {how}."))
                break

    # Dark Seal: cheap, and it pays off as long as the lane is still going
    if style in MAGES and DARK_SEAL in names and not {DARK_SEAL, MEJAI} & set(own) and game["time"] < EARLY:
        found.append((.55 if level <= -2 else .83 if 750 <= game["gold"] < 950 else .66, "Dark Seal", [DARK_SEAL], "Ability power and health for little gold, and it grows with every kill and assist. "
                      "Dying takes a part of that away."))

    # Tear for everybody whose usual items need it: the earlier, the sooner it is full
    target = game["advice"]["options"][0]["id"]
    if TEAR in names and TEAR not in own and game["time"] < EARLY and not any(inside(i, TEAR, items) for i in own):
        needs = later(key, role, TEAR, items)
        if needs and not inside(target, TEAR, items):
            found.append((.78, "Tear early", [TEAR], f"It fills up over time, so it is worth most when you buy it early. You need it for {needs}."))

    # One cheap defensive part, only against somebody who really kills you, and only when it is not wasted later
    enemy = enemies[0] if enemies and lane else None
    if enemy and style not in item_logic.MARKSMEN and style != "lethality":
        part = CLOTH if enemy["ad_share"] > .6 else MANTLE if enemy["ad_share"] < .4 else None
        danger = item_logic.STASIS_NEED.get(enemy["key"].lower(), 0) >= .85
        needs = part in names and part not in own and later(key, role, part, items)
        if needs and (level < 0 or deaths(enemy) or danger):
            why = f"{enemy['champion']} killed you {deaths(enemy)} times." if deaths(enemy) > 1 else f"{enemy['champion']} killed you already." if deaths(
                enemy) else f"You are behind {enemy['champion']}." if level < 0 else f"{enemy['champion']} can kill you in one moment."
            found.append((.84 if deaths(enemy) > 1 else .78 if deaths(enemy) or level < 0 else .68, f"{'Armor' if part == CLOTH else 'Magic resist'} first", [part],
                          f"{why} {names[part]} helps right now, and you need it later for {needs}."))

    # Boots and a ward
    boots = game["advice"]["boots"]
    some = [boots["id"]] if boots and BOOTS in own else [BOOTS] if not any(
        items[str(i)]["boots"] for i in own) and key != "cassiopeia" and str(BOOTS) in items else None
    if some:
        shots = next((p["champion"] for p in enemies if p["key"].lower() in champ_select.LONG_RANGE | champ_select.HOOKS), None)
        found.append((.74, "With boots", some, f"The shots of {shots} are easier to dodge when you are faster.") if shots else
                     (.6, "With boots", some, "You move faster in lane, and it is easier to dodge."))
    ward = [CONTROL_WARD] if str(CONTROL_WARD) in items and CONTROL_WARD not in own else []
    potion = [REFILLABLE] if game["time"] < EARLY and str(REFILLABLE) in items and not POTIONS & set(own) else []
    jungler = next((p for p in game["enemies"] if p["role"] == "Jungle"), None)
    hunted = jungler and role != "Jungle" and deaths(jungler)
    why = f"{jungler['champion']} killed you already. The ward shows them before they arrive." if hunted else "The ward shows the enemy jungler."
    if ward and potion:
        found.append((.8 if hunted else .58, "Safer in lane", ward + potion, why + " The potion fills up again at every back."))
    if ward:
        found.append((.79 if hunted else .5, "With a ward", ward, why))
    return found


def with_real(ours, main, real, game, own, items, name, target):
    """Our options and what real players bought, the best three of both: (options, players who had your gold)."""
    (mine, like), gold, lane = real, game["gold"], game["advice"].get("lane")
    champion, rival = game["me"]["champion"], lane["key"].lower() if lane else None
    near = early_buys.near(mine, gold)
    points = early_buys.support(mine, like, rival, gold)
    wards = sum(CONTROL_WARD in r["buy"] for r in near) / len(near) if near else 0
    scored, known = [], {early_buys.core(o["buy"]) for o in ours}
    for o, start in zip(ours, early_buys.RULES):
        much = early_buys.worth(o["buy"], points, items)
        twin = any(o is not other and early_buys.core(o["buy"]) == early_buys.core(other["buy"]) for other in ours)
        scored.append((start + much * (wards if twin and CONTROL_WARD in o["buy"] else 1), o))
    for buy_this in points:
        _, same, _ = early_buys.counted(mine, buy_this, gold)
        if buy_this in known or same < early_buys.LEAST or MEJAI in buy_this or not all(str(i) in items for i in buy_this):
            continue
        paid, pool = buy(buy_this, own, items)
        if paid <= gold and slots(pool, items) <= SLOTS:
            left = 0 if target in pool else item_logic.cost_left(target, pool, items)[0]
            scored.append((early_buys.worth(buy_this, points, items), {
                "title": "Real players", "buy": sorted(buy_this, key=lambda i: -items[str(i)]["gold"]), "cost": paid, "rest": gold - paid, "left": left,
                "why": "It fits your gold and your champion."}))
    scored.sort(key=lambda s: -s[0])
    best = [o for _, o in scored[:3]]
    if main and main["buy"] and main in ours and main not in best:
        best[-1] = main
    for o in best:
        _, same, won = early_buys.counted(mine, early_buys.core(o["buy"]), gold)
        if same:
            o["why"] = f"{same} of {len(near)} real {champion} players with your gold bought this, {won} of them won." + (
                "" if o["title"] in ("Real players", "For your item") else f" {o['why']}")
    return best, len(near)


def baskets(game, items, real=None):
    """What you could buy right now: {"first", "options": [...], "item", "next"}, or None when this is not the time for it.

    An option has "title", "buy" (items), "cost", "rest" (gold you keep), "left" (what your item costs after that) and "why". The first one fits best.
    tip: (name, gold) is what would fit this lane better still, and how much gold is missing.
    next: (item, gold) is the next bigger part, and how much gold is missing for it.
    real: (first backs of your champion in your role, those of champions like yours), for the first back. players: how many had your gold.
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
                whole = sum(items[str(i)]["gold"] for i in some if items[str(i)]["from"])
                fits.append((left - WHOLE * whole, len(some), left, paid, some))
        if not fits:
            return None
        *_, left, paid, some = min(fits)
        return {"title": title, "buy": [*sorted(some, key=lambda i: -items[str(i)]["gold"]), *extra], "cost": paid, "rest": gold - paid, "left": left,
                "why": why}

    # Parts of your item first when a big one is possible. Otherwise what fits the lane.
    main = option("For your item", [], f"Everything you buy goes into {name}.")
    found = []
    if main and main["buy"]:
        big = any(items[str(i)]["from"] and items[str(i)]["gold"] >= BIG_PART for i in main["buy"])
        found.append((.95 if big else .82, main))
    early = not any(len(items[str(i)]["from"]) >= 2 and items[str(i)]["gold"] >= 2000 for i in own)  # Nothing is finished yet.
    tip = None
    for much, title, extra, why in tricks(game, items, own):
        if not early and title not in ("With boots", "With a ward"):
            continue
        fits = option(title, extra, why)
        if fits:
            found.append((much, fits))
        elif title.startswith("Anti-heal") and much >= .8 and not tip:
            need = item_logic.cost_left(extra[0], own, items)[0] - gold
            tip = (items[str(extra[0])]["name"], need) if need > 0 else None
    found.sort(key=lambda f: -f[0])
    clear = []
    for _, o in found:
        same = [sorted(c["buy"]) for c in clear]
        ward = CONTROL_WARD in o["buy"] and any(CONTROL_WARD in c["buy"] for c in clear)
        if sorted(o["buy"]) not in same and not ward:
            clear.append(o)
    if main and main["buy"] and sorted(main["buy"]) not in [sorted(c["buy"]) for c in clear[:3]]:  # The way to your item is always among them.
        clear = [*[c for c in clear if c is not main][:2], main]

    clear, players, first = clear[:3], None, first_back(game, items)
    if first and real:
        clear, players = with_real(clear, main, real, game, own, items, name, item)

    # The next bigger part. Parts of parts count only when nothing bigger is missing.
    prices = {i: item_logic.cost_left(i, own, items)[0] for some in every for i in some}
    more = [(cost - gold, i) for i, cost in prices.items() if cost > gold]
    need = min([m for m in more if items[str(m[1])]["from"]] or more, default=None)
    return {"first": first, "players": players, "options": clear, "item": name, "next": (need[1], need[0]) if need else None, "tip": tip}
