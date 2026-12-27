"""Made-up data, to try the app without playing: a running match and finished games."""

import ai_score
import match_history


def make_sample():
    runes = {"Jinx": "Lethal Tempo", "Garen": "Conqueror", "Vi": "Conqueror", "Ahri": "Electrocute",
             "Lulu": "Summon Aery", "Dr. Mundo": "Grasp of the Undying", "Warwick": "Lethal Tempo",
             "Syndra": "Electrocute", "Caitlyn": "Fleet Footwork", "Soraka": "Summon Aery"}

    def player(name, champ, team, role, level, kda, cs, items):
        key = "".join(c for c in champ if c.isalpha())
        return {
            "riotId": name, "championName": champ, "rawChampionName": f"game_character_displayname_{key}",
            "team": team, "position": role, "level": level,
            "runes": {"keystone": {"displayName": runes[champ]}},
            "scores": {"kills": kda[0], "deaths": kda[1], "assists": kda[2], "creepScore": cs},
            "items": [{"itemID": i, "displayName": n, "count": 1, "slot": s}
                      for s, (i, n) in enumerate(items)],
        }

    boots, mercs = (3047, "Plated Steelcaps"), (3111, "Mercury's Treads")
    return {
        "activePlayer": {"riotId": "You#TEST", "currentGold": 1450.0},
        "gameData": {"gameTime": 1325.0, "mapNumber": 11},
        "events": {"Events": [
            {"EventName": "DragonKill", "DragonType": "Earth", "KillerName": "Enemy2"},
            {"EventName": "DragonKill", "DragonType": "Fire", "KillerName": "Ally2"},
            {"EventName": "DragonKill", "DragonType": "Earth", "KillerName": "Enemy2"}]},
        "allPlayers": [
            player("You#TEST", "Jinx", "ORDER", "BOTTOM", 12, (5, 3, 4), 168,
                   [(3006, "Berserker's Greaves"), (3031, "Infinity Edge")]),
            player("Ally1#TEST", "Garen", "ORDER", "TOP", 13, (2, 2, 3), 151, [boots, (3071, "Black Cleaver")]),
            player("Ally2#TEST", "Vi", "ORDER", "JUNGLE", 12, (4, 4, 6), 120, [boots, (3078, "Trinity Force")]),
            player("Ally3#TEST", "Ahri", "ORDER", "MIDDLE", 13, (3, 5, 5), 160,
                   [(3020, "Sorcerer's Shoes"), (3157, "Zhonya's Hourglass")]),
            player("Ally4#TEST", "Lulu", "ORDER", "UTILITY", 10, (0, 4, 11), 22, [(3158, "Ionian Boots of Lucidity")]),
            player("Enemy1#TEST", "Dr. Mundo", "CHAOS", "TOP", 14, (3, 1, 4), 182,
                   [mercs, (3065, "Spirit Visage"), (3075, "Thornmail")]),
            player("Enemy2#TEST", "Warwick", "CHAOS", "JUNGLE", 12, (4, 3, 5), 118,
                   [boots, (3153, "Blade of The Ruined King")]),
            player("Enemy3#TEST", "Syndra", "CHAOS", "MIDDLE", 13, (7, 2, 3), 175,
                   [(3020, "Sorcerer's Shoes"), (3089, "Rabadon's Deathcap")]),
            player("Enemy4#TEST", "Caitlyn", "CHAOS", "BOTTOM", 12, (3, 4, 4), 171,
                   [(3006, "Berserker's Greaves"), (3031, "Infinity Edge")]),
            player("Enemy5#TEST", "Soraka", "CHAOS", "UTILITY", 10, (1, 4, 13), 19,
                   [(3158, "Ionian Boots of Lucidity")]),
        ],
    }


PLACES = ((6500, 6300), (5900, 6100), (8600, 8300), (9700, 4800), (6300, 5700), (5100, 9900), (11100, 7500))
OTHERS = {100: {"Top": "garen", "Jungle": "vi", "Bot": "jinx", "Support": "lulu"},
          200: {"Top": "drmundo", "Jungle": "warwick", "Bot": "caitlyn", "Support": "soraka"}}


