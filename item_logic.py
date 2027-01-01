"""Item logic: works out how strong everyone is and ranks items for you.

How a suggestion is made, in this order:
1. What players of your champion really finish next: real ranked games with the same items first, then games like yours.
   A champion without saved games starts with the usual build (builds.py).
2. Only items that people build on your champion are suggested. Everything else needs a very good reason in this match.
3. The enemies: how strong each one is, their damage type, armor, magic resist, health, healing and crowd control. Every rule
   counts as much as real players follow it.
4. How your lane goes: far behind, behind, even, ahead or far ahead.
5. What you already own.
Item stats and prices come from Riot's Data Dragon.
"""

import re
from collections import Counter
from math import exp, log

import builds

# ---------- What kind of champion is it? ----------

STYLES = {
    "crit": "Akshan Aphelios Ashe Caitlyn Draven Gangplank Graves Jhin Jinx Kindred Lucian MissFortune Nilah "
            "Quinn Samira Senna Sivir Smolder Tristana Tryndamere Twitch Xayah Yasuo Yone Yunara Zeri",
    "onhit": "Belveth Kaisa Kalista KogMaw MasterYi Varus Vayne",
    "adcaster": "Corki Ezreal",
    "lethality": "Jayce Kayn Khazix Naafiri Pyke Qiyana Rengar Shaco Talon Zed",
    "fighter": "Aatrox Ambessa Briar Camille Darius Fiora Garen Gnar Hecarim Illaoi Irelia JarvanIV Jax Kled "
               "LeeSin MonkeyKing Nasus Nocturne Olaf Pantheon RekSai Renekton Riven Sett Shyvana Trundle Udyr "
               "Urgot Vi Viego Volibear Warwick XinZhao Yorick Zaahen",
    "mage": "Ahri Akali Anivia Annie AurelionSol Aurora Brand Ekko Elise Evelynn Fiddlesticks Fizz Heimerdinger "
            "Hwei Karthus Kassadin Katarina Kennen Leblanc Lissandra Locke Lux Malzahar Mel Morgana Neeko Nidalee "
            "Orianna Syndra Taliyah TwistedFate Veigar Velkoz Vex Viktor Xerath Ziggs Zoe Zyra",
    "battlemage": "Cassiopeia Lillia Mordekaiser Rumble Ryze Singed Swain Sylas Vladimir",
    "aphit": "Azir Diana Gwen Kayle Teemo",
    "enchanter": "Bard Ivern Janna Karma Lulu Milio Nami Rakan Renata Seraphine Sona Soraka Yuumi Zilean",
    "tank": "Alistar Amumu Blitzcrank Braum Chogath DrMundo Galio Gragas KSante Leona Malphite Maokai Nautilus "
            "Nunu Ornn Poppy Rammus Rell Sejuani Shen Sion Skarner TahmKench Taric Thresh Zac",
}
STYLE_OF = {name.lower(): style for style, names in STYLES.items() for name in names.split()}


def name_set(text):
    return {n.lower() for n in text.split()}


HEALERS = name_set("Aatrox Belveth Briar Darius DrMundo Fiddlesticks Fiora Gwen Illaoi Irelia Milio Nami Nasus Nidalee "
                   "Olaf Renekton Senna Seraphine Sona Soraka Swain Sylas Taric Trundle Vladimir Volibear "
                   "Warwick Yuumi Zac")
# Healing that decides fights. The other healers count for less than half.
BIG_HEALERS = name_set("Aatrox Briar DrMundo Fiddlesticks Soraka Swain Sylas Vladimir Warwick Yuumi Sona Illaoi Zac")
SHIELDERS = name_set("Janna Karma Lulu Milio Renata Rakan Sett Shen Seraphine Sona Ivern")
HEAVY_CC = name_set("Alistar Amumu Annie Ashe Blitzcrank Braum Chogath Elise Fiddlesticks Galio Leona Lissandra Lux Malzahar "
                    "Maokai Morgana Nautilus Neeko Rammus Rell Sejuani Skarner Syndra Taric Thresh TwistedFate "
                    "Veigar Zac Zyra")

# Roughly how much of the damage is physical, and how much the champion's strength is damage.
AD_SHARE = {"crit": .95, "onhit": .75, "adcaster": .75, "lethality": .97, "fighter": .88, "mage": .03,
            "battlemage": .05, "aphit": .12, "enchanter": .1, "tank": .3}
# Champions whose damage differs a lot from others of their style.
OWN_AD_SHARE = {"volibear": .5, "udyr": .65, "nasus": .75, "olaf": .8, "yorick": .7, "shen": .55, "drmundo": .45, "sion": .6,
                "skarner": .65, "poppy": .85, "ksante": .85, "taric": .35, "ornn": .5, "tahmkench": .2, "chogath": .15,
                "amumu": .1, "zac": .06, "galio": .05, "maokai": .15, "nunu": .06, "alistar": .15, "braum": .2,
                "gragas": .08, "warwick": .6, "teemo": .15, "kayle": .3, "corki": .7, "gangplank": .75, "kalista": .8,
                "pyke": .85, "elise": .08, "shaco": .45}
DAMAGE_ROLE = {"enchanter": .4, "tank": .55}
AUTO_ATTACKERS = {"crit", "onhit", "aphit"}
MARKSMEN = {"crit", "onhit", "adcaster"}

# ---------- Which items suit each style? ----------

# Items that at least half of the champions of a style really build, and in how many percent of their games. Counted from
# 7,840 builds in real ranked games on patch 26.24. Without any sign that people build them on your own champion, the app only
# suggests these, and only when the enemies are a good reason for it.
FOR_MOST = {
    "crit": {3031: 62, 3036: 38, 6673: 22, 3032: 22, 2523: 19, 3072: 10, 3026: 8, 3033: 8, 3046: 8},
    "onhit": {3124: 51, 6672: 41, 3302: 36, 3153: 14, 3032: 12, 6665: 9, 3036: 9, 3031: 9, 3091: 7, 3143: 6, 3139: 3},
    "adcaster": {3004: 43, 3078: 42, 3508: 30, 3036: 20, 3031: 20, 2517: 14, 6694: 8, 3033: 4, 3026: 4, 3156: 2, 3072: 1},
    "lethality": {6699: 60, 3179: 45, 3814: 28, 3036: 27, 2520: 21, 6695: 20, 6697: 15, 3142: 15, 6333: 12, 6694: 11, 2517: 9,
                  6696: 9, 3156: 4},
    "fighter": {6333: 35, 3071: 30, 3156: 10, 3026: 7, 3036: 7, 6695: 6, 3053: 6},
    "mage": {4645: 36, 3089: 27, 3157: 27, 4646: 16, 3135: 10, 3152: 8, 3137: 5, 3102: 4},
    "battlemage": {3152: 39, 4633: 38, 3157: 34, 3089: 27, 4646: 20, 4645: 11, 8010: 8},
    "aphit": {2510: 55, 4645: 46, 3157: 41, 3115: 39, 3089: 36, 4633: 27, 3135: 17, 3102: 6, 3100: 5, 4646: 5, 6653: 4},
    "enchanter": {6617: 37, 6620: 28, 3109: 20, 3222: 19, 3504: 19, 3107: 16, 2065: 13, 6616: 12, 6621: 8},
    "tank": {3068: 22, 2502: 19, 3084: 16, 3143: 15, 2504: 14, 3075: 14, 3742: 14, 3065: 13, 6665: 10, 3110: 10, 6664: 10,
             4401: 7, 3109: 6, 8020: 4},
    "support tank": {3190: 66, 3109: 59, 3050: 31, 2524: 11, 2525: 8, 8020: 5, 3110: 4},
}
STYLE_WORDS = {"crit": "marksmen", "onhit": "champions with strong attacks", "adcaster": "marksmen", "lethality": "assassins",
               "fighter": "fighters", "mage": "mages", "battlemage": "mages", "aphit": "mages who attack a lot",
               "enchanter": "supports who heal", "tank": "tanks", "support tank": "tank supports"}
