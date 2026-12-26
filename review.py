"""The review of one finished game: what was good, what was bad and what to improve, with the real numbers of the game.

Every role and type of champion is judged by its own job. An area is good when at least 65 of 100 real players with the same
role and type did worse, and bad when at most 35 did (ai_score.py). The most important ones for your role come first.
"""

import ai_score
from match_history import EARLY, LAST_FIGHT, LEAD, clock, my_numbers

GOOD, BAD = 65, 35
YOUR_JOB = 5  # Areas that count less than this for your role and type are not mentioned.

# How to do better. The first one that fits is taken: role and type, then the role alone, then the type alone, then for everyone.
TIPS = {
    "alive": {
        ("", "tank"): "Go in only when your team is close enough to follow. A tank who starts a fight alone just dies first.",
        ("", "fighter"): "Wait until the enemy has used their crowd control, then go in. Leave when your health drops below a third.",
        ("", "assassin"): "Go in after the enemy has used their crowd control, and keep one ability to get out again.",
        ("", "enchanter"): "Stay next to your carry, behind your front line. You help more by living than with one more spell.",
        ("", ""): "Stand behind your front line and hit whoever is closest. Step back as soon as an enemy can reach you."},
    "fights": {
        ("Jungle", ""): "Look at the lanes after every camp. An enemy who stands far forward is your next gank.",
        ("Support", ""): "When your lane is quiet or your carry goes home, walk to mid or go with your jungler.",
        ("", ""): "Push your wave first, then move to your team before the next dragon or Baron fight."},
    "damage": {
        ("", "assassin"): "Hit twice in a fight: burst one enemy, step out, wait for your cooldowns and go in again.",
        ("", "fighter"): "Stay in the fight longer: hit the closest enemy instead of running past their team.",
        ("", "tank"): "Stay close to the enemy carries, so your abilities hit more than one of them.",
        ("", ""): "Hit whoever you can reach safely. One more round of damage is worth more than waiting for the perfect target."},
    "income": {
        ("Jungle", ""): "Clear your camps on the way to every gank. Camps that stand around are gold you do not get.",
        ("Support", ""): "Finish your support item early and take part in more kills. Most of your gold comes from there.",
        ("", ""): "Go home right after you push a wave into the enemy tower, and take a side wave after every fight."},
    "objectives": {
        ("Jungle", ""): "Be at the next dragon or Baron before it appears, with the camps on that side cleared and Smite ready.",
        ("", ""): "After a won fight, take something with your team: a dragon, Baron or a tower."},
    "vision": {
        ("Jungle", ""): "Place a control ward at the pit before you fight for a dragon or Baron, and clear the enemy wards there.",
        ("", ""): "Buy a control ward every time you go home, and use your trinket as soon as it is ready."},
    "early": {
        ("Jungle", ""): "After your first clear, gank the lane where the enemy stands closest to your side. Then take the next camps.",
        ("Support", ""): "Trade when your carry can hit too, and go with your jungler when he comes to the river.",
        ("", ""): "Trade only when their main ability is down. When you are behind, stop fighting and farm until your first item."},
    "front": {("", ""): "Stand in front of your carries in every fight, so the enemy has to hit you first."},
    "control": {("", ""): "Keep your crowd control for their strongest player, or for whoever jumps on your carry."},
    "help": {("", ""): "Shield and heal the one who is being hit right now, not somebody who is still healthy."},
}


def tip(area, role, kind):
    tips = TIPS[area]
    return next(tips[key] for key in ((role, kind), (role, ""), ("", kind), ("", "")) if key in tips)


def count(n, one, many=None):
    """1 dragon, 2 dragons."""
    return f"{n} {one if n == 1 else many or one + 's'}"


def times(n):
    return {1: "once", 2: "twice"}.get(n, f"{n} times")


def join(words):
    return words[0] if len(words) == 1 else f"{', '.join(words[:-1])} and {words[-1]}"


def taken(game):
    """What you helped to take, in words: "3 dragons, 1 Baron and 2 towers". Empty without anything."""
    names = (("dragons", "dragon", None), ("heralds", "Rift Herald", None), ("barons", "Baron", None), ("grubs", "Void Grub", None),
             ("towers", "tower", None))
    found = game.get("objectives") or {}
    words = [count(found[part][0], one, many) for part, one, many in names if found.get(part, [0])[0]]
    return join(words) if words else ""


def objectives_taken(game):
    """How many dragons, heralds and Barons you helped to take, your team took, and there were. None when it is not known."""
    found = game.get("objectives") or {}
    if not found:
        return None
    rows = [found[part] for part in ("dragons", "heralds", "barons")]
    mine, ours, theirs = (sum(row[n] for row in rows) for n in range(3))
    return mine, ours, ours + theirs


def worst_minutes(deaths):
    """The ten minutes with the most deaths, when most of them happened there: (how many, first, last)."""
    best = max(((sum(start <= d <= start + 10 for d in deaths), start) for start in deaths), default=(0, 0))
    inside = [d for d in deaths if best[1] <= d <= best[1] + 10]
    return (len(inside), inside[0], inside[-1]) if 3 <= len(inside) < len(deaths) and len(inside) >= .6 * len(deaths) else None


