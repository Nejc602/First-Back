"""The review of one finished game: what was good, what was bad and what to improve, with the real numbers of the game.

Every role and type of champion is judged by its own job. An area is good when at least 65 of 100 real players with the same
role and type did worse, and bad when at most 35 did (ai_score.py). The most important ones for your role come first, and every
sentence is about the number that stood out most in its area.
"""

import ai_score
from game_story import LANES_BEGIN, LEAD
from match_history import LAST_FIGHT, clock, lane_deaths, my_numbers, my_row

GOOD, BAD = 65, 35
YOUR_JOB = 4  # Areas that count less than this for your role and type are not mentioned.

# How to do better. The first one that fits is taken: role and type, then the role alone, then the type alone, then for everyone.
TIPS = {
    "impact": {
        ("Support", ""): "Before every fight ask what your team gets when it wins. No tower, dragon or Baron near you? Then stay with your carry.",
        ("Jungle", ""): "Trade your deaths for something: only take a risky fight when a dragon, Baron or tower is open right after it.",
        ("", ""): "Before every fight ask what you get when you win it. No tower, dragon or Baron near you? Then farm instead."},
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
    "teamfights": {
        ("", "tank"): "Wait for your team before you go in, and go in first when they are there.",
        ("", "assassin"): "Come from the side after the fight has started. Going in first is the job of your front line.",
        ("", ""): "Be with your team half a minute before the next dragon or Baron, and never be the first one the enemy can hit."},
    "income": {
        ("Jungle", ""): "Clear your camps on the way to every gank. Camps that stand around are gold you do not get.",
        ("Support", ""): "Finish your support item early and take part in more kills. Most of your gold comes from there.",
        ("", ""): "Go home right after you push a wave into the enemy tower, and take a side wave after every fight."},
    "rival": {
        ("Jungle", ""): "When the enemy jungler shows on one side of the map, take the camps, the crab or the dragon on the other side.",
        ("Support", ""): "Walk up when your opponent has used their main ability. That is when you win the lane.",
        ("", ""): "Hit your opponent every time they step up for a last hit, and stand between them and the wave when they are weak."},
    "early": {
        ("Jungle", ""): "After your first clear, gank the lane where the enemy stands closest to your side. Then take the next camps.",
        ("Support", ""): "Trade when your carry can hit too, and go with your jungler when he comes to the river.",
        ("", ""): "Trade only when their main ability is down. When you are behind, stop fighting and farm until your first item."},
    "late": {
        ("", ""): "After minute 15 take the next free wave before you group, and walk to the next dragon or Baron together with your team."},
    "monsters": {
        ("Jungle", ""): "Be at the next dragon or Baron before it appears, with the camps on that side cleared and Smite ready.",
        ("", ""): "Push your wave and go home a minute before the next dragon or Baron, so you are there with full health and gold spent."},
    "towers": {
        ("Jungle", ""): "After a good gank stay for a moment and hit the tower with your laner. Every plate is 120 gold.",
        ("", ""): "After every won fight hit the closest tower before you go home. Every plate is 120 gold."},
    "vision": {
        ("Jungle", ""): "Place a control ward at the pit before you fight for a dragon or Baron, and clear the enemy wards there.",
        ("", ""): "Buy a control ward every time you go home, and use your trinket as soon as it is ready."},
    "front": {("", ""): "Stand in front of your carries in every fight, so the enemy has to hit you first."},
    "control": {("", ""): "Keep your crowd control for their strongest player, or for whoever jumps on your carry."},
    "help": {("", ""): "Shield and heal the one who is being hit right now, not somebody who is still healthy."},
    "skill": {("", ""): "Move sideways while you wait for their next ability, and use yours when the enemy cannot step aside."},
}

