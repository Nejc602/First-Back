"""The AI score: how well you played one game, next to real players with the same role and the same type of champion.

It looks at every number that Riot tells about a finished game and its minutes: NUMBERS has them all. They are put together into
areas (AREAS), for example your farm, you against your opponent, team fights, dragons and Baron, vision. Every role and every type
of champion has its own weights: a tank in the jungle needs little damage, but big monsters count a lot.
Every number is worth the share of real players who did worse. The score works the same way: 62 means that 62 of 100 such
players had a worse game, so 50 is average. The win or loss itself does not count.
Three things that are not your doing are taken out of every number (fairness.py): what is normal for your champion, how hard your opponent
is, and how long the game was.
Until enough real games of your rank are read (real_games.py), the players that came with the app are used (averages.py). Only ARAM
has our own averages.
"""

from bisect import bisect_left, bisect_right
from math import exp

import averages
import fairness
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

# Every number: what it is called, how it is written, and per how many minutes it is compared. With 10 or 1 the window shows it for
# the whole game, so 6 deaths stay 6 deaths, and only the comparison is fair for short and long games. 0 means as it is.
NUMBERS = {
    "impact": ("Plus and minus of all your moments", "{:+.1f}", 0),
    "takedowns": ("Kills and assists", "{:.0f}", 10),
    "fights": ("Part of your team's kills", "{:.0%}", 0),
    "kill_work": ("Your damage in your team's kills", "{:.0%}", 0),
    "shutdown": ("Shutdown gold you took", "{:,.0f}", 10),
    "special": ("Multikills and outnumbered kills", "{:.0f}", 10),
    "deaths": ("Deaths", "{:.0f}", 10),
    "dead_time": ("Part of the game you were dead", "{:.0%}", 0),
    "given": ("Gold the enemy got for killing you", "{:,.0f}", 10),
    "caught": ("Deaths outside of team fights", "{:.0f}", 10),
    "costly": ("Deaths that cost a tower or monster", "{:.0f}", 10),
    "damage": ("Part of your team's damage", "{:.0%}", 0),
    "dpm": ("Damage per minute", "{:,.0f}", 0),
    "dpg": ("Damage for every gold you had", "{:.2f}", 0),
    "fight_there": ("Team fights you were part of", "{:.0%}", 0),
    "fight_result": ("Kills your team was ahead in them", "{:+.1f}", 0),
    "fight_first": ("Team fights in which you died first", "{:.0%}", 0),
    "farm": ("CS per minute", "{:.1f}", 0),
    "farm10": ("CS after 10 minutes", "{:.0f}", 0),
    "gold": ("Gold per minute", "{:.0f}", 0),
    "xp": ("XP per minute", "{:.0f}", 0),
    "camps": ("CS taken from the enemy jungle", "{:.0f}", 10),
    "cs_lead": ("CS ahead at minute 15", "{:+.0f}", 0),
    "cs_end": ("CS ahead at the end", "{:+.0f}", 0),
    "level_lead": ("Levels ahead on average", "{:+.1f}", 0),
    "lead": ("Gold ahead at minute 15", "{:+,.0f}", 0),
    "xp_lead": ("XP ahead at minute 15", "{:+,.0f}", 0),
    "solo": ("1v1 kills minus 1v1 deaths", "{:+.0f}", 0),
    "early": ("Kills and assists before minute 14", "{:.0f}", 0),
    "early_deaths": ("Deaths before minute 14", "{:.0f}", 0),
    "first_blood": ("Part of first blood", "yes", 0),
    "lanes": ("Gold lead of your lanes at minute 15", "{:+,.0f}", 0),
    "late_gold": ("Gold won on them per 10 min", "{:+,.0f}", 0),
    "late_part": ("Part of the kills after minute 15", "{:.0%}", 0),
    "late_deaths": ("Deaths per 10 min after minute 15", "{:.1f}", 0),
    "monsters": ("Big monsters you helped with", "{:.0%}", 0),
    "steals": ("Big monsters you stole", "{:.0f}", 0),
    "lost_steals": ("Big monsters the enemy stole", "{:.0f}", 0),
    "monster_damage": ("Damage to big monsters", "{:,.0f}", 10),
    "crabs": ("Scuttle crabs", "{:.0f}", 10),
    "towers": ("Towers you helped to take", "{:.0f}", 10),
    "tower_damage": ("Damage to towers", "{:,.0f}", 1),
    "plates": ("Turret plates", "{:.0f}", 10),
    "inhibitors": ("Inhibitors you helped to take", "{:.0f}", 10),
    "vision": ("Vision score", "{:.0f}", 1),
    "wards": ("Control wards", "{:.0f}", 10),
    "placed": ("All wards placed", "{:.0f}", 10),
    "cleared": ("Enemy wards destroyed", "{:.0f}", 10),
    "vision_lead": ("Vision score ahead of your opponent", "{:+.0f}", 1),
    "before": ("Big monsters you warded before", "{:.0%}", 0),
    "front": ("Part of the damage your team took", "{:.0%}", 0),
    "soak": ("Damage you took for every death", "{:,.0f}", 0),
    "control": ("Seconds of crowd control", "{:.0f}", 1),
    "stops": ("Enemies stopped with crowd control", "{:.0f}", 10),
    "setups": ("Crowd control that led to a kill", "{:.0f}", 10),
    "help": ("Healing and shields for others", "{:,.0f}", 1),
    "saves": ("Teammates saved from death", "{:.0f}", 10),
    "dodged": ("Skillshots dodged", "{:.0f}", 10),
    "hits": ("Skillshots hit", "{:.0f}", 10),
}
LESS_IS_BETTER = {"deaths", "dead_time", "given", "caught", "costly", "fight_first", "early_deaths", "late_deaths", "lost_steals"}

