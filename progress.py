"""Progress report: after every 5 games the app compares them with the 5 games before.

Which games belong together is saved in progress.json, so old reports never change their games. Everything else is worked out
from the match history. Only games on Summoner's Rift count.
The numbers are shown as they are. Whether one got better is decided fairly: by how many of 100 real players with the same role
and type of champion did worse (ai_score.py). So 5 CS per minute less as a support does not count as a step back.
"""

import json
from pathlib import Path

import ai_score
import match_coach
import review
from game_story import EARLY, LEAD
from match_coach import plain
from match_history import load_ranks, my_numbers, signed, write_file

SAVE_FILE = Path(__file__).resolve().parent / "progress.json"
GAMES = 5
STEP = 5  # From so many points of difference on, a number got better or worse.
CLEARLY_MORE = 3

# The name, the number in ai_score.py, and how it is written.
ROWS = (("Plus and minus per game", "impact", "{:+.1f}"),
        ("CS per minute", "farm", "{:.1f}"), ("Gold per minute", "gold", "{:.0f}"), ("XP per minute", "xp", "{:.0f}"),
        (f"Gold lead at minute {LEAD}", "lead", "{:+,.0f}"), (f"XP lead at minute {LEAD}", "xp_lead", "{:+,.0f}"),
        (f"CS lead at minute {LEAD}", "cs_lead", "{:+.0f}"), ("Levels ahead of your opponent", "level_lead", "{:+.1f}"),
        ("1v1 kills minus 1v1 deaths", "solo", "{:+.1f}"),
        (f"Kills and assists before minute {EARLY}", "early", "{:.1f}"), ("Deaths per game", "deaths", "{:.1f}"),
        ("Part of the team's kills", "fights", "{:.0%}"), ("Team fights you were part of", "fight_there", "{:.0%}"), ("Share of the team's damage", "damage", "{:.0%}"),
        ("There for dragons and Barons", "monsters", "{:.0%}"), ("Vision score per minute", "vision", "{:.2f}"))
SHOWN_AS = {"deaths": "deaths_game"}  # Judged per minute, but shown per game.


# ---------- Which games belong together ----------

def load():
    try:
        saved = json.loads(SAVE_FILE.read_text(encoding="utf-8"))
        return {"blocks": [[int(i) for i in block] for block in saved["blocks"]], "seen": int(saved["seen"])}
    except (OSError, ValueError, KeyError, TypeError):
        return {"blocks": [], "seen": 0}


def save(saved):
    try:
        write_file(SAVE_FILE, json.dumps(saved))
    except OSError:
        pass  # It is saved with the next report.


def counted(games):
    """The games that count, the oldest one first."""
    return sorted((g for g in games if g["role"]), key=lambda g: g["when"])


def update(saved, games):
    """Put every 5 new games together. Returns True when there is a new report."""
    games = counted(games)
    if saved["blocks"]:
        times = {g["id"]: g["when"] for g in games}
        last = max((times[i] for i in saved["blocks"][-1] if i in times), default=None)
        used = {i for block in saved["blocks"] for i in block}
        new = [g for g in games if g["id"] not in used and last is not None and g["when"] > last]
        if last is None:  # None of the last games is saved any more. Go on with the ones that are.
            new = games
    else:
        new = games[len(games) % GAMES:]  # Your newest 5 games are the first report you see.
    blocks = [[g["id"] for g in new[n:n + GAMES]] for n in range(0, len(new) - GAMES + 1, GAMES)]
    saved["blocks"] += blocks
    return bool(blocks)


def waiting(saved, games):
    """How many of the next 5 games are played already."""
    if not saved["blocks"]:
        return len(counted(games))
    times = {g["id"]: g["when"] for g in games}
    last = max((times[i] for i in saved["blocks"][-1] if i in times), default=0)
    used = {i for block in saved["blocks"] for i in block}
    return sum(g["when"] > last and g["id"] not in used for g in counted(games)) % GAMES


def ready(saved, games):
    """All reports that can be shown: [(number, the 5 games), ...], the oldest one first."""
    known = {g["id"]: g for g in games}
    return [(n, [known[i] for i in block]) for n, block in enumerate(saved["blocks"], 1) if all(i in known for i in block)]


# ---------- One report ----------

def mean(values):
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


def end_of(game):
    return game["when"] + (game.get("seconds") or game["minutes"] * 60) * 1000


def rank_change(games):
    """Your rank before and after these games: {"before", "after", "change"}. None when the app did not see it."""
    ranked = [g for g in games if g["mode"] in ("Ranked Solo", "Ranked Flex")]
    if not ranked or len({g["mode"] for g in ranked}) > 1:
        return None
    row = load_ranks()[ranked[0]["mode"]]
    before = next((r for r in reversed(row) if r["from"] <= ranked[0]["when"]), None)
    after = next((r for r in row if r["from"] >= end_of(ranked[-1])), None)
    if not before or not after:
        return None
    return {"before": before["rank"], "after": after["rank"], "change": after["points"] - before["points"]}


def study(games):
    """The averages of these games, as they are and as points from 0 to 100."""
    numbers = [my_numbers(g) for g in games]
    points = [ai_score.group_of(g["role"], g["champion"]).points(found, g["champion"], (g.get("rival") or {}).get("champion"))
              for g, found in zip(games, numbers)]
    return ({part: mean(n.get(part) for n in numbers) for part in {p for n in numbers for p in n}},
            {part: 100 * mean(p.get(part) for p in points) for part in {q for p in points for q in p}})


