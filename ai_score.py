"""The AI score: how well you played one game, next to real players with the same role and the same type of champion.

It looks at up to ten areas: kills and assists, staying alive, damage, farm with gold and XP, objectives, vision, the early
game, and for some champions also the front line, crowd control and healing. Every role and every type of champion has its own
weights: a tank in the jungle needs little damage, but objectives count a lot.
Every number is worth the share of real players who did worse. The score works the same way: 62 means that 62 of 100 such
players had a worse game, so 50 is average. The win or loss itself does not count.
Until enough real games are read (real_games.py), and in ARAM, our own averages are used instead.
"""

from bisect import bisect_left, bisect_right
from math import exp

from item_logic import STYLE_OF, guess_style

# ---------- What type of champion is it? ----------

TYPES = ("tank", "fighter", "assassin", "mage", "marksman", "enchanter")
TYPE_OF_STYLE = {"crit": "marksman", "onhit": "marksman", "adcaster": "marksman", "lethality": "assassin", "fighter": "fighter",
                 "mage": "mage", "battlemage": "mage", "aphit": "mage", "enchanter": "enchanter", "tank": "tank"}
# Champions whose items say something else than the way they play. Checked with the numbers of 379,000 players in ranked games.
OWN_TYPE = {name: kind for kind, names in {
    "assassin": "akali diana ekko elise evelynn fizz kassadin katarina leblanc masteryi nidalee",
    "fighter": "belveth drmundo gwen kayn mordekaiser swain sylas tryndamere vladimir yasuo yone",
    "tank": "bard jarvaniv rakan singed", "mage": "rumble", "marksman": "jayce kayle"}.items() for name in names.split()}
KNOWN_TYPES = {**{name: TYPE_OF_STYLE[style] for name, style in STYLE_OF.items()}, **OWN_TYPE}


def know(champions):
    """Champions that are newer than our list get their type from Riot's data."""
    for key, champion in champions.items():
        if key not in KNOWN_TYPES:
            KNOWN_TYPES[key] = TYPE_OF_STYLE[guess_style(champion)]


def type_of(champion):
    return KNOWN_TYPES.get(champion, "fighter")


# ---------- What counts ----------

# Every area with its numbers, and how much each number counts inside the area.
AREAS = {
    "fights": ("Kills and assists", {"takedowns": 1, "fights": 1}),
    "alive": ("Staying alive", {"deaths": 1}),
    "damage": ("Damage", {"damage": 1}),
    "income": ("Farm, gold and XP", {"farm": 2, "gold": 1, "xp": 1}),
    "objectives": ("Objectives", {"monsters": 2, "towers": 1, "tower_damage": 1}),
    "vision": ("Vision", {"vision": 2, "wards": 1, "cleared": 1}),
    "early": ("Early game", {"early": 1, "lead": 1, "xp_lead": 1}),
    "front": ("Front line", {"front": 1}),
    "control": ("Crowd control", {"control": 1}),
    "help": ("Healing and shields", {"help": 1}),
}
NO_FARM = {"gold": 1, "xp": 1}  # Supports do not farm.
LESS_IS_BETTER = {"deaths"}

