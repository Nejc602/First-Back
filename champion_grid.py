"""All champions as pictures, like in champ select. You can type a name to search."""

import builds
from champ_select import ROLE_OF, ROLES
from look import FONTS
from parts import Field

PICTURE, CELL, ROW = 60, 84, 92


def plays(key, role):
    """True when this champion is usually played in this role."""
    return role in builds.roles_of(key) or builds.MAIN_ROLE.get(key, ROLE_OF.get(key, "Top")) == role


class ChampionGrid:
    """Draws the pictures and calls click(key)."""

    def __init__(self, board, app, click):
        self.board, self.app, self.click, self.role = board, app, click, None
        self.out = ()  # Champions that cannot be chosen now, for example banned ones.
        self.field = Field(board, "Search a champion", changed=self.typed, enter=self.take_first)

    def typed(self):
        self.board.go_to(0)
        self.board.redraw()

    def found(self):
        """Everyone who fits what was typed. Names that begin with it come first."""
        def plain(text):
            return "".join(c for c in text.lower() if c.isalnum())
        text = plain(self.field.get())
        names = {k: plain(c["name"]) for k, c in self.app.champions.items()}
        return sorted((k for k, name in names.items() if k not in self.out and (text in k or text in name)),
                      key=lambda k: (not names[k].startswith(text), names[k]))

    def shown(self):
        """Everyone found in the chosen role. Without anyone there, what you typed is searched in all roles."""
        found = self.found()
        return [k for k in found if not self.role or plays(k, self.role)] or (found if self.field.get() else [])

    def take_first(self):
        found = self.shown()
        if self.field.get() and found:
            self.field.set("")
            self.click(found[0])

    def choose_role(self, role):
        self.role = role
        self.board.redraw()

    def paint_all(self, b, x, y, wide):
        """The search field, the roles and all champions. Returns where it ends."""
        self.field.place(x, y, 250, icon="search")
        b.chips(x + 264, y + 1, [("All", None), *((r, r) for r in ROLES)], self.role, self.choose_role)
        found = self.shown()
        if not found:
            return b.write(x, y + 64, "No champion fits. Try another name or role.", "body", "quiet")
        return self.paint(b, x, y + 58, wide, found)

    def paint(self, b, x, y, wide, keys, chosen=(), tip=None):
        """Only the pictures. Returns where they end."""
        across = max(1, int(wide // CELL))
        step = wide / across  # Use the whole width.
        small = FONTS["tiny"]
        for number, key in enumerate(keys):
            left = x + step * (number % across)
            top = y + ROW * (number // across)
            on = key in chosen
            frame = b.image(left + step / 2 - PICTURE / 2 - 4, top, b.shapes.card(PICTURE + 8, PICTURE + 8, 14, None, "gold" if on else "back", 2))
            b.picture(left + step / 2 - PICTURE / 2, top + 4, "champion", key, PICTURE, 11)
            if on:
                b.card(left + step / 2 + PICTURE / 2 - 14, top + PICTURE - 12, 20, 20, 10, "gold", "back", 2)
                b.icon(left + step / 2 + PICTURE / 2 - 12, top + PICTURE - 10, "check", "back", 16)
            name = self.app.champions[key]["name"]
            while small.measure(name) > step - 4 and len(name) > 3:
                name = name[:-2].rstrip() + "\u2026"
            b.write(left + step / 2, top + PICTURE + 10, name, "tiny", "gold" if on else "quiet", anchor="n")
            b.area(left, top, left + step, top + ROW - 6, self.app.champions[key]["name"], lambda k=key: self.click(k), tip=tip, images=[
                (frame, b.shapes.card(PICTURE + 8, PICTURE + 8, 14, None, "gold" if on else "back", 2),
                 b.shapes.card(PICTURE + 8, PICTURE + 8, 14, None, "text", 2))])
        return y + ROW * ((len(keys) - 1) // across + 1)
