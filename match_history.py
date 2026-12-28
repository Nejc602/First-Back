"""Match history: reads your finished games and reviews how you played.

New games come from the League client right after a match. With your own Riot key, Riot's match data then adds what the
client does not tell: exact roles, when you bought each item, where you died, and older games.
Only YOUR champion is shown. The other players are used to compare, but their names are never saved.
How the AI score is made is in ai_score.py.
LP is Riot's own number. League does not keep it per game, so it is known only for games played while this app is used.
"""

import json
import os
import time
from datetime import datetime
from itertools import permutations
from pathlib import Path

import ai_score
import kept_games
from champ_select import CLIENT_ROLES, ROLE_OF, ROLES
from game_story import EARLY, LANES_BEGIN, MONSTERS, Story, plates_worth, takers
from item_logic import KNOWN

SAVE_FILE = Path(__file__).resolve().parent / "match_history.json"
PROBLEM_FILE = Path(__file__).resolve().parent / "match_history_problem.json"
RANK_FILE = Path(__file__).resolve().parent / "rank_history.json"
SAVE_FORMAT = 1
DETAIL = 9  # Games saved with less detail are read again while the client still has them.
KEEP_GAMES = 200
LIST_PATH = "/lol-match-history/v1/products/lol/current-summoner/matches?begIndex=0&endIndex=20"
GAME_PATH = "/lol-match-history/v1/games/{}"
TIMELINE_PATH = "/lol-match-history/v1/game-timelines/{}"
RANK_PATH = "/lol-ranked/v1/current-ranked-stats"

# Only these modes are read. Others (Arena, Brawl, custom games) are skipped on purpose.
QUEUES = {400: "Draft", 420: "Ranked Solo", 430: "Blind", 440: "Ranked Flex", 480: "Swiftplay", 490: "Quickplay",
          450: "ARAM"}
ARAM = 450
RANKED = {"Ranked Solo": "RANKED_SOLO_5x5", "Ranked Flex": "RANKED_FLEX_SR"}
TIERS = ("IRON", "BRONZE", "SILVER", "GOLD", "PLATINUM", "EMERALD", "DIAMOND")
DIVISIONS = ("IV", "III", "II", "I")
TOP_TIERS = ("MASTER", "GRANDMASTER", "CHALLENGER")
RANK_PARTS = {"from", "points", "wins", "losses", "rank"}
MINUS = "\u2212"

LAST_FIGHT = 2  # The last minutes of the game.


# ---------- Reading a game ----------

def find_roles(team, champion_of):
    """Give each of the five players a different role, using the client's hints."""
    def hint(p):
        lane = p.get("timeline") or {}
        where, job = (lane.get("lane") or "").upper(), (lane.get("role") or "").upper()
        if 11 in (p.get("spell1Id"), p.get("spell2Id")):
            return "Jungle"
        if where in ("BOTTOM", "BOT"):
            return "Support" if "SUPPORT" in job else "Bot" if "CARRY" in job else None
        return {"TOP": "Top", "MIDDLE": "Mid", "MID": "Mid"}.get(where)

    def points(p, role):
        usual = ROLE_OF.get(champion_of(p.get("championId")), "Top")
        farm = (p.get("stats") or {}).get("totalMinionsKilled", 0)
        smite = hint(p) == "Jungle"
        total = (4 if usual == role else 0) + (2 if hint(p) == role else 0)
        if role == "Jungle":
            total += 12 if smite else -12
        if role == "Support":
            total += 4 if farm < 60 else -8 if farm > 110 else 0
        return total

    # Try every way to share the five roles and keep the best one.
    best = max(permutations(ROLES, len(team)), key=lambda roles: sum(points(p, r) for p, r in zip(team, roles)))
    return {p["participantId"]: r for p, r in zip(team, best)}


