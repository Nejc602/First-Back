"""How to improve, part by part, the way a game is played: lane, first back, waves, vision, objectives and fights.

Every role has its own parts: a jungler has the first clear and ganks, a support roams, a bot laner staying alive. For each part
this file works out how you do next to real players, whether that got better, the exact moments in your last games that cost you
the most, and what to do in the next game.
"""

import ai_score
import champion_tips
import match_coach
from game_story import EARLY, LANES_BEGIN
from match_history import clock, my_numbers

GAMES = 20  # The newest games in your role that count.
NEWER = 10  # So many of them are compared with the ones before, to see whether a part gets better.
NEWER_LEAST = 4
GOOD, BAD = 57, 43  # Points from 0 to 100: how many of 100 real players do worse on average.
TREND = 5
MOMENTS, PER_GAME = 4, 2
STRONG = 58
SAME_CHAMPION = 15  # So many real players of the same champion are needed to compare you with them.

# The parts of a game: title, icon, the numbers that show it, the goal that belongs to it, and what it is about.
PARTS = {
    "lane": ("Lane", "place", ("lead", "cs_lead", "xp_lead", "solo", "farm10", "early_deaths"), "lane", "You against your opponent until minute 14"),
    "duo": ("Lane", "place", ("lead", "xp_lead", "lanes", "early", "early_deaths"), "early deaths", "You and your carry until minute 14"),
    "clear": ("Clear and path", "farm", ("farm10", "farm", "camps", "crabs", "level_lead"), "farm", "Your camps and the way you take through the jungle"),
    "back": ("First back", "time", (), "early deaths", "When you go home for the first time, and with how much gold"),
    "ganks": ("Ganks", "match", ("early", "lanes", "first_blood", "early_deaths"), "early", "What you do for your lanes until minute 14"),
    "roams": ("Roams", "map", ("early", "late_part", "fight_there"), "early", "Leaving your lane at the right moment"),
    "waves": ("Waves", "farm", ("farm", "cs_end", "gold", "xp", "late_gold"), "farm", "Farm after the lane, while you also join fights"),
    "vision": ("Vision", "vision", ("vision", "vision_lead", "wards", "cleared", "before"), "vision", "Wards, and deaths because you did not see them"),
    "objectives": ("Objectives", "dragon", ("monsters", "tower_damage", "towers", "plates"), "objectives", "Dragons, Baron and towers"),
    "fights": ("Team fights", "champions", ("fights", "fight_there", "fight_first", "kill_work", "dpm"), "fights", "Being there, and what you do there"),
    "alive": ("Staying alive", "death", ("deaths", "caught", "costly", "dead_time", "late_deaths"), "deaths", "Every death gives them gold and time"),
}
ORDER = {
    "Top": ("lane", "back", "waves", "vision", "objectives", "fights"), "Mid": ("lane", "back", "waves", "vision", "objectives", "fights"),
    "Jungle": ("clear", "ganks", "objectives", "vision", "fights", "alive"),
    "Bot": ("lane", "back", "waves", "alive", "objectives", "fights"), "Support": ("duo", "back", "roams", "vision", "alive", "fights"),
}
# What to do in the next game. (part, role) first, then the part alone.
STEPS = {
    ("lane", "Top"): ["Look at which wave is bigger before every trade. Fight when yours is, step back when theirs is.",
                      "Ward the river bush at about 2:45, before the first gank can come.",
                      "When you are ahead, hold the wave in front of your tower. When you are behind, let it come to you and only take safe minions."],
    ("lane", "Mid"): ["Trade when the enemy walks up for a minion. They must choose between the minion and dodging you.",
                      "Stand on the side of the lane where your ward is, so a gank has a longer way.",
                      "When your opponent disappears, push the wave, ping, and take plates or follow. Never walk after them through the dark."],
    ("lane", "Bot"): ["Get level 2 first: the first wave and three minions of the second one. Then walk up together.",
                      "Count their main ability, a hook for example. Trade right after it missed, and stand behind minions before.",
                      "When your support is gone, play like you are weaker, because you are."],
    ("duo", ""): ["Trade when your carry can hit too. Alone you only lose health.",
                  "Get level 2 together first, that is the best moment of the lane to go in.",
                  "Ward the river before minute 3, then stand where you block the way to your carry."],
    ("clear", ""): ["Clear all camps on your first way without waiting, then take the crab that is closer to your next gank.",
                    "Decide before the last camp where you go: to the lane that is pushed towards your side, or back to your camps.",
                    "When the enemy jungler shows on one side, take their camps or the dragon on the other side."],
    ("back", ""): ["Push the wave into their tower first, then go home. The tower takes the minions and you miss nearly nothing.",
                   "Go when you can buy something that helps, from about 900 gold on, or when you have under a third of your health.",
                   "Do not wait until you must: going home after a death costs a wave and gives them gold as well."],
    ("ganks", ""): ["Look at all three lanes while you clear. The enemy who stands furthest forward is the next gank.",
                    "Come from behind them, not through the river in the middle. Use your crowd control only when they walk back.",
                    "After a gank that worked hit the tower or take the dragon. After one that failed go straight to your next camp."],
    ("roams", ""): ["Go when your wave is pushed into their tower or your carry went home, never while a big wave comes to you.",
                    "Walk to mid with your jungler, ward on the way, and be back before the second wave.",
                    "After minute 14 stay near the next dragon or Baron rather than in the bot lane."],
    ("waves", ""): ["After every fight ask: which wave is free? Take the closest one before you join your team again.",
                    "Clear a side wave until about 45 seconds before the next dragon or Baron, then walk.",
                    "Do not stand in mid with four others. One more person there gets no gold for anybody."],
    ("vision", ""): ["Buy one control ward every time you go home, and place it on your way back to the map.",
                     "Place wards where you want to go in the next minute, not where you were.",
                     "When you see less than three enemies on the map, do not walk past your last ward."],
    ("objectives", ""): ["Look at the timer when you go home. Be on that side of the map 45 seconds before it appears, with your gold spent.",
                         "Push the lane next to it first. Then they lose a wave when they come to fight.",
                         "After a won fight take the closest thing: dragon, Baron or tower. Go home only after that."],
    ("fights", ""): ["Be there before it starts. Coming ten seconds late is a fight of four against five.",
                     "Before the fight choose which enemy ability you must dodge or wait for, then go in after it was used.",
                     "Hit whoever is closest and safe. When your abilities are on cooldown, step back and come again."],
    ("alive", ""): ["Before you walk past the middle of a lane, count the enemies you see. Fewer than three means stay.",
                    "After a won fight take one thing and leave. Many deaths come from staying for one more kill.",
                    "When your way out is on cooldown, play as if you had half your health."],
}
SORRY = {"back": "The app sees your first back only in games with the minute by minute data."}
TOOK = {"dragons": "a dragon", "elder": "the Elder Dragon", "heralds": "the Rift Herald", "grubs": "a Void Grub", "barons": "Baron", "outer": "a tower",
        "inner": "an inner tower", "base": "an inhibitor tower", "nexus": "a Nexus tower", "inhibitor": "an inhibitor"}