# These compare you with your opponent or both teams, so they are 0 on average.
LEADS = {"cs_lead", "cs_end", "level_lead", "lead", "xp_lead", "solo", "lanes", "late_gold", "vision_lead", "fight_result"}

# Every area with its numbers, and how much each number counts inside the area. What separates winners from losers more counts more:
# checked with 379,000 results of ranked games and with 12,549 professional games, where the lead over the opponent is known too.
AREAS = {
    "impact": ("Plus and minus", {"impact": 1}),
    "fights": ("Kills and assists", {"takedowns": 2.5, "fights": 1.5, "kill_work": 2, "shutdown": .5, "special": 1}),
    "alive": ("Staying alive", {"deaths": 3, "caught": 1.5, "costly": 1.5, "dead_time": 1, "given": 1}),
    "damage": ("Damage", {"damage": 1.5, "dpm": 1.5, "dpg": 1}),
    "teamfights": ("Team fights", {"fight_there": 1.5, "fight_result": 1.5, "fight_first": 1}),
    "income": ("Farm, gold and XP", {"farm": 3, "farm10": 1, "gold": 1.5, "xp": 1.5, "camps": 1.5}),
    "rival": ("Against your opponent", {"cs_lead": 1.5, "cs_end": 1, "level_lead": 2, "lead": 2, "xp_lead": 1, "solo": 2}),
    "early": ("First 14 minutes", {"early": 2, "early_deaths": 1.5, "first_blood": .5, "lanes": 1.5}),
    "late": ("After minute 15", {"late_gold": 1.5, "late_part": 1, "late_deaths": 1}),
    "monsters": ("Dragons, grubs and Baron", {"monsters": 3, "steals": 1, "lost_steals": .5, "monster_damage": 1, "crabs": .5}),
    "towers": ("Towers", {"tower_damage": 2, "towers": 1, "plates": 1, "inhibitors": .5}),
    "vision": ("Vision", {"vision": 2.5, "vision_lead": 2, "wards": 1, "cleared": 1, "placed": .5, "before": 1}),
    "front": ("Front line", {"front": 2, "soak": 1}),
    "control": ("Crowd control", {"control": 2, "stops": 1, "setups": 1}),
    "help": ("Healing and shields", {"help": 3, "saves": 1}),
    "skill": ("Skillshots", {"dodged": 1, "hits": 1}),
}
# Some numbers only say something about some roles.
LANERS, FARMERS = ("Top", "Mid", "Bot"), ("Top", "Jungle", "Mid", "Bot")
ONLY = {"camps": ("Jungle",), "crabs": ("Jungle",), "lost_steals": ("Jungle",), "monster_damage": ("Jungle", "Bot"),
        "lanes": ("Jungle", "Support"), "farm": FARMERS, "farm10": FARMERS, "cs_lead": FARMERS, "cs_end": FARMERS}
# These depend on the abilities of the champion most of all, so they are compared with players of the same champion.
KIT = {"control", "stops", "setups", "help", "saves", "front", "hits"}
NEEDS_SAME = {"hits"}  # Without enough players of the same champion this one is left out.

