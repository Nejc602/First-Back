"""What to play: which of your champions win and which do not, what else could suit you, and when you play best."""

import trends
from champ_select import ROLES
from parts import MARGIN, Board
from review import count

SAY = {"more": ("Play more", "win"), "keep": ("Keep playing", "text"), "less": ("Play less", "loss"), "few": ("Too few games", "quiet")}
ROW = 58


class ClimbPage:
    title, icon = "What to play", "climb"

    def __init__(self, app):
        self.app, self.role = app, None
        self.board = Board(app.stage, app, self.paint)

    def refresh(self):
        app = self.app
        self.board.show((app.version, self.role, len(app.champions), app.shared.count, app.reader and app.reader.games, app.use_sample))

    def escape(self):
        self.board.go_to(0)

    def forget(self):
        self.role = None

    def choose_role(self, role):
        self.role = role
        self.refresh()

    # ----- The page -----

    def paint(self, b):
        app = self.app
        missing = app.missing(b)
        if missing:
            return missing
        games = trends.on_rift(app.shown_games)
        if not games:
            return b.nothing("climb", "Your games are needed for this", "Open League and sign in. Your last games are loaded by themselves.")
        x, wide = b.column()
        role = self.role or app.my_role()
        lanes = app.lanes_of(role)
        b.put(x, 62, "What to play", "hero")
        b.put(x, 90, f"From your last {count(len(games), 'game')} on Summoner's Rift, next to what real players win with the same champion.", "body", "quiet")
        played = [g["role"] for g in games]
        b.chips(x, 106, [(f"{r}  {played.count(r)}" if r in played else r, r) for r in ROLES], role, self.choose_role)
        y = self.mine(b, x, 164, wide, trends.champions_of(games, role, lanes), role) + 30
        y = self.others(b, x, y, wide, trends.worth_a_try(games, role, lanes, app.champions), role) + 30
        return self.when(b, x, y, wide) + MARGIN

    def mine(self, b, x, y, wide, rows, role):
        b.put(x, y + 14, "Your champions", "head")
        rows = [r for r in rows if r["champion"] in self.app.champions][:12]
        if not rows:
            return b.write(x, y + 28, f"You did not play {role} in these games.", "body", "quiet", wide)
        y += 30
        places = [x + 18, x + wide * .30, x + wide * .47, x + wide * .60, x + wide * .80]
        b.card(x, y, wide, 40 + ROW * len(rows), 12, "panel")
        for place, text, tip in zip(places, ("Champion", "You won", "Your AI score", "Real players win", "Our advice"),
                                    (None, None, "50 is the average player of your rank and role.", f"All saved ranked games of this champion in {role}.",
                                     f"Your results and AI score, put together with real players. Real players count like {trends.PULL} of your games, "
                                     "so a few lucky games do not decide.")):
            b.put(place, y + 26, text, "small", "quiet")
            if tip:
                b.area(place - 4, y + 10, place + 130, y + 32, tip=tip)
        for n, r in enumerate(rows):
            top = y + 40 + ROW * n
            b.line(x + 18, top, x + wide - 18, top)
            middle = top + 34
            b.champion(places[0], top + 9, r["champion"], 40)
            b.put(places[0] + 54, middle, self.app.champions[r["champion"]]["name"], "strong", width=places[1] - places[0] - 64)
            b.put(places[1], middle, f"{r['wins']} of {r['games']}, {100 * r['wins'] / r['games']:.0f}%", "strong")
            b.put(places[2], middle, f"{r['score']:.0f}", "strong", "win" if r["score"] >= 55 else "loss" if r["score"] < 45 else "text")
            played, wins = r["real"]
            b.put(places[3], middle, f"{100 * wins / played:.1f}% of {played:,} games" if played else "No games saved", "body", "text" if played else "dim")
            words, color = SAY[r["say"]]
            b.put(places[4], middle - (8 if r["expect"] is not None else 0), words, "strong", color)
            if r["expect"] is not None:
                b.put(places[4], middle + 11, f"{100 * r['expect']:.0f}% expected", "small", "quiet")
        return y + 40 + ROW * len(rows)

    def others(self, b, x, y, wide, found, role):
        b.put(x, y + 14, "Could suit you too", "head")
        if not found:
            return b.write(x, y + 28, f"No other champion in {role} wins clearly more than half of at least {trends.NEW_ENOUGH} real games right now.", "body", "quiet", wide)
        y = b.write(x, y + 26, f"You do not play these in {role} yet, and they win with real players. One new champion at a time is enough.", "small", "quiet", wide) + 12
        cell = (wide - 28) / 3
        for n, (key, played, wins, alike) in enumerate(found):
            left, name = x + (cell + 14) * n, self.app.champions[key]["name"]
            b.button_card(left, y, cell, 84, name, lambda k=key: self.see_builds(k, role), 12, "panel", lit="raised", tip=f"See the builds of {name}")
            b.champion(left + 16, y + 16, key, 52)
            b.put(left + 84, y + 30, name, "strong", width=cell - 96)
            b.put(left + 84, y + 50, f"{100 * wins / played:.1f}% of {played:,} games won", "small", "win", width=cell - 96)
            b.put(left + 84, y + 68, "Plays like your best champions" if alike else "Plays differently from yours", "small", "quiet", width=cell - 96)
        return y + 84

    def see_builds(self, key, role):
        self.app.pages["builds"].show(key, role)
        self.app.go("builds")

    def when(self, b, x, y, wide):
        """How you play after losses, and at which time of the day."""
        games, half = self.app.shown_games, (wide - 20) / 2
        b.put(x, y + 14, "When you play best", "head")
        y += 30
        after, hours = trends.after_losses(games), trends.by_hour(games)
        for left, title, rows in ((x, "After losses in the same session", after), (x + half + 20, "Time of the day", hours)):
            b.card(left, y, half, 210, 12, "panel")
            b.put(left + 20, y + 30, title, "strong", "quiet")
            for n, (words, played, wins, score) in enumerate(rows):
                line = y + 62 + 28 * n
                b.put(left + 20, line, words, "body", "text" if played else "dim", width=half - 250)
                b.put(left + half - 120, line, f"{wins} of {played} won" if played else "No games", "body", "text" if played else "dim", "e")
                if played:
                    b.put(left + half - 20, line, f"AI score {score:.0f}", "small", "quiet", "e")
        b.write(x + 20, y + 156, self.advice(after), "small", "quiet", half - 40)
        best = [r for r in hours if r[1] >= 10]
        text = "A time counts from 10 games on."
        if len(best) > 1:
            top, low = max(best, key=lambda r: r[2] / r[1]), min(best, key=lambda r: r[2] / r[1])
            if top[2] / top[1] - low[2] / low[1] >= .1:
                text = f"You win most in this time: {top[0].split(',')[0].lower()}. Fewest: {low[0].split(',')[0].lower()}."
            else:
                text = "The time of the day makes no clear difference for you."
        b.write(x + half + 40, y + 180, text, "small", "quiet", half - 40)
        return y + 210

    def advice(self, after):
        fresh, _, late = after
        if min(fresh[1], late[1]) < trends.AFTER_ENOUGH:
            return "The app counts losses in a row without a break of 2 hours. From 10 games after 2 or more losses on, it says what that does to you."
        gap = fresh[2] / fresh[1] - late[2] / late[1]
        if gap >= .1:
            return f"You win {100 * gap:.0f} of 100 games fewer after 2 or more losses. Stop there and take a real break."
        return "You do not play worse after losses. The app still reminds you to take a break after 3 in a row."