# Full items with anti-heal, for the styles that can use them.
WOUND_ITEMS = {"crit": {3033}, "onhit": {3033}, "adcaster": {3033}, "lethality": {6609}, "fighter": {6609, 3075}, "tank": {3075},
               "mage": {3165}, "battlemage": {3165}, "aphit": {3165}, "enchanter": {3165}}

# The cheap part with anti-heal: Executioner's Calling, Bramble Vest or Oblivion Orb.
ORB = 3916
WOUNDS = (3033, 3075, 3165, 6609)  # The finished items with anti-heal.
ANTI_HEAL = {"crit": 3123, "onhit": 3123, "adcaster": 3123, "lethality": 3123, "fighter": 3123, "tank": 3076}  # Else the orb.

# Infinity Edge is never the first item (the user's rule). Real players agree: it is the first one in 1 of 1,000 games on the bottom lane.
NEVER_FIRST = {3031}
LATE = {3089, 3026, 3036, 3033, 6694, 3135, 3137}  # Only for champions without real games: usually not among the first two.
NEVER = {3041, 1082}  # Mejai's Soulstealer is never suggested. Dark Seal is only a part.
NEEDS_MANA = {6655, 3118, 2503, 3003, 3004, 6657, 2522, 3110, 3119, 3508, 2526}  # Wasted without mana.
LOST_CHAPTER = 3802  # One item from it is enough, so the other options skip it once it is used.
BIG_PART = 800  # With this much gold in parts, the app treats the item as the one you are building.
MANA_ITEMS = {6655, 3118, 2503, 6657, 3003}  # One of these is usually enough mana.

# Only for the tips in Matchups: who kills you in one moment, and who catches you. The items are learned, see learned.py.
# How much each champion is a reason for them, 1 is enough alone.
# Zhonya's Hourglass: an ultimate or a jump that kills you unless you are untouchable for a moment.
STASIS_NEED = {
    "zed": 1.1, "karthus": 1, "masteryi": 1, "fizz": 1, "rengar": 1, "fiddlesticks": .9, "nocturne": .85, "vi": .85, "talon": .85, "khazix": .85,
    "naafiri": .85, "camille": .85, "akali": .85, "katarina": .85, "samira": .85, "evelynn": .85, "briar": .85, "locke": .85, "diana": .75,
    "qiyana": .75, "kennen": .75, "kayn": .75, "shaco": .7, "veigar": .65, "kassadin": .65, "warwick": .6, "pantheon": .6, "monkeyking": .55,
    "syndra": .55, "jarvaniv": .5, "irelia": .5, "leesin": .5, "hecarim": .5, "viego": .5, "yone": .5, "ambessa": .5, "ekko": .5,
    "missfortune": .5, "tryndamere": .45, "caitlyn": .45, "yasuo": .4, "jax": .4, "xinzhao": .4, "kled": .4, "tristana": .4, "leblanc": .4}
# Banshee's Veil: one ability that catches you, and then you die.
SHIELD_NEED = {
    "blitzcrank": 1, "malzahar": 1, "morgana": .95, "ashe": .85, "thresh": .8, "zoe": .8, "skarner": .8, "leblanc": .7, "nautilus": .7, "pyke": .7,
    "lux": .7, "lissandra": .7, "twistedfate": .7, "elise": .65, "veigar": .6, "syndra": .6, "vi": .6, "nocturne": .6, "ahri": .55, "neeko": .5,
    "annie": .5, "varus": .5, "hwei": .5, "rammus": .5}
PLANNED = (18, 11, 6)  # Points for the items that champ select planned after your first one, so the plan only changes for a good reason.

# Only one item from each group may be owned. As soon as there are real games, learned.py finds these pairs itself.
GROUPS = [
    {3033, 3036, 6694, 3302, 3071}, {3135, 3137, 8010, 3302}, {3053, 3156, 6673, 2525},
    {3074, 3748, 6698, 6631}, {3078, 3100, 6662, 3508, 2510}, {3068, 6664}, {3003, 3004, 3119, 2526},
    {3102, 3814},
]
UPGRADED = {3040: 3003, 3042: 3004, 3121: 3119, 2530: 2526}
BOOT_UPGRADES = {3168: 3008, 3170: 3009, 3171: 3158, 3172: 3006, 3173: 3111, 3174: 3047, 3175: 3020}

MOUNTAIN_BONUS = .05  # Armor and magic resist per Mountain dragon, up to 4.

# Boots of champions that do not take the usual ones for their style. The build list has more.
OWN_BOOTS = {"jhin": 3009}
BASE_BOOTS = {"crit": 3006, "onhit": 3006, "aphit": 3006, "adcaster": 3158, "lethality": 3158, "fighter": 3158,
              "mage": 3020, "battlemage": 3020, "enchanter": 3158, "tank": 3158}

# ---------- Your lane ----------

LANE_NAMES = {-2: "far behind", -1: "behind", 0: "even", 1: "ahead", 2: "far ahead"}
# How big a lead has to be, as a share of the weaker player's strength and in points.
LANE_STEPS = {1: (.08, 500), 2: (.22, 1400)}
LANE_EASE = .65  # A state only ends when the lead shrinks to this part of the limit, so it does not flicker.
# ---------- Real games ----------

REAL_ENOUGH = 20  # With this many real games in your situation, they replace the usual build of the list,
REAL_CLEAR = 5  # as long as the most built item was finished in at least this many of them.
# How much the wider numbers count against the exact ones, in games. See chances().
WIDER = {"guide": 4, "all": 40, "place": 5, "same": 40}
MODEL = None  # What was learned from all real games: learned.Model. None before the first games are there.
ONLY_WHEN_NEEDED = {3157, 3102}  # Zhonya's Hourglass and Banshee's Veil only against somebody who makes them necessary (the user's rule).
NECESSARY = .14  # As a logarithm: these enemies make players build it 1.15 times as often.
OFTEN = .25  # Unless it is what this share of the champion's players builds next anyway.
WHOLE = .15  # A finished part, like Lost Chapter, is stronger than single pieces for the same gold, so it may cost this share more.
CHANCE_STEP = 16  # An item that is built 2.7 times as often as another one gets this many points more.
SEEN_ENOUGH = 20  # From this many real games on, the app trusts that an item nobody builds does not suit your champion.
RARE = .015  # An item that is built in fewer of all games of your champion is an accident.
SEEN_SHARE = .03  # An item is normal for your champion when it was finished in this share of its games, and in 2 at least.
FAR_ENOUGH = 10  # Games that got as far as yours, before the reason counts only them.

