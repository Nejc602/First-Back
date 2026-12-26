"""Death map: where, when and by whom you died in your finished games, and what you can do about it.

The map is always shown as if your base was at the bottom left. Games on the other side are mirrored, so top stays top.
The places come from Riot's match data. The tips are our own rules.
"""

import math
import tkinter as tk

from champ_select import ROLES
from look import COLORS, mix, png, rgb
from match_history import clock, day
from parts import MARGIN, Board

SIZE = 14900  # The map goes from 0 to 14,900 in both directions.
PATHS = {  # The middle of each lane, from your base to the enemy base.
    "top": ((1200, 2600), (1200, 4500), (1000, 10400), (1500, 12200), (2600, 13300), (4300, 13850), (10400, 13750), (12300, 13700)),
    "mid": ((2600, 2600), (3650, 3700), (5400, 5600), (7435, 7435), (9450, 9300), (11130, 11200), (12300, 12300)),
    "bot": ((2600, 1200), (4500, 1200), (10400, 1000), (12200, 1500), (13300, 2600), (13850, 4300), (13750, 10400), (13700, 12300)),
}
RIVER = ((2300, 12600), (4400, 10500), (6300, 8700), (7435, 7435), (8600, 6200), (10500, 4400), (12600, 2300))
BASE = 4500
LANE_WIDTH, RIVER_WIDTH = 950, 900  # Half of the width.
TIMES = (("All minutes", 0, 999), ("0 to 10", 0, 10), ("10 to 20", 10, 20), ("After 20", 20, 999))
FEW = 45  # Up to so many deaths, every single one is shown as a point.
LONGEST = 45  # Minutes in the small chart. Later deaths count for the last one.

# What to do about deaths in each kind of place.
TIPS = {
    "lane, enemy half": [
        "You were past the middle of the lane. Go there only when you know where the enemy jungler is.",
        "Push the wave fast and walk back at once, instead of standing in front of the enemy tower.",
        "Put a ward in the river on the side you walk on, before you cross the middle.",
    ],
    "lane, your half": [
        "You died on your own side, so they came to you. Stand closer to your tower when two or more enemies are missing.",
        "With less than half your health, leave the wave and go home. A dead minute costs more than one wave.",
        "Keep your escape ability for the jungler. Do not use it to hit minions.",
    ],
    "river": [
        "In the river you can be attacked from two sides. Walk in only with a ward there or together with your team.",
        "Before a dragon or Baron, arrive first and wait in the dark parts. Whoever comes last walks into the fight.",
        "If you only want to ward, throw the ward from the edge and turn around.",
    ],
    "enemy jungle": [
        "Go into the enemy jungle only when you see most enemies on the map, or right after you won a fight.",
        "Decide before you enter which way you leave again.",
        "Go with your jungler or your team. Alone, one stun is enough to kill you.",
    ],
    "your jungle": [
        "They caught you on your way. Put a control ward at the entrance between your jungle and the river.",
        "When your towers are gone, your jungle is dangerous. Walk through it with a teammate.",
        "After you respawn, look at the map first and take the way that is not dark.",
    ],
    "the enemy base": [
        "At the end of the game, take the inhibitor or the towers and leave together. Do not chase for one more kill.",
        "Go in only when your team is ahead in numbers, for example after you killed two of them.",
        "Watch who respawns. Players who come back have full health.",
    ],
    "your base": [
        "You defended a base that was already breaking. Stand behind your tower and let them walk to you.",
        "Clear the minions first. Without minions they cannot take the towers.",
        "Wait until your team is alive. One more death gives them the Nexus.",
    ],
}


# ---------- Places ----------

def from_your_side(x, y, side):
    """Mirror games on the red side along the river, so your base is always at the bottom left and top stays top."""
    return (x, y) if side == "blue" else (SIZE - y, SIZE - x)


def distance(x, y, path):
    """How far a point is from a path."""
    best = 1e9
    for (ax, ay), (bx, by) in zip(path, path[1:]):
        along = max(0, min(1, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2)))
        best = min(best, ((x - ax - along * (bx - ax)) ** 2 + (y - ay - along * (by - ay)) ** 2) ** .5)
    return best


