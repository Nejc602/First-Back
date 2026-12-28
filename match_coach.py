"""How to improve: turns your saved games into a plan with numbers, examples, steps and one goal at a time.

Everything shown comes from your own finished games. The tips are our own rules. The targets are what real players of the
rank above yours reach with the same role and the same type of champion, as soon as enough of their games are read. Until
then they are the averages of the players that came with the app.
"""

import ai_score
import champion_tips
import review
from game_story import EARLY
from match_history import clock, day, lane_deaths, my_numbers

LANES = ("Top", "Mid", "Bot")
FARMERS = (*LANES, "Jungle")
DAMAGE_COUNTS = 7  # From this weight in the AI score on, damage is one of your jobs.

# More about some champions. Everybody else gets the tips of champion_tips.py. {champion: {topic: tip}}
CHAMPION_TIPS = {
    "leblanc": {
        "deaths": "On LeBlanc, W (Distortion) lets you jump in and then return. Go in with W, use your combo, and press W "
                  "again straight away. If W is on cooldown, stay back: without it you have no way out.",
        "farm": "On LeBlanc, last-hit with basic attacks early. Use W on the caster minions only when you know where the enemy "
                "jungler is, because W is also your escape.",
        "fights": "On LeBlanc, push the wave with W, then walk to a side lane from the fog. Land E (chains) first, then burst.",
        "damage": "On LeBlanc, hit twice in a fight: burst someone, return with W, wait for your cooldowns and go again.",
        "lane": "On LeBlanc, trade with Q then W, and return. Do not stand and exchange basic attacks in a big enemy wave.",
    },
    "veigar": {
        "deaths": "On Veigar, E (Event Horizon) is your only protection. Do not use it to hit minions or to poke when the "
                  "jungler could be near. Place it on yourself when someone jumps on you.",
        "farm": "On Veigar, take minions with Q whenever you can: every Q that kills also makes you stronger. Try to hit two with one Q.",
        "fights": "On Veigar, arrive early and place E on a narrow path in the jungle. It cuts the enemy team in two.",
        "damage": "On Veigar, stay behind your tank. Put W where E stuns someone, and keep R for an enemy who is already low.",
        "lane": "On Veigar, you win later, not early. Give up a few minions when the enemy is stronger, and farm with Q.",
    },
    "malzahar": {
        "deaths": "On Malzahar, your passive shield blocks damage and crowd control. When it is down, stand back until it returns.",
        "farm": "On Malzahar, put E on a low minion and send the voidlings after it. E jumps on and clears the wave.",
        "fights": "On Malzahar, push the wave with E, then follow your jungler. Your R holds one enemy, so any gank can be a kill.",
        "damage": "On Malzahar, spread E on many enemies in a fight, and use R on the most dangerous one when your team is near.",
        "lane": "On Malzahar, push the wave under the enemy tower. They must farm there and have less time to hit you.",
    },
    "viktor": {
        "deaths": "On Viktor, W (Gravity Field) is your protection. Place it on yourself when someone jumps on you, not in front of you.",
        "farm": "On Viktor, draw E through the whole line of caster minions once it is upgraded. Before that, use basic attacks.",
        "fights": "On Viktor, clear the wave fast with E and move first. Hold a narrow path with W and R.",
        "damage": "On Viktor, use E through several enemies from far away before the fight starts, then R when they group up.",
        "lane": "On Viktor, poke with E when the enemy walks up to take a minion. Do not walk past the middle without W.",
    },
    "syndra": {
        "deaths": "On Syndra, E pushes enemies away. Keep it when the enemy jungler is missing, and do not use it just to poke.",
        "farm": "On Syndra, use Q to hit the enemy and a minion at the same time. Take the rest with basic attacks.",
        "fights": "On Syndra, push the wave with Q and W, then move. A long Q and E stun starts fights well.",
        "damage": "On Syndra, place Q spheres before using R: R throws every sphere near you, so more spheres mean more damage.",
        "lane": "On Syndra, poke with Q when the enemy goes for a minion. You outrange most mid champions, so stay at the edge.",
    },
}