ABOUT = {
    2065: "team speed boost for fights and escapes", 2501: "health that also turns into damage",
    2502: "drains nearby enemies in long fights", 2503: "burn damage and mana", 2504: "big shield against magic damage",
    2510: "ability power, health and stronger attacks after abilities", 2512: "extra crits after your ultimate",
    2517: "damage plus healing in fights", 2520: "extra true damage on abilities", 2522: "stronger spells while you have mana",
    2523: "more damage from long range", 2524: "cheap tanky stats that help your team", 2525: "health that helps you survive burst",
    2526: "mana and stronger support", 3003: "ability power that grows with mana", 3004: "damage that grows with mana",
    3026: "brings you back once after dying", 3031: "your biggest crit damage boost", 3032: "attack speed, damage and crit in one item",
    3046: "lots of attack speed and movement", 3050: "strengthens your team after your ultimate",
    3053: "big shield when you get low", 3068: "burns everyone near you", 3071: "shreds armor for your whole team",
    3072: "strong life steal and damage", 3073: "attack speed after your ultimate", 3074: "area damage with life steal",
    3078: "damage, health and speed in one item", 3083: "huge health and healing out of combat",
    3084: "health that keeps growing", 3085: "attacks hit several enemies at once", 3087: "fast wave clear",
    3089: "boosts all your ability power", 3091: "attack speed with magic resist", 3094: "extra range on attacks",
    3095: "burst on your charged attack", 3100: "strong hit after each ability", 3107: "area heal for team fights",
    3109: "protects your carry", 3115: "attack speed and ability power", 3116: "your abilities slow enemies",
    3118: "stronger ultimate more often", 3119: "health and mana", 3124: "stacks attack speed and on-hit damage",
    3142: "speed to reach targets", 3152: "a dash with burst damage", 3153: "damage based on enemy health, with life steal",
    3161: "stronger abilities in long fights", 3181: "strong for pushing towers alone", 3190: "team shield against burst",
    3222: "frees an ally from crowd control", 3302: "damage and resistances together", 3504: "faster attacks for allies you heal or shield",
    3508: "crit, ability haste and mana", 3748: "damage from your health", 4005: "extra damage when you slow or lock enemies",
    4628: "more damage from far away", 4629: "speed and ability haste", 4633: "stronger the longer you fight, with healing",
    4645: "finishes low-health enemies", 4646: "burst with movement speed", 6610: "healing and crit on your first hit",
    6616: "boosts allies you heal or shield", 6617: "spreads healing to more allies", 6620: "healing that comes with damage",
    6621: "stronger heals and shields", 6631: "slows everyone around you", 6653: "burns high-health enemies",
    6655: "burst damage and mana", 6657: "scales with time, health and mana", 6662: "slows enemies and adds armor",
    6665: "armor and magic resist that grow in fights", 6672: "strong damage on every third attack",
    6673: "shield when you get low", 6675: "abilities come back faster as you attack", 6676: "executes low-health enemies",
    6692: "damage with a small shield", 6696: "ultimate back faster after kills", 6697: "damage that grows with kills",
    6698: "area damage and wave clear", 6699: "slows and bursts your target",
    8010: "wears down magic resist", 8020: "enemies near you take more magic damage", 3814: "blocks one enemy ability",
    3102: "blocks one enemy ability", 3157: "makes you untouchable for a moment", 6333: "delays damage you take",
    3036: "gets through armor", 3033: "gets through armor and cuts healing", 3135: "gets through magic resist",
    3137: "gets through magic resist", 3139: "removes crowd control", 3156: "shield against magic damage",
    6695: "weakens enemy shields", 3179: "extra true damage when you attack from hiding, and it clears wards", 3146: "both damage types, with healing", 6609: "health and damage that cuts healing", 3165: "cuts healing",
    3065: "makes all your healing stronger", 3075: "hurts attackers and cuts healing",
    3143: "slows nearby enemies and reduces crits", 4401: "speed and magic resist",
    6664: "burns enemies and gives magic resist", 3742: "speed to reach fights", 3110: "slows enemy attack speed", 6694: "slows low-health enemies",
}


def prepare_items(raw):
    """Keep only what we need from Data Dragon's item file."""
    items = {}
    for item_id, d in raw.items():
        text = re.sub(r"<[^>]+>", " ", d.get("description", ""))
        stats = d.get("stats", {})

        def percent(label):
            found = re.search(r"(\d+)%\s*" + label, text)
            return int(found.group(1)) if found else 0

        items[item_id] = {
            "name": d["name"], "gold": d["gold"]["total"], "from": d.get("from", []),
            "buy": bool(d["gold"]["purchasable"] and d.get("inStore", True)
                        and not d.get("requiredChampion") and not d.get("requiredAlly")),
            "maps": [m for m, ok in d.get("maps", {}).items() if ok],
            "boots": "Boots" in d.get("tags", []) or item_id.isdigit() and int(item_id) in BOOT_UPGRADES,  # Riot forgot one.
            "heals": bool({"LifeSteal", "SpellVamp"} & set(d.get("tags", []))),
            "ad": stats.get("FlatPhysicalDamageMod", 0), "ap": stats.get("FlatMagicDamageMod", 0),
            "armor": stats.get("FlatArmorMod", 0), "mr": stats.get("FlatSpellBlockMod", 0),
            "hp": stats.get("FlatHPPoolMod", 0), "crit": stats.get("FlatCritChanceMod", 0),
            "speed": stats.get("PercentAttackSpeedMod", 0),
            "armor_pen": percent("Armor Penetration"), "magic_pen": percent("Magic Penetration"),
            "tenacity": percent("Tenacity"), "wounds": percent("Wounds"),
        }
    return items


def prepare_champions(raw):
    keep = ("hp", "hpperlevel", "armor", "armorperlevel", "spellblock", "spellblockperlevel", "attackrange")
    return {c["id"].lower(): {"id": c["id"], "name": c["name"], "number": c["key"], "tags": c["tags"], "info": c["info"],
                              "mana": c["partype"] == "Mana", **{k: c["stats"][k] for k in keep}} for c in raw.values()}


def prepare_runes(raw):
    """Where Riot keeps the picture of every rune and every rune tree, by name and by number."""
    runes = [r for tree in raw for r in [tree, *(r for row in tree["slots"] for r in row["runes"])]]
    return {name: r["icon"] for r in runes for name in (r["name"], str(r["id"]))}


# ---------- Reading the players ----------

def guess_style(champ):
    """For champions that are newer than the list above."""
    tags, info = champ["tags"], champ["info"]
    magic = info["magic"] > info["attack"]
    first = tags[0] if tags else "Fighter"
    if first == "Marksman":
        return "crit"
    if first == "Tank":
        return "tank"
    if first == "Support":
        return "enchanter"
    if first == "Mage" or (first == "Assassin" and magic):
        return "mage"
    if first == "Assassin":
        return "lethality"
    return "battlemage" if magic else "fighter"


def owned_totals(player, items):
    owned = [items[str(i)] for i in player["ids"] if str(i) in items]
    return {k: sum(o[k] for o in owned) for k in ("ad", "ap", "armor", "mr", "hp", "crit")}, owned


def restyle(style, item_ids, items):
    """Change the style when the items show that the champion is played in an unusual way."""
    some = [items[str(i)] for i in item_ids if str(i) in items]
    ad_gold, ap_gold = sum(o["ad"] for o in some) * 35, sum(o["ap"] for o in some) * 20
    if ap_gold >= 1600 and ap_gold > ad_gold * 1.5 and style in ("tank", "fighter", "crit", "adcaster", "lethality", "onhit"):
        return "aphit" if style == "onhit" else "mage"
    if ad_gold >= 1750 and ad_gold > ap_gold * 1.5 and style in ("mage", "battlemage", "aphit", "enchanter", "tank"):
        if any(o["crit"] for o in some) or 3032 in item_ids:  # Yun Tal builds up its crit during the game.
            return "crit"
        return "fighter" if style == "tank" else "onhit" if len({3124, 3153, 3302, 6672} & set(item_ids)) >= 2 else "lethality"
    return style


