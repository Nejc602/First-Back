"""How the app looks: colors, fonts and the smooth shapes everything is made of.

Change a color here and the whole window follows. The colors come from the game: the river at night as background, gold for
everything that costs gold and for what matters now, green for wins and red for losses.
The title font El Messiri is only for the name of the app and the title of each page. Everything else is Segoe UI, the font of
Windows. El Messiri is free (SIL Open Font License, see fonts/OFL.txt). The small icons are from Lucide (ISC license).
"""

import base64
import math
import struct
import sys
import tkinter as tk
import zlib
from collections import OrderedDict
from pathlib import Path
from tkinter import font as tkfont

import icons

COLORS = {
    "back": "#101d24",       # The window.
    "side": "#0b151b",       # The menu on the left.
    "panel": "#172932",      # Cards.
    "raised": "#203a45",     # Buttons, input fields, and a card under the mouse.
    "line": "#294552",       # Thin lines around cards.
    "chosen": "#2c5768",     # What is selected.
    "text": "#e6eeec",
    "quiet": "#8ea9b1",      # Less important text.
    "dim": "#5b7680",        # Hardly important, for example empty places.
    "title": "#86c8da",      # Small headings.
    "gold": "#e9be62",       # Prices, and what matters now.
    "win": "#7fd09a", "win_back": "#173730",
    "loss": "#f1968b", "loss_back": "#3a262d",
}
FOLDER = Path(__file__).resolve().parent
FONT_FILE = next((f for f in (FOLDER / "fonts" / "ElMessiri-SemiBold.ttf", FOLDER / "ElMessiri-SemiBold.ttf") if f.exists()), None)
TITLE_FONT, TEXT_FONT, STRONG_FONT = "El Messiri SemiBold", "Segoe UI", "Segoe UI Semibold"
# Name: (font, height in pixels)
STYLES = {
    "congrats": (TITLE_FONT, 46), "hero": (TITLE_FONT, 34), "brand": (TITLE_FONT, 24), "big": (STRONG_FONT, 34),
    "page": (STRONG_FONT, 21), "number": (STRONG_FONT, 22), "head": (STRONG_FONT, 18), "name": (STRONG_FONT, 17), "strong": (STRONG_FONT, 15),
    "body": (TEXT_FONT, 15), "label": (STRONG_FONT, 13),
    "small": (TEXT_FONT, 13), "tiny": (TEXT_FONT, 12), "tiny strong": (STRONG_FONT, 12),
}
FONTS = {}  # Filled by dress().


def dress(window):
    """Load the fonts and give the window its dark frame. Call this once, before anything is drawn."""
    if sys.platform == "win32" and FONT_FILE:
        try:
            import ctypes
            ctypes.windll.gdi32.AddFontResourceExW(str(FONT_FILE), 0x10, 0)  # Only for this app, not for the whole PC.
        except (AttributeError, OSError):
            pass
    known = set(tkfont.families(window))
    title = TITLE_FONT if {TITLE_FONT, TITLE_FONT.rsplit(" ", 1)[0]} & known else STRONG_FONT  # Windows knows the first name.
    FONTS.clear()
    for name, (family, size) in STYLES.items():
        FONTS[name] = tkfont.Font(window, family=title if family == TITLE_FONT else family, size=-size)
    window.configure(background=COLORS["back"])
    dark_title_bar(window)