def mean(values):
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


def points_of(game):
    """Every number of one game as points from 0 to 1, next to real players of your role and type."""
    group, mine = ai_score.group_of(game["role"], game["champion"]), my_numbers(game)
    points = group.points(mine, game["champion"], (game.get("rival") or {}).get("champion"))
    if game.get("only_front"):
        points.update({part: points[part] ** ai_score.FRONT_EASE for part in ai_score.FRONT_DEATHS if part in points})
    return mine, points


def good_back(back, rival):
    """1 for a good first back, 0 for a bad one: you chose the moment, and you had gold to spend."""
    if back["died"]:
        return 0
    gold = back.get("gold")
    if gold is None:
        return .5
    return 1 if gold >= 900 or rival and (rival.get("gold") or 0) <= gold else .5 if gold >= 600 else .25


def score_of(part, played):
    """The points of one part in these games, from 0 to 100, or None. played: [(game, numbers, points), ...]."""
    if part == "back":
        found = [good_back(g["back"], g.get("rival_back")) for g, _, _ in played if g.get("back")]
        return round(100 * mean(found)) if len(found) >= 3 else None
    role = played[0][0]["role"] if played else None
    parts = [n for n in PARTS[part][2] if role in ai_score.ONLY.get(n, (role,))]
    found = [mean(points.get(n) for n in parts) for _, _, points in played]
    value = mean(found)
    return None if value is None else round(100 * value)


