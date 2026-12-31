"""Fireworks and congratulations when you reach a new division or a new rank.

They cover the window of the app, never the game: the app waits until no match and no champ select is running (first_back.py).
Everything is drawn by the app itself, only the rank emblem is Riot's. A click into the sky sends up one more rocket.
"""

import math
import random
import time
import tkinter as tk

import look
from look import COLORS, FONTS
from match_history import DIVISIONS, TIERS, TOP_TIERS

LIGHTS = {"iron": "#b3a79c", "bronze": "#d9976b", "silver": "#c6d5de", "gold": "#e9be62", "platinum": "#62d0cf", "emerald": "#4fd394",
          "diamond": "#8fb4ff", "master": "#d190f2", "grandmaster": "#f47a70", "challenger": "#f6dc92"}
SKY, HORIZON, FAR, NEAR = "#070d12", "#1a3743", "#0d1a21", "#081117"  # The night, and two rows of hills.
EMBLEM = 250
SECONDS = {False: 10, True: 16}  # How long rockets go up: for a new division, and for a whole new rank.
GRAVITY = 620  # What pulls a rocket down, in pixels and seconds.
MOST = 1200  # Never more sparks than this, so it stays smooth on every PC.
ALPHA = []  # How strong a light is in every row, worked out once.
STRENGTHS = (1, .75, .5, .25)  # The light of an explosion gets weaker in these steps.


# ---------- Is there something to celebrate? ----------

def name_of(seen):
    """"Platinum IV" from a line of the rank history."""
    return seen["rank"].split(",")[0]


def step(name):
    """A division as a number, one higher for every division from Iron IV up. None when it is no rank."""
    tier, _, division = name.upper().partition(" ")
    if tier in TIERS and division in DIVISIONS:
        return 4 * TIERS.index(tier) + DIVISIONS.index(division)
    return 4 * len(TIERS) + TOP_TIERS.index(tier) if tier in TOP_TIERS else None


def next_one(name):
    """The division after this one. Nothing comes after Challenger."""
    number = step(name) + 1
    if number >= 4 * len(TIERS):
        return TOP_TIERS[min(number - 4 * len(TIERS), len(TOP_TIERS) - 1)].capitalize()
    return f"{TIERS[number // 4].capitalize()} {DIVISIONS[number % 4]}"


def one_before(name):
    """The division below this one. Nothing is below Iron IV."""
    number = max(0, step(name) - 1)
    if number >= 4 * len(TIERS):
        return TOP_TIERS[number - 4 * len(TIERS)].capitalize()
    return f"{TIERS[number // 4].capitalize()} {DIVISIONS[number % 4]}"


def is_higher(now, before):
    return None not in (step(now), step(before)) and step(now) > step(before)


def came_from(row):
    """For the first start with fireworks: the division before this one, when the app saw you change in the last 12 hours. Or None."""
    place = next((n for n in range(len(row) - 1, 0, -1) if name_of(row[n - 1]) != name_of(row[-1])), None)
    return name_of(row[place - 1]) if place and time.time() - row[place]["from"] / 1000 < 12 * 3600 else None


def games_it_took(row, before):
    """(won, lost) in the division before. row: every rank the app saw.

    None when the app did not see both the game that brought you into that division and the game that brought you out of it.
    """
    names, played = [name_of(seen) for seen in row], [seen["wins"] + seen["losses"] for seen in row]
    end = len(row) - 1
    while end and names[end - 1] == names[-1]:
        end -= 1  # The first time the new division was seen.
    start = end
    while start and names[start - 1] == before:
        start -= 1  # The first time the division before was seen.
    if not start or start == end or any(played[place] - played[place - 1] != 1 for place in (start, end)):
        return None
    won, lost = (row[end][part] - row[start][part] for part in ("wins", "losses"))
    return (won, lost) if won > 0 and lost >= 0 and row[end]["losses"] else None  # Without losses League did not tell them.


def fell(row):
    """True when the last step in this row of ranks was a real demotion. A new season also starts lower, but with fewer games."""
    now = name_of(row[-1])
    old = next((seen for seen in reversed(row) if name_of(seen) != now), None)
    return bool(old and is_higher(name_of(old), now) and row[-1]["wins"] + row[-1]["losses"] > old["wins"] + old["losses"])


def sad_story(before, mode):
    return f"You dropped from {before}{' in Ranked Flex' if 'Flex' in mode else ''}. Your games are still there: Post game shows what hurt most."