# One sentence for every number: when it was good, and when it was bad. {you} is your number, {rival} your opponent, {abs} the
# distance without a sign. None: nothing worth saying, then the next number of the area is taken.
WORDS = {
    "impact": ("Your plus and minus: {plus} for your good moments and {minus} for the bad ones, {you} together.",
               "Your plus and minus: {plus} for your good moments, but {minus} for the bad ones, {you} together."),
    "takedowns": ("You had {you} kills and assists in {minutes} minutes.", "You had only {you} kills and assists in {minutes} minutes."),
    "fights": ("You took part in {you} of your team's kills: {kills} and {assists}.", "You took part in only {you} of your team's kills."),
    "kill_work": ("{you} of all damage in your team's kills was yours.", "Only {you} of the damage in your team's kills was yours."),
    "shutdown": ("You took {you} shutdown gold.", None), "special": ("You had {you} multikills or kills against more enemies.", None),
    "deaths": ("You died only {times}.", "You died {times} in {minutes} minutes."),
    "caught": ("You were rarely caught alone. Deaths outside of team fights: {you}.", "{you} of your {deaths} deaths were outside of team fights: you were caught or lost a duel."),
    "costly": (None, "After {you} of your {deaths} deaths the enemy took a tower or a big monster while you were dead."),
    "dead_time": ("You were dead for only {you} of the game.", "You were dead for {you} of the game."),
    "given": (None, "The enemy got {you} gold for killing you."),
    "damage": ("You did {you} of your team's damage.", "You did only {you} of your team's damage."),
    "dpm": ("You did {you} damage per minute.", "You did only {you} damage per minute."),
    "dpg": ("You did {you} damage for every gold you had.", "You did only {you} damage for every gold you had."),
    "fight_there": ("You were in {you} of your team's fights.", "You were in only {you} of your team's fights."),
    "fight_result": ("Your team fights went well: {you} kills ahead in every fight you were in.", "Your team fights went badly: {abs} kills behind in every fight you were in."),
    "fight_first": ("You were almost never the first of your team to die in a fight ({you}).", "You were the first of your team to die in {you} of your fights."),
    "farm": ("Strong farm: {cs} CS, {you} per minute.", "Low farm: {cs} CS, {you} per minute."),
    "farm10": ("Strong farm in lane: {you} CS after 10 minutes.", "Only {you} CS after 10 minutes."),
    "gold": ("Good income: {you} gold per minute.", "Low income: {you} gold per minute."),
    "xp": ("You leveled fast: {you} XP per minute.", "Slow levels: {you} XP per minute."),
    "camps": ("You took {you} CS from the enemy jungle.", None),
    "cs_lead": ("You were {abs} CS ahead of {rival} at minute 15.", "You were {abs} CS behind {rival} at minute 15."),
    "cs_end": ("You finished {abs} CS ahead of {rival}.", "You finished {abs} CS behind {rival}."),
    "level_lead": ("You were {abs} levels ahead of {rival} on average.", "You were {abs} levels behind {rival} on average."),
    "lead": ("You were {abs} gold ahead of {rival} at minute 15.", "You were {abs} gold behind {rival} at minute 15."),
    "xp_lead": ("You were {abs} XP ahead of {rival} at minute 15.", "You were {abs} XP behind {rival} at minute 15."),
    "solo": ("You won {more} against {rival} than you lost.", "You lost {more} against {rival} than you won."),
    "early": ("Strong start: {you} kills and assists before minute 14{where}.", "Quiet start: {you} kills and assists before minute 14."),
    "early_deaths": ("You died only {times} before minute 14.", "You died {times} before minute 14."),
    "first_blood": ("You took part in first blood.", None),
    "lanes": ("The lanes you help were {abs} gold ahead at minute 15.", "The lanes you help were {abs} gold behind at minute 15."),
    "late_gold": ("After minute 15 you got {abs} gold more than {rival} every 10 minutes.", "After minute 15 {rival} got {abs} gold more than you every 10 minutes."),
    "late_part": ("After minute 15 you took part in {you} of your team's kills.", "After minute 15 you took part in only {you} of your team's kills."),
    "late_deaths": ("After minute 15 you died only {you} times every 10 minutes.", "After minute 15 you died {you} times every 10 minutes."),
    "monsters": ("You helped with {you} of all big monsters in the game{taken}.", "You helped with only {you} of all big monsters in the game{taken}."),
    "steals": (None, None), "lost_steals": (None, "The enemy stole {monsters} from your team."),
    "monster_damage": ("You did {you} damage to big monsters.", "You did only {you} damage to big monsters."),
    "crabs": ("You took {you} scuttle crabs.", "You took only {you} scuttle crabs."),
    "tower_damage": ("You did {you} damage to towers.", "You did only {you} damage to towers."),
    "towers": ("You helped to take {you} towers.", "You helped to take only {you} towers."),
    "plates": ("You took {you} turret plates.", "You took only {you} turret plates."), "inhibitors": ("You helped to take {you} inhibitors.", None),
    "vision": ("Good vision: score {you} ({wards}, {cleared}).", "Low vision: score {you} ({wards}, {cleared})."),
    "wards": ("You placed {you} control wards.", "You placed only {you} control wards."),
    "placed": ("You placed {you} wards.", "You placed only {you} wards."),
    "cleared": ("You destroyed {you} enemy wards.", "You destroyed only {you} enemy wards."),
    "vision_lead": ("Your vision score was {abs} higher than the one of {rival}.", "Your vision score was {abs} lower than the one of {rival}."),
    "before": ("You had a fresh ward down before {you} of all big monsters.", "You had a fresh ward down before only {you} of all big monsters."),
    "front": ("Front line: you took {you} of all damage on your team.", "You took only {you} of all damage on your team."),
    "soak": ("Front line: you took {you} damage for every death.", "You took only {you} damage for every death."),
    "control": ("You held enemies in crowd control for {you} seconds.", "You held enemies in crowd control for only {you} seconds."),
    "stops": ("You stopped enemies with crowd control {you} times.", "You stopped enemies with crowd control only {you} times."),
    "setups": ("Your crowd control led to {you} kills.", "Your crowd control led to only {you} kills."),
    "help": ("You healed and shielded your team for {you}.", "You healed and shielded your team for only {you}."),
    "saves": ("You saved a teammate from death {times}.", None),
    "dodged": ("You dodged {you} skillshots.", "You dodged only {you} skillshots."), "hits": ("You hit {you} skillshots.", "You hit only {you} skillshots."),
}


