"""Profile: who you are as a player. Your rank and how it moved, your champions and roles, your records and what you are strong at."""

import time

import ai_score
import match_history
import profiles
from ai_score import who_carried
from champ_select import ROLES
from look import COLORS, mix
from match_history import day, my_numbers, signed
from parts import MARGIN, Board
from review import count

ART, MOST = 640, 6
RADAR = ("fights", "alive", "damage", "teamfights", "income", "rival", "monsters", "vision")


def mean(values):
    values = list(values)
    return sum(values) / len(values) if values else 0


class ProfilePage:
    title, icon = "Profile", "profile"

    def __init__(self, app):
        self.app = app
        self.board = Board(app.stage, app, self.paint)

    def refresh(self):
        app = self.app
        self.board.show((app.version, app.use_sample, len(app.champions), app.rank, app.my_name, len(app.settings["goals_done"]),
                         profiles.active, app.signed, repr(profiles.known)))

    def escape(self):
        pass

    # ----- The page -----

    def paint(self, b):
        app, games = self.app, self.app.shown_games
        missing = app.missing(b)
        if missing:
            return missing
        if not games:
            end = b.nothing("profile", "No games yet", "Open League. Your profile is made from your finished games.", ("Show me a sample", app.toggle_sample))
            return self.accounts(b, b.column()[0], end + 10, b.column()[1]) + MARGIN
        x, wide = b.column()
        y = self.head(b, x, wide, games) + 18
        half = round(wide * .56)
        a, c = self.climb(b, x, y, half - 8, games), self.shape(b, x + half + 8, y, wide - half - 8, games)
        y = max(a, c) + 16
        y = self.champions(b, x, y, wide, games) + 16
        a, c = self.roles(b, x, y, half - 8, games), self.records(b, x + half + 8, y, wide - half - 8, games)
        return self.accounts(b, x, max(a, c) + 16, wide) + MARGIN

    def accounts(self, b, x, y, wide):
        """Every League account on this PC has its own profile. A click opens one."""
        if self.app.use_sample or not profiles.known:
            return y
        b.put(x, y + 20, "Your accounts", "head")
        y = b.write(x, y + 32, "Each one has its own games, rank, goal and champions. When you sign in to League with another account, its profile opens "
                    "by itself.", "small", "quiet", wide) + 12
        some = sorted(profiles.known, key=lambda n: (n != profiles.active, -profiles.known[n]["used"]))[:9]
        space = (wide - 28) / 3
        for n, number in enumerate(some):
            left, top, on, about = x + (space + 14) * (n % 3), y + 92 * (n // 3), number == profiles.active, profiles.summary(number)
            b.button_card(left, top, space, 80, f"Profile {number}", None if on else lambda i=number: self.app.see_profile(i), 12,
                          "raised" if on else "panel", "gold" if on else None, tip="This profile is open." if on else "Open this profile.")
            if about["main"]:
                b.champion(left + 16, top + 16, about["main"], 48)
            b.put(left + 78, top + 28, profiles.known[number]["name"], "strong", "text", width=space - 92)
            b.put(left + 78, top + 47, about["rank"] or "No rank seen yet", "small", "quiet", width=space - 92)
            words = f"{count(about['games'], 'game')}, {about['wins']} won" if about["games"] else "No games yet"
            b.put(left + 78, top + 65, words + (". Signed in now" if number == self.app.signed else ""), "small",
                  "win" if number == self.app.signed else "dim", width=space - 92)
        return y + 92 * ((len(some) - 1) // 3 + 1) - 12

    def head(self, b, x, wide, games):
        """Your name, your rank and the big numbers."""
        app, played = self.app, [g["champion"] for g in games]
        main = max(sorted(set(played)), key=played.count)
        b.picture(b.width - ART, 0, "art", main, ART, high=240)
        b.champion(x + 2, 30, main, 92, ring=COLORS["gold"])
        rank = app.rank if not app.use_sample else ("Ranked Solo", "Gold II", 48)
        # Only your own name is saved, on this PC, so you can tell your accounts apart.
        b.put(x + 118, 66, "Your profile" if app.use_sample or not app.my_name else app.my_name, "hero", width=wide - 420)
        if rank:
            mode, name, points = rank
            b.picture(x + 112, 80, "rank", name.split()[0], 48)
            end = b.put(x + 168, 104, name, "head")
            b.put(end + 10, 104, f"{points} LP in {mode}", "body", "quiet")
        else:
            b.put(x + 118, 104, "No rank seen yet", "body", "quiet")
        wins = sum(g["win"] for g in games)
        y, tiles = 146, [
            (f"{wins / len(games):.0%}", f"won, {wins} of {len(games)} games", "win" if wins * 2 >= len(games) else "loss"),
            (f"{mean(g['score'] for g in games):.0f}", "average AI score", "gold"),
            (f"{mean(g['kills'] for g in games):.1f} / {mean(g['deaths'] for g in games):.1f} / {mean(g['assists'] for g in games):.1f}", "kills, deaths, assists", "text"),
            (f"{sum(who_carried(g) == 'You carried' for g in games)}", "games you carried", "text"), (self.streak(games)[0], self.streak(games)[1], self.streak(games)[2])]
        b.card(x, y, wide, 84, 12, "panel")
        for n, (number, words, color) in enumerate(tiles):
            left = x + 24 + (wide - 40) * n / len(tiles)
            b.put(left, y + 44, number, "number", color)
            b.put(left, y + 66, words, "small", "quiet", width=(wide - 40) / len(tiles) - 12)
        return y + 84

    def streak(self, games):
        row = next((n for n, g in enumerate(games) if g["win"] != games[0]["win"]), len(games))
        return str(row), ("win" if games[0]["win"] else "loss" if row == 1 else "losses") + (
            "s" if games[0]["win"] and row > 1 else "") + " in a row", "win" if games[0]["win"] else "loss"

    def climb(self, b, x, y, wide, games):
        """Every rank the app saw, as a curve. Without enough of them your AI score."""
        mode = self.app.rank[0] if self.app.rank else "Ranked Solo"
        row = [] if self.app.use_sample else match_history.load_ranks().get(mode) or []
        high, start = 250, b.mark()
        use_rank = len(row) >= 3
        if use_rank:
            row = row[-60:]
            values, first, last = [r["points"] for r in row], row[0], row[-1]
            b.put(x + 24, y + 34, "Your climb", "head")
            change = last["points"] - first["points"]
            b.put(x + wide - 24, y + 34, f"{signed(change)} LP since {time.strftime('%d.%m.', time.localtime(first['from'] / 1000))}", "strong",
                  "win" if change > 0 else "loss" if change < 0 else "quiet", "e")
            under = first["rank"], last["rank"]
        else:
            some = games[:40][::-1]
            smooth = max(1, min(5, len(some) // 3))
            values = [mean(g["score"] for g in some[max(0, n - smooth + 1):n + 1]) for n in range(len(some))]
            b.put(x + 24, y + 34, "Your AI score", "head")
            b.put(x + wide - 24, y + 34, "LP appears here after a few ranked games", "small", "dim", "e")
            under = day(some[0]).split(" ")[0], day(some[-1]).split(" ")[0]
        low, top = min(values), max(values)
        room = max(top - low, 10)
        left, right, base, tall = x + 24, x + wide - 24, y + high - 46, high - 108
        points = [((right - left - 8) * n / max(1, len(values) - 1) + 4, 6 + (tall - 12) * (1 - (v - low) / room)) for n, v in enumerate(values)]
        for share in (0, .5, 1):
            b.line(left, base - tall * share, right, base - tall * share, mix("panel", "line", .7))
        if len(points) > 1:
            b.image(left, base - tall, b.shapes.curve(round(right - left), tall, points, "gold", 2.5))
        b.card(left + points[-1][0] - 6, base - tall + points[-1][1] - 6, 12, 12, 6, "gold", "panel", 2)
        b.put(left, base + 24, under[0], "small", "quiet")
        b.put(right, base + 24, under[1], "small", "text", "e")
        b.card(x, y, wide, high, 12, "panel", under=start)
        return y + high

    def shape(self, b, x, y, wide, games):
        """What kind of player you are: your average in the big areas of the AI score."""
        high, rows = 250, []
        for area in RADAR:
            found = [percent for g in games[:30] for name, percent, _ in ai_score.areas_in(g) if name == area]
            if len(found) >= 2:
                rows.append((ai_score.AREAS[area][0], mean(found)))
        b.card(x, y, wide, high, 12, "panel")
        b.put(x + 24, y + 34, "Your style", "head")
        b.put(x + wide - 24, y + 34, "50 is average", "small", "dim", "e")
        top = max((r[1] for r in rows), default=0)
        for n, (name, value) in enumerate(rows):
            line = y + 52 + 23 * n
            color = "gold" if value == top else "win" if value >= 57 else "loss" if value <= 43 else "title"
            b.put(x + 24, line + 13, name, "small", "text")
            b.bar(x + 190, line + 5, wide - 190 - 66, 8, value / 100, color)
            b.line(x + 190 + (wide - 256) / 2, line + 2, x + 190 + (wide - 256) / 2, line + 16, "quiet")
            b.put(x + wide - 24, line + 14, f"{value:.0f}", "strong", "text", "e")
        return y + high

    def champions(self, b, x, y, wide, games):
        """Your most played champions as cards. A click shows the builds."""
        keys = sorted({g["champion"] for g in games}, key=lambda c: (-sum(g["champion"] == c for g in games), c))[:MOST]
        b.put(x, y + 14, "Your champions", "head")
        y, gap = y + 28, 12
        space = (wide - gap * (MOST - 1)) / MOST
        for n, key in enumerate(keys):
            own = [g for g in games if g["champion"] == key]
            wins, left = sum(g["win"] for g in own), x + (space + gap) * n
            name = self.app.champions.get(key, {}).get("name", key)
            b.button_card(left, y, space, 142, name, lambda k=key: self.builds(k), 12, "panel", tip=f"{name}: see the builds")
            b.champion(left + space / 2 - 28, y + 14, key, 56, ring=COLORS["gold"] if not n else None)
            b.put(left + space / 2, y + 92, name, "strong", "text", "center", space - 16)
            share = wins / len(own)
            b.put(left + space / 2, y + 111, f"{share:.0%} of {count(len(own), 'game')}", "small", "win" if share > .5 else "loss" if share < .5 else "quiet", "center")
            b.put(left + space / 2, y + 129, f"AI score {mean(g['score'] for g in own):.0f}", "small", "quiet", "center")
        return y + 142

    def builds(self, key):
        self.app.pages["builds"].show(key)
        self.app.go("builds")

    def roles(self, b, x, y, wide, games):
        """How often you play each role and how it goes."""
        b.card(x, y, wide, 226, 12, "panel")
        b.put(x + 24, y + 34, "Your roles", "head")
        for n, role in enumerate(ROLES):
            own, line = [g for g in games if g["role"] == role], y + 56 + 32 * n
            b.put(x + 24, line + 15, role, "strong" if own else "body", "text" if own else "dim")
            b.bar(x + 104, line + 6, wide - 104 - 224, 9, len(own) / len(games), "title")
            if own:
                wins = sum(g["win"] for g in own)
                b.put(x + wide - 118, line + 15, f"{wins} won, {len(own) - wins} lost", "small", "quiet", "e")
                b.put(x + wide - 24, line + 15, f"AI score {mean(g['score'] for g in own):.0f}", "small", "text", "e")
            else:
                b.put(x + wide - 24, line + 15, "not played", "small", "dim", "e")
        return y + 226

    def records(self, b, x, y, wide, games):
        """Your best single games. A click opens the game."""
        b.card(x, y, wide, 226, 12, "panel")
        b.put(x + 24, y + 34, "Your records", "head")
        normal = [g for g in games if g["role"]] or games
        rows = [("Best AI score", max(normal, key=lambda g: g["score"]), lambda g: str(g["score"])),
                ("Most kills", max(normal, key=lambda g: g["kills"]), lambda g: str(g["kills"])),
                ("Most CS per minute", max(normal, key=lambda g: g["farm_min"]), lambda g: f"{g['farm_min']:.1f}"),
                ("Fewest deaths", min(normal, key=lambda g: (g["deaths"], -g["minutes"])), lambda g: str(g["deaths"])),
                ("Most damage per minute", max(normal, key=lambda g: my_numbers(g).get("dpm") or 0), lambda g: f"{my_numbers(g).get('dpm') or 0:,.0f}")]
        for n, (title, g, value) in enumerate(rows):
            line = y + 50 + 34 * n
            b.button_card(x + 10, line, wide - 20, 32, f"Record {title}", lambda i=g["id"]: self.open_game(i), 8, "panel", tip=f"{day(g)}, {'won' if g['win'] else 'lost'}. Click to open the game.")
            b.put(x + 24, line + 21, title, "body")
            b.champion(x + wide - 128, line + 3, g["champion"], 26)
            b.put(x + wide - 24, line + 21, value(g), "strong", "gold", "e")
        return y + 226

    def open_game(self, number):
        self.app.pages["history"].open_game(number)
        self.app.go("history")