# ---------- The moments that cost you the most ----------

def fits(part, m):
    """True when this moment of a game belongs to this part."""
    kind, at = m["kind"], m["at"]
    early = LANES_BEGIN * 60 <= at < EARLY * 60
    if kind == "death":
        return {"lane": early, "duo": early, "ganks": early, "roams": early and at > 360, "clear": early and not m["rival"] and m["n"] == 1,
                "vision": not m["fight"] and m["n"] >= 2 and at >= LANES_BEGIN * 60, "objectives": bool(m["cost"]),
                "fights": m["fight"] and at >= EARLY * 60, "alive": at >= LANES_BEGIN * 60, "waves": at >= EARLY * 60 and not m["fight"] and m["n"] == 1,
                "back": False}[part]
    if kind == "farm":
        return part in ("lane", "clear") and not m["part"] or part == "waves"
    return kind == "stolen" and part == "objectives"


def told(m, g, champions):
    """One moment as (when, what happened)."""
    def name(key):
        return champions.get(key, {}).get("name", key)

    if m["kind"] == "death":
        text = (f"{name(m['who'])} killed you" if m["who"] else "A tower or a monster killed you")
        text += "" if not m["who"] else " alone" if m["n"] == 1 else f" with {m['n'] - 1} other{'s' if m['n'] > 2 else ''}"
        if m.get("gold"):
            text += f" and got {m['gold']} shutdown gold"
        if m["cost"]:
            text += f". Then they took {TOOK.get(m['cost'][0], 'something')}" + (f" and {len(m['cost']) - 1} more" if len(m["cost"]) > 1 else "")
        return clock(m["at"] / 60), text + "."
    if m["kind"] == "farm":
        rival = name(g["rival"]["champion"]) if g.get("rival") else "your opponent"
        return ("after 15" if m["part"] else "until 15"), f"{abs(m['cs'])} CS less than {rival}."
    return "", "They stole a big monster from your team."


def moments_of(part, games, champions):
    """The worst moments of one part: [(game, when, what happened, points), ...]. The most expensive one comes first."""
    if part == "back":
        found = []
        for g in games:
            back, rival = g.get("back"), g.get("rival_back")
            if not back or good_back(back, rival) == 1:
                continue
            text = "You went home after a death" if back["died"] else f"You went home with only {back['gold']} gold" if back.get("gold") is not None else "You went home"
            if rival and rival.get("gold") is not None:
                text += f". Your opponent went at {clock(rival['at'] / 60)} with {rival['gold']} gold"
            found.append((good_back(back, rival), (g, clock(back["at"] / 60), text + ".", None)))
        return [row for _, row in sorted(found, key=lambda f: f[0])][:MOMENTS]
    found, used = [], {}
    for points, _, g, m in sorted(((m["points"], n, g, m) for n, g in enumerate(games[:NEWER]) for m in g.get("moments") or []
                                   if m["points"] < 0 and fits(part, m)), key=lambda f: f[:2]):
        if used.get(g["id"], 0) < PER_GAME:
            used[g["id"]] = used.get(g["id"], 0) + 1
            found.append((g, *told(m, g, champions), points))
    return found[:MOMENTS]