def review(game, champions):
    """Return {"good", "bad", "improve"}: short sentences, the most important ones first."""
    good, bad, improve = [], [], []
    minutes, role, kind = game["minutes"], game["role"] or "Mid", ai_score.type_of(game["champion"])
    areas = {area: (percent, weight) for area, percent, weight in game.get("areas") or [] if weight >= YOUR_JOB}
    group = ai_score.group_of(role, game["champion"], game["aram"])
    target = ai_score.target_of(role, game["champion"]) if game["role"] else group
    who, usual = target.who, target.means  # Real players one rank above you, or our own averages.
    mine = my_numbers(game)
    points = group.points(mine)

    def praise(size, text):
        good.append((size, text))

    def problem(size, name, text, advice):
        bad.append((size, text))
        improve.append((size, name, advice))

    def size_of(area):
        percent, weight = areas.get(area, (50, 0))
        return abs(percent - 50) * weight / 50

    def state(area):
        """1 when it was good, -1 when it was bad, together with the number that shows it best."""
        percent = areas.get(area, (50, 0))[0]
        parts = [part for part in ai_score.parts_of(area, role) if part in points]
        if not parts or BAD < percent < GOOD:
            return 0, None
        return (1, max(parts, key=points.get)) if percent >= GOOD else (-1, min(parts, key=points.get))

    def others(part, words, factor=1, form="{:.1f}"):
        """What the others reach, when it is really better than what you did."""
        if not who or part not in usual or (usual[part] > mine[part]) == (part in ai_score.LESS_IS_BETTER):
            return ""
        return f" {who[0].upper()}{who[1:]} {words.replace('#', form.format(usual[part] * factor))}."

    # Staying alive
    deaths, sign = game["deaths"], state("alive")[0]
    early = [d for d in game["deaths_at"] if d <= 10] if game["role"] else []
    if deaths <= 2:
        praise(max(8, size_of("alive")), f"You died only {times(deaths)}." if deaths else "You did not die at all.")
    elif sign < 0:
        most = worst_minutes(game["deaths_at"])
        problem(size_of("alive") + 4, "alive", f"You died {deaths} times in {minutes:.0f} minutes"
                + (f", {most[0]} of them between {clock(most[1])} and {clock(most[2])}." if most else ".")
                + others("deaths", "die # times in a game this long", minutes / 10), tip("alive", role, kind))
    if len(early) >= 2:
        problem(8 + len(early), "early deaths", f"You died {times(len(early))} in the first 10 minutes ({', '.join(clock(d) for d in early)}).",
                "Play safer early: place a ward before you push, and give up a few minions instead of dying.")

    # Kills and assists
    sign, part = state("fights")
    if sign:
        text = f"{game['fights']:.0%} of your team's kills" if part == "fights" else \
            f"{count(game['kills'] + game['assists'], 'kill or assist', 'kills and assists')} in {minutes:.0f} minutes"
        verb = "You took part in" if part == "fights" else "You had"
        if sign > 0:
            praise(size_of("fights"), f"{verb} {text}: {count(game['kills'], 'kill')} and {count(game['assists'], 'assist')}."
                   if part == "fights" else f"{verb} {text}.")
        else:
            problem(size_of("fights"), "fights", f"{verb} only {text}." + (
                others("fights", "take part in #", form="{:.0%}") if part == "fights" else
                others("takedowns", "have # in a game this long", minutes / 10)), tip("fights", role, kind))

    # Damage, for everyone whose job it is
    sign = state("damage")[0]
    if sign and areas["damage"][1] >= 10:
        text = f"{game['damage_share']:.0%} of your team's damage"
        if sign > 0:
            praise(size_of("damage"), f"You did {text}.")
        else:
            problem(size_of("damage"), "damage", f"You did {text}." + others("damage", "do #", form="{:.0%}"), tip("damage", role, kind))

    if game["role"]:
        # Farm, gold and XP
        sign, part = state("income")
        if sign:
            text = {"farm": f"{game['farm']} CS, {game['farm_min']:.1f} per minute", "gold": f"{game['gold_min']:.0f} gold per minute",
                    "xp": f"{mine.get('xp', 0):.0f} XP per minute"}[part]
            if sign > 0:
                praise(size_of("income"), {"farm": f"Strong farm: {text}.", "gold": f"Good income: {text}.", "xp": f"You leveled fast: {text}."}[part])
            else:
                missing = round((usual["farm"] - game["farm_min"]) * minutes)
                problem(size_of("income"), "farm", {"farm": f"Low farm: {text}.", "gold": f"Low income: {text}.", "xp": f"Slow levels: {text}."}[part]
                        + others(part, "get #", form="{:.1f}" if part == "farm" else "{:.0f}"), tip("income", role, kind)
                        + (f" At {usual['farm']:.1f} CS per minute you would have had {missing} more." if part == "farm" and missing > 0 else ""))

        # Objectives
        there, things = objectives_taken(game), taken(game)
        sign, part = state("objectives") if there else (0, None)
        if sign > 0 and things:
            praise(size_of("objectives"), f"Objectives: you helped to take {things}.")
        elif sign < 0:
            towers = game["objectives"]["towers"][0]
            text = (f"You were there for {there[0] or 'none'} of the {there[2]} dragons, heralds and Barons in this game."
                    + others("monsters", "are there for #", form="{:.0%}") if part == "monsters" and there[2] else
                    (f"You helped to take only {count(towers, 'tower')}." if towers else "You did not help to take a tower.")
                    + others("towers", "take # in a game this long", minutes / 10))
            problem(size_of("objectives"), "objectives", text, tip("objectives", role, kind))
        if game.get("stolen"):
            praise(9, f"You stole {count(game['stolen'], 'big monster')} from the enemy.")

        # Vision
        sign, part = state("vision")
        wards = count(game["control_wards"], "control ward")
        cleared = f", {count(game['cleared'], 'enemy ward')} cleared" if game.get("cleared") else ""
        if sign > 0:
            praise(size_of("vision"), f"Good vision: score {game['vision']} ({wards}{cleared}).")
        elif sign < 0:
            problem(size_of("vision"), "vision", f"Low vision: score {game['vision']} ({wards}{cleared})." + (
                others("wards", "use # control wards in a game this long", minutes / 10) if part == "wards" else
                others("vision", "get # in a game this long", minutes, "{:.0f}")), tip("vision", role, kind))

        # The first minutes
        rival = champions.get(game["rival"]["champion"], {}).get("name", "your opponent") if game["rival"] else None
        minute = LEAD if str(LEAD) in game["lead"] else 10
        lead, words = game["lead"].get(str(minute)), None
        if lead and rival:
            words = f"{abs(lead['gold']):,} gold" + (f" and {abs(lead['farm'])} CS" if role != "Support" and lead["farm"]
                                                     and (lead["gold"] >= 0) == (lead["farm"] >= 0) else "")
        where = game.get("early_where") or {}
        kills, share = sum(where.values()), points.get("early", .5) if role in ("Jungle", "Support") else .5
        if 100 * share >= GOOD and kills >= 2:
            places = join([f"{n} {r.lower()}" for r, n in sorted(where.items(), key=lambda t: -t[1])])
            praise(max(6, size_of("early")), f"Strong start: {kills} kills and assists in the first {EARLY} minutes ({places}).")
        elif 100 * share <= BAD:
            problem(max(5, size_of("early")), "early", f"Quiet start: {count(kills, 'kill or assist', 'kills and assists')} in the first {EARLY} "
                    "minutes." + others("early", "have #"), tip("early", role, kind))
        if words and lead["gold"] >= 500:
            praise(max(6, size_of("early")), f"You were ahead of {rival} by {words} at {minute} minutes.")
        elif words and lead["gold"] <= -500 and role != "Support":
            problem(max(6, size_of("early")), "lane", f"You were behind {rival} by {words} at {minute} minutes.", tip("early", role, kind))
        first = game["first_item"]
        if first and role != "Support":
            if first["minute"] <= 11.5:
                praise(3, f"Fast first item: {first['name']} at {clock(first['minute'])}.")
            elif first["minute"] >= 16:
                problem(3, "first item", f"Late first item: {first['name']} at {clock(first['minute'])}.",
                        "Finish one item before you buy parts for the next one.")

        # The last fight
        fight = game.get("last_fight")
        if game["win"] and fight and fight[1] >= 3 and fight[0] >= 2 and fight[0] >= fight[1] / 2:
            praise(7, f"You helped to win the last fight: {fight[0]} of your team's {fight[1]} kills in the last {LAST_FIGHT} minutes.")

    # The special jobs
    for area, praised, blamed, words, factor, form in (
            ("front", "Front line: you took # of all damage on your team.", "You took only # of all damage on your team.", "take #", 1, "{:.0%}"),
            ("control", "Crowd control: you held enemies for # seconds.", "You held enemies in crowd control for only # seconds.",
             "reach # in a game this long", minutes, "{:.0f}"),
            ("help", "You healed and shielded your team for #.", "You healed and shielded your team for only #.",
             "reach # in a game this long", minutes, "{:,.0f}")):
        sign = state(area)[0]
        if sign:
            text = (praised if sign > 0 else blamed).replace("#", form.format(game[area]))
            if sign > 0:
                praise(size_of(area), text)
            else:
                problem(size_of(area), area, text + others(area, words, factor, form), tip(area, role, kind))

    for some in (good, bad, improve):
        some.sort(key=lambda t: -t[0])
    names = {name for _, name, _ in improve}
    return {"good": [t for _, t in good][:5], "bad": [t for _, t in bad][:5],
            "improve": [t for _, name, t in improve if not (name == "early deaths" and "alive" in names)
                        and not (name == "lane" and "early" in names)][:4]}
