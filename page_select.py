"""Champ select: whom to ban, whom you play against, which of your champions fits, and its runes, spells and first items."""

import champ_select
import game_plan
import item_logic
import waiting
from champ_select import CHAMPION_ENOUGH, LANE_ENOUGH, ROLES
from champion_grid import ChampionGrid
from look import COLORS, mix
from parts import MARGIN, Board

ART = 640
AUTO = "Automatic"


class SelectPage:
    title, icon = "Champ select", "select"

    def __init__(self, app):
        self.app, self.role, self.clicked, self.last_hover, self.shown_picks = app, AUTO, None, None, []
        self.choosing = None  # "runes" or "rival" while all champions are shown to choose from.
        self.board = Board(app.stage, app, self.paint)
        self.grid = ChampionGrid(self.board, app, self.take)

    def refresh(self):
        app = self.app
        self.board.show((repr(app.select), self.role, self.clicked, self.choosing, app.rival, repr(app.mains()), app.version,
                         app.reader and app.reader.games // 50, len(app.champions)))

    def new_match(self):
        self.role, self.clicked, self.choosing = AUTO, None, None

    def choose_role(self, role):
        self.role = role
        self.refresh()

    def click_pick(self, key):
        """Show the runes of this champion."""
        self.clicked = key
        self.refresh()

    def choose(self, what):
        """Show the pictures of all champions, to choose one for "runes" or as your "rival". None closes them."""
        select, self.choosing = self.app.select, what
        self.grid.role, self.grid.out = None, ()
        if what == "rival" and select:  # Those who usually play your role come first. Nobody can play a banned champion.
            self.grid.role, self.grid.out = select["me"]["role"] if self.role == AUTO else self.role, select["bans"]
        self.board.go_to(0)
        self.refresh()
        if what:
            self.grid.field.focus()

    def take(self, key):
        what, self.choosing = self.choosing, None
        if what == "rival":
            self.app.choose_rival(key)
        else:
            self.click_pick(key)

    def escape(self):
        if self.choosing:
            self.choose(None)

    # ----- The page -----

    def paint(self, b):
        app, select, champions = self.app, self.app.select, self.app.champions
        self.shown_picks = []
        soon = None if select else game_plan.waiting_for(app)
        if soon:
            return game_plan.page(b, app, soon)
        if not select or not champions:
            return app.missing(b) or waiting.paint(b, app, "No champ select right now", "Bans, champions, runes and summoner spells for "
                                                   "you appear here as soon as champ select starts.",
                                                   ("Show me a sample", app.toggle_sample))
        select = {**select, "me": dict(select["me"])}
        given = select["me"]["role"]
        if self.role != AUTO:
            select["me"]["role"] = self.role
        me, role = select["me"], select["me"]["role"]
        select = champ_select.with_rival(select, app.roles_played(), app.rival)
        lanes = app.lanes_of(role)
        advice = champ_select.advise_select(select, app.mains(), champions, lanes)
        if not me["locked"] and not select["aram"]:
            self.shown_picks = [pick["key"] for pick in advice["ranked"][:3]]
        if me["champion"] != self.last_hover:
            self.last_hover, self.clicked = me["champion"], None
        key = me["champion"] if me["locked"] else (
            self.clicked or me["champion"] or (self.shown_picks[0] if self.shown_picks else None))

        if me["locked"] and key and role and not select["aram"]:
            others = [(e["champion"], e["role"]) for e in select["enemies"] if e["champion"] != select["rival"]]
            game_plan.remember(app, key, role, select["rival"], others)
        elif select["aram"] and not app.use_sample:
            app.before = None  # There is no lane to plan for.
        x, wide = b.column()
        if self.choosing:
            b.button(x, 26, "Back", lambda: self.choose(None), "plain", "back")
            b.put(x + 106, 52, "Who do you play against?" if self.choosing == "rival" else "Whose runes do you want to see?", "page")
            return self.grid.paint_all(b, x, 84, wide) + MARGIN
        if key:
            b.picture(b.width - ART, 0, "art", key, ART, high=240)
        b.put(x, 62, "Champ select", "hero")
        b.chips(x, 82, [(f"Automatic: {given}" if given else AUTO, AUTO), *((r, r) for r in ROLES)], self.role, self.choose_role)
        y = self.teams(b, x, 140, wide, select) + 26
        if me["locked"] and key and role and not select["aram"]:
            b.put(x, y + 14, "Your plan", "head")
            y = game_plan.paint(b, app, x, y + 28, wide, {"key": key, "role": role, "rival": select["rival"], "others": others}) + 28
        if select.get("can_ban", True) and not me["locked"] and not select["aram"]:
            y = self.bans(b, x, y, wide, select, lanes) + 26
        if not me["locked"] or select["aram"]:
            y = self.picks(b, x, y, wide, select, advice, key) + 28
        if role and not select["aram"]:
            y = self.versus(b, x, y, wide, key, select, lanes) + 28
        if key:
            y = self.setup(b, x, y, wide, key, select, lanes)
        elif not me["locked"]:
            b.button(x, y - 6, "See the runes of any champion", lambda: self.choose("runes"), "plain", "champions")
            y += 40
        return y + MARGIN

    def teams(self, b, x, y, wide, select):
        """Everyone who is picked so far. Your own place has a gold ring, and the enemy you play against a red one."""
        champions, step = self.app.champions, 66
        order = {role: n for n, role in enumerate(ROLES)}
        mine = sorted([dict(select["me"], me=True), *select["allies"]], key=lambda p: order.get(p["role"], 9))
        b.put(x, y + 14, "Your team", "strong", "title")
        for n in range(5):
            p, place = mine[n] if n < len(mine) else None, x + step * n
            you = bool(p and p.get("me"))
            if p and p["champion"]:
                b.champion(place, y + 26, p["champion"], 50, ring=COLORS["gold"] if you else None, tip=champions[p["champion"]]["name"])
            else:
                b.card(place, y + 26, 50, 50, 25, "panel", "gold" if you else "line")
            if you or p and p["role"]:
                b.put(place + 25, y + 94, "You" if you else p["role"], "tiny", "gold" if you else "quiet", "center")

        left, can = x + 5 * step + 60, bool(select["me"]["role"]) and not select["aram"]
        end = b.put(left, y + 14, "Enemies", "strong", "loss")
        if can:
            b.put(end + 14, y + 13, "Click the one you play against", "small", "quiet")
        for n in range(5):
            place, p = left + step * n, select["enemies"][n] if n < len(select["enemies"]) else None
            if p:
                self.enemy(b, place, y, p, select, can)
                continue
            circle = b.card(place, y + 26, 50, 50, 25, "panel", "line")
            if can:
                b.put(place + 25, y + 58, "+", "head", "dim", "center")
                b.area(place - 5, y + 20, place + 55, y + 98, f"Empty {n + 1}", lambda: self.choose("rival"), images=[
                    (circle, b.shapes.card(50, 50, 25, "panel", "line"), b.shapes.card(50, 50, 25, "raised", "loss"))],
                    tip="Not picked yet. Click if you know already whom you play against.")
        return y + 98

    def enemy(self, b, x, y, p, select, can):
        """One enemy. A click says that you play against this one."""
        key, name = p["champion"], self.app.champions[p["champion"]]["name"]
        rival, told, guess = key == select["rival"], select["told"], p.get("guess")
        frame = b.card(x - 3, y + 23, 56, 56, 28, None, "loss" if rival else "back", 2)
        b.champion(x, y + 26, key, 50, dark=bool(p.get("expected")))
        if rival:
            b.put(x + 25, y + 94, "Opponent?" if guess else "Opponent", "tiny strong", "loss", "center")
        elif p["role"]:
            b.put(x + 25, y + 94, p["role"] + ("?" if guess else ""), "tiny", "dim" if guess else "quiet", "center")
        if can:
            tip = (f"You play against {name}. Click again to take it back." if rival and told else
                   f"The app guesses that you play against {name}. Click to confirm." if rival and guess else
                   f"You play against {name}." if rival else f"Click if you play against {name}.")
            b.area(x - 5, y + 20, x + 55, y + 98, f"Enemy {name}", lambda: self.app.choose_rival(None if rival and told else key), images=[
                (frame, b.shapes.card(56, 56, 28, None, "loss" if rival else "back", 2), b.shapes.card(56, 56, 28, None, "text", 2))], tip=tip)

    # ----- You against your opponent -----

    def versus(self, b, x, y, wide, key, select, lanes):
        """What is known about your lane, and what the app would build against this opponent."""
        app, champions, role, rival = self.app, self.app.champions, select["me"]["role"], select["rival"]
        free = len(select["enemies"]) < 5
        if not rival and key and not select["enemies"]:
            self.plan(b, x, y + 52, wide, key, role, select)
        if not rival:
            b.put(x, y + 14, "Who do you play against?", "head")
            b.put(x, y + 36, "Click an enemy above as soon as you know. The runes, spells and items then fit your opponent." if select["enemies"]
                  else "The enemies appear above one after the other. If you know your opponent already, choose him here.", "small", "quiet")
            if free:
                b.button(x + wide, y + 2, "Choose from all champions", lambda: self.choose("rival"), "plain", "champions", "e")
            return y + (52 + 104 if key and not select["enemies"] else 40)
        name = champions[rival]["name"]
        end = b.put(x, y + 14, f"You against {name}", "head")
        if any(e["champion"] == rival and e["guess"] for e in select["enemies"]):
            b.put(end + 16, y + 13, "Our guess. Click another enemy if it is wrong.", "small", "gold")
        if free:
            b.button(x + wide + 8, y - 10, "Choose from all champions", lambda: self.choose("rival"), "quiet", "champions", "e")
        y += 30
        if not key:
            return b.write(x, y, f"Hover your champion in League, then you see here what to expect against {name}.", "body", "quiet", wide)
        start, me = b.mark(), champions[key]["name"]
        facts = champ_select.against(key, rival, role, champions, lanes, app.games)
        b.champion(x + 22, y + 22, key, 54)
        b.champion(x + 66, y + 22, rival, 54, ring=COLORS["loss"])
        text, half = x + 142, round(wide * .47)
        room = half - 142 - 10
        end = b.write(text, y + 18, f"{name} deals {facts['damage']} {'from range' if facts['ranged'] else 'up close'}.", "strong", "text", room) + 3
        games, wins = facts["real"]
        end = b.write(text, end, f"No real game of {me} against {name} yet." if not games else
                      f"{me} won {wins / games:.0%} of {games} real games against {name}." if games >= LANE_ENOUGH else
                      f"{me} won {wins} of {games} real game{'' if games == 1 else 's'} against {name}, too few to count ({LANE_ENOUGH} needed).",
                      "small", "quiet", room) + 3
        games, wins = facts["own"]
        end = b.write(text, end, f"You won {wins} of your {games} game{'' if games == 1 else 's'} against {name}." if games else
                      f"You have no saved game against {name}.", "small", "quiet", room) + 5
        for sign, color, some in (("+", "win", facts["good"]), ("\u2212", "loss", facts["bad"])):
            for line in some[:2]:
                b.put(text, end + 13, sign, "strong", color)
                end = b.write(text + 16, end, line[0].upper() + line[1:], "small", "text", room - 16) + 4

        others = [(e["champion"], e["role"]) for e in select["enemies"] if e["champion"] != rival]
        plan = item_logic.plan_against(key, role, rival, others, app.info["items"], app.info["champions"], app.real_games_of(key, None)[0])
        if plan:
            app.keep_plan(key, role, plan)
            items, left, space = app.info["items"], x + half + 24, (wide - half - 44) / 5
            parts = (("First item", "first", "gold"), ("If behind", "behind", "loss"), ("If even", "even", "text"),
                     ("If ahead", "ahead", "win"), ("Boots", "boots", "quiet"))
            for n, (title, part, color) in enumerate(parts):
                place = left + space * n
                b.put(place, y + 34, title, "label", color)
                for m, (item, why) in enumerate(plan[part]):
                    info = items[str(item)]
                    b.picture(place, y + 44 + 46 * m, "item", item, 40, tip=f"{info['name']}, {info['gold']:,} gold. {why}")
            end = max(end, b.write(left, y + 144, "The second item depends on how you do. The match page keeps it up to date.",
                                   "tiny", "quiet", wide - half - 44))
            b.line(x + half + 4, y + 18, x + half + 4, end - 2)
        b.card(x, y, wide, end + 14 - y, 14, "panel", under=start)
        return end + 14

    def plan(self, b, x, y, wide, key, role, select):
        """What the app would build as long as no enemy is known. In the match it begins with the same first item."""
        app = self.app
        plan = item_logic.plan_against(key, role, None, [], app.info["items"], app.info["champions"], app.real_games_of(key, None)[0])
        b.card(x, y, wide, 90, 14, "panel")
        if not plan:
            b.put(x + 24, y + 50, "No build is known for this champion here yet.", "body", "quiet")
            return
        app.keep_plan(key, role, plan)
        items, place = app.info["items"], x + 24
        for title, part, color in (("First item", "first", "gold"), ("Then", "even", "text"), ("Boots", "boots", "quiet")):
            b.put(place, y + 26, title, "label", color)
            for n, (item, why) in enumerate(plan[part]):
                b.picture(place + 48 * n, y + 36, "item", item, 40, tip=f"{items[str(item)]['name']}, {items[str(item)]['gold']:,} gold. {why}")
            place += max(110, 48 * len(plan[part]) + 40)
        b.write(place + 10, y + 45, "Without an opponent the app plans for a usual enemy team. It gets exact as soon as you see the enemies, and your "
                "match begins with the same plan.", "small", "quiet", x + wide - place - 40, "w")

    def bans(self, b, x, y, wide, select, lanes):
        champions = self.app.champions
        ideas = champ_select.ban_ideas(select, self.app.mains(), champions, lanes, self.app.games)
        b.put(x, y + 14, "Ban ideas", "head")
        place = x + wide
        for key in sorted((k for k in select["bans"] if k in champions), reverse=True)[:12]:
            place -= 32
            b.picture(place, y - 6, "champion", key, 26, dark=True, tip=f"{champions[key]['name']} is banned")
        if place < x + wide:
            b.put(place - 10, y + 12, "Banned", "small", "quiet", "e")
        y += 28
        if not ideas:
            return b.write(x, y, "Play some games in this role, or choose your champions in My champions, to get ban ideas.", "body", "quiet")
        keys = {c["name"]: k for k, c in champions.items()}
        space, tall = wide / 3, 0
        for n, (name, reason) in enumerate(ideas):
            left = x + space * n
            b.picture(left, y + 2, "champion", keys.get(name, ""), 44, 10)
            b.card(left + 28, y + 30, 20, 20, 10, "loss", "back", 2)
            b.icon(left + 30, y + 32, "ban", "back", 16)
            b.put(left + 60, y + 16, name, "strong", width=space - 80)
            tall = max(tall, b.write(left + 60, y + 22, f"{reason}.", "small", "quiet", space - 84) - y, 50)
        return y + tall

    def picks(self, b, x, y, wide, select, advice, key):
        """Your champions for this match, the best one first."""
        role = advice["role"]
        if select["aram"]:
            note = "ARAM: champions are random, so only runes and spells are shown."
        elif not advice["had_list"]:
            note = (f"You have not chosen champions for {role} yet. " if role else "You have not chosen any champions yet. ") + \
                "Add some in My champions, or just pick someone to see runes."
        elif not advice["ranked"]:
            note = "All your champions for this role are picked or banned."
        else:
            note = None
        if note:
            y = b.write(x, y, note, "body", "quiet", wide)
        else:
            end = b.put(x, y + 14, "Your champions for this match", "head")
            needs = champ_select.team_needs([a["champion"] for a in select["allies"]], self.app.champions)
            if needs:
                b.put(end + 18, y + 13, f"Your team still needs {' and '.join(filter(None, (', '.join(needs[:-1]), needs[-1])))}.", "strong", "gold",
                      width=x + wide - end - 20)
            y += 28
            gap, some = 14, advice["ranked"][:3]
            space, start, ends = (wide - 2 * gap) / 3, b.mark(), []
            for n, pick in enumerate(some):
                ends.append(self.pick(b, x + (space + gap) * n, y, space, pick))
            for n, pick in enumerate(some):
                on = pick["key"] == key
                b.button_card(x + (space + gap) * n, y, space, max(ends) - y, pick["name"], lambda k=pick["key"]: self.click_pick(k), 12,
                              "panel", mix("panel", "gold", .8) if on else "panel", 1, lit_border="gold", under=start)
            y = max(ends)
        if advice["out"]:
            y = b.write(x, y + 10, f"Not available: {', '.join(advice['out'])}.", "small", "quiet", wide)
        return y

    def pick(self, b, x, y, wide, pick):
        """One card. The ring and the number say how well the champion fits, 50 is neutral."""
        color = "win" if pick["score"] > 50 else "loss" if pick["score"] < 50 else "title"
        b.ring(x + 50, y + 52, 72, [(pick["score"] / 100, color)], thick=4)
        b.picture(x + 20, y + 22, "champion", pick["key"], 60)
        games, wins = pick["real"]
        b.put(x + 102, y + 44, pick["name"], "head", width=wide - 116)
        end = b.put(x + 102, y + 66, f"Fit {pick['score']}", "strong", color)
        b.put(end + 6, y + 66, "50 is neutral", "small", "quiet")
        # A win rate from a few games says nothing.
        b.put(x + 102, y + 84, f"Won {wins / games:.0%} of {games} real games" if games >= CHAMPION_ENOUGH else
              f"Only {games} real games so far", "small", "quiet")
        y += 104
        lines = [("+", "win", t) for t in pick["good"][:3]] + [("\u2212", "loss", t) for t in pick["bad"][:2]]
        for sign, color, text in lines or [("", "quiet", "Nothing special for or against yet")]:
            b.put(x + 24, y + 13, sign, "strong", color)
            y = b.write(x + (40 if sign else 24), y, text[0].upper() + text[1:], "small", "text", wide - 60) + 5
        return y + 12

    def setup(self, b, x, y, wide, key, select, lanes):
        """Runes in the same order as in League, from top to bottom, and the spells."""
        setup = champ_select.setup_for(key, select, self.app.champions, lanes)
        runes, (spells, why, other) = setup["runes"], setup["spells"]
        b.put(x, y + 14, f"Runes and spells for {setup['name']}, {setup['role']}", "head")
        if not select["me"]["locked"]:
            b.button(x + wide + 8, y - 10, "See another champion", lambda: self.choose("runes"), "quiet", "champions", "e")
        y += 30
        start, space, ends = b.mark(), wide / 4, []
        columns = ((runes["tree"], runes["runes"], x + 24), (runes["second"], runes["extra"], x + 24 + space))
        for number, (tree, some, left) in enumerate(columns):
            top = y + 20
            b.picture(left, top, "rune", tree, 26)
            b.put(left + 36, top + 18, tree, "name", "title")
            top += 40
            for n, rune in enumerate(some):
                size = 52 if not number and not n else 36
                b.picture(left + (0 if size == 52 else 8), top, "rune", rune, size)
                b.write(left + 64, top + size / 2 - 9, rune, "strong" if size == 52 else "body", width=space - 84)
                top += size + 10
            if number:
                b.put(left, top + 18, "Small stats", "small", "quiet")
                for n, name in enumerate(runes["small"]):
                    b.picture(left + n * 34, top + 26, "rune", name, 26, tip=name)
                top += 62
            ends.append(top)
        left, top = x + 24 + 2 * space, y + 20
        b.put(left, top + 18, "Summoner spells", "name", "title")
        top += 40
        for spell in spells:
            b.picture(left, top, "spell", spell, 40)
            b.put(left + 54, top + 25, spell, "strong")
            top += 50
        ends.append(b.write(left, top, f"{why}." + (f" Other option: {other}." if other else ""), "small", "quiet", space - 44) + 6)
        left, top = x + 24 + 3 * space, y + 20
        b.put(left, top + 18, "Why, for this match", "name", "title")
        top += 34
        texts = runes["why"] or ["The usual page. Nothing in this match changes it."]
        if key not in self.shown_picks:
            rating = setup["rating"]
            texts = texts + [f"Fit: {rating['score']}, 50 is neutral"] + [f"+ {t}" for t in rating["good"][:3]] + [
                f"\u2212 {t}" for t in rating["bad"][:3]]
        for text in texts:
            top = b.write(left, top, text, "small", "text", space - 44) + 7
        ends.append(top)
        b.card(x, y, wide, max(ends) + 10 - y, 14, "panel", under=start)
        for n in (1, 2, 3):
            b.line(x + space * n + 4, y + 20, x + space * n + 4, max(ends) - 10)
        return max(ends) + 10
