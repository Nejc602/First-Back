"""In match: what to build next, how your lane goes, and how strong all ten players are."""

import game_plan
import item_logic
import shop
import shopping
import waiting
from champ_select import ROLES
from look import COLORS, FONTS, mix
from parts import MARGIN, Board, Field

ART = 640
ALL = "All"
FACTS = {"item gold": "Item gold", "level": "Level", "CS": "CS", "K/D/A": "K / D / A"}
LANES = {-2: "Far behind", -1: "Behind", 0: "Even with", 1: "Ahead of", 2: "Far ahead of"}
CHANGES = {-1: "Cheaper items and protection count more now.", 0: "Neither of you is clearly stronger.",
           1: "Damage counts more now."}


def parts_of(option, items):
    """The parts of an item: ([(item, gold still needed for it), ...], gold to put them together). 0 means you own it."""
    pool, found = list(option["used"]), []
    parts = [int(p) for p in items[str(option["id"])]["from"] if str(p) in items]
    for part in parts:
        if part in pool:
            pool.remove(part)
            found.append((part, 0))
            continue
        left, used = item_logic.cost_left(part, pool, items)
        for own in used:
            pool.remove(own)
        found.append((part, left))
    return found, option["cost"] - sum(items[str(p)]["gold"] for p in parts)


def lane_facts(lane):
    """One line with the facts of your lane, for tests and for the small text under the mouse."""
    own = f" plus {lane['unspent']:,} unspent" if lane["unspent"] else ""  # Unspent gold that closes the gap.
    return ", ".join(f"{name} {mine:,}{own if name == 'item gold' else ''} against {theirs:,}" if isinstance(mine, int)
                     else f"{name} {mine} against {theirs}" for name, mine, theirs in lane["facts"])


def me_key(game):
    return game["me"]["key"].lower() if game["me"] else None