def study(player, items, champions):
    """Add style, resistances, damage type and strength to a player."""
    key = player["key"].lower()
    champ = champions.get(key)
    totals, owned = owned_totals(player, items)

    # What they usually build comes first. Their real items count as soon as they have some.
    usual = builds.for_champion(key, player["role"])
    normal = STYLE_OF.get(key) or (guess_style(champ) if champ else "fighter")
    planned = restyle(normal, usual[0]["items"][:2], items) if usual else normal
    ad_gold, ap_gold = totals["ad"] * 35, totals["ap"] * 20
    tank_gold = totals["armor"] * 20 + totals["mr"] * 20 + totals["hp"] * 2.67
    style = planned
    if ad_gold + ap_gold >= 1500 and restyle(planned, player["ids"], items) != planned:
        style = restyle(normal, player["ids"], items)
    elif normal == "tank" and tank_gold >= 1500 and tank_gold > ad_gold + ap_gold:
        style = "tank"

    ad_share = OWN_AD_SHARE.get(key, AD_SHARE[style])
    if ad_gold + ap_gold >= 1500:
        ad_share = (ad_share + ad_gold / (ad_gold + ap_gold)) / 2

    level = max(1, player["level"])
    growth = (level - 1) * (0.7025 + 0.0175 * (level - 1))

    def total(stat, bonus):
        return (champ[stat] + champ[stat + "perlevel"] * growth + bonus) if champ else bonus + 60

    mountains = min(4, player.get("dragons", []).count("Mountain"))
    hardened = 1 + MOUNTAIN_BONUS * mountains
    sources = [f"level {level}"]
    if owned:
        sources.append("items")
    if mountains:
        sources.append(f"{mountains} Mountain dragon{'s' if mountains > 1 else ''}")

    k, d, a = player["kda_numbers"]
    value = sum(o["gold"] for o in owned)
    player.update(
        style=style, ad_share=ad_share, armor=total("armor", totals["armor"]) * hardened,
        mr=total("spellblock", totals["mr"]) * hardened, sources=" + ".join(sources),
        hp=total("hp", totals["hp"]), bonus_hp=totals["hp"], crit=totals["crit"],
        heals=key in HEALERS or any(o["heals"] and o["gold"] >= 900 for o in owned),  # Starter items do not count.
        ranged=bool(champ and champ["attackrange"] > 300), worth=value,
        strength=max(500, value + 300 * level + 150 * k + 75 * a - 100 * d + 5 * player["cs"]
                     + 150 * len(player.get("dragons", []))),
    )


def lane_level(mine, theirs, before=None):
    """From -2 (far behind) to 2 (far ahead). A state that started before is kept a little longer."""
    lead = mine - theirs
    share, side, level = abs(lead) / max(500, min(mine, theirs)), 1 if lead > 0 else -1, 0
    for step, (part, points) in LANE_STEPS.items():
        ease = LANE_EASE if before and before * side >= step else 1
        if share >= part * ease and abs(lead) >= points * ease:
            level = step * side
    return level


def lane_state(me, enemies, gold, before=None, chosen=None, sure=False):
    """Compare you with the enemy in your role. Returns None without a lane, for example in ARAM.

    chosen is the opponent you told the app. When you said it during the match (sure), it always counts. When you said it in
    champ select, it only counts if the game does not know the roles, because the game knows them better by now.

    It uses the same strength points as the rest of the app, without the team's dragons. Your unspent gold can close
    a gap in items, but it never counts as a lead, because nobody can see how much gold the enemy still has.
    """
    told = next((p for p in enemies if chosen and p["key"].lower() == chosen), None)
    rival = next((p for p in enemies if p["role"] == me["role"] and p["role"] != "-"), None)
    if told and (sure or not rival):
        rival = told
    if not rival:
        return None
    unspent = min(gold, max(0, rival["worth"] - me["worth"]))
    mine = me["strength"] - 150 * len(me.get("dragons", [])) + unspent
    theirs = rival["strength"] - 150 * len(rival.get("dragons", []))
    level, ad = lane_level(mine, theirs, before), rival["ad_share"]
    return {"level": level, "name": LANE_NAMES[level], "rival": rival["champion"], "key": rival["key"],
            "told": told["champion"] if told and told is not rival else None,  # Whom you chose, when the game knows better.
            "lead": mine - theirs, "ad": ad, "mine": mine, "theirs": theirs, "unspent": unspent,
            "damage": "attack" if ad > .6 else "magic" if ad < .4 else "mixed", "attacks": rival["style"] in AUTO_ATTACKERS,
            "facts": [("item gold", me["worth"], rival["worth"]), ("level", me["level"], rival["level"]),
                      ("CS", me["cs"], rival["cs"]),
                      ("K/D/A", "/".join(map(str, me["kda_numbers"])), "/".join(map(str, rival["kda_numbers"])))]}


def real_next(rows, finished, level):
    """What players of your champion finished next in real games, in the situation closest to yours.

    rows: [{"win": bool, "items": [(item, minute, lane state), ...]}, ...] for your champion and role.
    """
    done = len(finished)
    rows = [r for r in rows if len(r["items"]) > done and r["items"][done][0] not in finished]
    lane = None if level is None else (level > 0) - (level < 0)
    groups = [(rows, "")]
    if done:
        groups = [([r for r in rows if {i[0] for i in r["items"][:done]} == finished], " after the same items"),
                  ([r for r in rows if r["items"][0][0] in finished], " after the same first item"), (rows, "")]
    in_lane = (" when behind", " in an even lane", " when ahead")[(lane or 0) + 1]
    enough = False
    for some, what in ((g, w) for group, words in groups for g, w in (
            ([r for r in group if r["items"][done][2] == lane], words + in_lane), (group, words))):
        found = {}
        for r in some:
            entry = found.setdefault(r["items"][done][0], [0, 0])
            entry[0] += 1
            entry[1] += r["win"]
        enough = len(some) >= REAL_ENOUGH and max(games for games, _ in found.values()) >= REAL_CLEAR
        if enough:
            break
    total, wins = len(some), sum(r["win"] for r in some)
    average = wins / total if total else .5

    def worth(item):  # How often it is built, corrected a little by how often it won.
        games, won = found[item]
        return games / total * (1 + 2 * ((won + 20 * average) / (games + 20) - average))
    return {"total": total, "wins": wins, "what": what, "items": found, "order": sorted(found, key=worth, reverse=True),
            "worth": {i: worth(i) for i in found}, "enough": enough}


