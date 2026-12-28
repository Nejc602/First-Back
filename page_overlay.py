"""Overlay: the settings of the window on top of the game. The overlay itself is in overlay.py."""

import overlay
from look import FONTS
from parts import MARGIN, Board

FACTS = (
    "League has to run in Borderless or Windowed. You find it in the game under Settings, Video, Window Mode.",
    "The overlay goes away when you leave the game window, and it comes back with the game.",
    "The key is only taken while the game is in front. Everywhere else it does what it always does.",
    "The game keeps the keyboard: you can walk and cast while the overlay is open. Clicks on the overlay do not reach the game.",
    "Drag the bar at the top to move it, and the corner at the bottom right to change its size.",
    "It is a normal window above the game. It never reads the game's memory and never presses a key for you.",
)


class OverlayPage:
    title, icon = "Overlay", "overlay"

    def __init__(self, app):
        self.app, self.waiting, self.note = app, False, ("", "quiet")
        self.board = Board(app.stage, app, self.paint)
        self.board.canvas.bind("<KeyPress>", self.pressed)
        self.board.canvas.bind("<FocusOut>", lambda e: self.wait_for_key(False))

    def refresh(self):
        over = self.app.overlay
        self.board.show((repr(self.app.settings["overlay"]), self.waiting, self.note, over.state(), over.example))

    def escape(self):
        self.wait_for_key(False)

    # ----- What you change -----

    def change(self, name, value):
        self.app.settings["overlay"][name] = value
        problem = self.app.save_settings()
        self.note = (problem, "loss") if problem else ("", "quiet")
        self.app.refresh()

    def flip(self, name):
        self.change(name, not self.app.settings["overlay"][name])

    def wait_for_key(self, on):
        if on != self.waiting:
            self.waiting, self.note = on, ("", "quiet")
            if on:
                self.board.canvas.focus_set()
            self.refresh()

    def pressed(self, event):
        """The next key you press is the new one."""
        if not self.waiting:
            return None
        if event.keysym == "Escape":
            self.wait_for_key(False)
            return "break"
        key, problem = overlay.pressed_key(event)
        if problem:
            self.note = problem, "loss"
            self.refresh()
        elif key:
            self.take(key)
        return "break"  # Ctrl+1 does not open another page now.

    def take(self, key):
        over = self.app.overlay
        if over.screen and key != over.keys.has and not over.screen.is_free(key):
            self.note = f"Another program uses {overlay.spoken(key)} already. Press another key.", "loss"
            return self.refresh()
        self.waiting = False
        if over.keys:
            over.keys.failed = None
        self.change("key", key)
        if key in overlay.LEAGUE_KEYS:
            self.note = f"League often uses {overlay.spoken(key)} too. While you play, only First Back gets it now.", "gold"
            self.refresh()

    # ----- The page -----

    def paint(self, b):
        app, over, now = self.app, self.app.overlay, self.app.settings["overlay"]
        x, wide = b.column()
        b.put(x, 62, "Overlay", "hero")
        y = b.write(x, 74, "Shows the page In match on top of the game, so you do not need a second screen. A key opens and closes it.",
                    "body", "quiet", wide) + 18
        text, color = over.state()
        tall = max(38, b.height_of(text, "strong", wide - 74))
        b.card(x, y, wide, tall + 32, 12, "panel")
        b.card(x + 24, y + (tall + 32) / 2 - 5, 10, 10, 5, color)
        b.write(x + 50, y + (tall + 32) / 2, text, "strong", "text", wide - 74, "w")
        y += tall + 32 + 18
        if over.screen:
            if over.example:
                b.button(x, y, "Close the example", over.end_example, "gold", "close")
            else:
                b.button(x, y, "Open it in my match" if self.app.phase == "match" else "Show me the overlay", over.start_example, "gold", "overlay")
            y += 36 + 26

        y = self.row(b, x, y, wide, "Overlay", "During a match, on top of the game.")
        self.toggle(b, x, y, wide, "on")
        y = self.key(b, x, y + 74, wide, now["key"])
        y = self.row(b, x, y, wide, "How solid it is", "Less than 100% lets you see the game behind it.")
        b.chips(x + wide, y + 20, [(f"{n}%", n) for n in overlay.CLEAR], now["clear"], lambda n: self.change("clear", n), "e")
        y = self.row(b, x, y + 74, wide, "Clicks go through to the game", "Then you can only look at the overlay, not click, scroll or move it.")
        self.toggle(b, x, y, wide, "through")
        y = self.row(b, x, y + 74, wide, "Tell me the key when a match begins", f"A small sign at the top of the game for {overlay.HINT_SECONDS} seconds.")
        self.toggle(b, x, y, wide, "hint")
        y = self.row(b, x, y + 74, wide, "Place and size", "Where you put it. It fits itself to every size of the game window."
                     if now["place"] else "In the middle, above your abilities. Drag the overlay to change it.")
        if now["place"]:
            b.button(x + wide, y + 19, "Put it back", lambda: self.change("place", None), "plain", "refresh", "e")
        y += 74
        b.line(x, y, x + wide, y)
        y += 40
        b.put(x, y, "Good to know", "head")
        y += 14
        for fact in FACTS:
            b.icon(x, y + 2, "check", "win", 16)
            y = b.write(x + 26, y, fact, "body", "text", min(wide, 900) - 26) + 8
        return y + MARGIN

    def row(self, b, x, y, wide, title, text):
        """One setting: a line, its name and what it does. What you click is put on the right."""
        b.line(x, y, x + wide, y)
        b.put(x, y + 32, title, "strong")
        b.put(x, y + 53, text, "small", "quiet", width=wide - 330)
        return y

    def toggle(self, b, x, y, wide, name):
        on = self.app.settings["overlay"][name]
        text = "On" if on else "Off"
        b.switch(x + wide - 42 - FONTS["small"].measure("Off"), y + 28, text, on, lambda: self.flip(name))

    def key(self, b, x, y, wide, key):
        text, color = self.note
        if self.waiting and not text:
            text = "Press the new key now, for example Ctrl and another letter. Esc keeps the old one."
        self.row(b, x, y, wide, "Key that opens and closes it", "")
        b.put(x, y + 53, text or "Works while the game is in front.", "small", color, width=wide - 380)
        if self.waiting:
            b.button(x + wide, y + 19, "Cancel", lambda: self.wait_for_key(False), "plain", anchor="e")
            b.put(x + wide - 100, y + 42, "Press a key...", "strong", "gold", "e")
            return y + 74
        left = b.button(x + wide, y + 19, "Change", lambda: self.wait_for_key(True), "plain", "key", "e")
        if key != overlay.KEY:
            left = b.button(left - 6, y + 19, f"Use {overlay.spoken(overlay.KEY)}", lambda: self.take(overlay.KEY), "quiet", anchor="e")
        left -= 16
        for n, part in enumerate(reversed(key.split("+"))):
            if n:
                left = b.put(left - 6, y + 42, "+", "small", "quiet", "e") - 6
            size = max(34, FONTS["strong"].measure(part) + 20)
            left -= size
            b.card(left, y + 20, size, 34, 7, "raised", "line")
            b.put(left + size / 2, y + 42, part, "strong", "text", "center")
        return y + 74
