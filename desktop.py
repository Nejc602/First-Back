"""Makes the app feel like a normal Windows program.

Only one window at a time, its own icon in the taskbar, and an icon on the desktop that starts the app without VS Code
and without a black terminal window. Also a text about problems that can be sent to somebody.
"""

import platform
import subprocess
import sys
import threading
from pathlib import Path

FOLDER = Path(__file__).resolve().parent
ICON = FOLDER / "first_back.ico"
TITLE = "First Back"
OLD_TITLE = "League item helper"
WINDOWS = sys.platform == "win32"


def already_open():
    """True when the app is open already. Its window comes to the front, so there is never a second one."""
    if not WINDOWS:
        return False
    try:
        import ctypes
        user32 = ctypes.windll.user32
        user32.FindWindowW.restype = ctypes.c_void_p
        found = user32.FindWindowW("TkTopLevel", TITLE)
        if not found:
            return False
        window = ctypes.c_void_p(found)
        user32.ShowWindow(window, 9)  # Open it again if it was made small.
        user32.SetForegroundWindow(window)
        return True
    except (AttributeError, OSError):
        return False


def own_program():
    """Tell Windows that this is its own program and not just Python. Call it before the window is made."""
    if WINDOWS:
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("First.Back")
            ctypes.windll.kernel32.CreateMutexW(None, False, "First.Back")  # So the uninstaller sees that the app is open.
        except (AttributeError, OSError):
            pass  # The taskbar then shows the icon of Python.


def show_icon(window):
    """Give the window its icon."""
    if WINDOWS and ICON.exists():
        try:
            window.iconbitmap(default=str(ICON))
        except Exception:  # Tk's own error. Without the icon everything still works.
            pass


def shortcut_script(python, rename=False):
    """The Windows PowerShell commands that make the icon on the desktop. With rename an icon with the old name gets the new one."""
    def quoted(text):
        return "'" + str(text).replace("'", "''") + "'"
    return "; ".join((
        "$ErrorActionPreference = 'Stop'",
        "$place = [Environment]::GetFolderPath('Desktop')",
        *((f"$old = Join-Path $place {quoted(OLD_TITLE + '.lnk')}",
           "if (-not (Test-Path -LiteralPath $old)) { exit }",
           f"if (-not (Test-Path -LiteralPath (Join-Path $place {quoted(TITLE + '.lnk')}))) "
           f"{{ Rename-Item -LiteralPath $old -NewName {quoted(TITLE + '.lnk')} }}") if rename else ()),
        f"$link = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $place {quoted(TITLE + '.lnk')}))",
        f"$link.TargetPath = {quoted(python)}",
        f"$link.Arguments = {quoted(chr(34) + str(FOLDER / 'first_back.py') + chr(34))}",
        f"$link.WorkingDirectory = {quoted(FOLDER)}",
        f"$link.IconLocation = {quoted(ICON)}",
        "$link.Save()"))


def rename_icon():
    """The app had another name before. Its icon on the desktop gets the new one, in the background."""
    if WINDOWS:
        threading.Thread(target=put_on_desktop, args=(True,), daemon=True).start()


def problem_report(log, version, tk_version):
    """What somebody needs to know to fix a problem: the versions and the end of the error log. Without names and without the key."""
    try:
        told = log.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        told = ""
    starts = [part for part in ("\n" + told).split("\nStarted ") if part.strip()]
    told = "\n".join(f"Started {part.strip()}" for part in starts[-3:])[-6000:] or "Nothing was written."
    home = str(Path.home())
    return (f"{TITLE} {version}, {platform.system()} {platform.release()} ({platform.version()}), Python {platform.python_version()}, "
            f"Tk {tk_version}\n\n{told}").replace(home, "~").replace(home.replace("\\", "/"), "~")


def tell(text):
    """A small Windows message for the case that the window itself cannot open."""
    if WINDOWS:
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, text, TITLE, 0x10)
        except (AttributeError, OSError):
            pass


def put_on_desktop(rename=False):
    """Make an icon on the desktop that starts the app. Returns what happened, in words."""
    if not WINDOWS:
        return "This works only on Windows."
    python = Path(sys.executable)
    quiet = python.with_name("pythonw.exe")  # The same Python, but without a black window.
    try:
        subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                        shortcut_script(quiet if quiet.exists() else python, rename)],
                       check=True, capture_output=True, timeout=60, creationflags=subprocess.CREATE_NO_WINDOW)
    except subprocess.CalledProcessError as error:
        return f"That did not work: {error.stderr.decode(errors='replace').strip()[:200]}"
    except (OSError, subprocess.SubprocessError) as error:
        return f"That did not work: {error}"
    return f"Done. From now on, double-click \"{TITLE}\" on your desktop."
