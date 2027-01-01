"""One game as a picture to share: the score, your champion and your numbers. No names of other players, and nothing is sent anywhere.

The picture is a small window that is drawn like every page. Windows gives its pixels, and then it is copied or saved as a PNG.
"""

import tkinter as tk
from pathlib import Path
from tkinter import filedialog

import desktop
import look
from ai_score import who_carried
from look import COLORS
from match_history import clock, length_text, signed
from parts import Board

WIDE, HIGH, BAR = 900, 474, 64


def pixels_of(widget):
    """(width, height, bytes) of what a widget shows: blue, green, red and one unused byte for every pixel, from the top down."""
    import ctypes
    from ctypes import wintypes
    user, gdi = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")
    handle, number = ctypes.c_void_p, ctypes.c_int
    for library, name, answer, *needs in (
            (user, "GetDC", handle, handle), (user, "ReleaseDC", number, handle, handle), (gdi, "CreateCompatibleDC", handle, handle),
            (gdi, "CreateCompatibleBitmap", handle, handle, number, number), (gdi, "SelectObject", handle, handle, handle),
            (gdi, "BitBlt", wintypes.BOOL, handle, number, number, number, number, handle, number, number, wintypes.DWORD),
            (gdi, "GetDIBits", number, handle, handle, wintypes.UINT, wintypes.UINT, handle, handle, wintypes.UINT),
            (gdi, "DeleteObject", wintypes.BOOL, handle), (gdi, "DeleteDC", wintypes.BOOL, handle)):
        call = getattr(library, name)
        call.restype, call.argtypes = answer, needs
    wide, high, window = widget.winfo_width(), widget.winfo_height(), widget.winfo_id()
    screen = user.GetDC(window)
    memory = gdi.CreateCompatibleDC(screen)
    bitmap = gdi.CreateCompatibleBitmap(screen, wide, high)
    before = gdi.SelectObject(memory, bitmap)
    try:
        if not gdi.BitBlt(memory, 0, 0, wide, high, screen, 0, 0, 0x00CC0020):
            raise OSError("Windows did not give the picture.")
        gdi.SelectObject(memory, before)
        data = ctypes.create_string_buffer(wide * high * 4)
        if gdi.GetDIBits(screen, bitmap, 0, high, data, ctypes.create_string_buffer(header(wide, -high)), 0) != high:
            raise OSError("Windows did not give the picture.")
        return wide, high, data.raw
    finally:
        gdi.DeleteObject(bitmap)
        gdi.DeleteDC(memory)
        user.ReleaseDC(window, screen)


def header(wide, high):
    """What Windows wants to know about a picture. A negative height means from the top down."""
    import struct
    return struct.pack("<IiiHHIIiiII", 40, wide, high, 1, 32, 0, wide * abs(high) * 4, 0, 0, 0, 0)


def as_png(wide, high, data):
    found = bytearray(data)
    found[0::4], found[2::4] = data[2::4], data[0::4]
    found[3::4] = b"\xff" * (wide * high)
    return look.png(wide, high, bytes(found))


def copy(wide, high, data, png):
    """Put the picture on the clipboard, in the way every program understands and as a PNG."""
    import ctypes
    from ctypes import wintypes
    user, kernel = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    handle = ctypes.c_void_p
    for library, name, answer, *needs in (
            (kernel, "GlobalAlloc", handle, wintypes.UINT, ctypes.c_size_t), (kernel, "GlobalLock", handle, handle),
            (kernel, "GlobalUnlock", wintypes.BOOL, handle), (kernel, "GlobalFree", handle, handle), (user, "OpenClipboard", wintypes.BOOL, handle),
            (user, "EmptyClipboard", wintypes.BOOL), (user, "SetClipboardData", handle, wintypes.UINT, handle),
            (user, "CloseClipboard", wintypes.BOOL), (user, "RegisterClipboardFormatW", wintypes.UINT, wintypes.LPCWSTR)):
        call = getattr(library, name)
        call.restype, call.argtypes = answer, needs
    step = wide * 4
    rows = b"".join(data[y * step:(y + 1) * step] for y in reversed(range(high)))  # The clipboard wants it from the bottom up.
    if not user.OpenClipboard(None):
        raise OSError("Another program uses the clipboard right now.")
    try:
        user.EmptyClipboard()
        for kind, content in ((8, header(wide, high) + rows), (user.RegisterClipboardFormatW("PNG"), png)):
            memory = kernel.GlobalAlloc(2, len(content))
            place = memory and kernel.GlobalLock(memory)
            if not place:
                raise OSError("There is not enough memory.")
            ctypes.memmove(place, content, len(content))
            kernel.GlobalUnlock(memory)
            if not user.SetClipboardData(kind, memory):
                kernel.GlobalFree(memory)
                raise OSError("The clipboard did not take the picture.")
    finally:
        user.CloseClipboard()


