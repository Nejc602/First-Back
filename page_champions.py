"""My champions: which champions you play in each role. Also a few settings and what this app is."""

import desktop
from champ_select import ROLES
from champion_grid import ChampionGrid, plays
from parts import MARGIN, Board

ABOUT = ("First Back isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone "
         "officially involved in producing or managing Riot Games properties. Riot Games, and all associated properties are "
         "trademarks or registered trademarks of Riot Games, Inc. The pictures of champions, items, runes and ranks come from "
         "Riot's Data Dragon and belong to Riot Games.")


class ChampionsPage:
    title, icon = "My champions", "champions"

    def __init__(self, app):
        self.app, self.note = app, ""
        most = max(ROLES, key=lambda r: len(app.settings["mains"][r]))
        self.role = most if app.settings["mains"][most] else "Mid"
        self.board = Board(app.stage, app, self.paint)
        self.grid = ChampionGrid(self.board, app, self.click)

    def refresh(self):
        self.board.show((self.role, repr(self.app.settings["mains"]), self.note, self.app.league_folder, len(self.app.champions)))

    def escape(self):
        self.grid.field.set("")
        self.board.redraw()

    def choose_role(self, role):
        self.role = role
        self.refresh()

    def click(self, key):
        """Add this champion to the role, or take it out again. Saved right away."""
        mine = self.app.settings["mains"][self.role]
        if key in mine:
            mine.remove(key)
        else:
            mine.append(key)
        problem = self.app.save_settings()
        if problem:
            self.note = problem
        self.refresh()

    def put_on_desktop(self):
        self.note = "One moment..."
        self.refresh()
        self.app.root.update_idletasks()
        self.note = desktop.put_on_desktop()
        self.refresh()

    def paint(self, b):
        app = self.app
        missing = app.missing(b)
        if missing:
            return missing
        (x, wide), mains = b.column(), app.settings["mains"]
        mine = [k for k in mains[self.role] if k in app.champions]
        b.put(x, 62, "My champions", "hero")
        y = b.write(x, 74, "Click the champions you play. The app suggests them in champ select. You can leave a role empty.", "body",
                    "quiet", wide) + 14
        b.chips(x, y, [(f"{r}  {len(mains[r])}" if mains[r] else r, r) for r in ROLES], self.role, self.choose_role)
        self.grid.field.place(x + wide - 250, y - 1, 250, icon="search")
        y += 58
        b.put(x, y + 14, f"You play {self.role} with", "head", "gold")
        y += 26
        if mine:
            y = self.grid.paint(b, x, y, wide, mine, mine, "Click to remove") + 16
        else:
            y = b.write(x, y, "Nobody yet. Click a champion below.", "body", "quiet", wide) + 24
        found = [k for k in self.grid.found() if k not in mine]
        usual = [k for k in found if plays(k, self.role)]
        for title, keys in ((f"Usual in {self.role}", usual), ("Everyone else", [k for k in found if k not in usual])):
            if keys:
                b.put(x, y + 14, title, "head")
                y = self.grid.paint(b, x, y + 26, wide, keys, tip=f"Click to add to {self.role}") + 16
        if not found:
            y = b.write(x, y, "No champion fits. Try another name.", "body", "quiet") + 24
        return self.settings(b, x, y + 14, wide)

    def settings(self, b, x, y, wide):
        b.line(x, y, x + wide, y)
        b.put(x, y + 36, "Settings", "head")
        y += 52
        end = b.button(x, y, "Put an icon on my desktop", self.put_on_desktop, "plain", "desktop")
        b.put(end + 14, y + 23, self.note or "Starts the app with a double-click.", "small", "quiet", width=wide - end)
        y += 46
        end = b.button(x, y, "Choose the League folder", self.app.choose_folder, "plain", "folder")
        b.put(end + 14, y + 23, self.app.league_folder or "Found automatically. Only needed when the app does not see League.", "small",
              "quiet", width=wide - end)
        y += 66
        b.put(x, y, "About", "head")
        return b.write(x, y + 10, ABOUT, "small", "quiet", min(wide, 820)) + MARGIN
