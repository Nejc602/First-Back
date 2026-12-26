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
from champ_select import CLIENT_ROLES, ROLE_OF, ROLES
from item_logic import KNOWN

SAVE_FILE = Path(__file__).resolve().parent / "match_history.json"
PROBLEM_FILE = Path(__file__).resolve().parent / "match_history_problem.json"
RANK_FILE = Path(__file__).resolve().parent / "rank_history.json"
SAVE_FORMAT = 1
DETAIL = 6  # Games saved with less detail are read again while the client still has them.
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

MONSTERS = {"DRAGON": "dragons", "RIFTHERALD": "heralds", "HORDE": "grubs", "BARON_NASHOR": "barons"}
EARLY = 14  # Kills until this minute belong to the early game.
LEAD = 15  # The lead over your opponent is measured at this minute.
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


# What is saved about each of the ten players, in this order. No names. Older games only have the first eleven.
PEOPLE = ("team", "role", "champion", "kills", "deaths", "assists", "farm", "vision", "damage_share", "gold_min", "fights",
          "xp", "damage", "front", "control", "help", "wards", "cleared", "towers", "tower_damage", "dragons", "heralds",
          "grubs", "barons", "epics", "early", "lead", "xp_lead")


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
    """The numbers of all players of one game. Some are only known with the minute-by-minute data."""
    people = game["participants"]
    minutes = max(1, game["gameDuration"] / 60)
    roles = {p["participantId"]: CLIENT_ROLES.get((p["stats"].get("teamPosition") or "").lower()) for p in people}
    if not all(roles.values()):  # Only Riot's own data has the exact roles. The client's roles have to be worked out.
        for team in (100, 200):
            roles.update(find_roles([p for p in people if p["teamId"] == team], by_number.get))

    def hits(stats):
        """All damage that hit this player, also what armor, magic resist and shields took away."""
        return (stats.get("totalDamageTaken") or 0) + (stats.get("damageSelfMitigated") or 0)

    players = []
    for p in people:
        s, mates = p["stats"], [q["stats"] for q in people if q["teamId"] == p["teamId"]]
        kills = sum(m.get("kills", 0) for m in mates)
        damage, hit = sum(m.get("totalDamageDealtToChampions", 0) for m in mates), sum(map(hits, mates))
        healed, shielded = number(s, "totalHealsOnTeammates"), number(s, "totalDamageShieldedOnTeammates")
        players.append({
            "number": p["participantId"], "team": p["teamId"], "role": roles[p["participantId"]],
            "champion": by_number.get(p["championId"], "?"), "win": bool(s.get("win")),
            "kills": s.get("kills", 0), "deaths": s.get("deaths", 0), "assists": s.get("assists", 0),
            "farm": s.get("totalMinionsKilled", 0) + s.get("neutralMinionsKilled", 0),
            "vision": s.get("visionScore", 0),
            "damage": s.get("totalDamageDealtToChampions", 0),
            "damage_share": round(s.get("totalDamageDealtToChampions", 0) / damage, 4) if damage else 0,
            "gold_min": round(s.get("goldEarned", 0) / minutes, 1),
            "fights": round(min(1, (s.get("kills", 0) + s.get("assists", 0)) / kills), 4) if kills else 0,
            "xp": number(s, "champExperience"), "front": round(hits(s) / hit, 4) if hit else None,
            "control": number(s, "timeCCingOthers"), "help": None if healed is None else healed + (shielded or 0),
            "wards": max(number(s, "visionWardsBoughtInGame") or 0, number(s, "detectorWardsPlaced") or 0),
            "cleared": number(s, "wardsKilled"), "towers": number(s, "turretTakedowns"),
            "tower_damage": number(s, "damageDealtToTurrets"), "stolen": number(s, "objectivesStolen") or 0,
            **dict.fromkeys((*MONSTERS.values(), "epics", "early", "lead", "xp_lead")),
        })
    if (timeline or {}).get("frames"):
        read_events(timeline["frames"], players, minutes)
    return players


def takers(event):
    """Everyone who took part in this kill."""
    return {event.get("killerId"), *(event.get("assistingParticipantIds") or [])}


def read_events(frames, players, minutes):
    """Add what only the minute-by-minute data tells about every player.

    Dragons, heralds, Void Grubs, Barons and towers they helped to take, kills and assists in the first minutes, and the lead in
    gold and XP over their opponent.
    """
    by_number = {p["number"]: p for p in players}
    for p in players:
        p.update(dict.fromkeys((*MONSTERS.values(), "early", "tower_events"), 0))
    epics = 0
    for event in (e for frame in frames for e in frame.get("events") or []):
        kind = event.get("type")
        if kind == "ELITE_MONSTER_KILL" and event.get("monsterType") in MONSTERS:
            part = MONSTERS[event["monsterType"]]
            epics += 1 / 3 if part == "grubs" else 1
        elif kind == "BUILDING_KILL" and event.get("buildingType") == "TOWER_BUILDING":
            part = "tower_events"
        elif kind == "CHAMPION_KILL" and event.get("timestamp", 0) < EARLY * 60000:
            part = "early"
        else:
            continue
        for who in takers(event) & by_number.keys():
            by_number[who][part] += 1

    minute, last = min(LEAD, int(minutes), len(frames) - 1), {}
    for frame, wanted in ((frames[minute], "then"), (frames[-1], "end")):
        for key, now in (frame.get("participantFrames") or {}).items():
            last.setdefault(now.get("participantId", int(key)), {})[wanted] = now
    for p in players:
        towers = p.pop("tower_events")
        p["towers"] = towers if p["towers"] is None else p["towers"]
        p["epics"] = round(epics, 2)
        mine = last.get(p["number"], {})
        if p["xp"] is None:
            p["xp"] = mine.get("end", {}).get("xp")
        rivals = [q for q in players if q["role"] == p["role"] and q["team"] != p["team"]]
        other = last.get(rivals[0]["number"], {}) if len(rivals) == 1 else {}
        if minute >= 10 and mine.get("then") and other.get("then"):
            p["lead"] = mine["then"].get("totalGold", 0) - other["then"].get("totalGold", 0)
            p["xp_lead"] = mine["then"].get("xp", 0) - other["then"].get("xp", 0)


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
    return result


def read_game(game, timeline, my_number, champions, items, source="client"):
    """Turn one game into a small, reviewed one. The source is "client" or "riot"."""
    minutes = max(1, game["gameDuration"] / 60)
    aram = game.get("queueId") == ARAM
    players = read_people(game, {int(c["number"]): key for key, c in champions.items()}, None if aram else timeline)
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
        "control_wards": me["wards"], "farm_min": me["farm"] / minutes, "vision_min": me["vision"] / minutes,
        "xp_min": me["xp"] / minutes if me["xp"] else None,
        "rival": {k: rival[k] for k in ("champion", "farm", "vision", "damage", "deaths")} if rival else None,
        **read_timeline(timeline, my_number, rival["number"] if rival else None, minutes, items, players),
        "detail": DETAIL, "source": source,
    }
    rescore(result)
    return result


def rescore(game):
    """Work out the AI score again, for example when there are new players to compare you with."""
    ai_score.rescore(game, PEOPLE)


def my_numbers(game):
    """Your own numbers of one game, in the way ai_score.py compares them."""
    me = dict(zip(PEOPLE, game["people"][game["me"]])) if game.get("people") else game
    return ai_score.measures(me, max(1, (game.get("seconds") or game["minutes"] * 60) / 60))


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
        if known.get(game["id"], {}).get("lp"):
            game["lp"] = known[game["id"]]["lp"]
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
