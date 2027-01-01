"""You with one champion against another: what real games say, which items win there, and what to look out for.

The numbers come from the real games on this PC. What to look out for are our own rules, from how the abilities work.
"""

import champ_select
import item_logic
from item_logic import name_set

ENOUGH = 30  # With fewer real games against exactly this opponent, opponents who play alike count too.
ITEM_ENOUGH = 10  # An item is shown from this many games on.
ITEM_PULL = 20  # Items with few games are pulled towards the average, so a few lucky games cannot win.
FIRST = 3  # Only the first items. Later ones are mostly finished in games that are won already.
LIST_ENOUGH = 30

STOPPED = name_set("Ahri Amumu Blitzcrank DrMundo Elise Ezreal LeeSin Morgana Nidalee Thresh Zoe")  # The first minion stops their best shot.


def results(lanes, key):
    """[(opponent, games, wins, careful win rate), ...] with enough real games, the best one first."""
    found = [(rival, games, wins, champ_select.careful(games, wins)) for (champion, rival), (games, wins) in lanes.items()
             if champion == key and rival and games >= LIST_ENOUGH]
    return sorted(found, key=lambda f: -f[3])


def items_against(games, rival, champions, items):
    """Which of the first items win most against this opponent.

    Returns {"games", "wins", "alike", "items": [(item, games, wins, share now, share usually), ...]}. alike: there were too few games
    against exactly this champion, so opponents of the same kind count too.
    """
    exact = [g for g in games if g["rival"] == rival]
    alike = len(exact) < ENOUGH
    style = champ_select.style_of(rival, champions)
    far = champions[rival]["attackrange"] > 300

    def same(other):
        return other in champions and champ_select.style_of(other, champions) == style and (champions[other]["attackrange"] > 300) == far
    some = [g for g in games if same(g["rival"])] if alike else exact

    def built(rows):
        counted = {}
        for g in rows:
            for item in dict.fromkeys(i[0] for i in g["items"][:FIRST]):
                if str(item) in items and not items[str(item)]["boots"]:
                    entry = counted.setdefault(item, [0, 0])
                    entry[0] += 1
                    entry[1] += g["win"]
        return counted
    now, usual = built(some), built(games)
    average = sum(g["win"] for g in some) / len(some) if some else .5
    rows = [(item, n, wins, n / len(some), usual[item][0] / len(games)) for item, (n, wins) in now.items() if n >= ITEM_ENOUGH]
    rows.sort(key=lambda r: -(r[2] + ITEM_PULL * average) / (r[1] + ITEM_PULL))
    kind = "melee champions with critical hits" if style == "crit" and not far else item_logic.STYLE_WORDS.get(style, "champions like this")
    return {"games": len(some), "wins": sum(g["win"] for g in some), "alike": alike, "kind": kind,
            "items": rows}


def look_out(rival, champions):
    """What to look out for against this champion, the most important first. At most four sentences."""
    name, found = champions[rival]["name"], []
    style = champ_select.style_of(rival, champions)
    if rival in STOPPED:
        found.append(f"Stand behind minions. The first one stops the most important shot of {name}.")
    if rival in champ_select.DIVERS:
        found.append(f"{name} jumps on you. Keep your own way out, or your crowd control, until that jump was used.")
    if item_logic.STASIS_NEED.get(rival, 0) >= .85:
        found.append(f"{name} can kill you in one moment. Do not fight with half your health, go back a little earlier.")
    if item_logic.SHIELD_NEED.get(rival, 0) >= .7:
        found.append(f"One ability of {name} catches you and starts everything. Watch for it, and trade right after it missed.")
    if rival in champ_select.LONG_RANGE:
        found.append(f"{name} hits from far away. Keep moving, above all when you walk up for a minion.")
    if item_logic.heal_size({"key": rival}) >= .7:
        found.append(f"{name} heals a lot in long fights. Trade short, and think of an item with anti-heal.")
    if rival in champ_select.ANTI_ATTACK:
        found.append(f"{name} can stop or weaken basic attacks for a moment. Wait until that is over before you go on.")
    if rival in champ_select.BLOCKERS:
        found.append(f"{name} can block shots. Hold your best one until the block was used.")
    if rival in item_logic.HEAVY_CC and len(found) < 3:
        found.append(f"{name} has strong crowd control. Stay back while you do not see the enemy jungler.")
    if rival in champ_select.HYPER:
        found.append(f"{name} gets stronger the longer the game goes. Use every lead in lane for plates and dragons.")
    if style in ("tank", "support tank") and len(found) < 3:
        found.append(f"{name} is hard to kill. Do not use everything on one trade, hit again and again when it is free.")
    if len(found) < 2:
        far = champions[rival]["attackrange"] > 300
        found.append(f"{name} fights from range. Trade when the main ability was just used, then step back." if far else
                     f"{name} has to come close. Hit when they walk up for a minion, and step back before they answer.")
    return found[:4]