def chances(games, role, finished, level, guide):
    """How likely players of your champion finish each item next, as {item: share}.

    games: all real games of the champion, as [{"role", "win", "items": [(item, minute, lane state), ...]}, ...]. Games in your
    role with exactly the items you have say the most, in a lane like yours above all. Where they are few, the games at the same
    point of the build fill the gap, then everything that is ever built on the champion, and in the end the guide. Among all
    games, those that share more of your items count more, so an item that people build instead of yours stays away.
    A won game counts a little more.
    """
    place, shares, lane = len(finished), dict(guide), None if level is None else (level > 0) - (level < 0)

    def mix(some, wider, number=None):
        """Count some games: item number so many of each, or all of its items, which then count as one together.

        The more games there are, the less the wider numbers count that are known already.
        """
        found, total = {}, 0
        for g in some:
            built = [i[0] for i in g["items"]]
            weight = (len(finished & set(built)) / place) ** 2 if place and number is None else 1
            new = [i for i in (built if number is None else built[number:number + 1]) if i not in finished]
            total += weight
            for i in new:
                found[i] = found.get(i, 0) + weight * (1.1 if g["win"] else .9) / len(new)
        return {i: (found.get(i, 0) + wider * shares.get(i, 0)) / (total + wider) for i in {**shares, **found}}
    this_far = [g for g in games if len(g["items"]) > place]
    same = [g for g in this_far if g["role"] == role and {i[0] for i in g["items"][:place]} == finished]
    shares = mix(games, WIDER["guide"])
    shares = mix(this_far, WIDER["all"], place)
    shares = mix(same, WIDER["place"], place)
    return mix([g for g in same if (g["items"][place][2] or 0) == lane], WIDER["same"], place)


def seen_items(games, role, done=0):
    """What players of a champion really build. Your role alone counts when it has enough games.

    Returns {"total": games, "share": {item: share}, "far": games with more finished items than you have, "built": {item: how
    many of those had it}}. The share of an item is the bigger one of two: among all games, and among the long games for the
    items after the second.
    """
    same = [g for g in games if g["role"] == role]
    found = [[i[0] for i in g["items"]] for g in (same if len(same) >= SEEN_ENOUGH else games)]

    def count(some):
        times = {}
        for some_items in some:
            for i in set(some_items):
                times[i] = times.get(i, 0) + 1
        return times
    late, far = [f[2:] for f in found if len(f) > 2], [f for f in found if len(f) > done]
    times, late_times = count(found), count(late) if len(late) >= SEEN_ENOUGH else {}
    return {"total": len(found), "times": times, "far": len(far), "built": count(far),
            "share": {i: max(n / len(found), late_times.get(i, 0) / max(1, len(late))) for i, n in times.items()}}


def follow_build(options, finished, chosen, items, map_number):
    """The build you are on: the one your finished items belong to, otherwise the usual one.

    Returns (build, how well it matches, other builds).
    """
    def sold(item_id):
        item = items.get(str(item_id))
        return bool(item and item["buy"] and str(map_number) in item["maps"])

    usable = [b for b in options if b["items"][0] in finished or sold(b["items"][0])] or options
    have = finished | ({chosen} if chosen else set())

    def match(b):
        return sum(1 if n else 2 for n, i in enumerate(b["items"]) if i in have)
    if not usable:
        return None, 0, []
    best = max(usable, key=match)
    return best, match(best), [b for b in usable if b is not best]


def listing(players, limit=2):
    names = [p["champion"] for p in players[:limit]]
    return " and ".join(names)


def heal_size(player):
    """How much players buy anti-heal because of this enemy, from 0 to 1.2. Without real games a rough guess."""
    key = player["key"].lower()
    if MODEL:
        some = [MODEL.effects["enemy"][f"{i} {key}"] for i in WOUNDS if f"{i} {key}" in MODEL.effects["enemy"]]
        if some:
            return clamp(sum(some) / len(some) / .35, 0, 1.2)
    return 1 if key in BIG_HEALERS else .4 if key in HEALERS else .2


def judge_healing(need, healers, allies, style, done, mine):
    """Decide if anti-heal is worth a full item. Returns (points, sentence for the window).

    Anti-heal does not stack, so one teammate having it is often enough. Champions that carry with
    attacks lose a lot of damage by buying it early, so they get their main damage items first.
    """
    if mine:
        return -15, "you already have it"
    if not healers or need < .9:
        return -14, "not needed, the enemies heal too little"
    names = listing(healers)
    if allies and need < 3:
        return -14, f"{listing(allies)} already {'have' if len(allies) > 1 else 'has'} it, and it does not stack"
    if style in MARKSMEN and done < 2:
        return -40, f"useful against {names}, but finish 2 damage items first"
    points = clamp(need * 16, 0, 56) * (.6 if allies else 1)
    return points, f"worth buying against {names}"


def clamp(value, low, high):
    return max(low, min(high, value))


def together(item_id, others):
    """False when nobody can or does own this item together with one of the others."""
    if MODEL:
        return MODEL.fits(item_id, others)
    return not any(item_id in g and g & set(others) for g in GROUPS)


def often(size):
    """A logarithm in words: "1.4 times as often"."""
    return f"{exp(size):.1f} times as often"


# ---------- Suggestions ----------

def cost_left(item_id, owned_ids, items):
    """Gold still needed, counting parts you already own. Returns (gold, parts used)."""
    pool, used = list(owned_ids), []

    def saved(i):
        total = 0
        for part in items.get(str(i), {}).get("from", []):
            part = int(part)
            if part in pool:
                pool.remove(part)
                used.append(part)
                total += items.get(str(part), {}).get("gold", 0)
            else:
                total += saved(part)
        return total

    return max(0, items[str(item_id)]["gold"] - saved(item_id)), used


def needs_part(item_id, part, items):
    """True if the item is built from this part, directly or through a smaller item."""
    return any(int(p) == part or needs_part(p, part, items) for p in items.get(str(item_id), {}).get("from", []))


def ways_to_buy(item, pool, items):
    """Every way to buy this item or only parts of it, as lists of items. pool: the parts you own that are not counted yet."""
    if item in pool:
        pool.remove(item)
        return [[]]
    found = [[]]
    for part in (int(p) for p in items[str(item)]["from"] if str(p) in items):
        found = [one + two for one in found for two in ways_to_buy(part, pool, items)]
    return [*found, [item]]


def buy(some, own, items):
    """Buy these one after the other, the expensive ones first, like the shop counts it: (gold, what you own after that)."""
    pool, paid = list(own), 0
    for item in sorted(some, key=lambda i: -items[str(i)]["gold"]):
        cost, used = cost_left(item, pool, items)
        paid += cost
        for part in used:
            pool.remove(part)
        pool.append(item)
    return paid, pool


def slots(pool, items):
    return len([i for i in pool if items[str(i)]["gold"]])


def best_parts(item_id, owned_ids, items, gold, extra=(), most=6):
    """What to buy for an item with this gold: (items, gold spent, gold left to pay), or None. extra is bought as well.

    The most gold goes into the item, and a finished part may cost WHOLE of its price more. Checked with 2,803 visits to the shop in
    real games: in 85 of 100 these are exactly the parts the player bought.
    """
    fits = []
    for some in ways_to_buy(item_id, list(owned_ids), items):
        paid, pool = buy([*some, *extra], owned_ids, items)
        if paid <= gold and slots(pool, items) <= most:
            left = 0 if item_id in some else cost_left(item_id, pool, items)[0]
            whole = sum(items[str(i)]["gold"] for i in some if items[str(i)]["from"])
            fits.append((left - WHOLE * whole, len(some), left, paid, some))
    if not fits:
        return None
    *_, left, paid, some = min(fits)
    return sorted(some, key=lambda i: -items[str(i)]["gold"]), paid, left


def next_part(item_id, owned_ids, items, gold):
    """The biggest part that is worth buying right now, or None."""
    found = best_parts(item_id, owned_ids, items, gold, most=99)
    return found[0][0] if found and found[0] else None


