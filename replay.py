"""What to watch in the replay: the exact times of the moments that cost you most, and what to look at there.

League's own replay has a time line, so a time is all you need. Watching three moments takes a few minutes, a whole game half an hour.
"""

from match_history import PEOPLE
from review import count

MOST = 4
EARLIER = 25  # So many seconds before the moment the watching begins. Most mistakes happen before the fight.
CLOSE = 40  # Moments that are closer together than this are watched together.


def clock_of(seconds):
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


def groups(game):
    """Your bad moments, the ones that belong together in one list: [{"from", "to", "points", "moments"}, ...], the worst first."""
    bad = sorted((m for m in game.get("moments") or () if m["points"] < 0 and m["kind"] == "death"), key=lambda m: m["at"])
    found = []
    for m in bad:
        if found and m["at"] - found[-1]["to"] <= CLOSE:
            found[-1]["to"] = m["at"]
            found[-1]["points"] += m["points"]
            found[-1]["moments"].append(m)
        else:
            found.append({"from": max(0, m["at"] - EARLIER), "to": m["at"], "points": m["points"], "moments": [m]})
    return sorted(found, key=lambda f: f["points"])[:MOST]


def jungler_of(game):
    people = [dict(zip(PEOPLE, row)) for row in game["people"]]
    mine = people[game["me"]]["team"]
    return next((p["champion"] for p in people if p["team"] != mine and p["role"] == "Jungle"), None)


def questions(game, group, names):
    """What to look at in these moments, made from what happened there. At most three."""
    found, first = [], group["moments"][0]
    detail = min(game.get("death_details") or (), key=lambda d: abs(d["minute"] * 60 - first["at"]), default=None)
    close = detail and abs(detail["minute"] * 60 - first["at"]) < 10
    jungler, minute = jungler_of(game), first["at"] / 60
    if close and detail["jungler"] and jungler and minute < 20 and game["role"] != "Jungle":
        found.append(f"Where was {names(jungler)} seen last, and did you have a ward on that side?")
    if first["fight"]:
        found.append("Where did you stand when the fight began, and who could reach you?")
    elif first["n"] == 1:
        found.append("Compare health, levels and cooldowns before it begins. Was it a fight you could win?")
    elif first["n"]:
        found.append(f"How many of the {first['n']} enemies did you see on the map before, and how far away was your team?")
    else:
        found.append("Did you stay under the tower or at the monster one hit too long?")
    if first.get("gold"):
        found.append(f"You had {first['gold']} shutdown gold on you. Was it worth the risk?")
    if first["cost"]:
        found.append("What was up on the map at this moment? They took it while you were dead.")
    if len(group["moments"]) > 1:
        found.append("You died again right after. What did you do first when you were back?")
    return found[:3]


def first_back(game, names):
    """Your first back next to the one of your opponent: (seconds, words, question), or None."""
    mine, theirs = game.get("back"), game.get("rival_back")
    if not mine or not theirs or not game.get("rival"):
        return None
    rival, gap = names(game["rival"]["champion"]), theirs["gold"] - mine["gold"]
    began = f"You died and shopped at {clock_of(mine['at'])} with" if mine["died"] else f"You went back at {clock_of(mine['at'])} with"
    text = f"{began} {mine['gold']:,} gold. {rival}: {clock_of(theirs['at'])} with {theirs['gold']:,} gold."
    if mine["died"]:
        question = "Without this death, when would have been a good moment to go back?"
    elif gap > 150:
        question = "Was the wave in their tower when you left?"
    else:
        question = "This was a good back. Look at where the wave was, and do it again like that."
    return max(0, mine["at"] - EARLIER), text, question


def best(game):
    """The moment that helped your team most, to do it again."""
    return max((m for m in game.get("moments") or () if m["points"] >= 2 and m["kind"] in ("kill", "assist", "monster", "building")),
               key=lambda m: m["points"], default=None)


def as_text(game, names):
    """The times to copy, for a note next to the replay."""
    lines = [f"{names(game['champion'])}, {'won' if game['win'] else 'lost'}, {game['kills']}/{game['deaths']}/{game['assists']}"]
    for group in sorted(groups(game), key=lambda f: f["from"]):
        lines.append(f"{clock_of(group['from'])} to {clock_of(group['to'] + 5)}: {questions(game, group, names)[0]}")
    return "\n".join(lines)


def summary(game):
    some = groups(game)
    seconds = sum(f["to"] - f["from"] + 5 for f in some)
    return f"{count(len(some), 'moment')}, {clock_of(seconds)} minutes of the {clock_of(game.get('seconds') or game['minutes'] * 60)} game" if some else ""