def tip(area, role, kind):
    tips = TIPS[area]
    return next(tips[key] for key in ((role, kind), (role, ""), ("", kind), ("", "")) if key in tips)


def count(n, one, many=None):
    """1 dragon, 2 dragons."""
    return f"{n} {one if n == 1 else many or one + 's'}"


def times(n):
    return {0: "0 times", 1: "once", 2: "twice"}.get(n, f"{n} times")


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


def sentence(part, good, game, mine, rival):
    """What to say about one number, or None."""
    words, value = WORDS[part][0 if good else 1], mine[part]
    minutes = max(1, (game.get("seconds") or game["minutes"] * 60) / 60)
    per = ai_score.NUMBERS[part][2]
    whole = round(value * minutes / per) if per else round(value)
    if not words or "{rival}" in words and not rival or part in ai_score.LEADS and (value > 0) != good:
        return None  # "0 CS behind" says nothing, also when most others were ahead.
    you = ai_score.shown(part, value, minutes)
    where = game.get("early_where") or {}
    things = taken({"objectives": {k: v for k, v in (game.get("objectives") or {}).items() if k != "towers"}})
    signed = ai_score.NUMBERS["impact"][1]
    lost = whole if part == "lost_steals" else 0
    text = words.format(
        you=you, abs=you.lstrip("+\u2212"), rival=rival, minutes=f"{minutes:.0f}", times=times(whole), more=f"{abs(whole)} more 1v1 fight{'' if abs(whole) == 1 else 's'}",
        deaths=game["deaths"], kills=count(game["kills"], "kill"), assists=count(game["assists"], "assist"), cs=game["farm"],
        plus=signed.format(mine.get("plus", 0)), minus=signed.format(mine.get("minus", 0)).replace("-", "\u2212"),
        where=f" ({join([f'{n} {r.lower()}' for r, n in sorted(where.items(), key=lambda t: -t[1])])})" if where else "",
        taken=f": {things}" if things else "", monsters=count(lost, "big monster"),
        wards=count(game["control_wards"], "control ward"), cleared=f"{count(game.get('cleared') or 0, 'enemy ward')} cleared")
    text = text.replace("only 0 ", "no ").replace("only 0% of", "none of").replace("Only 0% of", "None of")
    if whole == 1 and per and you == "1":  # "1 towers" is no English.
        for many, one in (("towers", "tower"), ("plates", "plate"), ("inhibitors", "inhibitor"), ("crabs", "crab"), ("control wards", "control ward"),
                          ("enemy wards", "enemy ward"), ("wards.", "ward."), ("kills.", "kill."), ("skillshots", "skillshot"), ("multikills or kills", "multikill or kill"),
                          ("1 times", "once"), ("1 of your 1 deaths were", "Your only death was"), ("kills and assists", "kill or assist"),
                          ("deaths were", "deaths was")):
            text = text.replace(many, one)
    return text[0].upper() + text[1:]


