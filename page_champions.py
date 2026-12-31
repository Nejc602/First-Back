"""My champions: which champions you play in each role. Also a few settings, what is new, and what this app is."""

import threading

import desktop
import updates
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
        self.app, self.note, self.update_note, self.report_note = app, "", "", ""
        self.news_at = 0
        most = max(ROLES, key=lambda r: len(app.settings["mains"][r]))
        played = [g["role"] for g in app.games if g["role"]]  # Without a choice the role you really play.
        self.role = most if app.settings["mains"][most] else max(sorted(set(played)), key=played.count, default=ROLES[0])
        self.board = Board(app.stage, app, self.paint)
        self.grid = ChampionGrid(self.board, app, self.click)

    def refresh(self):
        self.board.show((self.role, repr(self.app.settings["mains"]), self.note, self.update_note, self.report_note,
                         self.app.league_folder, len(self.app.champions), self.app.settings["scout"]))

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

    def flip_scout(self):
        self.app.settings["scout"] = not self.app.settings["scout"]
        self.app.save_settings()
        if not self.app.settings["scout"]:
            self.app.scout.forget()
        self.refresh()

    def put_on_desktop(self):
        self.note = "One moment..."
        self.refresh()
        self.app.root.update_idletasks()
        self.note = desktop.put_on_desktop()
        self.refresh()

    def look_for_update(self):
        def look():
            self.update_note = self.app.updates.look()  # The window draws the page again by itself.
        self.update_note = "Asking GitHub..."
        self.refresh()
        threading.Thread(target=look, daemon=True).start()

    def copy_report(self):
        self.app.root.clipboard_clear()
        self.app.root.clipboard_append(self.app.problem_report())
        self.report_note = "Copied. Now paste it into a message to the person who gave you the app."
        self.refresh()

    def show_news(self):
        self.board.go_to(self.news_at - 20)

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
        y += 46
        end = b.button(x, y, "Look for an update", self.look_for_update, "plain", "update")
        b.put(end + 14, y + 23, self.update_note or f"You have version {updates.VERSION}. The app looks for a new one by itself.", "small",
              "quiet", width=wide - end)
        y += 46
        end = b.button(x, y, "Copy a problem report", self.copy_report, "plain", "copy")
        b.put(end + 14, y + 23, self.report_note or "Something does not work? This tells what went wrong, without names and without your key.",
              "small", "quiet", width=wide - end)
        y += 46
        on = self.app.settings["scout"]
        b.switch(x + 4, y + 9, "Look up my enemies when a match begins", on, self.flip_scout)
        b.put(x + 330, y + 22, "Their rank and last games, from the open League client. Nothing is saved, and who hides the name is left out.", "small", "quiet",
              width=wide - 330)
        y += 46
        end = b.button(x, y, "See the fireworks", self.app.example_fireworks, "plain", "party")
        b.put(end + 14, y + 23, "They come by themselves when you reach a new division or a new rank.", "small", "quiet",
              width=wide - end)
        y += 46
        end = b.button(x, y, "See demoted", self.app.example_demoted, "plain", "climb")
        b.put(end + 14, y + 23, "It comes by itself when you drop a division, without fireworks.", "small", "quiet", width=wide - end)
        y += 46
        end = b.button(x, y, "See the break message", self.app.example_break, "plain", "time")
        b.put(end + 14, y + 23, "It comes by itself after 3 losses in a row, and only when you are not in a game.", "small", "quiet", width=wide - end)
        y += 74
        self.news_at = y - 20
        b.put(x, y, f"New in version {updates.VERSION}", "head")
        y += 14
        for text in updates.NEWS:
            b.icon(x, y + 2, "check", "win", 16)
            y = b.write(x + 26, y, text, "body", "text", min(wide, 820) - 26) + 8
        y += 36
        b.put(x, y, "About", "head")
        return b.write(x, y + 10, ABOUT, "small", "quiet", min(wide, 820)) + MARGIN
