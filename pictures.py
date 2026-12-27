"""Pictures of champions, items, runes, spells, ranks and the map, from Riot's official Data Dragon.

Each picture is downloaded once and then stays in the folder "pictures", also in the small sizes the window needs. A new
patch gets a new folder and the old one is removed. While a picture is missing, an empty shape is shown and everything else
keeps working.
"""

import os
import queue
import shutil
import struct
import threading
import time
import tkinter as tk
import urllib.error
import urllib.request
import zlib
from itertools import accumulate
from pathlib import Path

import artwork
import look

FOLDER = Path(__file__).resolve().parent / "pictures"
ADDRESS = "https://ddragon.leagueoflegends.com/cdn"
SPELLS = {"Flash": "SummonerFlash", "Ignite": "SummonerDot", "Teleport": "SummonerTeleport", "Barrier": "SummonerBarrier",
          "Cleanse": "SummonerBoost", "Exhaust": "SummonerExhaust", "Ghost": "SummonerHaste", "Heal": "SummonerHeal",
          "Smite": "SummonerSmite"}
SMALL_RUNES = {"Adaptive force": "AdaptiveForce", "Attack speed": "AttackSpeed", "Ability haste": "CDRScaling",
               "Health": "HealthPlus", "Scaling health": "HealthScaling", "Tenacity and slow resist": "Tenacity"}
RANKS = {"grandmaster": "GrandMaster"}  # The others are written like their name.
ART_NAMES = {"Fiddlesticks": "FiddleSticks"}  # Riot wrote this one differently.
CROP = {"champion": 7}  # Riot's pictures have a dark edge of this many pixels.
SMALL = "small 1"  # The folder for the small sizes. Raise the number when they are made in a different way.
LOADERS = 4
TRY_AGAIN = 60  # Seconds until a picture that could not be loaded is tried again.


def download(url):
    with urllib.request.urlopen(url, timeout=15) as reply:
        return reply.read()


# ---------- Reading and changing pictures ----------