# How much every area counts, out of 100, in the order of AREAS. They follow what separates winners from losers, and good from
# weak players, in 379,000 ranked results of the same role and type.
WEIGHTS = {
    "Top": {"tank": (15, 16, 5, 15, 10, 6, 12, 12, 9, 0), "fighter": (14, 17, 13, 20, 12, 5, 15, 4, 0, 0),
            "assassin": (17, 16, 17, 20, 10, 5, 15, 0, 0, 0), "mage": (15, 17, 17, 20, 11, 5, 15, 0, 0, 0),
            "marksman": (14, 18, 17, 21, 11, 4, 15, 0, 0, 0), "enchanter": (20, 16, 4, 14, 8, 9, 10, 0, 4, 15)},
    "Jungle": {"tank": (18, 14, 3, 9, 20, 8, 12, 7, 9, 0), "fighter": (18, 16, 8, 12, 20, 8, 14, 4, 0, 0),
               "assassin": (20, 16, 12, 13, 18, 7, 14, 0, 0, 0), "mage": (18, 16, 12, 12, 19, 8, 12, 0, 3, 0),
               "marksman": (17, 16, 14, 15, 19, 6, 13, 0, 0, 0), "enchanter": (22, 14, 2, 9, 20, 10, 10, 0, 0, 13)},
    "Mid": {"tank": (18, 16, 7, 14, 8, 8, 12, 8, 9, 0), "fighter": (17, 16, 15, 19, 9, 6, 15, 3, 0, 0),
            "assassin": (20, 16, 16, 18, 8, 7, 15, 0, 0, 0), "mage": (16, 17, 18, 19, 8, 7, 15, 0, 0, 0),
            "marksman": (15, 17, 18, 21, 9, 5, 15, 0, 0, 0), "enchanter": (22, 16, 4, 12, 8, 11, 10, 0, 4, 13)},
    "Bot": {"tank": (18, 16, 6, 14, 9, 6, 11, 10, 10, 0), "fighter": (17, 17, 16, 19, 10, 5, 12, 4, 0, 0),
            "assassin": (18, 17, 19, 20, 9, 5, 12, 0, 0, 0), "mage": (16, 18, 19, 19, 10, 5, 11, 0, 2, 0),
            "marksman": (15, 18, 20, 22, 11, 4, 10, 0, 0, 0), "enchanter": (22, 17, 4, 12, 9, 8, 10, 0, 3, 15)},
    "Support": {"tank": (20, 14, 3, 3, 6, 24, 9, 7, 14, 0), "fighter": (22, 15, 12, 5, 6, 22, 12, 3, 3, 0),
                "assassin": (24, 15, 12, 6, 5, 22, 12, 0, 4, 0), "mage": (20, 17, 14, 6, 6, 23, 10, 0, 4, 0),
                "marksman": (19, 17, 15, 7, 6, 22, 10, 0, 2, 2), "enchanter": (20, 18, 3, 3, 6, 24, 8, 0, 0, 18)},
}


def weights_of(role, kind):
    return dict(zip(AREAS, WEIGHTS[role][kind]))


IN_ARAM = ("fights", "alive", "damage", "income", "front", "control", "help")  # No lanes, no wards and no dragons there.

ROLE_NAMES = {"Top": "top laners", "Jungle": "junglers", "Mid": "mid laners", "Bot": "bot laners", "Support": "supports"}

