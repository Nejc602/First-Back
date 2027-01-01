"""Match history: your finished games as big rows. A click opens a game in three parts: the review in words, every number behind the
AI score, and every moment of the game with its plus or minus."""

import ai_score
import match_coach
import progress
import replay
from ai_score import who_carried
from game_story import LEAD
from look import mix
from match_history import PEOPLE, clock, day, length_text, my_row, signed
from parts import MARGIN, Board
from review import count, join, review, taken

SHOWN = 25  # Games at first. More with a button.
REVIEW = (("good", "What was good", "win", "check", "Nothing stood out."),
          ("bad", "What was bad", "loss", "close", "No big mistakes."),
          ("improve", "What to improve", "title", "improve", "Keep playing like this."))
ROW = 88
PARTS = [("Review", "review", "check"), ("Every number", "numbers", "list"), ("Plus and minus", "moments", "improve"), ("Replay", "replay", "time")]
MOMENTS = 8  # So many good and bad moments at first. All with a button.
ON_CURVE = 3  # Moments from so many points on are shown on the curve.
DRAGONS = {"FIRE_DRAGON": "Infernal Dragon", "WATER_DRAGON": "Ocean Dragon", "AIR_DRAGON": "Cloud Dragon", "EARTH_DRAGON": "Mountain Dragon",
           "HEXTECH_DRAGON": "Hextech Dragon", "CHEMTECH_DRAGON": "Chemtech Dragon", "ELDER_DRAGON": "Elder Dragon"}
MONSTERS = {"dragons": "dragon", "elder": "Elder Dragon", "heralds": "Rift Herald", "grubs": "Void Grub", "barons": "Baron"}
BUILDINGS = {"outer": "outer tower", "inner": "inner tower", "base": "inhibitor tower", "nexus": "Nexus tower", "inhibitor": "inhibitor"}
ONE = {"dragons": "a dragon", "elder": "the Elder Dragon", "heralds": "the Rift Herald", "grubs": "a Void Grub", "barons": "Baron",
       "outer": "an outer tower", "inner": "an inner tower", "base": "an inhibitor tower", "nexus": "a Nexus tower", "inhibitor": "an inhibitor"}
WHERE = {"TOP_LANE": "top", "MID_LANE": "mid", "BOT_LANE": "bot"}
SIGNS = {"dragons": "dragon", "elder": "dragon", "heralds": "herald", "grubs": "grubs", "barons": "baron"}


def points_text(points, digits=1):
    """+4.0 or \u22124.0. Without digits +4, and 0 has no sign."""
    return "0" if not digits and not points else f"{points:+.{digits}f}".replace("-", "\u2212")


