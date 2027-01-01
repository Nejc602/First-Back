"""Makes screenshots of the installer and of every page on Windows, to see how everything looks there. GitHub runs this only for the
branch "windows-build", and puts the pictures into the branch "pictures-of-the-test". Remove that branch after looking at them.

python installer/pictures.py setup OUT_FOLDER_OF_BUILD_PY
python installer/pictures.py pages OUT_FOLDER_OF_BUILD_PY NAME      (with the Python of First Back, and Pillow in OUT/pil)
"""

import ctypes
import subprocess
import sys
import time
from pathlib import Path

WHAT, OUT, SHOTS = sys.argv[1], Path(sys.argv[2]).resolve(), Path("pictures").resolve()
SHOTS.mkdir(exist_ok=True)
if WHAT == "pages":
    sys.path[:0] = [str(OUT / "app"), str(OUT / "pil")]
from PIL import ImageGrab  # noqa: E402


def setup():
    """Click through the installer with the Enter key, as a friend would."""
    def enter():
        ctypes.windll.user32.keybd_event(0x0D, 0, 0, 0)
        time.sleep(.05)
        ctypes.windll.user32.keybd_event(0x0D, 0, 2, 0)

    for language in ("en",):
        installer = subprocess.Popen([OUT / "First-Back-Setup.exe", f"/LANG={language}"])
        for number, seconds in ((1, 5), (2, 9), (3, 9)):
            time.sleep(seconds)
            ImageGrab.grab().save(SHOTS / f"setup {language} {number}.png")
            if number < 3:
                enter()
        subprocess.run(["taskkill", "/IM", "pythonw.exe", "/F"], capture_output=True)
        installer.wait(20)


def pages():
    """Open every page with the sample match."""
    import tkinter as tk

    import desktop
    import first_back

    desktop.own_program()
    window = tk.Tk()
    log = first_back.start_error_log(window)
    app = first_back.App(window)
    window.attributes("-topmost", True)

    def pump(seconds):
        end = time.time() + seconds
        while time.time() < end:
            window.update()
            time.sleep(.005)

    def shot(name):
        pump(.9)
        x, y = window.winfo_rootx(), window.winfo_rooty()
        ImageGrab.grab((x, y, x + window.winfo_width(), y + window.winfo_height())).save(SHOTS / f"{sys.argv[3]} {name}.png")

    while not app.champions:
        pump(.1)
    pump(3)
    app.toggle_sample()
    pump(4)
    for name, page in app.pages.items():
        app.go(name)
        pump(3)
        shot(name)
        if name == "history":
            for part in ("numbers", "moments", "replay"):
                page.choose(part)
                pump(.5)
                page.board.go_to(60)
                shot(f"history {part}")
            page.choose("review")
            app.share(app.shown_games[0])
            pump(3)
            app.shared_game.take(app.shared_game.copy)
            shot("share")
            assert app.shared_game.note[1] == "win", app.shared_game.note
            import share
            from PIL import Image
            wide, high, data = share.pixels_of(app.shared_game.board.canvas)
            file = SHOTS / f"{sys.argv[3]} shared picture.png"
            file.write_bytes(share.as_png(wide, high, data))
            assert len(set(Image.open(file).convert("RGB").getdata())) > 200, "the picture is empty"
            copied = ImageGrab.grabclipboard()
            assert copied and copied.size == (wide, high), copied
            app.shared_game.close()
        if name == "champions":
            page.show_news()
            shot("settings")
    app.updates.state, app.updates.found = "new", {"version": "9.9", "news": ["Made up"]}
    app.go("select")
    shot("update")
    app.close()
    log.close()
    assert "Traceback" not in first_back.LOG_FILE.read_text(encoding="utf-8"), first_back.LOG_FILE.read_text(encoding="utf-8")


{"setup": setup, "pages": pages}[WHAT]()