def together(area, good, game, mine, points, rival):
    """Areas in which several numbers belong into one sentence. Returns the text, or None when the single numbers say it better."""
    def like(part):
        """This number was good when the area was good, or bad when it was bad."""
        return part in points and (points[part] >= .5) == good

    minutes = max(1, (game.get("seconds") or game["minutes"] * 60) / 60)
    if area == "alive" and not good and points.get("deaths", 1) <= BAD / 100:
        most, more = worst_minutes(game["deaths_at"]), []
        text = f"You died {times(game['deaths'])} in {minutes:.0f} minutes"
        text += f", {most[0]} of them between {clock(most[1])} and {clock(most[2])}." if most else "."
        caught, costly = (round(mine.get(part, 0) * minutes / 10) for part in ("caught", "costly"))
        if caught >= 2 and like("caught"):
            more.append(f"{caught} of these deaths were outside of team fights")
        if costly >= 2 and like("costly"):
            more.append(f"after {costly} of them the enemy took a tower or a big monster")
        return f"{text} {' and '.join(more).capitalize() if len(more) == 1 else ' and '.join(more)}." if more else text
    if area == "fights" and like("fights") and like("kill_work") and mine["fights"]:
        only = "" if good else "only "
        return (f"You took part in {only}{mine['fights']:.0%} of your team's kills ({count(game['kills'], 'kill')} and {count(game['assists'], 'assist')}), "
                f"and {only}{mine['kill_work']:.0%} of the damage in them was yours.")
    if area == "rival" and rival:
        def ahead(part, least):
            return mine.get(part) is not None and abs(mine[part]) >= least and (mine[part] > 0) == good

        words = [ai_score.shown(part, mine[part], minutes).lstrip("+\u2212") + name for part, name, least in
                 (("cs_lead", " CS", 5), ("lead", " gold", 150)) if ahead(part, least) and not (part == "cs_lead" and game["role"] == "Support")]
        side = "ahead of" if good else "behind"
        text = f"You were {join(words)} {side} {rival} at minute {min(LEAD, int(minutes))}" if words else ""
        if ahead("level_lead", .3):
            level = f"{abs(mine['level_lead']):.1f} levels"
            text += f", and {level} on average" if text else f"You were {level} {side} {rival} on average"
        if ahead("solo", 1):
            text = (text + ". " if text else "") + sentence("solo", good, game, mine, rival)[:-1]
        return text + "." if text else None
    return None


