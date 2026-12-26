"""The building blocks of every page: a page that scrolls, with text, cards, pictures, buttons and things to click.

Each page is drawn on one canvas. When something changes, the page is simply drawn again.
"""

import tkinter as tk

from look import COLORS, FONTS, mix

MARGIN = 30
BUTTONS = {"plain": ("raised", "chosen", "text"), "gold": ("gold", "#f4d48a", "back"), "quiet": (None, "raised", "title")}


class Area:
    """A part of the page that reacts to the mouse."""

    def __init__(self, box, name, command, images, tip):
        self.box, self.name, self.command, self.images, self.tip = box, name, command, images, tip


class Board(tk.Frame):
    """One page. "paint" draws it and returns where it ends."""

    def __init__(self, parent, app, paint, back="back"):
        super().__init__(parent, bg=COLORS[back], highlightthickness=0)
        self.app, self.paint, self.shapes, self.back = app, paint, app.shapes, back
        self.canvas = tk.Canvas(self, bg=COLORS[back], highlightthickness=0, bd=0, yscrollincrement=1, xscrollincrement=1,
                                yscrollcommand=self.scrolled)
        self.canvas.pack(fill="both", expand=True)
        self.width = self.height = self.page_height = 0
        self.areas, self.fields, self.used, self.over, self.key = [], [], [], None, None
        self.stale, self.waiting, self.tip_job, self.drag, self.rest = True, None, None, None, 0.0
        self.slider = self.canvas.create_image(0, 0, anchor="ne", tags="keep")
        self.canvas.bind("<Configure>", self.resized)
        self.canvas.bind("<Motion>", self.moved)
        self.canvas.bind("<Leave>", lambda e: self.enter(None))
        self.canvas.bind("<Button-1>", self.pressed)
        self.canvas.bind("<B1-Motion>", self.dragged)
        self.canvas.bind("<ButtonRelease-1>", lambda e: setattr(self, "drag", None))

    # ----- Drawing the page -----

    def open(self):
        """Put the page into the window. It is drawn by the next show()."""
        self.pack(fill="both", expand=True)
        self.update_idletasks()
        size = self.canvas.winfo_width(), self.canvas.winfo_height()
        if size != (self.width, self.height):
            (self.width, self.height), self.stale = size, True

    def resized(self, event):
        first = self.width < 50
        changed = (event.width, event.height) != (self.width, self.height)
        self.width, self.height = event.width, event.height
        if self.waiting:
            self.after_cancel(self.waiting)
            self.waiting = None
        if changed or self.stale:
            if first:
                self.redraw()
            else:
                self.waiting = self.after(40, self.redraw)

    def show(self, key):
        """Draw again only when this key, which stands for everything on the page, is different from the last time."""
        if key != self.key or self.stale:
            self.key = key
            self.redraw()

    def redraw(self):
        """Draw the whole page again. A page that is not on the screen waits until it is opened."""
        self.waiting = None
        if self.width < 50 or not self.winfo_ismapped():
            self.stale = True
            return
        hint = self.over.tip if self.over and self.canvas.find_withtag("tip") else None
        self.stale, self.areas, self.over = False, [], None
        self.canvas.delete("!keep")
        self.used = []
        for field in self.fields:
            field.placed = False
        bottom = self.paint(self) or 0
        for field in self.fields:
            if not field.placed:
                field.hide()
        self.page_height = max(round(bottom), self.height)
        self.canvas.config(scrollregion=(0, 0, self.width, self.page_height))
        self.canvas.tag_raise(self.slider)
        self.scrolled(*self.canvas.yview())
        self.enter(self.find(*self.pointer()))
        if hint and self.over and self.over.tip == hint:
            self.show_tip()  # The same text stays without a pause.

    # ----- Scrolling -----

    def scrolled(self, first, last):
        """Put the thin bar on the right to the place that is shown now."""
        first, last = float(first), float(last)
        if last - first >= .999 or self.height < 50:
            self.canvas.itemconfig(self.slider, state="hidden")
            return
        long = max(40, (last - first) * (self.height - 12))
        top = 6 + first / max(.001, 1 - (last - first)) * (self.height - 12 - long)
        self.slider_image = self.shapes.card(6, long, 3, mix("line", "quiet", .3))
        self.canvas.itemconfig(self.slider, image=self.slider_image, state="normal")
        self.canvas.coords(self.slider, self.width - 5, self.canvas.canvasy(0) + top)

    def scroll(self, pixels):
        self.rest += pixels
        whole = int(self.rest)
        self.rest -= whole
        self.canvas.yview_scroll(whole, "units")
        self.enter(self.find(*self.pointer()))

    def go_to(self, y):
        """Scroll so that this height is at the top."""
        self.canvas.yview_moveto(max(0, y) / max(1, self.page_height))

    # ----- The mouse -----

    def pointer(self):
        x, y = self.winfo_pointerxy()
        x, y = x - self.canvas.winfo_rootx(), y - self.canvas.winfo_rooty()
        if not (0 <= x < self.width and 0 <= y < self.height):
            return -1, -1
        return x, self.canvas.canvasy(y)

    def find(self, x, y):
        return next((a for a in reversed(self.areas) if a.box[0] <= x <= a.box[2] and a.box[1] <= y <= a.box[3]), None)

    def moved(self, event):
        self.enter(self.find(event.x, self.canvas.canvasy(event.y)))

    def enter(self, area):
        """The mouse is over this area now, or over none."""
        if area is self.over:
            return
        if self.over:
            for item, normal, _ in self.over.images:
                self.canvas.itemconfig(item, image=normal)
        if self.tip_job:
            self.after_cancel(self.tip_job)
            self.tip_job = None
        self.canvas.delete("tip")
        self.over = area
        self.canvas.config(cursor="hand2" if area and area.command else "")
        if area:
            for item, _, lit in area.images:
                self.canvas.itemconfig(item, image=lit)
            if area.tip:
                self.tip_job = self.after(180, self.show_tip)

    def pressed(self, event):
        self.canvas.focus_set()
        if event.x > self.width - 14 and self.page_height > self.height:
            self.drag = event.y, self.canvas.canvasy(0)
            return
        area = self.find(event.x, self.canvas.canvasy(event.y))
        if area and area.command:
            area.command()

    def dragged(self, event):
        if self.drag:
            start, top = self.drag
            self.go_to(top + (event.y - start) * self.page_height / max(1, self.height))

    def press(self, name):
        """Do what a click on the thing with this name does."""
        area = next(a for a in self.areas if a.name == name and a.command)
        area.command()

    def show_tip(self):
        """A small text next to the thing under the mouse, for example the name of an item."""
        if self.tip_job:
            self.after_cancel(self.tip_job)
        self.tip_job, area = None, self.over
        if not area:
            return
        self.canvas.delete("tip")
        x1, y1, x2, y2 = area.box
        top = self.canvas.canvasy(0)
        first = self.canvas.create_text(0, 0, text=area.tip, font=FONTS["small"], fill=COLORS["text"], anchor="nw", width=330,
                                        tags="tip")
        _, _, wide, high = self.canvas.bbox(first)
        x = max(6, min((x1 + x2) / 2 - wide / 2, self.width - wide - 26))
        y = y1 - high - 16 if y1 - high - 20 > top else y2 + 14
        self.canvas.coords(first, x + 10, y + 6)
        self.tip_image = self.shapes.card(wide + 20, high + 12, 8, "side", mix("line", "quiet", .5))
        self.canvas.tag_lower(self.canvas.create_image(x, y, image=self.tip_image, anchor="nw", tags="tip"), first)

    # ----- Things to draw -----

    def mark(self):
        """A place in the order of drawing. A card can be put under everything that comes after it."""
        return self.canvas.create_text(0, 0, text="", state="hidden")

    def write(self, x, y, text, style="body", color="text", width=0, anchor="nw", justify="left"):
        """Text from this height down. Returns where it ends."""
        item = self.canvas.create_text(round(x), round(y), text=text, font=FONTS[style], fill=COLORS.get(color, color),
                                       anchor=anchor, width=round(width), justify=justify)
        return self.canvas.bbox(item)[3] - 1 if text else y

    def put(self, x, line, text, style="body", color="text", anchor="w", width=0):
        """One line of text that stands on this height. Returns where it ends on the right (or left, with anchor "e")."""
        font, text = FONTS[style], str(text)
        if width and font.measure(text) > width:
            while text and font.measure(text + "\u2026") > width:
                text = text[:-1]
            text = text.rstrip() + "\u2026"
        self.canvas.create_text(round(x), round(line) - font.metrics("ascent"), text=text, font=font, fill=COLORS.get(color, color),
                                anchor={"w": "nw", "e": "ne", "center": "n"}[anchor])
        long = font.measure(text)
        return x + long if anchor == "w" else x - long if anchor == "e" else x + long / 2

    def image(self, x, y, image, anchor="nw"):
        self.used.append(image)  # Python would throw away a picture that nobody holds.
        return self.canvas.create_image(round(x), round(y), image=image, anchor=anchor)

    def card(self, x, y, width, height, radius=12, fill="panel", border=None, thick=1, under=None):
        item = self.image(x, y, self.shapes.card(width, height, radius, fill, border, thick))
        if under:
            self.canvas.tag_lower(item, under)
        return item

    def line(self, x1, y1, x2, y2, color="line", width=1):
        return self.canvas.create_line(round(x1), round(y1), round(x2), round(y2), fill=COLORS.get(color, color), width=width)

    def icon(self, x, y, name, color="quiet", size=22):
        return self.image(x, y, self.shapes.icon(name, COLORS.get(color, color), size))

    def picture(self, x, y, kind, name, size, radius=None, dark=False, high=None, tip=None, anchor="nw"):
        """A picture from Riot. An empty shape stands there until it is loaded."""
        high = high or size
        if radius is None:
            radius = size / 2 if kind == "champion" else 0 if kind in ("rune", "art", "rank") else max(4, size // 6)
        empty = self.shapes.card(size, high, 1 if kind in ("art", "rank") else radius or size / 2,
                                 None if kind in ("art", "rank") else "raised", None)
        item = self.image(x, y, empty, anchor)
        found = self.app.pictures.get(self.canvas, item, kind, name, size, high, radius, dark)
        if found:
            self.used.append(found)
            self.canvas.itemconfig(item, image=found)
        if tip:
            self.area(x, y, x + size, y + high, tip=tip)
        return item

    def area(self, x1, y1, x2, y2, name=None, command=None, images=(), tip=None, below=None):
        """Make a part of the page react to the mouse. images: [(item, usual picture, picture under the mouse)].

        The newest area wins. "below" puts it under all areas from that number on.
        """
        for _, normal, lit in images:
            self.used += [normal, lit]
        self.areas.insert(len(self.areas) if below is None else below, Area((x1, y1, x2, y2), name, command, images, tip))

    def button_card(self, x, y, width, height, name, command, radius=12, fill="panel", border=None, thick=1, lit=None,
                    lit_border=None, under=None, tip=None, below=None):
        """A card you can click. It gets lighter under the mouse."""
        lit = lit or (tuple(mix(f, "chosen", .35) for f in fill) if isinstance(fill, tuple) else mix(fill or "back", "chosen", .35))
        item = self.card(x, y, width, height, radius, fill, border, thick, under)
        self.area(x, y, x + width, y + height, name, command, tip=tip, below=below, images=[
            (item, self.shapes.card(width, height, radius, fill, border, thick),
             self.shapes.card(width, height, radius, lit, lit_border or border, thick))])
        return item

    def button(self, x, y, text, command, kind="plain", icon=None, anchor="w", high=36):
        """Returns where the button ends on the right (or left, with anchor "e")."""
        fill, lit, color = BUTTONS[kind]
        width = FONTS["strong"].measure(text) + (30 if not icon else 54)
        left = x - width if anchor == "e" else x
        self.button_card(left, y, width, high, text, command, 8, fill, lit=lit)
        if icon:
            self.icon(left + 13, y + high / 2 - 8, icon, color, 16)
        self.put(left + (15 if not icon else 38), y + high / 2 + 5, text, "strong", color)
        return left if anchor == "e" else left + width

    def chips(self, x, y, options, chosen, command, anchor="w", high=34):
        """Small buttons in a row, of which one is chosen: [(text, value) or (text, value, icon), ...]. Returns where the row ends."""
        wide = [FONTS["strong"].measure(text) + (26 if len(more) < 2 else 50) for text, *more in options]
        total = sum(wide) + 6
        left = x - total if anchor == "e" else x
        self.card(left, y, total, high, 9, "panel")
        place = left + 3
        for (text, value, *icon), width in zip(options, wide):
            on = value == chosen
            self.button_card(place, y + 3, width, high - 6, text, None if on else lambda v=value: command(v), 7,
                             "chosen" if on else "panel", lit="chosen" if on else "raised")
            if icon:
                self.icon(place + 12, y + high / 2 - 8, icon[0], "gold" if on else "quiet", 16)
            self.put(place + width / 2 + (12 if icon else 0), y + high / 2 + 5, text, "strong", "text" if on else "quiet", "center")
            place += width
        return left if anchor == "e" else left + total

    def switch(self, x, y, text, on, command):
        """A small on/off switch with its text."""
        self.card(x, y, 32, 18, 9, "gold" if on else "raised", None if on else "line")
        self.card(x + (16 if on else 2), y + 2, 14, 14, 7, "back" if on else "quiet")
        end = self.put(x + 42, y + 13, text, "small", "text" if on else "quiet")
        self.area(x - 4, y - 5, end + 4, y + 23, text, command)
        return end

    def bar(self, x, y, width, high, share, color, back="raised", from_right=False):
        """A bar that is filled as far as the share says."""
        if back:
            self.card(x, y, width, high, high / 2, back)
        long = max(high, round(width * max(0, min(1, share)))) if share > 0 else 0
        if long:
            self.card(x + width - long if from_right else x, y, long, high, high / 2, color)

    def ring(self, x, y, size, shares, text=None, style="number", thick=5):
        """A circle that is filled as far as the shares say, with text in the middle. x and y are the middle."""
        self.image(x - size / 2, y - size / 2, self.shapes.ring(size, [(s, COLORS.get(c, c)) for s, c in shares], thick))
        if text is not None:
            font = FONTS[style]
            self.put(x, y + font.metrics("ascent") * .33, text, style, "text", "center")

    def champion(self, x, y, key, size, level=None, ring=None, dark=False, tip=None):
        """A round champion picture, if you want with a colored ring and the level."""
        if ring:
            self.card(x - 3, y - 3, size + 6, size + 6, size / 2 + 3, None, ring, 2)
        self.picture(x, y, "champion", key, size, dark=dark, tip=tip)
        if level:
            high = 20 if size < 60 else 24
            self.card(x + size - high + 4, y + size - high + 3, high, high, high / 2, "side", ring or "line", 1)
            self.put(x + size - high / 2 + 4, y + size - high / 2 + 7, level, "tiny strong", "text", "center")

    def height_of(self, text, style, width):
        """How high a text gets when it is as wide as this."""
        item = self.canvas.create_text(0, 0, text=text, font=FONTS[style], width=round(width), anchor="nw")
        box = self.canvas.bbox(item)
        self.canvas.delete(item)
        return box[3] - box[1] - 2

    def column(self, most=1290):
        """Where the content starts and how wide it is. In a very wide window it stays in the middle."""
        wide = min(most, self.width - 2 * MARGIN)
        return round((self.width - wide) / 2), wide

    def nothing(self, icon, title, text, button=None):
        """What an empty page says: what will be here, and what to do for it. button: (text, command)."""
        middle, y = self.width / 2, max(110, self.height * .27)
        self.card(middle - 42, y, 84, 84, 42, "panel")
        self.icon(middle - 11, y + 31, icon, "title", 22)
        end = self.write(middle, y + 106, title, "head", "text", min(560, self.width - 80), "n", "center")
        end = self.write(middle, end + 4, text, "body", "quiet", min(520, self.width - 80), "n", "center")
        if button:
            wide = FONTS["strong"].measure(button[0]) + 30
            self.button(middle - wide / 2, end + 22, *button)
            end += 58
        return end

    # ----- Reading what is on the page, for tests -----

    def words(self):
        """All texts on the page, from top to bottom."""
        found = [(self.canvas.coords(i)[1], self.canvas.coords(i)[0], self.canvas.itemcget(i, "text"))
                 for i in self.canvas.find_all() if self.canvas.type(i) == "text"]
        return [text for _, _, text in sorted(found) if text]


class Field:
    """A field to type in. It keeps what was typed when the page is drawn again."""

    def __init__(self, board, hint="", secret=False, changed=None, enter=None):
        self.board, self.hint, self.secret, self.changed = board, hint, secret, changed
        self.placed, self.empty, self.last = False, True, ""
        self.entry = tk.Entry(board.canvas, relief="flat", bd=0, highlightthickness=0, bg=COLORS["raised"], fg=COLORS["quiet"],
                              insertbackground=COLORS["text"], selectbackground=COLORS["chosen"], selectforeground=COLORS["text"],
                              font=FONTS["body"])
        self.item = board.canvas.create_window(0, 0, window=self.entry, anchor="w", tags="keep", state="hidden")
        board.fields.append(self)
        self.entry.insert(0, hint)
        self.entry.bind("<FocusIn>", self.first_place)
        self.entry.bind("<ButtonRelease-1>", self.first_place)
        self.entry.bind("<FocusOut>", self.go)
        self.entry.bind("<KeyPress>", lambda e: self.come() if e.char and e.char.isprintable() else None)
        self.entry.bind("<KeyRelease>", self.typed)
        self.entry.bind("<<Paste>>", self.pasted)
        if enter:
            self.entry.bind("<Return>", lambda e: enter())

    def first_place(self, event=None):
        """The hint stays until you type, but it can not be changed."""
        if self.empty:
            self.entry.selection_clear()
            self.entry.icursor(0)

    def come(self):
        """Take the hint away, because something is typed."""
        if self.empty:
            self.entry.delete(0, "end")
            self.entry.config(fg=COLORS["text"], show="\u2022" if self.secret else "")
            self.empty = False

    def go(self, event=None):
        """Show the hint again when the field is empty."""
        if not self.empty and not self.entry.get():
            self.empty = True
            self.entry.config(fg=COLORS["quiet"], show="")
            self.entry.insert(0, self.hint)
            self.entry.icursor(0)

    def pasted(self, event):
        self.come()
        self.entry.after_idle(self.typed)

    def typed(self, event=None):
        if not self.empty and not self.entry.get():
            self.go()
        if self.changed and self.get() != self.last:
            self.last = self.get()
            self.changed()

    def get(self):
        return "" if self.empty else self.entry.get().strip()

    def set(self, text):
        self.last = text
        self.come()
        self.entry.delete(0, "end")
        self.entry.insert(0, text)
        if not text:
            self.go()

    def place(self, x, y, width, high=36, icon=None):
        """Show the field at this place of the page."""
        self.placed = True
        self.board.card(x, y, width, high, 9, "raised", "line")
        if icon:
            self.board.icon(x + 12, y + high / 2 - 8, icon, "quiet", 16)
        left = 38 if icon else 14
        self.board.canvas.coords(self.item, x + left, y + high / 2)
        self.board.canvas.itemconfig(self.item, width=width - left - 12, height=high - 10, state="normal")
        self.board.canvas.tag_raise(self.item)

    def hide(self):
        self.board.canvas.itemconfig(self.item, state="hidden")

    def focus(self):
        self.entry.focus_set()
