"""What Champ select and In match show while nothing happens: your champions, so you can look at their builds."""

from champ_select import ROLES
from parts import MARGIN

ART = 640


def paint(b, app, title, text, button):
    """button: (text, command)."""
    x, wide = b.column()
    mains = {role: [k for k in app.settings["mains"][role] if k in app.champions] for role in ROLES}
    played = [g["champion"] for g in app.games[:20] if g["champion"] in app.champions]
    chosen = [k for keys in mains.values() for k in keys]
    favorite = max(sorted(set(played)), key=played.count) if played else chosen[0] if chosen else "ahri"
    if favorite in app.champions:
        b.picture(b.width - ART, 0, "art", favorite, ART, high=240)
    b.put(x, 62, title, "hero")
    y = b.write(x, 78, text, "body", "quiet", 470) + 16
    b.button(x, y, *button, kind="gold")
    y = max(y + 36, 190) + 34
    b.put(x, y + 14, "While you wait", "page")
    if not chosen:
        y = b.write(x, y + 28, "Choose the champions you play. Then you find their builds here, and the app suggests them in champ select.",
                    "body", "quiet", wide) + 14
        b.button(x, y, "Choose your champions", lambda: app.go("champions"), "plain", "champions")
        return y + 36 + MARGIN
    y = b.write(x, y + 26, "Click one of your champions to see its builds.", "body", "quiet", wide) + 16
    size, step = 56, 84
    across = max(1, int((wide - 110) // step))
    for role, keys in mains.items():
        if not keys:
            continue
        b.line(x, y, x + wide, y)
        b.put(x, y + 47, role, "name", "title")
        for n, key in enumerate(keys):
            left, top = x + 110 + step * (n % across), y + 16 + 86 * (n // across)
            name = app.champions[key]["name"]
            frame = b.image(left - 4, top - 4, b.shapes.card(size + 8, size + 8, size / 2 + 4, None, "back", 2))
            b.champion(left, top, key, size)
            b.put(left + size / 2, top + size + 17, name, "tiny", "quiet", "center", 80)
            b.area(left - 8, top - 6, left + size + 8, top + size + 22, f"{name}, {role}", lambda k=key, r=role: show_build(app, k, r), images=[
                (frame, b.shapes.card(size + 8, size + 8, size / 2 + 4, None, "back", 2),
                 b.shapes.card(size + 8, size + 8, size / 2 + 4, None, "gold", 2))], tip=f"{name}, {role}: see the builds")
        y += 30 + 86 * ((len(keys) - 1) // across + 1)
    return y + MARGIN


def show_build(app, key, role):
    app.pages["builds"].show(key, role)
    app.go("builds")