# Our own averages, with how far players are usually away from them. The first seven are from 607 real ranked games on patch
# 26.24 (Gold to Emerald), the others are our own guess. They are only used until enough real games are read.
OWN = {
    "Top": {"takedowns": (3.9, 1.9), "fights": (.35, .14), "deaths": (2.2, 1.06), "damage": (.22, .065), "farm": (7.1, 1.3),
            "gold": (419, 77), "vision": (.78, .25), "xp": (500, 75), "monsters": (.24, .2), "towers": (.95, .8),
            "tower_damage": (185, 190), "wards": (.6, .6), "cleared": (.9, .8), "early": (2.6, 1.8), "lead": (0, 1100),
            "xp_lead": (0, 1100), "front": (.24, .07), "control": (.6, .4), "help": (15, 30), "deaths_game": (6.2, 3)},
    "Jungle": {"takedowns": (5.3, 2.15), "fights": (.48, .14), "deaths": (2.05, 1.02), "damage": (.19, .06), "farm": (6.85, 1.2),
               "gold": (455, 76), "vision": (.88, .31), "xp": (460, 65), "monsters": (.46, .24), "towers": (.9, .75),
               "tower_damage": (45, 60), "wards": (.8, .8), "cleared": (1.3, 1), "early": (4.2, 2.2), "lead": (0, 950),
               "xp_lead": (0, 950), "front": (.26, .07), "control": (.6, .4), "help": (15, 30), "deaths_game": (5.7, 2.9)},
    "Mid": {"takedowns": (4.8, 2.15), "fights": (.43, .145), "deaths": (2.25, 1.07), "damage": (.24, .07), "farm": (6.95, 1.25),
            "gold": (431, 75), "vision": (.72, .27), "xp": (500, 70), "monsters": (.3, .2), "towers": (.95, .75),
            "tower_damage": (130, 140), "wards": (.6, .6), "cleared": (1, .8), "early": (3.4, 2), "lead": (0, 1000),
            "xp_lead": (0, 900), "front": (.18, .06), "control": (.6, .4), "help": (15, 30), "deaths_game": (6.2, 3)},
    "Bot": {"takedowns": (5.2, 2.35), "fights": (.47, .15), "deaths": (2.4, 1.03), "damage": (.235, .075), "farm": (7.3, 1.15),
            "gold": (485, 88), "vision": (.65, .24), "xp": (420, 60), "monsters": (.3, .2), "towers": (1.1, .8),
            "tower_damage": (160, 160), "wards": (.5, .6), "cleared": (1.2, .9), "early": (3.9, 2.2), "lead": (0, 1000),
            "xp_lead": (0, 700), "front": (.16, .05), "control": (.4, .3), "help": (15, 30), "deaths_game": (6.6, 2.9)},
    "Support": {"takedowns": (5.9, 2.35), "fights": (.53, .135), "deaths": (2.25, 1.08), "damage": (.115, .045),
                "farm": (1.25, .6), "gold": (318, 48), "vision": (2.4, .64), "xp": (330, 45), "monsters": (.33, .21),
                "towers": (.9, .7), "tower_damage": (36, 45), "wards": (2.2, 1.4), "cleared": (2.6, 1.5), "early": (4.2, 2.2),
                "lead": (0, 550), "xp_lead": (0, 600), "front": (.16, .06), "control": (.7, .5), "help": (60, 80),
                "deaths_game": (6.2, 3)},
}
# How a type differs from the average of its role.
OWN_BY_TYPE = {
    "tank": {"damage": .82, "gold": .93, "front": 1.35, "control": 2, "deaths": .93, "fights": 1.05},
    "fighter": {"front": 1.1}, "assassin": {"damage": 1.05, "front": .85, "control": .7, "fights": 1.02},
    "mage": {"damage": 1.1, "front": .75, "control": 1.1}, "marksman": {"damage": 1.1, "front": .8, "control": .6, "gold": 1.04},
    "enchanter": {"damage": .68, "front": .75, "gold": .93, "deaths": .85, "fights": 1.07, "control": .9, "help": 7},
}
IN_SUPPORT = {"damage": {"tank": .85, "fighter": 1.45, "assassin": 1.25, "mage": 1.5, "marksman": 1.35, "enchanter": .72}}
OWN_ARAM = {"takedowns": (12.5, 4), "fights": (.62, .13), "deaths": (4.4, 1.7), "damage": (.2, .07), "gold": (620, 90)}
OWN_SPREAD = .18  # How far the sum of all areas is usually away from the average.

GROUP_ENOUGH = 40  # So many real players of the same type are needed. With fewer, neighbouring ranks help out.
SHORT = {"Master and higher": "Master+"}


def measures(p, minutes):
    """The numbers of one player behind the score. What a game does not tell is left out."""
    def per(part, time):
        return p[part] / minutes * time if p.get(part) is not None else None

    found = {
        "takedowns": (p["kills"] + p["assists"]) / minutes * 10, "fights": p["fights"], "deaths": p["deaths"] / minutes * 10,
        "damage": p["damage_share"], "farm": p["farm"] / minutes, "gold": p["gold_min"], "vision": p["vision"] / minutes,
        "xp": per("xp", 1), "monsters": monster_share(p), "towers": per("towers", 10), "tower_damage": per("tower_damage", 1),
        "wards": per("wards", 10), "cleared": per("cleared", 10), "early": p.get("early"), "lead": p.get("lead"),
        "xp_lead": p.get("xp_lead"), "front": p.get("front"), "control": per("control", 1), "help": per("help", 1),
        "deaths_game": p["deaths"]}
    return {part: value for part, value in found.items() if value is not None}


def monster_share(p):
    """The share of all dragons, heralds and Barons of the game that this player helped to take. Three Void Grubs count as one."""
    if not p.get("epics"):
        return None
    return min(1, (p["dragons"] + p["heralds"] + p["barons"] + p["grubs"] / 3) / p["epics"])


