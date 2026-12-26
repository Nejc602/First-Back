"""Match history: your finished games as big rows. A click opens a game and shows how you did in every area, what was good, what was
bad and what to improve."""

import ai_score
import match_coach
import progress
from ai_score import who_carried
from look import mix
from match_history import clock, day, length_text, signed
from parts import MARGIN, Board
from review import count, review, taken

SHOWN = 25  # Games at first. More with a button.
REVIEW = (("good", "What was good", "win", "check", "Nothing stood out."),
          ("bad", "What was bad", "loss", "close", "No big mistakes."),
          ("improve", "What to improve", "title", "improve", "Keep playing like this."))
ROW = 88


class HistoryPage:
    title, icon = "Match history", "history"

    def __init__(self, app):
        self.app, self.open, self.touched, self.shown = app, None, False, SHOWN
        self.places = {}
        self.board = Board(app.stage, app, self.paint)

    def refresh(self):
        app = self.app
        self.board.show((app.version, self.open, self.touched, self.shown, app.history_note, app.goal_message, repr(app.settings["goal"]),
                         app.use_sample, len(app.champions), ai_score.score_note(), app.new_report()))

    def escape(self):
        self.click(self.open)

    def opened(self):
        """The number of the open game. The newest one is open until you click something."""
        games = self.app.shown_games
        if not self.touched and games:
            return games[0]["id"]
        return self.open

    def click(self, number):
        self.open = None if self.opened() == number else number
        self.touched = True
        self.refresh()

    def open_game(self, number):
        """Show this game, for example right after a match."""
        self.open, self.touched = number, True
        self.board.go_to(0)

    def more(self):
        self.shown += SHOWN
        self.refresh()

    # ----- The page -----

    def paint(self, b):
        app, games = self.app, self.app.shown_games
        missing = app.missing(b)
        if missing:
            return missing
        if not games:
            return b.nothing("history", "No finished games yet", "Open League. Your last games appear here within a minute. "
                             f"{app.history_note}", ("Look again", app.history_wake.set))
        x, wide = b.column()
        b.put(x, 62, "Match history", "hero")
        b.button(x + wide, 34, "Refresh", app.history_wake.set, "plain", "refresh", anchor="e")
        b.put(x, 90, app.history_note if not app.use_sample else "Made-up games, to see how it looks.", "small", "quiet", width=wide - 20)
        y = self.form(b, x, 114, wide, games) + 16
        y = self.news(b, x, y, wide)
        for game in games[:self.shown]:
            self.places[game["id"]] = y
            y = self.row(b, x, y, wide, game) + 8
        if len(games) > self.shown:
            b.button(x, y + 8, f"Show {min(SHOWN, len(games) - self.shown)} older games", self.more, "plain")
            y += 52
        return y + MARGIN

    def form(self, b, x, y, wide, games):
        """Your last 20 games in a few numbers, and as small bars. Their height is the AI score."""
        recent, plan = games[:20], self.app.plan_data
        wins, high = sum(g["win"] for g in recent), 128 if plan else 96
        b.card(x, y, wide, high, 12, "panel")
        carried, lifted = (sum(who_carried(g) == text for g in recent) for text in ("You carried", "Your team carried"))
        gained = [g["lp"]["change"] for g in recent if g.get("lp")]
        lp = sum(gained)
        tiles = [(f"{wins} won, {len(recent) - wins} lost", f"in your last {len(recent)} games", "text", None),
                 (f"{sum(g['score'] for g in recent) / len(recent):.0f}", "average AI score", "gold", ai_score.score_note()),
                 (f"You {carried}, team {lifted}", "who carried how often", "text", "In how many of these games you were clearly better than your "
                  "teammates, and in how many they were clearly better than you.")]
        if gained:
            tiles.append((f"{signed(lp)} LP", f"in {count(len(gained), 'game')}", "win" if lp > 0 else "loss" if lp < 0 else "text",
                          "Only games with known LP. League does not save the LP of old games, so the app counts from the first one it saw."))
        bars = len(recent) * 13
        left, room = x + 24, wide - bars - 80
        steps = [.32, .23, .28, .17] if len(tiles) == 4 else [.4, .28, .32]
        for (number, words, color, tip), share in zip(tiles, steps):
            b.put(left, y + 45, number, "number", color)
            b.put(left, y + 68, words, "small", "quiet", width=room * share - 12)
            if tip:
                b.area(left - 6, y + 18, left + room * share - 14, y + 78, tip=tip)
            left += room * share
        if plan:
            problem = f"Biggest problem: {plan['topics'][0]['name']}." if plan["topics"] else "No clear problem in these games."
            end = b.put(x + 24, y + 104, problem, "body", "text")
            b.button(end + 4, y + 86, "Show me how to improve", lambda: self.app.go("improve"), "quiet", high=30)
        left, base = x + wide - 24 - bars, y + high - 30
        for n, g in enumerate(reversed(recent)):
            tall = max(5, round(g["score"] / 100 * (high - 52)))
            b.card(left + 13 * n, base - tall, 8, tall, 3, "win" if g["win"] else "loss")
            b.area(left + 13 * n - 2, y + 14, left + 13 * n + 11, base, f"Bar {g['id']}", lambda i=g["id"]: self.jump(i), tip=(
                f"{self.name(g)}, {'won' if g['win'] else 'lost'}, AI score {g['score']}, {day(g)}"))
        if len(recent) >= 8:  # With fewer bars there is no room for both words.
            b.put(left, base + 18, "older", "tiny", "dim")
        b.put(x + wide - 28, base + 18, "newest", "tiny", "dim", "e")
        return y + high

    def news(self, b, x, y, wide):
        """A progress report that you did not open yet."""
        number = self.app.new_report()
        found = number and self.app.report(number)
        if not found:
            return y
        b.card(x, y, wide, 60, 12, mix("panel", "gold", .1))
        b.icon(x + 24, y + 19, "progress", "gold")
        end = b.put(x + 60, y + 36, f"Progress report {number} is ready.", "strong", "gold")
        b.put(end + 8, y + 36, f"{progress.headline(found)} in your last {progress.GAMES} games.", "body", "text", width=wide - end - 180 + x)
        b.button(x + wide - 12, y + 12, "Open the report", lambda: self.app.open_report(number), "gold", anchor="e")
        return y + 76

    def jump(self, number):
        if self.opened() != number:
            self.click(number)
        self.board.go_to(self.places.get(number, 20) - 20)

    def name(self, game):
        return self.app.champions.get(game["champion"], {}).get("name", game["champion"])

    # ----- One game -----

    def third(self, g):
        """The number that tells most about your role, next to CS and vision."""
        there = g.get("objectives")
        if g["role"] == "Jungle" and there:
            some = sum(there[part][0] for part in ("dragons", "heralds", "barons"))
            return count(some, "objective"), f"You helped to take {taken(g) or 'nothing'}."
        if g["role"] == "Support":
            return count(g["control_wards"], "control ward"), None
        return f"{g['damage_share']:.0%} of damage", "Your share of the damage your team did to champions."

    def row(self, b, x, y, wide, g):
        """One game. The small sign says if you won."""
        on, color, start, below = self.opened() == g["id"], "win" if g["win"] else "loss", b.mark(), len(b.areas)
        b.champion(x + 20, y + 16, g["champion"], 56)
        b.put(x + 92, y + 40, self.name(g), "head", width=146)
        b.put(x + 92, y + 62, g["role"] or "ARAM", "small", "quiet")
        # The columns share what is left between the name and the score.
        carried = 92 if wide > 1000 else 0  # Room for who carried.
        spare = max(0, wide - 244 - 176 - 478 - carried) / (6 if carried else 5)
        left, lp = x + 244, g.get("lp")
        b.card(left, y + 23, 50, 23, 6, f"{color}_back")
        b.put(left + 25, y + 39, "Won" if g["win"] else "Lost", "label", color, "center")
        if lp:
            b.put(left, y + 64, f"{signed(lp['change'])} LP", "small", "win" if lp["change"] > 0 else "loss")
            b.area(left, y + 48, left + 80, y + 72, tip=f"{g['mode']}. From {lp['before']} to {lp['rank']}.")
        else:
            b.put(left, y + 64, g["mode"], "small", "dim")
        left += 90 + spare
        b.put(left, y + 40, f"{g['kills']} / {g['deaths']} / {g['assists']}", "name")
        b.put(left, y + 62, f"{g['fights']:.0%} of kills", "small", "quiet")
        left += 98 + spare
        b.put(left, y + 40, f"{g['farm']} CS", "strong")
        b.put(left, y + 62, f"{g['farm_min']:.1f} per min", "small", "quiet")
        left += 86 + spare
        b.put(left, y + 40, f"Vision {g['vision']}", "strong")
        text, tip = self.third(g)
        end = b.put(left, y + 62, text, "small", "quiet")
        if tip:
            b.area(left, y + 46, end, y + 70, tip=tip)
        left += 112 + spare
        some = (g.get("items") or [])[:6]
        for n, item in enumerate(some):
            b.picture(left + 30 * (n % 3), y + (16 if len(some) > 3 else 31) + 30 * (n // 3), "item", item["id"], 26,
                      tip=f"{item['name']}, finished at {clock(item['minute'])}")
        left += 92 + spare
        right = x + wide
        if carried:
            text = who_carried(g)
            b.write(left, y + (ROW - b.height_of(text, "small", carried)) / 2, text, "small", "quiet", carried)
        b.ring(right - 142, y + ROW / 2, 54, [(g["score"] / 100, "gold")], g["score"], "name", 4)
        b.area(right - 172, y + 14, right - 112, y + ROW - 14, tip=f"AI score {g['score']} of 100, place {g['place']} of {g['players']} in this game. "
               f"{who_carried(g)}.")
        b.put(right - 20, y + 40, length_text(g), "strong", "text", "e")
        b.put(right - 20, y + 62, day(g), "small", "quiet", "e")
        end = self.review(b, x, y + ROW, wide, g) if on else y + ROW
        b.button_card(x, y, wide, end - y, f"Game {g['id']}", lambda i=g["id"]: self.click(i), 12, "panel", None,
                      lit="panel" if on else mix("panel", "raised", .5), under=start, below=below)
        return end

    def review(self, b, x, y, wide, g):
        """How you did in every area, what was good, bad and what to improve, with your items and your goal."""
        result, tops, edge = review(g, self.app.champions), [], 24
        b.line(x + edge, y, x + wide - edge, y)
        half = round(wide * .42)
        # On the left the score in words and your items.
        a = y + 34
        b.put(x + edge, a, who_carried(g), "page")
        who = g.get("group")
        text = f"AI score {g['score']}: better than {g['score']} of 100 {who}. " if who else f"AI score {g['score']} of 100. "
        text += f"Your teammates averaged {g['team_score']}. You were number {g['place']} of the {g['players']} players in this game."
        if g.get("lp"):
            text += f" {g['lp']['before']} to {g['lp']['rank']}."
        a = b.write(x + edge, a + 10, text, "body", "quiet", half - edge - 20) + 18
        for n, item in enumerate((g.get("items") or [])[:6]):
            left = x + edge + 62 * n
            b.picture(left, a, "item", item["id"], 38, tip=f"{item['name']}, finished at {clock(item['minute'])}")
            b.put(left + 19, a + 54, clock(item["minute"]), "small", "quiet", "center")
        a += 70 if g.get("items") else 0
        b.button(x + edge - 15, a, "Death map of this game", lambda: self.app.pages["map"].show_game(g), "quiet", "map")
        a += 44
        c = self.areas(b, x + half + 20, y + 18, wide - half - 20 - edge, g)
        y = max(a, c) + 8
        b.line(x + edge, y, x + wide - edge, y)
        y += 14
        space = (wide - 2 * edge) / 3
        for n, (key, title, color, icon, empty) in enumerate(REVIEW):
            left = x + edge + space * n
            b.put(left, y + 18, title, "name", color)
            top = y + 32
            for text in result[key] or [empty]:
                b.icon(left, top + 2, icon, color, 16)
                top = b.write(left + 25, top, text, "body", "text", space - 52) + 8
            tops.append(top)
        y = max(tops) + 8
        text, color = self.goal_text(g)
        if text:
            b.card(x + edge, y, wide - 2 * edge, 40, 8, "back")
            b.icon(x + edge + 14, y + 12, "goal", color, 16)
            b.put(x + edge + 40, y + 25, text, "strong", color, width=wide - 130)
            y += 52
        return y + 12

    def areas(self, b, x, y, wide, g):
        """Every area of the AI score as a bar, the ones that count most first. The thin line is the average player."""
        rows = sorted((a for a in g.get("areas") or [] if a[2]), key=lambda a: -a[2])
        if not rows:
            return y
        b.put(x, y + 14, "How the score is made", "strong", "text")
        b.put(x + wide, y + 14, "50 is average", "small", "dim", "e")
        y += 30
        track, long = x + 148, wide - 148 - 40
        for area, percent, weight in rows:
            name = ai_score.AREAS[area][0]
            color = "win" if percent >= 65 else "loss" if percent <= 35 else "title"
            b.put(x, y + 13, name, "small", "text")
            b.bar(track, y + 5, long, 8, percent / 100, color, "raised")
            b.line(track + long / 2, y + 2, track + long / 2, y + 16, "quiet")
            b.put(x + wide, y + 14, percent, "strong", color if color != "title" else "text", "e")
            b.area(x, y - 4, x + wide, y + 20, tip=f"{name} counts {weight} of 100 for your role and champion. You did better here than "
                   f"{percent} of 100 {g.get('group') or 'players in your role'}." + self.behind(g, area))
            y += 24
        return y + 6

    def behind(self, g, area):
        """The numbers behind one area, for its hint."""
        if area == "objectives" and g.get("objectives"):
            return f" You helped to take {taken(g) or 'nothing'}."
        if area == "vision":
            return f" Vision score {g['vision']}, {count(g['control_wards'], 'control ward')}, {count(g.get('cleared') or 0, 'enemy ward')} cleared."
        if area == "early" and g["lead"].get("15"):
            lead = g["lead"]["15"]
            return f" {signed(lead['gold'])} gold and {signed(lead.get('xp', 0))} XP next to your opponent at 15 minutes."
        return ""

    def goal_text(self, g):
        """(what this game did for your goal, color), or (None, None)."""
        app, goal = self.app, self.app.settings["goal"]
        if app.goal_message[0] == g["id"]:
            return app.goal_message[1], "win"
        if goal and not app.use_sample:
            for other, reached, what in match_coach.goal_games(goal, app.games):
                if other["id"] == g["id"]:
                    n, played, _ = match_coach.goal_progress(goal, app.games)
                    return (f"Goal {'reached' if reached else 'missed'}: {match_coach.goal_text(goal)}. {what} "
                            f"Reached in {n} of {played} games so far.", "win" if reached else "loss")
        return None, None