def cost_of(part, games):
    """How much the moments of one part cost you per game, in percent of the chance to win. None without any."""
    some = [g for g in games[:NEWER] if g.get("moments")]
    lost = [sum(m["points"] for m in g["moments"] if m["points"] < 0 and fits(part, m)) for g in some]
    return sum(lost) / len(lost) if lost and part != "back" and sum(lost) else None


# ---------- The numbers of one part ----------

def numbers_of(part, played, same):
    """[(name, you, they, 1 better or -1 worse or 0, "same" when they play your champion), ...], ready to be shown."""
    if part == "back":
        found = [(g["back"], g.get("rival_back")) for g, _, _ in played if g.get("back")]
        rows = []
        if len(found) >= 3:
            both = [(a, b) for a, b in found if b]
            if both:
                rows.append(("First time home", clock(mean(a["at"] for a, _ in both) / 60), clock(mean(b["at"] for _, b in both) / 60), 0, False))
            gold = [(a["gold"], b["gold"]) for a, b in both if a.get("gold") is not None and b.get("gold") is not None]
            if gold:
                mine, theirs = mean(a for a, _ in gold), mean(b for _, b in gold)
                rows.append(("Gold you had then", f"{mine:,.0f}", f"{theirs:,.0f}", (mine >= theirs) * 2 - 1, False))
            if both:
                mine, theirs = mean(a["died"] for a, _ in both), mean(b["died"] for _, b in both)
                rows.append(("It was after a death", f"{mine:.0%}", f"{theirs:.0%}", 0 if mine == theirs else 1 if mine < theirs else -1, False))
        return rows
    rows = []
    for number in PARTS[part][2]:
        found, close = [], 0
        for g, mine, points in played:
            if number not in mine or number not in points:
                continue
            exact = same(g["champion"], g["role"])
            usual = exact.get(number) if exact else None
            close += usual is not None
            if usual is None:
                usual = ai_score.group_of(g["role"], g["champion"]).usual_of(number, g["champion"])
            if usual is not None:
                found.append((mine[number], usual))
        if len(found) < 3 or number not in ai_score.NUMBERS:
            continue
        name, form, _ = ai_score.NUMBERS[number]
        mine, usual, minutes = mean(a for a, _ in found), mean(b for _, b in found), mean(g["minutes"] for g, _, _ in played)
        texts = [ai_score.shown(number, value, minutes, True) for value in (mine, usual)]
        better = (mine > usual) != (number in ai_score.LESS_IS_BETTER)
        rows.append((name, *texts, 0 if texts[0] == texts[1] else 1 if better else -1, close > len(found) / 2))
    return rows


# ---------- Everything together ----------

def study(games, champions, same=lambda champion, role: None):
    """The parts of your main role, in the order of a game, or None with too few games.

    games: your finished games, the newest one first. same(champion, role) gives the averages of real players with exactly this
    champion, or None. Returns {"role", "games", "parts": [...], "worst", "strengths": [...]}.
    """
    role, _ = match_coach.main_role(games)
    own = [g for g in games if g["role"] == role and g.get("people")]
    if not role or len(own) < 3:
        return None
    played = [(g, *points_of(g)) for g in own[:2 * GAMES]]
    recent = played[:GAMES]
    newer, older = played[:NEWER], played[NEWER:2 * NEWER + NEWER]
    mains = [g["champion"] for g, _, _ in recent]
    mains = sorted(set(mains), key=lambda c: (-mains.count(c), c))
    parts, used = [], set()
    for part in ORDER[role]:
        title, icon, _, topic, about = PARTS[part]
        score = score_of(part, recent)
        now, before = score_of(part, newer), score_of(part, older) if len(older) >= NEWER_LEAST else None
        change = None if now is None or before is None or len(newer) < NEWER_LEAST else now - before
        tips = []
        kind = {"alive": "deaths", "fights": "fights", "lane": "lane", "duo": "lane", "clear": "lane", "ganks": "fights"}.get(part)
        for champion in mains[:2] if kind else ():
            tip = champion_tips.tip(champion, kind, champions.get(champion, {}).get("name", champion))
            if tip and tip not in used:
                used.add(tip)
                tips.append(tip)
        parts.append({
            "id": part, "title": title, "icon": icon, "about": about, "score": score, "change": change,
            "state": 0 if score is None else 1 if score >= GOOD else -1 if score <= BAD else 0,
            "trend": 0 if change is None else 1 if change >= TREND else -1 if change <= -TREND else 0, "known": change is not None, "score_now": now, "score_before": before,
            "numbers": numbers_of(part, recent, same), "moments": moments_of(part, [g for g, _, _ in recent], champions),
            "cost": cost_of(part, [g for g, _, _ in recent]), "tips": tips, "aim": match_coach.default_aim(topic, [g for g, _, _ in recent]),
            "steps": STEPS.get((part, role)) or STEPS.get((part, "")) or STEPS[part, "Mid"], "sorry": SORRY.get(part)})
    judged = [p for p in parts if p["score"] is not None]
    return {"role": role, "games": len(recent), "parts": parts, "worst": min(judged, key=lambda p: p["score"])["id"] if judged else parts[0]["id"],
            "strengths": strengths(recent)}


