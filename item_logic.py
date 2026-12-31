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
from math import log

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

# Burn items only suit champions that keep hitting for a while.
BURN_ITEMS = {6653, 2503, 3116}
BURN_CHAMPIONS = name_set("Anivia AurelionSol Azir Brand Cassiopeia Fiddlesticks Heimerdinger Hwei Karthus Lillia Malzahar "
                          "Mordekaiser Morgana Rumble Ryze Singed Swain Taliyah Teemo Velkoz Viktor Ziggs Zyra")
# Items that beat high health, for the styles that can use them.
HEALTH_ITEMS = {"crit": 3036, "onhit": 3153, "adcaster": 3153}
# The cheap part with anti-heal: Executioner's Calling, Bramble Vest or Oblivion Orb.
ORB = 3916
ANTI_HEAL = {"crit": 3123, "onhit": 3123, "adcaster": 3123, "lethality": 3123, "fighter": 3123, "tank": 3076}  # Else the orb.

# Burn items stay away from these champions, also when real games show that some players try them.
NEVER_BURN = {"leblanc"}

# Good items, but never the first one you finish.
NEVER_FIRST = {3031, 3036, 3033, 6694, 3026, 3089, 3135, 3137}
LATE = {3089, 3026, 3036, 3033, 6694, 3135, 3137}  # Usually not among the first two.
NEVER = {3041, 1082}  # Mejai's Soulstealer is never suggested. Dark Seal is only a part.
# The most usual first item in real games (Veigar: 113 of 237), also when the games of one lane state say something else.
MY_FIRST = {"veigar": 6657}

NEEDS_MANA = {6655, 3118, 2503, 3003, 3004, 6657, 2522, 3110, 3119, 3508, 2526}  # Wasted without mana.
LOST_CHAPTER = 3802  # One item from it is enough, so the other options skip it once it is used.
BIG_PART = 800  # With this much gold in parts, the app treats the item as the one you are building.
MANA_ITEMS = {6655, 3118, 2503, 6657, 3003}  # One of these is usually enough mana.

# Two items that only make sense against certain abilities. How much each champion is a reason for them, 1 is enough alone.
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
# They start fights in the middle of the enemies, so for them Zhonya's Hourglass is a normal item.
STASIS_CHAMPIONS = name_set("Fiddlesticks Kennen Neeko Swain Vladimir Morgana Galio Rumble")
NEED_ONE, NEED_TWO = .95, 1.5  # One enemy who is a reason alone, or two together.
RIVAL_NEED, KILLER_NEED = 1.3, .2  # Your lane opponent counts more, and everybody who has killed you in this match already.
PLANNED = (18, 11, 6)  # Points for the items that champ select planned after your first one, so the plan only changes for a good reason.

# Only one item from each group may be owned.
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
NEEDS_KILLS = {6697: 1, 6696: .5}  # Items that give little when you do not get kills.
# Items that keep you alive although their resistances alone do not show it.
LIFESAVERS = {6673, 3053, 3026, 3157, 3102, 3156, 3814, 3139, 2525}

# ---------- Real games ----------

REAL_ENOUGH = 20  # With this many real games in your situation, they replace the usual build of the list,
REAL_CLEAR = 5  # as long as the most built item was finished in at least this many of them.
# How much the wider numbers count against the exact ones, in games. See chances().
WIDER = {"guide": 4, "all": 40, "place": 5, "same": 40}
CHANCE_STEP = 16  # An item that is built 2.7 times as often as another one gets this many points more.
# How strongly each rule about the match counts. Measured on 12,989 choices in real ranked games: 1 would mean that players
# follow the rule exactly as strongly as its points below say. "lane" is our own choice, because players change their items
# very little when their lane goes well or badly. "healing" is for marksmen, see judge_healing().
STRENGTH = {"armor": .35, "magic resist": .75, "untouchable": .4, "spell shield": .5, "healing": .8, "armor penetration": .6,
            "magic penetration": .9, "high health": .3, "tenacity": .25, "crowd control": .5, "shields": .9, "crits": .5,
            "lane": .5}
SEEN_ENOUGH = 20  # From this many real games on, the app trusts that an item nobody builds does not suit your champion.
SEEN_SHARE = .03  # An item is normal for your champion when it was finished in this share of its games, and in 2 at least.
# Points an item must earn against these enemies to be suggested although it is not normal for your champion: when a few
# players of the champion built it, and when nobody did.
NEEDED, NEEDED_NEW = 16, 32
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


