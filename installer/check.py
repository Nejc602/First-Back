"""Checks a new version on a clean Windows PC before anybody gets it. GitHub runs this, see .github/workflows/release.yml.

python installer/check.py new OUT_FOLDER_OF_BUILD_PY [FOLDER_TO_INSTALL_TO]
  Does what a friend does: installs First Back, starts it from the desktop, starts it a second time, updates it with one click to a
  made-up version, gets an update that is broken, installs it again on top, and removes it. The games have to stay all the time.
python installer/check.py out OUT_FOLDER_OF_BUILD_PY
  After a version went out: downloads the installer from the public link, and lets an older First Back update itself from GitHub.
Screenshots go into the folder "pictures".
"""

import ctypes
import hashlib
import http.server
import io
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import zipfile
from ctypes import wintypes
from pathlib import Path

from PIL import ImageGrab

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import updates  # noqa: E402

WHAT, OUT, SHOTS = sys.argv[1], Path(sys.argv[2]).resolve(), Path("pictures").resolve()
HOME = Path(sys.argv[3]) if len(sys.argv) > 3 else Path(os.environ["LOCALAPPDATA"]) / "Programs" / "First Back"
APP, PYTHON, SETUP = HOME / "app", HOME / "python" / "pythonw.exe", OUT / "First-Back-Setup.exe"
DESKTOP = Path(subprocess.check_output(["powershell", "-NoProfile", "-Command", "[Environment]::GetFolderPath('Desktop')"], text=True).strip())
LINK = DESKTOP / "First Back.lnk"
TOLD = OUT / "told.txt"
BEGAN = time.time()
user32 = ctypes.windll.user32
user32.FindWindowW.restype = wintypes.HWND

# Starts the app, maybe with another place for updates, and clicks on the gold button.
CLICKER = r'''
import sys
sys.path.insert(0, r"{app}")
import first_back, updates
updates.FIRST_LOOK = 1
{places}
real, clicked = first_back.App.show_results, []
def show_results(self):
    real(self)
    button = next((a for a in self.menu.areas if a.command and (a.name or "").startswith("Update to")), None)
    if button and not clicked:
        clicked.append(1)
        button.command()
    elif self.updates.state == "failed":
        open(r"{told}", "w").write(self.updates.note)
        self.close()
first_back.App.show_results = show_results
first_back.main()
'''


def say(text):
    print(f"[{time.time() - BEGAN:6.1f} s] {text}", flush=True)


def window():
    return user32.FindWindowW("TkTopLevel", "First Back")


def owner(handle):
    number = wintypes.DWORD()
    user32.GetWindowThreadProcessId(handle, ctypes.byref(number))
    return number.value


def wait(check, seconds, what):
    end = time.time() + seconds
    while time.time() < end:
        found = check()
        if found:
            return found
        time.sleep(.1)
    shot("problem")
    log = APP / "error_log.txt"
    print(log.read_text(encoding="utf-8")[-5000:] if log.exists() else "no error log")
    sys.exit(f"This did not happen in {seconds} seconds: {what}")


def shot(name):
    SHOTS.mkdir(parents=True, exist_ok=True)
    ImageGrab.grab().save(SHOTS / f"{name}.png")


def close():
    user32.PostMessageW(window(), 0x10, 0, 0)
    wait(lambda: not window(), 20, "the window closes")
    time.sleep(1)


def no_errors():
    log = (APP / "error_log.txt").read_text(encoding="utf-8")
    assert "Traceback" not in log, log


