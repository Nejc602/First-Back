"""What a new patch changed: champions and items, from Riot's Data Dragon, next to the patch before.

Data Dragon has the basic numbers of champions, the cooldowns, costs and ranges of abilities, and the prices and stats of items. It does
not have the damage of abilities, so for that the page has a button to Riot's own patch notes. The result is worked out once per patch
and kept in patch_changes.json.
"""

import html
import json
import re
import threading
from pathlib import Path

import real_games
from match_history import write_file

SAVE_FILE = Path(__file__).resolve().parent / "patch_changes.json"
FORMAT = 1
NOTES = "https://www.leagueoflegends.com/en-us/news/tags/patch-notes/"
STATS = {"hp": "Health", "mp": "Mana", "movespeed": "Move speed", "armor": "Armor", "spellblock": "Magic resist", "attackrange": "Attack range",
         "hpregen": "Health regeneration", "mpregen": "Mana regeneration", "attackdamage": "Attack damage", "attackspeed": "Attack speed"}
KEYS = "QWER"


def plain(number):
    return f"{number:g}" if isinstance(number, (int, float)) else str(number)


def steps(values):
    """[9, 8, 7] as "9 / 8 / 7", and [5, 5, 5] as "5"."""
    return " / ".join(plain(v) for v in (values if len(set(values)) > 1 else values[:1]))


def total(values):
    return sum(values) / len(values) if values else 0


def champion_changes(old, new):
    """[(what, before, now, 1 better or -1 worse or 0), ...]"""
    found = []
    for part, name in STATS.items():
        for key, words in ((part, name), (part + "perlevel", name + " per level")):
            a, b = old["stats"].get(key), new["stats"].get(key)
            if None not in (a, b) and a != b:
                found.append((words, plain(a), plain(b), 1 if b > a else -1))
    for key, a, b in zip(KEYS, old["spells"], new["spells"]):
        for part, words, more in (("cooldown", "cooldown", -1), ("cost", "cost", -1), ("range", "range", 1)):
            x, y = a.get(part) or [], b.get(part) or []
            if x and y and x != y and steps(x) != steps(y):
                found.append((f"{key} {words}", steps(x), steps(y), 0 if total(x) == total(y) else more if total(y) > total(x) else -more))
    return found


def item_stats(item):
    """{"Ability Power": "105"} from the text of an item."""
    part = re.search(r"<stats>(.*?)</stats>", item.get("description") or "", re.S)
    return {html.unescape(name).strip(): value for value, name in re.findall(
        r"<(?:attention|ornnBonus)>\s*([\d.]+%?)\s*</(?:attention|ornnBonus)>\s*([^<]+)", part.group(1))} if part else {}


def effect(item):
    text = re.sub(r"<stats>.*?</stats>", "", item.get("description") or "", flags=re.S)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", text)).split())


def number(text):
    return float(text.rstrip("%"))


def item_changes(old, new):
    found, a, b = [], old["gold"]["total"], new["gold"]["total"]
    if a != b:
        found.append(("Price", f"{a:,}", f"{b:,}", 1 if b < a else -1))
    a, b = item_stats(old), item_stats(new)
    for name in dict.fromkeys([*a, *b]):
        x, y = a.get(name, "0"), b.get(name, "0")
        if x != y:
            found.append((name, x, y, 1 if number(y) > number(x) else -1))
    if effect(old) != effect(new):
        found.append(("Effect", "", "its text changed", 0))
    return found


def in_shop(item):
    return item["gold"].get("purchasable") and (item.get("maps") or {}).get("11") and item["gold"]["total"] > 0


def compare(before, now, old_champions, new_champions, old_items, new_items):
    champions = {key.lower(): champion_changes(old_champions[key], new_champions[key]) for key in new_champions if key in old_champions}
    items = {key: item_changes(old_items[key], new_items[key]) for key in new_items
             if key in old_items and in_shop(old_items[key]) and in_shop(new_items[key])}
    here, there = ({k for k, i in some.items() if in_shop(i)} for some in (new_items, old_items))
    return {"format": FORMAT, "patch": now, "before": before, "champions": {k: v for k, v in champions.items() if v},
            "items": {k: v for k, v in items.items() if v}, "new_champions": sorted(k.lower() for k in set(new_champions) - set(old_champions)),
            "new_items": sorted(here - there), "gone_items": sorted(old_items[k]["name"] for k in there - here)}


class Patches:
    """found: what the newest patch changed, or None as long as it is not known. note: why not."""

    def __init__(self, get, page, on_error):
        self.get, self.page, self.on_error, self.stop = get, page, on_error, threading.Event()
        self.found, self.note = None, "Riot's data of both patches is being compared. This takes a few seconds."

    def begin(self, patch):
        """patch: the version of the data the app uses, for example "16.24.1"."""
        threading.Thread(target=self.work, args=(patch,), daemon=True).start()

    def work(self, patch):
        try:
            saved = json.loads(SAVE_FILE.read_text(encoding="utf-8"))
            if saved["format"] == FORMAT and saved["patch"] == patch:
                self.found = saved
                return
        except (OSError, ValueError, KeyError, TypeError):
            pass
        while not self.stop.is_set():
            try:
                versions = self.get(f"{self.page}/api/versions.json")
                now = real_games.short_patch(patch)
                before = next((v for v in versions[versions.index(patch) if patch in versions else 0:] if real_games.short_patch(v) != now), None)
                if not before:
                    self.note = "Riot's list has no patch before this one."
                    return
                data = [self.get(f"{self.page}/cdn/{v}/data/en_US/{name}.json")["data"] for name in ("championFull", "item") for v in (before, patch)]
                self.found = compare(before, patch, *data)
                write_file(SAVE_FILE, json.dumps(self.found))
                return
            except (OSError, ValueError) as error:
                self.note = f"Riot's data could not be loaded ({type(error).__name__}). The app tries again in 5 minutes."
            except Exception as error:
                self.on_error(type(error), error, error.__traceback__)
                self.note = "Riot's data of this patch could not be compared."
                return
            self.stop.wait(300)