class MatchPage:
    title, icon = "In match", "match"

    def __init__(self, app, stage=None, over_game=False):
        self.app, self.choosing, self.folder, self.folder_of = app, False, ALL, None
        self.over_game = over_game  # In the overlay: shorter, and without typing, because the game has the keyboard.
        self.changing = False  # True while you choose whom you play against.
        self.board = Board(stage or app.stage, app, self.paint)
        self.field = Field(self.board, "Search all items", changed=self.typed, enter=self.take_first)

    def refresh(self):
        """Called whenever something could have changed."""
        app, game = self.app, self.app.game
        seen = game and (game["me"], game["my_team"], game["enemies"], game["gold"], game["time"], game["real_stats"],
                         game["advice"], app.chosen, app.use_sample)
        self.board.show((repr(seen), self.choosing, self.changing, app.rival, len(app.champions), app.version, repr(app.scout.found), repr(app.settings["mains"]) if not game else None))

    def escape(self):
        self.changing = False
        if self.choosing:
            self.choose(None)
        self.refresh()

    def change_rival(self, on):
        self.changing = on
        self.refresh()

    def take_rival(self, key):
        self.changing = False
        self.app.choose_rival(key)

    # ----- The page -----

    def paint(self, b):
        app, game = self.app, self.app.game
        if not game:
            self.choosing = False
            soon = game_plan.waiting_for(app)
            if soon:
                return game_plan.page(b, app, soon)
            return app.missing(b) or waiting.paint(b, app, "No match right now", "What to build next and how strong everyone is appears "
                                                   "here as soon as your match starts.", ("Show me a sample match", app.toggle_sample))
        x, wide = b.column()
        if self.choosing and game["advice"]:
            return self.paint_items(b, x, wide, game)
        y = 20 if self.over_game and game["me"] else self.head(b, x, game)
        advice = game["advice"]
        if not advice:
            y = b.write(x, y, game["no_advice"], "body", "quiet", wide) + 28
        else:
            y = self.options(b, x, y, wide, game, advice) + 14
            y = self.shopping(b, x, y, wide, game)
            soon = game_plan.waiting_for(app) if game["time"] < shopping.BEGIN and not self.over_game else None
            if soon and soon["key"] == me_key(game):
                y = game_plan.paint(b, app, x, y, wide, soon) + 14
            y = self.after(b, x, y, wide, advice)
            if self.changing or not advice["lane"] and game["map"] == 11 and len(game["enemies"]) > 1:
                y = self.ask_rival(b, x, y, wide, game, advice["lane"]) + 20
            elif advice["lane"]:
                y = self.lane(b, x, y, wide, game, advice["lane"]) + 20
            y = self.notes(b, x, y, wide, game, advice) + 28
            if app.scout.found and not self.over_game and len(game["enemies"]) == 5:
                y = self.enemies(b, x, y, wide, game) + 26
        return self.teams(b, x, y, wide, game) + MARGIN

    def head(self, b, x, game):
        """Your champion with its artwork, your gold and the time."""
        me = game["me"]
        minutes, seconds = divmod(game["time"], 60)
        if not me:
            b.put(x, 66, "Your champion was not found", "page")
            return 110
        b.picture(b.width - ART, 0, "art", me["key"], ART, high=240)
        b.champion(x + 2, 28, me["key"], 76, me["level"], COLORS["gold"])
        left = x + 100
        end = b.put(left, 64, me["champion"], "hero")
        if me["role"] != "-":
            end = b.put(end + 12, 64, me["role"], "name", "quiet")
        if self.app.use_sample:
            wide = FONTS["label"].measure("Sample match") + 20
            b.card(end + 16, 43, wide, 26, 6, "raised")
            b.put(end + 26, 61, "Sample match", "label", "gold")
        b.icon(left, 80, "gold", "gold", 16)
        end = b.put(left + 24, 94, f"{game['gold']:,} gold", "strong", "gold")
        b.icon(end + 22, 80, "time", "quiet", 16)
        end = b.put(end + 45, 94, f"{minutes}:{seconds:02d}", "strong")
        end = b.put(end + 22, 94, me["kda"].replace("/", " / "), "strong")
        b.put(end + 22, 94, f"{me['cs']} CS", "strong")
        return 128

    # ----- What to build -----

    def options(self, b, x, y, wide, game, advice):
        options, items = advice["options"], self.app.info["items"]
        if not options:
            text = "Your build is complete." if advice["full"] else "No item fits right now."
            b.card(x, y, wide, 74, 12, "panel")
            b.icon(x + 24, y + 26, "check", "gold")
            b.put(x + 62, y + 45, text, "head")
            return y + 74
        first_wide = round(wide * .57) if len(options) > 1 else wide
        start, end = b.mark(), self.first_option(b, x, y, first_wide, options[0], game["gold"], items, advice)
        # The two others stand on the right, one above the other, together as high as the first one.
        left, other_wide, need = x + first_wide + 14, wide - first_wide - 14, []
        for option in options[1:]:
            need.append(70 + max(18, b.height_of(option["reason"], "small", other_wide - 92)) + 14)
        high = max([end - y, sum(need) + 12 * (len(need) - 1)])
        b.card(x, y, first_wide, high, 12, "panel", mix("panel", "gold", .8), 1, under=start)
        spare, top = (high - sum(need) - 12 * (len(need) - 1)) / max(1, len(need)), y
        for number, (option, space) in enumerate(zip(options[1:], need), 2):
            self.other_option(b, left, top, other_wide, round(space + spare), number, option)
            top += round(space + spare) + 12
        return y + high

    def shopping(self, b, x, y, wide, game):
        """What your gold buys right now: two or three ways to spend it, the one that fits your lane best first."""
        items = self.app.info["items"]
        me = game["me"]
        found = shopping.baskets(game, items, self.app.backs_of(me["key"], me["role"]) if me else None)
        if not found:
            return y
        start, some, top = b.mark(), found["options"], y
        end = b.put(x + 24, y + 31, "Your first back" if found["first"] else "If you go back now", "head", "gold")
        b.put(end + 14, y + 31, f"What {game['gold']:,} gold can buy", "small", "quiet")
        if found["next"]:
            item, need = found["next"]
            b.put(x + wide - 24, y + 31, f"{need:,} gold more: {items[str(item)]['name']} at once", "small", "gold", "e")
        y += 48
        if not some:
            y = b.write(x + 24, y, f"Your gold does not buy a part of {found['item']} yet.", "body", "quiet", wide - 48) + 16
            b.card(x, top, wide, y - top, 12, "panel", under=start)
            return y + 14
        space, ends = (wide - 48) / 3, []
        for n, option in enumerate(some):
            left, room = x + 24 + space * n, space - 20
            if n:
                b.line(left - 12, y + 4, left - 12, y + 112)
            b.put(left, y + 14, option["title"], "strong", "gold" if not n and len(some) > 1 else "text", width=room - 80)
            b.put(left + room, y + 14, f"{option['cost']:,} gold", "label", "gold", "e")
            counted = {item: option["buy"].count(item) for item in dict.fromkeys(option["buy"])}
            for m, (item, many) in enumerate(list(counted.items())[:6]):
                place = left + 46 * m
                b.picture(place, y + 26, "item", item, 40, tip=f"{items[str(item)]['name']}, {items[str(item)]['gold']:,} gold")
                if many > 1:
                    b.card(place + 24, y + 50, 20, 18, 6, "back")
                    b.put(place + 34, y + 63, f"{many}x", "tiny strong", "text", "center")
            left_text = f"{found['item']} is finished." if not option["left"] else f"{option['left']:,} gold left for {found['item']}."
            a = b.write(left, y + 76, f"{left_text} You keep {option['rest']:,}.", "small", "text", room)
            ends.append(b.write(left, a + 3, option["why"], "small", "quiet", room))
        end = max(ends) + 16
        if found["players"] is not None and not found["players"]:
            b.put(x + 24, end + 8, f"There is no real first back of {me['champion']} with your gold yet, so these are our own rules.", "small", "dim")
            end += 22
        if found["tip"]:
            b.put(x + 24, end + 8, f"{found['tip'][1]:,} gold more, and you could buy {found['tip'][0]}, which fits this lane.", "small", "gold")
            end += 22
        b.card(x, top, wide, end - top, 12, "panel", under=start)
        return end + 14

    def after(self, b, x, y, wide, advice):
        """What comes after the first item. In champ select you saw the same."""
        items, some = self.app.info["items"], advice["after"]
        if not some or not advice["options"] or self.app.chosen:
            return y
        b.card(x, y, wide, 52, 12, "panel")
        place = b.put(x + 24, y + 31, f"After {advice['options'][0]['name']}", "strong", "quiet") + 16
        for n, item in enumerate(some):
            if n:
                place = b.put(place, y + 31, "or", "small", "quiet") + 12
            info = items[str(item)]
            b.picture(place, y + 9, "item", item, 34, tip=f"{info['name']}, {info['gold']:,} gold")
            place = b.put(place + 44, y + 31, info["name"], "strong") + 14
        text = "The plan from champ select. It changes with how your lane goes." if advice["from_select"] else "It changes with how your lane goes."
        if place + FONTS["small"].measure(text) < x + wide - 24:
            b.put(x + wide - 24, y + 31, text, "small", "dim", "e")
        return y + 66

    def first_option(self, b, x, y, wide, option, gold, items, advice):
        """The big card. The ring shows how much of the item is paid, and how much your gold would pay."""
        cost, left = option["cost"], option["left"]
        paid, more = (cost - left) / cost, min(gold, left) / cost
        b.ring(x + 74, y + 76, 100, [(paid, "gold"), (more, mix("gold", "panel", .55))], thick=6)
        b.picture(x + 39, y + 41, "item", option["id"], 70, 35)
        b.area(x + 24, y + 26, x + 124, y + 126, tip=(
            f"Gold ring: {cost - left:,} of {cost:,} gold is paid with parts you own. "
            f"Darker part: your {gold:,} gold would pay {min(gold, left):,} more."))
        text, room = x + 146, wide - 146 - 24
        b.put(text, y + 52, option["name"], "page", width=room)
        end = b.put(text, y + 80, f"{cost:,} gold", "strong", "gold")
        if left != cost:
            end = b.put(end, y + 80, f", {left:,} left to pay", "strong")
        if option["ready"]:
            b.put(end + 16, y + 80, "You can buy it now", "strong", "win")
        if advice["source"]:
            source = f"{advice['source'][0].upper()}{advice['source'][1:]}"
            if end + 40 + FONTS["small"].measure(source) < x + wide - 24:
                b.put(x + wide - 24, y + 80, source, "small", "quiet", "e")
        end = b.write(text, y + 94, option["reason"], "body", "text", room)

        y = max(end + 14, y + 146)
        parts, together = parts_of(option, items)
        place = x + 26
        for part, needed in parts:
            info = items[str(part)]
            now = part == option["part_id"]
            if now:
                b.card(place - 3, y - 3, 46, 46, 9, None, "gold", 2)
            b.picture(place, y, "item", part, 40, tip=f"{info['name']}: " + (
                "you own it" if not needed else f"{needed:,} gold" + (" left to pay" if needed < info["gold"] else "")
                + (". You can buy it now" if now else "")))
            if needed:
                b.put(place + 20, y + 58, f"{needed:,}", "small", "gold", "center")
            else:
                b.card(place + 27, y + 26, 18, 18, 9, "win", "panel", 2)
                b.icon(place + 28, y + 27, "check", "back", 16)
                b.put(place + 20, y + 58, "owned", "small", "win", "center")
            place += 62
        line, small = y + 25, option["part_id"] not in [p for p, _ in parts]
        if option["part"] and not option["ready"]:
            if small:  # A part of a part.
                b.picture(place - 4, y + 21, "item", option["part_id"], 22, tip=items[str(option["part_id"])]["name"])
            b.put(place - 6 + (28 if small else 0), y + 38, f"You can buy {option['part']} now", "strong", "win", width=x + wide - place - 40)
            line = y + 15
        if together > 0:
            b.put(place - 6, line, f"+ {together:,} gold to finish", "small", "quiet")
        right = b.button(x + wide - 14, y + 62, "Choose another item", lambda: self.choose(True), "quiet", anchor="e")
        if self.app.chosen:
            b.button(right - 2, y + 62, "Use the app's suggestion", lambda: self.app.choose_item(None), "quiet", anchor="e")
        end = y + 108
        if self.app.chosen and advice["chosen_blocked"]:
            name = items.get(str(self.app.chosen), {}).get("name", "your item")
            end = b.write(x + 26, end, f"You cannot build {name} together with an item you own.", "small", "loss", wide - 52) + 14
        return end

    def other_option(self, b, x, y, wide, high, number, option):
        b.button_card(x, y, wide, high, f"Build option {number}", lambda: self.app.choose_item(option["id"]), 12, "panel", "panel",
                      lit_border="gold")
        b.picture(x + 18, y + 20, "item", option["id"], 50)
        text, action = x + 82, "Build this first"
        room = wide - 82 - 18
        side = FONTS["small"].measure(action)
        b.put(text, y + 36, option["name"], "name", width=room - side - 12)
        b.put(x + wide - 18, y + 35, action, "small", "title", "e")
        end = b.put(text, y + 57, f"{option['cost']:,} gold", "label", "gold")
        if option["left"] != option["cost"]:
            end = b.put(end, y + 57, f", {option['left']:,} left to pay", "label")
        if option["ready"]:
            b.put(end + 12, y + 57, "you can buy it now", "label", "win")
        b.write(text, y + 66, option["reason"], "small", "quiet", room)

    # ----- Choosing another item -----

    def choose(self, on):
        self.choosing = bool(on)
        self.board.go_to(0)
        self.field.set("")
        self.board.redraw()

    def typed(self):
        self.board.go_to(0)
        self.board.redraw()

    def open_folder(self, folder):
        self.folder = folder
        self.board.redraw()

    def items_to_choose(self, game):
        """(usual items of this champion, items in the open folder or found by typing), as numbers."""
        app, items, me = self.app, self.app.info["items"], game["me"]
        usual, everything = item_logic.choices_for(me["key"], items, game["map"], me["role"])
        if self.folder_of != me["key"]:  # The folder of your champion is open first, like in the game.
            self.folder_of = me["key"]
            self.folder = shop.own_folder(usual, items, app.champions.get(me["key"].lower(), {}).get("tags", []))
        text = self.field.get().lower()
        if text:  # Typing looks through all folders.
            return usual, [i for i in everything if text in items[str(i)]["name"].lower()]
        return usual, [i for i in everything if self.folder == ALL or self.folder in shop.folders_of(i, items[str(i)])]

    def take_first(self):
        game = self.app.game
        if game and game["me"] and self.field.get():
            found = [i for i in self.items_to_choose(game)[1] if i not in game["me"]["ids"]]
            if found:
                self.take(found[0])

    def take(self, item):
        self.app.choose_item(item)
        self.choose(None)

    def paint_items(self, b, x, wide, game):
        """The item shop: the usual items of your champion, and under them the same folders as in the game."""
        usual, some = self.items_to_choose(game)
        b.button(x, 26, "Back", lambda: self.choose(None), "plain", "back")
        b.put(x + 106, 52, "What do you want to build now?", "page")
        if not self.over_game:
            self.field.place(x, 82, 260, icon="search")
        if self.app.chosen:
            left = x + wide if self.over_game else x + 276
            b.button(left, 26 if self.over_game else 82, "Use the app's suggestion", lambda: self.take(None), "plain",
                     anchor="e" if self.over_game else "w")
        y = 86 if self.over_game else 142
        if self.field.get():
            b.put(x, y + 14, f"{len(some)} item{'' if len(some) == 1 else 's'} found" if some else "No item fits. Try another name.", "head")
            return self.shelf(b, x, y + 28, wide, some, game) + MARGIN
        if usual:
            b.put(x, y + 14, f"Usual for {game['me']['champion']}", "head")
            y = self.shelf(b, x, y + 28, wide, usual, game) + 16
        b.chips(x, y, [(ALL, ALL), *((name, name, name.lower()) for name in shop.FOLDERS)], self.folder, self.open_folder, high=38)
        return self.shelf(b, x, y + 52, wide, some, game) + MARGIN

    def shelf(self, b, x, y, wide, some, game):
        """Items next to each other with name and price. The price is what is left to pay, like in the game."""
        items, own, cell, high = self.app.info["items"], game["me"]["ids"], 104, 124
        across = max(1, int(wide // cell))
        step = wide / across
        for number, item in enumerate(some):
            left, top, info = x + step * (number % across), y + high * (number // across), items[str(item)]
            have, on, middle = item in own, item == self.app.chosen, left + step / 2 - 1
            cost, _ = item_logic.cost_left(item, own, items)
            tip = "You own it." if have else f"{info['gold']:,} gold" + (
                f", {cost:,} left to pay with the parts you own" if cost < info["gold"] else "") + (
                ". You can buy it now." if cost <= game["gold"] else ".")
            b.button_card(left + 2, top, step - 6, high - 6, info["name"], None if have else lambda i=item: self.take(i), 10,
                          "raised" if on else "back", "gold" if on else None, lit="back" if have else None, tip=tip)
            b.picture(middle - 24, top + 9, "item", item, 48, dark=have)
            if have:
                b.card(middle + 10, top + 41, 20, 20, 10, "win", "back", 2)
                b.icon(middle + 12, top + 43, "check", "back", 16)
            b.write(middle, top + 61, info["name"], "tiny", "quiet" if have else "gold" if on else "text", step - 14, "n", "center")
            b.put(middle, top + 109, "owned" if have else f"{cost:,}", "label", "win" if have or cost <= game["gold"] else "gold", "center")
        return y + high * -(-len(some) // across)

    # ----- Your lane -----

    def lane(self, b, x, y, wide, game, lane):
        side = (lane["level"] > 0) - (lane["level"] < 0)
        high = 86
        b.card(x, y, wide, high, 14, "panel")
        b.champion(x + 20, y + 20, game["me"]["key"], 46)
        b.champion(x + 58, y + 20, lane["key"], 46)
        text, told = x + 122, lane["told"]
        b.put(text, y + 41, f"{LANES[lane['level']]} {lane['rival']}", "head", {-1: "loss", 0: "text", 1: "win"}[side])
        b.put(text, y + 62, f"In champ select you chose {told}." if told else CHANGES[side], "small", "gold" if told else "quiet")
        space = min(170, (wide - 122 - 300) / 4)
        left = x + wide - space * 4
        for name, mine, theirs in lane["facts"]:
            number = isinstance(mine, int)
            better = "text" if not number or mine == theirs else "win" if mine > theirs else "loss"
            b.put(left, y + 34, FACTS[name], "small", "quiet")
            end = b.put(left, y + 58, f"{mine:,}" if number else mine, "strong", better)
            b.put(end + 7, y + 58, f"vs {theirs:,}" if number else f"vs {theirs}", "small", "quiet")
            if name == "item gold" and lane["unspent"]:
                b.put(left, y + 74, f"+ {lane['unspent']:,} unspent", "tiny", "gold")
            left += space
        b.area(x, y, x + wide, y + high, tip=f"You against {lane['rival']}: {lane_facts(lane)}.")
        if len(game["enemies"]) > 1:
            b.put(x + 81, y + 80, "Change", "tiny", "gold" if told else "title", "center")
            b.area(x + 58, y + 16, x + 106, y + 85, "Change opponent", lambda: self.change_rival(True), tip=(
                f"The game says that {lane['rival']} has your role, not {told}. " if told else "")
                + "Click if you play against someone else.")
        return y + high

    def ask_rival(self, b, x, y, wide, game, lane):
        """All enemies to click, when the app compares you with the wrong one or does not know your opponent."""
        b.card(x, y, wide, 92, 14, "panel", "loss")
        b.put(x + 24, y + 42, "Who do you play against?", "head")
        b.put(x + 24, y + 64, "Click your opponent. The app then compares you with that one.", "small", "quiet")
        step, enemies = 78, game["enemies"][:5]
        left = x + wide - 24 - step * len(enemies)
        if lane:
            b.button(left - 12, y + 28, "Cancel", lambda: self.change_rival(False), "quiet", anchor="e")
        for n, p in enumerate(enemies):
            place, now = left + step * n + 16, bool(lane and lane["key"] == p["key"])
            frame = b.card(place - 3, y + 9, 52, 52, 26, None, "loss" if now else "panel", 2)
            b.champion(place, y + 12, p["key"], 46)
            b.put(place + 23, y + 79, p["champion"], "tiny", "text", "center", step - 4)
            b.area(place - 14, y + 6, place + 60, y + 86, f"Against {p['champion']}", lambda k=p["key"].lower(): self.take_rival(k), images=[
                (frame, b.shapes.card(52, 52, 26, None, "loss" if now else "panel", 2), b.shapes.card(52, 52, 26, None, "text", 2))])
        return y + 92

    # ----- What else matters -----

    def notes(self, b, x, y, wide, game, advice):
        """Short facts with a picture each, next to each other."""
        notes, me, boots, strong = [], game["me"], advice["boots"], advice["strongest"]
        if boots:
            notes.append((("item", boots["id"]), f"Boots: {boots['name']}", f"{boots['left']:,} gold. "
                          f"{boots['reason'][0].upper()}{boots['reason'][1:]}."))
        notes.append((("champion", strong["key"]), "Strongest enemy", f"{strong['champion']}, strength {strong['power']}. "
                      f"The enemy damage is {advice['damage']}."))
        killers = sorted((n, key) for key, n in (game.get("killed_by") or {}).items() if n >= 2)
        if killers and killers[-1][1] in self.app.champions:
            n, key = killers[-1]
            notes.append((("champion", key), "Who kills you", f"{self.app.champions[key]['name']} killed you {n} times. The items count this enemy more now."))
        healing = advice["healing"]
        notes.append((("item", item_logic.ANTI_HEAL.get(me.get("style"), item_logic.ORB)), "Anti-heal", f"{healing[0].upper()}{healing[1:]}."))
        if advice["health"]:
            notes.append((("item", 3089 if "Rabadon" in advice["health"] else 1011), "High health", f"{advice['health']}."))
        dragons = [f"{title}: {', '.join(side[0]['dragons'])}" for title, side in
                   (("Yours", game["my_team"]), ("Enemies", game["enemies"])) if side and side[0]["dragons"]]
        if dragons:
            notes.append(("place", "Dragons", ". ".join(dragons) + "."))
        real = game["real_stats"]
        # Only shown when our count and the game do not agree, so mistakes are easy to see.
        if me and real.get("armor") and max(abs(me["armor"] - real["armor"]), abs(me["mr"] - real.get("magicResist", 0))) > 1:
            notes.append(("settings", "Check on you", f"Armor {me['armor']:.0f} counted, {real['armor']:.0f} in game. Magic resist "
                          f"{me['mr']:.0f} counted, {real.get('magicResist', 0):.0f} in game."))
        across, tall = min(4, len(notes)) if len(notes) > 2 else 3, 0
        space = wide / across
        for number, (picture, title, text) in enumerate(notes):
            if number and number % across == 0:
                y, tall = y + tall + 16, 0
            left = x + space * (number % across)
            if isinstance(picture, tuple):
                b.picture(left + 2, y + 2, *picture, 36)
            else:
                b.card(left + 2, y + 2, 36, 36, 9, "panel")
                b.icon(left + 9, y + 9, picture, "title")
            b.put(left + 50, y + 15, title, "strong", width=space - 66)
            tall = max(tall, b.write(left + 50, y + 21, text, "small", "quiet", space - 72) - y)
        return y + tall

    # ----- Who the enemies are -----

    def enemies(self, b, x, y, wide, game):
        """The rank of every enemy, how the last games went, and what each one is good and bad at."""
        found, order = self.app.scout.found, {role: n for n, role in enumerate(ROLES)}
        end = b.put(x, y + 14, "Your enemies", "head", "loss")
        b.put(end + 14, y + 13, "From their last games. The app does not save anything about them.", "small", "dim")
        y += 28
        gap, start, ends = 10, b.mark(), []
        space, some = (wide - 4 * gap) / 5, sorted(game["enemies"], key=lambda p: order.get(p["role"], 9))
        for n, p in enumerate(some):
            left, info, room = x + (space + gap) * n + 14, found.get(p["key"].lower()), space - 28
            b.champion(left, y + 14, p["key"], 34)
            b.put(left + 44, y + 28, p["champion"], "strong", width=room - 46)
            if not info or info.get("unknown") or info.get("hidden"):
                b.put(left + 44, y + 46, p["role"] if p["role"] != "-" else "", "small", "quiet")
                text = "Looking..." if not info else "Hides the name, so the app does not look." if info.get("hidden") else "Not found."
                ends.append(b.write(left, y + 60, text, "small", "dim", room) + 12)
                continue
            rank = info["rank"] or "No rank yet"
            if info["rank"]:
                b.picture(left + room - 34, y + 34, "rank", rank.split()[0], 40)
            b.put(left + 44, y + 46, rank, "small", "gold" if info["rank"] else "quiet", width=room - 46)
            played = info["wins"] + info["losses"]
            text = f"{info['wins'] / played:.0%} of {played} won" if info["losses"] and played else f"{info['won']} of the last {info['games']} won" if info["games"] else "No games seen"
            top = b.write(left, y + 62, text, "small", "text", room - 40) + 2
            if info["level"]:
                top = b.write(left, top, f"Level {info['level']}", "small", "quiet", room - 40) + 4
            if info["tag"]:
                tag, why = info["tag"]
                long = FONTS["label"].measure(tag) + 16
                b.card(left, top + 2, long, 22, 6, "loss_back" if tag != "Losing streak" else "win_back")
                b.put(left + 8, top + 17, tag, "label", "loss" if tag != "Losing streak" else "win")
                b.area(left, top, left + long, top + 26, tip=why)
                top += 30
            for sign, color, lines in (("+", "loss", info["good"]), ("\u2212", "win", info["bad"])):
                for line in lines:
                    b.put(left, top + 13, sign, "strong", color)
                    top = b.write(left + 14, top, line[0].upper() + line[1:], "small", "text", room - 14) + 3
            ends.append(top + 12)
        for n in range(len(some)):
            b.card(x + (space + gap) * n, y, space, max(ends) - y, 12, "panel", under=start)
        return max(ends)

    # ----- Both teams -----

    def teams(self, b, x, y, wide, game):
        """Both teams face each other. The bars in the middle show how strong everyone is."""
        middle, bar = x + wide / 2, 104 if wide > 1000 else 84
        gap = 40  # From the middle to the bars.
        b.put(x, y + 14, "Your team", "head", "title")
        b.put(x + wide, y + 14, "Enemies", "head", "loss", "e")
        b.put(middle, y + 13, "Strength", "strong", "text", "center")
        b.area(middle - 60, y - 4, middle + 60, y + 24, tip="100 is the average player in this match. It counts items, level, kills, "
               "deaths, assists and CS.")
        y += 28
        sides = game["my_team"], game["enemies"]
        most = max([p["power"] for side in sides for p in side if isinstance(p["power"], (int, float))] + [100])
        rows = []
        for role in ROLES:
            rows.append([next((p for p in side if p["role"] == role), None) for side in sides])
        rest = [[p for p in side if p["role"] not in ROLES] for side in sides]
        rows += [[side[n] if n < len(side) else None for side in rest] for n in range(max(map(len, rest)))]
        rows = [r for r in rows if any(r)]
        room = wide / 2 - gap - bar - 42 - 44  # For the name and the items of one player.
        size = max(18, min(28, int((room - 116) / 6) - 3))
        for number, (ally, enemy) in enumerate(rows):
            top = y + 52 * number
            if any(p and p["me"] for p in (ally, enemy)):
                b.card(x - 10, top + 2, wide + 20, 48, 12, "panel")
            elif number and not any(p and p["me"] for p in rows[number - 1]):
                b.line(x, top, x + wide, top, mix("back", "line", .6))
            role = (ally or enemy)["role"]
            if role != "-":
                b.put(middle, top + 31, role, "label", "quiet", "center")
            for p, out in ((ally, -1), (enemy, 1)):
                if p:
                    self.player(b, middle, top, out, p, gap, bar, most, size, x if out < 0 else x + wide)
        return y + 52 * len(rows)

    def player(self, b, middle, top, out, p, gap, bar, most, size, end):
        """One player. out is -1 on the left side and 1 on the right side. Everything goes from the middle to the outside."""
        side, items = "w" if out > 0 else "e", self.app.info["items"]
        color = "gold" if p["me"] else "title" if out < 0 else "loss"
        place = middle + out * gap
        power = p["power"]
        known = isinstance(power, (int, float))
        b.bar(place if out > 0 else place - bar, top + 21, bar, 10, power / most if known else 0, color, "raised", out < 0)
        b.put(place + out * (bar + 9), top + 31, power, "strong", "text" if not p["me"] else "gold", side)
        place += out * (bar + 48)
        b.champion(place if out > 0 else place - 38, top + 7, p["key"], 38, p["level"], tip=(
            f"{p['champion']}, level {p['level']}. Main rune: {p['keystone']}. Item value: "
            + ("not known" if p["value"] is None else f"{p['value']:,} gold")))
        place += out * 50
        b.put(place, top + 23, p["champion"], "strong", "gold" if p["me"] else "text", side, 108)
        b.put(place, top + 41, f"{p['kda']}   {p['cs']} CS", "small", "quiet", side)
        # Items from the outside to the middle. Wards that cost nothing are left out.
        shown = [i for i in dict.fromkeys(p["ids"]) if items.get(str(i), {"gold": 1})["gold"]][:7]
        left = end - len(shown) * (size + 3) + 3 if out > 0 else end
        for item in shown:
            name, count = items.get(str(item), {}).get("name", "Unknown item"), p["ids"].count(item)
            b.picture(left, top + 26 - size / 2, "item", item, size, tip=f"{name} x{count}" if count > 1 else name)
            left += size + 3