def better_than(value, others):
    """The share of the others (sorted) with a lower number. The same number counts half."""
    return (bisect_left(others, value) + bisect_right(others, value)) / 2 / len(others)


def curve(steps):
    """The share of players below, when the average is 0 and a usual step away from it is 1."""
    return 1 / (1 + exp(-1.7 * max(-6, min(6, steps))))


def parts_of(area, role):
    """The numbers of an area, and how much each one counts."""
    return NO_FARM if area == "income" and role == "Support" else AREAS[area][1]


def area_value(area, points, role):
    """The points of one area from the points of its numbers. None when the game tells none of them."""
    found = [(points[part], count) for part, count in parts_of(area, role).items() if part in points]
    return sum(value * count for value, count in found) / sum(count for _, count in found) if found else None


# ---------- Who you are compared with ----------

class Group:
    """Real players with one role, and one type of champion when there are enough of them."""

    def __init__(self, role, kind, who, players):
        self.role, self.who, self.size = role, who, len(players)
        self.weights = weights_of(role, kind)
        self.numbers = {part: sorted(p[part] for p in players if part in p) for part in {part for p in players for part in p}}
        self.means = {part: sum(values) / len(values) for part, values in self.numbers.items()}
        areas = [self.areas_of(self.points(p)) for p in players]
        self.areas = {area: sorted(a[area] for a in areas if a[area] is not None) for area in AREAS}
        self.totals = sorted(self.total({area: self.area(area, value) for area, value in a.items() if value is not None})
                             for a in areas)

    def points(self, found):
        """Every number as the share of these players who did worse."""
        return {part: 1 - better_than(value, self.numbers[part]) if part in LESS_IS_BETTER else better_than(value, self.numbers[part])
                for part, value in found.items() if self.numbers.get(part)}

    def areas_of(self, points):
        return {area: area_value(area, points, self.role) for area in AREAS}

    def area(self, area, value):
        return better_than(value, self.areas[area]) if self.areas[area] else value

    def total(self, areas):
        weight = sum(self.weights[area] for area in areas)
        return sum(value * self.weights[area] for area, value in areas.items()) / weight if weight else .5

    def score(self, total):
        return better_than(total, self.totals)


class OwnGroup(Group):
    """Our own averages, used until enough real games are read, and in ARAM."""

    def __init__(self, role, kind, aram=False):
        self.role, self.who, self.size, self.aram = role, None, 0, aram
        self.weights = {area: weight if not aram or area in IN_ARAM else 0 for area, weight in weights_of(role, kind).items()}
        by_type, support = OWN_BY_TYPE[kind], IN_SUPPORT if role == "Support" and not aram else {}
        self.usual = {}
        for part, (mean, spread) in (OWN[role] if not aram else {**OWN[role], **OWN_ARAM}).items():
            times = support[part][kind] if part in support else by_type.get(part, 1)
            self.usual[part] = (mean * times, spread * times)
        self.means = {part: mean for part, (mean, _) in self.usual.items()}

    def points(self, found):
        points = {part: curve((value - self.usual[part][0]) / self.usual[part][1]) for part, value in found.items()
                  if not self.aram or part in ("takedowns", "fights", "deaths", "damage", "gold", "front", "control", "help")}
        points["deaths"] = 1 - points["deaths"]
        return points

    def area(self, area, value):
        return value

    def score(self, total):
        return curve((total - .5) / OWN_SPREAD)


STANDARDS = {}  # Real players of your rank and of the rank above. Empty until enough games are read.
OWN_GROUPS = {}


def own_group(role, kind, aram=False):
    if (role, kind, aram) not in OWN_GROUPS:
        OWN_GROUPS[role, kind, aram] = OwnGroup(role, kind, aram)
    return OWN_GROUPS[role, kind, aram]


def use_standards(found):
    """Compare with these real players from now on. None: with our own averages."""
    global STANDARDS  # Replaced as a whole, because the window may be reading it right now.
    STANDARDS = found or {}