KNOWN = set(ABOUT) | set(builds.ITEMS.values())  # Every item we can suggest.


def use_model(model):
    """From now on the suggestions use what was learned. New items that players build are known then, too."""
    global MODEL
    MODEL = model
    if model:
        KNOWN.update(model.items)


def choices_for(key, items, map_number=11, role=None):
    """Items the user can choose from: (this champion's usual items in the usual order, all items from cheap to expensive)."""
    good = [i for i in KNOWN if str(i) in items and items[str(i)]["buy"] and str(map_number) in items[str(i)]["maps"]]
    usual = list(dict.fromkeys(i for b in builds.for_champion(key, role) for i in b["items"] if i in good))
    return usual, sorted(good, key=lambda i: (items[str(i)]["gold"], items[str(i)]["name"]))


def advise(game, items, champions):
    """Return suggestions for the user, or None when there is not enough data."""
    everyone = game["my_team"] + game["enemies"]
    if not items or not champions or not game["me"] or not game["enemies"]:
        return None
    for p in everyone:
        study(p, items, champions)
    average_all = sum(p["strength"] for p in everyone) / len(everyone)
    for p in everyone:
        p["power"] = round(100 * p["strength"] / average_all)

    me, enemies = game["me"], sorted(game["enemies"], key=lambda p: -p["strength"])
    average = sum(p["strength"] for p in enemies) / len(enemies)
    for p in enemies:
        p["killed_me"] = (game.get("killed_by") or {}).get(p["key"].lower(), 0)
        p["weight"] = (p["strength"] / average) ** 1.5 * (1 + .12 * min(3, p["killed_me"]))  # Who kills you matters more.
        p["threat"] = p["weight"] * DAMAGE_ROLE.get(p["style"], 1)

    threat = sum(p["threat"] for p in enemies)
    ad = sum(p["threat"] * p["ad_share"] for p in enemies) / threat 
    healers = [p for p in enemies if heal_size(p) >= .5]
    bulky = [p for p in enemies if p["bonus_hp"] >= 700 and p["strength"] >= average * .85]
    heal_need = sum(p["weight"] * heal_size(p) for p in healers)
    healers.sort(key=lambda p: -p["weight"] * heal_size(p))
    ally_wounds = [p for p in game["my_team"] if not p["me"]
                   and any(items[str(i)]["wounds"] for i in p["ids"] if str(i) in items)]
    owned_ids = [i for i in me["ids"] if str(i) in items]
    finished = {UPGRADED.get(i, i) for i in owned_ids}
    style, key = me["style"], me["key"].lower()
    lane = lane_state(me, enemies, game["gold"], game.get("lane_before"), game.get("rival"), game.get("rival_sure"))
    if lane and "lane_example" in game:
        lane.update(level=game["lane_example"], name=LANE_NAMES[game["lane_example"]])
    push = lane["level"] if lane else 0
    chosen = game.get("chosen")  # The item the user picked instead of our suggestion.
    built = finished & KNOWN
    done = len(built)

    # The build to follow. Your own saved games replace the order of the list once there are enough of them.
    build, match, others = follow_build(builds.for_champion(key, me["role"]), built, chosen, items, game["map"])
    games = game.get("games") or []  # Real games of your champion in every role.
    role = me["role"] if me["role"] in builds.ROLES else builds.MAIN_ROLE.get(key)
    level = lane["level"] if lane and done else None  # The first item is the same in every lane.
    real = real_next([g for g in games if g["role"] == role], built, level)
    if not real["enough"]:
        real = None
    # A handful of odd games never makes an item normal, in no role and however few games there are with exactly your items.
    ever = Counter(i[0] for g in games for i in g["items"])
    rare = {i for i in ever if ever[i] < max(2, RARE * len(games))} if len(games) >= SEEN_ENOUGH else set()
    order = [i for i in build["items"] if i not in finished] if build else []
    also_first = [b["items"][0] for b in others if b["items"][0] not in finished and b["items"][0] != order[0]] if order and not done else []
    if real:
        order = [i for i in real["order"] if i not in NEVER | rare and real["items"][i][0] >= max(2, .04 * real["total"])]
        if not done:
            order = [i for i in order if i not in NEVER_FIRST]
            also_first, order = order[1:3], order[:1] or [build["items"][0]]
    # What champ select told you stays the plan, so the match does not begin with something else.
    plan = game.get("plan")
    plan = plan if plan and plan["key"] == key and plan["first"] not in finished - built else None
    planned = []
    if plan and not done and str(plan["first"]) in items:
        also_first = [i for i in [*order[:1], *also_first] if i != plan["first"]][:2]
        order = [plan["first"], *(i for i in order if i != plan["first"])]
        order = order if not real else order[:1]
    elif plan and built == {plan["first"]}:
        planned = plan["behind" if push < 0 else "ahead" if push > 0 else "even"]
    also_first = list(dict.fromkeys(also_first))
    usual, kind = set(order) | set(also_first), "support tank" if style == "tank" and role == "Support" else style

    # What people really build on your champion. Everything else needs a good reason in this match.
    seen_all = seen_items(games, role, done)
    normal = usual | {i for b in builds.BUILDS_OF.get(key, ()) for i in b["items"]} | {
        i for i, share in seen_all["share"].items() if share >= SEEN_SHARE and seen_all["times"][i] >= 2 and i not in rare}
    for_most = set(FOR_MOST[kind]) if champions.get(key, {}).get("mana", True) else set(FOR_MOST[kind]) - NEEDS_MANA
    if seen_all["total"] < SEEN_ENOUGH:
        normal |= for_most
    counted, total = (seen_all["built"], seen_all["far"]) if seen_all["far"] >= FAR_ENOUGH else (seen_all["times"], seen_all["total"])
    allowed = (normal | for_most | set(seen_all["times"])) & KNOWN - NEVER
    # What all real players change because of these enemies, your lane, your rune and the items you have.
    strong = {p["key"].lower(): clamp(p["weight"], .5, 1.6) for p in enemies}
    rival_key, state = lane["key"].lower() if lane else None, push if done else 0  # The first item is the same in every lane.

    theirs = [UPGRADED.get(i, i) for p in enemies for i in p["ids"] if UPGRADED.get(i, i) in KNOWN]  # What they have finished.

    def learned(item_id):
        return MODEL.effect(item_id, key, strong, rival_key, built, me.get("keystone_id", 0), state, theirs) if MODEL else (0, {}, {})
    if chosen:
        allowed.add(chosen)

    has_wounds = any(items[str(i)]["wounds"] for i in owned_ids)

    wound_points, wound_note = judge_healing(heal_need, healers, ally_wounds, style, done, has_wounds)
    cheap = items.get(str(ANTI_HEAL.get(style, ORB)))
    if cheap and wound_points == -40:
        wound_note += f". {cheap['name']} ({cheap['gold']} gold) is the cheap way to have it sooner"
    elif cheap and wound_points > 0 and cheap["wounds"] >= max(i["wounds"] for i in items.values()):
        wound_note += f". {cheap['name']} ({cheap['gold']} gold) is enough for now, it cuts as much as the full item"

    # How likely players of your champion finish each item next. A champion without real games gets the guide's order.
    guide = dict(zip([i for i in build["items"] if i not in finished] if build else [], (.5, .2, .07, .03)))
    rest = {i: FOR_MOST[kind][i] * (.2 if i in LATE and done < 2 else 1) for i in for_most - finished - set(guide)}
    guide.update({i: .2 * weight / sum(rest.values()) for i, weight in rest.items()})
    chance = chances(games, role, built, level, guide)
    if not chosen or chosen not in ONLY_WHEN_NEEDED:
        for item_id in ONLY_WHEN_NEEDED if MODEL else ():
            needed_now = sum(size for against in learned(item_id)[1:] for size in against.values()) >= NECESSARY or chance.get(item_id, 0) >= OFTEN
            if not needed_now and str(item_id) in items and items[str(item_id)]["gold"] - cost_left(item_id, owned_ids, items)[0] < BIG_PART:
                allowed.discard(item_id)
                order, also_first = [i for i in order if i != item_id], [i for i in also_first if i != item_id]
                planned = [i for i in planned if i != item_id]
    best_chance = max((share for i, share in chance.items() if i in allowed), default=0)
    scored, spare = [], []
    for item_id in sorted(allowed):
        item = items.get(str(item_id))
        if not item or not item["buy"] or str(game["map"]) not in item["maps"] or item_id in finished:
            continue
        if not together(item_id, finished) or not done and item_id in NEVER_FIRST and item_id != chosen:
            continue
        reasons, place = [], order.index(item_id) if item_id in order else None  # Its place in the usual build.
        fit = 100 + CHANCE_STEP * log((chance.get(item_id, 0) + .004) / (best_chance + .004))
        change, alone, answers = learned(item_id)
        fit += CHANCE_STEP * change
        because = sorted(((size, e) for e, size in alone.items() if size >= log(1.12)), reverse=True)[:2]
        if because:
            names = " and ".join(champions[e]["name"] if e in champions else e for _, e in because)
            reasons.append((20 + 60 * because[0][0], f"players build it {often(because[0][0])} against {names}" if len(because) == 1 else
                            f"players build it more often against {names} ({exp(because[0][0]):.1f} and {exp(because[1][0]):.1f} times)"))
        theirs_most = max(answers, key=answers.get, default=None)
        if theirs_most and MODEL.times(item_id, "item", theirs_most) >= 1.15 and str(theirs_most) in items:
            has = next(p["champion"] for p in enemies if any(UPGRADED.get(i, i) == theirs_most for i in p["ids"]))
            size = MODEL.times(item_id, "item", theirs_most)
            reasons.append((20 + 60 * log(size), f"built {size:.1f} times as often when an enemy has {items[str(theirs_most)]['name']}, like {has} now"))
        if MODEL and state:
            in_lane = MODEL.times(item_id, "lane", (state > 0) - (state < 0))
            if in_lane >= 1.1:
                reasons.append((18, f"built {in_lane:.1f} times as often {'ahead' if state > 0 else 'behind'} in lane"))
        now = chance.get(item_id, 0) * exp(change)  # How likely it is in this match.

        plain = fit
        name, counted_as = me["champion"], build["role"] if build else None
        as_role = f" as {counted_as}" if counted_as and me["role"] not in (counted_as, "-") else ""
        if real and item_id in real["items"]:
            times, won = real["items"][item_id]
            seen = f"finished {'first' if not done else 'next'} in {times} of {real['total']} real games{real['what']} ({won} won)"
        elif real:
            seen = None
        else:
            seen = f"usual first item for {name}{as_role}" if not done else f"usually built next on {name}{as_role}"
        if not done and place == 0:
            also = [items[str(i)]["name"] for i in also_first if str(i) in items]
            text = seen or f"your own first item for {name}"
            if also and not real:
                text += f" ({' or '.join(also)} also works)"
            reasons.append((60, text))
        elif not done and item_id in also_first:
            reasons.append((58, seen if real else f"other good first item for {name}"))
        elif place is not None:
            reasons.append((30 if real else 4, seen if done or real else f"usually built later on {name}"))
        if plan and not done and item_id == plan["first"]:
            fit += 30  # Champ select has told you this one.
        if item_id in planned:
            fit += PLANNED[min(planned.index(item_id), len(PLANNED) - 1)]
            reasons.append((29, "planned in champ select" if plan.get("select") else "fits these enemies"))
        if place is None and item_id not in also_first and counted.get(item_id):
            reasons.append((2, f"built in {counted[item_id]} of {total} real {name} games"
                            + (" that got this far" if done and total == seen_all["far"] else "")))
        elif place is None and item_id not in also_first and item_id in for_most:
            reasons.append((1, f"many {STYLE_WORDS[kind]} build it"))
        found = {"id": item_id, "name": item["name"], "base": fit, "plain": plain, "why": reasons}
        (scored if item_id == chosen or item_id in normal or now >= SEEN_SHARE and item_id not in rare else spare).append(found)
    if len(scored) < 2:  # Nearly everything normal is owned already.
        scored += sorted(spare, key=lambda f: -f["base"])[:2 - len(scored)]

    def with_parts(s, pool):
        """Finish a suggestion using only the owned parts that are still free."""
        item, gold = items[str(s["id"])], game["gold"]
        left, used = cost_left(s["id"], pool, items)
        saved, why = item["gold"] - left, list(s["why"])
        bonus = 6 + 22 * saved / item["gold"] if used else 0
        if used:
            why.append((bonus, f"you already own {', '.join(dict.fromkeys(items[str(u)]['name'] for u in used))}"))
        why.sort(key=lambda t: -t[0])
        texts = [text for _, text in why[:2]]
        repeats = any(t.startswith(("gets through", "cuts the healing")) for t in texts)
        if s["id"] in ABOUT and len(texts) < 2 and not repeats:
            texts.append(ABOUT[s["id"]])
        reason = "; ".join(texts) or "fits your champion"
        part = None if left <= gold else next_part(s["id"], pool, items, gold)
        return {**s, "score": round(s["base"] + bonus, 1), "cost": item["gold"], "left": left, "used": used,
                "saved": saved, "reason": reason[0].upper() + reason[1:] + ".", "ready": left <= gold,
                "part": items[str(part)]["name"] if part else None, "part_id": part}

    # Option 1 is the item you are building. It keeps its parts and stays first until it is finished.
    # Options 2 and 3 may only use parts that option 1 has no use for.
    pool, options, big_used = list(owned_ids), [], set()
    first_round = sorted((with_parts(s, pool) for s in scored), key=lambda s: -s["score"])
    while len(options) < 3:
        # Once you have started to build option 1, the others have to go with it. Before that they may be instead of it.
        begun = options and options[0]["saved"] >= BIG_PART
        ranked = [with_parts(s, pool) for s in scored
                  if s["id"] not in {o["id"] for o in options}
                  and not any(needs_part(s["id"], part, items) and part not in pool for part in big_used)
                  and not (begun and s["id"] in MANA_ITEMS and any(o["id"] in MANA_ITEMS for o in options) and s["id"] not in also_first
                           and not (options and options[0]["id"] in also_first and s["id"] in order))
                  and (not begun or together(s["id"], {o["id"] for o in options}))]
        if not ranked:
            break
        ranked.sort(key=lambda s: -s["score"])
        everything = ranked
        if not options and done == 0:
            ranked = [s for s in ranked if s["id"] not in NEVER_FIRST] or ranked
        choice = ranked[0]
        if not options:
            best_plain = max(s["plain"] for s in ranked)
            building = [s for s in ranked if s["saved"] >= BIG_PART and s["plain"] >= best_plain - 30]
            if building:
                most = max(s["saved"] for s in building)
                same = [s for s in building if s["id"] == game.get("building") and s["saved"] >= .6 * most]
                choice = same[0] if same else max(building, key=lambda s: (s["saved"], s["score"]))
            mine = next((s for s in everything if s["id"] == chosen), None)
            if mine:
                own = mine["reason"]
                choice = {**mine, "reason": own if own.startswith("Your choice") else "Your choice. " + own}
        options.append(choice)
        for u in choice["used"]:
            pool.remove(u)
            if u == LOST_CHAPTER:
                big_used.add(u)
    building_now = options[0]["id"] if options and options[0]["saved"] >= BIG_PART else None

    boots, own_boots = None, build["boots"] if build else None
    if not any(items[str(i)]["boots"] and i != 1001 for i in owned_ids) and own_boots != 0:
        fixed = own_boots or OWN_BOOTS.get(key)
        choice, why = fixed or BASE_BOOTS[style], "usual boots for " + me["champion"] if fixed else "best fit for how your champion plays"
        found = MODEL.best_boots(key, role, strong) if MODEL else None
        if found and str(found[0]) in items:
            choice, many, whole, against = found
            why = f"{many} of {whole} real {me['champion']} players took them"
            most = max(against, key=against.get, default=None)
            if most and against[most] >= 1.12:
                why += f", and {against[most]:.1f} times as many against {champions[most]['name'] if most in champions else most}"
        if str(choice) in items:
            left, _ = cost_left(choice, owned_ids, items)
            boots = {"id": choice, "name": items[str(choice)]["name"], "left": left, "reason": why}

    health_note = None
    if len(bulky) >= 2:
        # The item that players of your champion build, and that everybody builds more often against exactly these enemies.
        size = {i: sum(MODEL.effects["enemy"].get(f"{i} {p['key'].lower()}", 0) for p in bulky) for i in normal if str(i) in items} if MODEL else {}
        answer = max(size, key=size.get, default=None)
        if answer and size[answer] >= log(1.12) and together(answer, finished - {answer}):
            health_note = f"{listing(bulky)}. {'Your ' if answer in finished else ''}{items[str(answer)]['name']} is good against them"
    after = [i for i in (plan["behind" if push < 0 else "ahead" if push > 0 else "even"] if plan and not done else ()) if i in allowed]
    return {"after": after, "from_select": bool(plan and plan.get("select") and not done), "health": health_note, "options": [] if done >= 6 else options, "boots": boots, "healing": wound_note, "full": done >= 6,
            "damage": "mostly physical" if ad > .62 else "mostly magic" if ad < .38 else "a mix of physical and magic",
            "ad": round(100 * ad), "strongest": enemies[0], "scored": first_round, "building": building_now, "lane": lane,
            "source": f"{real['total']} real games{real['what']}" if real else
                      f"{seen_all['total']} real games" if seen_all["total"] >= SEEN_ENOUGH else None if not build else
                      "usual build" + (f" as {build['role']}" if me["role"] not in (build["role"], "-") else ""),
            "chosen_done": bool(chosen and chosen in finished),
            "chosen_blocked": bool(chosen and chosen not in finished and chosen not in {s["id"] for s in scored})}


