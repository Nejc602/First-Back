"""The overlay: the page In match on top of the game. A key opens and closes it, Ctrl+X if you did not choose another one.

It is a normal window of this app that Windows keeps above the game. Nothing is put into the game, its memory is never read, and no
key or click is ever sent to it. The window never takes the keyboard away from the game, and it is only there while you look at the
game: when you go to another window, it goes away, and it comes back with the game. The key is also only taken during that time,
so Ctrl+X still cuts text everywhere else.

Games can keep Windows from telling others about a key. So during that time the app also looks by itself whether exactly your key is
down. It looks at no other key.
"""

import queue
import threading
import time
import tkinter as tk

import desktop
from look import COLORS, FONTS
from page_match import MatchPage
from parts import Board

TITLE = "First Back overlay"  # Not the title of the app: desktop.already_open() looks for that one.
GAME_CLASS, GAME_TITLE = "RiotWindowClass", "League of Legends (TM) Client"
KEY = "Ctrl+X"
CLEAR = (100, 90, 80, 70, 60)  # How solid the overlay can be, in percent.
BAR, GRIP = 40, 18
SMALLEST = 960, 360
HINT_SECONDS = 8
FAST, SLOW = 40, 250  # How often it looks at the key and the game, in milliseconds: in a match, and otherwise.
MODIFIERS = (("Ctrl", 2), ("Alt", 1), ("Shift", 4))  # With their numbers in Windows.
# F12 is missing, because Windows keeps it for itself.
ALONE = {**{f"F{n}": 0x6F + n for n in range(1, 12)}, "Insert": 0x2D, "Delete": 0x2E, "Home": 0x24, "End": 0x23, "Page Up": 0x21,
         "Page Down": 0x22, "Pause": 0x13, "Scroll Lock": 0x91, **{f"Num {n}": 0x60 + n for n in range(10)}, "Num *": 0x6A,
         "Num -": 0x6D, "Num .": 0x6E, "Num /": 0x6F}