class HistoryPage:
    title, icon = "Match history", "history"

    def __init__(self, app):
        self.app, self.open, self.touched, self.shown, self.part, self.every = app, None, False, SHOWN, "review", False
        self.places, self.copied, self.told = {}, None, None
        self.board = Board(app.stage, app, self.paint)

    def refresh(self):
        app = self.app
        self.board.show((app.version, self.open, self.touched, self.shown, self.part, self.every, app.history_note, app.goal_message, repr(app.settings["goal"]),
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
        self.touched, self.every = True, False
        self.refresh()

    def choose(self, part):
        """Another part of the open game."""
        self.part = part
        self.refresh()

    def show_all(self):
        self.every = not self.every
        self.refresh()

    def open_game(self, number):
        """Show this game, for example right after a match."""
        self.open, self.touched, self.part = number, True, "review"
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
        some = (g.get("items") or [{"id": i} for i in g.get("final") or ()])[:6]
        for n, item in enumerate(some):
            b.picture(left + 30 * (n % 3), y + (16 if len(some) > 3 else 31) + 30 * (n // 3), "item", item["id"], 26,
                      tip=f"{item['name']}, finished at {clock(item['minute'])}" if "minute" in item else
                      self.app.info["items"].get(str(item["id"]), {}).get("name"))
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
        end = self.opened_game(b, x, y + ROW, wide, g) if on else y + ROW
        b.button_card(x, y, wide, end - y, f"Game {g['id']}", lambda i=g["id"]: self.click(i), 12, "panel", None,
                      lit="panel" if on else mix("panel", "raised", .5), under=start, below=below)
        return end

    def opened_game(self, b, x, y, wide, g):
        """What is under the row of the open game."""
        edge, more = 24, bool(g.get("moments"))  # Older games and ARAM only have the review.
        b.line(x + edge, y, x + wide - edge, y)
        if more:
            b.chips(x + edge, y + 16, PARTS, self.part, self.choose)
        left = b.button(x + wide - edge, y + 16, "Share", lambda: self.app.share(g), "quiet", "star", "e", 34)
        b.button(left - 2, y + 16, "Death map", lambda: self.app.pages["map"].show_game(g), "quiet", "map", "e", 34)
        y += 66
        part = {"numbers": self.numbers, "moments": self.moments, "replay": self.replay}.get(self.part if more else "", self.review)
        return part(b, x + edge, y, wide - 2 * edge, g) + 14

    def review(self, b, x, y, wide, g):
        """Who carried, how the score is made, what was good, bad and what to improve, with your items and your goal."""
        result, tops, half = review(g, self.app.champions), [], round(wide * .42)
        # On the left the score in words, your items and your team.
        b.put(x, y + 16, who_carried(g), "page")
        who = g.get("group")
        text = f"AI score {g['score']}: better than {g['score']} of 100 {who}. " if who else f"AI score {g['score']} of 100. "
        text += f"Your teammates averaged {g['team_score']}. You were number {g['place']} of the {g['players']} players in this game."
        if ai_score.for_this_game(g):
            text += f" {ai_score.for_this_game(g)}"
        if g.get("lp"):
            text += f" {g['lp']['before']} to {g['lp']['rank']}."
        a = b.write(x, y + 26, text, "body", "quiet", half - 20) + 18
        for n, item in enumerate((g.get("items") or [])[:6]):
            left = x + 62 * n
            b.picture(left, a, "item", item["id"], 38, tip=f"{item['name']}, finished at {clock(item['minute'])}")
            b.put(left + 19, a + 54, clock(item["minute"]), "small", "quiet", "center")
        a += 74 if g.get("items") else 0
        a = self.team(b, x, a, half - 20, g)
        c = self.areas(b, x + half + 20, y, wide - half - 20, g)
        y = max(a, c) + 8
        b.line(x, y, x + wide, y)
        y += 14
        space = wide / 3
        for n, (key, title, color, icon, empty) in enumerate(REVIEW):
            left = x + space * n
            b.put(left, y + 18, title, "name", color)
            top = y + 32
            for text in result[key] or [empty]:
                b.icon(left, top + 2, icon, color, 16)
                top = b.write(left + 25, top, text, "body", "text", space - 52) + 8
            tops.append(top)
        y = max(tops) + 8
        text, color = self.goal_text(g)
        if text:
            b.card(x, y, wide, 40, 8, "back")
            b.icon(x + 14, y + 12, "goal", color, 16)
            b.put(x + 40, y + 25, text, "strong", color, width=wide - 82)
            y += 52
        return y

    def team(self, b, x, y, wide, g):
        """What every player of your team was worth: all plus and minus together, as bars from the middle, and the AI score."""
        people, scores = [dict(zip(PEOPLE, row)) for row in g.get("people") or []], g.get("scores")
        if not scores or people[g["me"]].get("plus") is None:
            return y
        mates = [(p, scores[n], n == g["me"]) for n, p in enumerate(people) if p["team"] == people[g["me"]]["team"]]
        most = max(20, *(abs(p["plus"] + p["minus"]) for p, _, _ in mates))
        b.put(x, y + 14, "Your team", "strong", "text")
        b.put(x + wide - 52, y + 14, "plus and minus", "small", "dim", "e")
        b.put(x + wide, y + 14, "score", "small", "dim", "e")
        b.area(x, y, x + wide, y + 22, tip="Plus and minus: how much the kills, towers, big monsters and farm of a player helped to win, minus "
               "what the deaths cost, in percent of the chance to win. Junglers and carries usually have more than supports. The AI score "
               "compares everyone with players of the same role.")
        y += 26
        left, right = x + 142, x + wide - 112
        middle = (left + right) / 2
        for p, score, mine in mates:
            net = p["plus"] + p["minus"]
            long = (right - left) / 2 * abs(net) / most
            b.champion(x, y + 1, p["champion"], 24, ring="gold" if mine else None)
            b.put(x + 32, y + 18, "You" if mine else self.app.champions.get(p["champion"], {}).get("name", p["champion"]),
                  "strong" if mine else "small", "text" if mine else "quiet", width=104)
            b.card(left, y + 10, right - left, 6, 3, "raised")
            if long >= 2:
                b.card(middle if net > 0 else middle - long, y + 10, long, 6, min(3, long / 2), "win" if net > 0 else "loss")
            b.line(middle, y + 7, middle, y + 19, "quiet")
            b.put(x + wide - 52, y + 18, points_text(net), "strong", "win" if net > 0 else "loss", "e")
            b.put(x + wide, y + 18, score, "strong", "gold" if mine else "text", "e")
            b.area(x, y - 1, x + wide, y + 25, tip=f"{points_text(p['plus'])} for good moments, {points_text(p['minus'])} for bad ones. "
                   f"{p['kills']}/{p['deaths']}/{p['assists']}, {p['farm']} CS.")
            y += 28
        return y + 6

    def areas(self, b, x, y, wide, g):
        """Every area of the AI score as a bar, the ones that count most first. The thin line is the average player."""
        rows = sorted((a for a in ai_score.areas_in(g) if a[2]), key=lambda a: -a[2])
        if not rows:
            return y
        b.put(x, y + 14, "How the score is made", "strong", "text")
        made = g.get("made")
        gave = made["areas"] if made else {}
        b.put(x + wide, y + 14, "points" if made else "50 is average", "small", "dim", "e")
        if made:
            b.put(x + wide - 58, y + 14, "of 100", "small", "dim", "e")
        y += 28
        track, long = x + 172, wide - 172 - (98 if made else 40)
        if made:
            b.put(x, y + 13, "Everybody begins with", "small", "quiet")
            b.put(x + wide, y + 14, 50, "strong", "quiet", "e")
            y += 23
        behind = {area: numbers for area, _, _, numbers in ai_score.details(g, PEOPLE)}
        for area, percent, weight in rows:
            name = ai_score.AREAS[area][0]
            color = "win" if percent >= 65 else "loss" if percent <= 35 else "title"
            b.put(x, y + 13, name, "small", "text")
            b.bar(track, y + 5, long, 8, percent / 100, color, "raised")
            b.line(track + long / 2, y + 2, track + long / 2, y + 16, "quiet")
            b.put(x + wide - (58 if made else 0), y + 14, percent, "small" if made else "strong", color if color != "title" else "text", "e")
            if made:
                points = gave.get(area, 0)
                b.put(x + wide, y + 14, points_text(points, 0), "strong", "win" if points > 0 else "loss" if points < 0 else "quiet", "e")
            b.area(x, y - 3, x + wide, y + 20, tip=f"{name} counts {weight} of 100 for your role and champion. You did better here than "
                   f"{percent} of 100 {g.get('group') or 'players in your role'}.\n" + "\n".join(
                       f"{number}: {you}" + (f" (usual {usual})" if usual else "") for number, you, usual, _ in behind.get(area, ())))
            y += 23
        if made:
            b.line(x, y + 2, x + wide, y + 2)
            b.put(x, y + 22, "AI score", "strong")
            b.put(x + wide, y + 22, g["score"], "strong", "gold", "e")
            y = self.fair(b, x, y + 36, wide, g)
        return y + 6

    def fair(self, b, x, y, wide, g):
        """What was taken out because it was not your doing."""
        made, name = g["made"], self.app.champions.get(g["champion"], {}).get("name", g["champion"])
        fair, rival = made["fair"], g.get("rival") and self.app.champions.get(g["rival"]["champion"], {}).get("name", g["rival"]["champion"])
        b.put(x, y + 14, "Already in it, because it is not your doing", "small", "quiet")
        y += 22
        rows = [(f"A game of {g['minutes']:.0f} minutes", fair["length"], "In a short game nobody has much damage or vision yet, in a long one everybody has.")]
        rows.append((f"What is normal for {name}", fair["champion"], f"Measured with {made['same']:,} real players of {name} in this role. Minus means that {name} "
                     "usually has better numbers than others of this type." if made["same"] else f"There are too few games of {name} in this role to measure it."))
        if rival:
            rows.append((f"How hard {rival} is", fair["rival"], f"Plus means that players against {rival} usually have worse numbers."))
        for text, points, tip in rows:
            b.put(x, y + 13, text, "small", "text", width=wide - 60)
            b.put(x + wide, y + 13, points_text(points, 0), "small", "win" if points > 0 else "loss" if points < 0 else "quiet", "e")
            b.area(x, y - 2, x + wide, y + 18, tip=tip)
            y += 20
        return y

    # ----- Every number -----

    def numbers(self, b, x, y, wide, g):
        """All numbers behind the AI score in cards, one for every area."""
        who = f"the average of {g['group']}" if g.get("group") else "our own average"
        found = ai_score.details(g, PEOPLE)
        total = sum(len(numbers) for _, _, _, numbers in found)
        y = b.write(x, y, f"{total} numbers in {len(found)} areas make the AI score of {g['score']}. Usual is {who}. The last column says how many of "
                    "100 did worse than you. The champion, the opponent and the length of the game are taken into account in both.", "body", "quiet", wide) + 14
        space, ends = (wide - 16) / 2, [y, y]
        for area, percent, weight, numbers in found:
            column = ends.index(min(ends))
            left, top, start = x + column * (space + 16), ends[column], b.mark()
            color = "win" if percent >= 65 else "loss" if percent <= 35 else "text"
            b.put(left + 16, top + 27, ai_score.AREAS[area][0], "strong", "title", width=space - 190)
            for right, word in ((126, "you"), (64, "usual")):
                b.put(left + space - right, top + 27, word, "tiny", "dim", "e")
            b.put(left + space - 16, top + 28, percent, "name", color, "e")
            line = top + 40
            for number, you, usual, points in numbers:
                shade = "win" if points >= 65 else "loss" if points <= 35 else "text"
                b.line(left + 16, line, left + space - 16, line)
                b.put(left + 16, line + 18, number, "small", "text", width=space - 194)
                b.put(left + space - 126, line + 18, you, "strong", "text", "e")
                b.put(left + space - 64, line + 18, usual, "small", "quiet", "e")
                b.put(left + space - 16, line + 18, points, "strong", shade, "e")
                line += 26
            b.card(left, top, space, line + 8 - top, 10, "back", under=start)
            b.area(left, top, left + space, top + 38, tip=f"This area counts {weight} of 100 for your role and champion. All of it together was better "
                   f"than {percent} of 100 {g.get('group') or 'players in your role'}.")
            ends[column] = line + 20
        return max(ends)

    # ----- Plus and minus -----

    def replay(self, b, x, y, wide, g):
        """What to watch in League's replay: the times, what happened there, and what to look at."""
        some, good, back = replay.groups(g), replay.best(g), replay.first_back(g, self.short)
        b.put(x, y + 16, "What to watch in the replay", "page")
        text = f"Only what matters: {replay.summary(g)}. " if some else "You did not lose much with any single death. "
        y = b.write(x, y + 26, text + "In League, open this game in your match history, download the replay and go to these times. League keeps replays only "
                    "until the next patch.", "body", "quiet", wide) + 14
        rows = [(f["from"], f"{replay.clock_of(f['from'])}", "until " + replay.clock_of(f["to"] + 5), [self.moment(m, g) for m in f["moments"]],
                 replay.questions(g, f, self.short), f["points"], "loss") for f in some]
        if back:
            rows.append((back[0], replay.clock_of(back[0]), "first back", [("icon", "time", "Your first back", back[1])], [back[2]], None, "title"))
        if good:
            rows.append((max(0, good["at"] - replay.EARLIER), replay.clock_of(max(0, good["at"] - replay.EARLIER)), "until " + replay.clock_of(good["at"] + 5),
                         [self.moment(good, g)], ["This helped your team most. What did you see that made it possible?"], good["points"], "win"))
        for _, begin, until, moments, asks, points, color in sorted(rows, key=lambda r: r[0]):
            b.line(x, y, x + wide, y)
            b.put(x, y + 34, begin, "number", "gold")
            b.put(x, y + 54, until, "small", "quiet")
            left, half = x + 108, (wide - 108) * .46
            a = y + 14
            for kind, name, title, detail in moments:
                if kind == "champion":
                    b.champion(left, a + 2, name, 30)
                else:
                    b.card(left, a + 2, 30, 30, 15, "raised")
                    b.icon(left + 7, a + 9, name, color, 16)
                b.put(left + 42, a + 15, title, "strong", width=half - 110)
                a = b.write(left + 42, a + 20, detail, "small", "quiet", half - 110) + 10
            if points is not None:
                b.put(left + half - 16, y + 29, f"{points_text(points)}%", "strong", color, "e")
            place, c = left + half + 12, y + 14
            for ask in asks:
                b.icon(place, c + 1, "search", "title", 16)
                c = b.write(place + 26, c, ask, "body", "text", x + wide - place - 26) + 7
            y = max(a, c, y + 66) + 6
        end = b.button(x, y + 6, "Copy these times", lambda: self.copy_times(g), "plain", "list")
        b.put(end + 14, y + 29, self.told if self.told and self.copied == g["id"] else "To keep them next to the replay.", "small", "quiet")
        return y + 50

    def short(self, key):
        return self.app.champions.get(key, {}).get("name", key)

    def copy_times(self, g):
        self.app.root.clipboard_clear()
        self.app.root.clipboard_append(replay.as_text(g, self.short))
        self.copied, self.told = g["id"], "Copied. Press Ctrl + V where you want them."
        self.board.redraw()

    def moments(self, b, x, y, wide, g):
        """The chance to win minute by minute, and what you gained and lost for your team."""
        moments, good, bad = g["moments"], [], []
        for m in moments:
            (good if m["points"] > 0 else bad if m["points"] < 0 else []).append(m)
        me = my_row(g)
        plus, minus = me["plus"], me["minus"]
        y = self.chance(b, x, y, wide, g) + 22
        text = (f"{points_text(plus)} from {count(len(good), 'good moment')} and {points_text(minus)} from {count(len(bad), 'bad one')}: "
                f"{points_text(plus + minus)} together.")
        b.put(x, y + 16, text, "name")
        y = b.write(x, y + 26, "The points say how much a moment changed your team's chance to win, in percent. That was measured in 24,912 ranked "
                    "games. In a close game everything counts more. Vision, crowd control and healing have no moment of their own, so they only "
                    "count in the AI score.", "body", "quiet", wide) + 18
        space, ends = (wide - 32) / 2, []
        for column, (title, some, color, empty) in enumerate((("What you gained", good, "win", "No good moments."),
                                                              ("What you lost", bad, "loss", "No bad moments."))):
            left, top = x + column * (space + 32), y
            b.put(left, top + 14, title, "name", color)
            top += 28
            some = sorted(some, key=lambda m: -abs(m["points"]))
            for m in some if self.every else some[:MOMENTS]:
                b.line(left, top, left + space, top)
                kind, name, title, detail = self.moment(m, g)
                if kind == "champion":
                    b.champion(left, top + 9, name, 28)
                else:
                    b.card(left, top + 9, 28, 28, 14, "raised")
                    b.icon(left + 6, top + 15, name, color, 16)
                b.put(left + 40, top + 21, title, "strong", "text", width=space - 100)
                end = b.write(left + 40, top + 26, detail, "small", "quiet", space - 100)
                b.put(left + space, top + 28, points_text(m["points"]), "name", color, "e")
                top = max(top + 47, end + 8)
            if not some:
                b.put(left, top + 14, empty, "body", "quiet")
                top += 24
            ends.append(top)
        y = max(ends) + 6
        if max(len(good), len(bad)) > MOMENTS:
            b.button(x, y, "Show only the biggest" if self.every else f"Show all {len(good) + len(bad)} moments", self.show_all, "plain")
            y += 46
        return y

    def moment(self, m, g):
        """One moment in words: ("champion" or "icon", which one, title, details)."""
        names, kind = self.app.champions, m["kind"]
        when = f"{m['at'] // 60}:{m['at'] % 60:02d}"

        def name(key):
            return names.get(key, {}).get("name", key)

        if kind in ("kill", "assist"):
            title = f"You killed {name(m['who'])}{' 1v1' if m['rival'] or m['n'] == 1 else ''}" if kind == "kill" else f"You helped to kill {name(m['who'])}"
            words = [when, *([f"{m['share']}% of the damage was yours"] if m["n"] > 1 and m.get("share") else ["nobody helped you"] if m["n"] == 1 else [])]
            if m["n"] > 1:
                words.append(f"{m['n']} of you took part")
            if m.get("gold"):
                words.append(f"{m['gold']} shutdown gold")
            return "champion", m["who"], title, ", ".join(words) + "."
        if kind == "death":
            title = f"{name(m['who'])} killed you{' 1v1' if m['n'] == 1 else ''}" if m["who"] else "A tower or a monster killed you"
            words = [when, *([f"{m['n']} enemies took part"] if m["n"] > 1 else []), "in a team fight" if m["fight"] else "outside of a team fight"]
            if m.get("gold"):
                words.append(f"{m['gold']} shutdown gold for them")
            detail = ", ".join(words) + "."
            if m["cost"]:
                lost = {what: m["cost"].count(what) for what in dict.fromkeys(m["cost"])}
                detail += " While you were dead they took " + join([
                    count(n, {**MONSTERS, **BUILDINGS}[what]) if n > 1 else ONE[what] for what, n in lost.items()]) + "."
            return ("champion", m["who"], title, detail) if m["who"] else ("icon", "death", title, detail)
        if kind == "monster":
            thing = DRAGONS.get(m["which"]) or MONSTERS[m["what"]]
            title = f"You stole the {thing}" if m.get("stolen") else f"Your team took {'a' if m['what'] == 'grubs' else 'the'} {thing}"
            words = [when, "you took it alone" if m["n"] == 1 else f"{m['n']} of you took part" + (", the last hit was yours" if m["last"] else "")]
            if m["soul"]:
                words.append("it was the Dragon Soul")
            return "icon", "steal" if m.get("stolen") else SIGNS[m["what"]], title, ", ".join(words) + "."
        if kind == "building":
            lane = WHERE.get(m["lane"]) if m["what"] != "nexus" else None
            title = f"Your team took {'the' if m['what'] != 'nexus' else 'a'} {BUILDINGS[m['what']]}{f' in {lane}' if lane else ''}"
            words = [when, "you took it alone" if m["n"] == 1 else f"{m['n']} of you took part"] + (["the first tower of the game"] if m["first"] else [])
            return "icon", "inhibitor" if m["what"] == "inhibitor" else "tower", title, ", ".join(words) + "."
        if kind == "farm":
            rival = name(g["rival"]["champion"]) if g.get("rival") else "your opponent"
            when = f"after minute {LEAD}" if m["part"] else f"until minute {min(LEAD, int(g['minutes']))}"
            return "icon", "farm", f"{abs(m['cs'])} CS {'more' if m['cs'] >= 0 else 'less'} than {rival}", f"In the minutes {when}." if m["part"] else f"From the start {when}."
        if kind == "plates":
            return "icon", "plates", f"You took {count(m['n'], 'turret plate')}", "120 gold for each one. The times are not told."
        if kind == "steal":
            return "icon", "steal", f"You stole {count(m['n'], 'big monster')}", "The enemy did not get it either, so it counts twice."
        return "icon", "steal", f"The enemy stole {count(m['n'], 'big monster')}", "Taken away while your team fought for it."

    def chance(self, b, x, y, wide, g):
        """The chance of your team to win after every minute, with your biggest moments on it."""
        chances, high = g["chances"], 168
        b.put(x, y + 14, "Your team's chance to win", "name")
        b.put(x + wide, y + 14, f"{'Won' if g['win'] else 'Lost'} at {length_text(g)}", "body", "win" if g["win"] else "loss", "e")
        y += 30
        left, right, last = x + 44, x + wide - 8, max(g["minutes"], len(chances) - 1)

        def place(minute, share):
            return left + (right - left) * minute / last, y + 10 + (high - 20) * (1 - share / 100)

        b.card(x, y, wide, high + 26, 10, "back")
        for share in (0, 50, 100):
            b.line(left, place(0, share)[1], right, place(0, share)[1], "quiet" if share == 50 else "line")
            b.put(left - 8, place(0, share)[1] + 4, f"{share}%", "tiny", "dim", "e")
        for minute in range(5, int(last) + 1, 5):
            b.put(place(minute, 0)[0], y + high + 14, minute, "tiny", "dim", "center")
        points = [place(min(last, n), share) for n, share in enumerate(chances)]
        if len(points) > 1:
            b.image(left, y, b.shapes.curve(round(right - left), high, tuple((round(px - left, 1), round(py - y, 1)) for px, py in points), "gold", 2.5))
        for m in (m for m in g["moments"] if abs(m["points"]) >= ON_CURVE and m["kind"] in ("kill", "assist", "death", "monster", "building")):
            minute = m["at"] / 60
            n = min(len(chances) - 1, int(minute))
            after = chances[min(len(chances) - 1, n + 1)]
            px, py = place(min(last, minute), chances[n] + (after - chances[n]) * (minute - n))
            size = 10 if abs(m["points"]) >= 2 * ON_CURVE else 8
            b.card(px - size / 2, py - size / 2, size, size, size / 2, "win" if m["points"] > 0 else "loss", "back", 1)
            _, _, title, detail = self.moment(m, g)
            b.area(px - 8, py - 8, px + 8, py + 8, tip=f"{points_text(m['points'])}  {title}. {detail}")
        return y + high + 26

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