class Share(tk.Toplevel):
    """The window with the picture, and the two buttons below it."""

    def __init__(self, app, game, closed):
        super().__init__(app.root, bg=COLORS["back"])
        self.app, self.game, self.closed, self.note = app, game, closed, ("Nothing is sent. You decide where the picture goes.", "quiet")
        self.withdraw()
        self.title("Share this game")
        self.transient(app.root)
        self.resizable(False, False)
        frame = tk.Frame(self, width=WIDE, height=HIGH, bg=COLORS["back"])
        frame.pack_propagate(False)
        frame.pack()
        below = tk.Frame(self, width=WIDE, height=BAR, bg=COLORS["panel"])
        below.pack_propagate(False)
        below.pack()
        self.board, self.bar = Board(frame, app, self.paint), Board(below, app, self.buttons, "panel")
        root = app.root
        x = root.winfo_rootx() + (root.winfo_width() - WIDE) // 2
        y = root.winfo_rooty() + max(0, (root.winfo_height() - HIGH - BAR) // 2)
        self.geometry(f"{WIDE}x{HIGH + BAR}+{max(0, x)}+{max(0, y)}")
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda e: self.close())
        self.deiconify()
        for board in (self.board, self.bar):
            board.open()
            board.show(1)
        self.focus_set()

    def close(self):
        self.destroy()
        self.closed()

    def name(self, key):
        return self.app.champions.get(key, {}).get("name", key)

    def paint(self, b):
        g = self.game
        color = "win" if g["win"] else "loss"
        b.picture(WIDE - 640, 0, "art", g["champion"], 640, high=240)
        b.card(0, 0, 6, HIGH, 0, color)
        b.champion(44, 40, g["champion"], 96, ring=COLORS[color])
        b.put(164, 76, self.name(g["champion"]), "hero")
        text = f"{'Victory' if g['win'] else 'Defeat'}" + (f"  {signed(g['lp']['change'])} LP" if g.get("lp") else "")
        b.put(164, 106, text, "head", color)
        b.put(164, 130, ", ".join(filter(None, (g["role"], g["mode"], length_text(g), f"against {self.name(g['rival']['champion'])}" if g.get("rival") else ""))),
              "body", "quiet")
        y = 176
        b.card(44, y, WIDE - 88, 118, 14, "panel")
        b.ring(112, y + 59, 88, [(g["score"] / 100, "gold")], g["score"], "page", 6)
        b.put(178, y + 50, who_carried(g), "page")
        who = g.get("group")
        b.put(178, y + 78, f"AI score {g['score']}: better than {g['score']} of 100 {who}" if who else f"AI score {g['score']} of 100", "body", "text")
        b.put(178, y + 99, f"Place {g['place']} of {g['players']} in this game", "small", "quiet")
        y += 138
        tiles = [(f"{g['kills']} / {g['deaths']} / {g['assists']}", "Kills, deaths, assists"), (f"{g['farm']}", f"CS, {g['farm_min']:.1f} per minute"),
                 (f"{g['damage']:,}", f"Damage, {g['damage_share']:.0%} of the team"), (f"{g['fights']:.0%}", "Part of the team's kills"), (g["vision"], "Vision score")]
        space = (WIDE - 88 + 10) / len(tiles)
        for n, (number, words) in enumerate(tiles):
            b.card(44 + space * n, y, space - 10, 66, 10, "panel")
            b.put(60 + space * n, y + 30, number, "name", width=space - 36)
            b.put(60 + space * n, y + 50, words, "tiny", "quiet", width=space - 30)
        y += 84
        for n, item in enumerate((g.get("items") or [{"id": i} for i in g.get("final") or ()])[:6]):
            b.picture(44 + 52 * n, y, "item", item["id"], 42)
            if "minute" in item:
                b.put(65 + 52 * n, y + 57, clock(item["minute"]), "tiny", "quiet", "center")
        b.put(WIDE - 44, y + 20, "First Back", "head", "gold", "e")
        b.put(WIDE - 44, y + 42, "Not endorsed by Riot Games", "tiny", "dim", "e")
        return HIGH

    def buttons(self, b):
        end = b.button(20, 14, "Copy picture", lambda: self.take(self.copy), "gold", "check")
        end = b.button(end + 8, 14, "Save picture", lambda: self.take(self.save), "plain", "builds")
        b.put(end + 18, 37, self.note[0], "small", self.note[1], width=WIDE - end - 130)
        b.button(WIDE - 16, 14, "Close", self.close, "quiet", "close", "e")
        return BAR

    def say(self, text, color):
        self.note = text, color
        self.bar.redraw()

    def take(self, what):
        """Get the pixels first, as long as nothing is in front of the picture."""
        self.lift()
        self.board.enter(None)
        self.update()
        try:
            if not desktop.WINDOWS:
                raise OSError("This works only on Windows.")
            what(*pixels_of(self.board.canvas))
        except OSError as error:
            self.say(f"That did not work: {error}", "loss")

    def copy(self, wide, high, data):
        copy(wide, high, data, as_png(wide, high, data))
        self.say("Copied. Press Ctrl + V in Discord or anywhere else.", "win")

    def save(self, wide, high, data):
        g, folder = self.game, Path.home() / "Pictures"
        place = filedialog.asksaveasfilename(parent=self, title="Save picture", defaultextension=".png", filetypes=[("Picture", "*.png")],
                                             initialdir=folder if folder.is_dir() else None,
                                             initialfile=f"First Back {self.name(g['champion'])} {g['kills']}-{g['deaths']}-{g['assists']}.png".replace("'", ""))
        if place:
            Path(place).write_bytes(as_png(wide, high, data))
            self.say(f"Saved as {Path(place).name}.", "win")