KEYS = {**{c: ord(c) for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"}, "Space": 0x20, **ALONE}
WINDOWS_KEYS = {"Alt+F4", "Alt+Space", "Ctrl+Alt+Delete"}
LEAGUE_KEYS = {*(f"{m}+{k}" for m in ("Ctrl", "Alt", "Shift") for k in "QWER"), *(f"Ctrl+{n}" for n in range(1, 7)), "Ctrl+F", "Alt+D",
               "Alt+F", "F1", "F2", "F3", "F4", "F5"}


# ---------- What you chose ----------

def usual():
    """place: left, top, width and height as shares of the game window. None: the app chooses."""
    return {"on": True, "key": KEY, "clear": 100, "through": False, "hint": True, "place": None}


def read(saved):
    """The overlay's part of settings.json. Whatever is missing or makes no sense is as usual."""
    found = usual()
    if not isinstance(saved, dict):
        return found
    for name in ("on", "through", "hint"):
        if isinstance(saved.get(name), bool):
            found[name] = saved[name]
    if isinstance(saved.get("key"), str) and numbers(saved["key"]):
        found["key"] = saved["key"]
    if saved.get("clear") in CLEAR:
        found["clear"] = saved["clear"]
    place = saved.get("place")
    if isinstance(place, list) and len(place) == 4 and all(isinstance(n, (int, float)) and -1 <= n <= 2 for n in place):
        found["place"] = place
    return found


def numbers(key):
    """"Ctrl+X" as Windows wants it: (2, 88). None when it is no key that can be used."""
    *some, last = key.split("+")
    known = dict(MODIFIERS)
    if last not in KEYS or any(name not in known for name in some) or not some and last not in ALONE or key in WINDOWS_KEYS:
        return None
    return sum({known[name] for name in some}), KEYS[last]


def spoken(key):
    return key.replace("+", " + ")


def pressed_key(event):
    """What was pressed while you choose a key: (key, problem in words). Both are None as long as only Ctrl, Alt or Shift is down."""
    if event.keysym.split("_")[0] in ("Control", "Alt", "Shift", "ISO", "Win", "Super", "Meta", "Caps", "Num"):
        return None, None
    if desktop.WINDOWS:
        name = next((name for name, number in KEYS.items() if number == event.keycode), None)
    else:
        name = next((name for name in KEYS if name.replace(" ", "").lower() == event.keysym.lower()), None)
    if not name:
        return None, "This key does not work. Take a letter, a number or an F key."
    held = {"Ctrl": event.state & 4, "Alt": event.state & (0x20000 if desktop.WINDOWS else 8), "Shift": event.state & 1}
    key = "+".join([*(m for m, _ in MODIFIERS if held[m]), name])
    if key in WINDOWS_KEYS:
        return None, f"Windows needs {spoken(key)} itself."
    if not numbers(key):
        return None, f"Hold Ctrl, Alt or Shift too. {name} alone is needed in the game."
    return key, None


# ---------- Windows ----------

class Screen:
    """What the overlay asks Windows. It only looks at windows: their name, where they are and which one is in front."""

    def __init__(self):
        import ctypes
        from ctypes import wintypes
        self.c, self.rect, self.point = ctypes, wintypes.RECT, wintypes.POINT
        self.user, self.shell = ctypes.WinDLL("user32"), ctypes.WinDLL("shell32")
        number, handle = ctypes.c_ssize_t, wintypes.HWND
        for name, answer, *needs in (
                ("GetForegroundWindow", handle), ("SetForegroundWindow", wintypes.BOOL, handle),
                ("GetClassNameW", ctypes.c_int, handle, wintypes.LPWSTR, ctypes.c_int),
                ("GetWindowTextW", ctypes.c_int, handle, wintypes.LPWSTR, ctypes.c_int),
                ("GetClientRect", wintypes.BOOL, handle, ctypes.POINTER(self.rect)),
                ("ClientToScreen", wintypes.BOOL, handle, ctypes.POINTER(self.point)),
                ("GetWindowLongPtrW", number, handle, ctypes.c_int), ("SetWindowLongPtrW", number, handle, ctypes.c_int, number),
                ("SetWindowPos", wintypes.BOOL, handle, handle, *[ctypes.c_int] * 4, wintypes.UINT),
                ("RegisterHotKey", wintypes.BOOL, handle, ctypes.c_int, wintypes.UINT, wintypes.UINT),
                ("UnregisterHotKey", wintypes.BOOL, handle, ctypes.c_int),
                ("GetAsyncKeyState", ctypes.c_short, ctypes.c_int),
                ("PeekMessageW", wintypes.BOOL, ctypes.POINTER(wintypes.MSG), handle, *[wintypes.UINT] * 3)):
            call = getattr(self.user, name)
            call.restype, call.argtypes = answer, needs
        self.message = wintypes.MSG

    def in_front(self):
        return self.user.GetForegroundWindow()

    def is_game(self, window):
        if not window:
            return False
        text = self.c.create_unicode_buffer(100)
        self.user.GetClassNameW(window, text, 100)
        if text.value == GAME_CLASS:
            return True
        self.user.GetWindowTextW(window, text, 100)
        return text.value == GAME_TITLE

    def box(self, window):
        """(left, top, width, height) of what a window shows, or None when it is closed or small."""
        size, corner = self.rect(), self.point(0, 0)
        if not self.user.GetClientRect(window, self.c.byref(size)) or not self.user.ClientToScreen(window, self.c.byref(corner)):
            return None
        return (corner.x, corner.y, size.right, size.bottom) if size.right > 300 and size.bottom > 200 else None

    def dress(self, window, through):
        """Above everything, not in the taskbar, never with the keyboard, and maybe not even there for the mouse."""
        handle = int(window.wm_frame(), 16)
        look = self.user.GetWindowLongPtrW(handle, -20) | 0x08000000 | 0x80 | 0x80000  # No activate, tool window, layered.
        look = (look | 0x20 if through else look & ~0x20) & ~0x40000
        self.user.SetWindowLongPtrW(handle, -20, look)
        self.user.SetWindowPos(handle, -1, 0, 0, 0, 0, 0x1 | 0x2 | 0x10 | 0x20)  # Same place and size, without the keyboard.
        return handle

    def give_front(self, window):
        self.user.SetForegroundWindow(window)

    def full_screen(self):
        """True when a game has the whole screen for itself. Then Windows shows no other window above it."""
        state = self.c.c_int(0)
        return self.shell.SHQueryUserNotificationState(self.c.byref(state)) == 0 and state.value == 3

    def is_free(self, key):
        """False when another program has this key already."""
        if not self.user.RegisterHotKey(None, 2, *numbers(key)):
            return False
        self.user.UnregisterHotKey(None, 2)
        return True


HELD = {2: 0x11, 1: 0x12, 4: 0x10}  # Ctrl, Alt and Shift as keys.
LOOK_EVERY, ONE_PRESS = .015, .25  # Seconds. What comes sooner after a press is the same press, told in the other way.


class Keys:
    """Waits for the key in the background, in two ways: Windows tells it to this thread, and the thread looks whether it is down."""

    def __init__(self, screen):
        self.screen, self.wanted, self.has, self.failed = screen, None, None, None
        self.pressed, self.change, self.stop = queue.Queue(), threading.Event(), False
        self.down, self.last, self.seen = True, 0, None  # seen: when the key was pressed the last time.
        threading.Thread(target=self.work, daemon=True).start()

    def want(self, key):
        """Take this key from now on. None gives it back."""
        if key != self.wanted:
            self.wanted = key
            self.change.set()

    def is_down(self, key):
        """True while exactly this key is held, with its Ctrl, Alt or Shift and without the others."""
        held, number = numbers(key)
        state = self.screen.user.GetAsyncKeyState
        # The last bit says that it was pressed since the last look, so a very short press is not missed.
        return bool(state(number) & 0x8001) and all(bool(state(code) & 0x8000) == bool(held & part) for part, code in HELD.items())

    def hit(self):
        now = time.monotonic()
        if now - self.last > ONE_PRESS:
            self.seen = time.time()
            self.pressed.put(self.has)
        self.last = now

    def work(self):
        user, message = self.screen.user, self.screen.message()
        while not self.stop:
            wanted = self.wanted
            if wanted != self.has:
                if self.has:
                    user.UnregisterHotKey(None, 1)
                if wanted:
                    held, key = numbers(wanted)
                    self.failed = None if user.RegisterHotKey(None, 1, held | 0x4000, key) else wanted  # Once, also when it is held down.
                self.has, self.down = wanted, True  # A key that is down already does not count.
            while user.PeekMessageW(message, None, 0x312, 0x312, 1):
                self.hit()
            if self.has:
                down = self.is_down(self.has)
                if down and not self.down:
                    self.hit()
                self.down = down
            self.change.wait(LOOK_EVERY if self.has else None)
            self.change.clear()
        if self.has:
            user.UnregisterHotKey(None, 1)

    def times(self):
        """How often the key was pressed since the last time."""
        count = 0
        while not self.pressed.empty():
            count += self.pressed.get() == self.wanted is not None
        return count

    def close(self):
        self.stop = True
        self.change.set()


# ---------- The overlay ----------

class Overlay:
    def __init__(self, app):
        self.app, self.screen, self.keys = app, None, None
        self.window = self.page = self.bar = self.hint = self.handle = None
        self.open, self.shown, self.example, self.own_sample = False, False, False, False
        self.game, self.at, self.drag, self.hint_end, self.hinted = None, None, None, 0, False
        self.full, self.full_seen, self.solid = False, 0, None
        if desktop.WINDOWS:
            try:
                self.screen = Screen()
                self.keys = Keys(self.screen)
            except (AttributeError, OSError):  # The rest of the app also works without the overlay.
                self.screen = None
        self.timer = app.root.after(SLOW, self.tick)

    @property
    def settings(self):
        return self.app.settings["overlay"]

    def close(self):
        self.app.root.after_cancel(self.timer)
        if self.keys:
            self.keys.close()
        for window in (self.window, self.hint):
            if window:
                window.destroy()
        self.window = self.hint = None

    # ----- When it is there -----

    def tick(self):
        try:
            self.look()
        finally:
            self.timer = self.app.root.after(FAST if self.app.phase == "match" or self.example else SLOW, self.tick)

    def look(self):
        """Show or hide the overlay, depending on the key and on the window you are in."""
        playing, front = self.app.phase == "match", False
        if playing and self.screen:
            window = self.screen.in_front()
            if self.screen.is_game(window):
                self.game, front = window, True
            elif self.shown and window == self.handle and self.game:  # It should never get the keyboard. If it does, give it back.
                front = True
                if not self.drag:  # Not while you move it, or Windows would let go of it.
                    self.screen.give_front(self.game)
        if not playing:
            self.open, self.game, self.hinted, self.full = False, None, False, False
        elif self.example:
            self.end_example()  # The real match has begun.
        if front and time.time() - self.full_seen > 2:
            self.full, self.full_seen = self.screen.full_screen(), time.time()
        ready = self.settings["on"] and front
        if self.keys:
            self.keys.want(self.settings["key"] if ready or self.example else None)
            if self.keys.times() % 2:
                self.toggle()
        want = bool(self.app.game and (self.example or ready and self.open))
        if want:
            self.show()
        elif self.shown:
            self.hide()
        self.tell(ready and not want)

    def toggle(self):
        if self.example:
            return self.end_example()
        self.open = not self.open
        if not self.open and self.page:
            self.page.choosing = self.page.changing = False  # The next time it starts with what to build.

    def start_example(self):
        """Show the overlay now, with the sample match when you are not playing. In a match it opens as soon as you are in the game."""
        if self.app.phase == "match":
            self.open = True
            return self.app.refresh()
        if not self.app.game:
            self.own_sample = True
            self.app.toggle_sample()
        self.example = True
        self.app.refresh()

    def end_example(self):
        self.example = False
        if self.own_sample and self.app.use_sample:
            self.app.toggle_sample()
        self.own_sample = False
        self.app.refresh()

    def shut(self):
        """The cross in the corner."""
        self.toggle()
        self.look()

    def state(self):
        """(what is going on, color) in words, for the settings."""
        key, on = spoken(self.settings["key"]), self.settings["on"]
        if not self.screen:
            return "The overlay works only on Windows.", "loss"
        if not on:
            return "The overlay is off.", "quiet"
        if self.keys.failed == self.settings["key"]:
            return f"Another program uses {key} already. Choose another key.", "loss"
        if self.full:
            return "League has the whole screen for itself, so you may not see the overlay. Choose Borderless in League's video settings.", "gold"
        if self.app.phase == "match":
            seen = f" The key was pressed at {time.strftime('%H:%M:%S', time.localtime(self.keys.seen))}." if self.keys.seen else ""
            return ("The overlay is open in the game." if self.open else f"Your match is running. Press {key} in the game.") + seen, "win"
        return f"Ready. Press {key} when your match has started.", "win"

    # ----- The window -----

    def make(self):
        w = self.window = self.bare(TITLE)
        w.configure(background=COLORS["line"])
        inside = tk.Frame(w, bg=COLORS["back"])
        inside.pack(fill="both", expand=True, padx=1, pady=1)
        self.bar = Board(inside, self.app, self.paint_bar, back="side")
        self.bar.config(height=BAR)
        self.bar.pack_propagate(False)
        self.bar.pack(fill="x")
        for event, command in (("<Button-1>", self.grab), ("<B1-Motion>", self.move), ("<ButtonRelease-1>", self.drop)):
            self.bar.canvas.bind(event, command, add="+")
        stage = tk.Frame(inside, bg=COLORS["back"])
        stage.pack(fill="both", expand=True)
        self.page = MatchPage(self.app, stage, over_game=True)
        self.page.board.pack(fill="both", expand=True)
        grip = self.grip = tk.Canvas(inside, width=GRIP, height=GRIP, bg=COLORS["back"], highlightthickness=0, cursor="size_nw_se" if
                                     desktop.WINDOWS else "bottom_right_corner")
        for n in (5, 10, 15):
            grip.create_line(GRIP - 2, GRIP - n, GRIP - n, GRIP - 2, fill=COLORS["dim"])
        grip.bind("<Button-1>", lambda e: self.grab(e, size=True))
        grip.bind("<B1-Motion>", self.move)
        grip.bind("<ButtonRelease-1>", self.drop)

    def bare(self, title):
        """A hidden window without a frame."""
        window = tk.Toplevel(self.app.root)
        window.withdraw()
        window.title(title)
        window.overrideredirect(True)
        window.attributes("-topmost", True)
        return window

    def paint_bar(self, b):
        b.icon(14, 9, "overlay", "gold")
        end = b.put(46, 25, "First Back", "strong", "gold")
        if self.app.use_sample:
            end = b.put(end + 14, 25, "Sample match", "small", "quiet")
        through = self.settings["through"]
        right = b.width - 14
        if not through:
            b.button_card(b.width - 36, 6, 28, 28, "Close the overlay", self.shut, 7, "side", lit="raised")
            b.icon(b.width - 30, 12, "close", "quiet", 16)
            right = b.width - 48
        start = b.put(right, 25, f"{spoken(self.settings['key'])} closes it", "small", "quiet", "e")
        told = "Clicks go through to the game" if through else "Drag here to move it"
        if start - 24 - FONTS["small"].measure(told) > end + 16:
            b.put(start - 24, 25, told, "small", "dim", "e")
        return 0

    def around(self):
        """The game window, or the main screen for the example."""
        found = self.screen.box(self.game) if self.screen and self.game else None
        return found or (0, 0, self.app.root.winfo_screenwidth(), self.app.root.winfo_screenheight())

    def where(self, around):
        """(left, top, width, height) on the screen: where you put it, but always completely inside the game."""
        left, top, wide, high = around
        if self.settings["place"]:
            x, y, w, h = (round(share * size) for share, size in zip(self.settings["place"], (wide, high, wide, high)))
        else:  # In the middle, above your abilities.
            w, h = min(1120, wide - 40), high * 77 // 100
            x, y = (wide - w) // 2, high * 2 // 100
        w, h = min(wide, max(SMALLEST[0], w)), min(high, max(SMALLEST[1], h))
        return left + max(0, min(wide - w, x)), top + max(0, min(high - h, y)), w, h

    def put(self, at):
        if at != self.at:
            self.at = at
            self.window.geometry("{2}x{3}+{0}+{1}".format(*at))

    def show(self):
        if not self.window:
            self.make()
        if not self.drag:
            self.put(self.where(self.around()))
        look = self.settings["clear"], self.settings["through"]
        if not self.shown or look != self.solid:
            self.window.attributes("-alpha", look[0] / 100)
            if not self.shown:
                self.window.deiconify()
                self.window.update_idletasks()
            self.solid, self.shown = look, True
            if look[1]:
                self.grip.place_forget()
            else:
                self.grip.place(relx=1, rely=1, anchor="se")
                tk.Misc.lift(self.grip)
            if self.screen:  # After Tk changed the window, because Tk forgets these settings then.
                self.handle = self.screen.dress(self.window, look[1])
            self.refresh()

    def hide(self):
        self.shown, self.drag = False, None
        self.window.withdraw()

    def refresh(self):
        """Called whenever something could have changed."""
        if self.shown:
            self.bar.show((self.settings["key"], self.settings["through"], self.app.use_sample))
            if self.app.game:
                self.page.refresh()

    def board_of(self, widget):
        """The page of the overlay when this belongs to it, otherwise None. For the mouse wheel."""
        return self.page.board if self.window and str(widget).startswith(str(self.window)) else None

    # ----- Moving it and changing its size -----

    def grab(self, event, size=False):
        if size or not self.bar.over or not self.bar.over.command:
            self.drag = event.x_root, event.y_root, self.at, size

    def move(self, event):
        if not self.drag:
            return
        (from_x, from_y, (x, y, w, h), size), (left, top, wide, high) = self.drag, self.around()
        across, down = event.x_root - from_x, event.y_root - from_y
        if size:
            w = min(left + wide - x, max(min(SMALLEST[0], wide), w + across))
            h = min(top + high - y, max(min(SMALLEST[1], high), h + down))
        else:
            x, y = left + max(0, min(wide - w, x + across - left)), top + max(0, min(high - h, y + down - top))
        self.put((x, y, w, h))

    def drop(self, event):
        if self.drag and self.drag[2] != self.at:
            (left, top, wide, high), (x, y, w, h) = self.around(), self.at
            self.settings["place"] = [round(share, 4) for share in ((x - left) / wide, (y - top) / high, w / wide, h / high)]
            self.app.save_settings()
            self.app.refresh()
        self.drag = None

    # ----- The small sign when a match begins -----

    def tell(self, now):
        """Say once in every match which key opens the overlay. The mouse goes right through it."""
        if now and self.settings["hint"] and not self.hinted and self.app.game and self.keys.has == self.settings["key"]:
            self.hinted, self.hint_end = True, time.time() + HINT_SECONDS
            self.make_hint()
        if self.hint and not (now and time.time() < self.hint_end):
            self.hint.destroy()
            self.hint = None

    def make_hint(self):
        key = spoken(self.settings["key"])
        lost = self.keys.failed == self.settings["key"]
        text = f"Another program uses {key}. Choose another key in First Back, on the page Overlay." if lost else f"{key} opens First Back"
        w = self.hint = self.bare(f"{TITLE} key")
        w.configure(background=COLORS["loss" if lost else "gold"])
        tk.Label(w, text=text, font=FONTS["strong"], bg=COLORS["side"], fg=COLORS["text"], padx=18, pady=9).pack(padx=1, pady=1)
        w.update_idletasks()
        left, top, wide, high = self.around()
        w.geometry(f"+{left + (wide - w.winfo_reqwidth()) // 2}+{top + high * 9 // 100}")
        w.attributes("-alpha", .92)
        w.deiconify()
        w.update_idletasks()
        self.screen.dress(w, True)

    # ----- For new versions -----

    def try_out(self):
        """Make the overlay once without anybody seeing it. first_back.try_out() uses it before an update is put in."""
        self.make()
        self.window.attributes("-alpha", 0)
        self.put(self.where(self.around()))
        self.window.deiconify()
        self.window.update_idletasks()
        if self.screen:
            self.handle = self.screen.dress(self.window, True)
        self.shown = True
        self.refresh()
        self.window.update()
        self.hide()
