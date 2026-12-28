"""Who you play against: the rank of every enemy, how the last games went, and what each one is good and bad at.

It asks the open League client on this PC, once when a match begins. The client only shows what every player can look up in a
profile. Who hides the name in the game (streamer mode) is left out. Names are only used for the question: they are never shown,
never saved, and gone when the match is over. What it says about somebody is a guess from the last games, not a fact.
"""

import http.client
import threading
import urllib.parse

import ai_score
import champ_select
import match_history

LOOK_GAMES = 20
ENOUGH = 5  # So many games in the same role, then the app says what somebody is good or bad at.
GOOD, BAD = .66, .34
NEW_LEVEL, CLIMB = 90, 4  # Below this level an account is young. A climb is so many divisions above the end of the last season.
WORDS = {  # What a number says about an enemy: good, bad.
    "farm": ("farms well, {v:.1f} CS per minute", "farms little, {v:.1f} CS per minute"),
    "deaths": ("hard to kill, {d:.1f} deaths per game", "dies often, {d:.1f} times per game"),
    "takedowns": ("part of many kills, {k:.1f} per game", "part of few kills, {k:.1f} per game"),
    "dpm": ("does a lot of damage", "does little damage"),
    "vision": ("wards a lot", "hardly wards"),
    "tower_damage": ("takes towers fast", None),
}
ONLY = {"farm": ("Top", "Jungle", "Mid", "Bot"), "vision": ("Jungle", "Support"), "dpm": ("Top", "Mid", "Bot"), "tower_damage": ("Top", "Mid", "Bot")}


def visible(player):
    """(name, tag) of a player who shows them, otherwise None. Who hides the name has the champion there instead."""
    name, sign, tag = (player.get("riotId") or "").partition("#")
    hidden = not (name.strip() and sign and tag.strip()) or name == player.get("championName")
    return None if hidden else (name, tag)


# ---------- Working out what it means ----------

def rank_info(answer):
    """The rank in Ranked Solo from the client's answer: {"rank", "points", "wins", "losses", "before"}."""
    queues = (answer or {}).get("queueMap") or {}
    solo = queues.get("RANKED_SOLO_5x5") or {}
    tier, division = (solo.get("tier") or "").upper(), solo.get("division")
    points = match_history.ladder(tier, division, solo.get("leaguePoints"))
    last = (solo.get("previousSeasonEndTier") or "").upper()
    return {"rank": None if points is None else match_history.rank_name(tier, division, 0).split(",")[0], "points": points,
            "wins": solo.get("wins") or 0, "losses": solo.get("losses") or 0,
            "before": match_history.ladder(last, solo.get("previousSeasonEndDivision") or "IV", 0)}


def role_in(participant):
    line, spells = participant.get("timeline") or {}, (participant.get("spell1Id"), participant.get("spell2Id"))
    if 11 in spells:
        return "Jungle"
    lane, job = (line.get("lane") or "").upper(), (line.get("role") or "").upper()
    if lane in ("BOTTOM", "BOT"):
        return "Support" if "SUPPORT" in job else "Bot"
    return {"TOP": "Top", "MIDDLE": "Mid", "MID": "Mid"}.get(lane)


def read_games(answer, by_number):
    """The last games on Summoner's Rift: [{"champion", "role", "win", "numbers"}, ...]."""
    found = []
    for game in ((answer or {}).get("games") or {}).get("games") or []:
        people = game.get("participants") or []
        minutes = (game.get("gameDuration") or 0) / 60
        if game.get("queueId") not in match_history.QUEUES or game.get("queueId") == match_history.ARAM or minutes < 10 or len(people) != 1:
            continue
        p, s = people[0], people[0].get("stats") or {}
        found.append({"champion": by_number.get(str(p.get("championId"))), "role": role_in(p), "win": bool(s.get("win")), "numbers": {
            "farm": (s.get("totalMinionsKilled", 0) + s.get("neutralMinionsKilled", 0)) / minutes, "deaths": s.get("deaths", 0) / minutes * 10,
            "takedowns": (s.get("kills", 0) + s.get("assists", 0)) / minutes * 10, "dpm": s.get("totalDamageDealtToChampions", 0) / minutes,
            "vision": s.get("visionScore", 0) / minutes, "tower_damage": s.get("damageDealtToTurrets", 0) / minutes},
            "deaths": s.get("deaths", 0), "takedowns": s.get("kills", 0) + s.get("assists", 0)})
    return found


def judge(champion, role, rank, level, games):
    """Everything the page shows about one enemy."""
    won = sum(g["win"] for g in games)
    same = [g for g in games if g["champion"] == champion]
    good, bad = habits(role, [g for g in games if g["role"] == role])
    played, wins = rank["wins"] + rank["losses"], rank["wins"]
    # The client often hides the losses of others. Then only the last games say how much somebody wins.
    share = wins / played if rank["losses"] and played else won / len(games) if games else None
    row = 0
    for g in games:
        if g["win"] != games[0]["win"]:
            break
        row += 1
    tag = None
    climbed = (rank["points"] - rank["before"]) / 100 if None not in (rank["points"], rank["before"]) else 0
    strong = share is not None and share >= .6 and (played >= 15 if rank["losses"] else len(games) >= 12)
    if level and level < NEW_LEVEL and strong and rank["points"] is not None:
        tag = "Maybe a smurf", f"Only level {level}, but {rank['rank']} and {share:.0%} won."
    elif climbed >= CLIMB:
        tag = "Fast climber", f"{int(climbed)} divisions higher than at the end of last season."
    elif strong and share >= .62:
        tag = "Fast climber", f"Won {share:.0%} of {'the season' if rank['losses'] else f'the last {len(games)} games'}."
    elif games and not games[0]["win"] and row >= 4:
        tag = "Losing streak", f"Lost the last {row} games."
    elif games and games[0]["win"] and row >= 4:
        tag = "Winning streak", f"Won the last {row} games."
    if len(games) >= 10 and not same:
        bad.insert(0, f"not one of the last {len(games)} games on this champion")
    elif len(same) >= 5:
        good.insert(0, f"knows this champion, {sum(g['win'] for g in same)} of {len(same)} won")
    return {"rank": rank["rank"], "wins": wins, "losses": rank["losses"], "level": level, "games": len(games), "won": won, "tag": tag,
            "good": good[:2], "bad": bad[:2]}