# How much every area counts for the usual champions of a role ...
ROLE_WEIGHTS = {
    "Top": {"impact": 14, "fights": 9, "alive": 12, "damage": 9, "teamfights": 5, "income": 11, "rival": 15, "early": 5, "late": 4,
            "monsters": 4, "towers": 6, "vision": 4, "skill": 2},
    "Jungle": {"impact": 15, "fights": 12, "alive": 11, "damage": 6, "teamfights": 5, "income": 9, "rival": 8, "early": 8, "late": 4,
               "monsters": 14, "towers": 3, "vision": 5},
    "Mid": {"impact": 14, "fights": 11, "alive": 12, "damage": 11, "teamfights": 5, "income": 11, "rival": 14, "early": 5, "late": 4,
            "monsters": 3, "towers": 3, "vision": 5, "skill": 2},
    "Bot": {"impact": 14, "fights": 9, "alive": 13, "damage": 13, "teamfights": 6, "income": 14, "rival": 11, "early": 5, "late": 4,
            "monsters": 3, "towers": 4, "vision": 3, "skill": 1},
    "Support": {"impact": 10, "fights": 14, "alive": 12, "damage": 6, "teamfights": 7, "income": 2, "rival": 4, "early": 6, "late": 3,
                "monsters": 4, "towers": 1, "vision": 22, "control": 3},
}
# ... and what a type of champion changes: (times, plus).
TYPE_WEIGHTS = {
    "tank": {"damage": (.4, 0), "income": (.9, 0), "front": (1, 9), "control": (1, 8)},
    "fighter": {"front": (1, 4)}, "assassin": {"fights": (1.15, 0), "damage": (1.1, 0), "skill": (1, 1)},
    "mage": {"damage": (1.15, 0), "control": (1, 2), "skill": (1, 1)}, "marksman": {"damage": (1.15, 0), "income": (1.1, 0)},
    "enchanter": {"damage": (.3, 0), "help": (1, 15), "income": (.8, 0)},
}


def make_weights(role, kind):
    """The weights of all areas for this role and type, 100 together."""
    found = {area: ROLE_WEIGHTS[role].get(area, 0) for area in AREAS}
    for area, (times, plus) in TYPE_WEIGHTS[kind].items():
        found[area] = found[area] * times + plus
    exact = {area: 100 * value / sum(found.values()) for area, value in found.items()}
    whole = {area: int(value) for area, value in exact.items()}
    for area in sorted(exact, key=lambda a: whole[a] - exact[a])[:100 - sum(whole.values())]:
        whole[area] += 1  # The ones that lost most by rounding down.
    return whole


WEIGHTS = {role: {kind: make_weights(role, kind) for kind in TYPES} for role in ROLE_WEIGHTS}


def weights_of(role, kind):
    return WEIGHTS[role][kind]


IN_ARAM = ("fights", "alive", "damage", "income", "front", "control", "help")  # No lanes, no wards and no dragons there.

ROLE_NAMES = {"Top": "top laners", "Jungle": "junglers", "Mid": "mid laners", "Bot": "bot laners", "Support": "supports"}

# ARAM has no real players to compare with, so these are our own averages, with how far players are usually away from them.
ARAM = {"takedowns": (12.5, 4), "fights": (.62, .13), "deaths": (4.4, 1.7), "damage": (.2, .07), "gold": (620, 90),
        "front": (.2, .055), "control": (.75, .45), "help": (5, 15)}
ARAM_BY_TYPE = {  # How a type differs from that.
    "tank": {"damage": .82, "gold": .93, "front": 1.35, "control": 2, "deaths": .93, "fights": 1.05},
    "fighter": {"front": 1.1},
    "assassin": {"damage": 1.05, "front": .85, "control": .7, "fights": 1.02},
    "mage": {"damage": 1.1, "front": .75, "control": 1.1},
    "marksman": {"damage": 1.1, "front": .8, "control": .6, "gold": 1.04},
    "enchanter": {"damage": .68, "front": .75, "gold": .93, "deaths": .85, "fights": 1.07, "control": .9, "help": 7},
}
ARAM_SPREAD = .14  # How far the sum of all areas is usually away from the average.

GROUP_ENOUGH = 40  # So many real players of the same type are needed. With fewer, neighbouring ranks help out.
SAME_ENOUGH = 15  # So many players of the same champion are needed for the numbers that depend on its abilities.
SHORT = {"Master and higher": "Master+"}