def open_png(data):
    """Return (width, height, channels) with one list of bytes per channel: red, green, blue and maybe see-through."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG file")
    place, parts, colors, clear = 8, [], b"", b""
    while place < len(data):
        size, kind = struct.unpack(">I4s", data[place:place + 8])
        body = data[place + 8:place + 8 + size]
        if kind == b"IHDR":
            width, height, depth, form, _, _, woven = struct.unpack(">IIBBBBB", body)
        elif kind == b"PLTE":
            colors = body
        elif kind == b"tRNS":
            clear = body
        elif kind == b"IDAT":
            parts.append(body)
        place += size + 12
    count = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(form)
    if depth != 8 or woven or not count:
        raise ValueError("this kind of PNG is not supported")
    raw, step = zlib.decompress(b"".join(parts)), width * count
    above, rows = bytes(step), []
    for y in range(height):
        start = y * (step + 1)
        above = restore(raw[start], raw[start + 1:start + 1 + step], above, count)
        rows.append(above)
    pixels = b"".join(rows)
    found = [pixels[i::count] for i in range(count)]
    if form == 3:  # A list of colors, and every pixel is a number in it.
        table = [bytes(colors[i::3]).ljust(256, b"\0") for i in range(3)]
        found = [found[0].translate(t) for t in table] + ([found[0].translate(clear.ljust(256, b"\xff"))] if clear else [])
    elif form in (0, 4):
        found = [found[0]] * 3 + found[1:]
    return width, height, found


def restore(kind, row, above, count):
    """Undo the filter of one PNG row."""
    if kind == 0:
        return row
    if kind == 2:
        return bytes([(a + b) & 255 for a, b in zip(row, above)])
    if kind == 1:
        out = bytearray(len(row))
        for i in range(count):
            out[i::count] = bytes([v & 255 for v in accumulate(row[i::count])])
        return bytes(out)
    out = bytearray(len(row))
    for i in range(count):
        left = corner = 0
        for x in range(i, len(row), count):
            up = above[x]
            if kind == 3:
                left = (row[x] + (left + up >> 1)) & 255
            else:
                a, b = up - corner, left - corner
                c = abs(a + b)
                a, b = abs(a), abs(b)
                left = (row[x] + (left if a <= b and a <= c else up if b <= c else corner)) & 255
                corner = up
            out[x] = left
    return bytes(out)


def spans(old, new, cut):
    """For every new pixel: where it starts and ends in the old picture."""
    size = old - 2 * cut
    return [(cut + i * size / new, cut + (i + 1) * size / new) for i in range(new)]


def resize(channel, width, height, new_width, new_height, cut=0):
    """Make one channel smaller or bigger. Every new pixel is the average of the old ones it covers."""
    def line(values, places):
        total = [0, *accumulate(values)]
        out = []
        for start, end in places:
            a, b = int(start), min(int(end), len(values) - 1)
            whole = (total[b] + values[b] * (end - b)) - (total[a] + values[a] * (start - a))
            out.append(whole / (end - start))
        return out
    across, down = spans(width, new_width, cut), spans(height, new_height, cut)
    if new_width > width - 2 * cut:  # Bigger: mix the two nearest pixels, so the picture stays smooth.
        across, down = ([(max(cut, (a + b) / 2 - .5), min(size - cut, (a + b) / 2 + .5)) for a, b in places]
                        for places, size in ((across, width), (down, height)))
    first, last = int(down[0][0]), min(height, int(down[-1][1]) + 1)
    rows = [line(channel[y * width:(y + 1) * width], across) for y in range(first, last)]
    down = [(a - first, b - first) for a, b in down]
    columns = [line(column, down) for column in zip(*rows)]
    return bytes([min(255, max(0, round(v))) for row in zip(*columns) for v in row])


def darken(channels, color, share):
    """Mix a picture with a color. share 1 would be only the color."""
    color = look.rgb(color)
    return [c.translate(bytes([round(v + (color[i] - v) * share) for v in range(256)])) for i, c in enumerate(channels)]


def join(width, height, channels, alpha):
    pixels = bytearray(width * height * 4)
    for i, channel in enumerate((*channels, alpha)):
        pixels[i::4] = channel
    return look.png(width, height, bytes(pixels))


def emblem_only(width, height, channels):
    """Rank emblems have an empty edge, and it is different for every rank. Returns the square with the whole emblem in its middle."""
    def seen(lines):
        there = [n for n, line in enumerate(lines) if max(line) > 12]
        return (there[0], there[-1] + 1) if there else (0, len(lines))
    alpha = channels[3]
    across, down = seen([alpha[x::width] for x in range(width)]), seen([alpha[y * width:(y + 1) * width] for y in range(height)])
    size = min(width, height, max(across[1] - across[0], down[1] - down[0]) + 8)
    left, top = (max(0, min(whole - size, (first + last - size) // 2)) for (first, last), whole in ((across, width), (down, height)))
    return size, size, [b"".join(c[y * width + left:y * width + left + size] for y in range(top, top + size)) for c in channels]


def small_picture(data, width, height, radius, cut=0, darker=None, emblem=False):
    """A PNG in the wanted size with round corners. darker is (color, share)."""
    old_width, old_height, channels = open_png(data)
    if emblem and len(channels) > 3:
        old_width, old_height, channels = emblem_only(old_width, old_height, channels)
    done = [resize(c, old_width, old_height, width, height, cut) for c in channels[:3]]
    if darker:
        done = darken(done, *darker)
    alpha = bytearray(resize(channels[3], old_width, old_height, width, height, cut) if len(channels) > 3 else b"\xff" * (width * height))
    corner = int(radius + .999)
    for y in range(corner):
        for x in range(corner):
            dx, dy = max(0, radius - x - .5), max(0, radius - y - .5)
            cover = max(0, min(1, radius - (dx * dx + dy * dy) ** .5 + .5)) if dx and dy else 1
            if cover < 1:
                for row in (y, height - 1 - y):
                    for column in (x, width - 1 - x):
                        alpha[row * width + column] = round(alpha[row * width + column] * cover)
    return join(width, height, done, alpha)


ART_TOP = 34  # The first row of the artwork that is shown, so the faces are above the first card.


def fading_art(data, width, height):
    """The champion artwork, which fades out to the left and to the bottom."""
    wide, high, channels = artwork.open_half(data, (ART_TOP + height + 8) / 360)
    width, height, left = min(width, wide), min(height, high - ART_TOP), max(0, (wide - width) // 2)
    channels = [b"".join(c[y * wide + left:y * wide + left + width] for y in range(ART_TOP, ART_TOP + height)) for c in channels]

    def ease(x):
        x = max(0, min(1, x))
        return x * x * (3 - 2 * x)
    side = [ease(x / (width * .62)) * (1 - .35 * ease((x - width * .8) / (width * .2))) for x in range(width)]
    alpha = b"".join(bytes([round(210 * s * down) for s in side]) for down in (1 - ease((y - height * .42) / (height * .58))
                                                                               for y in range(height)))
    return join(width, height, channels, alpha)


# ---------- Loading ----------

class Pictures:
    """Gives out pictures. Those that are not there yet are loaded in the background and then put in their place."""

    def __init__(self, window, shapes):
        self.window, self.shapes = window, shapes
        self.patch, self.runes, self.champions = None, {}, {}
        self.ready, self.asked, self.waiting = {}, set(), {}
        self.jobs, self.done, self.closed, self.making = queue.LifoQueue(), queue.Queue(), False, threading.Lock()
        for _ in range(LOADERS):
            threading.Thread(target=self.work, daemon=True).start()
        self.look_again()

    def use(self, info):
        """The game data tells which patch, which champions and which runes there are."""
        self.patch, self.champions, self.runes = info["patch"], info["champions"], info.get("runes") or {}
        self.asked.clear()
        for key in self.waiting:
            self.ask(key)
        threading.Thread(target=self.clean_up, daemon=True).start()

    def clean_up(self):
        """Remove the pictures of older patches."""
        if self.patch and FOLDER.exists():
            for old in FOLDER.iterdir():
                if old.is_dir() and old.name != self.patch:
                    shutil.rmtree(old, ignore_errors=True)

    def close(self):
        self.closed = True
        self.window.after_cancel(self.next_look)
        for _ in range(LOADERS):
            self.jobs.put(None)

    def get(self, canvas, item, kind, name, width, height, radius, dark):
        """Return the picture, or None. A missing one is put into this canvas item as soon as it is loaded."""
        key = (kind, str(name), width, height, radius, dark)
        if key in self.ready:
            return self.ready[key]
        places = self.waiting.setdefault(key, [])
        places.append((canvas, item))
        del places[:-60]  # The older ones are gone from the page already.
        self.ask(key)
        return None

    def forget(self, canvas):
        """This canvas is closed for good, so a picture that is still on its way must not be put into it."""
        for places in self.waiting.values():
            places[:] = [place for place in places if place[0] is not canvas]

    def ask(self, key):
        """Load this picture in the background, once."""
        if self.patch and key not in self.asked and not self.closed:
            self.asked.add(key)
            self.jobs.put((time.time(), key))  # The newest one is loaded first, because it is on the screen now.

    # ----- In the background -----

    def address(self, kind, name):
        """(file on this PC, address at Riot), or None when there is no such picture."""
        if kind in ("champion", "art"):
            real = self.champions.get(name.lower(), {}).get("id")
            if real and kind == "art":
                real = ART_NAMES.get(real, real)
                return f"art/{real}.jpg", f"img/champion/centered/{real}_0.jpg"
            return real and (f"champion/{real}.png", f"{self.patch}/img/champion/{real}.png")
        if kind == "item":
            return f"item/{name}.png", f"{self.patch}/img/item/{name}.png"
        if kind == "spell":
            return name in SPELLS and (f"spell/{SPELLS[name]}.png", f"{self.patch}/img/spell/{SPELLS[name]}.png")
        if kind == "map":
            return f"map/{name}.png", f"{self.patch}/img/map/{name}.png"
        if kind == "rank":
            real = RANKS.get(name.lower(), name.capitalize())
            return f"rank/{real}.png", f"img/ranked/Ranked_{real}.png"
        icon = f"perk-images/StatMods/StatMods{SMALL_RUNES[name]}Icon.png" if name in SMALL_RUNES else self.runes.get(name)
        return icon and (f"rune/{icon.rsplit('/', 1)[-1]}", f"img/{icon}")

    def work(self):
        while True:
            job = self.jobs.get()
            if job is None:
                return
            try:
                self.done.put((job[1], self.load(*job[1]), False))
            except urllib.error.HTTPError as error:
                self.done.put((job[1], None, error.code not in (403, 404)))  # 403 and 404: Riot does not have this picture.
            except Exception:  # No internet, or a broken file. The empty shape stays, and it is tried again later.
                self.done.put((job[1], None, True))

    def load(self, kind, name, width, height, radius, dark):
        places = self.address(kind, name)
        if not places:
            return None
        folder = FOLDER / self.patch
        short = places[0].rsplit("/", 1)[-1][:-4]
        name = "emblem" if kind == "rank" else kind
        small = folder / SMALL / f"{name}_{short}_{width}x{height}_{round(radius)}{'_dark' if dark else ''}.png"
        if small.exists():
            return small.read_bytes()
        original = folder / places[0]
        if original.exists():
            data = original.read_bytes()
        else:
            data = download(f"{ADDRESS}/{places[1]}")
            write(original, data)
        with self.making:  # One after the other, so the window stays quick.
            if kind == "art":
                made = fading_art(data, width, height)
            else:
                darker = ("back", .55) if dark else ("back", .45) if kind == "map" else None
                made = small_picture(data, width, height, radius, CROP.get(kind, 0), darker, kind == "rank")
        write(small, made)
        return made

    def look_again(self):
        """Take over what is ready. Only the window's own thread may do that."""
        for _ in range(40):
            try:
                key, data, again = self.done.get_nowait()
            except queue.Empty:
                break
            if data:
                image = self.ready[key] = tk.PhotoImage(master=self.window, data=data)
                for canvas, item in self.waiting.pop(key, []):
                    canvas.itemconfig(item, image=image)  # Does nothing when the item is gone already.
            elif again:
                self.window.after(TRY_AGAIN * 1000, lambda k=key: (self.asked.discard(k), k in self.waiting and self.ask(k)))
        if not self.closed:
            self.next_look = self.window.after(50, self.look_again)


def write(path, data):
    """Save a whole file or nothing."""
    path.parent.mkdir(parents=True, exist_ok=True)
    new = path.with_name(f"{path.name}.{threading.get_ident()}.new")
    new.write_bytes(data)
    os.replace(new, path)