def story(before, took, mode):
    """The sentence below the new rank."""
    queue = " in Ranked Flex" if "Flex" in mode else ""
    if not took:
        return f"You climbed up from {before}{queue}."
    games = sum(took)
    return f"You climbed up from {before}{queue} in {games} game{'s' if games > 1 else ''}: {took[0]} won, {took[1]} lost."


# ---------- The show ----------

class Fireworks:
    """Covers the whole window until you click Continue."""

    title, party = "Congratulations!", True

    def __init__(self, app, before, after, sentence, closed):
        self.app, self.after, self.sentence, self.closed = app, after, sentence, closed
        self.tier = after.split()[0]
        self.light = LIGHTS.get(self.tier.lower(), COLORS["gold"])
        self.line = f"You are {after} now"
        self.colors = (self.light, COLORS["gold"], COLORS["title"], COLORS["win"], COLORS["loss"], "#f4f7f6")
        self.long = SECONDS[self.tier != before.split()[0]]
        self.sparks, self.free, self.rockets, self.flashes, self.stars = [], [], [], [], []
        self.shades, self.glows, self.buttons, self.size = {}, {}, {}, None
        self.shown, self.begin, self.finale, self.next_rocket, self.next_star = False, None, False, 0, 0
        self.many, self.pace = 1, .016  # How much of an explosion is drawn, and how long one picture takes on this PC.
        c = self.canvas = tk.Canvas(app.root, background=SKY, highlightthickness=0, takefocus=True)
        c.place(x=0, y=0, relwidth=1, relheight=1)
        tk.Misc.lift(c)  # Above the pages. The lift of a canvas itself would only move its drawings.
        c.focus_set()
        c.bind("<Button-1>", self.click)
        for event in ("<Key>", "<MouseWheel>", "<Button-4>", "<Button-5>"):
            c.bind(event, lambda event: "break")  # The page below does not notice anything.
        for key in ("<Escape>", "<Return>", "<space>"):
            c.bind(key, lambda event: self.close() or "break")
        c.update_idletasks()
        self.arrange()
        c.bind("<Configure>", lambda event: self.arrange())
        self.to_make = [(color, strength) for color in self.colors for strength in STRENGTHS]
        self.asked = self.last = time.perf_counter()
        self.timer = c.after(1, self.tick)

    def close(self):
        if self.canvas:
            self.canvas.after_cancel(self.timer)
            self.app.pictures.forget(self.canvas)
            self.canvas.destroy()
            self.canvas = None
            self.glows.clear()  # Pictures have to be thrown away here, in the window's own thread.
            self.buttons.clear()
            self.closed()

    # ----- What stands still -----

    def arrange(self):
        """Draw the sky, the hills and the words for this window size."""
        c = self.canvas
        size = c.winfo_width(), c.winfo_height()
        if size[0] < 50 or size == self.size:
            return
        self.size = wide, high = size
        c.delete("still")
        rows = 64
        for n in range(rows):
            c.create_rectangle(0, high * n / rows, wide, high * (n + 1) / rows + 1, width=0, tags=("still", "sky"),
                               fill=sky_color(n / (rows - 1)))
        self.center = wide / 2, max(EMBLEM / 2 + 24, high * .31)
        dice = random.Random(7)  # The same stars every time.
        self.stars = []
        for _ in range(wide * high // 9_000):
            x, y, big = dice.uniform(0, wide), high * .74 * dice.random() ** 1.3, dice.random() < .16
            if abs(x - self.center[0]) < 260 and 0 < y - self.center[1] < 380:
                continue  # Not between the words, where a star looks like a dot or a comma.
            self.stars.append(c.create_oval(x, y, x + 1 + big, y + 1 + big, width=0, fill=look.mix(SKY, "text", dice.uniform(.2, .9)),
                                            tags=("still", "sky")))
        c.tag_lower("sky")
        for color, top, waves in ((FAR, .85, ((.021, 2.1, .4), (.011, 5.3, 2.2))), (NEAR, .92, ((.02, 1.4, 3.6), (.008, 6.1, .7)))):
            line = [(wide * n / 40, high * (top - sum(up * math.sin(2 * math.pi * turns * n / 40 + start) for up, turns, start in waves)))
                    for n in range(41)]
            c.create_polygon(-40, high + 40, -40, line[0][1], *line, wide + 40, line[-1][1], wide + 40, high + 40, fill=color, smooth=True,
                             tags=("still", "hills"))
        self.words()
        if not self.shown:
            c.itemconfigure("words", state="hidden")

    def words(self):
        c, keep, middle, y = self.canvas, ("still", "words"), self.center[0], self.center[1] + EMBLEM / 2
        self.sign(c, keep)
        c.create_text(middle, y + 44, text=self.title, font=FONTS["congrats"], fill=COLORS["text"], tags=keep)
        c.create_text(middle, y + 98, text=self.line, font=FONTS["number"], fill=self.light, tags=keep)
        c.create_text(middle, y + 130, text=self.sentence, font=FONTS["body"], fill=COLORS["quiet"], tags=keep)
        self.buttons = {}
        if not self.party:
            return self.button(middle - 64, y + 160, 128, "Continue", self.close, "plain", keep)
        self.button(middle - 134, y + 160, 128, "Continue", self.close, "gold", keep)
        self.button(middle + 6, y + 160, 128, "Once more", self.again, "plain", keep)
        c.create_text(middle, y + 226, text="Click into the sky for one more rocket.", font=FONTS["tiny"], fill=COLORS["dim"], tags=keep)

    def sign(self, c, keep):
        """The picture above the words: the emblem of the rank with a light behind it."""
        c.create_image(*self.center, image=self.glow(self.light, 1 if self.party else .5), tags=keep)
        emblem = c.create_image(*self.center, tags=keep)
        found = self.app.pictures.get(c, emblem, "rank", self.tier, EMBLEM, EMBLEM, 0, False)
        self.emblem = ("rank", self.tier, EMBLEM, EMBLEM, 0, False)
        if found:
            c.itemconfigure(emblem, image=found)

    def button(self, x, y, wide, text, command, kind, keep):
        c, name = self.canvas, f"button {text}"
        fill, lit, color = {"gold": ("gold", "#f4d081", COLORS["side"]), "plain": ("raised", "chosen", COLORS["text"])}[kind]
        looks = [self.app.shapes.card(wide, 38, 8, tone) for tone in (fill, lit)]
        box = c.create_image(x, y, image=looks[0], anchor="nw", tags=(*keep, name))
        c.create_text(x + wide / 2, y + 19, text=text, font=FONTS["strong"], fill=color, tags=(*keep, name))
        c.tag_bind(name, "<Enter>", lambda event: (c.itemconfigure(box, image=looks[1]), c.configure(cursor="hand2")))
        c.tag_bind(name, "<Leave>", lambda event: (c.itemconfigure(box, image=looks[0]), c.configure(cursor="")))
        self.buttons[text] = (x, y, x + wide, y + 38, command)

    def click(self, event):
        for x1, y1, x2, y2, command in list(self.buttons.values()):
            if self.shown and x1 <= event.x <= x2 and y1 <= event.y <= y2:
                return command()
        if self.begin and self.party:
            self.launch(event.x, min(event.y, self.size[1] * .8))

    def again(self):
        """The same show from the beginning."""
        self.canvas.itemconfigure("words", state="hidden")
        self.shown, self.finale, self.begin = False, False, time.perf_counter()
        self.launch(*self.center, main=True)

    # ----- What moves -----

    def shade(self, color, glitter, y):
        """A color from very bright to gone, in 16 steps, at this height of the sky. Glittering sparks go on and off at the end."""
        key = color, glitter, max(0, min(5, int(6 * y / self.size[1])))
        if key not in self.shades:
            sky = sky_color((key[2] + .5) / 6)
            bright = [look.mix("#ffffff", color, share) for share in (.25, .6, 1, 1, 1, 1)]
            weaker = [look.mix(color, sky, (n / 10) ** .8) for n in range(1, 11)]
            self.shades[key] = bright + ([sky, "#ffffff"] * 5 if glitter else weaker)
        return self.shades[key]

    def glow(self, color, strength):
        """A soft round light."""
        key = color, strength
        if key not in self.glows:
            self.glows[key] = tk.PhotoImage(master=self.canvas, data=soft_light(color, strength))
        return self.glows[key]

    def spark(self, x, y, across, down, life, color, slow=2.3, fall=75, tail=.07, thick=2, glitter=False):
        if len(self.sparks) >= MOST:
            return
        c = self.canvas
        if self.free:
            item = self.free.pop()
            c.itemconfigure(item, state="normal", width=thick)
        else:
            item = c.create_line(x, y, x, y + 1, width=thick, capstyle="round", tags="sparks")
            c.tag_lower(item, "hills")
        self.sparks.append([item, x, y, across, down, 0, life, color, glitter, -1, slow, fall, tail])

    def launch(self, x, y, main=False):
        """Send a rocket to this place. It comes up from behind the hills."""
        start = self.size[1] * .93
        up = math.sqrt(2 * GRAVITY * max(60, start - y))
        lean = (x - self.size[0] / 2) * -.05 + random.uniform(-30, 30)
        self.rockets.append([x - lean * up / GRAVITY, start, lean, -up, up / GRAVITY, main])

    def some(self, number):
        """Fewer sparks on a PC that cannot draw all of them smoothly."""
        return range(max(8, round(number * self.many)))

    def explode(self, x, y, main):
        color, other = (self.light, COLORS["gold"]) if main else random.sample(self.colors, 2)
        reach = min(self.size) * (.38 if main else random.uniform(.19, .29))
        kind = "ball" if main else random.choice(("ball", "ball", "glitter", "ring", "willow"))
        if kind == "willow":  # Golden sparks that hang down like the branches of a tree.
            color = COLORS["gold"]
            for _ in self.some(96):
                across, down = ball()
                self.spark(x, y, across * reach * 1.9, down * reach * 1.9, random.uniform(1.9, 2.9), color, 1.7, 105, .13)
        elif kind == "ring":
            turn, flat, points = random.uniform(0, math.pi), random.uniform(.25, .6), self.some(60)
            right, up, pace = math.cos(turn), math.sin(turn), reach * 2.9
            for n in points:
                a, b = math.cos(2 * math.pi * n / len(points)), math.sin(2 * math.pi * n / len(points)) * flat
                self.spark(x, y, (a * right - b * up) * pace, (a * up + b * right) * pace, random.uniform(1.2, 1.6), color)
            for _ in self.some(46):
                across, down = ball()
                self.spark(x, y, across * reach * 1.4, down * reach * 1.4, random.uniform(1, 1.6), other)
        else:
            for _ in self.some(240 if main else 120):
                across, down = ball()
                pace = reach * random.uniform(2.4, 2.8)
                self.spark(x, y, across * pace, down * pace, random.uniform(1.4, 2.3 if main else 2), color, thick=3 if main else 2)
            glitter = kind == "glitter"
            for _ in self.some(90 if main else 46):
                across, down = ball()
                self.spark(x, y, across * reach * 1.4, down * reach * 1.4, random.uniform(1, 1.6) + .35 * glitter, other, glitter=glitter)
        light = self.canvas.create_image(x, y, image=self.glow(color, 1), tags="flash")
        self.canvas.tag_lower(light, "hills")
        self.flashes.append([light, color, 0])

    def tick(self):
        """One picture of the film. How far everything moves depends on the time, so it is the same on a slow PC."""
        c, now = self.canvas, time.perf_counter()
        real, self.last = now - self.last, now
        passed = min(.05, real)
        if self.begin is None:
            if self.to_make:
                self.glow(*self.to_make.pop())  # One after the other, so nothing has to be made during the show.
            elif self.size and (self.emblem is None or self.emblem in self.app.pictures.ready or now - self.asked > 3):  # It waits for the emblem, not for long.
                self.begin = now
                if self.party:
                    self.launch(*self.center, main=True)
                else:
                    self.shown = True
                    c.itemconfigure("words", state="normal")
        elif not self.party:
            pass  # Only the stars move.
        else:
            if self.sparks:
                self.pace += (min(.2, real) - self.pace) * .05
                self.many = max(.3, min(1, self.many * (.98 if self.pace > .03 else 1.01)))
            self.send_rockets(now)
            self.move(passed)
        if now > self.next_star and self.stars:
            self.next_star = now + .09
            c.itemconfigure(random.choice(self.stars), fill=look.mix(SKY, "text", random.uniform(.2, 1)))
        busy = self.sparks or self.rockets or self.flashes or self.begin is None or self.party and now - self.begin < self.long
        spent = (time.perf_counter() - now) * 1000
        self.timer = c.after(max(2, round(15 - spent)) if busy else 90, self.tick)

    def send_rockets(self, now):
        """New rockets to the left and to the right of the words as long as the show runs, and many at once at the end."""
        (wide, high), since = self.size, now - self.begin
        if since > self.long and not self.finale:
            self.finale = True
            for side in (.08, .2, .32, .68, .8, .92):
                self.launch(wide * side, high * random.uniform(.12, .4))
        if .8 < since < self.long - 1 and now > self.next_rocket:
            self.launch(wide * random.choice((random.uniform(.06, .3), random.uniform(.7, .94))), high * random.uniform(.12, .48))
            self.next_rocket = now + random.uniform(.3, .65) * (.75 if self.long > 10 else 1)

    def move(self, passed):
        c = self.canvas
        for rocket in list(self.rockets):
            rocket[0] += rocket[2] * passed
            rocket[1] += rocket[3] * passed
            rocket[3] += GRAVITY * passed
            rocket[4] -= passed
            for _ in range(2):  # The trail.
                self.spark(rocket[0] + random.uniform(-1.5, 1.5), rocket[1], random.uniform(-14, 14), random.uniform(20, 90),
                           random.uniform(.25, .6), COLORS["gold"], 2, 60)
            if rocket[4] <= .04:
                self.rockets.remove(rocket)
                if rocket[5] and not self.shown:
                    self.shown = True
                    c.itemconfigure("words", state="normal")
                self.explode(rocket[0], rocket[1], rocket[5])
        left = []
        for s in self.sparks:
            item, x, y, across, down, age, life, color, glitter, shown, slow, fall, tail = s
            age += passed
            if age >= life:
                c.itemconfigure(item, state="hidden")
                self.free.append(item)
                continue
            keep = math.exp(-slow * passed)
            across, down = across * keep, down * keep + fall * passed
            x, y = x + across * passed, y + down * passed
            back, up = across * tail, down * tail
            long = math.hypot(back, up)
            if long < 2.2:  # Slow sparks stay visible as small dots.
                back, up = (back * 2.2 / long, up * 2.2 / long) if long else (0, 2.2)
            c.coords(item, x - back, y - up, x, y)
            number = int(16 * age / life)
            if number != shown:
                c.itemconfigure(item, fill=self.shade(color, glitter, y)[number])
            s[1:6], s[9] = (x, y, across, down, age), number
            left.append(s)
        self.sparks = left
        for flash in list(self.flashes):
            flash[2] += passed
            strength = 1 - flash[2] / .42
            if strength <= 0:
                c.delete(flash[0])
                self.flashes.remove(flash)
            else:
                c.itemconfigure(flash[0], image=self.glow(flash[1], next(s for s in reversed(STRENGTHS) if s >= strength)))


class Demoted(Fireworks):
    """The same night, but quiet: no rockets, and nothing to celebrate."""

    title, party = "Demoted", False


class Break(Fireworks):
    """Several losses in a row. A quiet night with a moon, and what your own games say about going on."""

    title, party = "Take a break", False

    def __init__(self, app, losses, sentence, closed):
        super().__init__(app, "Gold", "Gold", sentence, closed)
        self.line = f"{losses} losses in a row"
        self.canvas.delete("words")
        self.words()
        self.canvas.itemconfigure("words", state="hidden")

    def sign(self, c, keep):
        x, y = self.center
        self.emblem = None
        c.create_image(x, y, image=self.glow(self.light, .75), tags=keep)
        self.glows["moon"] = tk.PhotoImage(master=c, data=moon("#f3e3b4"))
        c.create_image(x, y, image=self.glows["moon"], tags=keep)


def sky_color(down):
    """The sky at this height: 0 is the top, 1 the bottom."""
    return look.mix(SKY, HORIZON, down ** 1.6)


def ball():
    """A direction inside a round explosion, seen from the front."""
    turn, deep = random.uniform(0, 2 * math.pi), random.uniform(-1, 1)
    wide = math.sqrt(1 - deep * deep)
    return math.cos(turn) * wide, math.sin(turn) * wide


def moon(color, half=70, size=62):
    """A crescent with smooth edges, as a PNG."""
    pixels = bytearray()
    for y in range(2 * half):
        for x in range(2 * half):
            far = math.hypot(x + .5 - half, y + .5 - half)
            cut = math.hypot(x + .5 - half - 32, y + .5 - half + 18)
            inside = max(0, min(1, size - far + .5)) * max(0, min(1, cut - size + 4.5))
            pixels += bytes((*look.rgb(color), round(255 * inside)))
    return look.png(2 * half, 2 * half, bytes(pixels))


def soft_light(color, strength, half=170):
    """A round light that gets weaker to the outside, as a PNG."""
    if not ALPHA:
        for y in range(half):
            line = bytes([round(105 * max(0, 1 - math.hypot(half - x - .5, half - y - .5) / half) ** 2) for x in range(half)])
            ALPHA.append(line + line[::-1])
    pixels = bytearray(16 * half * half)
    for place, value in enumerate(look.rgb(color)):
        pixels[place::4] = bytes([value]) * (4 * half * half)
    pixels[3::4] = b"".join(ALPHA + ALPHA[::-1]).translate(bytes([round(value * strength) for value in range(256)]))
    return look.png(2 * half, 2 * half, bytes(pixels))