def measures(p, minutes):
    """The numbers of one player behind the score. What a game does not tell is left out."""
    def per(part, time):
        return p[part] / minutes * time if p.get(part) is not None else None

    gold, plus = p["gold_min"] * minutes, p.get("plus")
    found = {
        "minutes": minutes, "takedowns": (p["kills"] + p["assists"]) / minutes * 10, "fights": p["fights"], "deaths": p["deaths"] / minutes * 10,
        "damage": p["damage_share"], "farm": p["farm"] / minutes, "gold": p["gold_min"], "vision": p["vision"] / minutes,
        "xp": per("xp", 1), "monsters": monster_share(p), "towers": per("towers", 10), "tower_damage": per("tower_damage", 1),
        "wards": per("wards", 10), "cleared": per("cleared", 10), "control": per("control", 1), "help": per("help", 1),
        "deaths_game": p["deaths"], "impact": plus + p["minus"] if plus is not None else None, "dpm": per("damage", 1),
        "dpg": p["damage"] / gold if p.get("damage") is not None and gold else None,
        "soak": p["taken"] / max(1, p["deaths"]) if p.get("taken") is not None else None, "vision_lead": per("vision_lead", 1),
        **{part: per(part, 10) for part in ("shutdown", "special", "given", "caught", "costly", "camps", "monster_damage", "crabs", "plates",
                                            "inhibitors", "placed", "stops", "setups", "saves", "dodged", "hits")},
        **{part: p.get(part) for part in ("early", "lead", "xp_lead", "front", "kill_work", "dead_time", "fight_there", "fight_result",
                                          "fight_first", "farm10", "cs_lead", "cs_end", "level_lead", "solo", "early_deaths", "first_blood",
                                          "lanes", "late_gold", "late_part", "late_deaths", "steals", "lost_steals", "before")}}
    return {part: value for part, value in found.items() if value is not None}


def shown(part, value, minutes, average=False):
    """A number the way it is written in the window: "6", "+12" or "34%". Averages of small numbers get one decimal more."""
    _, form, per = NUMBERS[part]
    if form == "yes":
        return f"{value:.0%}" if average else "yes" if value else "no"
    if per:
        value = value * minutes / per
    if average and form in ("{:.0f}", "{:+.0f}") and abs(value) < 20:
        form = form.replace("0f", "1f")
    text = form.format(value)
    if not float(text.replace(",", "").rstrip("%")):
        return "0%" if text.endswith("%") else "0"
    return text.replace("-", "\u2212")


def monster_share(p):
    """The share of all dragons, heralds and Barons of the game that this player helped to take. Three Void Grubs count as one."""
    if not p.get("epics"):
        return None
    return min(1, (p["dragons"] + p["heralds"] + p["barons"] + p["grubs"] / 3) / p["epics"])


def better_than(value, others):
    """The share of the others (sorted) with a lower number. The same number counts half."""
    return (bisect_left(others, value) + bisect_right(others, value)) / 2 / len(others)


def rounded(value):
    """Three digits, the way averages.py has them. So the same number is still the same."""
    return int(value) if value == int(value) and abs(value) < 10_000 else float(f"{value:.3g}")


def curve(steps):
    """The share of players below, when the average is 0 and a usual step away from it is 1."""
    return 1 / (1 + exp(-1.7 * max(-6, min(6, steps))))


def parts_of(area, role):
    """The numbers of an area that fit this role, and how much each one counts."""
    return {part: count for part, count in AREAS[area][1].items() if role in ONLY.get(part, (role,))}


def area_value(area, points, role):
    """The points of one area from the points of its numbers. None when the game tells none of them."""
    found = [(points[part], count) for part, count in parts_of(area, role).items() if part in points]
    return sum(value * count for value, count in found) / sum(count for _, count in found) if found else None


# ---------- What is not your doing ----------

FAIR = None  # What fairness.py knows. Loaded when it is needed for the first time.
NOT_YOURS = ("length", "champion", "rival")


def known_of(role):
    """What fairness.py knows about this role, or None."""
    global FAIR
    if FAIR is None:
        FAIR = fairness.load()
    known = FAIR.get(role)
    if known and "place" not in known:
        known["place"] = {name: n for n, name in enumerate(known["parts"])}
    return known


