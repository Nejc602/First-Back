"""Progress: after every 5 games a small report. It shows what got better and what got worse next to the 5 games before."""

import ai_score
import match_coach
import progress
from look import COLORS, mix
from match_history import day, signed
from parts import MARGIN, Board
from review import count

LAST = 12  # So many reports fit into the curve.


class ProgressPage:
    title, icon = "Progress", "progress"

    def __init__(self, app):
        self.app, self.chosen = app, None
        self.board = Board(app.stage, app, self.paint)

    def refresh(self):
        app = self.app
        self.board.show((app.version, self.chosen, app.use_sample, len(app.champions), len(app.progress["blocks"]), app.rank, repr(app.settings["goal"]),
                         ai_score.score_note()))
        if self.board.winfo_ismapped():
            app.report_seen()

    def escape(self):
        self.show(None)

    def show(self, number):
        """Open one report. None is the newest one."""
        self.chosen = number
        self.board.go_to(0)
        self.refresh()

    # ----- The page -----

    def paint(self, b):
        app = self.app
        missing = app.missing(b)
        if missing:
            return missing
        x, wide = b.column()
        reports, waiting = progress.ready(app.progress, app.games), progress.waiting(app.progress, app.games)
        if not reports:
            return b.nothing("progress", "Your first progress report comes after 5 games",
                             f"{count(waiting, 'game')} of {progress.GAMES} played. Then the app compares every 5 games with the 5 before.")
        b.put(x, 62, "Progress", "hero")
        b.put(x, 90, "After every 5 games the app compares them with the 5 games before.", "body", "quiet")
        self.next_one(b, x + wide, 44, waiting)
        number = self.chosen if self.chosen in dict(reports) else reports[-1][0]
        y = self.curve(b, x, 114, wide, reports, number) + 16
        return self.report(b, x, y, wide, app.report(number)) + MARGIN

    def next_one(self, b, right, y, waiting):
        """How far the next report is."""
        for n in range(progress.GAMES):
            b.card(right - 18 * (progress.GAMES - n), y, 12, 12, 6, "gold" if n < waiting else "raised")
        b.put(right - 18 * progress.GAMES - 12, y + 11, f"Next report in {count(progress.GAMES - waiting, 'game')}", "small", "quiet", "e")

    def curve(self, b, x, y, wide, reports, chosen):
        """Your average AI score in every report. A click opens it."""
        some, high = reports[-LAST:], 190
        b.card(x, y, wide, high, 12, "panel")
        b.put(x + 24, y + 34, "Average AI score, 5 games each", "strong")
        b.put(x + wide - 24, y + 34, "Click a dot to open its report", "small", "dim", "e")
        scores = [progress.mean(g["score"] for g in games) for _, games in some]
        low, top = min(40, min(scores) - 8), max(60, max(scores) + 8)
        left, room = x + 70, wide - 140
        base, tall = y + high - 40, high - 100

        def place(n):
            return left + (room * n / (len(some) - 1) if len(some) > 1 else room / 2), base - (scores[n] - low) / (top - low) * tall

        average = base - (50 - low) / (top - low) * tall
        b.line(x + 24, average, x + wide - 24, average, "line")
        b.put(x + 24, average - 6, "50", "tiny", "dim")
        if len(some) > 1:
            b.image(left, y + 40, b.shapes.curve(room, high - 60, [(place(n)[0] - left, place(n)[1] - y - 40) for n in range(len(some))],
                                                 mix("panel", "title", .75)))
        for n, (number, games) in enumerate(some):
            (px, py), on = place(n), number == chosen
            size = 16 if on else 10
            if on:
                b.card(px - 1, py, 2, base - py + 8, 1, mix("panel", "gold", .4))
            b.card(px - size / 2, py - size / 2, size, size, size / 2, "gold" if on else "title", "panel", 2)
            b.put(px, py - 14, f"{scores[n]:.0f}", "strong" if on else "small", "gold" if on else "quiet", "center")
            b.put(px, base + 24, f"{day(games[0]).split(' ')[0]}", "tiny", "text" if on else "dim", "center")
            won = sum(g["win"] for g in games)
            half = min(40, room / max(1, len(some) - 1) / 2)
            b.area(px - half, y + 44, px + half, y + high - 4, f"Report {number}", lambda i=number: self.show(i), tip=(
                f"Report {number}, {day(games[0]).split(' ')[0]} to {day(games[-1]).split(' ')[0]}: AI score {scores[n]:.0f}, {won} of "
                f"{len(games)} won."))
        return y + high

    # ----- One report -----

    def report(self, b, x, y, wide, found):
        """The result in words, your rank, the games, and every number before and now."""
        title, color, words = progress.verdict(found)
        start, half = b.mark(), round(wide * .5)
        days = [day(g).split(" ")[0] for g in (found["games"][0], found["games"][-1])]
        b.put(x + 24, y + 34, f"Report {found['number']}, {days[0]}" + (f" to {days[1]}" if days[0] != days[1] else ""), "small", "quiet")
        b.put(x + 24, y + 72, title, "big", color)
        a = b.write(x + 24, y + 86, words, "body", "text", half - 40)
        steps = sorted((r for r in found["better"] + found["worse"] if not r["for_role"]), key=lambda r: r["change"])
        if steps and steps[-1]["state"] > 0:
            a = self.step(b, x + 24, a + 12, "improve", "win", f"Biggest step forward: {self.named(steps[-1])}.", half - 40)
        a = self.work_on(b, x + 24, a + 14, half - 40, found)
        c = self.side(b, x + half + 20, y + 24, wide - half - 44, found)
        y = max(a, c) + 22
        y = self.table(b, x + 24, y, wide - 48, found) + 18
        top = 114 + 190 + 16
        b.card(x, top, wide, y - top, 12, "panel", under=start)
        return y

    def named(self, row):
        return f"{row['name'][0].lower() if row['name'][:2] not in ('CS', 'XP') else row['name'][0]}{row['name'][1:]}, {row['before']} to {row['now']}"

    def work_on(self, b, x, y, wide, found):
        """What to work on next: the number, what to do about it, and a button that makes it your goal."""
        step = progress.next_step(found)
        if not step:
            return y
        start, row, aim = b.mark(), step["row"], step["aim"]
        name = row["name"][0].lower() + row["name"][1:] if row["name"][:2] not in ("CS", "XP") else row["name"]
        b.icon(x + 16, y + 16, "goal", "gold", 16)
        b.put(x + 42, y + 29, "Work on this next", "strong", "gold")
        end = b.write(x + 16, y + 42, f"{name[0].upper()}{name[1:]}: {row['before']} to {row['now']}." if step["worse"] else
                      f"{name[0].upper()}{name[1:]}: {row['now']}. Better than only {row['to']:.0f} of 100 players in your role.", "strong", "text", wide - 32) + 4
        end = b.write(x + 16, end, step["tip"], "body", "text", wide - 32) + 10
        goal = self.app.settings["goal"] or {}
        text = match_coach.goal_text(aim, start=True)
        if (aim["topic"], aim["limit"]) == (goal.get("topic"), goal.get("limit")):
            b.icon(x + 16, end + 3, "check", "win", 16)
            b.put(x + 40, end + 16, f"This is your goal: {text[0].lower()}{text[1:]}.", "strong", "win", width=wide - 56)
            end += 30
        else:
            b.button(x + 16, end, f"Make it my goal: {text[0].lower()}{text[1:]}", lambda: self.app.choose_goal(aim), "gold", high=34)
            end += 48
        b.card(x, y, wide, end - y, 10, "raised", under=start)
        return end

    def step(self, b, x, y, icon, color, text, room):
        b.icon(x, y + 2, icon, color, 16)
        return b.write(x + 26, y, text, "body", "text", room - 26)

    def side(self, b, x, y, wide, found):
        """Your rank and the games of the report, next to the ones before."""
        rank, known = found["rank"], [g["lp"]["change"] for g in found["games"] if g.get("lp")]
        if rank:
            before, after = (r.rpartition(", ") for r in (rank["before"], rank["after"]))
            b.picture(x - 6, y - 8, "rank", after[0].split()[0], 70)
            end = b.put(x + 76, y + 26, after[0], "head")
            b.put(end + 8, y + 26, after[2], "body", "quiet")
            change = rank["change"]
            end = b.put(x + 76, y + 50, f"{signed(change)} LP", "strong", "win" if change > 0 else "loss" if change < 0 else "text")
            b.put(end + 8, y + 50, f"from {before[0]}, {before[2]}", "small", "quiet")
        elif known and self.app.rank:
            _, name, points = self.app.rank
            b.picture(x - 6, y - 8, "rank", name.split()[0], 70)
            b.put(x + 76, y + 26, name if found["games"][-1] is progress.counted(self.app.games)[-1] else "Your rank", "head")
            end = b.put(x + 76, y + 50, f"{signed(sum(known))} LP", "strong", "win" if sum(known) > 0 else "loss")
            b.put(end + 8, y + 50, f"from the {count(len(known), 'game')} with known LP", "small", "quiet")
        else:
            b.put(x, y + 20, "Your rank", "strong", "quiet")
            b.put(x, y + 42, "The app did not run yet, so it does not know your LP from then.", "small", "dim", width=wide)
        y += 80
        for title, games, on in (("These 5 games", found["games"], True), ("The 5 before", found["before"], False)):
            if not games:
                continue
            won = sum(g["win"] for g in games)
            b.put(x, y + 16, title, "strong", "text" if on else "quiet")
            b.put(x, y + 34, f"{won} won, {len(games) - won} lost", "small", "quiet")
            for n, g in enumerate(games):
                b.champion(x + 128 + 46 * n, y + 2, g["champion"], 34, ring=COLORS["win" if g["win"] else "loss"], dark=not on, tip=(
                    f"{self.app.champions.get(g['champion'], {}).get('name', g['champion'])}, {g['role']}, {'won' if g['win'] else 'lost'}, "
                    f"AI score {g['score']}, {day(g)}"))
                b.area(x + 128 + 46 * n, y + 2, x + 162 + 46 * n, y + 36, f"Open game {g['id']}", lambda i=g["id"]: self.open_game(i))
            y += 50
        return y

    def open_game(self, number):
        self.app.pages["history"].open_game(number)
        self.app.go("history")

    def table(self, b, x, y, wide, found):
        """Every number before and now. The line shows the step from 0 to 100: how many of 100 real players did worse."""
        columns = (x + wide - 190, x + wide - 100, x + wide)
        track = x + 250
        long = columns[0] - 80 - track
        b.put(track, y + 14, "Weak", "small", "dim")
        b.put(track + long / 2, y + 14, "Average", "small", "dim", "center")
        b.put(track + long, y + 14, "Strong", "small", "dim", "e")
        for head, place in zip(("Before", "Now", ""), columns):
            b.put(place, y + 14, head, "small", "quiet", "e")
        y += 24
        for r in found["rows"]:
            color = {1: "win", -1: "loss", 0: "text", None: "text"}[r["state"]]
            b.line(x, y, x + wide, y)
            b.put(x, y + 27, r["name"], "strong" if r is found["score"] else "body")
            b.card(track, y + 20, long, 3, 1.5, "raised")
            b.line(track + long / 2, y + 16, track + long / 2, y + 27, "line")
            if r["to"] is not None:
                now = track + long * r["to"] / 100
                if r["from"] is not None:
                    then = track + long * r["from"] / 100
                    b.card(min(now, then), y + 19, abs(now - then), 5, 2.5, mix("panel", color if r["state"] else "quiet", .6))
                    b.card(then - 5, y + 16, 10, 10, 5, "panel", "quiet", 2)
                b.card(now - 8, y + 13, 16, 16, 8, color if r["state"] else "quiet", "panel", 2)
            b.put(columns[0], y + 27, r["before"], "body", "quiet", "e")
            b.put(columns[1], y + 27, r["now"], "strong", "text", "e")
            b.put(columns[2], y + 27, {1: "Better", -1: "Worse", 0: "Same", None: ""}[r["state"]] + "*" * r["for_role"], "strong",
                  color if r["state"] else "dim", "e")
            if r["to"] is not None:
                b.area(x, y + 2, x + wide, y + 40, tip=f"{r['name']}: better than {r['to']:.0f} of 100 players with your role and champion type" + (
                    f", before {r['from']:.0f}." if r["from"] is not None else "."))
            y += 42
        note = "The dots show how many of 100 real players with the same role and type of champion did worse. A hollow dot is before."
        if found["for_role"]:
            note += " * Better or worse for the roles you played: a jungler, for example, has less CS than a mid laner."
        return b.write(x, y + 8, note, "small", "dim", wide)