def place_of(x, y):
    """Return (name, kind) of a place, seen from your side. The kind is a key of TIPS."""
    if x < BASE and y < BASE:
        return "your base", "your base"
    if x > SIZE - BASE and y > SIZE - BASE:
        return "the enemy base", "the enemy base"
    own_half = x + y < SIZE
    lane = min(PATHS, key=lambda name: distance(x, y, PATHS[name]))
    if distance(x, y, PATHS[lane]) <= LANE_WIDTH:
        half = "your half" if own_half else "enemy half"
        return f"{lane} lane, {half}", f"lane, {half}"
    top = y > x
    if abs(x + y - SIZE) / 2 ** .5 <= RIVER_WIDTH:
        return f"river, {'top side (Baron)' if top else 'bot side (Dragon)'}", "river"
    whose = "your jungle" if own_half else "enemy jungle"
    return f"{whose}, {'top' if top else 'bot'} side", whose


def find_deaths(games):
    """All deaths of these games that have a place: [{"x", "y", "minute", "place", "kind", "enemies", "jungler", "game"}]."""
    deaths = []
    for game in games:
        for d in game.get("death_details") or []:
            if d.get("x") is not None and game["role"]:
                x, y = from_your_side(d["x"], d["y"], game["side"])
                name, kind = place_of(x, y)
                deaths.append({**d, "x": x, "y": y, "place": name, "kind": kind, "game": game})
    return deaths


def study(deaths):
    """Count the places. Returns [(place, kind, deaths there)], the most frequent one first."""
    places = {}
    for d in deaths:
        places.setdefault((d["place"], d["kind"]), []).append(d)
    return sorted(((name, kind, there) for (name, kind), there in places.items()), key=lambda p: (-len(p[2]), p[0]))


# ---------- The glow ----------

HEAT = ((0, "loss_back", 0), (.12, "#7a3440", .5), (.38, "#d8604f", .78), (.68, "gold", .9), (1, "#fff3cf", .97))


def glow(points, half):
    """A see-through picture in which places with many deaths glow. points: [(across, down), ...] from 0 to 1.

    It is worked out in half of the size, which is much faster. The points in between are the average of their neighbors.
    """
    size, reach = half, round(half * .07)  # How far one death glows.
    spread = [math.exp(-(i * i) / (2 * (reach / 2.6) ** 2)) for i in range(-reach, reach + 1)]
    grid = [[0.0] * (size + 2 * reach) for _ in range(size + 2 * reach)]
    for x, y in points:
        left, top = (min(size - 1, max(0, int(v * size))) for v in (x, y))
        for i, share in enumerate(spread):
            row = grid[top + i]
            row[left:left + len(spread)] = [a + share * b for a, b in zip(row[left:left + len(spread)], spread)]
    rows = [row[reach:-reach] for row in grid[reach:-reach]]
    # One death alone never glows like the hottest place.
    scale = 255 / max(3.2, max(map(max, rows)))
    size, full = 2 * half, []
    for row in rows:
        full.append([v * scale for pair in zip(row, [(a + b) / 2 for a, b in zip(row, row[1:] + row[-1:])]) for v in pair])
    levels = b"".join(bytes(map(int, line)) for row, following in zip(full, full[1:] + full[-1:])
                      for line in (row, [(a + b) / 2 for a, b in zip(row, following)]))
    tables = [bytearray(256) for _ in range(4)]
    for level in range(256):
        share = level / 255
        (a, one, clear_one), (z, two, clear_two) = next((p, q) for p, q in zip(HEAT, HEAT[1:]) if share <= q[0])
        part = (share - a) / (z - a)
        for table, value in zip(tables, (*rgb(mix(one, two, part)), round(255 * (clear_one + (clear_two - clear_one) * part)))):
            table[level] = value
    pixels = bytearray(size * size * 4)
    for n, table in enumerate(tables):
        pixels[n::4] = levels.translate(bytes(table))
    return png(size, size, bytes(pixels))


