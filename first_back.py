"""First Back, a desktop companion for League of Legends.

Champ select: suggests which of your champions fit and whom to ban, with runes and summoner spells.
In match: what you could build next, how your lane goes, and how strong all ten players are.
Overlay: the same page on top of the game, with a key of your choice.
Builds: the usual builds of every champion, and what real ranked games show once you let the app read some.
My champions: the champions you play in each role.
Post game: opens after every match, with what was important.
Profile: your rank, champions, roles and records.
Match history: scores your finished games, with length and LP, and shows what was good, what was bad and what to improve.
Progress: a report after every 5 games, what got better and what got worse.
How to improve: a plan from your games with one goal at a time. The app checks the goal after every game.
Death map: where, when and by whom you died.
Matchups: your champion against one enemy, from real games.
What to play: which of your champions win, what else could suit you, and when you play best.
New patch: what it changed for your champions and items.
Fireworks: when you reach a new division or a new rank. A quiet screen when you were demoted, or lost several games in a row.
Reads only from the League client and game on this PC, Riot's Data Dragon, and Riot's match data if you add your own key.
It never changes anything in League.
Needs Python 3.9+ and all files of this folder. Nothing else to install. Start this file.
"""

import faulthandler
import json
import queue
import ssl
import sys
import threading
import time
import tkinter as tk
import traceback
import urllib.request
from datetime import datetime
from pathlib import Path
from tkinter import filedialog

import ai_score
import builds
import champ_select
import desktop
import fireworks
import item_logic
import kept_games
import learned
import look
import match_coach
import match_history
import overlay
import patches
import pictures
import profiles
import progress
import real_games
import scout
import share
import shared
import trends
import updates
from death_map import DeathMapPage
from look import COLORS
from page_builds import BuildsPage
from page_champions import ChampionsPage
from page_climb import ClimbPage
from page_history import HistoryPage
from page_improve import ImprovePage
from page_match import MatchPage
from page_matchup import MatchupPage
from page_overlay import OverlayPage
from page_patch import PatchPage
from page_post import PostPage
from page_profile import ProfilePage
from page_progress import ProgressPage
from page_select import SelectPage
from parts import BUTTONS, Board
from samples import make_sample, sample_history

LIVE_URL = "https://127.0.0.1:2999/liveclientdata/allgamedata"
DDRAGON = "https://ddragon.leagueoflegends.com"
CACHE_FILE = Path(__file__).resolve().parent / "items_cache.json"
LOG_FILE = Path(__file__).resolve().parent / "error_log.txt"
SETTINGS_FILE = Path(__file__).resolve().parent / "settings.json"
REFRESH_SECONDS = 3
HISTORY_SECONDS = 60
AFTER_MATCH = (120, 10)  # In the first 120 seconds after a match, look for its result and LP every 10 seconds.
CACHE_FORMAT = 7
MAPS = {11: "Summoner's Rift", 12: "ARAM"}
MENU = 218  # How wide the menu on the left is.
LOADING = "Loading your games..."

# The game uses its own certificate that Windows does not know.
# This relaxed setting is used only for the address on this PC, never the internet.
LOCAL_SSL = ssl.create_default_context()
LOCAL_SSL.check_hostname = False
LOCAL_SSL.verify_mode = ssl.CERT_NONE
# Never send local requests through a proxy.
LOCAL_OPENER = urllib.request.build_opener(
    urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=LOCAL_SSL)
)

DRAGONS = {"Earth": "Mountain", "Fire": "Infernal", "Water": "Ocean", "Air": "Cloud",
           "Hextech": "Hextech", "Chemtech": "Chemtech"}
ROLES = {"TOP": "Top", "JUNGLE": "Jungle", "MIDDLE": "Mid", "BOTTOM": "Bot", "UTILITY": "Support"}


# ---------- Error log ----------

def write_error(kind, value, trace):
    """Save a problem to error_log.txt, so it can be fixed later. The app keeps running."""
    text = "".join(traceback.format_exception(kind, value, trace))
    print(text, file=sys.stderr)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as log:
            log.write(f"\n--- {datetime.now():%d.%m.%Y %H:%M:%S} ---\n{text}")
    except OSError:
        pass


def start_error_log(window):
    """Catch problems everywhere: in the window, in the background and in Python itself."""
    sys.excepthook = write_error
    threading.excepthook = lambda args: write_error(args.exc_type, args.exc_value, args.exc_traceback)
    window.report_callback_exception = write_error
    try:
        if LOG_FILE.exists() and LOG_FILE.stat().st_size > 200_000:
            LOG_FILE.unlink()
        log = open(LOG_FILE, "a", encoding="utf-8")  # Stays open: Python writes here if it crashes completely.
        log.write(f"\nStarted {datetime.now():%d.%m.%Y %H:%M:%S}, Python {sys.version.split()[0]}, Tk {window.tk.call('info', 'patchlevel')}\n")
        log.flush()
        faulthandler.enable(log)
        return log
    except OSError:
        return None


# ---------- Data ----------

def get_json(url):
    with urllib.request.urlopen(url, timeout=10) as reply:
        return json.load(reply)


def load_data():
    """Return {"patch", "items", "champions", "runes"} for the newest patch. Falls back to the saved copy."""
    cached = None
    try:
        saved = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
        if saved.get("format") == CACHE_FORMAT:
            cached = saved
    except (OSError, ValueError, AttributeError):
        pass
    try:
        patch = get_json(f"{DDRAGON}/api/versions.json")[0]
        if cached and cached["patch"] == patch:
            return cached
        base = f"{DDRAGON}/cdn/{patch}/data/en_US"
        data = {
            "format": CACHE_FORMAT, "patch": patch,
            "items": item_logic.prepare_items(get_json(f"{base}/item.json")["data"]),
            "champions": item_logic.prepare_champions(get_json(f"{base}/champion.json")["data"]),
            "runes": item_logic.prepare_runes(get_json(f"{base}/runesReforged.json")),
        }
    except (OSError, ValueError, KeyError, IndexError):
        return cached or {"patch": None, "items": {}, "champions": {}, "runes": {}}
    try:
        CACHE_FILE.write_text(json.dumps(data), encoding="utf-8")
    except OSError:
        pass  # Works without the saved copy, it just downloads again next time.
    return data


def load_settings():
    settings = {"mains": {role: [] for role in champ_select.ROLES}, "league_folder": None,
                "read_games": False, "server": "EU West", "learn": next(iter(real_games.RANKS)), "goal": None, "goals_done": [],
                "compare": None,  # The rank you want to be compared with. None: your own.
                "celebrated": {},  # Your rank in both queues when the app looked the last time. A higher one gets fireworks.
                "paused": None,  # The last game of the losses that already got a break message.
                "version": None,  # The version of the app that ran the last time.
                "scout": True,  # Look up the ranks of the enemies when a match begins.
                "overlay": overlay.usual()}
    try:
        saved = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        settings["league_folder"] = saved.get("league_folder")
        settings["read_games"], settings["version"] = bool(saved.get("read_games")), saved.get("version")
        settings["scout"] = saved.get("scout") is not False
        settings["overlay"] = overlay.read(saved.get("overlay"))
        for key, allowed in (("server", real_games.SERVERS), ("learn", real_games.RANKS)):
            if saved.get(key) in allowed:
                settings[key] = saved[key]
        settings.update(read_choices(saved))
    except (OSError, ValueError, AttributeError, TypeError):
        pass
    if profiles.active:
        settings.update(read_choices(profiles.choices()))
    return settings