CHEERS = {  # What a strong number means, for the cards at the top.
    "farm": "You take your minions.", "farm10": "Your lane farm is strong.", "gold": "You always have gold to spend.", "xp": "You are rarely behind in levels.",
    "cs_lead": "You win the farm in lane.", "lead": "You come out of lane ahead.", "solo": "You win your 1v1 fights.", "level_lead": "You are the higher level in lane.",
    "takedowns": "You are part of a lot of kills.", "fights": "You are there when your team gets kills.", "kill_work": "Your damage makes the kills.",
    "deaths": "You are hard to kill.", "caught": "They rarely catch you alone.", "damage": "You do the damage of your team.", "dpm": "You hit a lot.",
    "dpg": "You make a lot out of your gold.", "fight_there": "You do not miss team fights.", "fight_result": "Your team fights go well.",
    "fight_first": "You are not the first to fall.", "vision": "You see more of the map than others.", "wards": "You buy control wards.",
    "cleared": "You take their vision away.", "vision_lead": "You win the vision against your opponent.", "monsters": "You are there for the big monsters.",
    "tower_damage": "You turn fights into towers.", "towers": "You help to take towers.", "control": "You hold enemies for your team.",
    "early": "You start games well.", "late_gold": "You get stronger after the lane.", "front": "You stand in front for your team.",
    "soak": "They need long to bring you down.", "dodged": "You step out of their skillshots.", "camps": "You take their jungle.", "help": "You keep your team alive.",
}


def strengths(played, most=3):
    """Your strongest numbers, each from another area: [{"title", "area", "you", "they", "points", "text"}, ...]."""
    found = []
    for area, (title, numbers) in ai_score.AREAS.items():
        for number in numbers:
            some = [(mine[number], points[number], g) for g, mine, points in played if number in points and number in mine]
            if number not in CHEERS or len(some) < max(3, len(played) * .5):
                continue
            value = 100 * mean(p for _, p, _ in some)
            weight = mean(ai_score.weights_of(g["role"], ai_score.type_of(g["champion"]))[area] for _, _, g in some)
            if value >= STRONG and weight >= 2:
                usual = mean(ai_score.group_of(g["role"], g["champion"]).usual_of(number, g["champion"]) for _, _, g in some)
                minutes = mean(g["minutes"] for _, _, g in some)
                found.append((value + min(weight, 12) / 2, {
                    "area": area, "title": title, "number": ai_score.NUMBERS[number][0], "points": round(value), "text": CHEERS[number],
                    "you": ai_score.shown(number, mean(v for v, _, _ in some), minutes, True), "they": ai_score.shown(number, usual, minutes, True)}))
    best = {}
    for size, row in sorted(found, key=lambda f: -f[0]):
        best.setdefault(row["area"], row)
    return list(best.values())[:most]