def unfair(role, champion, rival, minutes, use=NOT_YOURS):
    """How much of every number comes from the champion, the opponent and the length of the game: ({number: share}, {number: share}).

    .08 is 8 points too many. The second one is for the numbers that depend on the abilities, when there are too few players of the same
    champion to compare with.
    """
    known = known_of(role)
    if not known or not use:
        return {}, {}
    rows = [(.01 * share, known["length"][n]) for n, share in fairness.weights(minutes)] if "length" in use and minutes else []
    if "rival" in use and rival in known["rival"]:
        rows.append((.01, known["rival"][rival]))
    without = {part: sum(share * row[n] for share, row in rows) for part, n in known["place"].items()}
    own = known["champion"].get(champion) if "champion" in use else None
    if not own:
        return without, without
    kit = known["kit"][champion]
    return {part: without[part] + .01 * own[n] for part, n in known["place"].items()}, {part: without[part] + .01 * kit.get(part, 0) for part in kit}


def players_like(role, champion):
    """How many real players of this champion fairness.py was measured with."""
    return (known_of(role) or {}).get("size", {}).get(champion, 0)


def rival_of(players, n):
    """The champion with the same role in the other team, or None."""
    found = [p["champion"] for p in players if p["team"] != players[n]["team"] and p["role"] == players[n]["role"]]
    return found[0] if len(found) == 1 else None


def team_ahead(players, scores, n):
    """How much better your four teammates played than the four enemies who are not your opponent."""
    mates = [s for p, s, m in zip(players, scores, range(len(players))) if p["team"] == players[n]["team"] and m != n]
    others = [s for p, s in zip(players, scores) if p["team"] != players[n]["team"] and p["role"] != players[n]["role"]]
    return sum(mates) / len(mates) - sum(others) / len(others) if mates and others else 0


# ---------- Who you are compared with ----------

class Group:
    """Real players with one role, and one type of champion when there are enough of them.

    same: {champion: [the numbers of one player, ...]} with players of the same champion in this role, for the numbers in KIT.
    """

    def __init__(self, role, kind, who, players, same=None):
        self.role, self.who, self.size = role, who, len(players)
        self.weights = weights_of(role, kind)
        numbers = {part: sorted(p[part] for p in players if part in p) for part in {part for p in players for part in p} & set(NUMBERS)}
        self.means = {part: sum(values) / len(values) for part, values in numbers.items()}
        self.numbers = {part: self.kept(values) for part, values in numbers.items()}
        self.same = {champion: {part: sorted(p[part] for p in some if part in p) for part in KIT} for champion, some in (same or {}).items()}
        everyone = [p for p in players if part_of_all(p)]
        deaths = [p["deaths_game"] for p in players if "deaths_game" in p]
        if deaths:
            self.means["deaths_game"] = sum(deaths) / len(deaths)
        areas = [self.areas_of(self.points(p, p.get("champion"))) for p in everyone]  # Their opponents are not known here.
        self.areas = {area: self.kept(sorted(a[area] for a in areas if a[area] is not None)) for area in AREAS}
        self.totals = self.kept(sorted(self.total({area: self.area(area, value) for area, value in a.items() if value is not None})
                                       for a in areas))

    def kept(self, values):
        """What is kept of these sorted values. averages.py only gets a few of them."""
        return values

    def others(self, part, champion):
        """The numbers of the players this one is compared with, sorted. Empty when there are none."""
        same = self.same.get(champion, {}).get(part, ()) if part in KIT else ()
        if len(same) >= SAME_ENOUGH:
            return same
        return () if part in NEEDS_SAME else self.numbers.get(part, ())

    def points(self, found, champion=None, rival=None, use=NOT_YOURS):
        """Every number as the share of these players who did worse, without what is not your doing."""
        points, (more, kit) = {}, unfair(self.role, champion, rival, found.get("minutes"), use)
        for part, value in found.items():
            others = self.others(part, champion)
            if others:
                share = better_than(value, others)
                share = 1 - share if part in LESS_IS_BETTER else share
                points[part] = max(0, min(1, share - (kit if part in KIT and others is self.numbers.get(part) else more).get(part, 0)))
        return points

    def usual_of(self, part, champion=None):
        """What these players reach on average, or None."""
        others = self.others(part, champion)
        return sum(others) / len(others) if others else None

    def fair_usual(self, part, champion, rival, minutes):
        """What is usual with this champion, against this opponent and in a game of this length. None when nobody knows."""
        usual, others = self.usual_of(part, champion), self.others(part, champion)
        if usual is None or not others or NUMBERS[part][1] == "yes":
            return usual
        more, kit = unfair(self.role, champion, rival, minutes)
        more = (kit if part in KIT and others is self.numbers.get(part) else more).get(part, 0)
        if part in LESS_IS_BETTER:
            more = -more

        def at(share):
            place = max(0, min(1, share)) * (len(others) - 1)
            low = int(place)
            return others[low] + (others[min(low + 1, len(others) - 1)] - others[low]) * (place - low)
        return usual + at(.5 + more) - at(.5)

    def areas_of(self, points):
        return {area: area_value(area, points, self.role) for area in AREAS}

    def area(self, area, value):
        return better_than(value, self.areas[area]) if self.areas[area] else value

    def total(self, areas):
        weight = sum(self.weights[area] for area in areas)
        return sum(value * self.weights[area] for area, value in areas.items()) / weight if weight else .5

    def score(self, total):
        return better_than(total, self.totals)