def read_choices(saved):
    """What every account has for itself: its champions, goal and rank. Whatever is missing or broken is as in the beginning."""
    settings = {"mains": {role: [] for role in champ_select.ROLES}, "goal": None, "goals_done": [], "compare": None, "celebrated": {}, "paused": None}
    try:
        for role in champ_select.ROLES:
            settings["mains"][role] = [str(c) for c in saved.get("mains", {}).get(role, [])]
        settings["compare"] = saved.get("compare") if saved.get("compare") in real_games.ALL_RANKS else None
        settings["paused"] = saved.get("paused")
        settings["celebrated"] = {mode: str(name) for mode, name in (saved.get("celebrated") or {}).items()}
        goals = [g for g in [saved.get("goal"), *(saved.get("goals_done") or [])]
                 if g and g.get("topic") in match_coach.NAMES and {"limit", "set"} <= set(g)]
        settings["goal"] = goals[0] if goals and goals[0] is saved.get("goal") else None
        settings["goals_done"] = [g for g in goals if g is not settings["goal"]]
    except (OSError, ValueError, AttributeError, TypeError):
        pass
    return settings


def read_live_game():
    """Return the game's data, or None when no match is ready."""
    try:
        with LOCAL_OPENER.open(LIVE_URL, timeout=3) as reply:
            data = json.load(reply)
    except (OSError, ValueError):
        return None
    return data if data.get("allPlayers") else None


def champion_key(player):
    """The champion's internal name, which is the same in every game language."""
    raw = player.get("rawChampionName") or ""
    if raw:
        return raw.rsplit("_", 1)[-1]
    return player.get("championName", "")


def count_dragons(data):
    """Return {team: [dragon names]} from the match's event list."""
    teams = {}
    for p in data["allPlayers"]:
        for name in (p.get("riotId"), p.get("riotIdGameName"), p.get("summonerName")):
            if name:
                teams[name] = p.get("team")
                teams.setdefault(name.split("#")[0], p.get("team"))
    dragons = {}
    for event in (data.get("events") or {}).get("Events") or []:
        kind = DRAGONS.get(event.get("DragonType"))
        team = teams.get(event.get("KillerName"))
        if event.get("EventName") == "DragonKill" and kind and team:
            dragons.setdefault(team, []).append(kind)
    return dragons


def killed_by(data, names):
    """{champion: how often this enemy killed you in the running match}."""
    champions, found = {}, {}
    for p in data["allPlayers"]:
        for name in (p.get("riotId"), p.get("riotIdGameName"), p.get("summonerName")):
            if name:
                champions[name] = champions[name.split("#")[0]] = champion_key(p).lower()
    mine = names | {name.split("#")[0] for name in names}
    for event in (data.get("events") or {}).get("Events") or []:
        if event.get("EventName") == "ChampionKill" and event.get("VictimName") in mine and event.get("KillerName") in champions:
            key = champions[event["KillerName"]]
            found[key] = found.get(key, 0) + 1
    return found


def parse_game(data, items):
    """Turn Riot's data into the simple form the window uses."""
    active = data.get("activePlayer") or {}
    my_names = {active.get("riotId"), active.get("summonerName")} - {None, ""}

    dragons = count_dragons(data)
    players = []
    for p in data["allPlayers"]:
        scores = p.get("scores") or {}
        names, ids, value, value_known = [], [], 0, True
        for item in sorted(p.get("items") or [], key=lambda i: i.get("slot", 0)):
            info = items.get(str(item.get("itemID")))
            count = item.get("count", 1)
            ids += [item.get("itemID")] * count
            name = info["name"] if info else item.get("displayName", "Unknown item")
            names.append(f"{name} x{count}" if count > 1 else name)
            if info:
                value += info["gold"] * count
            else:
                value_known = False
        players.append({
            "me": bool(my_names & {p.get("riotId"), p.get("summonerName")}),
            "team": p.get("team"),
            "role": ROLES.get(p.get("position"), "-"),
            "champion": p.get("championName", "?"),
            "key": champion_key(p),
            "ids": ids,
            "kda_numbers": [scores.get(k, 0) for k in ("kills", "deaths", "assists")],
            "power": "?",
            "dragons": dragons.get(p.get("team"), []),
            "keystone": ((p.get("runes") or {}).get("keystone") or {}).get("displayName", "-"),
            "keystone_id": ((p.get("runes") or {}).get("keystone") or {}).get("id", 0),
            "level": p.get("level", 0),
            "kda": "{}/{}/{}".format(*(scores.get(k, 0) for k in ("kills", "deaths", "assists"))),
            "cs": scores.get("creepScore", 0),
            "value": value if value_known else None,
            "items": names,
        })

    me = next((p for p in players if p["me"]), None)
    return {
        "me": me,
        "my_team": [p for p in players if me and p["team"] == me["team"]],
        "enemies": [p for p in players if not me or p["team"] != me["team"]],
        "killed_by": killed_by(data, my_names),
        "real_stats": active.get("championStats") or {},
        "gold": int(active.get("currentGold") or 0),
        "map": (data.get("gameData") or {}).get("mapNumber", 11),
        "time": int((data.get("gameData") or {}).get("gameTime") or 0),
    }


# ---------- Window ----------