# ---------- Examples for the Builds tab ----------

# Lane opponents for the examples: one with attack damage and one with magic damage for every role.
EXAMPLES = {"Top": ("darius", "kennen"), "Jungle": ("khazix", "elise"), "Mid": ("zed", "ahri"),
            "Bot": ("draven", "ziggs"), "Support": ("pyke", "lux")}
EXAMPLE_TEAM = {"Top": "aatrox", "Jungle": "lillia", "Mid": "syndra", "Bot": "jinx", "Support": "leona"}
# Level, kills/deaths/assists and CS of the lane opponent. You always have level 9, 2/2/2 and 80 CS.
EXAMPLE_LANE = {-2: (12, [8, 0, 3], 120), -1: (10, [4, 1, 3], 95), 0: (9, [2, 2, 2], 80), 1: (8, [1, 4, 1], 65),
                2: (6, [0, 6, 0], 40)}


def example_player(champion, team, role, champions, own=(), numbers=EXAMPLE_LANE[0]):
    return {"me": team == "A", "team": team, "role": role, "champion": champions[champion]["name"], "key": champion,
            "level": numbers[0], "kda_numbers": numbers[1], "cs": numbers[2], "ids": list(own), "dragons": []}


def plan_against(key, role, rival, others, items, champions, games=()):
    """What the app would suggest against this opponent, worked out before the match, so nobody has items yet.

    others: the rest of the enemy team that is known, as [(champion, role), ...]. Without an opponent (None) a usual enemy team
    stands in for everybody who is not known. Returns {"first", "behind", "even", "ahead", "boots"}, each with a list of
    (item number, reason), or None without a build.
    """
    others = list(others)
    if not rival:
        known = {c for c, _ in others} | {key}
        rival = next(c for c in (EXAMPLE_TEAM.get(role, "ahri"), "ahri", "orianna") if c not in known)
        others += [(c, r) for r, c in EXAMPLE_TEAM.items() if r != role and c not in known | {rival}][:4 - len(others)]

    def ask(own, level):
        me = example_player(key, "A", role, champions, own)
        enemies = [example_player(rival, "B", role, champions, numbers=EXAMPLE_LANE[level]),
                   *(example_player(c, "B", r or "-", champions) for c, r in others)]
        return advise({"me": me, "my_team": [me], "enemies": enemies, "gold": 0, "map": 11, "games": games, "rival": rival,
                       "lane_example": level}, items, champions)

    def best(advice, many):
        return [(o["id"], o["reason"]) for o in advice["options"][:many]]
    start = ask([], 0)
    if not start or not start["options"]:
        return None
    first, boots = start["options"][0]["id"], start["boots"]
    plan = {name: best(ask([first], level), 2) for name, level in (("behind", -1), ("even", 0), ("ahead", 1))}
    return {"first": best(start, 1), **plan,
            "boots": [(boots["id"], f"{boots['reason'][0].upper()}{boots['reason'][1:]}.")] if boots else []}