STEPS = {
    "deaths": [
        "Before you walk past the middle of the lane, ask: where is the enemy jungler? If you do not know, stay on your side.",
        "Look at the map after every wave. If two or more enemies are missing, step back until you see them.",
        "After you win a fight, leave. Take the wave or tower and go home. Many deaths come from staying for one more kill.",
        "When your main escape is on cooldown, play as if you have half your health.",
    ],
    "early deaths": [
        "Put your first ward in the river bush before the enemy jungler can reach your lane.",
        "Stand on the side of the lane where your ward is, so you see the jungler in time.",
        "If you are below half health with no escape ready, go home. Losing six minions costs less than dying.",
    ],
    "farm": [
        "From minute 10, do not walk around without a plan. After each fight, go to the nearest side lane and take the wave.",
        "Go home right after you push a wave into the enemy tower. Then you miss almost nothing.",
        "Practice: Practice Tool, no items, 10 minutes, only basic attacks. Aim for 70 CS, then try with an enemy bot.",
    ],
    "vision": [
        "Buy one control ward every time you go home and have gold left.",
        "Place it where you want to go next: the river before a dragon, a side bush before you push.",
        "Use your trinket as soon as it is ready. Swap to Oracle Lens later if you walk ahead of your team.",
    ],
    "vision support": [
        "Go home when your support item gives new wards, and place them before the next fight, not after it.",
        "Keep one control ward on the map all the time. Place it at the next dragon or Baron, a minute before it appears.",
        "Swap to Oracle Lens after your support item is finished, and clear the enemy wards around the pit.",
    ],
    "objectives": [
        "Look at the dragon timer every time you go home. Be on that side of the map 30 seconds before it appears.",
        "After a won fight, take something right away: a dragon, Baron or a tower. Kills alone do not win the game.",
        "When the enemy takes the dragon and you cannot stop it, take a tower or their camps on the other side.",
    ],
    "early": [
        "Finish your first clear, then look which lane stands closest to your side. That is your first gank.",
        "Gank lanes that can hold the enemy with a stun or slow. Leave the ones that already pushed under the enemy tower.",
        "After every gank take the camps on that side, so a gank that fails costs you nothing.",
    ],
    "early support": [
        "Trade when your carry can hit too. Alone you only lose health.",
        "When your lane is pushed and your carry goes home, walk to mid with your jungler and come back in time.",
        "Ward the river before minute 3, so your side of the map is safe for the first fights.",
    ],
    "fights": [
        "Push your wave first, then move. That way you lose no farm and the enemy must choose: follow you or take the wave.",
        "Look at the dragon timer. Be there 30 seconds before it appears, with your wave already pushed.",
        "If a fight starts and you cannot arrive in 10 seconds, do not run. Take a tower or a wave on the other side.",
    ],
    "damage": [
        "Use one round of abilities, step back while they reload, and then go in again. One round is rarely enough.",
        "Hit whoever is in reach. Walking past a tank to reach the carry usually means you die first.",
        "Poke before the fight starts. Damage before a dragon fight often decides it.",
    ],
    "lane": [
        "Trade when the enemy walks up to take a minion. They must choose between the minion and dodging you.",
        "Do not trade when their minion wave is bigger than yours. The minions do a lot of damage early.",
        "When you are behind, stop fighting. Let the wave come to your tower and farm until your first item.",
    ],
}
GOAL_GAMES, GOAL_DONE = 5, 3  # A goal is done when you reached it in 3 of your last 5 games.
NAMES = {"deaths": "Die less", "early deaths": "Survive the first 10 minutes", "farm": "Get more farm",
         "vision": "Place more wards", "fights": "Join more fights", "damage": "Do more damage in fights",
         "lane": "Stop falling behind in lane", "objectives": "Take more dragons and Barons",
         "early": f"Do more in the first {EARLY} minutes"}


def mean(values):
    values = list(values)
    return sum(values) / len(values) if values else 0


def between(game, start, end):
    """Deaths between these minutes. Who died before the minions came did not die in lane."""
    return sum(start < d <= end for d in lane_deaths(game))