def setup(*more):
    subprocess.run([SETUP, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", f"/DIR={HOME}", *more], check=True, timeout=300)


def version():
    return re.search(r'^VERSION = "([\d.]+)"', (APP / "updates.py").read_text(encoding="utf-8"), re.M).group(1)


def renumber(data, number):
    return re.sub(rb'^VERSION = "[\d.]+"', b'VERSION = "%s"' % number.encode(), data, flags=re.M)


def package(number, folder, change=None):
    """An update that has another number, and maybe a mistake in it."""
    pack = io.BytesIO()
    with zipfile.ZipFile(OUT / "update.zip") as real, zipfile.ZipFile(pack, "w", zipfile.ZIP_DEFLATED) as made:
        for name in real.namelist():
            data = real.read(name)
            if name == "updates.py":
                data = renumber(data, number)
            if change and name == change[0]:
                assert change[1] in data
                data = data.replace(change[1], change[2])
            made.writestr(name, data)
    data = pack.getvalue()
    (folder / f"{number}.zip").write_bytes(data)
    (folder / "update.json").write_text(json.dumps({"version": number, "size": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                                                    "news": ["Made up"]}))


def click_update(places=""):
    TOLD.unlink(missing_ok=True)
    script = OUT / "clicker.py"
    script.write_text(CLICKER.format(app=APP, places=places, told=TOLD), encoding="utf-8")
    subprocess.run([PYTHON, "-E", "-s", script], timeout=180)


def remove():
    subprocess.run([next(HOME.glob("unins*.exe")), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"], check=True, timeout=120)
    wait(lambda: not PYTHON.exists() and not LINK.exists(), 60, "it is removed")
    time.sleep(2)
    left = sorted(p.relative_to(HOME).as_posix() for p in HOME.rglob("*") if p.is_file())
    assert not any(name.endswith((".py", ".exe", ".dll")) for name in left), left
    return left


def check_new():
    setup()
    say(f"installed: {sum(p.stat().st_size for p in HOME.rglob('*') if p.is_file()) / 1e6:.0f} MB, setup file {SETUP.stat().st_size / 1e6:.1f} MB")
    assert LINK.exists() and PYTHON.exists()
    assert (Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/First Back.lnk").exists()
    done = subprocess.run([PYTHON, "-E", "-s", APP / "first_back.py", "--try", APP], capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stderr
    say("every page opens")
    (APP / "error_log.txt").unlink()

    begin = time.time()
    os.startfile(LINK)
    first = owner(wait(window, 40, "the window opens from the desktop"))
    say(f"opened from the desktop in {time.time() - begin:.1f} s")
    wait(lambda: (APP / "items_cache.json").exists(), 40, "champions and items are loaded from Riot")
    time.sleep(8)
    shot("1 first start")
    os.startfile(LINK)
    time.sleep(5)
    assert owner(window()) == first, "a second window opened"
    say("only one window at a time")
    close()
    no_errors()
    (APP / "match_history.json").write_text('{"format": 0, "games": []}', encoding="utf-8")

    serve, now = OUT / "serve", version()
    serve.mkdir(exist_ok=True)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), lambda *a: http.server.SimpleHTTPRequestHandler(*a, directory=str(serve)))
    http.server.SimpleHTTPRequestHandler.log_message = lambda *a: None
    threading.Thread(target=server.serve_forever, daemon=True).start()
    places = "updates.NEWEST, updates.FILES = '{0}/update.json', '{0}/{{}}.zip'".format(f"http://127.0.0.1:{server.server_port}")

    package("99.0", serve)
    begin = time.time()
    click_update(places)
    wait(window, 40, "the new version opens by itself")
    say(f"updated from {now} to {version()} with one click in {time.time() - begin:.1f} s, with starting the app twice")
    assert version() == "99.0" and owner(window()) != first
    time.sleep(7)
    shot("2 after the update")
    close()
    no_errors()

    package("100.0", serve, ("page_history.py", b"    def paint(self, b):",
                             b"    def paint(self, b):\n        raise RuntimeError('made up')\n\n    def other(self, b):"))
    click_update(places)
    assert version() == "99.0" and not window() and "nothing was changed" in TOLD.read_text(), TOLD.read_text()
    say(f"a broken update changes nothing: {TOLD.read_text()}")

    os.startfile(LINK)
    wait(window, 40, "the app still opens")
    setup("/FORCECLOSEAPPLICATIONS")
    assert version() == now
    say("installed again on top while it was open")
    os.startfile(LINK)
    wait(window, 40, "the app opens after it was installed again")
    time.sleep(4)
    close()

    left = remove()
    assert "app/settings.json" in left and "app/match_history.json" in left, left
    say(f"removed, and the games are still here: {', '.join(left)}")


def check_out():
    newest, link = json.loads((OUT / "update.json").read_text(encoding="utf-8")), f"{updates.PAGE}/latest/download/"

    def is_out():
        with urllib.request.urlopen(link + "update.json", timeout=30) as reply:
            return json.load(reply) == newest
    wait(is_out, 120, "GitHub shows the new version")
    shutil.rmtree(HOME, ignore_errors=True)  # A PC that never had First Back.
    built = SETUP.read_bytes()
    with urllib.request.urlopen(link + "First-Back-Setup.exe", timeout=120) as reply:
        assert reply.read() == built, "The public link gives another file."
    setup()
    place = APP / "updates.py"
    place.write_bytes(renumber(place.read_bytes(), "0.1"))
    begin = time.time()
    click_update()
    wait(window, 40, "the new version opens by itself")
    assert version() == newest["version"] and place.read_bytes() == (ROOT / "updates.py").read_bytes()
    say(f"installed from the public link, and updated itself from 0.1 to {version()} from GitHub in {time.time() - begin:.1f} s")
    time.sleep(5)
    shot("3 updated from GitHub")
    close()
    no_errors()
    remove()


{"new": check_new, "out": check_out}[WHAT]()
