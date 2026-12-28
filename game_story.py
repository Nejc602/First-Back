"""What happened in one game, minute by minute: every kill, death, objective and tower, who did it, and what it was worth.

What an event is worth is how much it changed the chance to win. That was measured in public data: 24,912 ranked games with the
gold, XP, towers and objectives of both teams every two minutes, brought to the level of 12,000 ranked games of patches 26.23 and
26.24. Then it was checked with 942 games that the app has read itself (SURE). An event counts more in a close game and less when the game is decided anyway.
A kill is shared by everyone who took part: half by who did the damage, the rest for the last hit and for being there.
Vision, crowd control and healing have no moment of their own, so they are not in here. ai_score.py counts them.
"""

from math import exp

EARLY = 14  # Kills until this minute belong to the early game.
LANES_BEGIN = 1.1  # Minutes. Minions appear at 0:30 and meet around 1:00. Who dies before that died in a fight at level 1, not in lane.
LEAD = 15  # The lead over the opponent is measured at this minute, and the late game begins.
MONSTERS = {"DRAGON": "dragons", "RIFTHERALD": "heralds", "HORDE": "grubs", "BARON_NASHOR": "barons"}
TOWERS = {"OUTER_TURRET": "outer", "INNER_TURRET": "inner", "BASE_TURRET": "base", "NEXUS_TURRET": "nexus"}

# ---------- The chance to win ----------

# How much 1,000 gold, 1,000 XP and every single thing count at these minutes. In between it changes evenly.
MINUTES = (11, 15, 19, 23, 27, 31, 38)
WORTH = {
    "gold": (.36, .26, .17, .11, .075, .045, .02), "xp": (.233, .195, .185, .178, .167, .16, .13),
    "outer": (0, .01, .055, .07, .07, .05, .04), "inner": (0, .03, .08, .08, .08, .1, .13), "base": (.15, .15, .28, .48, .57, .65, .58),
    "nexus": (.15,) * 7, "inhibitor": (.24, .24, .36, .3, .33, .37, .5), "dragon": (.29, .27, .28, .28, .255, .25, .16),
    "soul": (.35,) * 7, "elder": (.6,) * 7, "baron": (.5,) * 7, "fresh": (0, .007, .036, .072, .126, .177, .263)}
# How sure a lead is in games of patch 26.24, next to the table above. Late in the game comebacks are more common now.
SURE = (1.04, 1, .92, .81, .75, .73, .6)
TODAY = .9  # In today's games a lead is worth a little less than in the measured ones.
DECIDED = 2.2  # From about 90 % on, a game counts as decided, and events do not lose more of their worth.
BARON_TIME, ELDER_TIME, INHIBITOR_TIME, FRESH = 180, 150, 300, 120  # Seconds.

# Gold that comes with it, for the whole team (patch 26.24).
TOWER_GOLD = {"outer": 250, "inner": 125, "base": 125, "nexus": 250}
FIRST_TOWER, PLATE_GOLD, ASSIST_GOLD = 300, 120, 150
# What monsters are worth on top of the table, with their own gold and XP.
MONSTER_WORTH = {"dragons": .28, "elder": .9, "soul": .63, "heralds": .18, "grubs": .04, "barons": .7}
CS_GOLD, CS_XP = .021, .02  # One minion or jungle monster, in thousands.


def worth(part, minute):
    """How much one of these counts at this minute."""
    return at_minute(WORTH[part], minute) * at_minute(SURE, minute)


def at_minute(values, minute):
    """The value for this minute, when there is one for each of MINUTES."""
    if minute <= MINUTES[0]:
        return values[0]
    for (a, one), (b, two) in zip(zip(MINUTES, values), zip(MINUTES[1:], values[1:])):
        if minute <= b:
            return one + (two - one) * (minute - a) / (b - a)
    return values[-1]


def share(lead):
    """The chance to win with this lead."""
    return 1 / (1 + exp(-TODAY * max(-8, min(8, lead))))


def gain(lead, more):
    """How many percent the chance to win grows, from this lead on, with this much more."""
    lead = max(-DECIDED, min(DECIDED, lead))
    return 100 * (share(lead + more) - share(lead))


def kill_xp(level):
    """The XP of a kill: 42 at level 1 and 990 at level 18."""
    return 42 + 55.8 * (min(18, max(1, level)) - 1)