# ---------- The page ----------

GAMES = (("All games", "all"), ("Last 10", "last"), ("Lost", "lost"), ("Won", "won"))


class DeathMapPage:
    title, icon = "Death map", "map"

    def __init__(self, app):
        self.app = app
        self.which, self.role, self.champion, self.when, self.killer, self.place, self.only = "all", None, None, TIMES[0], None, None, None
        self.glows = {}
        self.board = Board(app.stage, app, self.paint)

    def refresh(self):
        reader = self.app.reader
        self.board.show((self.app.version, self.which, self.role, self.champion, self.when, self.killer, self.place, self.only,
                         len(self.app.champions), bool(reader and reader.reading.is_set())))

    def set(self, **values):
        """Change what is shown, for example set(role="Mid")."""
        for name, value in values.items():
            setattr(self, name, value)
        if not values.keys() & {"place"}:
            self.place = None
        self.refresh()

    def escape(self):
        self.set(place=None, killer=None, only=None)

    def show_game(self, game):
        """Open the map for one game."""
        self.which, self.role, self.champion, self.when, self.killer, self.place, self.only = "all", None, None, TIMES[0], None, None, game["id"]
        self.board.go_to(0)
        self.app.go("map")

    # ----- Which deaths -----

    def games(self):
        """The games that fit what was chosen above the map."""
        games = [g for g in self.app.shown_games if g["role"]]
        if self.only is not None:
            return [g for g in games if g["id"] == self.only]
        if self.role:
            games = [g for g in games if g["role"] == self.role]
        if self.champion:
            games = [g for g in games if g["champion"] == self.champion]
        return games[:10] if self.which == "last" else [g for g in games if self.which == "all" or g["win"] == (self.which == "won")]

    def name(self, champion):
        return self.app.champions.get(champion, {}).get("name", champion)

    # ----- Drawing -----

    def paint(self, b):
        app = self.app
        missing = app.missing(b)
        if missing:
            return missing
        everything = [g for g in app.shown_games if g["role"]]
        if not everything:
            return b.nothing("map", "No deaths to show yet", "Your deaths appear here after the app has loaded your games. Open League for that.",
                             ("Look again", app.history_wake.set))
        x, wide = b.column()
        b.put(x, 62, "Death map", "hero")
        y = self.filters(b, x, 84, wide, everything) + 18

        games = self.games()
        found = find_deaths(games)
        timed = [d for d in found if self.when[1] < d["minute"] <= self.when[2] or self.when[1] == 0 == d["minute"]]
        by = [d for d in timed if not self.killer or d.get("killer") == self.killer]
        shown = [d for d in by if not self.place or d["place"] == self.place]
        size = 2 * round(min(700, (wide - 34) * .6) / 2)
        self.map(b, x, y, size, by, shown, len(games) == 1)
        left = self.fix(b, x, y + size + 12, size, by, shown)
        return max(left, self.numbers(b, x + size + 34, y, wide - size - 34, games, found, timed, by, shown)) + MARGIN

    def filters(self, b, x, y, wide, everything):
        """Which games count: all or some, one role, one champion."""
        if self.only is not None:
            game = next((g for g in everything if g["id"] == self.only), None)
            if game:
                b.champion(x, y, game["champion"], 36)
                end = b.put(x + 50, y + 24, f"{self.name(game['champion'])}, {'won' if game['win'] else 'lost'}, {day(game)}", "strong")
                b.button(end + 18, y, "Show all games", lambda: self.set(only=None), "plain")
                return y + 38
            self.only = None
        end = b.chips(x, y, GAMES, self.which, lambda v: self.set(which=v))
        counts = {role: sum(g["role"] == role for g in everything) for role in ROLES}
        roles = [(f"{role} {n}", role) for role, n in counts.items() if n]
        if len(roles) > 1:
            end = b.chips(end + 12, y, [("All roles", None), *roles], self.role, lambda v: self.set(role=v, champion=None))
        played = [g["champion"] for g in everything if not self.role or g["role"] == self.role]
        place = end + 16
        for champion in sorted(set(played), key=lambda c: (-played.count(c), c)):
            if place + 38 > x + wide:
                break
            on = champion == self.champion
            b.champion(place + 3, y + 1, champion, 32, ring=COLORS["gold"] if on else None, dark=bool(self.champion and not on))
            n = played.count(champion)
            b.area(place, y - 2, place + 38, y + 36, self.name(champion), lambda c=champion, o=on: self.set(champion=None if o else c),
                   tip=f"{self.name(champion)}, {n} game{'' if n == 1 else 's'}")
            place += 41
        return y + 36

    def map(self, b, x, y, size, all_here, shown, one_game):
        """The real map. Places with many deaths glow, and the numbers can be clicked."""
        b.card(x, y, size, size, 16, "#070d10")
        b.picture(x, y, "map", "map11", size, 16)

        def at(d):
            return x + (d["x"] + 120) / 14990 * size, y + size - (d["y"] + 120) / 15100 * size
        points = [((px - x) / size, (py - y) / size) for px, py in map(at, shown)]
        if points:
            key = (tuple(points), size)
            if key not in self.glows:
                if len(self.glows) > 12:
                    self.glows.clear()
                self.glows[key] = tk.PhotoImage(master=b.canvas, data=glow(points, size // 2))
            b.image(x, y, self.glows[key])
        if len(shown) <= FEW:
            used = [(px - 8, py - 8, px + 8, py + 8) for px, py in map(at, shown)]
            for d in shown:
                px, py = at(d)
                b.card(px - 7, py - 7, 14, 14, 7, "loss", "#070d10", 2)
                b.area(px - 9, py - 9, px + 9, py + 9, tip=self.explain(d))
                if one_game:  # With one game there is room for the minutes. They stand where nothing else is.
                    for mx, my in ((0, -11), (0, 22), (30, 5), (-30, 5), (30, -11), (-30, -11), (30, 20), (-30, 20)):
                        box = px + mx - 19, py + my - 11, px + mx + 19, py + my + 2
                        if not any(box[0] < u[2] and box[2] > u[0] and box[1] < u[3] and box[3] > u[1] for u in used):
                            break
                    used.append(box)
                    b.put(px + mx, py + my, clock(d["minute"]), "label", "text", "center")
        b.put(x + size * .1, y + size - 16, "Your base", "label", "title", "center")
        b.put(x + size * .9, y + 24, "Enemy base", "label", "loss", "center")
        if not one_game:
            for name, _, there in study(all_here)[:7]:
                on = name == self.place
                if self.place and not on or len(there) < 2:
                    continue
                px, py = (sum(v) / len(there) for v in zip(*map(at, there)))
                if on or len(shown) <= FEW:  # Above the points, so all of them can be seen.
                    py = max(y + 18, min(at(d)[1] for d in there) - 26)
                text = str(len(there))
                wide = 20 + 9 * len(text)
                b.button_card(px - wide / 2, py - 14, wide, 28, f"Place {name}", lambda n=name, o=on: self.set(place=None if o else n), 14,
                              "gold" if on else "side", "text" if on else "gold", 2, lit="gold" if on else "chosen", tip=(
                                  f"{name[0].upper()}{name[1:]}: {len(there)} deaths"))
                b.put(px, py + 6, text, "strong", "side" if on else "text", "center")

    def explain(self, d):
        """One death in words."""
        game, others = d["game"], d["enemies"] - 1
        rival = game["rival"] and self.name(game["rival"]["champion"])
        if d["enemies"] == 0:
            text = "killed by a tower or monsters"
        else:
            who = self.name(d["killer"]) if d.get("killer") else "one enemy" if not others else f"{d['enemies']} enemies"
            text = f"killed by {who}" + (f" and {others} other{'' if others == 1 else 's'}" if d.get("killer") and others else "")
        return (f"Minute {clock(d['minute'])}, {text}{'. The jungler was there' if d['jungler'] else ''}.\n{self.name(game['champion'])}"
                f"{f' against {rival}' if rival else ''}, {'won' if game['win'] else 'lost'}, {day(game)}")

    # ----- The numbers next to the map -----

    def numbers(self, b, x, y, wide, games, found, timed, by, shown):
        known = sum(any(d.get("x") is not None for d in g.get("death_details") or []) or not g["deaths"] for g in games)
        if self.place:
            b.put(x, y + 24, f"{self.place[0].upper()}{self.place[1:]}", "page", width=wide)
            b.put(x, y + 48, f"{len(shown)} of {len(by)} deaths ({len(shown) / max(1, len(by)):.0%})", "body", "quiet")
            b.button(x + wide, y + 28, "Show all places", lambda: self.set(place=None), "quiet", "close", "e", 32)
        else:
            b.put(x, y + 24, f"{len(shown)} death{'' if len(shown) == 1 else 's'}", "page")
            text = f"in {len(games)} game{'' if len(games) == 1 else 's'}" + (
                f", {len(found) / known:.1f} per game" if known > 1 and self.when is TIMES[0] and not self.killer else "")
            b.put(x, y + 48, text if games else "No games fit what you chose", "body", "quiet")
        y += 66
        if known < len(games):
            y = b.write(x, y, f"The place is known for {known} of {len(games)} games. The app asks Riot for the others while League is open and "
                        "reading is on (Builds).", "small", "gold", wide) + 8
        if not found:
            return b.write(x, y, "No deaths here. Nothing to fix." if known else "", "body", "quiet", wide)
        here = [[d for d in some if not self.place or d["place"] == self.place] for some in (found, timed)]
        y = self.minutes(b, x, y + 8, wide, [d for d in here[0] if not self.killer or d.get("killer") == self.killer]) + 28
        y = self.killers(b, x, y, wide, here[1]) + 28
        return self.places(b, x, y, wide, by, shown)

    def minutes(self, b, x, y, wide, deaths):
        """A bar for every minute, and buttons for the parts of the game."""
        b.put(x, y + 12, "When you die", "head")
        counts = [0] * (LONGEST + 1)
        for d in deaths:
            counts[min(LONGEST, max(1, math.ceil(d["minute"])))] += 1
        last = max(30, max((m for m, n in enumerate(counts) if n), default=30))
        most, high, worst = max(counts), 74, ()
        if len(deaths) >= 10:  # Five minutes together say more than one single minute.
            start = max(range(1, last - 3), key=lambda m: sum(counts[m:m + 5]))
            worst = range(start, start + 5)
            b.put(x + wide, y + 12, f"Most from {start - 1}:00 to {start + 4}:00, {sum(counts[start:start + 5])} of {len(deaths)}", "small", "gold", "e")
        base, step = y + 28 + high, wide / last
        for minute in range(1, last + 1):
            n, left = counts[minute], x + step * (minute - 1)
            inside = self.when[1] < minute <= self.when[2]
            if n:
                tall = max(3, round(n / most * high))
                b.card(left, base - tall, max(3, step - 2), tall, 2, ("gold" if minute in worst else "loss") if inside else "raised")
            b.area(left, base - high, left + step, base + 4, tip=f"Minute {minute}{' and later' if minute == LONGEST else ''}: {n} death"
                   f"{'' if n == 1 else 's'}")
        b.line(x, base + 1, x + wide, base + 1)
        for minute in range(10, last + 1, 10):
            b.put(x + step * minute - step / 2, base + 16, minute, "tiny", "dim", "center")
        b.chips(x, base + 26, [(t[0], t) for t in TIMES], self.when, lambda t: self.set(when=t))
        return base + 60

    def killers(self, b, x, y, wide, deaths):
        """The champions that killed you most."""
        b.put(x, y + 12, "Who kills you", "head")
        named = [d for d in deaths if d.get("killer")]
        if not named:
            reader = self.app.reader
            return b.write(x, y + 24, "The app reads this from Riot right now. It appears by itself." if reader and reader.reading.is_set() else
                           "Riot tells this. Open Builds and click Start reading.", "small", "quiet", wide)
        if len(named) < sum(d["enemies"] > 0 for d in deaths):
            b.put(x + wide, y + 12, f"known for {len(named)} deaths", "small", "quiet", "e")
        counted = {}
        for d in named:
            counted.setdefault(d["killer"], []).append(d["game"]["id"])
        step, size = wide / 7, 44
        for n, (key, times) in enumerate(sorted(counted.items(), key=lambda t: (-len(t[1]), t[0]))[:7]):
            left, on = x + step * n, key == self.killer
            b.champion(left + 3, y + 28, key, size, ring=COLORS["gold"] if on else None, dark=bool(self.killer and not on))
            b.put(left + 3 + size / 2, y + 28 + size + 18, f"{len(times)}", "strong", "gold" if on else "text", "center")
            met = len(set(times))
            b.area(left, y + 24, left + size + 8, y + 28 + size + 22, f"Killer {self.name(key)}", lambda k=key, o=on: self.set(killer=None if o else k),
                   tip=f"{self.name(key)} killed you {len(times)} time{'' if len(times) == 1 else 's'} in {met} game{'' if met == 1 else 's'}. "
                       "Click to see where.")
        return y + 28 + size + 22

    def places(self, b, x, y, wide, by, shown):
        """The places as a list to click, or the numbers and examples of the chosen one."""
        found = study(by)
        if not found:
            return b.write(x, y, "No deaths here. Nothing to fix.", "body", "quiet", wide)
        if not self.place:
            b.put(x, y + 12, "Where you die", "head")
            b.put(x + wide, y + 12, "Click a place to see more", "small", "quiet", "e")
            y += 24
            for name, _, there in found[:8]:
                b.button_card(x - 8, y, wide + 16, 32, name[0].upper() + name[1:], lambda n=name: self.set(place=n), 8, "back", lit="panel")
                b.put(x, y + 21, name[0].upper() + name[1:], "body", width=wide - 186)
                b.bar(x + wide - 176, y + 12, 96, 8, len(there) / len(found[0][2]), "loss")
                b.put(x + wide - 44, y + 21, len(there), "strong", "text", "e")
                b.put(x + wide, y + 21, f"{len(there) / len(by):.0%}", "small", "quiet", "e")
                y += 33
            return y
        if not shown:
            return b.write(x, y, "No deaths here with what you chose.", "body", "quiet", wide)
        jungler, group = sum(d["jungler"] for d in shown), sum(d["enemies"] >= 3 for d in shown)
        alone = sum(d["enemies"] == 1 for d in shown)
        b.put(x, y + 12, "Who was there", "head")
        y += 18
        for n, (value, text) in enumerate(((jungler, "with the enemy jungler"), (group, "by three or more"), (alone, "by one enemy alone"))):
            b.put(x + wide / 3 * n, y + 26, value, "number", "gold")
            b.write(x + wide / 3 * n, y + 32, text, "small", "quiet", wide / 3 - 14)
        y += 84
        b.put(x, y + 12, "Examples", "head")
        y += 26
        for d in sorted(shown, key=lambda d: (d["game"]["win"], -d["game"]["when"]))[:4]:
            b.champion(x, y + 1, d["game"]["champion"], 32)
            y = max(y + 42, b.write(x + 44, y, self.explain(d), "small", "text", wide - 44) + 10)
        return y

    def fix(self, b, x, y, wide, by, shown):
        """Under the map: what to do about the chosen place, or about the one where you die most."""
        found = [p for p in study(by) if not self.place or p[0] == self.place]
        if not shown or not found:
            return y
        name, kind, there = found[0]
        if not self.place:
            y = b.write(x, y - 4, "The brighter, the more deaths. Click a number to see only that place." if len(shown) > FEW else
                        "Move the mouse over a point to see that death.", "small", "dim", wide) + 6
        b.put(x, y + 22, f"How to fix it: {name}", "head")
        y += 38
        for step, text in enumerate(TIPS[kind], 1):
            b.put(x + 2, y + 15, step, "strong", "gold")
            y = b.write(x + 26, y, text, "body", "text", wide - 26) + 7
        return y