def average_players(win, rival, minutes):
    """The other nine players of a made-up game. They play like the average of their role, winners a little better."""
    players = []
    for team, some in OTHERS.items():
        for role, champion in {**some, **({"Mid": rival} if team == 200 else {})}.items():
            usual, luck = ai_score.own_group(role, ai_score.type_of(champion)).means, 1.15 if (team == 100) == win else .85
            count = round(usual["takedowns"] * luck * minutes / 10)
            minus = round(-usual["deaths"] / luck * minutes / 10 * 4.6, 1)
            players.append({
                **{part: usual.get(part) for part in ("dead_time", "fight_there", "fight_first", "farm10", "before", "kill_work", "late_part",
                                                      "late_deaths", "early_deaths", "steals", "lost_steals", "level_lead", "cs_lead", "cs_end",
                                                      "late_gold", "solo", "first_blood", "lanes")},
                **{part: round(usual[part] * minutes / 10) for part in ("shutdown", "special", "given", "caught", "costly", "camps", "crabs", "plates",
                                                                       "inhibitors", "placed", "stops", "setups", "saves", "dodged", "monster_damage")},
                "damage": round(usual["dpm"] * luck * minutes), "taken": round(usual["soak"] * usual["deaths_game"]), "vision_lead": 0,
                "fight_result": 1.1 if luck > 1 else -1.1, "plus": round(usual["impact"] - minus + (12 if luck > 1 else -10), 1), "minus": minus,
                "team": team, "role": role, "champion": champion, "kills": count // 3, "assists": count - count // 3,
                "deaths": round(usual["deaths"] / luck * minutes / 10), "farm": round(usual["farm"] * minutes),
                "vision": round(usual["vision"] * minutes), "damage_share": usual["damage"], "gold_min": usual["gold"] * luck,
                "fights": usual["fights"], "xp": round(usual["xp"] * minutes), "front": usual["front"],
                "control": round(usual["control"] * minutes), "help": round(usual["help"] * minutes), "wards": 1, "cleared": 3,
                "towers": 3 if luck > 1 else 1, "tower_damage": round(usual["tower_damage"] * minutes), "dragons": 1, "heralds": 0,
                "grubs": 0, "barons": 0, "epics": 6, "early": round(usual["early"]), "lead": 0, "xp_lead": 0})
    return players


def made_up_moments(win, kda, rival, lead, deaths, there, minutes):
    """Kills, deaths, big monsters and towers for a made-up game, and how the chance to win went up and down."""
    found = [{"at": round(at * 60), "points": -4.4 - .8 * n % 3, "kind": "death", "who": (rival, "warwick", "caitlyn")[n % 3], "n": 1 + n % 3,
              "gold": 150 if n == 2 else 0, "cost": ["dragons"] if n == 1 else [], "rival": n % 3 == 0, "fight": n % 2 == 1} for n, at in enumerate(deaths)]
    for n in range(kda[0] + kda[2]):
        kill, at = n % 3 != 1 and n < 1.5 * kda[0], 3.2 + (minutes - 6) * (n + .5) / (kda[0] + kda[2])
        found.append({"at": round(at * 60), "points": round((4.1 if n % 4 == 0 else 2.6) if kill else 1.2 + .3 * (n % 3), 1), "kind": "kill" if kill else "assist",
                      "who": (rival, "caitlyn", "warwick", "drmundo", "soraka")[n % 5], "n": 1 if kill and n % 4 == 0 else 2 + n % 2,
                      "share": 100 if kill and n % 4 == 0 else 64 if kill else 27, "gold": 300 if kill and n == 6 else 0, "rival": kill and n % 5 == 0 and n % 4 == 0})
    for n in range(there[0]):
        found.append({"at": 60 * (7 + 6 * n), "points": 1.3, "kind": "monster", "what": "dragons", "which": ("FIRE_DRAGON", "WATER_DRAGON", "EARTH_DRAGON")[n % 3],
                      "soul": False, "n": 4, "last": False})
    if there[2]:
        found.append({"at": round(60 * (minutes - 4)), "points": 3.4, "kind": "monster", "what": "barons", "which": None, "soul": False, "n": 5, "last": False})
    for n in range(there[3]):
        found.append({"at": 60 * (14 + 3 * n), "points": 1.6, "kind": "building", "what": ("outer", "outer", "inner", "base")[n % 4],
                      "lane": ("MID_LANE", "BOT_LANE", "TOP_LANE")[n % 3], "first": n == 0, "n": 2 + n % 2})
    found.append({"at": 900, "kind": "farm", "part": 0, "cs": lead[1], "points": round(.17 * lead[1], 1)})
    chances, now = [50], 50.0
    for minute in range(1, int(minutes) + 2):
        now += sum(m["points"] for m in found if minute - 1 <= m["at"] / 60 < minute) * .55 + (2.1 if win else -1.6)
        now = min(95.0, max(6.0, now))
        chances.append(round(now))
    return sorted(found, key=lambda m: m["at"]), chances