def dark_title_bar(window):
    """Windows draws the title bar itself, so it has to be asked for a dark one. Older Windows just keeps its own."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        window.update_idletasks()
        find, paint = ctypes.windll.user32.GetParent, ctypes.windll.dwmapi.DwmSetWindowAttribute
        find.restype = ctypes.c_void_p
        handle = ctypes.c_void_p(find(ctypes.c_void_p(window.winfo_id())))
        red, green, blue = rgb(COLORS["side"])
        for setting, value in ((20, 1), (35, blue << 16 | green << 8 | red)):  # Dark mode, and the exact color.
            number = ctypes.c_int(value)
            paint(handle, setting, ctypes.byref(number), ctypes.sizeof(number))
    except (AttributeError, OSError, ValueError):
        pass  # Only the title bar stays light.


# ---------- Pictures made by the app ----------

def rgb(color):
    """"#101d24" or a name from COLORS as three numbers."""
    color = COLORS.get(color, color)
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))


def mix(one, two, share):
    """A color between two others. 0 is the first one, 1 the second one."""
    return "#%02x%02x%02x" % tuple(round(a + (b - a) * share) for a, b in zip(rgb(one), rgb(two)))


def png(width, height, pixels):
    """A PNG file from red, green, blue and see-through bytes, row by row."""
    def part(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    step = width * 4
    rows = b"".join(b"\0" + pixels[y * step:(y + 1) * step] for y in range(height))
    return (b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + part(b"IDAT", zlib.compress(rows, 1)) + part(b"IEND", b""))


class Shapes:
    """Smooth rounded shapes and small icons. Each one is made once and then used again."""

    def __init__(self, window):
        self.window, self.made = window, OrderedDict()

    def keep(self, key, make):
        if key in self.made:
            self.made.move_to_end(key)
        else:
            self.made[key] = tk.PhotoImage(master=self.window, data=make())
            if len(self.made) > 900:
                self.made.popitem(last=False)
        return self.made[key]

    def card(self, width, height, radius, fill, border=None, thick=1):
        """A rounded box. fill can be one color, two colors (from top to bottom), or None for only the border."""
        width, height = max(2, round(width)), max(2, round(height))
        radius = min(radius, width / 2, height / 2)
        return self.keep((width, height, radius, fill, border, thick), lambda: rounded(width, height, radius, fill, border, thick))

    def icon(self, name, color, size=22):
        def make():
            red, green, blue = rgb(color)
            alpha = zlib.decompress(base64.b85decode(icons.ICONS[f"{name}|{size}"]))
            pixels = bytearray(size * size * 4)
            pixels[0::4], pixels[1::4], pixels[2::4] = (bytes([c]) * (size * size) for c in (red, green, blue))
            pixels[3::4] = alpha
            return png(size, size, bytes(pixels))
        return self.keep(("icon", name, color, size), make)

    def ring(self, size, shares, thick=5):
        """A circle that is filled clockwise from the top. shares: [(how much, color), ...], one after the other."""
        shares = tuple((round(share, 2), color) for share, color in shares)
        return self.keep(("ring", size, shares, thick), lambda: ring(size, shares, thick))


    def curve(self, width, height, points, color, thick=2):
        """A smooth line through these places, from left to right. points: [(x, y), ...]."""
        points = tuple((round(x, 1), round(y, 1)) for x, y in points)
        return self.keep(("curve", width, height, points, color, thick), lambda: curve(width, height, points, color, thick))


def curve(width, height, points, color, thick):
    red, green, blue = rgb(color)
    pixels, half = bytearray(bytes((red, green, blue, 0)) * (width * height)), thick / 2
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        wide, high = x2 - x1, y2 - y1
        long = wide * wide + high * high or 1
        reach = math.ceil((half + 1) * math.hypot(1, high / max(1, wide)))
        for x in range(max(0, int(x1 - half)), min(width, int(x2 + half) + 1)):
            middle = y1 + max(0, min(1, (x + .5 - x1) / max(1, wide))) * high
            for y in range(max(0, int(middle) - reach), min(height, int(middle) + reach + 1)):
                along = max(0, min(1, ((x + .5 - x1) * wide + (y + .5 - y1) * high) / long))  # The closest point of the line.
                away = math.hypot(x + .5 - x1 - along * wide, y + .5 - y1 - along * high)
                place = 4 * (y * width + x) + 3
                pixels[place] = max(pixels[place], round(255 * max(0, min(1, half - away + .5))))
    return png(width, height, bytes(pixels))


def rounded(width, height, radius, fill, border, thick):
    top, bottom = (fill if isinstance(fill, tuple) else (fill, fill)) if fill else (None, None)
    edge = rgb(border) if border else None
    corner = int(radius + .999)

    def cover(x, y, inset):
        """How much of this pixel is inside the shape, made smaller by the inset."""
        r = max(0, radius - inset)
        dx, dy = max(0, inset + r - (x + .5)), max(0, inset + r - (y + .5))
        if dx and dy:
            return max(0.0, min(1.0, r - (dx * dx + dy * dy) ** .5 + .5))
        return 1.0 if x + .5 > inset and y + .5 > inset else 0.0

    # The corners and edges are the same everywhere, so one quarter is enough.
    outside = [[cover(x, y, 0) for x in range(corner)] for y in range(corner)]
    inside = [[cover(x, y, thick) if edge else outside[y][x] for x in range(corner)] for y in range(corner)]
    pixels = bytearray()
    for y in range(height):
        inner = rgb(top) if top == bottom and top else rgb(mix(top, bottom, y / max(1, height - 1))) if top else None

        def pixel(outer, inner_part):
            """One pixel from how much of it is border and how much is filled."""
            filled = inner_part if inner else 0
            line = max(0.0, outer - inner_part) if edge else 0
            total = filled + line
            if total <= 0:
                return b"\0\0\0\0"
            parts = [((inner[i] if inner else 0) * filled + (edge[i] if edge else 0) * line) / total for i in range(3)]
            return bytes([round(p) for p in parts] + [round(255 * min(1, total))])

        near = min(y, height - 1 - y)
        if near < corner:
            left = [pixel(outside[near][x], inside[near][x]) for x in range(min(corner, width))]
            middle = pixel(1.0, 1.0 if not edge or near + .5 > thick else 0.0)
        else:
            left = [pixel(1.0, 1.0 if not edge or x + .5 > thick else 0.0) for x in range(min(corner, width))]
            middle = pixel(1.0, 1.0)
        if width <= 2 * corner:
            half = (width + 1) // 2
            pixels += b"".join(left[:half]) + b"".join(reversed(left[:width - half]))
        else:
            pixels += b"".join(left) + middle * (width - 2 * corner) + b"".join(reversed(left))
    return png(width, height, bytes(pixels))


def ring(size, shares, thick):
    empty, middle, parts, start = rgb("line"), size / 2, [], 0
    for share, color in shares:
        start += share
        parts.append((start, rgb(color)))
    pixels = bytearray()
    for y in range(size):
        for x in range(size):
            dx, dy = x + .5 - middle, y + .5 - middle
            distance = math.hypot(dx, dy)
            alpha = max(0, min(1, middle - distance + .5)) * max(0, min(1, distance - (middle - thick) + .5))
            turn = (math.atan2(dx, -dy) / (2 * math.pi)) % 1
            pixels += bytes([*next((color for end, color in parts if turn < end), empty), round(255 * alpha)])
    return png(size, size, bytes(pixels))