# What is saved about each of the ten players, in this order. No names. Older games only have the first ones.
PEOPLE = ("team", "role", "champion", "kills", "deaths", "assists", "farm", "vision", "damage_share", "gold_min", "fights",
          "xp", "damage", "front", "control", "help", "wards", "cleared", "towers", "tower_damage", "dragons", "heralds",
          "grubs", "barons", "epics", "early", "lead", "xp_lead",
          "plus", "minus", "kill_work", "shutdown", "special", "dead_time", "given", "caught", "costly", "taken",
          "fight_there", "fight_result", "fight_first", "farm10", "camps", "cs_lead", "cs_end", "level_lead", "solo",
          "early_deaths", "first_blood", "lanes", "late_gold", "late_part", "late_deaths", "steals", "lost_steals",
          "monster_damage", "crabs", "plates", "inhibitors", "placed", "vision_lead", "before", "stops", "setups", "saves",
          "dodged", "hits")
FROM_MINUTES = ("dragons", "heralds", "grubs", "barons", "epics", "early", "lead", "xp_lead", "plus", "minus", "kill_work", "shutdown",
                "given", "caught", "costly", "fight_there", "fight_result", "fight_first", "farm10", "cs_lead", "cs_end", "level_lead",
                "solo", "early_deaths", "lanes", "late_gold", "late_part", "late_deaths", "before")


def from_riot(match, timeline=None, puuid=None):
    """Riot's own data for one game in the shape of the League client. Returns (game, timeline, your number)."""
    info = match["info"]
    people = [{"participantId": p["participantId"], "teamId": p["teamId"], "championId": p["championId"],
               "spell1Id": p.get("summoner1Id"), "spell2Id": p.get("summoner2Id"),
               "timeline": {"lane": p.get("lane"), "role": p.get("role")}, "stats": p} for p in info["participants"]]
    number = next((p["participantId"] for p in info["participants"] if puuid and p.get("puuid") == puuid), None)
    return {**{part: info.get(part) for part in ("gameId", "gameCreation", "gameDuration", "queueId")},
            "participants": people}, (timeline or {}).get("info"), number


def number(stats, *names):
    """The first of these numbers that the game tells, or None."""
    return next((stats[name] for name in names if stats.get(name) is not None), None)