def champion_tip(champion, topic, champions):
    """What to do about this problem on this champion, or None."""
    if topic in CHAMPION_TIPS.get(champion, {}):
        return CHAMPION_TIPS[champion][topic]
    return champion_tips.tip(champion, topic, champions.get(champion, {}).get("name", champion))


def versus(game, champions):
    """For example: LeBlanc against Akali (loss, 26.12.)"""
    text = champions.get(game["champion"], {}).get("name", game["champion"])
    if game["rival"]:
        text += f" against {champions.get(game['rival']['champion'], {}).get('name', '?')}"
    return f"{text} ({'win' if game['win'] else 'loss'}, {day(game).split(' ')[0]})"


def times(minutes):
    return ", ".join(clock(m) for m in minutes)


def killers(games, champions, only=None):
    """How the deaths happened. Deaths without an enemy, for example to a tower, are left out."""
    details = [d for g in games for d in g.get("death_details", []) if d["enemies"] and (not only or only(d))]
    if len(details) < 4:
        return None
    jungle = sum(d["jungler"] for d in details)
    group = sum(d["enemies"] >= 3 for d in details)
    alone = sum(d["enemies"] == 1 for d in details)
    return {"all": len(details), "jungler": jungle, "group": group, "alone": alone}


# ---------- Goals ----------

def goal_text(goal, start=False):
    """The goal in words, for example "at most 4 deaths". With start it begins with a capital letter."""
    limit = goal["limit"]
    text = {"deaths": f"at most {limit} deaths", "early deaths": f"no death before minute {limit}",
            "farm": f"{limit:.1f} CS per minute", "lane": f"less than {limit} gold behind at 15 minutes",
            "fights": f"be part of {limit}% of your team's kills", "damage": f"{limit}% of your team's damage",
            "vision": f"{limit} control wards", "objectives": f"be there for {limit} dragons, heralds or Barons",
            "early": f"{limit} kills and assists before minute {EARLY}"}[goal["topic"]]
    return text[0].upper() + text[1:] if start else text


def check_goal(goal, game):
    """Return (reached, what happened) for one finished game, or None when the goal does not fit this game."""
    topic, limit = goal["topic"], goal["limit"]
    if not game["role"]:
        return None  # ARAM
    if topic == "deaths":
        n = game["deaths"]
        return n <= limit, f"You died {n} time{'' if n == 1 else 's'}."
    if topic == "early deaths":
        if not game["deaths_at"]:
            return (True, "You did not die at all.") if not game["deaths"] else None
        found, before = lane_deaths(game), len(game["deaths_at"]) - len(lane_deaths(game))
        text = f"Your first death came at {clock(found[0])}." if found else "You did not die after that."
        if before:
            text = f"{text[:-1]}. The one at {clock(game['deaths_at'][0])} was before the minions, so it does not count."
        return not found or found[0] >= limit, text
    if topic == "farm":
        value = round(game["farm_min"], 1)
        return None if game["role"] == "Support" else (value >= limit, f"You had {value:.1f} CS per minute.")
    if topic == "lane":
        lead = game["lead"].get("15")
        if not lead:
            return None
        return lead["gold"] > -limit, f"You were {abs(lead['gold'])} gold {'ahead' if lead['gold'] >= 0 else 'behind'} at 15 minutes."
    if topic == "fights":
        value = round(game["fights"] * 100)
        return value >= limit, f"You were part of {value}% of your team's kills."
    if topic == "damage":
        value = round(game["damage_share"] * 100)
        return value >= limit, f"You did {value}% of your team's damage."
    if topic == "objectives":
        there = review.objectives_taken(game)
        return there and (there[0] >= limit, f"You were there for {there[0]} of {there[2]} dragons, heralds and Barons.")
    if topic == "early":
        kills = sum((game.get("early_where") or {}).values())
        return (kills >= limit, f"You had {review.count(kills, 'kill or assist', 'kills and assists')} before minute {EARLY}.") \
            if game.get("objectives") else None  # Older games do not know it.
    n = game["control_wards"]
    return n >= limit, f"You used {n} control ward{'' if n == 1 else 's'}."