def sample_history():
    """Made-up finished games, to see how the match history looks."""
    def game(number, champion, win, kda, farm, vision, share, fights, rival, lead, deaths, first, wards, there, lp=None):
        seconds = 1742 + number
        minutes = seconds / 60
        moments, chances = made_up_moments(win, kda, rival, lead, deaths, there, minutes)
        me = {"team": 100, "role": "Mid", "champion": champion, "kills": kda[0], "deaths": kda[1], "assists": kda[2], "farm": farm,
              "vision": vision, "damage_share": share, "gold_min": 400 + lead[0] / 20, "fights": fights, "xp": 14000 + 2 * lead[0],
              "damage": 24000, "front": .17, "control": 21, "help": 0, "wards": wards, "cleared": wards + 1, "towers": there[3],
              "tower_damage": 1300 * there[3], "dragons": there[0], "heralds": there[1], "grubs": 0, "barons": there[2],
              "epics": 6, "early": there[4], "lead": lead[0], "xp_lead": lead[0] // 2,
              "plus": round(sum(m["points"] for m in moments if m["points"] > 0), 1), "minus": round(sum(m["points"] for m in moments if m["points"] < 0), 1),
              "kill_work": round(share * fights * 2, 2), "shutdown": 300 if kda[0] > 6 else 0, "special": kda[0] // 5, "dead_time": round(.022 * kda[1], 3),
              "given": 320 * kda[1], "caught": (kda[1] + 1) // 2, "costly": kda[1] // 4, "taken": 26000, "fight_there": min(1, fights + .2),
              "fight_result": 1.4 if win else -.8, "fight_first": .1 if kda[1] < 6 else .4, "farm10": 70 + lead[1] // 2, "camps": 4, "cs_lead": lead[1],
              "cs_end": 2 * lead[1], "level_lead": round(lead[0] / 1500, 1), "solo": sum(m["kind"] == "kill" and m["rival"] for m in moments)
              - sum(m["kind"] == "death" and m["rival"] and m["n"] == 1 for m in moments), "early_deaths": sum(d < 14 for d in deaths), "first_blood": int(kda[0] > 6),
              "late_gold": 2 * lead[0] // 3, "late_part": fights, "late_deaths": round(sum(d >= 15 for d in deaths) / (minutes - 15) * 10, 2), "steals": 0,
              "lost_steals": 0, "monster_damage": 4000 * there[0], "crabs": 0, "plates": there[3], "inhibitors": int(win), "placed": 6 + 2 * wards,
              "vision_lead": vision - 20, "before": .25 * min(4, wards + 1), "stops": 14, "setups": 4, "saves": 0, "dodged": 48}
        players = [me, *average_players(win, rival, minutes)]
        found = {"id": number, "when": 1798200000000 - number * 5400000, "minutes": round(minutes, 1), "seconds": seconds,
                 "mode": "Ranked Solo", "lp": lp and dict(zip(("change", "before", "rank"), lp)), "aram": False, "win": win,
                 "champion": champion, "role": "Mid", "players": 10, "me": 0, "side": "blue",
                 "people": [[p.get(part) for part in match_history.PEOPLE] for p in players],
                 **{part: me[part] for part in ("kills", "deaths", "assists", "farm", "vision", "damage", "damage_share", "gold_min",
                                                "fights", "front", "control", "help", "cleared")},
                 "farm_min": farm / minutes, "vision_min": vision / minutes, "xp_min": me["xp"] / minutes, "control_wards": wards,
                 "stolen": 0, "rival": {"champion": rival, "farm": 190, "vision": 20, "damage": 20000, "deaths": 4},
                 "lead": {"15": {"gold": lead[0], "farm": lead[1], "xp": lead[0] // 2}}, "deaths_at": deaths,
                 "objectives": {"dragons": [there[0], 3, 1], "heralds": [there[1], 1, 0], "grubs": [0, 0, 3],
                                "barons": [there[2], 1, 0], "towers": [there[3], 7 if win else 3, 3 if win else 8]},
                 "early_where": {"Mid": there[4]}, "last_fight": [2, 4], "moments": moments, "chances": chances,
                 "death_details": [{"minute": minute, "enemies": 1 + n % 3, "jungler": n % 2 == 1, "killer": (rival, "vi", "jinx")[n % 3],
                                    "x": PLACES[(n + number) % len(PLACES)][0] + 90 * number,
                                    "y": PLACES[(n + number) % len(PLACES)][1] - 70 * number} for n, minute in enumerate(deaths)],
                 "first_item": {"name": first[0], "minute": first[1]}}
        match_history.rescore(found)
        return found
    return [
        game(1, "syndra", True, (11, 2, 7), 224, 25, .33, .67, "zed", (1240, 21), [17.4, 24.1], ("Luden's Echo", 11.2), 3,
             (3, 1, 1, 4, 5), (21, "Gold II, 27 LP", "Gold II, 48 LP")),
        game(2, "veigar", False, (3, 8, 4), 151, 11, .17, .35, "leblanc", (-1130, -24),
             [4.3, 7.8, 12.5, 16.0, 19.2, 22.7, 25.1, 28.3], ("Luden's Echo", 16.6), 0, (0, 0, 0, 1, 1),
             (-18, "Gold II, 45 LP", "Gold II, 27 LP")),
        game(3, "malzahar", True, (2, 5, 6), 176, 14, .18, .29, "ahri", (-310, -8), [8.9, 14.2, 18.8, 21.3, 26.0],
             ("Blackfire Torch", 13.4), 1, (1, 0, 1, 2, 2)),
    ]
