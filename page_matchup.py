"""Matchups: choose your champion and the enemy, and see who wins, which items win there and what to look out for."""

import champ_select
import champion_tips
import matchups
import trends
from champ_select import ROLES
from champion_grid import ChampionGrid
from parts import MARGIN, Board
from review import count

LIST = 6


class MatchupPage:
    title, icon = "Matchups", "matchup"

    def __init__(self, app):
        self.app, self.role, self.me, self.rival, self.choosing = app, None, None, None, None
        self.board = Board(app.stage, app, self.paint)
        self.grid = ChampionGrid(self.board, app, self.chosen)

    def refresh(self):
        app = self.app
        self.board.show((app.version, self.role, self.me, self.rival, self.choosing, len(app.champions), app.shared.count,
                         app.reader and app.reader.games, repr(app.settings["mains"])))

    def escape(self):
        self.grid.field.set("")
        self.choose(None)

    def forget(self):
        """Another profile was opened. It begins with its own champions."""
        self.role = self.me = self.rival = self.choosing = None

    def choose(self, who):
        self.choosing = who
        self.board.go_to(0)
        self.refresh()

    def chosen(self, key):
        if self.choosing == "me":
            self.me = key
        else:
            self.rival = key
        self.grid.field.set("")
        self.choose(None)

    def choose_role(self, role):
        if role != self.role:
            self.role, self.me, self.rival = role, None, None
        self.refresh()

    def see(self, rival):
        self.rival = rival
        self.board.go_to(0)
        self.refresh()

    def begin(self, lanes):
        """What is open without a choice: the champion you play most in your role, and whom you met last with it."""
        app = self.app
        games = [g for g in trends.on_rift(app.shown_games) if g["champion"] in app.champions]
        self.role = self.role or app.my_role()
        if not self.me:
            mine = [k for k in app.mains()[self.role] if k in app.champions]
            most = max(({c for c, _ in lanes} & set(app.champions)), key=lambda c: (champ_select.add_up(lanes, c)[0], c), default=None)
            self.me = mine[0] if mine else most
        if not self.rival and self.me:
            met = [g["rival"]["champion"] for g in games if g["role"] == self.role and g["champion"] == self.me and g["rival"]]
            often = sorted(((games, rival) for (c, rival), (games, _) in lanes.items() if c == self.me and rival in app.champions), reverse=True)
            self.rival = next((k for k in met if k in app.champions), often[0][1] if often else None)

    # ----- The page -----

    def paint(self, b):
        app = self.app
        missing = app.missing(b)
        if missing:
            return missing
        x, wide = b.column()
        if self.choosing:
            b.button(x, 26, "Back", lambda: self.choose(None), "plain", "back")
            b.put(x + 106, 52, "Which champion do you play?" if self.choosing == "me" else "Who is the enemy in your lane?", "page")
            return self.grid.paint_all(b, x, 84, wide) + MARGIN
        self.role = self.role or app.my_role()
        lanes = app.lanes_of(self.role)
        self.begin(lanes)
        b.put(x, 62, "Matchups", "hero")
        b.put(x, 90, "Your champion against one enemy, from real ranked games.", "body", "quiet")
        b.chips(x, 106, [(r, r) for r in ROLES], self.role, self.choose_role)
        y = self.pair(b, x, 160, wide, lanes) + 28
        if self.me and self.rival:
            y = self.items(b, x, y, wide) + 28
            y = self.look_out(b, x, y, wide) + 28
        if self.me:
            y = self.lists(b, x, y, wide, lanes)
        return y + MARGIN

    def pair(self, b, x, y, wide, lanes):
        """Both champions, and the result in the middle."""
        champions, high, side = self.app.champions, 156, 330
        b.card(x, y, wide, high, 12, "panel")
        for who, key, left in (("me", self.me, x + 24), ("rival", self.rival, x + wide - side + 6)):
            if key:
                b.champion(left, y + 26, key, 76)
                b.put(left + 94, y + 48, "You" if who == "me" else "Enemy", "small", "quiet")
                b.put(left + 94, y + 74, champions[key]["name"], "head", width=side - 130)
            b.button(left + 94, y + 90, "Change" if key else "Choose", lambda w=who: self.choose(w), "plain", "champions")
        middle, room = x + wide / 2, wide - 2 * side
        if not self.me or not self.rival:
            b.write(middle, y + 56, "Choose both champions.", "body", "quiet", room, "n", "center")
            return y + high
        games, wins = lanes.get((self.me, self.rival), (0, 0))
        if games:
            share = 100 * wins / games
            color = "text" if games < matchups.ENOUGH else "win" if share >= 51 else "loss" if share <= 49 else "text"
            b.put(middle, y + 58, f"{share:.0f}%", "hero", color, "center")
            b.put(middle, y + 84, f"{champions[self.me]['name']} won {wins} of {count(games, 'real game')}", "body", "text", "center")
        else:
            b.put(middle, y + 70, "No real game of this yet", "strong", "quiet", "center")
        own = [g for g in self.app.shown_games if g["role"] == self.role and not g["aram"] and g["champion"] == self.me
               and g["rival"] and g["rival"]["champion"] == self.rival]
        text = f"You played this {len(own)} times and won {sum(g['win'] for g in own)}." if len(own) > 1 else (
            f"You played this once and {'won' if own[0]['win'] else 'lost'}." if own else "You did not play this yet.")
        if games and games < matchups.ENOUGH:
            text += f" Under {matchups.ENOUGH} real games luck still decides a lot."
        b.write(middle, y + 100, text, "small", "quiet", room, "n", "center")
        return y + high

    def items(self, b, x, y, wide):
        app, champions, items = self.app, self.app.champions, self.app.info["items"]
        me, rival = champions[self.me]["name"], champions[self.rival]["name"]
        games, _ = app.real_games_of(self.me, self.role)
        found = matchups.items_against(games, self.rival, champions, items)
        b.put(x, y + 14, "Items that win most here", "head")
        if not found["items"]:
            return b.write(x, y + 28, f"There {'are' if found['games'] != 1 else 'is'} {'only ' if found['games'] else ''}{count(found['games'], 'real game') if found['games'] else 'no real games'} with saved items of {me} against {'enemies like ' if found['alike'] else ''}"
                           f"{rival} in this role. That is too few to compare items.", "body", "quiet", wide)
        text = (f"There are too few games against exactly {rival}, so this counts {found['games']:,} games of {me} against all {found['kind']}."
                if found["alike"] else f"From {found['games']:,} games of {me} against {rival} with saved items.")
        y = b.write(x, y + 26, text + " Only the first 3 items count. Items with few games are ranked more carefully.", "small", "quiet", wide) + 12
        across, space = 3, 14
        cell = (wide - space * (across - 1)) / across
        for n, (item, played, wins, now, usual) in enumerate(found["items"][:LIST]):
            left, top = x + (cell + space) * (n % across), y + 92 * (n // across)
            b.card(left, top, cell, 78, 12, "panel")
            b.picture(left + 15, top + 15, "item", item, 48, 8)
            b.put(left + 78, top + 28, items[str(item)]["name"], "strong", width=cell - 90)
            b.put(left + 78, top + 47, f"Won {wins} of {played}, {100 * wins / played:.0f}%", "small", "win" if wins * 2 > played else "text")
            b.put(left + 78, top + 65, f"Built in {100 * now:.0f}% here, {100 * usual:.0f}% in all games", "small", "quiet", width=cell - 90)
        return y + 92 * ((min(LIST, len(found["items"])) - 1) // across + 1) - 14

    def look_out(self, b, x, y, wide):
        champions = self.app.champions
        b.put(x, y + 14, "What to look out for", "head")
        lines = [(self.rival, text) for text in matchups.look_out(self.rival, champions)]
        tip = champion_tips.tip(self.me, "lane", champions[self.me]["name"])
        if tip:
            lines.append((self.me, tip))
        start, top = b.mark(), y + 28
        y = top + 16
        for key, text in lines:
            b.champion(x + 20, y, key, 26)
            y = max(b.write(x + 60, y + 4, text, "body", "text", wide - 84), y + 26) + 10
        b.card(x, top, wide, y - top + 6, 12, "panel", under=start)
        return y + 6

    def lists(self, b, x, y, wide, lanes):
        """The easiest and the hardest enemies of this champion. A click opens the matchup."""
        champions = self.app.champions
        found = [r for r in matchups.results(lanes, self.me) if r[0] in champions]
        name = champions[self.me]["name"]
        b.put(x, y + 14, f"The easiest and hardest enemies of {name}", "head")
        if len(found) < 2:
            return b.write(x, y + 28, f"This needs at least two enemies with {matchups.LIST_ENOUGH} real games each. {name} in {self.role} does not have them yet.",
                           "body", "quiet", wide)
        half, most = (wide - 20) / 2, min(LIST, len(found) // 2)
        y += 30
        for left, title, rows in ((x, "Easiest", found[:most]), (x + half + 20, "Hardest", found[::-1][:most])):
            b.card(left, y, half, 44 + 46 * most, 12, "panel")
            b.put(left + 20, y + 28, title, "strong", "quiet")
            for n, (rival, games, wins, _) in enumerate(rows):
                top = y + 40 + 46 * n
                b.button_card(left + 8, top, half - 16, 42, champions[rival]["name"], lambda k=rival: self.see(k), 8, "panel", lit="raised")
                b.champion(left + 18, top + 5, rival, 32)
                b.put(left + 62, top + 26, champions[rival]["name"], "strong", width=half - 260)
                b.put(left + half - 80, top + 26, f"{wins} of {games} games", "small", "quiet", "e")
                b.put(left + half - 22, top + 26, f"{100 * wins / games:.0f}%", "strong", "win" if 2 * wins > games else "loss" if 2 * wins < games else "text", "e")
        return y + 44 + 46 * most