def default_aim(topic, games):
    """A goal for this topic that is a step better than your average in these games."""
    def average(part):
        return mean(g[part] for g in games)
    aims = {
        "deaths": lambda: max(2, round(average("deaths")) - 2), "early deaths": lambda: 6, "lane": lambda: 300,
        "farm": lambda: round(min(8, average("farm_min") + .5), 1), "fights": lambda: min(70, round(average("fights") * 100) + 8),
        "damage": lambda: round(average("damage_share") * 100) + 3, "vision": lambda: max(2, round(average("control_wards")) + 1),
        "objectives": lambda: max(1, round(mean(o[0] for o in map(review.objectives_taken, games) if o)) + 1),
        "early": lambda: max(2, round(mean(sum((g.get("early_where") or {}).values()) for g in games) + 1))}
    return {"topic": topic, "limit": aims[topic]()}


def goal_games(goal, games):
    """Your newest games with this goal, as [(game, reached, what happened)]. Only games that ended after it was set."""
    found = []
    for game in games:
        if game["when"] + (game.get("seconds") or game["minutes"] * 60) * 1000 >= goal["set"]:
            result = check_goal(goal, game)
            if result:
                found.append((game, *result))
    return found[:GOAL_GAMES]


def goal_progress(goal, games):
    """Return (reached, played, done)."""
    results = [reached for _, reached, _ in goal_games(goal, games)]
    return sum(results), len(results), sum(results) >= GOAL_DONE


def next_goal(plan, finished=None):
    """The app's choice: the goal of your biggest problem. The one you just finished does not come again right away."""
    goals = [t["aim"] for t in plan["all"]] if plan else []
    fresh = [g for g in goals if not finished or (g["topic"], g["limit"]) != (finished["topic"], finished["limit"])]
    return dict(fresh[0]) if fresh else None


def goal_now(goal, me, team, seconds):
    """How it goes during a match, in words, or None when the game does not tell. Uses only your own team's numbers."""
    kills, deaths, assists = me["kda_numbers"]
    minutes = max(1, seconds / 60)
    if goal["topic"] == "deaths":
        return f"now {deaths}"
    if goal["topic"] == "early deaths":
        return f"{deaths} deaths so far" if minutes < goal["limit"] or not deaths else None
    if goal["topic"] == "early" and minutes < EARLY:
        return f"now {kills + assists}"
    if goal["topic"] == "farm" and me["role"] != "Support":
        # The game tells CS in steps of 10, so the exact number is somewhere in between.
        have = f"{me['cs']} to {me['cs'] + 9}" if me["cs"] % 10 == 0 else str(me["cs"])
        return f"now {have} CS, you need {round(goal['limit'] * minutes)}"
    if goal["topic"] == "fights":
        total = sum(p["kda_numbers"][0] for p in team)
        return f"now {min(100, round(100 * (kills + assists) / total))}%" if total else None
    return None


# ---------- The plan ----------

PLAN_GAMES = 20  # Your last games that the plan and the comparison use.
# You next to real players: the name, the number, how it is written, 1 when more is better or -1 when less is, and for whom.
COMPARE = (("CS per minute", "farm", "{:.1f}", 1, FARMERS), ("CS after 10 minutes", "farm10", "{:.0f}", 1, FARMERS),
           ("Gold per minute", "gold", "{:.0f}", 1, None), ("XP per minute", "xp", "{:.0f}", 1, None),
           ("Gold lead over your opponent at minute 15", "lead", "{:+.0f}", 1, None),
           ("CS lead over your opponent at minute 15", "cs_lead", "{:+.0f}", 1, FARMERS),
           ("Levels ahead of your opponent", "level_lead", "{:+.1f}", 1, None),
           ("1v1 kills minus 1v1 deaths", "solo", "{:+.1f}", 1, LANES),
           ("Deaths per game", "deaths_game", "{:.1f}", -1, None), ("Part of the team's kills", "fights", "{:.0%}", 1, None),
           ("Your damage in the team's kills", "kill_work", "{:.0%}", 1, None),
           ("Team fights you were part of", "fight_there", "{:.0%}", 1, None),
           (f"Kills and assists before minute {EARLY}", "early", "{:.1f}", 1, ("Jungle", "Support")),
           ("Share of the team's damage", "damage", "{:.0%}", 1, None),
           ("There for dragons, heralds and Barons", "monsters", "{:.0%}", 1, None),
           ("Vision score per minute", "vision", "{:.2f}", 1, None))
