"""Builds: the usual builds of a champion, how your lane changes them, and what real ranked games show."""

import time
import webbrowser

import builds
import item_logic
import real_games
from champ_select import ROLES
from champion_grid import ChampionGrid
from look import COLORS, FONTS
from parts import MARGIN, Board, Field

ART = 640
KEY_PAGE = "https://developer.riotgames.com"


class BuildsPage:
    title, icon = "Builds", "builds"

    def __init__(self, app):
        self.app, self.key, self.role, self.followed = app, None, None, None
        self.choosing, self.open, self.message, self.told, self.drawn = False, not real_games.load_key(), None, None, (0, 0)
        self.board = Board(app.stage, app, self.paint)
        self.grid = ChampionGrid(self.board, app, self.take)
        self.key_field = Field(self.board, "Paste your key here", secret=True, enter=self.start)
        if real_games.load_key():
            self.key_field.set(real_games.load_key())

    def refresh(self):
        reader = self.app.reader
        if self.app.key_ended() and self.told != reader.note:  # Open the settings once, so a new key can be pasted.
            self.told, self.open = reader.note, True
        count = len(self.app.real_games_of(self.key, self.role)[0]) if self.key else 0
        # Show new games in the open build, but not more often than every 20 seconds.
        if count != self.drawn[0] and time.time() - self.drawn[1] > 20:
            self.drawn = count, time.time()
        self.board.show((self.key, self.role, self.choosing, self.open, self.message, self.drawn[0], len(self.app.champions),
                         self.app.settings["server"], self.app.settings["learn"],
                         reader and (reader.note, reader.games, reader.reading.is_set())))

    def follow(self, key, role):
        """Your champion of this match. Without a match: the one you play most, and only when nothing is open."""
        app = self.app
        if not key and not self.key and app.champions:
            played = [(g["role"], g["champion"]) for g in app.games[:20] if g["role"] and g["champion"] in app.champions]
            chosen = [(role, mine[0]) for role, mine in app.settings["mains"].items() if mine and mine[0] in app.champions]
            role, key = max(played, key=played.count) if played else chosen[0] if chosen else (None, next(iter(app.champions)))
        if key in app.champions and (key, role) != self.followed:
            self.followed = (key, role)
            self.show(key, role)

    def show(self, key, role=None):
        """Show the builds of this champion."""
        if self.key != key:
            self.board.go_to(0)
        self.key, self.choosing = key, False
        self.role = role if role in ROLES else builds.MAIN_ROLE.get(key, "Top")
        self.drawn = (0, 0)
        self.refresh()

    def take(self, key):
        self.show(key)

    def choose(self, on=True):
        self.choosing = on
        self.board.go_to(0)
        self.refresh()
        if on:
            self.grid.field.focus()

    def choose_role(self, role):
        self.role, self.drawn = role, (0, 0)
        self.refresh()

    def escape(self):
        if self.choosing:
            self.choose(False)

    # ----- The page -----

    def paint(self, b):
        missing = self.app.missing(b)
        if missing or not self.key:
            return missing or 0
        x, wide = b.column()
        champions, items = self.app.champions, self.app.info["items"]
        if self.choosing:
            b.button(x, 26, "Back", lambda: self.choose(False), "plain", "back")
            b.put(x + 106, 52, "Which champion?", "page")
            return self.grid.paint_all(b, x, 84, wide) + MARGIN
        name, (games, patch) = champions[self.key]["name"], self.app.real_games_of(self.key, self.role)
        b.picture(b.width - ART, 0, "art", self.key, ART, high=240)
        b.champion(x + 2, 28, self.key, 76, ring=COLORS["gold"])
        b.area(x, 26, x + 80, 106, "Champion picture", self.choose, tip="Choose another champion")
        end = b.put(x + 100, 62, name, "hero")
        b.button(end + 18, 38, "Choose another champion", self.choose, "plain", "champions", high=32)
        end = b.chips(x + 100, 76, [(r, r) for r in ROLES], self.role, self.choose_role)
        roles = builds.roles_of(self.key)
        b.put(end + 14, 98, f"Usual: {', '.join(roles)}" if roles else "No build list yet", "small", "quiet")

        y = self.reading(b, x, 130, wide) + 26
        left = round(wide * .61)
        right = x + left + 34
        ends = [self.usual(b, x, y, left, items), self.highest(b, right, y, wide - left - 34, items, games)]
        ends[0] = self.lanes(b, x, ends[0] + 30, left, items)
        ends[0] = self.real(b, x, ends[0] + 30, left, items, name, games, patch)
        return max(ends) + MARGIN

    # ----- Learning from real games -----

    def start(self):
        self.message = self.app.start_reading(self.key_field.get())
        if not self.message:
            self.open = False
        self.refresh()

    def stop(self):
        self.message = None
        self.app.stop_reading()
        self.refresh()

    def choose_source(self, part, value):
        self.app.settings[part] = value
        self.app.save_settings()
        reader = self.app.reader
        if reader and reader.reading.is_set():
            self.start()  # Go on with the new place right away.
            self.open = True
        self.refresh()

    def toggle(self):
        self.open = not self.open
        self.refresh()

    def reading(self, b, x, y, wide):
        """How many games are read, and the settings for it."""
        reader, start = self.app.reader, b.mark()
        running = bool(reader and reader.reading.is_set())
        b.card(x + 20, y + 23, 10, 10, 5, "win" if running else "dim")
        text = f"{reader.games:,} real games saved for patch {real_games.public_patch(reader.patch)}" if reader else "Loading"
        end = b.put(x + 42, y + 33, text, "strong")
        note, color = self.message or (reader.note if reader else ""), "loss" if self.message or self.app.key_ended() else "quiet"
        right = b.button(x + wide - 12, y + 10, "Stop reading" if running else "Start reading", self.stop if running else self.start,
                         "plain" if running else "gold", anchor="e")
        right = b.button(right - 6, y + 10, "Hide settings" if self.open else "Settings", self.toggle, "quiet", anchor="e")
        if note and not self.open:
            b.put(end + 16, y + 33, note, "small", color, width=right - end - 34)
        bottom = y + 56
        if self.open:
            if note:
                bottom = b.write(x + 42, y + 44, note, "small", color, wide - 80) + 10
            bottom = b.write(x + 20, bottom + 4, "You do not need this, the app also works without it. With your own free key it reads ranked games from "
                             "Riot: first your own games, then games of your rank, the rank above, Diamond and Master+ to compare you with. "
                             "After that it goes on with all of them in turn. The items are learned from the rank you choose here. The key "
                             "stays on this PC. The app never reads while you play. Let it run in the background.", "small", "text",
                             wide - 40) + 16
            b.button(x + 20, bottom, "1. Get a key", lambda: webbrowser.open(KEY_PAGE), "plain", "key")
            b.put(x + 172, bottom + 23, "2. Paste it", "strong", "quiet")
            self.key_field.place(x + 262, bottom, 380)
            bottom += 52
            for title, part, options in (("Learn from", "learn", real_games.RANKS), ("Region", "server", real_games.SERVERS)):
                b.put(x + 20, bottom + 22, title, "strong", "quiet")
                b.chips(x + 112, bottom, [(o, o) for o in options], self.app.settings[part], lambda v, p=part: self.choose_source(p, v))
                bottom += 44
            bottom += 6
        b.card(x, y, wide, bottom - y, 14, "panel", under=start)
        return bottom

    # ----- What to build -----

    def items_row(self, b, x, y, wide, some, items, size=44):
        """Item pictures in building order with their names. Returns where it ends."""
        step, end = min(size * 2.1, wide / max(1, len(some))), y
        for n, item in enumerate(some):
            left, info = x + step * n, items.get(str(item), {"name": "?", "gold": 0})
            b.picture(left, y, "item", item, size, tip=f"{info['name']}, {info['gold']:,} gold")
            if n + 1 < len(some):
                b.icon(left + size + (step - size) / 2 - 8, y + size / 2 - 8, "next", "dim", 16)
            end = max(end, b.write(left, y + size + 5, info["name"], "tiny", "quiet", step - 14))
        return end

    def usual(self, b, x, y, wide, items):
        b.put(x, y + 14, "Usual builds", "head")
        y += 34
        found = builds.for_champion(self.key, self.role)
        if not found:
            return b.write(x, y, "No build list for this champion yet.", "body", "quiet", wide)
        for number, build in enumerate(found):
            if number:
                y += 18
            start = b.mark()
            b.put(x + 20, y + 26, "Usual" if not number else "Also good", "strong", "gold" if not number else "title")
            place = x + wide - 18
            if build["rune"]:
                place = b.put(place, y + 26, build["rune"], "small", "text", "e") - 28
                b.picture(place, y + 10, "rune", build["rune"], 24, tip=f"Main rune: {build['rune']}")
                place -= 16
            if build["boots"]:
                boots = items.get(str(build["boots"]), {}).get("name", "?")
                place = b.put(place, y + 26, boots, "small", "text", "e") - 30
                b.picture(place, y + 10, "item", build["boots"], 24, tip=f"Boots: {boots}")
            else:
                b.put(place, y + 26, "No boots" if build["boots"] == 0 else "Boots: depends on the enemies", "small", "quiet", "e")
            end = self.items_row(b, x + 20, y + 46, wide - 40, build["items"], items, 56)
            note = f"From {build['games']:,} real Master+ games as {build['role']}, patch {builds.PATCH}."
            if build["role"] != self.role:
                note = f"Hardly anybody plays this champion as {self.role}, so this is the build as {build['role']}, patch {builds.PATCH}."
            elif build["games"] < builds.FEW:
                note += " That is not much, so games in other roles count a little too."
            b.put(x + 20, end + 20, note, "tiny", "dim")
            b.card(x, y, wide, end + 32 - y, 14, "panel", under=start)
            y = end + 32
        return y

    def lanes(self, b, x, y, wide, items):
        found = item_logic.lane_examples(self.key, self.role, items, self.app.info["champions"], self.app.real_games_of(self.key, None)[0])
        if not found:
            return y - 30
        champions = self.app.champions
        first, rows, rivals = found
        b.put(x, y + 14, "How your lane changes it", "head")
        y = b.write(x, y + 24, f"The app's three options after {items[str(first)]['name']}, calculated for an example match without items on "
                    "the enemies.", "small", "quiet", wide) + 12
        half = (wide - 130) / 2
        for n, (rival, what) in enumerate(zip(rivals, ("attack damage", "magic damage"))):
            left = x + 130 + half * n
            b.champion(left, y, rival, 28, tip=champions[rival]["name"])
            b.put(left + 38, y + 19, f"Against {what}", "strong")
        y += 38
        colors = ("loss", "loss", "text", "win", "win")
        for number, (row, color) in enumerate(zip(rows, colors)):
            top = y + 44 * number
            b.line(x, top, x + wide, top)
            b.put(x, top + 27, row[0][0].upper() + row[0][1:], "strong", color)
            for n in (0, 1):
                for place, item in enumerate(row[n + 1]):
                    info = items[str(item)]
                    b.picture(x + 130 + half * n + 42 * place, top + 6, "item", item, 32, tip=f"{info['name']}, {info['gold']:,} gold")
        return y + 44 * len(rows)

    # ----- Real games -----

    def real(self, b, x, y, wide, items, name, games, patch):
        b.put(x, y + 14, "What real players build", "head")
        y += 26
        if not games:
            return b.write(x, y, "No real games read yet for this champion and role. Start reading at the top of this page.", "body", "quiet", wide)
        won = sum(g["win"] for g in games)
        y = b.write(x, y, f"{len(games)} games with {name} in this role on patch {real_games.public_patch(patch)}: {won} won "
                    f"({won / len(games):.0%}). The more games, the more exact the suggestions.", "small", "quiet", wide) + 14
        tables = [("First item", games, 0)]
        for state, words in ((-1, "when behind"), (0, "in an even lane"), (1, "when ahead")):
            tables.append((f"Second item {words}", [g for g in games if len(g["items"]) > 1 and g["items"][1][2] == state], 1))
        tables.append(("Third item", games, 2))
        for title, some, number in tables:
            some = [g for g in some if len(g["items"]) > number]
            if some:
                y = self.table(b, x, y, wide, items, title, some, number) + 20
        return y - 20

    @staticmethod
    def table(b, x, y, wide, items, title, some, number):
        """What was built, how often, and how often it won."""
        counted = {}
        for g in some:
            entry = counted.setdefault(g["items"][number][0], [0, 0])
            entry[0] += 1
            entry[1] += g["win"]
        b.put(x, y + 14, title, "strong", "title")
        b.put(x + wide - 80, y + 14, "Built", "small", "quiet", "e")
        b.put(x + wide, y + 14, "Won", "small", "quiet", "e")
        y += 22
        bar = 120
        for item, (n, wins) in sorted(counted.items(), key=lambda t: (-t[1][0], -t[1][1]))[:6]:
            info = items.get(str(item), {"name": "?", "gold": 0})
            b.picture(x, y + 3, "item", item, 26, tip=f"{info['name']}, {info['gold']:,} gold")
            b.put(x + 38, y + 21, info["name"], "body", width=wide - 38 - 190 - bar)
            b.bar(x + wide - 170 - bar, y + 12, bar, 8, n / len(some), "title")
            b.put(x + wide - 80, y + 21, f"{n} of {len(some)}", "small", "text", "e")
            b.put(x + wide, y + 21, f"{wins} ({wins / n:.0%})", "small", "text" if n >= 20 else "quiet", "e")
            y += 33
        return y

    def highest(self, b, x, y, wide, items, games):
        """The item orders with the highest win rate in real games."""
        enough, start = real_games.ORDER_ENOUGH, b.mark()
        top, x, wide = y, x + 22, wide - 44
        b.put(x, y + 36, "Highest win rate", "head")
        b.put(x, y + 56, f"From {len(games)} real games", "small", "quiet")
        y += 74
        for length, name in ((3, "Best order of 3 items"), (2, "Best order of 2 items"), (1, "Best first item")):
            orders, _ = real_games.item_orders(games, length)
            good = [o for o in orders if o[1] >= enough]
            b.put(x, y + 14, name, "strong", "title")
            y += 26
            if not good:
                text = ("Nobody finished that many items yet." if not orders else
                        f"Not enough games yet. The most played one has {orders[0][1]} of the {enough} games it needs:")
                y = b.write(x, y, text, "small", "quiet", wide) + 8
                if orders:
                    for n, item in enumerate(orders[0][0]):
                        b.picture(x + 42 * n, y, "item", item, 32, tip=items.get(str(item), {}).get("name", "?"))
                    y += 40
                y += 16
                continue
            order, n, wins = good[0]
            end = self.items_row(b, x, y, min(wide, 94 * len(order)), order, items)
            if length == 1:  # There is room next to one item.
                b.put(x + 108, y + 24, f"{wins / n:.0%}", "number", "win" if wins * 2 > n else "text")
                b.put(x + 108, y + 42, f"won, {n} games", "small", "quiet")
                y = end + 10
            else:
                next_x = b.put(x, end + 32, f"{wins / n:.0%}", "number", "win" if wins * 2 > n else "text")
                b.put(next_x + 8, end + 31, f"won, {n} games", "small", "quiet")
                y = end + 44
            for order, n, wins in good[1:3]:
                for place, item in enumerate(order):
                    b.picture(x + 32 * place, y, "item", item, 26, tip=items.get(str(item), {}).get("name", "?"))
                b.put(x + 32 * length + 8, y + 18, f"{wins / n:.0%}", "strong")
                b.put(x + 32 * length + 8 + FONTS["strong"].measure("100% "), y + 18, f"of {n} games", "small", "quiet")
                y += 34
            y += 16
        b.put(x, y + 14, "What counts", "strong", "title")
        y = b.write(x, y + 22, f"An order counts from {enough} games on. Only orders of the same length are compared, because players who "
                    "finish more items win more often. An order with few games needs a clearly better win rate to be first.",
                    "small", "quiet", wide) + 20
        b.card(x - 22, top, wide + 44, y - top, 14, "panel", under=start)
        return y