# What you can work on, and the goal that belongs to it. Gold, XP and leads only show what comes out in the end.
WORK_ON = {"farm": "farm", "deaths": "deaths", "early": "early", "fights": "fights", "fight_there": "fights", "damage": "damage", "monsters": "objectives",
           "vision": "vision", "cs_lead": "lane", "solo": "lane"}
RESULTS = {"lead": "lane", "xp_lead": "lane", "level_lead": "lane", "gold": "farm", "xp": "farm"}
WORK_WEAK = 45  # A number that did not get worse is only worth working on below this many points.


def next_step(found):
    """What to work on next: {"row", "topic", "aim", "tip", "worse"}, or None when nothing is weak.

    Not simply the number that fell the most: it has to be something you can change yourself, it counts more when it matters for your
    role, and a number that is still strong can wait. A number that only moved because you played another role never counts.
    """
    games = found["games"]
    roles = [g["role"] for g in games]
    role = max(sorted(set(roles)), key=roles.count)
    own = [g for g in games if g["role"] == role]
    kind = match_coach.main_type(own)
    weights, area_of = ai_score.weights_of(role, kind), {part: area for area, (_, parts) in ai_score.AREAS.items() for part in parts}
    before = [g["role"] for g in found["before"] or ()]
    moved = not before or max(sorted(set(before)), key=before.count) == role  # The same role as before, so the change means something.

    def size(r):
        drop = max(0, -(r["change"] or 0)) if moved and not r["for_role"] else 0
        return (drop + 1.2 * max(0, 50 - r["to"])) * (4 + weights[area_of[r["part"]]])

    for some, fitting in ((WORK_ON, True), (RESULTS, False)):
        rows = [r for r in found["rows"] if r.get("part") in some and r["to"] is not None and r["to"] < 60
                and (r["to"] < WORK_WEAK or moved and r["state"] == -1 and not r["for_role"])
                and not (r["part"] == "early" and role not in ("Jungle", "Support")) and not (r["part"] == "solo" and role in ("Jungle", "Support"))]
        if rows:
            best = max(rows, key=size)
            topic = some[best["part"]]
            return {"row": best, "topic": topic, "aim": match_coach.default_aim(topic, own), "worse": best["state"] == -1 and not best["for_role"],
                    "tip": review.tip(area_of[best["part"]], role, kind)}
    return None


def report(number, now, before):
    """Everything about one report. before is None for the very first one."""
    mine, points = study(now)
    old, old_points = study(before) if before else ({}, {})
    rows = [row("AI score", "{:.0f}", mean(g["score"] for g in before) if before else None, mean(g["score"] for g in now),
                mean(g["score"] for g in before) if before else None, mean(g["score"] for g in now))]
    for name, part, form in ROWS:
        shown = SHOWN_AS.get(part, part)
        if part in ("farm", "cs_lead") and all(g["role"] == "Support" for g in now) or mine.get(shown) is None:
            continue
        rows.append({**row(name, form, old.get(shown), mine[shown], old_points.get(part), points.get(part), part in ai_score.LESS_IS_BETTER), "part": part})
    judged = [r for r in rows[1:] if r["state"] is not None]
    return {
        "number": number, "games": now, "before": before, "rows": rows, "wins": sum(g["win"] for g in now),
        "wins_before": sum(g["win"] for g in before) if before else None, "rank": rank_change(now), "score": rows[0],
        "better": [r for r in judged if r["state"] > 0], "worse": [r for r in judged if r["state"] < 0], "judged": len(judged),
        "for_role": any(r["for_role"] for r in rows)}


def row(name, form, old, new, old_points, points, less=False):
    """One line of the report. state: 1 better, 0 the same, -1 worse, None when there is nothing to compare with.

    for_role: the number itself did not move this way. It only got better or worse next to others in the roles you played.
    """
    known = None not in (old, new, old_points, points)
    change = points - old_points if known else None
    state = None if change is None else 1 if change >= STEP else -1 if change <= -STEP else 0
    before, now = plain(form, old) if old is not None else "-", plain(form, new)
    moved = 0 if not known or before == now else 1 if (new > old) != less else -1
    return {"name": name, "before": before, "now": now, "from": old_points, "to": points, "change": change, "state": state,
            "for_role": bool(state) and moved != state}


def verdict(found):
    """The report in a few words: (title, color, one sentence)."""
    score = found["score"]
    if score["state"] is None:
        return "Your first report", "title", "From the next 5 games on you see here what got better and what got worse."
    better, worse = len(found["better"]), len(found["worse"])
    if score["state"]:
        title, color = ("You got better", "win") if score["state"] > 0 else ("You got worse", "loss")
    elif abs(better - worse) >= CLEARLY_MORE:  # The score hardly moved, but the numbers behind it did.
        title, color = ("A little better", "win") if better > worse else ("A little worse", "loss")
    else:
        title, color = "About the same", "title"
    change = f"went from {score['before']} to {score['now']}" if score["before"] != score["now"] else f"stayed at {score['now']}"
    return title, color, f"Your average AI score {change}. Of {found['judged']} numbers, {better} got better and {worse} got worse."


def headline(found):
    """One line for a message, for example right after your fifth game."""
    title, _, _ = verdict(found)
    rank = found["rank"]
    return title + (f", {signed(rank['change'])} LP" if rank else "")