def plates_worth(plates):
    """What turret plates were worth: their gold in the middle of the lane phase of an even game."""
    return round(gain(0, plates * PLATE_GOLD / 1000 * worth("gold", 12)), 1)


RESPAWN = (10, 10, 12, 12, 14, 16, 20, 25, 28, 32.5, 35, 37.5, 40, 42.5, 45, 47.5, 50, 52.5)


def dead_for(level, minute):
    """How many seconds somebody is dead."""
    longer = 0
    if minute >= 15:
        longer = .00425 * 2 * (min(30, minute) - 15) + .003 * 2 * (max(30, min(45, minute)) - 30) + .0145 * 2 * (max(45, minute) - 45)
    return RESPAWN[min(18, max(1, level)) - 1] * (1 + min(.5, longer))


# ---------- Reading the minutes ----------

FIGHT_TIME, FIGHT_SPACE = 15, 4500  # Kills with less time and space between them belong to the same fight.
BEFORE = 90  # Wards in the last seconds before a big monster dies count as preparing for it.
WARDS = {"YELLOW_TRINKET", "CONTROL_WARD", "SIGHT_WARD", "BLUE_TRINKET"}
LAST_HIT, BEING_THERE = .2, .3  # The rest of a kill goes to who did the damage.
SECURED = .35  # This part of a big monster goes to who took it, the rest to everyone who was there.
WHILE_DEAD = .5  # This part of what the enemy takes while you are dead is on you.


def takers(event):
    """Everyone who took part in this kill."""
    return {event.get("killerId"), *(event.get("assistingParticipantIds") or [])} - {0, None}


def farm_of(frame):
    return frame.get("minionsKilled", 0) + frame.get("jungleMinionsKilled", 0)


def monster_of(event):
    """Which big monster it was: "dragons", "elder", "heralds", "grubs", "barons", or None."""
    part = MONSTERS.get(event.get("monsterType"))
    return "elder" if part == "dragons" and event.get("monsterSubType") == "ELDER_DRAGON" else part