def follow_build(options, finished, chosen, items, map_number, level):
    """The build you are on: the one your finished items belong to, otherwise the usual one.

    Returns (build, how well it matches, other builds, usual first item that is skipped because you are behind).
    """
    def sold(item_id):
        item = items.get(str(item_id))
        return bool(item and item["buy"] and str(map_number) in item["maps"])

    usable = [b for b in options if b["items"][0] in finished or sold(b["items"][0])] or options
    have = finished | ({chosen} if chosen else set())

    def match(b):
        return sum(1 if n else 2 for n, i in enumerate(b["items"]) if i in have)
    if not usable:
        return None, 0, [], None
    best, instead_of = max(usable, key=match), None
    if not match(best) and level < 0 and best["items"][0] in NEEDS_KILLS:
        safer = next((b for b in usable if b["items"][0] not in NEEDS_KILLS), None)
        if safer:
            best, instead_of = safer, best["items"][0]
    return best, match(best), [b for b in usable if b is not best], instead_of


def listing(players, limit=2):
    names = [p["champion"] for p in players[:limit]]
    return " and ".join(names)


def heal_size(player):
    key = player["key"].lower()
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


def reasons_for(needs, enemies, lane):
    """The enemies who make one of the two special items necessary, the biggest reason first. Empty when it is not.

    needs: STASIS_NEED or SHIELD_NEED. An enemy who is far behind is no reason, and one who is fed is a bigger one.
    """
    found = []
    for p in enemies:
        size = needs.get(p["key"].lower(), 0) * clamp(p["weight"], .5, 1.4)
        if lane and lane["key"] == p["key"]:
            size *= RIVAL_NEED
        found.append((size * (1 + KILLER_NEED * min(3, p.get("killed_me", 0))), p))
    found = sorted((f for f in found if f[0] > .3), key=lambda f: -f[0])
    if not found or found[0][0] < NEED_ONE and sum(size for size, _ in found[:2]) < NEED_TWO:
        return []
    return [p for _, p in found[:1 if found[0][0] >= NEED_ONE and (len(found) < 2 or found[1][0] < .6) else 2]]


def lane_points(item_id, item, lane, style, safe):
    """Points for how your lane goes. Yields (points, sentence or None). safe: you already own a protecting item."""
    push, rival = lane["level"], lane["rival"]
    if not push:
        return
    size = abs(push)
    if item_id in NEEDS_KILLS:
        yield (-18 if push < 0 else 8) * size * NEEDS_KILLS[item_id], "grows with kills, and you are ahead"
    resists = {"attack": bool(item["armor"]), "magic": bool(item["mr"])}
    helps = resists.get(lane["damage"], False)
    carry = style not in ("tank", "fighter", "enchanter")
    if push < 0:
        # Behind: things you can finish sooner, and things that keep you alive.
        saves = helps or item_id in LIFESAVERS and not any(resists.values())
        yield clamp((2900 - item["gold"]) / 100 * (.75 if saves else 1.5) * size, -14, 9), None
        if saves:
            points = (15 if carry else 9 if style == "enchanter" else 7) * size
            if item_id == 3139:
                points /= 2  # Mercurial Scimitar is mainly against crowd control.
            yield points * (.3 if safe and carry else 1), f"helps you survive {rival}, who is ahead of you"
        elif item["hp"] >= 300 and carry:
            yield 3 * size, None
    else:
        # Ahead: damage ends the game sooner. Only defend against someone who can still kill you.
        if carry and (item["armor"] or item["mr"]):
            yield -5 * size, None
        elif item["ad"] >= 50 or item["ap"] >= 80 or item["crit"]:
            yield 4 * size, None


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


def next_part(item_id, owned_ids, items, gold):
    """The most expensive part of the item you can afford right now."""
    pool, choices = list(owned_ids), []

    def walk(i):
        for part in items.get(str(i), {}).get("from", []):
            part = int(part)
            if part in pool:
                pool.remove(part)
                continue
            if str(part) in items:
                price, _ = cost_left(part, pool, items)
                if price <= gold:
                    choices.append((price, part))
                walk(part)

    walk(item_id)
    return max(choices)[1] if choices else None


