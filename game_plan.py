"""Your plan for the match, on one screen: your opponent, what to look out for, what you build first, your goal and what went wrong last time.

Champ select shows it as soon as your champion is locked in. It stays while the match loads, and until minute 1:30 of the match.
"""

import time

import champ_select
import early_buys
import item_logic
import match_coach
import matchups
from look import COLORS
from parts import MARGIN
from review import count, review

KEEP = 5 * 60  # Seconds after champ select. After that the match never began, because somebody left.
ART = 640
STARTS = 20  # So many real players of the champion are needed to show what they start with.


def remember(app, key, role, rival, others):
    """Called by champ select with every change, so the plan is still there when champ select is gone."""
    if not app.use_sample:
        app.before = {"key": key, "role": role, "rival": rival, "others": others, "at": time.time()}


def waiting_for(app):
    """The plan of the match that is loading now, or None."""
    found = app.before
    return found if found and not app.use_sample and app.champions and time.time() - found["at"] < KEEP else None


def last_lesson(games, key, role, rival, champions):
    """(words, what to do better) from your last game with this champion, best against the same opponent. None without one."""
    same = [g for g in games if g["champion"] == key and g["role"] == role]
    met = [g for g in same if g.get("rival") and g["rival"]["champion"] == rival]
    if not same:
        return None
    game = (met or same)[0]
    improve = review(game, champions)["improve"]
    words = f"{'Won' if game['win'] else 'Lost'} {game['kills']}/{game['deaths']}/{game['assists']}" + (
        f" against {champions[rival]['name']}" if met else "")
    return words, improve[0] if improve else "Play like this again."


def page(b, app, found):
    """The whole page while the match loads."""
    x, wide = b.column()
    b.picture(b.width - ART, 0, "art", found["key"], ART, high=240)
    b.put(x, 62, "Your plan", "hero")
    b.put(x, 90, "Your match is loading. What to build next appears here by itself when it begins.", "body", "quiet")
    return paint(b, app, x, 128, wide, found) + MARGIN


def paint(b, app, x, y, wide, found):
    """The plan itself. Returns where it ends."""
    champions, items = app.champions, app.info["items"]
    key, role, rival = found["key"], found["role"], found["rival"]
    me, start = champions[key]["name"], b.mark()
    top, edge = y, x + 24
    # Who plays against whom
    b.champion(edge, y + 20, key, 54, ring=COLORS["gold"])
    if rival:
        b.champion(edge + 46, y + 20, rival, 54, ring=COLORS["loss"])
    left = edge + (120 if rival else 74)
    b.put(left, y + 46, f"{me} against {champions[rival]['name']}" if rival else f"{me}, {role or 'no role yet'}", "page")
    if rival:
        games, wins = app.lanes_of(role).get((key, rival), (0, 0))
        own = [g for g in app.games if g["champion"] == key and g.get("rival") and g["rival"]["champion"] == rival and g["role"] == role]
        text = f"{me} won {wins} of {count(games, 'real game')}. " if games else "No real game of this yet. "
        text += f"You won {sum(g['win'] for g in own)} of your {len(own)}." if own else "You did not play this yet."
        if 0 < games < matchups.ENOUGH:
            text += " That is too few to count on."
    else:
        text = "Your opponent is not known yet."
    b.put(left, y + 68, text, "small", "quiet", width=wide - left + x - 24)
    y += 96
    b.line(edge, y, x + wide - 24, y)
    y += 16
    half = (wide - 48 - 36) / 2
    # On the left: the lane
    a = y
    if rival:
        b.put(edge, a + 14, "Look out for", "strong", "loss")
        a += 26
        for line in matchups.look_out(rival, champions)[:3]:
            b.icon(edge, a + 2, "close", "loss", 16)
            a = b.write(edge + 26, a, line, "body", "text", half - 26) + 8
        facts = champ_select.against(key, rival, role, champions, app.lanes_of(role), app.games)
        if facts["good"]:
            a += 6
            b.put(edge, a + 14, "Good for you", "strong", "win")
            a += 26
            for line in facts["good"][:2]:
                b.icon(edge, a + 2, "check", "win", 16)
                a = b.write(edge + 26, a, line[0].upper() + line[1:] + ("" if line.endswith(".") else "."), "body", "text", half - 26) + 8
    else:
        a = b.write(edge, a, "As soon as you click your opponent, you see here what to look out for.", "body", "quiet", half) + 8
    # On the right: items, goal and last time
    right, c = edge + half + 36, y
    plan = item_logic.plan_against(key, role, rival, found["others"], items, app.info["champions"], app.real_games_of(key, None)[0]) if role else None
    if plan:
        b.put(right, c + 14, "You build first", "strong", "gold")
        place, c = right, c + 26
        for part in ("first", "boots"):
            for item, why in plan[part][:1]:
                info = items[str(item)]
                b.picture(place, c, "item", item, 38, tip=f"{info['name']}, {info['gold']:,} gold. {why}")
                b.put(place + 48, c + 17, info["name"], "strong", width=half / 2 - 58)
                b.put(place + 48, c + 34, f"{info['gold']:,} gold", "small", "quiet")
                place += half / 2
        c += 54
    begin = early_buys.starts(app.backs_of(key, role)[0]) if role else []
    if begin and begin[0][3] >= STARTS:
        some, n, won, whole = begin[0]
        b.put(right, c + 14, "You start with", "strong", "gold")
        for place, item in enumerate(i for i in some if str(i) in items):
            b.picture(right + 44 * place, c + 26, "item", item, 38, tip=items[str(item)]["name"])
        b.put(right + 44 * len(some) + 10, c + 49, f"{n} of {whole} real {me} players, {won} won", "small", "quiet", width=half - 44 * len(some) - 10)
        c += 76
    goal = app.settings["goal"]
    if goal:
        b.put(right, c + 14, "Your goal", "strong", "gold")
        b.icon(right, c + 26, "goal", "gold", 16)
        c = b.write(right + 26, c + 24, match_coach.goal_text(goal, start=True), "body", "text", half - 26) + 12
    lesson = last_lesson(app.games, key, role, rival, champions)
    if lesson:
        words, better = lesson
        end = b.put(right, c + 14, f"Last time with {me}", "strong", "title")
        b.put(end + 10, c + 14, words, "small", "quiet", width=right + half - end - 10)
        c = b.write(right, c + 24, better, "body", "text", half) + 8
    end = max(a, c) + 12
    b.card(x, top, wide, end - top, 14, "panel", under=start)
    return end