def plan_of(key, role, found, select):
    """What is kept of plan_against() for the match: only the numbers of the items. select: it was made in champ select."""
    return {"key": key, "role": role, "select": select, "first": found["first"][0][0],
            **{state: [item for item, _ in found[state]] for state in ("behind", "even", "ahead")}}


def lane_examples(key, role, items, champions, games=()):
    """What the app suggests after your usual first item, for every way your lane can go.

    Returns (first item, [(lane name, items against attack damage, items against magic damage), ...], opponents). Items are
    numbers and opponents are champion keys.
    """
    known = builds.for_champion(key, role)
    if not known or role not in EXAMPLES:
        return None
    first = known[0]["items"][0]
    rows, rivals = [], [r if r != key else EXAMPLE_TEAM[role] for r in EXAMPLES[role]]
    for level in (-2, -1, 0, 1, 2):
        found = []
        for rival in rivals:
            me = example_player(key, "A", role, champions, [first])
            enemies = [example_player(champion, "B", place, champions) if place != role else
                       example_player(rival, "B", place, champions, numbers=EXAMPLE_LANE[level]) for place, champion in EXAMPLE_TEAM.items()]
            advice = advise({"me": me, "my_team": [me], "enemies": enemies, "gold": 0, "map": 11, "games": games,
                             "lane_example": level}, items, champions)
            found.append([o["id"] for o in advice["options"]])
        rows.append((LANE_NAMES[level], *found))
    return first, rows, rivals