KNOWN = set(ABOUT) | set(builds.ITEMS.values())  # Every item we can suggest.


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

    def average_of(stat):
        return sum(p[stat] * p["weight"] for p in enemies) / sum(p["weight"] for p in enemies)

    threat = sum(p["threat"] for p in enemies)
    ad = sum(p["threat"] * p["ad_share"] for p in enemies) / threat
    ap = 1 - ad
    by_threat = sorted(enemies, key=lambda p: -p["threat"])
    top_ad = [p for p in by_threat if p["ad_share"] > .6]
    top_ap = [p for p in by_threat if p["ad_share"] < .4]
    healers = [p for p in enemies if p["heals"]]
    bulky = [p for p in enemies if p["bonus_hp"] >= 700 and p["strength"] >= average * .85]
    heal_need = sum(p["weight"] * heal_size(p) for p in healers)
    healers.sort(key=lambda p: -p["weight"] * heal_size(p))
    ally_wounds = [p for p in game["my_team"] if not p["me"]
                   and any(items[str(i)]["wounds"] for i in p["ids"] if str(i) in items)]
    shielders = [p for p in enemies if p["key"].lower() in SHIELDERS]
    lockers = [p for p in enemies if p["key"].lower() in HEAVY_CC]
    attackers = [p for p in by_threat if p["style"] in AUTO_ATTACKERS]
    critters = [p for p in enemies if p["crit"] >= .25]
    armor, mr, bonus_hp = average_of("armor"), average_of("mr"), average_of("bonus_hp")
    most_armor = max(enemies, key=lambda p: p["armor"])
    most_mr = max(enemies, key=lambda p: p["mr"])
    most_hp = max(enemies, key=lambda p: p["bonus_hp"])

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
    build, match, others, instead_of = follow_build(builds.for_champion(key, me["role"]), built, chosen, items, game["map"], push)
    games = game.get("games") or []  # Real games of your champion in every role.
    role = me["role"] if me["role"] in builds.ROLES else builds.MAIN_ROLE.get(key)
    level = lane["level"] if lane and done else None  # The first item is the same in every lane.
    real = real_next([g for g in games if g["role"] == role], built, level)
    if not real["enough"]:
        real = None
    order = [i for i in build["items"] if i not in finished] if build else []
    also_first = [b["items"][0] for b in others if b["items"][0] not in finished and b["items"][0] != order[0]] if order and not done else []
    if real:
        order = [i for i in real["order"] if i not in NEVER and real["items"][i][0] >= max(2, .04 * real["total"])]
        if not done:
            order = [i for i in order if i not in NEVER_FIRST]
            if key in MY_FIRST:
                order = [MY_FIRST[key]] + [i for i in order if i != MY_FIRST[key]]
            also_first, order = order[1:3], order[:1] or [build["items"][0]]
    elif order and not done and MY_FIRST.get(key, order[0]) != order[0]:
        also_first, order = [order[0]], [MY_FIRST[key], *(i for i in order if i != MY_FIRST[key])]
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
        i for i, share in seen_all["share"].items() if share >= SEEN_SHARE and seen_all["times"][i] >= 2}
    for_most = set(FOR_MOST[kind]) if champions.get(key, {}).get("mana", True) else set(FOR_MOST[kind]) - NEEDS_MANA
    if seen_all["total"] < SEEN_ENOUGH:
        normal |= for_most
    counted, total = (seen_all["built"], seen_all["far"]) if seen_all["far"] >= FAR_ENOUGH else (seen_all["times"], seen_all["total"])
    allowed = (normal | for_most | WOUND_ITEMS[style] | set(seen_all["times"])) & KNOWN - NEVER
    if key in NEVER_BURN:
        allowed -= BURN_ITEMS
        order, also_first = [i for i in order if i in allowed], [i for i in also_first if i in allowed]
    # Zhonya's Hourglass and Banshee's Veil only when somebody makes them necessary, or when you have started to build them.
    stasis, veil = reasons_for(STASIS_NEED, enemies, lane), reasons_for(SHIELD_NEED, enemies, lane)
    for item_id, needed_now in ((3157, stasis or key in STASIS_CHAMPIONS), (3102, veil or ap > .66)):
        if not needed_now and str(item_id) in items and items[str(item_id)]["gold"] - cost_left(item_id, owned_ids, items)[0] < BIG_PART:
            allowed.discard(item_id)
            order, also_first = [i for i in order if i != item_id], [i for i in also_first if i != item_id]
            planned = [i for i in planned if i != item_id]
    if chosen:
        allowed.add(chosen)

    has_wounds = any(items[str(i)]["wounds"] for i in owned_ids)
    small_wounds = [i for i in owned_ids if items[str(i)]["wounds"] and i not in KNOWN]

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
    if style in MARKSMEN:
        # Mortal Reminder and Lord Dominik's Regards do the same job, so the healing decides between them. In real games
        # marksmen take Mortal Reminder in 1 of 9 cases without healing, in 1 of 3 with some, and in 2 of 3 with a lot.
        both = chance.get(3033, 0) + chance.get(3036, 0)
        chance[3033] = both * (.8 if small_wounds else .11 if wound_points <= 0 else .33 if heal_need < 2 else .67)
        chance[3036] = both - chance[3033]
    best_chance = max((share for i, share in chance.items() if i in allowed), default=0)
    squishy = {"tank": 1 if me["role"] == "Support" else 1.25, "fighter": .9, "battlemage": .75}.get(style, .6)
    # One item that keeps you alive is usually enough for a carry who is behind.
    guard = "armor" if lane and lane["damage"] == "attack" else "mr"
    safe = any(i in LIFESAVERS or items[str(i)][guard] >= 35 for i in built if str(i) in items)

    scored, spare = [], []
    for item_id in sorted(allowed):
        item = items.get(str(item_id))
        if not item or not item["buy"] or str(game["map"]) not in item["maps"] or item_id in finished:
            continue
        if any(item_id in g and g & finished for g in GROUPS):
            continue
        reasons, place = [], order.index(item_id) if item_id in order else None  # Its place in the usual build.
        fit = 100 + CHANCE_STEP * log((chance.get(item_id, 0) + .004) / (best_chance + .004))
        start, needed = fit, 0  # Points for what the enemies do.

        def add(rule, points, text=None):
            nonlocal fit, needed
            points *= STRENGTH[rule]
            fit += points
            if text and points >= 3:
                reasons.append((points, text))
                needed += points

        if item["armor"]:
            points = clamp(75 * (ad - .45), -28, 34) * min(1.3, item["armor"] / 50) * squishy
            fed = top_ad and top_ad[0]["strength"] > average * 1.15
            add("armor", points + (6 if fed and ad > .4 else 0),
                f"armor against {listing(top_ad)}" if top_ad else None)
        if item["mr"]:
            points = clamp(75 * (ap - .45), -28, 34) * min(1.3, item["mr"] / 50) * squishy
            fed = top_ap and top_ap[0]["strength"] > average * 1.15
            add("magic resist", points + (6 if fed and ap > .4 else 0),
                f"magic resist against {listing(top_ap)}" if top_ap else None)
        if style in ("mage", "battlemage", "aphit", "enchanter"):
            if item_id == 3157:
                add("untouchable", clamp((ad - .6) * 150, 0, 22) * (.3 if style == "enchanter" else 1))
                if stasis:
                    fit, needed = fit + 16, needed + NEEDED_NEW
                    reasons.append((50, f"you need it against {listing(stasis)}: you are untouchable while their burst is on you"))
            if item_id == 3102:
                add("spell shield", clamp((ap - .6) * 110, 0, 16))
                if veil:
                    fit, needed = fit + 8, needed + NEEDED_NEW
                    reasons.append((40, f"blocks the ability with which {listing(veil)} {'catches' if len(veil) == 1 else 'catch'} you"))
        if item["wounds"]:
            text = f"cuts the healing of {listing(healers)}" if healers else None
            if style in MARKSMEN:  # The healing has already decided how likely Mortal Reminder is.
                if done < 2:
                    add("healing", -40)
                elif text and (wound_points > 0 or small_wounds):
                    reasons.append((20, text))
            elif any(needs_part(item_id, i, items) for i in small_wounds):
                add("healing", clamp(heal_need * 9, 0, 30), text)
            elif wound_points > 0:  # Mages nearly never finish their item in real games, because the orb is enough.
                add("healing", wound_points * {"tank": .5, "fighter": .5, "lethality": .5}.get(style, 1), text)
            elif style not in ("tank", "fighter"):  # Thornmail and Chainsword are normal choices for them.
                add("healing", wound_points)
        if item["armor_pen"]:
            add("armor penetration", clamp((armor - 85) * .6, -18, 44) * item["armor_pen"] / 35,
                f"gets through armor: {most_armor['champion']} has {most_armor['armor']:.0f} from {most_armor['sources']}")
        if item["magic_pen"]:
            add("magic penetration", clamp((mr - 55) * .8, -14, 38) * item["magic_pen"] / 40,
                f"gets through magic resist: {most_mr['champion']} has {most_mr['mr']:.0f} from {most_mr['sources']}")
        if item_id in (3153, 6653, 3036):
            add("high health", clamp((bonus_hp - 450) * .025, -6 if place is None else 0, 18) + (14 if len(bulky) >= 2 else 0),
                f"strong against the high health of {listing(bulky)}" if len(bulky) >= 2 else f"strong against high health like {most_hp['champion']}")
        if item["tenacity"]:
            add("tenacity", clamp(len(lockers) * 6 - 4, 0, 18), f"shortens crowd control from {listing(lockers)}" if lockers else None)
        if item_id in (3139, 3222):
            add("crowd control", clamp(len(lockers) * 7 - 4, 0, 22), f"removes crowd control from {listing(lockers)}" if lockers else None)
        if item_id == 6695 and shielders:
            add("shields", 16 * len(shielders), f"weakens shields from {listing(shielders)}")
        if item_id == 3143 and critters:
            add("crits", 9 * len(critters), f"reduces crits from {listing(critters)}")
        if lane:
            for points, text in lane_points(item_id, item, lane, style, safe):
                add("lane", points, text)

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
            # Far above everything else, unless it only protects against damage the enemies hardly deal.
            useless = bool(item["armor"]) != bool(item["mr"]) and (ap if item["armor"] else ad) > .7
            fit = plain - start + (116 if useless else 200)
            also = [items[str(i)]["name"] for i in also_first if str(i) in items]
            text = seen or f"your own first item for {name}"
            if instead_of and not real:
                text = f"you are behind, and {items[str(instead_of)]['name']} needs kills, so this first item is safer"
            elif also and not real:
                text += f" ({' or '.join(also)} also works)"
            reasons.append((60, text))
        elif not done and item_id in also_first:
            fit = plain - start + 122 - 4 * also_first.index(item_id)
            reasons.append((58, seen if real else f"other good first item for {name}"))
        elif place is not None:
            reasons.append((30 if real else 4, seen if done or real else f"usually built later on {name}"))
        if item_id in planned:
            fit += PLANNED[min(planned.index(item_id), len(PLANNED) - 1)]
            reasons.append((29, "planned in champ select" if plan.get("select") else "fits these enemies"))
        if place is None and item_id not in also_first and counted.get(item_id):
            reasons.append((2, f"built in {counted[item_id]} of {total} real {name} games"
                            + (" that got this far" if done and total == seen_all["far"] else "")))
        elif place is None and item_id not in also_first and item_id in for_most:
            reasons.append((1, f"many {STYLE_WORDS[kind]} build it"))
        found = {"id": item_id, "name": item["name"], "base": fit, "plain": plain, "why": reasons}
        enough = NEEDED if seen_all["times"].get(item_id) else NEEDED_NEW
        (scored if item_id == chosen or item_id in normal or needed >= enough else spare).append(found)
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
        ranked = [with_parts(s, pool) for s in scored
                  if s["id"] not in {o["id"] for o in options}
                  and not any(needs_part(s["id"], part, items) and part not in pool for part in big_used)
                  and not (s["id"] in MANA_ITEMS and any(o["id"] in MANA_ITEMS for o in options) and s["id"] not in also_first
                           and not (options and options[0]["id"] in also_first and s["id"] in order))
                  and not any(s["id"] in g and any(o["id"] in g for o in options) for g in GROUPS)]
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
        needs_defense = style in ("tank", "fighter", "enchanter", "battlemage", "lethality")
        limit = (3 if fixed else 2) if needs_defense else 4
        if len(lockers) >= limit and ap > .3 or needs_defense and ap > (.76 if fixed else .68):
            choice, why = 3111, f"magic resist and less crowd control from {listing(lockers or top_ap)}"
        elif needs_defense and ad > (.72 if fixed else .55) and attackers:
            choice, why = 3047, f"blocks attack damage from {listing(attackers)}"
        elif needs_defense and push < 0 and lane["damage"] != "mixed" and (lane["attacks"] or lane["damage"] == "magic"):
            choice, why = (3111, "magic resist") if lane["damage"] == "magic" else (3047, "blocks attack damage")
            why += f" against {lane['rival']}, who is ahead of you"
        if str(choice) in items:
            left, _ = cost_left(choice, owned_ids, items)
            boots = {"id": choice, "name": items[str(choice)]["name"], "left": left, "reason": why}

    health_note = None
    if len(bulky) >= 2:
        answer = 6653 if style in ("mage", "battlemage", "aphit") and key in BURN_CHAMPIONS else HEALTH_ITEMS.get(style)
        if answer and any(answer in g and g & finished for g in GROUPS):
            answer = None
        if answer in finished:
            health_note = f"{listing(bulky)}. Your {items[str(answer)]['name']} is good against them"
        elif answer in normal and str(answer) in items:
            health_note = f"{listing(bulky)}. {items[str(answer)]['name']} is good against them"
        elif style in ("mage", "battlemage", "aphit"):
            health_note = f"{listing(bulky)}. Burn items like Liandry's do not suit {me['champion']}"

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