class App:
    """The window: the menu on the left and one page on the right. What a page shows is in its own file."""

    GROUPS = (("select", "match", "builds", "matchup", "champions"),
              ("post", "history", "progress", "improve", "climb", "map", "profile"), ("patch", "overlay"))

    def __init__(self, root):
        self.root = root
        self.results, self.stop, self.wake = queue.Queue(), threading.Event(), threading.Event()
        root.title(desktop.TITLE)
        desktop.show_icon(root)
        room = root.winfo_screenheight() - 90  # Without the title bar and the Windows taskbar.
        wide, high = min(1360, root.winfo_screenwidth() - 30), min(940, room)
        root.geometry(f"{wide}x{high}+{(root.winfo_screenwidth() - wide) // 2}+{max(0, (room - high) // 2)}")
        root.minsize(min(1200, wide), min(740, room))
        look.dress(root)

        profiles.begin()
        self.settings = load_settings()
        # The account that is signed in to League, the profile you want to see instead, and a switch that the background waits for.
        self.signed, self.wanted, self.follow, self.switches, self.was_open = None, None, False, queue.Queue(), False
        self.asked_for = None  # The profile whose games are asked for.
        self.league_folder = self.settings["league_folder"]
        self.info, self.champions = None, {}
        self.game, self.select, self.client, self.problem, self.phase = None, None, "closed", None, None
        self.in_match, self.use_sample, self.chosen = False, False, None
        # The champion you said you play against. Sure: you said it during the match, not in champ select.
        self.rival, self.rival_sure = None, False
        self.select_number, self.select_seen, self.played_cache = None, 0, None
        self.building, self.last_time, self.lane_level, self.match_end = None, 0, None, 0
        self.games, self.shown_games, self.version = match_history.load_games(), [], 0
        self.history_results, self.history_wake, self.history_note = queue.Queue(), threading.Event(), LOADING
        self.own_found, self.ids_before, self.lane_cache = queue.Queue(), None, {}
        self.back_cache = {}
        self.steals, self.last_steals = [], (0, [])  # Seconds of the running match, and of the one that just ended.
        # The key is not None at first, so the scores are worked out once after every start.
        self.my_rank, self.compared, self.standard_key = real_games.rank_of(match_history.my_tier()), 0, "new"
        self.rank, self.shown_key = match_history.my_rank(), None
        # {queue: (rank before, rank now, sentence)} of what is not celebrated yet, and the fireworks while they are on the screen.
        self.promoted, self.moment, self.show = {}, None, None
        self.shared_game = None  # The window with the picture of a game.
        self.before = None  # The plan for the match that begins soon: game_plan.py.
        self.pause = None  # (losses in a row, number of the last game, sentence) of a break message that waits.
        self.ranks_read, self.averages = (0, {}), {}
        self.plan_data, self.goal_message = None, (None, "")
        self.progress, self.report_cache = progress.load(), {}
        self.reader, self.real_cache = None, {}
        self.plan, self.same_cache, self.my_name = None, {}, profiles.name(profiles.active)
        self.shared, self.shared_seen = shared.Shared(lambda: self.in_match, write_error), 0
        self.learner = learned.Learner(item_logic.use_model, lambda: self.in_match, write_error)
        self.learned_seen = 0
        self.patches = patches.Patches(get_json, DDRAGON, write_error)
        self.scout = scout.Scout(lambda: champ_select.client_login(self.league_folder), write_error)
        self.updates, self.update_seen = updates.Updates(write_error), (None, "")
        self.updated = self.settings["version"] not in (None, updates.VERSION)  # Then the menu says what is new.
        if self.settings["version"] != updates.VERSION:
            self.settings["version"] = updates.VERSION
            self.save_settings()

        self.shapes = look.Shapes(root)
        self.pictures = pictures.Pictures(root, self.shapes)
        self.menu = Board(root, self, self.paint_menu, back="side")
        self.menu.config(width=MENU)
        self.menu.pack_propagate(False)
        self.menu.pack(side="left", fill="y")
        self.stage = tk.Frame(root, bg=COLORS["back"])
        self.stage.pack(side="left", fill="both", expand=True)
        self.pages = {"select": SelectPage(self), "match": MatchPage(self), "builds": BuildsPage(self),
                      "champions": ChampionsPage(self), "history": HistoryPage(self), "progress": ProgressPage(self), "improve": ImprovePage(self),
                      "post": PostPage(self), "profile": ProfilePage(self),
                      "map": DeathMapPage(self), "matchup": MatchupPage(self), "climb": ClimbPage(self), "patch": PatchPage(self), "overlay": OverlayPage(self)}
        self.overlay = overlay.Overlay(self)
        self.page = "history" if self.games else "select"
        self.pages[self.page].board.open()
        self.refresh()

        for number, name in enumerate([n for group in self.GROUPS for n in group][:9]):
            root.bind(f"<Control-Key-{number + 1}>", lambda e, n=name: self.go(n))
        root.bind("<Escape>", lambda e: self.pages[self.page].escape())
        root.bind_all("<MouseWheel>", lambda e: self.scroll(-e.delta * .7, e.widget))
        if root.tk.call("tk", "windowingsystem") == "x11":  # Linux has buttons instead of a wheel.
            root.bind_all("<Button-4>", lambda e: self.scroll(-84, e.widget))
            root.bind_all("<Button-5>", lambda e: self.scroll(84, e.widget))
        for key, pixels in (("Up", -84), ("Down", 84), ("Prior", -500), ("Next", 500), ("Home", -10 ** 6), ("End", 10 ** 6)):
            root.bind(f"<{key}>", lambda e, p=pixels: None if isinstance(e.widget, tk.Entry) else self.scroll(p))
        root.protocol("WM_DELETE_WINDOW", self.close)
        threading.Thread(target=self.worker, daemon=True).start()
        threading.Thread(target=self.history_worker, daemon=True).start()
        self.show_results()

    # ----- The pages -----

    def go(self, name):
        """Open a page."""
        if name != self.page:
            self.pages[self.page].board.pack_forget()
            self.page = name
            self.pages[name].board.open()
        self.refresh()

    def scroll(self, pixels, widget=None):
        (self.overlay.board_of(widget) or self.pages[self.page].board).scroll(pixels)

    def refresh(self):
        """Draw the page that is open and the menu again, if something on them changed."""
        self.pages[self.page].refresh()
        self.overlay.refresh()
        self.menu.show((self.page, self.client, self.phase, self.problem, self.rank, self.version, self.use_sample,
                        repr(self.settings["goal"]), self.goal_now(), self.info and self.info["patch"], self.key_ended(),
                        self.reader and (self.reader.games, self.reader.reading.is_set()), self.new_report(), self.update_button()[0]))

    def missing(self, board):
        """What a page shows as long as the game data is not here. Returns None when it is."""
        if self.champions:
            return None
        if not self.info:
            return board.nothing("refresh", "Loading the game data", "Champions, items and runes come from Riot. This takes a few seconds.")
        return board.nothing("refresh", "The game data could not be downloaded", "Check your internet and start the app again.")

    # ----- The menu -----

    def paint_menu(self, b):
        words, color = {"sample": ("Sample match", "gold"), "match": ("In match", "win"), "select": ("Champ select", "gold")}.get(
            self.phase, ("League is open", "title") if self.client == "open" else ("League is closed", "dim"))
        b.put(22, 42, desktop.TITLE, "brand")
        b.card(23, 54, 8, 8, 4, color)
        b.put(38, 63, words, "small", "quiet")
        if self.problem:
            b.put(22, 82, "Something went wrong", "small", "loss")
            b.area(20, 68, MENU - 10, 86, tip=self.problem)
        y, step = 96, 34 if b.height >= 860 else 31  # The menu is closer together in a small window.
        for group in self.GROUPS:
            for name in group:
                page, on = self.pages[name], name == self.page
                b.button_card(12, y, MENU - 24, step - 3, page.title, lambda n=name: self.go(n), 8, "panel" if on else "side", lit="panel")
                if on:
                    b.card(12, y + (step - 21) / 2, 3, 18, 1.5, "gold")
                b.icon(27, y + (step - 25) / 2, page.icon, "gold" if on else "quiet")
                b.put(61, y + (step + 7) / 2, page.title, "strong", "text" if on else "quiet")
                if name == "progress" and self.new_report():
                    b.card(MENU - 32, y + (step - 11) / 2, 8, 8, 4, "gold")
                y += step
            y += 10
        self.paint_bottom(b, y)

    def paint_bottom(self, b, top):
        """Your rank, your goal, and small things, from the bottom of the window up."""
        y, wide = b.height - 16, MENU - 40
        b.put(20, y, "Not endorsed by Riot Games", "tiny", "dim")
        b.area(16, y - 14, MENU - 10, y + 6, "About", lambda: self.go("champions"), tip="More about this at the bottom of My champions.")
        patch = self.info and self.info["patch"]
        text = f"Patch {real_games.public_patch(real_games.short_patch(patch))}" if patch else "Loading the game data"
        if self.reader and self.reader.reading.is_set():
            text += f", {self.reader.games:,} games read"
        b.put(20, y - 18, text, "tiny", "dim")
        if self.key_ended():
            y -= 22
            b.put(20, y - 14, "Your Riot key ended", "small", "gold")
            b.area(16, y - 30, MENU - 10, y - 8, "New key", lambda: self.go("builds"),
                   tip="Free keys end after 24 hours. Click here to paste a new one.")
        y -= 56
        b.switch(20, y, "Sample match", self.use_sample, self.toggle_sample)
        text, command, tip = self.update_button()
        if text:
            y -= 52
            gold = command and self.updates.state
            fill, lit, color = BUTTONS["gold" if gold else "plain"]
            b.button_card(12, y, MENU - 24, 38, text, command, 8, fill, lit=lit if command else fill, tip=tip)
            b.icon(26, y + 11, "update" if self.updates.state else "news", color if gold else "gold", 16)
            b.put(50, y + 24, text, "strong", color)

        goal = self.settings["goal"]
        if goal and y - 118 > top:
            text, now = match_coach.goal_text(goal, start=True), self.goal_now()
            tall = b.height_of(text, "strong", wide - 26)
            y -= tall + 92
            b.button_card(12, y, MENU - 24, tall + 76, "Your goal", lambda: self.go("improve"), 12, "panel", None)
            b.put(25, y + 23, "Your goal", "small", "gold")
            if now:
                b.put(MENU - 25, y + 23, now[0].upper() + now[1:] if len(now) < 14 else "", "small", "text", "e")
            b.write(25, y + 31, text, "strong", "text", wide - 26)
            results = [reached for _, reached, _ in match_coach.goal_games(goal, self.games)][::-1]
            for n in range(match_coach.GOAL_GAMES):
                left, row = 25 + n * 23, y + tall + 44
                if n < len(results):
                    b.card(left, row, 17, 17, 8.5, "win" if results[n] else "loss_back", None if results[n] else "loss", 1)
                    b.icon(left + .5, row + .5, "check" if results[n] else "close", "back" if results[n] else "loss", 16)
                else:
                    b.card(left, row, 17, 17, 8.5, None, "line", 2)
            if results:
                b.put(MENU - 25, y + tall + 57, f"{sum(results)} of {len(results)}", "small", "quiet", "e")
            y -= 6
        if self.rank and y - 84 > top:
            mode, name, points = self.rank
            y -= 78
            b.picture(14, y, "rank", name.split()[0], 66)
            b.put(88, y + 30, name, "head")
            b.put(88, y + 50, f"{points} LP", "small", "quiet")
            if name.split()[0].upper() in match_history.TIERS:
                b.bar(MENU - 80, y + 41, 56, 6, points / 100, "gold")
            b.area(12, y, MENU - 12, y + 66, "Your rank", lambda: self.go("history"), tip=f"{mode}: {name}, {points} LP")

    # ----- New versions of the app -----

    def update_button(self):
        """(text, what a click does, tip) for the button in the menu. The text is None when there is nothing to say."""
        now = self.updates
        if now.state in ("working", "done"):
            return f"{now.step}...", None, "The app starts again by itself. Your games and settings stay."
        if now.state and self.phase != "match":  # Never in the middle of a match.
            news = "\n".join(f"\u2022 {text}" for text in now.found["news"])
            return f"Update to {now.found['version']}", now.install, now.note or f"New in {now.found['version']}:\n{news}"
        if self.updated and not now.state:
            return f"New in {updates.VERSION}", self.show_news, "See what is new in this version."
        return None, None, None

    def show_news(self):
        self.updated = False
        self.go("champions")
        self.pages["champions"].show_news()

    def problem_report(self):
        return desktop.problem_report(LOG_FILE, updates.VERSION, self.root.tk.call("info", "patchlevel"))

    # ----- Results from the background -----

    def show_results(self):
        latest = None
        while not self.switches.empty():
            self.switch_profile(*self.switches.get())
        if self.learner.count != self.learned_seen:  # Everything that shows suggestions is drawn again.
            self.learned_seen, self.version = self.learner.count, self.version + 1
        if self.shared.count != self.shared_seen:
            self.new_shared_games()
        while not self.results.empty():
            latest = self.results.get()
        if latest and latest["sample"] == self.use_sample:
            self.draw(latest)
        while not self.history_results.empty():
            owner, games, note = self.history_results.get()
            if owner != profiles.active:
                continue  # From the profile that was open before.
            self.games, self.history_note = games, note
            self.rank = match_history.my_rank()
            self.look_for_promotion()
            self.look_for_break()
            if progress.update(self.progress, self.games):
                progress.save(self.progress)
            self.use_games()
            self.open_review()
            self.refresh()
        self.celebrate()
        if self.page in ("builds", "improve", "champions", "overlay", "post", "patch"):
            self.pages[self.page].refresh()  # New games are read all the time, and the match comes and goes.
        if (self.updates.state, self.updates.step) != self.update_seen:
            self.update_seen = self.updates.state, self.updates.step
            self.refresh()
        self.next_look = self.root.after(200, self.show_results)
        if self.updates.state == "done":
            self.close()  # main() starts the new version.

    def draw(self, result):
        """Take over what the background found, and show it."""
        if self.champions is not result["info"]["champions"]:
            self.champions = result["info"]["champions"]
            self.pictures.use(result["info"])
            self.use_games()
            if self.settings["read_games"] and real_games.load_key():
                self.start_reading(real_games.load_key())  # It was running when the app was closed.
        self.game, self.select, self.client, self.problem = result["game"], result["select"], result["client"], result["error"]
        self.moment = result["moment"]
        was_open, self.was_open = self.was_open, self.client != "closed"
        if self.was_open and not was_open:
            self.history_wake.set()  # League was just opened, maybe with another account.
        phase = "sample" if result["sample"] else "match" if self.game else "select" if self.select else "waiting"
        if phase != self.phase:
            if self.phase == "match":
                self.rival, self.rival_sure, self.select_seen = None, False, 0  # The next match has another opponent.
                self.plan = self.before = None
                self.scout.forget()
                if phase == "waiting":
                    self.pages["post"].show(None)
                    self.go("post")
            self.phase = phase
            if phase in ("select", "match"):
                self.follow = True  # You play now, so the profile of this account opens.
                self.history_wake.set()
            if self.show and phase in ("select", "match"):
                self.show.close()  # Now you need the page below.
            if phase == "match":
                self.go("match")
        if phase == "select":
            self.follow_select()
            if self.before:
                self.before["at"] = time.time()
        self.follow_champion()
        self.refresh()

    def follow_select(self):
        """Start fresh for every new champ select. The client is sometimes away for a second, that is still the same one."""
        number, now = self.select.get("number"), time.time()
        same = number == self.select_number if number and self.select_number else now - self.select_seen < 6
        self.select_number, self.select_seen = number, now
        if not same:
            self.rival, self.rival_sure, self.plan, self.before = None, False, None, None
            self.pages["select"].new_match()
            self.go("select")

    def follow_champion(self):
        """The Builds page opens your champion of this match, or the first champion you chose."""
        me = self.game["me"] if self.game else self.select["me"] if self.select else None
        key, role = ((me.get("key") or me.get("champion") or "").lower(), me["role"]) if me else ("", None)
        self.pages["builds"].follow(key, role)

    def toggle_sample(self):
        self.use_sample = not self.use_sample
        self.building = self.chosen = self.lane_level = self.game = self.select = self.rival = self.plan = None
        self.rival_sure = False
        self.scout.forget()
        if self.use_sample:
            self.scout.found = dict(scout.SAMPLE)
        self.use_games()
        self.refresh()
        self.wake.set()

    def keep_plan(self, key, role, found):
        """What champ select shows as your build. The match begins with it."""
        self.plan = item_logic.plan_of(key, role, found, True)

    def same_champion(self, champion, role):
        """What real players of exactly this champion reach, or None. Read again after 10 minutes at most."""
        saved = self.same_cache.get((champion, role))
        if not saved or time.time() - saved[0] > 600:
            try:
                found = real_games.champion_average(champion, role)
            except real_games.sqlite3.Error as error:
                write_error(type(error), error, error.__traceback__)
                found = None
            saved = self.same_cache[champion, role] = (time.time(), found)
        return saved[1]

    def waiting_for_game(self):
        """True for a few minutes after a match, until its result is there."""
        return self.ids_before is not None and not self.use_sample and self.phase == "waiting" and time.time() - self.match_end < 180

    def choose_item(self, item_id):
        """Build this item first. None goes back to the app's suggestion."""
        self.chosen = item_id
        self.refresh()
        self.wake.set()

    def choose_rival(self, key):
        """You told the app whom you play against. None goes back to what the app finds out by itself."""
        self.rival, self.rival_sure, self.lane_level = key, bool(key and self.game), None
        self.refresh()
        self.wake.set()

    def close(self):
        self.stop.set()
        self.wake.set()
        self.history_wake.set()
        self.updates.stop.set()
        self.shared.stop.set()
        self.patches.stop.set()
        self.learner.close()
        if self.reader:
            self.reader.close()
        if self.show:
            self.show.close()
        self.overlay.close()
        self.pictures.close()
        self.root.after_cancel(self.next_look)
        self.root.destroy()

    # ----- What you chose -----

    def save_settings(self):
        """Returns the problem in words, or None."""
        try:
            SETTINGS_FILE.write_text(json.dumps(self.settings, indent=2), encoding="utf-8")
            profiles.save_choices(self.settings)
            return None
        except OSError as error:
            return f"Could not save your choices: {error}"

    def choose_folder(self):
        folder = filedialog.askdirectory(title="Choose the League of Legends folder")
        if folder:
            self.settings["league_folder"] = self.league_folder = folder
            self.save_settings()
            self.refresh()

    # ----- The profiles, one for every account -----

    def see_profile(self, number):
        """Open another profile. It is only to look at, until you play with that account."""
        self.wanted = number
        self.history_wake.set()

    def switch_profile(self, account, listed, done):
        """The background asks for this and waits. account: a new sign-in, or only the number of a profile."""
        try:
            self.save_settings()
            if isinstance(account, dict):
                profiles.sign_in(account, listed, self.settings)
            else:
                profiles.use(account)
            self.load_profile()
        except OSError as error:
            write_error(type(error), error, error.__traceback__)
        finally:
            done.set()

    def load_profile(self):
        self.settings.update(read_choices(profiles.choices()))
        self.games, self.progress, self.report_cache = match_history.load_games(), progress.load(), {}
        self.rank, self.my_rank = match_history.my_rank(), real_games.rank_of(match_history.my_tier())
        self.my_name = profiles.name(profiles.active)
        self.compared, self.standard_key, self.shown_key, self.averages = 0, "new", None, {}
        self.promoted, self.pause, self.ids_before, self.goal_message = {}, None, None, (None, "")
        self.steals, self.last_steals = [], (0, [])
        while not self.own_found.empty():
            self.own_found.get()
        if self.reader:
            self.reader.other_account()
        if self.show:
            self.show.close()
        self.pages["history"].open, self.pages["progress"].chosen = None, None
        self.pages["post"].show(None)
        for name in ("matchup", "climb", "patch"):
            self.pages[name].forget()
        self.version += 1
        self.look_for_promotion()
        self.use_games()
        self.refresh()

    def new_shared_games(self):
        """Fresh games for everybody arrived. Everything that is worked out from real games is looked up again."""
        self.shared_seen = self.shared.count
        self.learner.look()
        self.real_cache, self.lane_cache, self.same_cache, self.averages, self.back_cache = {}, {}, {}, {}, {}
        self.ranks_read, self.played_cache, self.compared = (0, {}), None, 0
        if self.reader:
            try:
                self.reader.count_again()
            except real_games.sqlite3.Error as error:
                write_error(type(error), error, error.__traceback__)
        self.history_wake.set()
        self.refresh()

    # ----- What this profile plays -----

    def mains(self):
        """{role: champions}: the ones you chose in My champions. In a role without a choice the ones you really play."""
        return {role: chosen or trends.played_most(self.shown_games, role) for role, chosen in self.settings["mains"].items()}

    def my_role(self):
        """The role you play most, or the one with the most champions you chose."""
        played = [g["role"] for g in trends.on_rift(self.shown_games)]
        chosen = self.settings["mains"]
        return max(champ_select.ROLES, key=lambda r: (played.count(r), len(chosen[r]), r == "Mid"))

    # ----- Your finished games -----

    def use_games(self):
        """Work out the plan and the goal again when your games are new, or the real players they are compared with."""
        games = sample_history() if self.use_sample else self.games
        if not self.champions or games == self.shown_games and self.standard_key == self.shown_key:
            return
        self.shown_games, self.shown_key, self.version = list(games), self.standard_key, self.version + 1
        self.plan_data = match_coach.build_plan(games, self.champions)
        if not self.use_sample:
            self.follow_goal()

    def follow_goal(self):
        """Keep one goal until it is reached often enough. Then the app picks the next one."""
        goal, now = self.settings["goal"], int(time.time() * 1000)
        if goal:
            reached, played, done = match_coach.goal_progress(goal, self.games)
            if not done:
                return
            newest = match_coach.goal_games(goal, self.games)[0][0]
            self.settings["goals_done"] = [*self.settings["goals_done"], {**goal, "done": now}][-20:]
            text = f"Goal done: {match_coach.goal_text(goal)}, reached in {reached} of {played} games."
        new = match_coach.next_goal(self.plan_data, goal)
        if goal or new:
            self.settings["goal"] = {**new, "set": now} if new else None
            self.save_settings()
        if goal:
            self.goal_message = (newest["id"], text + (f" Your next goal: {match_coach.goal_text(new)}." if new else ""))

    def choose_goal(self, aim):
        goal = self.settings["goal"] or {}
        if not self.use_sample and (aim["topic"], aim["limit"]) != (goal.get("topic"), goal.get("limit")):
            self.settings["goal"] = {"topic": aim["topic"], "limit": aim["limit"], "set": int(time.time() * 1000)}
            self.save_settings()
        self.refresh()

    def goal_now(self):
        """How your goal goes in the match you play right now, in words. None when there is nothing to say."""
        goal, game = self.settings["goal"], self.game
        me = game["me"] if game and game["map"] == 11 else None
        return match_coach.goal_now(goal, me, game["my_team"], game["time"]) if goal and me else None

    def open_review(self):
        """Show the match that just ended, once, as soon as it is in the list."""
        if self.ids_before is None or self.use_sample:
            return
        new = [g for g in self.games if g["id"] not in self.ids_before]
        if new and self.phase != "match" and time.time() - self.match_end < 900:
            self.ids_before = None
            if self.phase == "waiting":  # Not when you are in champ select already.
                self.pages["post"].show(new[0]["id"])
                self.go("post")

    # ----- A new division or a new rank -----

    def look_for_promotion(self):
        """Compare your rank in both queues with the last time, so the app also sees it when you climbed while it was closed."""
        last, changed = self.settings["celebrated"], False
        for mode, row in match_history.load_ranks().items():
            self.promoted.pop(mode, None)
            now, before = (fireworks.name_of(row[-1]), last.get(mode) or fireworks.came_from(row)) if row else (None, None)
            if now and before and fireworks.is_higher(now, before):
                sentence = fireworks.story(before, fireworks.games_it_took(row, before), mode)
                self.promoted[mode] = before, now, sentence
            elif now and last.get(mode) and fireworks.is_higher(last[mode], now) and fireworks.fell(row):
                self.promoted[mode] = last[mode], now, fireworks.sad_story(last[mode], mode)
            elif now and now != last.get(mode):  # The first time, or a new season.
                last[mode], changed = now, True
        if changed:
            self.save_settings()

    def look_for_break(self):
        """Several losses in a row, just now: a message for that, once."""
        found = trends.time_for_a_break(self.games)
        self.pause = found if found and found[1] != self.settings["paused"] else None

    def celebrate(self):
        """Fireworks for a promotion, or a quiet message, once, and only when you have time: not while a match is found, starts or runs."""
        if not (self.promoted or self.pause) or self.show or self.phase != "waiting":
            return
        if not (self.moment == "free" or self.moment == "queue" and self.is_used()):
            return
        if not self.promoted:
            self.look_for_break()  # Maybe it waited too long and you had your break already.
            if self.pause:
                losses, self.settings["paused"], sentence = self.pause
                self.pause = None
                self.save_settings()
                self.to_front()
                self.show_break(losses, sentence)
            return
        mode, (before, now, sentence) = self.promoted.popitem()
        self.settings["celebrated"][mode] = now
        self.save_settings()
        self.to_front()
        self.show_fireworks(before, now, sentence)

    def show_fireworks(self, before, now, sentence):
        """Rockets for a step up, a quiet screen for a step down."""
        if not self.show:
            kind = fireworks.Demoted if fireworks.is_higher(before, now) else fireworks.Fireworks
            self.show = kind(self, before, now, sentence, self.show_closed)

    def show_break(self, losses, sentence):
        if not self.show:
            self.show = fireworks.Break(self, losses, sentence, self.show_closed)

    def show_closed(self):
        self.show = None
        self.root.focus_set()

    def share(self, game):
        """The game as a picture to copy or save."""
        if self.shared_game:
            self.shared_game.close()

        def closed():
            self.shared_game = None
        self.shared_game = share.Share(self, game, closed)

    def example_fireworks(self):
        """How it will look when you reach the next division. Only from the button in My champions."""
        now = self.rank[1] if self.rank else "Gold I"
        self.show_fireworks(now, fireworks.next_one(now), "Only an example. It comes by itself as soon as you really get there.")

    def example_demoted(self):
        now = self.rank[1] if self.rank else "Gold I"
        lower = fireworks.one_before(now)
        self.show_fireworks(now, lower, "Only an example. It comes by itself when you drop a division.")

    def example_break(self):
        self.show_break(trends.ROW, "Only an example. It comes by itself, with the numbers of your own games.")

    def is_used(self):
        """True when this is the window you are working in right now."""
        return bool(self.root.tk.call("focus"))

    def to_front(self):
        """Put the window above the others, but do not keep it there. What you type still goes to where you typed before."""
        if self.root.state() == "iconic":
            self.root.deiconify()
        self.root.attributes("-topmost", True)
        self.root.after(300, lambda: self.root.attributes("-topmost", False))

    def history_worker(self):
        """Keeps your finished games up to date in the background, but never during a match."""
        games, owner = [dict(g) for g in self.games], profiles.active  # This part of the app owns the games. The window gets copies.
        if games:
            kept_games.forget(g["id"] for g in games)
        while not self.stop.is_set():
            just_ended = time.time() - self.match_end < AFTER_MATCH[0]
            self.history_wake.wait(AFTER_MATCH[1] if just_ended else HISTORY_SECONDS)
            self.history_wake.clear()
            if self.stop.is_set():
                continue
            self.find_profile()
            if owner != profiles.active:
                games, owner = [dict(g) for g in self.games], profiles.active
            if not self.info or not self.info["champions"] or self.in_match:
                continue
            try:
                games, note = self.refresh_games(games)
            except Exception as error:  # Show the problem instead of silently stopping.
                write_error(type(error), error, error.__traceback__)
                note = f"Could not load your games - {type(error).__name__}: {error}"
            self.history_results.put((owner, [dict(g) for g in games], note))

    def find_profile(self):
        """Open the profile of the account that is signed in, or the one you clicked. The window does it, and this waits for it."""
        account, want = self.account(), None
        if account and (account["id"] != self.signed or self.follow):
            if account["id"] == profiles.active:
                self.signed, self.follow = account["id"], False
            else:
                try:
                    login = champ_select.client_login(self.league_folder)
                    shown = ((champ_select.client_get(login, match_history.LIST_PATH, 10) or {}).get("games") or {}).get("games") or []
                    want = account, [(g["gameId"], g["gameCreation"]) for g in shown if g.get("gameId") and g.get("gameCreation")]
                except (OSError, ValueError, KeyError, TypeError, AttributeError):
                    return  # Without the list nobody knows whose the old games are. It is tried again soon.
        elif self.wanted in profiles.known and self.wanted != profiles.active and not self.in_match:
            want = self.wanted, []
        self.wanted = None
        if want:
            done = threading.Event()
            self.switches.put((*want, done))
            while not done.wait(.2):
                if self.stop.is_set():
                    return
            if isinstance(want[0], dict):
                self.signed, self.follow = want[0]["id"], False

    def refresh_games(self, games):
        """Add new games from Riot and from the League client, and keep LP and scores right. Returns (games, note)."""
        found, changed, problem = match_history.read_kept(games, self.info["champions"], self.info["items"]), False, None
        while not self.own_found.empty():
            found.append(self.own_found.get())
        if found:
            games, changed = match_history.merge(games, found), True
        login, account = champ_select.client_login(self.league_folder), self.account()
        if login and account and account["id"] != profiles.active:
            login = None  # You look at another profile. The games of this account do not belong here.
        if login and account:
            def ask(path):
                return champ_select.client_get(login, path, 10)
            try:
                games, new, problem = match_history.update_games(games, ask, self.info["champions"], self.info["items"])
                filled = match_history.update_lp(games, ask)
                changed = changed or new > 0 or filled > 0
            except (OSError, ValueError) as error:  # The client is starting or closing. It is tried again in a minute.
                problem = f"{type(error).__name__}: {error}"
            self.my_rank = real_games.rank_of(match_history.my_tier())
        changed = self.add_steals(games) or changed
        if self.compare_with_players(games) or changed:
            for game in games:
                match_history.rescore(game)
            match_history.save_games(games)

        rank = match_history.rank_text()
        if problem:
            note = f"Could not read some games - {problem}"
        elif login or games:
            note = f"{len(games)} games saved.  {rank}"
            if not login and account:
                note += "  You are signed in to League with another account."
            elif not login:
                note += "  League is closed."
            elif rank and not any(g.get("lp") for g in games):
                note += "  LP is counted from your next ranked game on."
        else:
            note = "Open League to load your games."
        return games, note

    def add_steals(self, games):
        """Tell the match that just ended which big monsters were stolen. True when that was new."""
        ended, steals = self.last_steals
        game = next((g for g in games if abs(g["when"] / 1000 + (g.get("seconds") or g["minutes"] * 60) - ended) < 300), None)
        if not steals or not game or game.get("steals"):
            return False
        game["steals"] = steals
        match_history.mark_steals(game)
        return True

    def compare_with_players(self, games):
        """Use real players of your rank for the AI score, once enough of their games are read. True when that changed."""
        if time.time() - self.compared < 60:
            return False
        self.compared, above = time.time(), real_games.rank_above(self.my_rank)
        try:
            # Not after every single game, only in a few steps, so your scores do not change all the time.
            games = real_games.games_per_rank(real_games.ALL_NUMBERS)
            ai_score.wait_for((self.my_rank, games.get(self.my_rank, 0), real_games.STANDARD_ENOUGH)
                              if self.my_rank and self.settings["read_games"] else None)
            steps = [sum(games.get(rank, 0) >= step for step in (50, 100, 200, 350, 500)) for rank in (self.my_rank, above)]
            key = (self.my_rank, *steps) if steps[0] else None
            if key == self.standard_key:
                return False
            ai_score.use_standards(real_games.standards(self.my_rank))
        except real_games.sqlite3.Error as error:  # The players that came with the app still work.
            write_error(type(error), error, error.__traceback__)
            return False
        self.standard_key = key
        return True

    # ----- The progress report after every 5 games -----

    def new_report(self):
        """The number of a report that you did not see yet, or None."""
        ready = progress.ready(self.progress, self.games)
        return ready[-1][0] if ready and ready[-1][0] > self.progress["seen"] and not self.use_sample else None

    def report(self, number):
        """One report with everything in it, or None when its games are not saved any more. Worked out once and then kept."""
        key = (self.version, number, self.rank)
        if key not in self.report_cache:
            games = dict(progress.ready(self.progress, self.games))
            self.report_cache = {k: v for k, v in self.report_cache.items() if k[0] == self.version}
            self.report_cache[key] = progress.report(number, games[number], games.get(number - 1)) if number in games else None
        return self.report_cache[key]

    def open_report(self, number):
        self.pages["progress"].show(number)
        self.go("progress")

    def report_seen(self):
        number = self.new_report()
        if number:
            self.progress["seen"] = number
            progress.save(self.progress)

    # ----- The rank you are compared with in How to improve -----

    def compare_rank(self):
        """The rank you chose, otherwise your own."""
        return self.settings["compare"] or self.my_rank

    def choose_compare(self, rank):
        """Compare me with this rank from now on. My own rank means that it follows me when I climb."""
        self.settings["compare"] = rank if rank != self.my_rank else None
        self.save_settings()
        self.refresh()

    def games_per_rank(self):
        """{rank: games that are read}, looked up again after 2 seconds at most."""
        if time.time() - self.ranks_read[0] > 2:
            try:
                self.ranks_read = (time.time(), real_games.games_per_rank())
            except real_games.sqlite3.Error as error:
                write_error(type(error), error, error.__traceback__)
                self.ranks_read = (time.time(), {})
        return self.ranks_read[1]

    def average_player(self, rank, role):
        """What the average player of this rank and role reaches, or None while too few games are read. More exact every 50 games."""
        steps = self.games_per_rank().get(rank, 0) // real_games.STANDARD_ENOUGH
        if steps and (rank, role, steps) not in self.averages:
            self.averages[rank, role, steps] = real_games.average_player(rank, role)
        return self.averages.get((rank, role, steps))

    # ----- Your own games from Riot. These run in the reader's thread. -----

    def account(self):
        """The account that is signed in to League: {"id", "name", "tag"}, or None."""
        login = champ_select.client_login(self.league_folder)
        try:
            me = champ_select.client_get(login, "/lol-summoner/v1/current-summoner") if login else None
            if not me or not me["puuid"] or not me["gameName"]:
                return None
            return {"id": profiles.number_of(me["puuid"]), "name": me["gameName"], "tag": me["tagLine"]}
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def who_am_i(self):
        """Your name, tag and region from the open League client, to ask Riot for your games. None when another profile is open."""
        login = champ_select.client_login(self.league_folder)
        if not login:
            return None
        try:
            me = champ_select.client_get(login, "/lol-summoner/v1/current-summoner")
            if profiles.number_of(me["puuid"]) != profiles.active:
                return None
            self.asked_for = profiles.active
            region = champ_select.client_get(login, "/riotclient/region-locale")["region"]
            return (me["gameName"], me["tagLine"], region) if me.get("gameName") and me.get("tagLine") else None
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def complete_games(self):
        """The numbers of your games that already have everything Riot tells, or that are kept on this PC to be read again."""
        kept = kept_games.numbers()
        return {g["id"] for g in self.games if g.get("source") == "riot" and g.get("detail") == match_history.DETAIL or g["id"] in kept}

    def own_game_found(self, match, timeline, my_id, left):
        info = (match or {}).get("info") or {}
        if self.asked_for != profiles.active:
            return  # The profile was changed while Riot answered.
        if (timeline and info.get("queueId") in match_history.QUEUES and info.get("gameDuration", 0) >= 300
                and len(info.get("participants") or []) == 10):
            try:
                game, frames, number = match_history.from_riot(match, timeline, my_id)
                kept_games.save(match, timeline, number)
                self.own_found.put(match_history.read_game(game, frames, number, self.info["champions"], self.info["items"],
                                                           "riot"))
            except (KeyError, TypeError, StopIteration, ValueError) as error:  # Skip this game and go on.
                write_error(type(error), error, error.__traceback__)
        if not left or self.own_found.qsize() >= 10:  # In groups, so the window does not change every two seconds.
            self.history_wake.set()

    # ----- Real games -----

    def start_reading(self, key):
        """Read games from Riot with this key. Returns the problem in words, or None."""
        if not self.reader:
            return "Wait a moment, the game data is still loading."
        key = real_games.clean_key(key)
        if not key:
            return "This is not a Riot key. It starts with RGAPI- and is 42 characters long."
        saved = real_games.save_key(key)
        self.reader.begin(key, self.settings["server"], self.settings["learn"])
        self.settings["read_games"] = True
        self.save_settings()
        return None if saved else "Started. The key could not be saved, so you need to paste it again next time."

    def key_ended(self):
        """True when Riot does not accept the key any more. A free key ends after 24 hours."""
        return bool(self.reader and not self.reader.reading.is_set() and "does not accept this key" in (self.reader.note or ""))

    def stop_reading(self):
        self.reader.pause()
        self.settings["read_games"] = False
        self.save_settings()

    def real_games_of(self, key, role):
        """Saved real games of one champion and role, read again after 60 seconds at most. None: all roles together."""
        if not self.reader:
            return [], None
        role = role if role is None or role in champ_select.ROLES else builds.MAIN_ROLE.get(key.lower())
        saved = self.real_cache.get((key.lower(), role))
        if not saved or time.time() - saved[0] > (15 if self.reader.reading.is_set() else 60):
            saved = self.real_cache[key.lower(), role] = (time.time(), real_games.games_of(key, role, self.reader.patch))
        return saved[1]

    def backs_of(self, key, role):
        """(first backs of this champion in this role, those of champions that play alike), read again after 60 seconds at most."""
        key = key.lower()
        if not self.reader or role not in champ_select.ROLES or key not in self.champions:
            return [], []
        saved = self.back_cache.get((key, role))
        if not saved or time.time() - saved[0] > 60:
            style = champ_select.style_of(key, self.champions)
            alike = [k for k in self.champions if k != key and champ_select.style_of(k, self.champions) == style]
            try:
                found = real_games.backs_of([key], role), real_games.backs_of(alike, role)
            except real_games.sqlite3.Error as error:  # The suggestions also work without them.
                write_error(type(error), error, error.__traceback__)
                found = [], []
            saved = self.back_cache[key, role] = (time.time(), found)
        return saved[1]

    def lanes_of(self, role):
        """Who beats whom in this role in the saved real games, read again after 2 minutes at most."""
        saved = self.lane_cache.get(role)
        if not saved or time.time() - saved[0] > 120:
            try:
                found = real_games.lane_results(role)
            except real_games.sqlite3.Error as error:  # Champ select also works without them.
                write_error(type(error), error, error.__traceback__)
                found = {}
            saved = self.lane_cache[role] = (time.time(), found)
        return saved[1]

    def roles_played(self):
        """How often every champion is played in each role, from the saved real games. Read again after 5 minutes."""
        if not self.played_cache or time.time() - self.played_cache[0] > 300:
            try:
                found = real_games.roles_played()
            except real_games.sqlite3.Error as error:  # Then only our own list decides.
                write_error(type(error), error, error.__traceback__)
                found = {}
            self.played_cache = (time.time(), found)
        return self.played_cache[1]

    # ----- The match, in the background -----

    def worker(self):
        """Runs in the background so the window never freezes."""
        info = self.info = load_data()
        self.history_wake.set()
        champions = info["champions"]
        ai_score.know(champions)
        if champions:
            self.reader = real_games.Reader(info, lambda: self.in_match, write_error, lambda: self.my_rank, self.who_am_i,
                                            self.complete_games, self.own_game_found, lambda: self.settings["compare"])
            self.reader.start()
        if info["patch"] and champions:
            self.patches.begin(info["patch"])
            self.learner.begin(real_games.short_patch(info["patch"]))
        by_number = {c["number"]: key for key, c in champions.items()}
        match_number = 0
        while not self.stop.is_set():
            self.wake.clear()
            result = {"info": info, "sample": self.use_sample, "game": None, "select": None, "client": "closed", "error": None,
                      "moment": None}
            try:
                data = make_sample() if result["sample"] else read_live_game()
                was_in_match, self.in_match = self.in_match, bool(data) and not result["sample"]
                if was_in_match and not self.in_match:
                    self.match_end, self.ids_before = time.time(), {g["id"] for g in self.games}
                    self.last_steals = self.match_end, self.steals
                    self.history_wake.set()
                    if self.reader:
                        self.reader.look_again()
                match_number += self.in_match and not was_in_match
                if data:
                    result["game"] = self.study_game(data, info)
                    if self.in_match and self.settings["scout"]:
                        self.look_up(data, match_number, by_number)
                    self.steals = [round(e.get("EventTime") or 0) for e in (data.get("events") or {}).get("Events") or []
                                   if str(e.get("Stolen")).lower() == "true"]
                if result["sample"]:
                    result["select"] = champ_select.make_sample("Bot")
                elif not data:
                    result["client"], session = champ_select.read_client(self.league_folder)
                    if session:
                        result["select"] = champ_select.parse_session(session, by_number)
                    elif self.promoted or self.pause:
                        result["moment"] = champ_select.moment(self.league_folder) if result["client"] == "open" else "free"
            except Exception as error:  # Show the problem instead of silently stopping.
                result["error"] = f"{type(error).__name__}: {error}"
            self.results.put(result)
            self.wake.wait(REFRESH_SECONDS if not result["select"] else 1)

    def look_up(self, data, number, by_number):
        """Ask the League client about the enemies, once per match and in the background."""
        active = data.get("activePlayer") or {}
        me = next((p for p in data["allPlayers"] if p.get("riotId") and p.get("riotId") == active.get("riotId")), None)
        if me:
            self.scout.begin(number, [(p, champion_key(p).lower(), ROLES.get(p.get("position"))) for p in data["allPlayers"]
                                      if p.get("team") != me.get("team")], by_number)

    def plan_for(self, game, info):
        """The build you start with: the one from champ select, otherwise one for these enemies."""
        me = game["me"]
        key, role = me["key"].lower(), me["role"] if me["role"] in champ_select.ROLES else builds.MAIN_ROLE.get(me["key"].lower())
        if self.plan and self.plan["key"] == key:
            return self.plan
        rival = next((p["key"].lower() for p in game["enemies"] if p["role"] == me["role"] and p["role"] != "-"), None)
        others = [(p["key"].lower(), p["role"]) for p in game["enemies"] if p["key"].lower() != rival and p["key"].lower() in info["champions"]]
        if key not in info["champions"] or rival and rival not in info["champions"] or not role:
            return None
        found = item_logic.plan_against(key, role, rival, others, info["items"], info["champions"], game.get("games") or [])
        self.plan = item_logic.plan_of(key, role, found, False) if found else None
        return self.plan

    def study_game(self, data, info):
        game = parse_game(data, info["items"])
        if game["time"] + 30 < self.last_time:
            self.plan = self.plan if self.plan and self.plan["select"] else None
        if game["time"] < self.last_time:
            self.building = self.chosen = self.lane_level = None  # A new match started.
        self.last_time, game["building"], chosen = game["time"], self.building, self.chosen
        game["chosen"], game["lane_before"] = chosen, self.lane_level
        game["rival"], game["rival_sure"] = self.rival, self.rival_sure
        if game["map"] == 11 and game["me"]:  # The real games are all from Summoner's Rift.
            try:
                game["games"] = self.real_games_of(game["me"]["key"], None)[0]
            except real_games.sqlite3.Error as error:  # The suggestions also work without them.
                write_error(type(error), error, error.__traceback__)
        if game["map"] == 11 and game["me"] and info["items"]:
            game["plan"] = self.plan_for(game, info)
        game["advice"], game["no_advice"] = None, "Suggestions need item data and your champion."
        if game["map"] in MAPS:
            game["advice"] = item_logic.advise(game, info["items"], info["champions"])
            self.building = game["advice"]["building"] if game["advice"] else None
            self.lane_level = game["advice"]["lane"]["level"] if game["advice"] and game["advice"]["lane"] else None
            if game["advice"] and game["advice"]["chosen_done"] and self.chosen == chosen:
                self.chosen = None  # Your item is finished, so the app suggests the next one again.
        else:
            game["no_advice"] = "Suggestions work on Summoner's Rift and ARAM only."
        return game