def group_of(role, champion, aram=False):
    """Who a game with this role and champion is compared with."""
    kind = type_of(champion)
    return (None if aram else STANDARDS.get("groups", {}).get((role, kind))) or own_group(role, kind, aram)


def target_of(role, champion):
    """Who you should catch up with: the same role and type one rank above yours. Your own rank when that one is not read."""
    return STANDARDS.get("targets", {}).get((role, type_of(champion))) or group_of(role, champion)


def make_groups(ranks, enough=GROUP_ENOUGH):
    """{(role, type): Group} from real players. ranks: [(rank, {(role, type): [numbers of one player, ...]}), ...].

    The first rank is the one that is wanted. The others help out, in this order, when it has too few players of a type.
    With too few of them everywhere, all players of the role are taken.
    """
    groups = {}
    for role, by_type in WEIGHTS.items():
        for kind in by_type:
            players, used = [], []
            for rank, found in ranks:
                if found.get((role, kind)):
                    players, used = players + found[role, kind], used + [rank]
                if len(players) >= enough:
                    break
            who = f"{kind} {ROLE_NAMES[role]}"
            if len(players) < enough:
                players, used = [p for other in by_type for p in ranks[0][1].get((role, other), ())], [ranks[0][0]]
                who = ROLE_NAMES[role]
            if players:
                groups[role, kind] = Group(role, kind, f"{rank_names(used)} {who}", players)
    return groups


def rank_names(ranks):
    """Gold, Platinum and Emerald."""
    names = [SHORT.get(rank, rank) for rank in ranks]
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


# ---------- One game ----------

def study(p, minutes, aram=False):
    """Everything about how one player played: the score, the areas, every number and who it was compared with."""
    group, found = group_of(p["role"], p["champion"], aram), measures(p, minutes)
    points = group.points(found)
    areas = {area: group.area(area, value) for area, value in group.areas_of(points).items()
             if value is not None and group.weights[area]}
    score = group.score(group.total(areas))
    return {"score": max(1, min(99, round(100 * score))), "areas": areas, "points": points, "numbers": found, "group": group}


def rescore(game, columns):
    """Work out the AI score, your place and your team's average from the saved numbers of all ten players."""
    if not game.get("people"):
        return  # Saved by an older version. It keeps its old score until it is read again.
    minutes = max(1, (game.get("seconds") or game["minutes"] * 60) / 60)
    players, me = [dict(zip(columns, row)) for row in game["people"]], game["me"]
    found = [study(p, minutes, game["aram"]) for p in players]
    scores = [f["score"] for f in found]
    mates = [scores[n] for n, p in enumerate(players) if p["team"] == players[me]["team"] and n != me]
    group = found[me]["group"]
    game["score"] = scores[me]
    game["place"] = 1 + sum(score > scores[me] for score in scores)
    game["team_score"] = round(sum(mates) / len(mates)) if mates else scores[me]
    game["team_place"] = 1 + sum(score > scores[me] for score in mates)
    game["areas"] = [[area, round(100 * value), group.weights[area]] for area, value in found[me]["areas"].items()]
    game["group"] = group.who
    for n, p in enumerate(players):
        if game["rival"] and p["team"] != players[me]["team"] and p["role"] == players[me]["role"]:
            game["rival"]["score"] = scores[n]


CARRIED = 20  # So many points above or below your teammates. Then every label comes up in about a third of all games.


def who_carried(game):
    """Your score next to the average of your four teammates. Everyone is compared with players of their own role and type."""
    gap = game["score"] - game["team_score"]
    if game["win"]:
        return "You carried" if gap >= CARRIED else "Your team carried" if gap <= -CARRIED else "Team effort"
    return "You played well, team lost" if gap >= CARRIED else "You struggled" if gap <= -CARRIED else "Team struggled together"


def score_note():
    """What the AI score means right now."""
    if STANDARDS:
        return (f"AI score: how many of 100 real {rank_names([STANDARDS['rank']])} players with the same role and type of champion played worse. "
                f"50 is average. From {STANDARDS['games']} real games.")
    return "AI score: next to our own averages for now. Real players of your rank are used as soon as their games are read."
