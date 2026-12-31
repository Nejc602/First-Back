"""How to improve: what you do well, your goal, your game part by part with moments and steps, and you next to real players."""

import ai_score
import match_coach
import phases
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
        self.app, self.choosing, self.part, self.studied = app, False, None, (None, None)
        self.board = Board(app.stage, app, self.paint)

    def refresh(self):
        app = self.app
        self.board.show((app.version, self.choosing, self.part, repr(app.settings["goal"]), len(app.settings["goals_done"]), app.use_sample,
                         len(app.champions), app.goal_now(), app.compare_rank(), app.my_rank, repr(app.games_per_rank()), self.state(),
                         self.waiting_for()))

    def escape(self):
        self.choose(False)

    def choose(self, on):
        self.choosing = on
        self.refresh()

    def study(self):
        """The parts of your game. Worked out again only when there are new games or new players to compare you with."""
        app = self.app
        key = app.version, app.use_sample, sum(app.games_per_rank().values()) // 100
        if key != self.studied[0]:
            self.studied = key, phases.study(app.shown_games, app.champions, app.same_champion)
        return self.studied[1]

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
        found = self.study()
        y = 112
        if found:
            y = self.strengths(b, x, y, wide, found) + 20
        y = self.goal(b, x, y, wide, plan) + 34
        if found:
            y = self.parts(b, x, y, wide, found) + 40
        y = self.compare(b, x, y, wide)
        return self.champions(b, x, y, wide, plan["champions"]) + MARGIN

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
        words = {"none": "There are not enough games of this rank for everybody yet. With your own free Riot key the app reads them.",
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

    # ----- What you do well -----

    def strengths(self, b, x, y, wide, found):
        """Your strongest numbers as big cards, so you see first what already works."""
        b.put(x, y + 16, "What you already do well", "page", "win")
        y += 32
        if not found["strengths"]:
            b.card(x, y, wide, 58, 12, "win_back")
            b.icon(x + 22, y + 18, "star", "win")
            b.put(x + 58, y + 35, "No number stands out yet. The parts below show what is closest to it.", "body")
            return y + 58
        some, gap = found["strengths"], 14
        space, start, ends = (wide - gap * (len(some) - 1)) / len(some), b.mark(), []
        for n, row in enumerate(some):
            left = x + (space + gap) * n
            b.ring(left + 50, y + 54, 64, [(row["points"] / 100, "win")], row["points"], "number", 5)
            b.put(left + 98, y + 38, row["title"], "small", "win", width=space - 112)
            top = b.write(left + 98, y + 44, row["text"], "name", "text", space - 112) + 4
            top = b.write(left + 98, top, f"{row['number']}: {row['you']}. Usual: {row['they']}.", "small", "quiet", space - 112)
            b.area(left, y, left + space, y + 100, tip=f"Better than {row['points']} of 100 real players with your role and type of champion.")
            ends.append(max(top + 16, y + 108))
        for n in range(len(some)):
            b.card(x + (space + gap) * n, y, space, max(ends) - y, 12, "win_back", "win", 1, under=start)
        return max(ends)

    # ----- The parts of a game -----

    def parts(self, b, x, y, wide, found):
        """The parts of a game in a row, like you play them. A click opens one."""
        b.put(x, y + 14, f"Your game as {found['role']}, part by part", "page")
        y = b.write(x, y + 26, f"From your last {found['games']} games in this role. The number says how many of 100 real players do worse. Click a part.",
                    "body", "quiet", wide) + 14
        chosen = self.part if self.part in {p["id"] for p in found["parts"]} else found["worst"]
        gap = 8
        space = (wide - gap * (len(found["parts"]) - 1)) / len(found["parts"])
        for n, p in enumerate(found["parts"]):
            left, on, color = x + (space + gap) * n, p["id"] == chosen, {1: "win", 0: "text", -1: "loss"}[p["state"]]
            b.button_card(left, y, space, 104, p["title"], lambda i=p["id"]: self.open_part(i), 12, "raised" if on else "panel", "gold" if on else None,
                          tip=p["about"] + ".")
            b.icon(left + 14, y + 14, p["icon"], "gold" if on else "quiet")
            if p["trend"]:
                b.put(left + space - 14, y + 30, "better" if p["trend"] > 0 else "worse", "tiny strong", "win" if p["trend"] > 0 else "loss", "e")
            b.put(left + 14, y + 60, p["title"], "strong", "text", width=space - 22)
            end = b.put(left + 14, y + 88, "-" if p["score"] is None else p["score"], "number", color if p["score"] is not None else "dim")
            if p["id"] == found["worst"] and p["state"] < 1 and space > 120:
                b.put(end + 10, y + 86, "start here", "small", "gold")
        return self.part_page(b, x, y + 118, wide, next(p for p in found["parts"] if p["id"] == chosen), found)

    def part_page(self, b, x, y, wide, p, found):
        """One part: your numbers, the moments that cost you the most, and what to do in the next game."""
        start, pad, top = b.mark(), 26, y
        end = b.put(x + pad, y + 42, p["title"], "page")
        words = {1: "good", 0: "average", -1: "work on this"}[p["state"]] if p["score"] is not None else "not known yet"
        b.put(end + 14, y + 41, words, "strong", {1: "win", 0: "quiet", -1: "loss"}[p["state"]])
        if p["known"]:
            text = f"Your last {phases.NEWER} games next to the ones before: " + (
                "better" if p["trend"] > 0 else "worse" if p["trend"] < 0 else "about the same") + f" ({p['score_before']} to {p['score_now']})."
            b.put(x + wide - pad, y + 41, text, "small", {1: "win", 0: "quiet", -1: "loss"}[p["trend"]], "e")
        half = round((wide - 2 * pad) * .54)
        left, right, room = x + pad, x + pad + half + 34, wide - 2 * pad - half - 34
        a = c = y + 66
        a = self.part_numbers(b, left, a, half, p)
        a = self.part_moments(b, left, a + 14, half, p)
        b.put(right, c + 14, "What to do in your next game", "strong", "title")
        c += 26
        for step, text in enumerate(p["steps"], 1):
            b.card(right, c + 1, 22, 22, 11, "raised")
            b.put(right + 11, c + 17, step, "label", "gold", "center")
            c = max(b.write(right + 34, c + 1, text, "body", "text", room - 34), c + 24) + 10
        for text in p["tips"]:
            b.icon(right + 3, c + 2, "star", "gold", 16)
            c = b.write(right + 34, c, text, "body", "text", room - 34) + 10
        c = self.part_goal(b, right, c + 6, room, p)
        if p["id"] in ("alive", "lane", "duo", "vision"):
            b.button(right - 15, c + 4, "Show me where I died", lambda: self.show_map("early deaths" if p["id"] in ("lane", "duo") else "deaths"), "quiet", "map")
            c += 42
        end = max(a, c) + 16
        b.card(x, top, wide, end - top, 12, "panel", under=start)
        return end

    def part_numbers(self, b, x, y, wide, p):
        b.put(x, y + 14, "Your numbers", "strong", "title")
        if not p["numbers"]:
            return b.write(x, y + 24, p["sorry"] or "Not enough games with these numbers yet.", "body", "quiet", wide) + 6
        close = any(row[4] for row in p["numbers"])
        b.put(x + wide - 92, y + 14, "you", "small", "quiet", "e")
        b.put(x + wide, y + 14, "opponent" if p["id"] == "back" else "they", "small", "quiet", "e")
        y += 24
        for name, you, they, better, same in p["numbers"]:
            b.line(x, y, x + wide, y)
            end = b.put(x, y + 22, name, "body", width=wide - 210)
            if same:
                b.icon(end + 6, y + 9, "champions", "gold", 16)
            b.put(x + wide - 92, y + 22, you, "strong", {1: "win", 0: "text", -1: "loss"}[better], "e")
            b.put(x + wide, y + 22, they, "body", "quiet", "e")
            y += 33
        if p["id"] != "back":
            y = b.write(x, y + 4, "With the crown: next to real players of exactly your champion. The others: your role and type of champion." if close else
                        "Next to real players with your role and type of champion.", "small", "dim", wide)
        return y + 6

    def part_moments(self, b, x, y, wide, p):
        """What happened, when, and what it cost. A click opens the game."""
        b.put(x, y + 14, "What cost you the most", "strong", "title")
        if p["cost"]:
            b.put(x + wide, y + 14, f"{abs(p['cost']):.0f}% chance to win per game", "small", "loss", "e")
        y += 26
        if not p["moments"]:
            return b.write(x, y, "Nothing big in your last games.", "body", "quiet", wide) + 6
        for game, when, text, points in p["moments"]:
            inside = max(46, b.height_of(text, "small", wide - 190) + 26)
            name = self.app.champions.get(game["champion"], {}).get("name", game["champion"])
            b.button_card(x, y, wide, inside, f"Moment {game['id']} {when}", lambda i=game["id"]: self.open_game(i), 9, "raised",
                          tip=f"{name}, {'won' if game['win'] else 'lost'}, {day(game)}. Click to open the game.")
            b.champion(x + 10, y + inside / 2 - 14, game["champion"], 28)
            b.put(x + 50, y + inside / 2 + 5, when, "label", "gold")
            b.write(x + 112, y + inside / 2, text, "small", "text", wide - 190, "w")
            if points:
                b.put(x + wide - 12, y + inside / 2 + 5, f"\u2212{abs(points):.1f}%", "strong", "loss", "e")
            y += inside + 6
        return y

    def part_goal(self, b, x, y, wide, p):
        """The goal that belongs to this part, with a button to take it."""
        aim, goal = p["aim"], self.app.settings["goal"] or {}
        text = match_coach.goal_text(aim)
        if (aim["topic"], aim["limit"]) == (goal.get("topic"), goal.get("limit")):
            b.icon(x + 3, y + 3, "goal", "win", 16)
            return b.write(x + 34, y, f"This is your goal: {text}.", "strong", "win", wide - 34) + 8
        if self.app.use_sample:
            return y
        b.button(x, y, f"Make it my goal: {text}" if len(text) < 34 else "Make this my goal", lambda: self.take_goal(aim), "gold")
        return y + 44

    def open_part(self, part):
        self.part = part
        self.refresh()

    def open_game(self, number):
        self.app.pages["history"].open_game(number)
        self.app.go("history")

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