def part_of_all(p):
    """True when the game of this player was read with all numbers. Older saved ones only know some."""
    return "impact" in p


class SavedGroup(Group):
    """The real players that came with the app (averages.py), used until enough games of your rank are read."""

    def __init__(self, role, kind, saved):
        who = f"{kind} {ROLE_NAMES[role]}" if f"{role} {kind}" in saved else ROLE_NAMES[role]
        found = saved.get(f"{role} {kind}") or saved[role]
        self.role, self.who, self.size, self.same = role, f"{averages.WHO} {who}", found["size"], {}
        self.weights, self.numbers, self.means = weights_of(role, kind), found["numbers"], found["means"]
        self.areas, self.totals = {area: found["areas"].get(area, []) for area in AREAS}, found["totals"][kind]

    def points(self, found, champion=None, rival=None, use=NOT_YOURS):
        return super().points({"minutes": found.get("minutes"), **{part: rounded(value) for part, value in found.items() if part in self.numbers}},
                              champion, rival, use)

    def area(self, area, value):
        return super().area(area, rounded(value))


class AramGroup(Group):
    """Our own averages for ARAM."""

    def __init__(self, role, kind):
        self.role, self.who, self.size, self.same = role, None, 0, {}
        self.weights = {area: weight if area in IN_ARAM else 0 for area, weight in weights_of(role, kind).items()}
        self.usual = {part: (mean * ARAM_BY_TYPE[kind].get(part, 1), spread * ARAM_BY_TYPE[kind].get(part, 1))
                      for part, (mean, spread) in ARAM.items()}
        self.means = {part: mean for part, (mean, _) in self.usual.items()}

    def points(self, found, champion=None, rival=None, use=()):
        points = {part: curve((value - self.usual[part][0]) / self.usual[part][1]) for part, value in found.items() if part in self.usual}
        return {part: 1 - value if part in LESS_IS_BETTER else value for part, value in points.items()}

    def usual_of(self, part, champion=None):
        return self.means.get(part)

    def fair_usual(self, part, champion, rival, minutes):
        return self.means.get(part)

    def area(self, area, value):
        return value

    def score(self, total):
        return curve((total - .5) / ARAM_SPREAD)


STANDARDS = {}  # Real players of your rank and of the rank above. Empty until enough games are read.
SAVED, OWN_GROUPS = {}, {}


def own_group(role, kind, aram=False):
    """Who everybody is compared with as long as there are no games of the own rank."""
    if (role, kind, aram) not in OWN_GROUPS:
        if not SAVED:
            SAVED.update(averages.load())
        OWN_GROUPS[role, kind, aram] = AramGroup(role, kind) if aram else SavedGroup(role, kind, SAVED)
    return OWN_GROUPS[role, kind, aram]


def saved_player(role):
    """What the players that came with the app reach on average in this role, written like real_games.average_player()."""
    return {"rank": averages.WHO, "games": averages.GAMES, "means": {kind: own_group(role, kind).means for kind in TYPES}}


def use_standards(found):
    """Compare with these real players from now on. None: with the ones that came with the app."""
    global STANDARDS  # Replaced as a whole, because the window may be reading it right now.
    STANDARDS = found or {}


def group_of(role, champion, aram=False):
    """Who a game with this role and champion is compared with."""
    kind = type_of(champion)
    return (None if aram else STANDARDS.get("groups", {}).get((role, kind))) or own_group(role, kind, aram)


def target_of(role, champion):
    """Who you should catch up with: the same role and type one rank above yours. Your own rank when that one is not read."""
    return STANDARDS.get("targets", {}).get((role, type_of(champion))) or group_of(role, champion)