FAR = {"lead": 1500, "cs_lead": 25, "level_lead": 1, "solo": 1.5}  # Numbers that can be 0 on average: what counts as far away from it.


def main_role(games):
    """The role you play most in the games of the plan, and your games in it. (None, []) when there are fewer than 3."""
    games = [g for g in games if g["role"]][:PLAN_GAMES]
    roles = [g["role"] for g in games]
    role = max(sorted(set(roles)), key=roles.count, default=None)
    own = [g for g in games if g["role"] == role]
    return (role, own) if len(own) >= 3 else (None, [])


def main_type(games):
    """The type of champion you play most in these games, for example "mage"."""
    kinds = [ai_score.type_of(g["champion"]) for g in games]
    return max(sorted(set(kinds)), key=kinds.count)


def plain(form, value):
    """A number as text, but never "-0"."""
    text = form.format(value)
    return text if float(text.replace(",", "").rstrip("%")) else text.lstrip("+-")


def compare_with(own, average):
    """Your averages in these games next to real players with the same type of champion.

    Returns [(name, you, they, "good" or "bad", further right), ...]. you and they are texts. further right says how much
    better you are, as a share of their number.
    """
    rows, role = [], own[0]["role"]
    for name, part, form, sign, roles in COMPARE:
        if roles and role not in roles or part == "damage" and ai_score.weights_of(role, main_type(own))["damage"] < DAMAGE_COUNTS:
            continue
        found = [(my_numbers(g).get(part), average["means"][ai_score.type_of(g["champion"])].get(part)) for g in own]
        found = [(mine, real) for mine, real in found if mine is not None and real is not None]
        if not found:
            continue
        mine, real = (mean(values) for values in zip(*found))
        better = (mine - real) * sign
        rows.append((name, plain(form, mine), plain(form, real), "bad" if better < 0 else "good",
                     better / (FAR.get(part) or max(real, .001))))
    return rows