# ---------- Start ----------

def try_out(real_folder):
    """A new version shows that it works on this PC before it replaces the old one: it opens every page once, and nobody sees it.

    It runs in its own folder with a copy of the games. The pictures come from the real folder, and none are downloaded.
    Returns 0 when everything went well.
    """
    def nothing(url):
        raise OSError("no downloads now")

    pictures.FOLDER, pictures.download = Path(real_folder) / "pictures", nothing
    window = tk.Tk()
    window.withdraw()
    log = start_error_log(window)
    app = App(window)
    if desktop.WINDOWS:
        window.attributes("-alpha", 0, "-toolwindow", True)
    window.deiconify()
    end = time.time() + 30
    while time.time() < end and not (app.champions and app.history_note != LOADING):  # The background has to work too.
        window.update()
        time.sleep(.01)
    window.after(1, app.overlay.try_out)  # From the event loop, like in a real match.
    for name in [*app.pages, "select"]:
        app.go(name)
        for _ in range(20):
            window.update()
            time.sleep(.01)
    app.close()
    if log:
        log.close()
    return int("Traceback" in LOG_FILE.read_text(encoding="utf-8"))


def main():
    if "--try" in sys.argv:
        sys.exit(try_out(sys.argv[-1]))
    if desktop.already_open():
        print("The app is open already.")
        return
    desktop.own_program()
    window = tk.Tk()
    log = start_error_log(window)
    try:
        app = App(window)
    except Exception as error:
        write_error(type(error), error, error.__traceback__)
        desktop.tell(f"First Back could not start.\n\n{type(error).__name__}: {error}\n\n"
                     f"Install it again, your games stay: {updates.PAGE}/latest")
        sys.exit(1)
    app.updates.begin()
    app.shared.begin()
    window.mainloop()
    if log:
        log.close()
    if app.updates.state == "done":
        updates.start_again()


if __name__ == "__main__":
    main()