def read_people(game, by_number, timeline=None):
    """The numbers of all players of one game, and its story. Some are only known with the minute-by-minute data.

    Returns (players, story). The story is None without the minutes.
    """
    people = game["participants"]
    minutes = max(1, game["gameDuration"] / 60)
    roles = {p["participantId"]: CLIENT_ROLES.get((p["stats"].get("teamPosition") or "").lower()) for p in people}
    if not all(roles.values()):  # Only Riot's own data has the exact roles. The client's roles have to be worked out.
        for team in (100, 200):
            roles.update(find_roles([p for p in people if p["teamId"] == team], by_number.get))

    def hits(stats):
        """All damage that hit this player, also what armor, magic resist and shields took away."""
        return (stats.get("totalDamageTaken") or 0) + (stats.get("damageSelfMitigated") or 0)

    def added(*parts):
        """The sum of these numbers, or None when the game tells none of them."""
        known = [part for part in parts if part is not None]
        return sum(known) if known else None

    players = []
    for p in people:
        s, mates = p["stats"], [q["stats"] for q in people if q["teamId"] == p["teamId"]]
        more = s.get("challenges") or {}  # Riot counts many small things for its challenges.
        kills = sum(m.get("kills", 0) for m in mates)
        damage, hit = sum(m.get("totalDamageDealtToChampions", 0) for m in mates), sum(map(hits, mates))
        helped = number(more, "effectiveHealAndShielding")
        if helped is None:
            helped = added(number(s, "totalHealsOnTeammates"), number(s, "totalDamageShieldedOnTeammates"))
        dead, objectives = number(s, "totalTimeSpentDead"), number(s, "damageDealtToObjectives")
        monsters = number(s, "damageDealtToEpicMonsters")
        if monsters is None and objectives is not None:
            monsters = max(0, objectives - (number(s, "damageDealtToBuildings", "damageDealtToTurrets") or 0))
        many = added(*(number(s, part) for part in ("doubleKills", "tripleKills", "quadraKills", "pentaKills")))
        steals = number(s, "objectivesStolen")
        players.append({
            "final": [i for i in (s.get(f"item{n}") for n in range(6)) if i in KNOWN],
            "number": p["participantId"], "team": p["teamId"], "role": roles[p["participantId"]],
            "champion": by_number.get(p["championId"], "?"), "win": bool(s.get("win")),
            "kills": s.get("kills", 0), "deaths": s.get("deaths", 0), "assists": s.get("assists", 0),
            "farm": s.get("totalMinionsKilled", 0) + s.get("neutralMinionsKilled", 0),
            "vision": s.get("visionScore", 0),
            "damage": s.get("totalDamageDealtToChampions", 0),
            "damage_share": round(s.get("totalDamageDealtToChampions", 0) / damage, 4) if damage else 0,
            "gold_min": round(s.get("goldEarned", 0) / minutes, 1),
            "fights": round(min(1, (s.get("kills", 0) + s.get("assists", 0)) / kills), 4) if kills else 0,
            "xp": number(s, "champExperience"), "front": round(hits(s) / hit, 4) if hit else None, "taken": hits(s) if hit else None,
            "control": number(s, "timeCCingOthers"), "help": None if helped is None else round(helped),
            "wards": max(number(s, "visionWardsBoughtInGame") or 0, number(s, "detectorWardsPlaced") or 0),
            "placed": number(s, "wardsPlaced"), "cleared": number(s, "wardsKilled"), "towers": number(s, "turretTakedowns"),
            "tower_damage": number(s, "damageDealtToTurrets"), "inhibitors": number(s, "inhibitorTakedowns", "inhibitorKills"),
            "plates": number(more, "turretPlatesTaken"), "monster_damage": monsters, "crabs": number(more, "scuttleCrabKills"),
            "stolen": steals or 0, "steals": None if steals is None else steals + (number(s, "objectivesStolenAssists") or 0) / 2,
            "special": added(many, number(more, "outnumberedKills")), "dead_time": None if dead is None else round(dead / minutes / 60, 4),
            "camps": number(s, "totalEnemyJungleMinionsKilled"), "first_blood": int(bool(s.get("firstBloodKill") or s.get("firstBloodAssist"))),
            "stops": number(more, "enemyChampionImmobilizations"), "setups": number(more, "immobilizeAndKillWithAlly"),
            "saves": number(more, "saveAllyFromDeath"), "dodged": number(more, "skillshotsDodged"), "hits": number(more, "skillshotsHit"),
            **dict.fromkeys(FROM_MINUTES),
        })
    for p in players:
        others = [q for q in players if q["team"] != p["team"]]
        rivals = [q for q in others if q["role"] == p["role"]]
        p["vision_lead"] = p["vision"] - rivals[0]["vision"] if len(rivals) == 1 else None
        p["lost_steals"] = sum(q["stolen"] for q in others) if p["steals"] is not None else None
    story = Story(timeline["frames"], players, minutes) if (timeline or {}).get("frames") else None
    if story:
        read_minutes(story, players)
    return players, story


def read_minutes(story, players):
    """Add what only the minutes tell, and what plates and stolen monsters were worth."""
    found = story.numbers()
    story.extra = {p["number"]: [] for p in players}  # Moments without an exact time.
    for p in players:
        mine = found[p["number"]]
        towers = mine.pop("tower_events")
        p["towers"] = towers if p["towers"] is None else p["towers"]
        p.update(mine)
        if p["xp"] is None:
            p["xp"] = story.at(len(story.frames) - 1, p["number"], "xp")
        if p["plates"]:
            story.extra[p["number"]].append({"kind": "plates", "n": p["plates"], "points": plates_worth(p["plates"])})
        if p["stolen"]:
            points = story.stolen_worth(p["number"], p["stolen"])
            story.extra[p["number"]].append({"kind": "steal", "n": p["stolen"], "points": points})
            for q in players:
                if q["team"] != p["team"] and q["role"] == "Jungle":
                    story.extra[q["number"]].append({"kind": "stolen", "n": p["stolen"], "points": -points / 2})
    for p in players:
        for moment in story.extra[p["number"]]:
            part = "plus" if moment["points"] > 0 else "minus"
            p[part] = round(p[part] + moment["points"], 1)