def habits(role, games):
    """What somebody is good and bad at in this role, next to real players in the same role: ([text, ...], [text, ...])."""
    if not role or len(games) < ENOUGH:
        return [], []
    found = []
    kinds = [ai_score.type_of(g["champion"]) for g in games]
    group = ai_score.own_group(role, max(sorted(set(kinds)), key=kinds.count))
    values = {"d": sum(g["deaths"] for g in games) / len(games), "k": sum(g["takedowns"] for g in games) / len(games)}
    for part, words in WORDS.items():
        others = group.numbers.get(part)
        if not others or role not in ONLY.get(part, (role,)):
            continue
        value = sum(g["numbers"][part] for g in games) / len(games)
        share = ai_score.better_than(value, others)
        share = 1 - share if part in ai_score.LESS_IS_BETTER else share
        text = words[0] if share >= GOOD else words[1] if share <= BAD else None
        if text:
            found.append((abs(share - .5), share > .5, text.format(v=value, **values)))
    found.sort(key=lambda f: -f[0])
    return [t for _, up, t in found if up], [t for _, up, t in found if not up]


# ---------- Asking the client ----------

class Scout:
    """found: {champion: what is known}. It fills up in the background after begin()."""

    def __init__(self, login, write_error):
        self.login, self.write_error, self.found, self.match, self.busy = login, write_error, {}, None, False

    def forget(self):
        self.found, self.match = {}, None

    def begin(self, number, players, by_number):
        """Ask about these enemies, once per match. players: Riot's data of the running match, [(player, champion, role), ...]."""
        if number == self.match or self.busy:
            return
        self.match, self.found, self.busy = number, {}, True
        threading.Thread(target=self.work, args=(number, players, by_number), daemon=True).start()

    def work(self, number, players, by_number):
        try:
            login = self.login()
            for player, champion, role in players if login else ():
                name = visible(player)
                if self.match != number:
                    return
                self.found = {**self.found, champion: self.ask(login, name, champion, role, by_number) if name else {"hidden": True}}
        except Exception as error:  # The match page works without it. Only the kind of problem is written down, because the text could have a name in it.
            self.write_error(RuntimeError, RuntimeError(f"Looking up the enemies did not work: {type(error).__name__}"), None)
        finally:
            self.busy = False

    def ask(self, login, name, champion, role, by_number):
        def get(path):
            try:
                return champ_select.client_get(login, path, 8)
            except (OSError, ValueError, http.client.HTTPException):
                return None
        who, quoted = None, [urllib.parse.quote(part, safe="") for part in name]
        for path in (f"/lol-summoner/v1/alias/lookup?gameName={quoted[0]}&tagLine={quoted[1]}", f"/lol-summoner/v1/summoners?name={quoted[0]}%23{quoted[1]}"):
            who = who or (get(path) or {}).get("puuid")
        if not who:
            return {"unknown": True}
        who = urllib.parse.quote(who, safe="")
        person = get(f"/lol-summoner/v2/summoners/puuid/{who}") or {}
        games = read_games(get(f"/lol-match-history/v1/products/lol/{who}/matches?begIndex=0&endIndex={LOOK_GAMES - 1}"), by_number)
        return judge(champion, role, rank_info(get(f"/lol-ranked/v1/ranked-stats/{who}")), person.get("summonerLevel"), games)


SAMPLE = {  # For the sample match.
    "drmundo": {"rank": "Gold I", "wins": 61, "losses": 58, "level": 312, "games": 20, "won": 11, "tag": None,
                "good": ["knows this champion, 7 of 11 won", "hard to kill, 4.1 deaths per game"], "bad": ["does little damage"]},
    "warwick": {"rank": "Platinum IV", "wins": 34, "losses": 19, "level": 58, "games": 20, "won": 14, "tag": (
        "Maybe a smurf", "Only level 58, but Platinum IV and 64% won."), "good": ["part of many kills, 17.2 per game"], "bad": ["hardly wards"]},
    "syndra": {"rank": "Platinum III", "wins": 88, "losses": 61, "level": 187, "games": 20, "won": 13, "tag": (
        "Fast climber", "5 divisions higher than at the end of last season."), "good": ["farms well, 8.1 CS per minute"], "bad": ["dies often, 7.3 times per game"]},
    "caitlyn": {"rank": "Gold II", "wins": 42, "losses": 47, "level": 240, "games": 20, "won": 7, "tag": ("Losing streak", "Lost the last 5 games."),
                "good": [], "bad": ["not one of the last 20 games on this champion", "farms little, 5.9 CS per minute"]},
    "soraka": {"hidden": True},
}
