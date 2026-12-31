"""New patch: what it changed for the champions you play and the items you build, from Riot's own data and from real games."""

import webbrowser

import patches
import real_games
import trends
from champ_select import ROLES
from parts import MARGIN, Board
from review import count

ENOUGH = 100  # Real games in both patches, before their win rates are compared.
COLORS_OF = {1: "win", -1: "loss", 0: "text"}


class PatchPage:
    title, icon = "New patch", "patch"

    def __init__(self, app):
        self.app, self.all, self.cache, self.cached = app, False, {}, None
        self.board = Board(app.stage, app, self.paint)

    def refresh(self):
        app = self.app
        self.board.show((app.version, self.all, len(app.champions), app.shared.count, app.patches.note, bool(app.patches.found), repr(app.settings["mains"])))

    def escape(self):
        self.board.go_to(0)

    def forget(self):
        self.all = False

    def flip(self):
        self.all = not self.all
        self.refresh()

    # ----- What is yours -----

    def my_champions(self):
        """[(champion, role), ...] you chose or really play, each one once."""
        found = {}
        for role in ROLES:
            for key in self.app.mains()[role]:
                found.setdefault(key, role)
        played = [(g["champion"], g["role"]) for g in trends.on_rift(self.app.shown_games)]
        for key, role in sorted(set(played), key=lambda p: (-played.count(p), p)):
            found.setdefault(key, role)
        order = [c for c, _ in played]
        return sorted(((k, r) for k, r in found.items() if k in self.app.champions), key=lambda p: -order.count(p[0]))[:12]

    def my_items(self, mine):
        """Items real players of your champions finish, and the ones from your own games."""
        items, found = self.app.info["items"], {}
        for key, role in mine:
            games, _ = self.app.real_games_of(key, role)
            counted = {}
            for g in games:
                for item in {i[0] for i in g["items"]}:
                    counted[item] = counted.get(item, 0) + 1
            for item, n in counted.items():
                if n >= max(5, .1 * len(games)):
                    found.setdefault(str(item), []).append(key)
        return {k: v for k, v in found.items() if k in items}

    def games_of(self, key, role):
        """{patch: ...} of one champion, kept until new games come."""
        now = (self.app.shared.count, self.app.reader and self.app.reader.games)
        if now != self.cached:
            self.cache, self.cached = {}, now
        if (key, role) not in self.cache:
            self.cache[key, role] = real_games.by_patch(key, role)
        return self.cache[key, role]

    # ----- The page -----

    def paint(self, b):
        app = self.app
        missing = app.missing(b)
        if missing:
            return missing
        x, wide = b.column()
        found = app.patches.found
        name = real_games.public_patch(real_games.short_patch(app.info["patch"]))
        b.put(x, 62, f"What patch {name} changed", "hero")
        if not found:
            return b.write(x, 82, app.patches.note, "body", "quiet", wide) + MARGIN
        before = real_games.public_patch(real_games.short_patch(found["before"]))
        y = b.write(x, 78, f"Next to patch {before}. Green is better, red is worse. Riot's data has basic numbers, cooldowns, costs, ranges and items. "
                    "It does not have the damage of abilities. That is only in the patch notes.", "body", "quiet", min(wide, 900)) + 14
        b.button(x, y, "Open Riot's patch notes", lambda: webbrowser.open(patches.NOTES), "gold", "news")
        y += 66
        mine = sorted(self.my_champions(), key=lambda p: p[0] not in found["champions"])  # Changed ones first.
        y = self.champions(b, x, y, wide, found, mine) + 28
        y = self.items(b, x, y, wide, found, self.my_items(mine)) + 28
        return self.everything(b, x, y, wide, found, {k for k, _ in mine}) + MARGIN

    def lines(self, b, x, y, wide, changes):
        """Every change with the number before and now."""
        for what, old, new, better in changes:
            b.put(x, y + 14, what, "small", "quiet", width=wide * .42)
            b.put(x + wide * .44, y + 14, f"{old} to {new}" if old else new, "small", COLORS_OF[better], width=wide * .56)
            y += 21
        return y

    def champions(self, b, x, y, wide, found, mine):
        b.put(x, y + 14, "Your champions", "head")
        if not mine:
            return b.write(x, y + 28, "Play some games, or choose your champions in My champions. Then their changes are here.", "body", "quiet", wide)
        y, half = y + 30, (wide - 16) / 2
        for n in range(0, len(mine), 2):
            tall, begin = 0, b.mark()
            pair = mine[n:n + 2]
            for place, (key, role) in enumerate(pair):
                left = x + (half + 16) * place
                b.champion(left + 18, y + 16, key, 44)
                b.put(left + 76, y + 34, self.app.champions[key]["name"], "strong")
                b.put(left + 76, y + 54, role, "small", "quiet")
                changes = found["champions"].get(key)
                end = self.lines(b, left + 18, y + 70, half - 36, changes) if changes else b.write(
                    left + 18, y + 72, "No basic number changed.", "small", "quiet", half - 36)
                end = b.write(left + 18, end + 4, self.real(key, role, found), "small", "text", half - 36) + 14
                tall = max(tall, end - y)
            for place in range(len(pair)):
                b.card(x + (half + 16) * place, y, half, tall, 12, "panel", under=begin)
            y += tall + 14
        return y - 14

    def real(self, key, role, found):
        """The win rate and the first item of real players in both patches, or why there is none."""
        games, items = self.games_of(key, role), self.app.info["items"]
        now, old = (games.get(real_games.short_patch(found[k])) for k in ("patch", "before"))
        if not now or not old or min(now[0], old[0]) < ENOUGH:
            return (f"Real players win {100 * now[1] / now[0]:.1f}% of {count(now[0], 'game')} now. " if now else "No real games of this patch yet. ") + (
                f"Before: {count(old[0], 'game')}, too few to compare." if old else "The patch before is not saved.")
        text = f"Real players win {100 * now[1] / now[0]:.1f}% of {now[0]:,} games now. Before: {100 * old[1] / old[0]:.1f}% of {old[0]:,}."
        first, last = (max(p[2], key=p[2].get, default=None) for p in (now, old))
        if first and last and first != last and str(first) in items and str(last) in items:
            text += f" The most usual first item is now {items[str(first)]['name']}, before it was {items[str(last)]['name']}."
        return text

    def items(self, b, x, y, wide, found, mine):
        b.put(x, y + 14, "Items of your champions", "head")
        changed = [k for k in mine if k in found["items"]]
        if not changed:
            return b.write(x, y + 28, "None of the items your champions usually build changed." if mine else
                           "There are no real games of your champions yet, so the app does not know their usual items.", "body", "quiet", wide)
        return self.item_cards(b, x, y + 30, wide, found, changed, mine)

    def item_cards(self, b, x, y, wide, found, keys, mine=None):
        items, half = self.app.info["items"], (wide - 16) / 2
        for n in range(0, len(keys), 2):
            pair = keys[n:n + 2]
            tall = max(70, 48 + 21 * max(len(found["items"][k]) for k in pair) + 10)
            for place, key in enumerate(pair):
                left = x + (half + 16) * place
                b.card(left, y, half, tall, 12, "panel")
                b.picture(left + 16, y + 14, "item", int(key), 40, 8)
                b.put(left + 70, y + 32, items[key]["name"], "strong", width=half - 230)
                for spot, champion in enumerate((mine or {}).get(key, [])[:5]):
                    b.champion(left + half - 42 - 28 * spot, y + 14, champion, 24)
                self.lines(b, left + 70, y + 42, half - 90, found["items"][key])
            y += tall + 14
        return y - 14

    def everything(self, b, x, y, wide, found, mine):
        champions, items = self.app.champions, self.app.info["items"]
        others = sorted((k for k in found["champions"] if k in champions and k not in mine), key=lambda k: champions[k]["name"])
        rest = sorted((k for k in found["items"] if k in items), key=lambda k: items[k]["name"])
        b.put(x, y + 14, "Everything else", "head")
        news = [f"New champion: {champions[k]['name']}." for k in found["new_champions"] if k in champions]
        news += [f"New item: {items[k]['name']}." for k in found["new_items"] if k in items]
        news += [f"Gone from the shop: {name}." for name in found["gone_items"]]
        y = b.write(x, y + 26, " ".join([f"{count(len(others), 'other champion')} and {count(len(rest), 'item')} changed.", *news]), "body", "quiet", wide) + 12
        if not others and not rest:
            return y
        b.button(x, y, "Hide them" if self.all else "Show them", self.flip, "plain", "list")
        y += 52
        if not self.all:
            return y - 16
        half = (wide - 16) / 2
        for n in range(0, len(others), 2):
            pair = others[n:n + 2]
            tall = max(70, 48 + 21 * max(len(found["champions"][k]) for k in pair) + 10)
            for place, key in enumerate(pair):
                left = x + (half + 16) * place
                b.card(left, y, half, tall, 12, "panel")
                b.champion(left + 16, y + 14, key, 40)
                b.put(left + 70, y + 32, champions[key]["name"], "strong")
                self.lines(b, left + 70, y + 42, half - 90, found["champions"][key])
            y += tall + 14
        return self.item_cards(b, x, y, wide, found, rest)