def read_timeline(timeline, me, rival, minutes_full, items, players):
    """Your lane lead, deaths, finished items, objectives, first kills and last fight, from the minute-by-minute data."""
    result = {"lead": {}, "deaths_at": [], "first_item": None, "items": [], "death_details": [], "farm_at": {}, "objectives": {},
              "early_where": {}, "last_fight": None}
    frames = (timeline or {}).get("frames") or []
    by_number = {p["number"]: p for p in players}
    team = by_number[me]["team"]
    junglers = {p["number"] for p in players if p["team"] != team and p["role"] == "Jungle"}
    for minute in (10, 15):
        if rival and minute <= minutes_full and len(frames) > minute:
            now = frames[minute].get("participantFrames") or {}
            now = {f.get("participantId", int(k)): f for k, f in now.items()}
            mine, other = now.get(me), now.get(rival)
            if mine and other:
                def farm(f):
                    return f.get("minionsKilled", 0) + f.get("jungleMinionsKilled", 0)
                result["lead"][str(minute)] = {"gold": mine.get("totalGold", 0) - other.get("totalGold", 0),
                                               "farm": farm(mine) - farm(other), "xp": mine.get("xp", 0) - other.get("xp", 0)}
    for minute in (10, 20):
        if minute <= minutes_full and len(frames) > minute:
            for number_, f in (frames[minute].get("participantFrames") or {}).items():
                if f.get("participantId", int(number_)) == me:
                    result["farm_at"][str(minute)] = f.get("minionsKilled", 0) + f.get("jungleMinionsKilled", 0)
    # [you were there, your team, the enemy team]
    objectives = {part: [0, 0, 0] for part in (*MONSTERS.values(), "towers")}
    last = [0, 0]
    for frame in frames:
        for event in sorted(frame.get("events") or [], key=lambda e: e.get("timestamp", 0)):
            when, kind = round(event.get("timestamp", 0) / 60000, 1), event.get("type")
            exact, there = event.get("timestamp", 0) / 60000, me in takers(event)
            if kind == "ELITE_MONSTER_KILL" and event.get("monsterType") in MONSTERS:
                row = objectives[MONSTERS[event["monsterType"]]]
                ours = there or event.get("killerTeamId", by_number.get(event.get("killerId"), {}).get("team")) == team
                row[0] += there
                row[1 if ours else 2] += 1
            elif kind == "BUILDING_KILL" and event.get("buildingType") == "TOWER_BUILDING":
                objectives["towers"][0] += there
                objectives["towers"][2 if event.get("teamId") == team else 1] += 1  # The team that lost the tower is told.
            elif kind == "CHAMPION_KILL" and event.get("victimId") == me:
                result["deaths_at"].append(when)
                enemies = takers(event) - {0, None} if event.get("killerId") else set()
                place = event.get("position") or {}
                result["death_details"].append({"minute": when, "enemies": len(enemies), "x": place.get("x"), "y": place.get("y"),
                                                "jungler": bool(enemies & junglers),  # None: a tower or a monster.
                                                "killer": by_number.get(event.get("killerId"), {}).get("champion")})
            elif kind == "CHAMPION_KILL":
                victim = by_number.get(event.get("victimId"))
                if victim and victim["team"] != team:
                    if there and exact < EARLY:
                        result["early_where"][victim["role"]] = result["early_where"].get(victim["role"], 0) + 1
                    if exact >= minutes_full - LAST_FIGHT:
                        last[0] += there
                        last[1] += 1
            elif kind == "ITEM_PURCHASED" and event.get("participantId") == me and event.get("itemId") in KNOWN:
                name = items.get(str(event["itemId"]), {}).get("name")
                if name and not any(i["name"] == name for i in result["items"]):
                    result["items"].append({"name": name, "minute": when, "id": event["itemId"]})
            elif kind == "ITEM_UNDO" and event.get("participantId") == me and result["items"] \
                    and result["items"][-1]["id"] == event.get("beforeId"):
                result["items"].pop()
    if frames:
        result["objectives"], result["last_fight"] = objectives, last
    result["first_item"] = result["items"][0] if result["items"] else None
    result["back"], result["rival_back"] = first_back(frames, me), first_back(frames, rival)
    if len(frames) > 4:
        early = {f.get("participantId", int(k)): f for k, f in (frames[4].get("participantFrames") or {}).items()}.get(me) or {}
        result["clear"] = early.get("jungleMinionsKilled")
    return result