def make_groups(ranks, same=None, enough=GROUP_ENOUGH, make=Group):
    """{(role, type): Group} from real players. ranks: [(rank, {(role, type): [numbers of one player, ...]}), ...].

    same: {(role, champion): [numbers of one player, ...]} from all ranks.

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
                some = {champion: found for (where, champion), found in (same or {}).items() if where == role and type_of(champion) == kind}
                groups[role, kind] = make(role, kind, f"{rank_names(used)} {who}", players, some)
    return groups


def rank_names(ranks):
    """Gold, Platinum and Emerald."""
    names = [SHORT.get(rank, rank) for rank in ranks]
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


# ---------- One game ----------

FRONT_DEATHS = ("deaths", "dead_time", "caught", "given", "costly", "late_deaths", "fight_first")
FRONT_EASE = .62  # 1 would change nothing. With this, deaths that only 20 of 100 players top count like 37 of 100.


def only_fronts(players):
    """The places of players who are the only front line of their team: one tank, or one fighter without any tank.

    Somebody has to go in first there, so deaths are a part of the job. It only counts for those who really took the damage.
    """
    found = set()
    for team in {p["team"] for p in players}:
        side = [(n, p) for n, p in enumerate(players) if p["team"] == team]
        kinds = {n: type_of(p["champion"]) for n, p in side}
        fronts = [n for n, kind in kinds.items() if kind == "tank"] or [n for n, kind in kinds.items() if kind == "fighter"]
        if len(side) == 5 and len(fronts) == 1:
            taken = {n: p.get("front") for n, p in side}
            if taken[fronts[0]] is None or taken[fronts[0]] >= sorted((v or 0 for v in taken.values()), reverse=True)[1]:
                found.add(fronts[0])
    return found


def study(p, minutes, aram=False, front=False, rival=None, use=NOT_YOURS):
    """Everything about how one player played: the score, the areas, every number and who it was compared with.

    front: this player was the only front line of the team, so deaths count less. rival: the champion of the opponent.
    use: which of the things that are not your doing are taken out.
    """
    group, found = group_of(p["role"], p["champion"], aram), measures(p, minutes)
    points = group.points(found, p["champion"], rival, use)
    if front:
        points.update({part: points[part] ** FRONT_EASE for part in FRONT_DEATHS if part in points})
    areas = {area: group.area(area, value) for area, value in group.areas_of(points).items()
             if value is not None and group.weights[area]}
    total = group.total(areas)
    return {"score": max(1, min(99, round(100 * group.score(total)))), "total": total, "areas": areas, "points": points, "numbers": found, "group": group}


STEEP = 1.5  # How fast the score grows with the areas around the average.


def shares_of(score, total, areas, weights):
    """How many points every area gave or took, from 50 on: {area: points}. All together they are exactly the score."""
    weight = sum(weights[area] for area in areas)
    steep = (score - 50) / (total - .5) if abs(total - .5) > .03 else 100 * STEEP
    steep = steep if 60 < steep < 600 else 100 * STEEP
    exact = {area: steep * weights[area] * (value - .5) / weight for area, value in areas.items()}
    rest = score - 50 - sum(exact.values())  # The curve of the score is not quite straight. The areas carry that by their size.
    size = sum(abs(v) for v in exact.values()) or 1
    exact = {area: v + rest * abs(v) / size for area, v in exact.items()}
    whole = {area: round(v) for area, v in exact.items()}
    missing = score - 50 - sum(whole.values())
    for area in sorted(exact, key=lambda a: (exact[a] - whole[a]) * (1 if missing > 0 else -1), reverse=True)[:abs(missing)]:
        whole[area] += 1 if missing > 0 else -1
    return whole


def made_of(p, minutes, front, rival, found):
    """The score of one player taken apart: what every area gave, and what was taken out because it was not your doing."""
    steps, before = {}, study(p, minutes, False, front, rival, ())["score"]
    for n, name in enumerate(NOT_YOURS):
        now = study(p, minutes, False, front, rival, NOT_YOURS[:n + 1])["score"]
        steps[name], before = now - before, now
    return {"areas": shares_of(found["score"], found["total"], found["areas"], found["group"].weights), "fair": steps,
            "same": players_like(p["role"], p["champion"])}


def details(game, columns):
    """Every number behind the score of one game, by area: [(area, points, weight, [(number, you, usual, points or None), ...]), ...].

    The areas that count most come first. The numbers are ready to be written.
    """
    if not game.get("people"):
        return []
    minutes = max(1, (game.get("seconds") or game["minutes"] * 60) / 60)
    players = [dict(zip(columns, row)) for row in game["people"]]
    me = players[game["me"]]
    rival = rival_of(players, game["me"])
    found = study(me, minutes, game["aram"], bool(game.get("only_front")), rival)
    rows = []
    for area, value in sorted(found["areas"].items(), key=lambda a: -found["group"].weights[a[0]]):
        numbers = []
        for part in parts_of(area, me["role"]):
            if part in found["numbers"] and part in found["points"]:
                usual = found["group"].fair_usual(part, me["champion"], rival, minutes)
                numbers.append((NUMBERS[part][0], shown(part, found["numbers"][part], minutes),
                                shown(part, usual, minutes, True) if usual is not None else "", round(100 * found["points"][part])))
        rows.append((area, round(100 * value), found["group"].weights[area], numbers))
    return rows


def rescore(game, columns):
    """Work out the AI score, your place and your team's average from the saved numbers of all ten players."""
    if not game.get("people"):
        return  # Saved by an older version. It keeps its old score until it is read again.
    minutes = max(1, (game.get("seconds") or game["minutes"] * 60) / 60)
    players, me = [dict(zip(columns, row)) for row in game["people"]], game["me"]  # Older games have fewer columns.
    fronts = set() if game["aram"] else only_fronts(players)
    found = [study(p, minutes, game["aram"], n in fronts, rival_of(players, n)) for n, p in enumerate(players)]
    game["only_front"] = me in fronts
    scores = [f["score"] for f in found]
    mates = [scores[n] for n, p in enumerate(players) if p["team"] == players[me]["team"] and n != me]
    group = found[me]["group"]
    game["score"], game["scores"] = scores[me], scores
    game["place"] = 1 + sum(score > scores[me] for score in scores)
    game["team_score"] = round(sum(mates) / len(mates)) if mates else scores[me]
    game["team_place"] = 1 + sum(score > scores[me] for score in mates)
    game["areas"] = [[area, round(100 * value), group.weights[area]] for area, value in found[me]["areas"].items()]
    game["group"] = group.who
    game["made"] = None
    if not game["aram"] and part_of_all(found[me]["numbers"]):
        game["made"] = made_of(players[me], minutes, me in fronts, rival_of(players, me), found[me])
        slope = (known_of(players[me]["role"]) or {}).get("team", 0)
        game["made"]["expected"] = max(1, min(99, round(50 + slope * team_ahead(players, scores, me))))
    for n, p in enumerate(players):
        if game["rival"] and p["team"] != players[me]["team"] and p["role"] == players[me]["role"]:
            game["rival"]["score"] = scores[n]