def review(game, champions):
    """Return {"good", "bad", "improve"}: short sentences, the most important ones first."""
    good, bad, improve = [], [], []
    role, kind = game["role"] or "Mid", ai_score.type_of(game["champion"])
    areas = {area: (percent, weight) for area, percent, weight in ai_score.areas_in(game) if weight >= YOUR_JOB}
    group = ai_score.group_of(role, game["champion"], game["aram"])
    target = ai_score.target_of(role, game["champion"]) if game["role"] else group  # One rank above you, or the ones that came with the app.
    mine = my_numbers(game)
    me = my_row(game)
    mine.update({part: me[part] for part in ("plus", "minus") if me.get(part) is not None})
    minutes = max(1, (game.get("seconds") or game["minutes"] * 60) / 60)
    points = group.points(mine, game["champion"], (game.get("rival") or {}).get("champion"))
    if game.get("only_front"):
        points.update({part: points[part] ** ai_score.FRONT_EASE for part in ai_score.FRONT_DEATHS if part in points})
    rival = champions.get(game["rival"]["champion"], {}).get("name", "your opponent") if game["rival"] else None

    def praise(size, text):
        good.append((size, text))

    def problem(size, name, text, advice):
        bad.append((size, text))
        improve.append((size, name, advice))

    def others(part):
        """What the others reach, when it is really better than what you did."""
        usual = target.usual_of(part, game["champion"]) if target.who else None
        if usual is None or (usual > mine[part]) == (part in ai_score.LESS_IS_BETTER) or part in ai_score.LEADS | {"impact"}:
            return ""
        return f" {target.who[0].upper()}{target.who[1:]}: {ai_score.shown(part, usual, minutes, True)} on average."

    # Every area that stood out, with the number that shows it best.
    for area, (percent, weight) in areas.items():
        if BAD < percent < GOOD:
            continue
        size = abs(percent - 50) * weight / 50
        whole = together(area, percent >= GOOD, game, mine, points, rival)
        if whole:
            part = {"alive": "deaths", "fights": "fights"}.get(area)
            if percent >= GOOD:
                praise(size, whole)
            else:
                problem(size + (4 if area == "alive" else 0), area, whole + (others(part) if part else ""), tip(area, role, kind))
            continue
        parts = sorted((part for part in ai_score.parts_of(area, role) if part in points), key=points.get, reverse=percent >= GOOD)
        for part in parts:
            if (points[part] >= .5) != (percent >= GOOD):
                break  # The rest of the numbers was not like this.
            text = sentence(part, percent >= GOOD, game, mine, rival)
            if not text:
                continue
            if percent >= GOOD:
                praise(size, text)
            else:
                advice = tip(area, role, kind)
                usual = target.usual_of("farm") if part == "farm" else None
                missing = round((usual - game["farm_min"]) * minutes) if usual else 0
                if missing > 0:
                    advice += f" At {usual:.1f} CS per minute you would have had {missing} more."
                problem(size + (4 if area == "alive" else 0), area, text + others(part), advice)
            break

    # What is always worth a word.
    deaths = game["deaths"]
    if deaths <= 2:
        good = [(size, text) for size, text in good if not text.startswith("You died only")]
        praise(8, f"You died only {times(deaths)}." if deaths else "You did not die at all.")
    if game["role"]:
        early = [d for d in lane_deaths(game) if d <= 10]
        if len(early) >= 2 and not any("before minute 14" in text and "died" in text for _, text in bad):
            problem(6 + len(early), "early deaths", f"You died {times(len(early))} in the first 10 minutes ({', '.join(clock(d) for d in early)}).",
                    "Play safer early: place a ward before you push, and give up a few minions instead of dying.")
        if game["deaths_at"] and game["deaths_at"][0] < LANES_BEGIN:
            problem(1, "invade", f"You died at {clock(game['deaths_at'][0])}, before the minions arrived. The app does not count that as a mistake in lane.",
                    "At level 1 stand where you can see the river, and only fight when your whole team is there.")
        if game.get("only_front") and deaths >= 4:
            praise(4, "You were the only front line of your team, so your deaths count less in the AI score.")
        if game.get("stolen"):
            praise(9, f"You stole {count(game['stolen'], 'big monster')} from the enemy.")
        if (mine.get("solo") or 0) >= 1 and rival and not any("1v1" in text for _, text in good):
            praise(5, sentence("solo", True, game, mine, rival))
        first = game["first_item"]
        if first and role != "Support":
            if first["minute"] <= 11.5:
                praise(3, f"Fast first item: {first['name']} at {clock(first['minute'])}.")
            elif first["minute"] >= 16:
                problem(3, "first item", f"Late first item: {first['name']} at {clock(first['minute'])}.",
                        "Finish one item before you buy parts for the next one.")
        fight = game.get("last_fight")
        if game["win"] and fight and fight[1] >= 3 and fight[0] >= 2 and fight[0] >= fight[1] / 2:
            praise(6, f"You helped to win the last fight: {fight[0]} of your team's {fight[1]} kills in the last {LAST_FIGHT} minutes.")

    for some in (good, bad, improve):
        some.sort(key=lambda t: -t[0])
    names = {name for _, name, _ in improve}
    return {"good": [t for _, t in good][:5], "bad": [t for _, t in bad][:5],
            "improve": [t for _, name, t in improve if not (name == "early deaths" and "alive" in names)][:4]}