class Story:
    """One game on Summoner's Rift. players: [{"number", "team", "role", "champion"}, ...], frames: Riot's minutes.

    moments: everything that was worth something, in order: {"at" (seconds), "kind", "team", "worth", "parts": {number: points}, ...}.
    chances: the chance of the blue team to win after every minute, in percent.
    """

    def __init__(self, frames, players, minutes):
        self.players = {p["number"]: p for p in players}
        self.minutes, self.moments, self.chances = minutes, [], []
        self.frames = []  # Every minute as {number: the numbers of this player}.
        for frame in frames:
            now = frame.get("participantFrames") or {}
            self.frames.append({f.get("participantId", int(key)): f for key, f in now.items()})
        self.events = sorted((e for frame in frames for e in frame.get("events") or []), key=lambda e: e.get("timestamp", 0))
        self.rival = {}
        for p in players:
            others = [q["number"] for q in players if q["role"] == p["role"] and q["team"] != p["team"]]
            if len(others) == 1:
                self.rival[p["number"]] = others[0]
        self.deaths, self.taken = [], []  # What is needed to see what a death cost.
        self.things = {team: dict.fromkeys(("outer", "inner", "base", "nexus", "dragon"), 0) for team in (100, 200)}
        self.lately = []  # (seconds, team, kind) of Barons, Elder Dragons, inhibitors and kills.
        self.souls, self.first_tower = set(), True
        self.play()
        self.blame()
        self.fights = self.find_fights()
        self.farm = self.farm_points()

    # ----- The state of the game -----

    def frame(self, at):
        """The last full minute before this moment."""
        return self.frames[min(len(self.frames) - 1, max(0, int(at // 60)))] if self.frames else {}

    def side(self, number):
        return self.players[number]["team"] if number in self.players else None

    def lead(self, at, team):
        """How far this team is ahead at this second."""
        minute, frame, sign = at / 60, self.frame(at), 1 if team == 100 else -1
        total = 0
        for part, name in (("gold", "totalGold"), ("xp", "xp")):
            ahead = sum((1 if self.side(n) == 100 else -1) * f.get(name, 0) for n, f in frame.items() if n in self.players)
            total += ahead / 1000 * worth(part, minute)
        blue, red = self.things[100], self.things[200]
        total += sum((blue[part] - red[part]) * worth(part, minute) for part in blue)
        for when, side, kind in self.lately:
            lasts = {"baron": BARON_TIME, "elder": ELDER_TIME, "inhibitor": INHIBITOR_TIME, "fresh": FRESH}[kind]
            if 0 <= at - when < lasts:
                total += (1 if side == 100 else -1) * worth(kind, minute)
        total += sum((1 if side == 100 else -1) * worth("soul", minute) for side in self.souls)
        return sign * total

    def add(self, at, kind, team, more, parts, **what):
        """One moment. The parts say who gets how much of it: {number: share}."""
        value = gain(self.lead(at, team), more)
        self.moments.append({"at": at, "kind": kind, "team": team, "worth": value, "parts": {n: value * part for n, part in parts.items()},
                             **what})
        return value

    # ----- Going through the game -----

    def play(self):
        minute = 0
        for event in self.events:
            at = event.get("timestamp", 0) / 1000
            while minute < len(self.frames) and minute * 60 <= at:
                self.chances.append(100 * share(self.lead(minute * 60, 100)))
                minute += 1
            kind = event.get("type")
            if kind == "CHAMPION_KILL":
                self.kill(at, event)
            elif kind == "ELITE_MONSTER_KILL" and monster_of(event):
                self.monster(at, event)
            elif kind == "BUILDING_KILL":
                self.building(at, event)
        while minute < len(self.frames):
            self.chances.append(100 * share(self.lead(minute * 60, 100)))
            minute += 1

    def kill(self, at, event):
        victim = event.get("victimId")
        if victim not in self.players:
            return
        team, minute = 300 - self.side(victim), at / 60
        level = self.frame(at).get(victim, {}).get("level", 1)
        there = {n for n in takers(event) if self.side(n) == team}
        gold, shutdown = event.get("bounty"), event.get("shutdownBounty") or 0
        gold = gold if gold is not None else 300 if there else 0  # The League client does not tell it.
        damage = {}
        for hit in event.get("victimDamageReceived") or []:
            if self.side(hit.get("participantId")) == team:
                who = hit["participantId"]
                damage[who] = damage.get(who, 0) + sum(hit.get(k) or 0 for k in ("physicalDamage", "magicDamage", "trueDamage"))
        more = worth("fresh", minute)
        if there:
            more += ((gold + shutdown + (ASSIST_GOLD if len(there) > 1 else 0)) * worth("gold", minute)
                     + kill_xp(level) * (.9 if len(there) > 1 else 1) * worth("xp", minute)) / 1000
        everyone, all_damage = there | set(damage), sum(damage.values())
        near = everyone | {victim} | {hit.get("participantId") for hit in event.get("victimDamageDealt") or [] if self.side(hit.get("participantId")) == team}
        parts = {}
        for n in everyone:
            part = (1 - LAST_HIT - BEING_THERE) * (damage.get(n, 0) / all_damage if all_damage else 1 / len(everyone))
            parts[n] = part + BEING_THERE / len(everyone) + (LAST_HIT if n == event.get("killerId") else 0)
        whole = sum(parts.values())
        parts = {n: part / whole for n, part in parts.items()} if whole else {}
        parts[victim] = -1
        self.add(at, "kill", team, more, parts, victim=victim, killer=event.get("killerId") or 0, there=sorted(there), gold=gold + shutdown,
                 shutdown=shutdown, damage={n: d / all_damage for n, d in damage.items()} if all_damage else {},
                 place=event.get("position") or {}, near=near)
        self.deaths.append((at, at + dead_for(level, minute), victim, self.moments[-1]))
        self.lately.append((at, team, "fresh"))

    def monster(self, at, event):
        kind, there, team = monster_of(event), takers(event), event.get("killerTeamId")
        there = {n for n in there if n in self.players}
        team = team if team in (100, 200) else self.side(next(iter(there), 0))
        if team not in (100, 200):
            return
        there = {n for n in there if self.side(n) == team}
        more = MONSTER_WORTH[kind] * at_minute(SURE, at / 60)
        soul = kind == "dragons" and self.things[team]["dragon"] == 3
        if soul:
            more = MONSTER_WORTH["soul"] * at_minute(SURE, at / 60)
        parts = {n: (1 - SECURED) / len(there) + (SECURED if n == event.get("killerId") else 0) for n in there}
        whole = sum(parts.values())
        self.add(at, "monster", team, more, {n: part / whole for n, part in parts.items()} if whole else {}, what=kind, soul=soul,
                 which=event.get("monsterSubType"), killer=event.get("killerId") or 0, there=sorted(there))
        self.taken.append((at, team, self.moments[-1]))
        if kind == "dragons":
            self.things[team]["dragon"] += 1
            if soul:
                self.souls.add(team)
        elif kind in ("barons", "elder"):
            self.lately.append((at, team, "baron" if kind == "barons" else "elder"))

    def building(self, at, event):
        lost = event.get("teamId")  # The team that lost it.
        if lost not in (100, 200):
            return
        team, minute, there = 300 - lost, at / 60, {n for n in takers(event) if self.side(n) == 300 - lost}
        if event.get("buildingType") == "INHIBITOR_BUILDING":
            what, more = "inhibitor", worth("inhibitor", minute) + .05 * worth("gold", minute)
            self.lately.append((at, team, "inhibitor"))
        else:
            what = TOWERS.get(event.get("towerType"), "outer")
            gold = TOWER_GOLD[what] + (FIRST_TOWER if self.first_tower else 0)
            more = worth(what, minute) + gold / 1000 * worth("gold", minute)
        first, self.first_tower = self.first_tower and what != "inhibitor", self.first_tower and what == "inhibitor"
        self.add(at, "building", team, more, {n: 1 / len(there) for n in there}, what=what, lane=event.get("laneType"), first=first,
                 killer=event.get("killerId") or 0, there=sorted(there))
        self.taken.append((at, team, self.moments[-1]))
        if what != "inhibitor":
            self.things[team][what] += 1

    def blame(self):
        """What the enemy took while somebody was dead is partly on them."""
        for start, end, victim, moment in self.deaths:
            moment["cost"] = []
        for at, team, moment in self.taken:
            dead = [(victim, death) for start, end, victim, death in self.deaths if start < at <= end and self.side(victim) != team]
            for victim, death in dead:
                part = WHILE_DEAD * moment["worth"] / len(dead)
                death["parts"][victim] -= part
                death["cost"].append((moment["what"], round(part, 2)))

    def find_fights(self):
        """Kills of both teams that belong together: [{"kills", "near"}, ...]. Only fights with three kills, or with six players."""
        fights = []
        for kill in (m for m in self.moments if m["kind"] == "kill"):
            place = kill["place"]
            for fight in reversed(fights):
                last = fight["kills"][-1]
                far = abs(place.get("x", 0) - last["place"].get("x", 0)) + abs(place.get("y", 0) - last["place"].get("y", 0))
                if kill["at"] - last["at"] <= FIGHT_TIME and far <= FIGHT_SPACE:
                    break
            else:
                fights.append(fight := {"kills": [], "near": set()})
            fight["kills"].append(kill)
            fight["near"] |= kill["near"]
        fights = [f for f in fights if len(f["kills"]) >= 3 or len(f["kills"]) == 2 and len(f["near"]) >= 6]
        for fight in fights:
            for kill in fight["kills"]:
                kill["fight"] = True
        return fights

    def farm_points(self):
        """{number: [points until minute 15, points after it]}: what more or less farm than the opponent was worth."""
        found = {}
        for n, other in self.rival.items():
            if self.players[n]["role"] == "Support":
                continue
            points, before = [0, 0], 0
            for minute, frame in enumerate(self.frames):
                if n in frame and other in frame:
                    ahead = farm_of(frame[n]) - farm_of(frame[other])
                    if ahead != before:
                        one = CS_GOLD * worth("gold", minute) + CS_XP * worth("xp", minute)
                        points[minute > LEAD] += gain(self.lead(minute * 60, self.side(n)), (ahead - before) * one)
                        before = ahead
            found[n] = points
        return found

    # ----- The numbers of every player -----

    def numbers(self):
        """{number: {name: value}}: what only the minutes tell about every player."""
        return {n: self.numbers_of(n) for n in self.players}

    def at(self, minute, n, *parts):
        """The sum of these numbers of a player after this minute, or None."""
        found = self.frames[minute].get(n) if 0 <= minute < len(self.frames) else None
        return sum(found.get(part, 0) for part in parts) if found else None

    def ahead(self, minute, n, *parts):
        """How far this player is ahead of the opponent after this minute, or None."""
        mine, other = self.at(minute, n, *parts), self.at(minute, self.rival.get(n), *parts)
        return None if mine is None or other is None else mine - other

    def numbers_of(self, n):
        me, team = self.players[n], self.side(n)
        kills = [m for m in self.moments if m["kind"] == "kill"]
        mine, ours, deaths = [k for k in kills if n in k["there"]], [k for k in kills if k["team"] == team], [k for k in kills if k["victim"] == n]
        rival, end, farm = self.rival.get(n), len(self.frames) - 1, ("minionsKilled", "jungleMinionsKilled")
        minute = min(LEAD, int(self.minutes), end)
        points = [m["parts"][n] for m in self.moments if n in m["parts"]] + self.farm.get(n, [])

        def alone(kill, killer, victim):
            """A kill one against one: nobody else took part, not even with damage."""
            return kill["killer"] == killer and kill["victim"] == victim and not set(kill["there"]) - {killer} and not set(kill["damage"]) - {killer}

        found = {
            "plus": round(sum(p for p in points if p > 0), 1), "minus": round(sum(p for p in points if p < 0), 1),
            # The League client does not tell who did the damage. Then this number is not known, which is not the same as 0.
            "kill_work": None if not any(k["damage"] for k in kills) else round(sum(k["damage"].get(n, 0) for k in ours) / len(ours), 4) if ours else 0,
            "shutdown": sum(k["shutdown"] for k in mine if k["killer"] == n), "given": sum(k["gold"] for k in deaths if k["there"]),
            "caught": sum(not k.get("fight") for k in deaths), "costly": sum(bool(k["cost"]) for k in deaths),
            "solo": (sum(alone(k, n, rival) for k in kills) - sum(alone(k, rival, n) for k in kills)) if rival else None,
            "early": sum(k["at"] < EARLY * 60 for k in mine), "early_deaths": sum(LANES_BEGIN * 60 <= k["at"] < EARLY * 60 for k in deaths),
            "farm10": self.at(10, n, *farm) if end >= 10 else None,
            **dict.fromkeys(("lead", "xp_lead", "cs_lead", "cs_end", "level_lead", "lanes", "late_gold", "late_part", "late_deaths",
                             "fight_there", "fight_result", "fight_first", "before")),
        }
        if minute >= 10:
            found["lead"], found["xp_lead"] = self.ahead(minute, n, "totalGold"), self.ahead(minute, n, "xp")
            found["cs_lead"] = self.ahead(minute, n, *farm)
            # A jungler helps three lanes, a support one.
            helped = {"Jungle": ("Top", "Mid", "Bot"), "Support": ("Bot",)}.get(me["role"], ())
            lanes = [self.ahead(minute, p["number"], "totalGold") for p in self.players.values() if p["team"] == team and p["role"] in helped]
            if lanes and None not in lanes:
                found["lanes"] = round(sum(lanes) / len(lanes))
        if end >= 3:
            found["cs_end"] = self.ahead(end, n, *farm)
            levels = [x for x in (self.ahead(m, n, "level") for m in range(3, end + 1)) if x is not None]
            found["level_lead"] = round(sum(levels) / len(levels), 2) if levels else None
        if self.minutes >= LEAD + 5 and end > LEAD:
            later, ends = self.minutes - LEAD, self.ahead(end, n, "totalGold")
            if ends is not None and found["lead"] is not None:
                found["late_gold"] = round((ends - found["lead"]) / later * 10)
            late = [k for k in ours if k["at"] >= LEAD * 60]
            found["late_part"] = round(sum(n in k["there"] for k in late) / len(late), 4) if len(late) >= 3 else None
            found["late_deaths"] = round(sum(k["at"] >= LEAD * 60 for k in deaths) / later * 10, 2)
        fights = [f for f in self.fights if sum(self.side(q) == team for q in f["near"]) >= 2]
        there = [f for f in fights if n in f["near"]]
        if fights:
            found["fight_there"] = round(len(there) / len(fights), 4)
        if there:
            found["fight_result"] = round(sum(1 if k["team"] == team else -1 for f in there for k in f["kills"]) / len(there), 2)
            firsts = [next((k["victim"] for k in f["kills"] if k["team"] != team), None) for f in there]
            found["fight_first"] = round(firsts.count(n) / len(there), 4)
        big = [m["at"] for m in self.moments if m["kind"] == "monster" and m["what"] != "grubs"]
        if big and any(e.get("type") == "WARD_PLACED" for e in self.events):  # The League client does not tell the wards.
            placed = [e.get("timestamp", 0) / 1000 for e in self.events if e.get("type") == "WARD_PLACED" and e.get("creatorId") == n
                      and e.get("wardType") in WARDS]
            found["before"] = round(sum(any(at - BEFORE <= w <= at for w in placed) for at in big) / len(big), 4)
        taken = {part: 0 for part in MONSTERS.values()}
        for m in (m for m in self.moments if m["kind"] == "monster" and n in m["there"]):
            taken["dragons" if m["what"] == "elder" else m["what"]] += 1
        found.update(taken, epics=round(sum(1 / 3 if m["what"] == "grubs" else 1 for m in self.moments if m["kind"] == "monster"), 2),
                     tower_events=sum(m["kind"] == "building" and m["what"] != "inhibitor" and n in m["there"] for m in self.moments))
        return found

    # ----- For the match history -----

    def stolen_worth(self, n, count):
        """What the monsters this player stole were worth on top, because the enemy did not get them either."""
        own = [m["worth"] for m in self.moments if m["kind"] == "monster" and m["killer"] == n]
        return round(count * sum(own) / len(own), 1) if own else round(count * gain(0, MONSTER_WORTH["dragons"]), 1)

    def leads(self):
        """[(minute, gold, XP, towers, dragons, chance to win)] of the blue team every five minutes, to check the chances with real games."""
        rows = []
        for minute in range(5, min(len(self.frames), len(self.chances)), 5):
            ahead = [sum((1 if self.side(n) == 100 else -1) * f.get(part, 0) for n, f in self.frames[minute].items() if n in self.players)
                     for part in ("totalGold", "xp")]
            towers, dragons = (sum((1 if m["team"] == 100 else -1) for m in self.moments if m["at"] <= minute * 60 and m["kind"] == kind
                                   and m["what"] in some) for kind, some in (("building", TOWERS.values()), ("monster", ("dragons", "elder"))))
            rows.append((minute, *ahead, towers, dragons, round(self.chances[minute])))
        return rows

    def chances_of(self, team):
        """The chance of this team to win after every minute, in whole percent."""
        return [round(c if team == 100 else 100 - c) for c in self.chances]

    def moments_of(self, n):
        """Everything one player did, in order, small enough to be saved and without names."""
        rival, found = self.rival.get(n), []

        def name(number):
            return self.players[number]["champion"] if number in self.players else None

        for m in self.moments:
            if n not in m["parts"]:
                continue
            moment = {"at": round(m["at"]), "points": round(m["parts"][n], 1)}
            if m["kind"] == "kill" and m["victim"] == n:
                moment.update(kind="death", who=name(m["killer"]), n=len(m["there"]), gold=m["shutdown"], cost=[what for what, _ in m["cost"]],
                              rival=m["killer"] == rival and len(m["there"]) == 1, fight=bool(m.get("fight")))
            elif m["kind"] == "kill":
                moment.update(kind="kill" if m["killer"] == n else "assist", who=name(m["victim"]), n=len(m["there"]),
                              share=round(100 * m["damage"].get(n, 0)) if m["damage"] else None, gold=m["shutdown"] if m["killer"] == n else 0,
                              rival=m["victim"] == rival and m["there"] == [n])
            elif m["kind"] == "monster":
                moment.update(kind="monster", what=m["what"], which=m["which"], soul=m["soul"], n=len(m["there"]), last=m["killer"] == n)
            else:
                moment.update(kind="building", what=m["what"], lane=m["lane"], first=m["first"], n=len(m["there"]))
            found.append(moment)
        for part, minute, ahead in ((0, min(LEAD, int(self.minutes)), LEAD), (1, None, len(self.frames) - 1)):
            points = round(self.farm.get(n, [0, 0])[part], 1)
            if points:
                lead = self.ahead(min(ahead, len(self.frames) - 1), n, "minionsKilled", "jungleMinionsKilled")
                before = self.ahead(LEAD, n, "minionsKilled", "jungleMinionsKilled") if part else 0
                found.append({"at": round((minute or self.minutes) * 60), "kind": "farm", "part": part, "cs": (lead or 0) - (before or 0), "points": points})
        found += [{"at": round(self.minutes * 60), **m} for m in getattr(self, "extra", {}).get(n, ())]
        return sorted(found, key=lambda m: m["at"])