BACK_FROM = 100  # Seconds. What is bought before belongs to the start of the game.


def first_back(frames, number_):
    """When a player went home for the first time and with how much gold: {"at" (seconds), "gold", "cs", "died"}, or None.

    died: it was after a death, so the player did not choose the moment.
    """
    if not number_:
        return None
    if not any(e.get("type") == "ITEM_PURCHASED" for f in frames for e in f.get("events") or []):
        return back_from_gold(frames, number_)
    begin = died = None
    events = sorted((e for f in frames for e in f.get("events") or []), key=lambda e: e.get("timestamp", 0))
    for event in events:
        at, kind = event.get("timestamp", 0) / 1000, event.get("type")
        if kind == "CHAMPION_KILL" and event.get("victimId") == number_ and begin is None:
            died = at
        if kind == "ITEM_PURCHASED" and event.get("participantId") == number_ and at >= BACK_FROM:
            begin = at
            break
    if begin is None:
        return None
    # The gold in your pocket in the minute before, because the game does not tell what an item cost.
    minute = min(len(frames) - 1, int(begin // 60))
    now = {f.get("participantId", int(k)): f for k, f in (frames[minute].get("participantFrames") or {}).items()}.get(number_) or {}
    return {"at": round(begin), "gold": now.get("currentGold"), "cs": now.get("minionsKilled", 0) + now.get("jungleMinionsKilled", 0),
            "died": died is not None and begin - died < 60}


SPENT = 250  # So much gold has to be gone from one minute to the next, then something was bought.


def back_from_gold(frames, number_):
    """The first way home when the game does not tell what was bought, like the League client: the gold goes down between two minutes."""
    rows = [{f.get("participantId", int(k)): f for k, f in (frame.get("participantFrames") or {}).items()}.get(number_) or {} for frame in frames]
    deaths = [e.get("timestamp", 0) / 60000 for f in frames for e in f.get("events") or []
              if e.get("type") == "CHAMPION_KILL" and e.get("victimId") == number_]
    for minute in range(3, len(rows)):
        old, now = rows[minute - 1], rows[minute]
        if None in (old.get("currentGold"), now.get("currentGold"), old.get("totalGold"), now.get("totalGold")):
            return None
        had = old["currentGold"] + now["totalGold"] - old["totalGold"]
        if had - now["currentGold"] >= SPENT:
            return {"at": minute * 60 - 30, "gold": had, "cs": now.get("minionsKilled", 0) + now.get("jungleMinionsKilled", 0),
                    "died": any(minute - 1.75 <= d <= minute for d in deaths)}
    return None


def read_game(game, timeline, my_number, champions, items, source="client"):
    """Turn one game into a small, reviewed one. The source is "client" or "riot"."""
    minutes = max(1, game["gameDuration"] / 60)
    aram = game.get("queueId") == ARAM
    players, story = read_people(game, {int(c["number"]): key for key, c in champions.items()}, None if aram else timeline)
    me = next(p for p in players if p["number"] == my_number)
    rival = None if aram else next((p for p in players if p["team"] != me["team"] and p["role"] == me["role"]), None)
    result = {
        "id": game["gameId"], "when": game.get("gameCreation", 0), "minutes": round(minutes, 1),
        "seconds": int(game["gameDuration"]),
        "mode": QUEUES.get(game.get("queueId"), "Other"), "aram": aram, "win": me["win"],
        "champion": me["champion"], "role": None if aram else me["role"], "side": "blue" if me["team"] == 100 else "red",
        "players": len(players), "me": players.index(me), "people": [[p[part] for part in PEOPLE] for p in players],
        **{k: me[k] for k in ("kills", "deaths", "assists", "farm", "vision", "damage", "damage_share", "gold_min", "fights",
                              "control", "help", "front", "cleared", "stolen")},
        "final": me["final"], "control_wards": me["wards"], "farm_min": me["farm"] / minutes, "vision_min": me["vision"] / minutes,
        "xp_min": me["xp"] / minutes if me["xp"] else None,
        "rival": {k: rival[k] for k in ("champion", "farm", "vision", "damage", "deaths")} if rival else None,
        **read_timeline(timeline, my_number, rival["number"] if rival else None, minutes, items, players),
        "moments": story.moments_of(my_number) if story else [], "chances": story.chances_of(me["team"]) if story else [],
        "detail": DETAIL, "source": source,
    }
    rescore(result)
    return result


def mark_steals(game):
    """Say which big monster was stolen. Only the running match told that: game["steals"] has the seconds."""
    moments = game.get("moments") or []
    for at in game.get("steals") or ():
        mine = next((m for m in moments if m["kind"] == "monster" and m["last"] and abs(m["at"] - at) <= 5 and not m.get("stolen")), None)
        more = next((m for m in moments if m["kind"] == "steal"), None)
        lost = next((m for m in moments if m["kind"] == "stolen" and not m.get("exact")), None)
        if mine and more:  # The extra points move to the monster itself.
            part = more["points"] / more["n"]
            mine["stolen"], mine["points"] = True, round(mine["points"] + part, 1)
            more["n"], more["points"] = more["n"] - 1, round(more["points"] - part, 1)
            if not more["n"]:
                moments.remove(more)
        elif not mine and lost and lost["n"] == 1:
            lost["at"], lost["exact"] = at, True
    moments.sort(key=lambda m: m["at"])


def read_kept(games, champions, items):
    """Read games again that Riot told before, after the app learned to look at more. Returns the new versions."""
    found = []
    for old in games:
        kept = old.get("detail") != DETAIL and kept_games.load(old["id"])
        if kept:
            match, timeline, number_ = kept
            try:
                game, frames, _ = from_riot(match, timeline)
                found.append(read_game(game, frames, number_, champions, items, "riot"))
            except (KeyError, TypeError, StopIteration, ValueError, IndexError):
                kept_games.forget_one(old["id"])  # The old version stays until Riot tells the game again.
    return found


def rescore(game):
    """Work out the AI score again, for example when there are new players to compare you with."""
    for part in ("kill_work", "before"):  # Older games from the League client have 0 for everybody, because it does not tell them.
        place = PEOPLE.index(part)
        rows = [row for row in game.get("people") or [] if len(row) > place]
        if rows and not any(row[place] for row in rows):
            for row in rows:
                row[place] = None
    ai_score.rescore(game, PEOPLE)
    if game.get("people") and game.get("deaths_at") and game["deaths_at"][0] < LANES_BEGIN:
        game["invade"] = game["deaths_at"][0]


def my_row(game):
    """What is saved about you in this game."""
    return dict(zip(PEOPLE, game["people"][game["me"]])) if game.get("people") else game


def my_numbers(game):
    """Your own numbers of one game, in the way ai_score.py compares them."""
    return ai_score.measures(my_row(game), max(1, (game.get("seconds") or game["minutes"] * 60) / 60))


def lane_deaths(game):
    """When you died, without a fight before the minions arrived. That says nothing about how you play your lane."""
    return [d for d in game["deaths_at"] if d >= LANES_BEGIN]


def clock(minute):
    whole = int(minute)
    return f"{whole}:{int((minute - whole) * 60):02d}"


def length_text(game):
    """The exact length, like 31:54. Games saved before the app kept the seconds show whole minutes."""
    seconds = game.get("seconds")
    return f"{seconds // 60}:{seconds % 60:02d}" if seconds else f"{game['minutes']:.0f} min"


def day(game):
    try:
        return datetime.fromtimestamp(game["when"] / 1000).strftime("%d.%m. %H:%M")
    except (OSError, ValueError, OverflowError):
        return "-"


# ---------- LP ----------

def ladder(tier, division, points):
    """All LP from Iron IV up as one number, so promotions and demotions can be compared too. None without a rank."""
    if tier in TIERS and division in DIVISIONS:
        return 400 * TIERS.index(tier) + 100 * DIVISIONS.index(division) + (points or 0)
    return 400 * len(TIERS) + (points or 0) if tier in TOP_TIERS else None


def rank_name(tier, division, points):
    return f"{tier.capitalize()}{f' {division}' if tier in TIERS else ''}, {points or 0} LP"


def lp_text(game):
    """What the match history shows in the LP column."""
    if game["mode"] not in RANKED:
        return "-"
    lp = game.get("lp")
    return f"{signed(lp['change'])} LP\n{lp['rank']}" if lp else "not known"


def signed(number):
    return f"{'+' if number > 0 else MINUS if number < 0 else ''}{abs(number)}"


def load_ranks():
    """{mode: [{"from", "points", "wins", "losses", "rank"}, ...]}: every rank the app saw, and since when."""
    try:
        saved = json.loads(RANK_FILE.read_text(encoding="utf-8"))
        return {mode: [r for r in saved.get(mode) or [] if RANK_PARTS <= set(r)] for mode in RANKED}
    except (OSError, ValueError, AttributeError, TypeError):
        return {mode: [] for mode in RANKED}


def my_tier():
    """Your rank without division, for example "GOLD". None when the app never saw it."""
    row = next((row for row in load_ranks().values() if row), None)
    return row[-1]["rank"].split(",")[0].split(" ")[0].upper() if row else None


def my_rank():
    """Your rank as the app saw it last: (mode, "Gold I", LP). None when it never saw one."""
    for mode, row in load_ranks().items():
        if row:
            name, points = row[-1]["rank"].rsplit(", ", 1)
            return mode, name, int(points.split()[0])
    return None


def rank_text():
    """Your rank, as the app saw it last."""
    return "  ".join(f"{mode}: {row[-1]['rank']}." for mode, row in load_ranks().items() if row)


def update_lp(games, get, now=None):
    """Find out how much LP your new ranked games gave. Returns how many games were filled in.

    LP is your rank after the game minus your rank before it. A game gets it only when it was the only ranked game between
    two ranks the app saw, and your wins and losses changed by exactly this game.
    """
    try:
        queues = (get(RANK_PATH) or {}).get("queueMap") or {}
    except (OSError, ValueError, AttributeError):
        return 0  # Tried again in a minute.
    now, ranks, filled, changed = now or int(time.time() * 1000), load_ranks(), 0, False
    for mode, queue in RANKED.items():
        # Write down your rank whenever it is different from the last time.
        q, row = queues.get(queue) or {}, ranks[mode]
        points = ladder(q.get("tier"), q.get("division"), q.get("leaguePoints"))
        if points is not None:
            seen = {"points": points, "wins": q.get("wins") or 0, "losses": q.get("losses") or 0,
                    "rank": rank_name(q["tier"], q["division"], q["leaguePoints"])}
            if not row or any(row[-1][part] != value for part, value in seen.items()):
                row.append({"from": now, **seen})
                del row[:-500]
                changed = True

        # Each game belongs to the first rank that was seen after its end.
        places = {}
        for game in (g for g in games if g["mode"] == mode):
            end = game["when"] + (game.get("seconds") or game["minutes"] * 60) * 1000
            place = next((n for n, seen in enumerate(row) if seen["from"] >= end), 0)
            places.setdefault(place, []).append(game)
        for place, some in places.items():
            if not place or len(some) > 1 or some[0].get("lp"):
                continue  # No rank from before or after it, or several games: nobody can say which one gave how much.
            game, before, after = some[0], row[place - 1], row[place]
            change = after["points"] - before["points"]
            won, lost = after["wins"] - before["wins"], after["losses"] - before["losses"]
            fits = won == game["win"] and (lost == (not game["win"]) or not after["losses"])  # In case losses are not told.
            if fits and (change > 0) == game["win"]:
                game["lp"] = {"change": change, "before": before["rank"], "rank": after["rank"]}
                filled += 1
    try:
        if changed:
            write_file(RANK_FILE, json.dumps(ranks))
        if filled:
            save_games(games)
    except OSError:
        pass  # The numbers are shown now and saved next time.
    return filled


# ---------- Saving and updating ----------

def load_games():
    try:
        saved = json.loads(SAVE_FILE.read_text(encoding="utf-8"))
        return saved["games"] if saved.get("format") == SAVE_FORMAT else []
    except (OSError, ValueError, KeyError, AttributeError):
        return []


def write_file(path, text):
    """Write the whole file or nothing, so a crash in the middle cannot destroy what was saved."""
    new = path.with_name(path.name + ".new")
    new.write_text(text, encoding="utf-8")
    os.replace(new, path)


def save_games(games):
    write_file(SAVE_FILE, json.dumps({"format": SAVE_FORMAT, "games": games}))


def merge(games, found):
    """Add games that were read from Riot. They replace the same games from the client and keep their LP."""
    known = {g["id"]: g for g in games}
    for game in found:
        for part in ("lp", "steals"):  # What only this PC knows.
            if known.get(game["id"], {}).get(part):
                game[part] = known[game["id"]][part]
        mark_steals(game)
        known[game["id"]] = game
    return sorted(known.values(), key=lambda g: -g["when"])[:KEEP_GAMES]


def update_games(games, get, champions, items):
    """Add new finished games. "get" asks the League client for a path. Returns (games, number of new games, problem)."""
    listed = ((get(LIST_PATH) or {}).get("games") or {}).get("games") or []
    # What came from Riot has more than the client can tell, so only Riot's version replaces it.
    known, fresh, problem = {g["id"] for g in games if g.get("detail") == DETAIL or g.get("source") == "riot"}, [], None
    saved_lp = {g["id"]: g["lp"] for g in games if g.get("lp")}
    for short in listed:
        if short.get("gameId") in known or short.get("queueId") not in QUEUES or short.get("gameDuration", 0) < 300:
            continue  # Already saved, another mode, or a remake.
        full = None
        try:
            own = short["participants"][0]
            full = get(GAME_PATH.format(short["gameId"]))
            if len(full.get("participants") or []) < 10:
                continue
            number = next(p["participantId"] for p in full["participants"]
                          if p["teamId"] == own["teamId"] and p["championId"] == own["championId"])
            try:
                timeline = get(TIMELINE_PATH.format(short["gameId"]))
            except OSError:
                timeline = None  # The review still works, without the lane part.
            game = read_game(full, timeline, number, champions, items)
            if game["id"] in saved_lp:
                game["lp"] = saved_lp[game["id"]]
            fresh.append(game)
        except (KeyError, TypeError, StopIteration, ValueError, AttributeError) as error:
            problem = f"{type(error).__name__}: {error}"
            save_problem(problem, full or short)
        except OSError as error:
            problem = f"{type(error).__name__}: {error}"
    if fresh:
        new_ids = {g["id"] for g in fresh}
        games = sorted([g for g in games if g["id"] not in new_ids] + fresh, key=lambda g: -g["when"])[:KEEP_GAMES]
        save_games(games)
    return games, len(fresh), problem


def save_problem(problem, data):
    """Keep one unreadable game so it can be fixed. Player names are removed first."""
    clean = {k: v for k, v in data.items() if k != "participantIdentities"}
    try:
        PROBLEM_FILE.write_text(json.dumps({"problem": problem, "game": clean}), encoding="utf-8")
    except OSError:
        pass
