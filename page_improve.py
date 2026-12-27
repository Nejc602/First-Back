"""How to improve: your goal, you next to real players, and what to work on, with numbers, examples and steps."""

import ai_score
import match_coach
import real_games
from death_map import TIMES
from look import COLORS
from match_history import day
from parts import MARGIN, Board


def short(rank):
    """The rank as it fits on a button."""
    return "Master+" if rank == real_games.ALL_RANKS[-1] else rank


class ImprovePage:
    title, icon = "How to improve", "improve"

    def __init__(self, app):
        self.app, self.choosing = app, False
        self.board = Board(app.stage, app, self.paint)

    def refresh(self):
        app = self.app
        self.board.show((app.version, self.choosing, repr(app.settings["goal"]), len(app.settings["goals_done"]), app.use_sample,
                         len(app.champions), app.goal_now(), app.compare_rank(), app.my_rank, repr(app.games_per_rank()), self.state(),
                         self.waiting_for()))

    def escape(self):
        self.choose(False)

    def choose(self, on):
        self.choosing = on
        self.refresh()

    def show_map(self, topic):
        """Open the death map with all minutes, or only the first ten."""
        page = self.app.pages["map"]
        page.set(only=None, killer=None, champion=None, role=None, which="all", when=TIMES[1] if topic == "early deaths" else TIMES[0])
        page.board.go_to(0)
        self.app.go("map")

    def take_goal(self, aim):
        self.choosing = False
        self.app.choose_goal(aim)

    # ----- The page -----

    def paint(self, b):
        app, plan = self.app, self.app.plan_data
        missing = app.missing(b)
        if missing:
            return missing
        if not plan:
            return b.nothing("improve", "Not enough games yet", "This needs at least 3 finished games. Open League and wait until your games "
                             "are loaded.", ("Show me a sample", app.toggle_sample))
        x, wide = b.column()
        b.put(x, 62, "How to improve", "hero")
        b.put(x, 88, f"From your last {plan['games']} games: {plan['wins']} won, {plan['games'] - plan['wins']} lost, average AI score "
              f"{plan['score']:.0f}.", "body", "quiet")
        y = self.goal(b, x, 112, wide, plan) + 34
        y = self.compare(b, x, y, wide)
        b.put(x, y + 14, "What to work on", "page")
        y = b.write(x, y + 26, "Work on number 1 first. Take only one goal into your next game." if plan["topics"] else
                    "No clear problem in these games. Keep playing like this.", "body", "quiet") + 14
        for number, topic in enumerate(plan["topics"], 1):
            y = self.topic(b, x, y, wide, number, topic) + 16
        if plan["later"]:
            y = b.write(x, y, f"After these: {', '.join(t.lower() for t in plan['later'])}.", "body", "quiet", wide) + 8
        if plan["strengths"]:
            b.put(x, y + 34, "What you already do well", "page")
            y += 52
            for text in plan["strengths"]:
                b.icon(x + 2, y + 2, "check", "win", 16)
                y = b.write(x + 30, y, text, "body", "text", wide - 40) + 6
        return self.champions(b, x, y + 24, wide, plan["champions"]) + MARGIN

    # ----- The goal -----

    def goal(self, b, x, y, wide, plan):
        app, goal, start = self.app, self.app.settings["goal"], b.mark()
        text = x + 136
        if goal:
            results = match_coach.goal_games(goal, app.games)
            reached, played, _ = match_coach.goal_progress(goal, app.games)
            b.ring(x + 70, y + 68, 88, [(min(1, reached / match_coach.GOAL_DONE), "gold")], f"{reached}/{match_coach.GOAL_DONE}", "head", 6)
            b.put(text, y + 40, "Your goal", "strong", "gold")
            b.put(text, y + 68, match_coach.goal_text(goal, start=True), "page", width=wide - 160 - 5 * 50)
            words = (f"Reached in {reached} of {played} games so far." if played else "Counts from your next game on.") + \
                f" Done when you reach it in {match_coach.GOAL_DONE} of your last {match_coach.GOAL_GAMES} games."
            if app.settings["goals_done"]:
                words += f" Goals done: {len(app.settings['goals_done'])}."
            b.put(text, y + 94, words, "small", "quiet", width=wide - 160)
            left = x + wide - 24 - len(results) * 50
            for n, (game, good, what) in enumerate(reversed(results)):
                b.champion(left + 50 * n + 8, y + 26, game["champion"], 36, ring=COLORS["win" if good else "loss"], tip=(
                    f"{app.champions.get(game['champion'], {}).get('name', game['champion'])}, {day(game)}. {what} "
                    f"Goal {'reached' if good else 'missed'}."))
        else:
            b.ring(x + 70, y + 68, 88, [], f"0/{match_coach.GOAL_DONE}", "head", 6)
            b.put(text, y + 40, "Your goal", "strong", "gold")
            b.put(text, y + 68, "No goal yet", "page")
            b.put(text, y + 94, "Choose one, or let the app pick one after your next game.", "small", "quiet")
        bottom = y + 136
        if not app.use_sample:
            b.button(x + wide - 16, y + 90, "Close" if self.choosing else "Choose another goal", lambda: self.choose(not self.choosing), "quiet",
                     anchor="e")
        if self.choosing:
            for topic in plan["all"]:
                aim = topic["aim"]
                on = goal and (aim["topic"], aim["limit"]) == (goal["topic"], goal["limit"])
                name = match_coach.goal_text(aim, start=True)
                b.button_card(x + 20, bottom, wide - 40, 44, name, lambda a=aim: self.take_goal(a), 10, "chosen" if on else "raised")
                b.put(x + 40, bottom + 28, name, "strong")
                b.put(x + wide - 40, bottom + 28, topic["title"], "small", "quiet", "e")
                bottom += 52
            bottom += 12
        b.card(x, y, wide, bottom - y, 12, "panel", under=start)
        return bottom

    # ----- You next to real players -----

    def state(self):
        """What the app is doing about games that are missing."""
        app = self.app
        if app.key_ended():
            return "key"
        if not app.reader or not app.reader.reading.is_set():
            return "stopped"
        return "match" if app.in_match else "reading"

    def waiting_for(self):
        """What the card about missing games shows. None when it is not needed."""
        app, reader = self.app, self.app.reader
        if reader and app.games_per_rank().get(app.compare_rank(), 0) < real_games.STANDARD_ENOUGH:
            return reader.own_left, reader.games, self.problem()
        return None

    def problem(self):
        """What Riot answered when the app has to wait for it, for example "Riot asks us to wait 34 seconds."."""
        note = self.app.reader.note if self.app.reader else ""
        return note if note.startswith("Riot ") else ""

    def start(self):
        """Go on reading. Without a key that works, the Builds page asks for one."""
        if self.app.key_ended() or self.app.start_reading(real_games.load_key()):
            self.app.go("builds")
        self.refresh()

    def compare(self, b, x, y, wide):
        """You next to the average player of a rank that you choose. Returns where the next part begins."""
        app, rank = self.app, self.app.compare_rank()
        role, own = match_coach.main_role(app.shown_games)
        if not role:
            return y
        b.put(x, y + 14, "You next to real players", "page")
        b.put(x, y + 38, "Choose the rank you want to be compared with.", "body", "quiet")
        y = self.ranks(b, x, y + 54, wide, rank) + 18
        average = rank and app.average_player(rank, role)
        if not average:  # The players that came with the app are always there.
            y = self.missing(b, x, y, wide, rank) + 22 if rank else y
            average = ai_score.saved_player(role)
        return self.table(b, x, y, wide, role, own, average) + 36

    def ranks(self, b, x, y, wide, chosen):
        """All ranks with their emblems."""
        games, cell = self.app.games_per_rank(), (wide - 6) / len(real_games.ALL_RANKS)
        pad = max(4, (cell - 108) / 2)
        b.card(x, y, wide, 60, 10, "panel")
        for n, rank in enumerate(real_games.ALL_RANKS):
            left, on, read = x + 3 + cell * n, rank == chosen, games.get(rank, 0)
            tip = "Master, Grandmaster and Challenger together. " if short(rank) != rank else ""
            tip += ("The app compares you with this rank." if on else "Click to compare you with this rank.") + (
                "" if read >= real_games.STANDARD_ENOUGH else " The app has to read games of it first.")
            b.button_card(left, y + 3, cell, 54, f"Compare with {rank}", None if on else lambda r=rank: self.app.choose_compare(r), 8,
                          "chosen" if on else "panel", lit="chosen" if on else "raised", tip=tip)
            b.picture(left + pad, y + 12, "rank", rank.split()[0], 36)
            b.put(left + pad + 42, y + 28, short(rank), "strong", "text" if on else "quiet")
            mine = rank == self.app.my_rank
            b.put(left + pad + 42, y + 45, "Your rank" if mine else f"{read} games" if read else "Not read yet", "tiny", "gold" if mine else
                  "quiet" if on else "dim")
        return y + 60

    def table(self, b, x, y, wide, role, own, average):
        """Every number on its own line. The further right, the better."""
        rank, columns = short(average["rank"]), (x + wide - 100, x + wide)
        b.put(x, y + 14, f"{role}: your last {len(own)} games next to {2 * average['games']} {rank} players from {average['games']} ranked games.",
              "body", "text")
        b.put(x, y + 34, "The further right, the better.", "body", "quiet")
        for head, place, color, size in (("You", columns[0], "text", 4.5), (rank if len(rank) < 10 else "They", columns[1], "gold", 2)):
            end = b.put(place, y + 34, head, "strong", color, "e")
            b.card(end - 16, y + 24, 9, 9, size, color)
        y += 50
        track, long = x + 304, columns[0] - 76 - (x + 304)
        for name, mine, real, state, better in match_coach.compare_with(own, average):
            color = {"good": "win", "bad": "loss"}[state]
            b.line(x, y, x + wide, y)
            b.put(x, y + 27, name, "body")
            b.line(track, y + 21, track + long, y + 21, "line", 2)
            # The middle is the average player of the rank. The ends are at least a quarter away, so small differences look small.
            b.card(track + long / 2 - 3, y + 12, 6, 18, 3, "gold")
            b.card(track + long * (.5 + .48 * better / max(.25, 1.1 * abs(better))) - 8, y + 13, 16, 16, 8, color, "back", 2)
            b.put(columns[0], y + 27, mine, "strong", color, "e")
            b.put(columns[1], y + 27, real, "body", "quiet", "e")
            y += 42
        return b.write(x, y + 4, f"Red: worse than the average {rank} player. Green: at least as good.", "small", "dim", wide)

    def missing(self, b, x, y, wide, rank):
        """Too few games of this rank are read: how many there are, what has to happen, and why other saved games do not count."""
        need, name, state, reader = real_games.STANDARD_ENOUGH, short(rank), self.state(), self.app.reader
        read, start = self.app.games_per_rank().get(rank, 0), b.mark()
        b.ring(x + 62, y + 52, 68, [(read / need, "gold")], read, "head", 5)
        b.put(x + 120, y + 42, f"{read} of {need} {name} games for this comparison", "head")
        own = reader.own_left if reader else 0
        now = self.problem() or (f"First the app reads your own games, {own} left, then these." if own else
                                 "The app reads them now, one after the other.")
        if state == "stopped" and not real_games.load_key():
            state = "none"
        words = {"none": "To choose a rank you need your own free Riot key. The Builds page shows you how to get it.",
                 "reading": f"{now} The comparison appears here by itself at {need} games and gets more exact until "
                            f"{real_games.STANDARD_GAMES}.",
                 "match": "The app never reads while you play. It goes on after your match.",
                 "key": "Your Riot key ended. Paste a new one, then the app reads them.",
                 "stopped": "The app reads them from Riot with your key, but reading is stopped right now."}[state]
        room = wide - 150
        if state in ("key", "stopped", "none"):
            room -= 180
            b.button(x + wide - 20, y + 34, {"key": "Paste a new key", "stopped": "Start reading", "none": "Show me"}[state], self.start, "gold",
                     anchor="e")
        bottom = b.write(x + 120, y + 52, words, "body", "quiet", room)
        others = reader.only_for_items() if reader else 0
        if others:
            bottom = b.write(x + 120, bottom + 10, f"{others:,} of your {reader.games:,} saved games are only for items and matchups. They do not "
                             "have the CS, vision, objectives and other numbers of every player, so they do not count here.", "small", "quiet",
                             wide - 150)
        bottom = max(y + 104, bottom + 20)
        b.card(x, y, wide, bottom - y, 12, "panel", under=start)
        return bottom

    # ----- What to work on -----

    def topic(self, b, x, y, wide, number, topic):
        start, pad = b.mark(), 26
        b.card(x + pad, y + 22, 34, 34, 17, None, "loss", 2)
        b.put(x + pad + 17, y + 46, number, "name", "loss", "center")
        b.put(x + pad + 48, y + 47, topic["title"], "page", "text")
        half = round((wide - 2 * pad) * .47)
        left, right = x + pad, x + pad + half + 34
        a = y + 74
        b.put(left, a + 14, "What your games show", "strong", "title")
        a += 24
        for text in topic["numbers"]:
            a = b.write(left, a, text, "body", "text", half) + 7
        b.put(left, a + 22, "Examples from your games", "strong", "title")
        a += 32
        for text in topic["examples"]:
            inside = b.mark()
            end = b.write(left + 14, a + 9, text, "small", "text", half - 28) + 10
            b.card(left, a, half, end - a, 9, "raised", under=inside)
            a = end + 8
        if topic["name"] in ("deaths", "early deaths"):
            b.button(left - 15, a, "Show me where I died", lambda: self.show_map(topic["name"]), "quiet", "map")
            a += 40
        c, room = y + 74, wide - 2 * pad - half - 34
        b.put(right, c + 14, "How to fix it", "strong", "title")
        c += 24
        for step, text in enumerate(topic["steps"], 1):
            b.put(right + 4, c + 15, step, "strong", "gold")
            c = b.write(right + 26, c, text, "body", "text", room - 26) + 8
        for text in topic["tips"]:
            b.icon(right, c + 2, "star", "gold", 16)
            c = b.write(right + 26, c, text, "body", "text", room - 26) + 8
        end = max(a, c) + 8
        b.icon(left, end + 1, "goal", "gold", 16)
        b.put(left + 26, end + 14, topic["goal"], "strong", "gold", width=wide - 2 * pad - 30)
        end += 34
        b.card(x, y, wide, end - y, 12, "panel", under=start)
        return end

    # ----- Your champions -----

    def champions(self, b, x, y, wide, table):
        """How you do with every champion you played."""
        keys = {c["name"]: k for k, c in self.app.champions.items()}
        b.put(x, y + 14, "Your champions", "page")
        places = [x + wide * share for share in (.38, .52, .68, .82, 1)]
        for head, place in zip(("Games", "Won and lost", "AI score", "Deaths", "CS per minute"), places):
            b.put(place, y + 14, head, "small", "quiet", "e")
        y += 28
        for name, *values in table:
            b.line(x, y, x + wide, y)
            b.champion(x + 2, y + 6, keys.get(name, ""), 36)
            b.put(x + 52, y + 30, name, "strong")
            for text, place in zip(values, places):
                b.put(place, y + 29, text, "body", "text", "e")
            y += 48
        return y
