"""Puts First Back together for Windows. GitHub runs this for every new version, see .github/workflows/release.yml.

Usage: python installer/build.py PYTHON_FOLDER OUT_FOLDER
Makes in OUT_FOLDER:
  python       Python without the parts that First Back does not use, so nobody has to install it
  app          the files of the app
  update.zip   the same files, for everybody who has the app already
  update.json  what the app reads to find out that there is a new version
  news.md      the text of the release on GitHub
"""

import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import updates  # noqa: E402

NOT_NEEDED = ("Doc", "include", "libs", "Scripts", "Tools", "__install__.json", "python3t.dll", "Lib/site-packages", "Lib/ensurepip",
              "Lib/idlelib", "Lib/turtledemo", "Lib/pydoc_data", "Lib/profiling", "Lib/venv", "Lib/test")
SETUP = f"{updates.PAGE}/latest/download/First-Back-Setup.exe"


def app_files():
    """The files of the app, written the way update.zip has them."""
    found = sorted([*ROOT.glob("*.py"), ROOT / "first_back.ico", *(ROOT / "fonts").iterdir()])
    names = {file.relative_to(ROOT).as_posix(): file for file in found}
    for name in names:
        if not updates.PART_OF_APP.fullmatch(name):
            sys.exit(f"The app would not take this file: {name}")
    return names


def main(python, out):
    out.mkdir(parents=True, exist_ok=True)
    shutil.copytree(python, out / "python", dirs_exist_ok=True)
    for name in NOT_NEEDED:
        place = out / "python" / name
        shutil.rmtree(place) if place.is_dir() else place.unlink(missing_ok=True)

    names = app_files()
    with zipfile.ZipFile(out / "update.zip", "w", zipfile.ZIP_DEFLATED, compresslevel=9) as pack:
        for name, file in names.items():
            place = out / "app" / name
            place.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file, place)
            pack.writestr(zipfile.ZipInfo(name), file.read_bytes(), zipfile.ZIP_DEFLATED)
    data = (out / "update.zip").read_bytes()
    (out / "update.json").write_text(json.dumps({"version": updates.VERSION, "size": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                                                 "news": updates.NEWS}, indent=2), encoding="utf-8")
    news = "\n".join(f"- {text}" for text in updates.NEWS)
    (out / "news.md").write_text(
        f"{news}\n\n**New here?** Download [First-Back-Setup.exe]({SETUP}) and open it. Windows may say that it does not know the file: click "
        "**More info**, then **Run anyway**.\n\n**You have First Back already?** Click the gold **Update** button in its menu.\n\n"
        "First Back isn't endorsed by Riot Games.\n", encoding="utf-8")
    print(f"First Back {updates.VERSION}: {len(names)} files, update.zip has {len(data):,} bytes")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
