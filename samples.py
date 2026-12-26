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
            players.append({
                "team": team, "role": role, "champion": champion, "kills": count // 3, "assists": count - count // 3,
                "deaths": round(usual["deaths"] / luck * minutes / 10), "farm": round(usual["farm"] * minutes),
                "vision": round(usual["vision"] * minutes), "damage_share": usual["damage"], "gold_min": usual["gold"] * luck,
                "fights": usual["fights"], "xp": round(usual["xp"] * minutes), "front": usual["front"],
                "control": round(usual["control"] * minutes), "help": round(usual["help"] * minutes), "wards": 1, "cleared": 3,
                "towers": 3 if luck > 1 else 1, "tower_damage": round(usual["tower_damage"] * minutes), "dragons": 1, "heralds": 0,
                "grubs": 0, "barons": 0, "epics": 6, "early": round(usual["early"]), "lead": 0, "xp_lead": 0})
    return players


def sample_history():
    """Made-up finished games, to see how the match history looks."""
    def game(number, champion, win, kda, farm, vision, share, fights, rival, lead, deaths, first, wards, there, lp=None):
        seconds = 1742 + number
        minutes = seconds / 60
        me = {"team": 100, "role": "Mid", "champion": champion, "kills": kda[0], "deaths": kda[1], "assists": kda[2], "farm": farm,
              "vision": vision, "damage_share": share, "gold_min": 400 + lead[0] / 20, "fights": fights, "xp": 14000 + 2 * lead[0],
              "damage": 24000, "front": .17, "control": 21, "help": 0, "wards": wards, "cleared": wards + 1, "towers": there[3],
              "tower_damage": 1300 * there[3], "dragons": there[0], "heralds": there[1], "grubs": 0, "barons": there[2],
              "epics": 6, "early": there[4], "lead": lead[0], "xp_lead": lead[0] // 2}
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
                 "early_where": {"Mid": there[4]}, "last_fight": [2, 4],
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