def areas_in(game):
    """The saved areas of a game: [(area, points, weight), ...]. Areas of older versions are left out until the score is made again."""
    return [tuple(a) for a in game.get("areas") or [] if a[0] in AREAS]


def for_this_game(game):
    """What players usually get when their team does as well as yours did, next to your score. None for games without it."""
    usual = (game.get("made") or {}).get("expected")
    if usual is None:
        return None
    gap = game["score"] - usual
    return f"With a team like yours in this game, players usually get {usual}. You were {abs(gap)} points {'above' if gap > 0 else 'below'} that." if gap else (
        f"With a team like yours in this game, players usually get {usual}, the same as you.")


CARRIED = 20  # So many points above or below your teammates. Then every label comes up in about a third of all games.
BEST = 10  # For the best player of all ten this lead is enough.


def who_carried(game):
    """Your score next to the average of your four teammates. Everyone is compared with players of their own role and type."""
    gap = game["score"] - game["team_score"]
    ahead = gap >= CARRIED or gap >= BEST and game["place"] == 1
    if game["win"]:
        return "You carried" if ahead else "Your team carried" if gap <= -CARRIED else "Team effort"
    return "You played well, team lost" if ahead else "You struggled" if gap <= -CARRIED else "Team struggled together"


WAITING = None  # (rank, games that are read, games that are needed) while the app reads the first games of your rank.


def wait_for(waiting):
    """Tell how far the reading of real players is, or None."""
    global WAITING
    WAITING = waiting


def targets_from():
    """Whose averages are the targets, in words."""
    return rank_names([STANDARDS["above"] or STANDARDS["rank"]]) if STANDARDS else averages.WHO


def score_note():
    """What the AI score means right now."""
    who, games = (rank_names([STANDARDS["rank"]]), STANDARDS["games"]) if STANDARDS else (averages.WHO, averages.GAMES)
    note = f"AI score: how many of 100 real {who} players with the same role and type of champion played worse. 50 is average. From {games} real games."
    if WAITING and not STANDARDS:
        note += f" Your own rank takes over at {WAITING[2]} games, {WAITING[1]} {SHORT.get(WAITING[0], WAITING[0])} games are read."
    return note