def build_plan(games, champions):
    """Return {"topics", "all", "strengths", "champions", ...} or None when there are too few games."""
    games = [g for g in games if g["role"]][:PLAN_GAMES]
    if len(games) < 3:
        return None
    wins, losses = [g for g in games if g["win"]], [g for g in games if not g["win"]]
    n = len(games)
    topics, strengths, used = [], [], set()
    real = f"{ai_score.targets_from()} players in your role"
    aims = {g["id"]: ai_score.target_of(g["role"], g["champion"]).means for g in games}
    role, kind = max(sorted({g["role"] for g in games}), key=[g["role"] for g in games].count), main_type(games)

    def aim(g, part):
        """What players with the role and type of champion of this game reach."""
        return aims[g["id"]][part]

    def target(part, some):
        return mean(aim(g, part) for g in some)

    def topic(name, size, numbers, examples, limit, steps=None):
        played = [g["champion"] for g in games]
        mains = sorted(set(played), key=lambda c: -played.count(c))
        key, aim = {"early deaths": "deaths"}.get(name, name), {"topic": name, "limit": limit}
        tips = [t for c in mains[:3] if (t := champion_tip(c, key, champions))][:2]
        topics.append({"name": name, "title": NAMES[name], "size": size, "numbers": [x for x in numbers if x],
                       "examples": examples, "steps": (steps or STEPS[name]), "tips": tips, "aim": aim,
                       "goal": f"Goal: {goal_text(aim)}."})

    def compare(value, digits=1, unit=""):
        if not wins or not losses:
            return None
        return f"In wins: {mean(map(value, wins)):.{digits}f}{unit}. In losses: {mean(map(value, losses)):.{digits}f}{unit}."

    # ----- Deaths -----
    deaths = mean(g["deaths"] for g in games)
    per10 = mean(g["deaths"] / g["minutes"] for g in games) * 10
    if per10 > target("deaths", games):
        parts = [("in the first 10 minutes", 0, 10), ("between minutes 10 and 20", 10, 20), ("after minute 20", 20, 999)]
        worst = max(parts, key=lambda p: (mean(between(g, p[1], p[2]) for g in losses) - mean(between(g, p[1], p[2]) for g in wins))
                    if wins and losses else mean(between(g, p[1], p[2]) for g in games))
        when = None
        if wins and losses:
            lost, won = (mean(between(g, worst[1], worst[2]) for g in side) for side in (losses, wins))
            if lost - won >= .4:
                when = f"The biggest difference is {worst[0]}: you die {lost:.1f} times there in losses, but {won:.1f} in wins."
        how = killers(games, champions)
        bad = sorted(games, key=lambda g: (g["win"], -between(g, worst[1], worst[2]), -g["deaths"]))[:2]
        steps = [review.tip("alive", role, kind), *STEPS["deaths"]]
        if worst[1] == 10:
            steps.insert(0, "Minutes 10 to 20 are your weak spot. The lanes open up and people start to roam. After you push your wave, "
                            "go back or join your team. Do not stand alone in a side lane that you cannot see.")
        topic("deaths", 10 + per10 * 4, [
            f"You die {deaths:.1f} times per game. " + (compare(lambda g: g["deaths"]) or ""),
            f"{real} die {target('deaths_game', games):.1f} times per game.", when,
            how and f"In {how['all']} deaths we can check: the enemy jungler was there in {how['jungler']}, three or more enemies in "
                    f"{how['group']}, and one enemy killed you alone in {how['alone']}."],
            [f"{versus(g, champions)}: you died {g['deaths']} times, at {times(g['deaths_at'])}." for g in bad],
            max(2, round(deaths) - 2), steps)

    # ----- First 10 minutes -----
    early = [g for g in games if between(g, 0, 10) >= 2]
    first = [g for g in games if lane_deaths(g) and lane_deaths(g)[0] <= 4.5]
    if len(early) >= max(2, n * .25) or len(first) >= max(3, n * .3):
        how = killers(games, champions, lambda d: d["minute"] <= 10)
        show = sorted(early or first, key=lambda g: -between(g, 0, 10))[:2]
        topic("early deaths", 8 + 14 * len(early) / n + 8 * len(first) / n, [
            f"You died two or more times before minute 10 in {len(early)} of {n} games.",
            f"In {len(first)} of {n} games your first death came before 4:30." if first else None,
            how and f"The enemy jungler was part of {how['jungler']} of {how['all']} early deaths we can check."],
            [f"{versus(g, champions)}: you died at {times([d for d in lane_deaths(g) if d <= 10])}." for g in show],
            6,
            ([f"Place your first ward before {clock(min(lane_deaths(g)[0] for g in first))}, in the river bush. "
              "That is how early you already died in one of these games."] if first else STEPS["early deaths"][:1]) + STEPS["early deaths"][1:])

    # ----- Farm -----
    farmers = [g for g in games if g["role"] in FARMERS]
    if farmers:
        gap = mean(aim(g, "farm") - g["farm_min"] for g in farmers)
        average = mean(g["farm_min"] for g in farmers)
        if gap > .5:
            stages = [g["farm_at"] for g in farmers if len(g.get("farm_at", {})) >= 2]
            drop = None
            if len(stages) >= 3:
                lane, middle = mean(s["10"] for s in stages) / 10, mean(s["20"] - s["10"] for s in stages) / 10
                drop = f"In the first 10 minutes you get {lane:.1f} CS per minute, from minute 10 to 20 it is {middle:.1f}."
            low = sorted(farmers, key=lambda g: g["farm_min"] - aim(g, "farm"))[:2]
            topic("farm", 6 + gap * 6, [
                f"You average {average:.1f} CS per minute. " + (compare(lambda g: g["farm_min"]) or ""),
                f"{real} get {target('farm', farmers):.1f}.", drop],
                  [f"{versus(g, champions)}: {g['farm']} CS in {g['minutes']:.0f} minutes ({g['farm_min']:.1f} per minute). "
                   f"At {aim(g, 'farm'):.1f} per minute you would have had "
                   f"{round((aim(g, 'farm') - g['farm_min']) * g['minutes'])} more." for g in low],
                  round(min(8, average + .7), 1))
        elif gap <= 0:
            strengths.append(f"Farm: {average:.1f} CS per minute on average."
                             + f" {real} get {target('farm', farmers):.1f}.")

    # ----- Lane -----
    lanes = [g for g in games if g["lead"].get("15") and g["role"] in LANES]
    behind = [g for g in lanes if g["lead"]["15"]["gold"] <= -500]
    ahead = [g for g in lanes if g["lead"]["15"]["gold"] >= 500]
    if lanes and len(behind) >= max(2, len(lanes) * .35):
        lost = sum(not g["win"] for g in behind)
        worst = sorted(behind, key=lambda g: g["lead"]["15"]["gold"])[:2]
        topic("lane", 7 + 12 * len(behind) / len(lanes), [
            f"You were 500 or more gold behind at 15 minutes in {len(behind)} of {len(lanes)} games, and lost {lost} of those.",
            f"When you were 500 or more ahead, you won {sum(g['win'] for g in ahead)} of {len(ahead)}." if ahead else None],
            [f"{versus(g, champions)}: {-g['lead']['15']['gold']} gold behind at 15 minutes"
             + (f", after dying at {times([d for d in lane_deaths(g) if d <= 15])}." if between(g, 0, 15) else
                f", with {abs(g['lead']['15']['farm'])} CS {'less' if g['lead']['15']['farm'] < 0 else 'more'} than your opponent.")
             for g in worst],
            300)
    elif len(ahead) >= 3:
        strengths.append(f"Lane: 500 or more gold ahead at 15 minutes in {len(ahead)} of {len(lanes)} games.")

    # ----- The first minutes of junglers and supports -----
    starts = [g for g in games if g["role"] in ("Jungle", "Support") and g.get("objectives")]
    if len(starts) >= 3:
        early_kills = {g["id"]: sum((g.get("early_where") or {}).values()) for g in starts}
        kills, wanted = mean(early_kills.values()), target("early", starts)
        if kills < wanted * .85:
            low = sorted(starts, key=lambda g: early_kills[g["id"]])[:2]
            topic("early", 6 + (wanted - kills) * 4, [
                f"You have {kills:.1f} kills and assists before minute {EARLY}. {real} have {wanted:.1f}.",
                compare(lambda g: early_kills.get(g["id"], 0)) if all(g in starts for g in games) else None],
                [f"{versus(g, champions)}: {review.count(early_kills[g['id']], 'kill or assist', 'kills and assists')} before minute {EARLY}."
                 for g in low],
                max(2, round(kills + 1)), STEPS["early" if role == "Jungle" else "early support"])
        elif kills >= wanted * 1.1:
            strengths.append(f"Early game: {kills:.1f} kills and assists before minute {EARLY} on average.")

    # ----- Dragons, heralds and Barons -----
    hunts = [(g, *review.objectives_taken(g)) for g in games if review.objectives_taken(g)]
    hunts = [h for h in hunts if h[3]]
    if len(hunts) >= 3:
        there = sum(h[1] for h in hunts) / sum(h[3] for h in hunts)
        wanted = mean(aim(h[0], "monsters") for h in hunts)
        if there < wanted * .85:
            low = sorted(hunts, key=lambda h: (h[1] / h[3], -h[3]))[:2]
            topic("objectives", (8 if role == "Jungle" else 4) + (wanted - there) * 30, [
                f"You were there for {there:.0%} of all dragons, heralds and Barons in these games. "
                + f"{real} are there for {wanted:.0%}.",
                f"That is {mean(h[1] for h in hunts):.1f} of {mean(h[3] for h in hunts):.1f} per game."],
                [f"{versus(g, champions)}: you were there for {mine} of {all_} dragons, heralds and Barons." for g, mine, _, all_ in low],
                max(1, round(mean(h[1] for h in hunts)) + 1))
        elif there >= wanted * 1.1:
            strengths.append(f"Objectives: you were there for {there:.0%} of all dragons, heralds and Barons.")

    # ----- Fights -----
    fights, wanted = mean(g["fights"] for g in games), target("fights", games)
    quiet = [g for g in games if g["fights"] < .4]
    if fights < wanted * .94 and quiet:
        low = sorted(quiet, key=lambda g: g["fights"])[:2]
        topic("fights", 6 + (wanted - fights) * 50, [
            f"You take part in {fights:.0%} of your team's kills. "
            + f"{real} take part in {wanted:.0%}.",
            f"You were below 40% in {len(quiet)} of {n} games."],
            [f"{versus(g, champions)}: {g['fights']:.0%} of your team's kills ({g['kills']}/{g['deaths']}/{g['assists']})." for g in low],
            min(max(50, round(wanted * 100)), round(fights * 100) + 10))
    elif fights >= wanted * 1.1:
        strengths.append(f"Fights: you take part in {fights:.0%} of your team's kills.")

    # ----- Damage -----
    hitters = [g for g in games if ai_score.weights_of(g["role"], ai_score.type_of(g["champion"]))["damage"] >= DAMAGE_COUNTS]
    if hitters:
        share, wanted = mean(g["damage_share"] for g in hitters), target("damage", hitters)
        if share < wanted * .88:
            low = sorted(hitters, key=lambda g: g["damage_share"] - aim(g, "damage"))[:2]
            topic("damage", 5 + (wanted - share) * 60, [
                f"You do {share:.0%} of your team's damage. "
                + f"{real} do {wanted:.0%}.",
                compare(lambda g: g["damage_share"] * 100, 0, "%") if len(hitters) == n else None],
                [f"{versus(g, champions)}: {g['damage_share']:.0%} of the team's damage." for g in low],
                round(100 * min(wanted, share + .04)))
        elif share >= wanted:
            strengths.append(f"Damage: {share:.0%} of your team's damage.")

    # ----- Vision -----
    ratio = mean(g["vision_min"] / aim(g, "vision") for g in games)
    if ratio < .85:
        low = sorted(games, key=lambda g: g["vision_min"] / aim(g, "vision"))[:2]
        topic("vision", 5 + (1 - ratio) * 12, [
            f"Your vision score is {mean(g['vision'] for g in games):.0f} per game. " + (compare(lambda g: g["vision"], 0) or ""),
            f"{real} get {mean(aim(g, 'vision') * g['minutes'] for g in games):.0f} in games this long.",
            f"You use {mean(g['control_wards'] for g in games):.1f} control wards per game."],
            [f"{versus(g, champions)}: vision score {g['vision']} in {g['minutes']:.0f} minutes, {g['control_wards']} control "
             f"ward{'' if g['control_wards'] == 1 else 's'}." for g in low],
            max(3, round(mean(g["control_wards"] for g in games)) + 1), STEPS["vision support"] if role == "Support" else None)
    elif ratio >= .95:
        strengths.append(f"Vision: a score of {mean(g['vision'] for g in games):.0f} per game, which is good for your roles.")

    topics.sort(key=lambda t: -t["size"])
    for t in topics:  # Show every champion tip only once.
        t["tips"] = [tip for tip in t["tips"] if not (tip in used or used.add(tip))]
    table = []
    for champion in sorted({g["champion"] for g in games}, key=lambda c: -sum(g["champion"] == c for g in games)):
        own = [g for g in games if g["champion"] == champion]
        table.append((champions.get(champion, {}).get("name", champion), len(own), f"{sum(g['win'] for g in own)}-{sum(not g['win'] for g in own)}",
                      f"{mean(g['score'] for g in own):.0f}", f"{mean(g['deaths'] for g in own):.1f}", f"{mean(g['farm_min'] for g in own):.1f}"))
    return {"games": n, "wins": len(wins), "score": mean(g["score"] for g in games), "topics": topics[:3], "all": topics,
            "later": [t["title"] for t in topics[3:]], "strengths": strengths, "champions": table}
