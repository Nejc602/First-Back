"""Post game: the most important things about the match that just ended, on one page. It opens by itself after every match.

Everything about a game is in Match history. This page only shows what you should take with you into the next one.
"""

import ai_score
from ai_score import who_carried
from look import COLORS, mix
from match_history import clock, day, length_text, my_row, signed
from page_history import points_text
from parts import MARGIN, Board
from review import review

ART = 640


class PostPage:
    title, icon = "Post game", "post"

    def __init__(self, app):
        self.app, self.number = app, None
        self.board = Board(app.stage, app, self.paint)

    def refresh(self):
        app = self.app
        self.board.show((app.version, self.number, app.use_sample, len(app.champions), repr(app.settings["goal"]), app.goal_message, app.waiting_for_game()))

    def escape(self):
        self.show(None)

    def show(self, number):
        """Show this game. None is always the newest one."""
        self.number = number
        self.board.go_to(0)
        self.refresh()

    def game(self):
        games = self.app.shown_games
        return next((g for g in games if g["id"] == self.number), games[0] if games else None)

    def full(self, part="review"):
        page = self.app.pages["history"]
        page.open_game(self.game()["id"])
        page.part = part
        self.app.go("history")

    # ----- The page -----

    def paint(self, b):
        missing = self.app.missing(b)
        if missing:
            return missing
        g = self.game()
        if self.app.waiting_for_game():
            return b.nothing("time", "Your match is over", "League needs a moment until it tells the result. The review appears here by itself.")
        if not g:
            return b.nothing("post", "No finished game yet", "After your next match you see here what was important.", ("Show me a sample", self.app.toggle_sample))
        x, wide = b.column()
        found = review(g, self.app.champions)
        y = self.head(b, x, wide, g) + 18
        y = self.three(b, x, y, wide, g, found) + 16
        if g.get("chances"):
            y = self.turning(b, x, y, wide, g) + 16
        y = self.goal(b, x, y, wide, g)
        y = self.areas(b, x, y, wide, g) + 20
        end = b.button(x, y, "Open the full review", self.full, "gold", "history")
        if g.get("moments"):
            end = b.button(end + 8, y, "Every moment", lambda: self.full("moments"), "plain", "improve")
        if g.get("moments"):
            end = b.button(end + 8, y, "What to watch in the replay", lambda: self.full("replay"), "plain", "time")
        end = b.button(end + 8, y, "Share", lambda: self.app.share(g), "plain", "star")
        b.button(end + 8, y, "How to improve", lambda: self.app.go("improve"), "plain", "goal")
        return y + 36 + MARGIN

    def name(self, key):
        return self.app.champions.get(key, {}).get("name", key)

    def head(self, b, x, wide, g):
        """Won or lost, your champion, the score and what it changed."""
        color = "win" if g["win"] else "loss"
        b.picture(b.width - ART, 0, "art", g["champion"], ART, high=240)
        b.champion(x + 2, 30, g["champion"], 92, ring=COLORS[color])
        left = x + 118
        end = b.put(left, 62, "Victory" if g["win"] else "Defeat", "hero", color)
        b.put(end + 16, 62, f"{self.name(g['champion'])}{', ' + g['role'] if g['role'] else ''}", "name", "quiet")
        end = b.put(left, 92, f"{g['kills']} / {g['deaths']} / {g['assists']}", "number")
        end = b.put(end + 22, 92, f"{g['farm']} CS", "strong")
        end = b.put(end + 22, 92, length_text(g), "strong")
        if g.get("lp"):
            end = b.put(end + 22, 92, f"{signed(g['lp']['change'])} LP", "strong", "win" if g["lp"]["change"] > 0 else "loss")
        b.put(left, 118, f"{g['mode']}, {day(g)}" + (f", against {self.name(g['rival']['champion'])}" if g.get("rival") else ""), "small", "quiet")
        y = 146
        b.card(x, y, wide, 92, 12, "panel")
        b.ring(x + 58, y + 46, 68, [(g["score"] / 100, "gold")], g["score"], "number", 5)
        b.put(x + 110, y + 42, who_carried(g), "page")
        b.put(x + 110, y + 62, f"Place {g['place']} of {g['players']} in this game. Your teammates averaged {g['team_score']}.", "body", "quiet")
        b.put(x + 110, y + 80, ai_score.for_this_game(g) or "", "small", "quiet")
        some = g.get("items") or [{"id": i} for i in g.get("final") or ()]
        for n, item in enumerate(some[:6]):
            place = x + wide - 24 - 50 * (len(some[:6]) - n)
            b.picture(place, y + 20, "item", item["id"], 42, tip=self.app.info["items"].get(str(item["id"]), {}).get("name"))
            if "minute" in item:
                b.put(place + 21, y + 78, clock(item["minute"]), "tiny", "quiet", "center")
        return y + 92

    def three(self, b, x, y, wide, g, found):
        """One thing to keep, one thing that hurt, and one thing for the next game."""
        gap, start, ends = 14, b.mark(), []
        space = (wide - 2 * gap) / 3
        rows = (("Keep doing this", "check", "win", found["good"][:2] or ["Nothing stood out."]),
                ("This hurt most", "close", "loss", found["bad"][:2] or ["No big mistakes."]),
                ("In your next game", "goal", "gold", found["improve"][:1] or ["Play like this again."]))
        for n, (title, icon, color, lines) in enumerate(rows):
            left = x + (space + gap) * n + 20
            b.icon(left, y + 18, icon, color, 22)
            b.put(left + 32, y + 35, title, "head", color)
            top = y + 54
            for line in lines:
                top = b.write(left, top, line, "body", "text", space - 40) + 9
            ends.append(top + 8)
        for n in range(3):
            b.card(x + (space + gap) * n, y, space, max(ends) - y, 12, "panel", mix("panel", ("win", "loss", "gold")[n], .45), under=start)
        return max(ends)

    def turning(self, b, x, y, wide, g):
        """The chance to win as a curve, and the moments of yours that changed it most."""
        chances, high, half = g["chances"], 150, round(wide * .46)
        moments = [m for m in g["moments"] if m["kind"] in ("kill", "assist", "death", "monster", "building")]
        best = sorted((m for m in moments if m["points"] > 0), key=lambda m: -m["points"])[:2]
        worst = sorted((m for m in moments if m["points"] < 0), key=lambda m: m["points"])[:2]
        rows, history, start = best + worst, self.app.pages["history"], b.mark()
        b.put(x + 24, y + 34, "Your team's chance to win", "strong")
        left, right, top = x + 24, x + half, y + 50
        b.line(left, top + high / 2, right, top + high / 2, "line")
        b.put(left, top + high / 2 - 6, "50%", "tiny", "dim")
        last = max(1, len(chances) - 1)
        points = [((right - left) * n / last, 6 + (high - 12) * (1 - c / 100)) for n, c in enumerate(chances)]
        if len(points) > 1:
            b.image(left, top, b.shapes.curve(round(right - left), high, points, "gold", 2.5))
        for m in rows:
            n = min(last, m["at"] / 60)
            low = int(n)
            share = chances[low] + (chances[min(last, low + 1)] - chances[low]) * (n - low)
            b.card(left + (right - left) * n / last - 5, top + 6 + (high - 12) * (1 - share / 100) - 5, 10, 10, 5, "win" if m["points"] > 0 else "loss", "panel", 1)
        for minute in range(5, last + 1, 5):
            b.put(left + (right - left) * minute / last, top + high + 14, minute, "tiny", "dim", "center")
        place, a = x + half + 34, y + 18
        b.put(place, y + 34, "The moments that mattered", "strong")
        a = y + 48
        me = my_row(g)
        for m in rows:
            _, who, title, detail = history.moment(m, g)
            color = "win" if m["points"] > 0 else "loss"
            b.put(place, a + 20, f"{m['at'] // 60}:{m['at'] % 60:02d}", "label", "gold")
            b.put(place + 52, a + 20, title, "strong", width=wide - half - 34 - 52 - 90)
            b.put(x + wide - 24, a + 20, f"{points_text(m['points'])}%", "strong", color, "e")
            a += 34
        if me.get("plus") is not None:
            b.put(place, a + 22, f"All together: {points_text(me['plus'])} for good moments, {points_text(me['minus'])} for bad ones.", "small", "quiet",
                  width=wide - half - 60)
            a += 30
        end = max(top + high + 26, a + 14)
        b.card(x, y, wide, end - y, 12, "panel", under=start)
        return end

    def goal(self, b, x, y, wide, g):
        text, color = self.app.pages["history"].goal_text(g)
        if not text:
            return y
        b.card(x, y, wide, 46, 10, "panel")
        b.icon(x + 20, y + 15, "goal", color, 16)
        b.put(x + 46, y + 28, text, "strong", color, width=wide - 70)
        return y + 62

    def areas(self, b, x, y, wide, g):
        """The best and the weakest areas of the score, with the part of How to improve that belongs to them."""
        rows = sorted((a for a in ai_score.areas_in(g) if a[2] >= 4), key=lambda a: -a[1])
        if len(rows) < 6:
            return y
        start, space = b.mark(), (wide - 48 - 40) / 2
        for n, (title, some) in enumerate((("Strongest", rows[:3]), ("Weakest", rows[-3:][::-1]))):
            left = x + 24 + (space + 40) * n
            b.put(left, y + 32, title, "strong", ("win", "loss")[n])
            for m, (area, percent, _) in enumerate(some):
                line = y + 46 + 26 * m
                b.put(left, line + 14, ai_score.AREAS[area][0], "body")
                b.bar(left + 190, line + 6, space - 230, 8, percent / 100, "win" if percent >= 65 else "loss" if percent <= 35 else "title")
                b.put(left + space, line + 14, percent, "strong", "text", "e")
        b.card(x, y, wide, 46 + 26 * 3 + 18, 12, "panel", under=start)
        return y + 46 + 26 * 3 + 18
