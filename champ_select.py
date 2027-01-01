"""Champ select: reads the League client and suggests picks, bans, runes and summoner spells.

It only READS from the League client on this PC. It never picks, bans or changes anything.
Win rates come from the real games the app has read (real_games.py), as soon as there are enough of them. The main rune
comes from the build list (builds.py). The champion lists and the smaller runes are our own rules.
"""

import base64
import json
import re
import ssl
import urllib.error
import urllib.request
from itertools import permutations
from math import prod
from pathlib import Path

import builds
from item_logic import AD_SHARE, DAMAGE_ROLE, HEALERS, HEAVY_CC, OWN_AD_SHARE, STYLE_OF, guess_style, heal_size, name_set

ROLES = ("Top", "Jungle", "Mid", "Bot", "Support")
CLIENT_ROLES = {"top": "Top", "jungle": "Jungle", "middle": "Mid", "bottom": "Bot", "utility": "Support"}
FREE = {"None", "Lobby", "WaitingForStats", "PreEndOfGame", "EndOfGame", "TerminatedInError"}  # What the client calls it.

# ---------- Talking to the League client ----------

LOCAL_SSL = ssl.create_default_context()  # Only for this PC: the client uses its own certificate.
LOCAL_SSL.check_hostname = False
LOCAL_SSL.verify_mode = ssl.CERT_NONE
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=LOCAL_SSL))

RIOT_INFO = Path("C:/ProgramData/Riot Games/Metadata/league_of_legends.live/"
                 "league_of_legends.live.product_settings.yaml")


def league_folders(saved=None):
    """Places where League may be installed, best guess first."""
    folders = [Path(saved)] if saved else []
    try:
        found = re.search(r'product_install_full_path:\s*"?([^"\r\n]+)', RIOT_INFO.read_text(encoding="utf-8"))
        if found:
            folders.append(Path(found.group(1).strip()))
    except OSError:
        pass
    folders += [Path(f"{drive}:/Riot Games/League of Legends") for drive in "CDEFG"]
    return folders


def client_login(folder=None):
    """Return the running client's (port, password), or None when League is closed."""
    for place in league_folders(folder):
        try:
            login = (place / "lockfile").read_text(encoding="utf-8").strip().split(":")
            return int(login[2]), login[3]
        except (OSError, ValueError, IndexError):
            continue
    return None


def client_get(login, path, timeout=3):
    """Read one thing from the League client. This app only ever reads (GET)."""
    port, password = login
    token = base64.b64encode(f"riot:{password}".encode()).decode()
    request = urllib.request.Request(f"https://127.0.0.1:{port}{path}",
                                     headers={"Authorization": f"Basic {token}", "Accept": "application/json"})
    with OPENER.open(request, timeout=timeout) as reply:
        return json.load(reply)


def read_client(folder=None):
    """Return (state, session). State is "closed", "open" or "select"."""
    login = client_login(folder)
    if not login:
        return "closed", None
    try:
        session = client_get(login, "/lol-champ-select/v1/session")
    except urllib.error.HTTPError:
        return "open", None  # The client is running, but there is no champ select right now.
    except (OSError, ValueError):
        return "closed", None
    return ("select", session) if session.get("myTeam") else ("open", None)


def moment(folder=None):
    """What the open client is doing: "free", "queue" while it looks for a match, or "busy" when a match was found, starts or runs."""
    try:
        doing = client_get(client_login(folder), "/lol-gameflow/v1/gameflow-phase")
    except (OSError, ValueError, TypeError):
        return "busy"  # Not known. It is asked again in a few seconds.
    return "queue" if doing == "Matchmaking" else "free" if doing in FREE else "busy"


def parse_session(session, by_number):
    """Turn the client's data into the simple form we use. Champions are internal names like "jinx"."""
    def champion(number):
        return by_number.get(str(number)) if number and number > 0 else None

    my_cell = session.get("localPlayerCellId")
    locked, bans = set(), set()
    for group in session.get("actions") or []:
        for action in group:
            if action.get("completed"):
                if action.get("type") == "pick":
                    locked.add(action.get("actorCellId"))
                elif action.get("type") == "ban":
                    bans.add(champion(action.get("championId")))
    for side in ("myTeamBans", "theirTeamBans"):
        bans |= {champion(n) for n in (session.get("bans") or {}).get(side) or []}

    can_ban = any(action.get("type") == "ban" and action.get("actorCellId") == my_cell and not action.get("completed")
                  for group in session.get("actions") or [] for action in group)
    me, allies = None, []
    for p in session.get("myTeam") or []:
        entry = {"champion": champion(p.get("championId")) or champion(p.get("championPickIntent")),
                 "role": CLIENT_ROLES.get((p.get("assignedPosition") or "").lower())}
        if p.get("cellId") == my_cell:
            me = {**entry, "locked": my_cell in locked}
        elif entry["champion"]:
            allies.append(entry)
    enemies = [{"champion": champion(p.get("championId")),
                "role": CLIENT_ROLES.get((p.get("assignedPosition") or "").lower())}
               for p in session.get("theirTeam") or []]
    return {"me": me or {"champion": None, "role": None, "locked": False}, "allies": allies,
            "enemies": [e for e in enemies if e["champion"]], "bans": bans - {None}, "can_ban": can_ban,
            "aram": bool(session.get("benchEnabled")), "number": session.get("gameId") or None}


def guess_roles(champions, played, fixed):
    """The most likely role of every enemy, as {champion: role}. Everyone gets a different role.

    played: {champion: {role: games}} from real games. fixed: the roles that are known already.
    """
    def chance(champion, role):
        if champion in fixed:
            return 1 if fixed[champion] == role else 1e-9
        games = played.get(champion, {})  # Our own list counts like three games, so it only decides for rare champions.
        return (games.get(role, 0) + (3 if ROLE_OF.get(champion, "Top") == role else .2)) / (sum(games.values()) + 3.8)
    champions = champions[:len(ROLES)]
    best = max(permutations(ROLES, len(champions)), key=lambda roles: prod(map(chance, champions, roles)))
    return dict(zip(champions, best))


def with_rival(select, played, chosen=None):
    """Find out whom you play against. Returns select with a role for every enemy, "rival" and "told".

    League tells the roles of your own team only. chosen is the champion you told the app, then "told" is True. Without it
    the app guesses from the roles the enemies are usually played in. Then "guess" of that enemy is True.
    """
    role, enemies = select["me"]["role"], [dict(e) for e in select["enemies"]]
    if select["aram"] or not role:
        return {**select, "rival": None, "told": False}
    if chosen and len(enemies) < 5 and chosen not in {e["champion"] for e in enemies} | select["bans"]:
        enemies.append({"champion": chosen, "role": None, "expected": True})  # You know it before League shows it.
    told = chosen in {e["champion"] for e in enemies}
    fixed = {e["champion"]: e["role"] for e in enemies if e["role"] and not (told and e["role"] == role)}
    if told:
        fixed[chosen] = role
    roles = guess_roles([e["champion"] for e in enemies], played, fixed)
    for enemy in enemies:
        enemy.update(role=roles.get(enemy["champion"]), guess=enemy["champion"] not in fixed)
    return {**select, "enemies": enemies, "told": told, "rival": next((e["champion"] for e in enemies if e["role"] == role), None)}


def against(key, rival, role, champions, lanes, own_games):
    """What is known about you with this champion against this opponent."""
    alone = {"me": {"role": role}, "allies": [], "enemies": [{"champion": rival, "role": role}], "bans": set(), "aram": False}
    rating, style = rate_pick(key, role, alone, champions), style_of(rival, champions)
    share = OWN_AD_SHARE.get(rival, AD_SHARE[style])
    met = [g["win"] for g in own_games if g["role"] == role and g["rival"] and g["rival"]["champion"] == rival]
    return {"damage": "attack damage" if share > .6 else "magic damage" if share < .4 else "attack and magic damage",
            "ranged": champions[rival]["attackrange"] > 300, "real": lanes.get((key, rival), (0, 0)), "own": (len(met), sum(met)),
            "good": rating["good"], "bad": rating["bad"]}


def make_sample(role):
    """A made-up champ select for testing."""
    allies = {"Top": "malphite", "Jungle": "vi", "Mid": "ahri", "Bot": "jinx", "Support": "lulu"}
    enemies = ("zed", "warwick", "caitlyn", "leona", "drmundo")  # Without roles, like in League.
    return {"me": {"champion": None, "role": role, "locked": False},
            "allies": [{"champion": c, "role": r} for r, c in allies.items() if r != role],
            "enemies": [{"champion": c, "role": None} for c in enemies],
            "bans": {"yasuo", "draven", "thresh"}, "can_ban": True, "aram": False, "number": None}


# ---------- What champions are good at ----------

USUAL_ROLE = {
    "Bot": "Aphelios Ashe Caitlyn Corki Draven Ezreal Jhin Jinx Kaisa Kalista KogMaw Lucian MissFortune Nilah Samira "
           "Sivir Smolder Tristana Twitch Varus Vayne Xayah Yunara Zeri",
    "Support": "Alistar Bard Blitzcrank Braum Janna Karma Leona Lulu Milio Morgana Nami Nautilus Pyke Rakan Rell Renata "
               "Senna Seraphine Sona Soraka Taric Thresh Yuumi Zilean Brand Velkoz Xerath Zyra Lux",
    "Jungle": "Amumu Belveth Briar Diana Ekko Elise Evelynn Fiddlesticks Graves Hecarim Ivern JarvanIV Karthus Kayn "
              "Khazix Kindred LeeSin Lillia MasterYi Nidalee Nocturne Nunu Rammus RekSai Rengar Sejuani Shaco Shyvana "
              "Skarner Udyr Vi Viego Volibear Warwick MonkeyKing XinZhao Zac",
    "Mid": "Ahri Akali Akshan Anivia Annie AurelionSol Aurora Azir Cassiopeia Fizz Galio Hwei Kassadin Katarina Leblanc "
           "Lissandra Locke Malzahar Mel Naafiri Neeko Orianna Qiyana Ryze Sylas Syndra Taliyah Talon TwistedFate "
           "Veigar Vex Viktor Vladimir Yasuo Yone Zed Ziggs Zoe",
}
ROLE_OF = {c.lower(): role for role, names in USUAL_ROLE.items() for c in names.split()}  # Everyone else: Top.

DASHERS = name_set("Ahri Akali Ambessa Aurora Camille Corki Fiora Fizz Gnar Gwen Irelia JarvanIV Kalista Khazix Kindred "
                   "KSante Leblanc LeeSin Lucian Naafiri Nidalee Nilah Pyke Qiyana Rakan RekSai Renekton Riven Samira "
                   "Sylas Talon Tristana Tryndamere Vayne Vi Viego Yasuo Yone Zac Zeri Zoe")
ANTI_DASH = name_set("Poppy Taliyah Cassiopeia Vex")
BLOCKERS = name_set("Yasuo Samira Braum Mel")
NEEDS_SHOTS = name_set("Ahri Aphelios Ashe Caitlyn Corki Draven Ezreal Jhin Jinx Kalista KogMaw Lucian Lux MissFortune "
                       "Morgana Nidalee Sivir Tristana Twitch TwistedFate Varus Vayne Xayah Yunara Nami Seraphine Sona "
                       "Zoe Blitzcrank Thresh")
ANTI_ATTACK = name_set("Jax Shen Teemo Malphite Rammus Nilah Nasus")
DIVERS = name_set("Akali Briar Camille Diana Ekko Evelynn Fizz Hecarim Irelia JarvanIV Kassadin Katarina Kayn Khazix "
                  "Leblanc LeeSin Locke Malphite Naafiri Nocturne Qiyana Rengar Shaco Talon Vi Viego Warwick "
                  "XinZhao Zed MonkeyKing Yone")
SAFE = name_set("Ezreal Tristana Vayne Xayah Caitlyn Kaisa Lucian Zeri Samira Lissandra Ahri Vex Leblanc Kassadin Fizz "
                "Malzahar Zoe Akali Ekko Corki Nilah Aurora Locke")
TANK_KILLERS = name_set("Vayne KogMaw Kaisa Varus Fiora Gwen Cassiopeia Lillia Trundle Camille Belveth MasterYi Brand "
                        "Kindred Kayle Smolder Darius")
LONG_RANGE = name_set("Ashe Brand Caitlyn Ezreal Hwei Jayce Jhin Karma Lux Mel Nidalee Senna Syndra Varus Velkoz Xerath "
                      "Ziggs Zoe Zyra")
ENGAGE = name_set("Alistar Amumu Annie Blitzcrank Camille Diana Galio Gragas Hecarim JarvanIV Kennen Leona Malphite "
                  "Maokai MonkeyKing Nautilus Nocturne Ornn Rakan Rell Sejuani Sett Sion Skarner Thresh Vi Zac "
                  "Ashe Fiddlesticks Lissandra")
HOOKS = name_set("Blitzcrank Leona Nautilus Pyke Rell Thresh Alistar")
HYPER = name_set("Aphelios Jinx Kaisa Kayle KogMaw MasterYi Smolder Tristana Twitch Vayne Xayah Yunara Zeri")
PROTECTORS = name_set("Braum Janna Karma Lulu Milio Nami Renata Soraka Taric Yuumi Zilean Shen Poppy")
SOFT_STYLES = {"crit", "onhit", "adcaster", "mage", "enchanter", "lethality"}


KNOCK_UPS = name_set("Alistar Azir Blitzcrank Camille Chogath Diana Draven Gragas Janna JarvanIV KSante LeeSin Malphite Maokai Nami Nautilus "
                     "Ornn Pyke Poppy Rakan RekSai Rell Riven Sion Skarner TahmKench Taliyah Thresh Tristana Vayne Vi Volibear "
                     "MonkeyKing XinZhao Yone Zac Zyra")
# Damage on a whole group of enemies. It is best when somebody holds them together.
WIDE_DAMAGE = name_set("Annie AurelionSol Brand Fiddlesticks Hwei Karthus Katarina Kennen Lillia MissFortune Orianna Rumble Samira Seraphine "
                       "Syndra Swain Veigar Velkoz Viktor Xerath Yasuo Ziggs Zyra")

LANE_ENOUGH = 30  # A matchup counts from this many real games on.
CHAMPION_ENOUGH = 50  # A champion's own win rate counts from this many real games on.
PULL = 30  # Win rates are pulled towards the average by this many games, so a few lucky games count less.


def style_of(key, champions):
    champ = champions.get(key)
    return STYLE_OF.get(key) or (guess_style(champ) if champ else "fighter")


def named(keys, champions, limit=2):
    return " and ".join(champions[k]["name"] for k in list(keys)[:limit])


def add_up(lanes, key):
    """(games, wins) of one champion against everyone. "lanes" is {(champion, opponent): (games, wins)} for one role."""
    found = [result for (champion, _), result in lanes.items() if champion == key]
    return sum(games for games, _ in found), sum(wins for _, wins in found)


def careful(games, wins, average=.5):
    """A win rate that is pulled towards the average when there are few games."""
    return (wins + PULL * average) / (games + PULL)


def team_needs(allies, champions):
    """What a team with these champions is missing, the most important thing first. Nothing before two champions are known."""
    if len(allies) < 2:
        return []
    styles, needs = [style_of(a, champions) for a in allies], []
    # Supports who heal and tanks do little damage, so they hardly say what kind of damage a team has.
    weights = [DAMAGE_ROLE.get(s, 1) for s in styles]
    ad = sum(OWN_AD_SHARE.get(a, AD_SHARE[s]) * w for a, s, w in zip(allies, styles, weights)) / sum(weights)
    if ad > .66:
        needs.append("magic damage")
    elif ad < .34:
        needs.append("physical damage")
    if len(allies) >= 3:
        if "tank" not in styles and styles.count("fighter") < 2:
            needs.append("a front line")
        if not any(a in HEAVY_CC | ENGAGE for a in allies):
            needs.append("crowd control")
        elif not any(a in ENGAGE for a in allies):
            needs.append("somebody who starts fights")
    return needs


def rate_pick(key, role, select, champions, lanes=None):
    """Return {"score", "good", "bad", "real"} for one champion. 50 is neutral. "real" is (games, wins) in this role."""
    allies = [a["champion"] for a in select["allies"]]
    enemies = [e["champion"] for e in select["enemies"]]
    style = style_of(key, champions)
    ally_styles = [style_of(a, champions) for a in allies]
    enemy_styles = {e: style_of(e, champions) for e in enemies}
    score, good, bad = 50, [], []

    def add(points, text):
        nonlocal score
        score += points
        (good if points > 0 else bad).append((abs(points), text))

    # The enemy most likely in your lane.
    lane = [e["champion"] for e in select["enemies"] if (e["role"] or ROLE_OF.get(e["champion"], "Top")) == role]
    if role in ("Bot", "Support"):
        lane += [e["champion"] for e in select["enemies"] if (e["role"] or ROLE_OF.get(e["champion"], "Top"))
                 == ("Support" if role == "Bot" else "Bot")]

    def lane_weight(found, base):
        return base + (4 if any(f in lane for f in found) else 0)

    # Your team: what it is missing, and who works well together.
    needs, mine, last = team_needs(allies, champions), OWN_AD_SHARE.get(key, AD_SHARE[style]), len(allies) >= 4
    if "magic damage" in needs:
        if mine < .4:
            add(12 if last else 9, "gives your team the magic damage it is missing")
        elif mine > .8 and len(allies) >= 3:
            add(-9, "makes your team nearly all physical, so armor stops everyone")
    if "physical damage" in needs:
        if mine > .6:
            add(12 if last else 9, "gives your team the physical damage it is missing")
        elif mine < .2 and len(allies) >= 3:
            add(-9, "makes your team nearly all magic, so magic resist stops everyone")
    if "a front line" in needs:
        if style == "tank":
            add(12, "gives your team a front line")
        elif style == "fighter":
            add(7, "can stand in front, your team has nobody for that")
        elif last and role != "Bot":
            add(-4, "your team still has nobody who can stand in front")
    if "crowd control" in needs and key in HEAVY_CC | ENGAGE:
        add(8, "brings the crowd control your team is missing")
    elif "somebody who starts fights" in needs and key in ENGAGE:
        add(7, "can start fights, which your team is missing")
    if key in WIDE_DAMAGE and (starters := [a for a in allies if a in ENGAGE]):
        add(4 + 2 * min(2, len(starters)), f"your area damage follows up on {named(starters, champions)}")
    if key in ("yasuo", "yone") and (lifters := [a for a in allies if a in KNOCK_UPS]):
        add(4 + 2 * min(2, len(lifters)), f"{named(lifters, champions)} can knock enemies up for you")
    elif key in KNOCK_UPS and "yasuo" in allies:
        add(5, "your knock-up sets up Yasuo's ultimate")
    jumpers, pokers = [a for a in allies if a in DIVERS], [a for a in allies if a in LONG_RANGE]
    if key in DIVERS and len(jumpers) >= 2:
        add(5, f"jumps in together with {named(jumpers, champions)}")
    if key in LONG_RANGE and len(pokers) >= 2:
        add(5, f"wears them down from range together with {named(pokers, champions)}")
    carries = [a for a in allies if a in HYPER]
    helpers = [a for a in allies if a in PROTECTORS]
    if key in PROTECTORS and carries:
        add(8, f"protects {named(carries, champions)}")
    if key in HYPER and helpers:
        add(7, f"{named(helpers, champions)} can protect you")

    # The enemies
    tanky = [e for e in enemies if enemy_styles[e] in ("tank",) or e in name_set("Darius Garen Mordekaiser Volibear Nasus")]
    if len(tanky) >= 2:
        if key in TANK_KILLERS:
            add(10, f"strong against tanks like {named(tanky, champions)}")
        elif style == "lethality":
            add(-9, f"struggles to kill {named(tanky, champions)}")
    soft = [e for e in enemies if enemy_styles[e] in SOFT_STYLES and e not in SAFE]
    if len(soft) >= 3 and (style == "lethality" or key in DIVERS):
        add(8, f"can jump on {named(soft, champions)}")
    dashers = [e for e in enemies if e in DASHERS]
    if key in ANTI_DASH and dashers:
        add(lane_weight(dashers, 5 + 2 * len(dashers)), f"stops the dashes of {named(dashers, champions)}")
    stoppers = [e for e in enemies if e in ANTI_DASH]
    if key in DASHERS and stoppers:
        add(-lane_weight(stoppers, 5), f"{named(stoppers, champions)} punishes your dashes")
    walls = [e for e in enemies if e in BLOCKERS]
    if key in NEEDS_SHOTS and walls:
        add(-lane_weight(walls, 5), f"{named(walls, champions)} can stop your shots")
    shooters = [e for e in enemies if e in NEEDS_SHOTS]
    if key in BLOCKERS and shooters:
        add(lane_weight(shooters, 4), f"stops shots from {named(shooters, champions)}")
    attackers = [e for e in enemies if enemy_styles[e] in ("crit", "onhit", "aphit")]
    if key in ANTI_ATTACK and attackers:
        add(lane_weight(attackers, 3 + 3 * len(attackers)), f"strong against attackers like {named(attackers, champions)}")
    blockers = [e for e in enemies if e in ANTI_ATTACK]
    if style in ("crit", "onhit", "aphit") and blockers:
        add(-lane_weight(blockers, 4), f"{named(blockers, champions)} weakens your attacks")
    divers = [e for e in enemies if e in DIVERS]
    if style in ("crit", "onhit", "adcaster", "mage", "enchanter") and divers:
        if key in SAFE:
            add(3 + 2 * min(3, len(divers)), f"can escape {named(divers, champions)}")
        elif len(divers) >= 2 or any(d in lane for d in divers):
            add(-4 - 3 * min(3, len(divers)), f"easy target for {named(divers, champions)}")
    if style == "tank" and len(divers) >= 2:
        add(5, f"can stop {named(divers, champions)} from reaching your carries")
    lockers = [e for e in enemies if e in HEAVY_CC]
    if len(lockers) >= 3 and (style == "lethality" or key in HYPER or style == "crit"):
        add(-6, f"a lot of crowd control from {named(lockers, champions)}")
    if role in ("Bot", "Support"):
        hooks = [e for e in lane if e in HOOKS]
        if hooks and style in ("crit", "onhit", "adcaster", "mage", "enchanter"):
            if key in SAFE:
                add(5, f"can dodge {named(hooks, champions)} in lane")
            elif key not in LONG_RANGE:
                add(-5, f"{named(hooks, champions)} can catch you in lane")
    reach = champions.get(key, {}).get("attackrange", 500)
    direct = [e["champion"] for e in select["enemies"] if (e["role"] or ROLE_OF.get(e["champion"], "Top")) == role]
    for e in [d for d in direct if champions[d]["attackrange"] > 300][:1]:
        gap = reach - champions[e]["attackrange"]
        if reach > 300 and gap >= 75:
            add(5, f"outranges {champions[e]['name']} in lane")
        elif reach > 300 and gap <= -75:
            add(-5, f"{champions[e]['name']} outranges you in lane")
    healers = [e for e in enemies if heal_size({"key": e}) >= .7]
    if len(healers) >= 2 and style in ("lethality",):
        add(-3, f"{named(healers, champions)} can heal your burst back")

    # Real games
    real = add_up(lanes or {}, key)
    average = careful(*real)
    if real[0] >= CHAMPION_ENOUGH and abs(average - .5) >= .01:
        add(round((average - .5) * 200), f"won {real[1] / real[0]:.0%} of {real[0]} real games as {role}")
    for e in direct:
        games, wins = (lanes or {}).get((key, e), (0, 0))
        points = round((careful(games, wins, average) - average) * 240)
        if games >= LANE_ENOUGH and points:
            add(points, f"won {wins / games:.0%} of {games} real games against {champions[e]['name']}")

    good.sort(key=lambda t: -t[0])
    bad.sort(key=lambda t: -t[0])
    return {"key": key, "name": champions[key]["name"], "score": int(max(5, min(95, score))), "real": real,
            "good": [t for _, t in good], "bad": [t for _, t in bad]}


# ---------- Bans ----------

def ban_ideas(select, mains, champions, lanes, own_games):
    """Up to three champions that are hard for your champions, as [(name, reason)]. The hardest one is first.

    Real games count first, together with your own games. Only when they do not give three ideas, our own rules help.
    """
    role = select["me"]["role"]
    own = [g for g in own_games if g["role"] == role and g["rival"]]
    mine = [c for c in mains.get(role) or [] if c in champions]
    if not mine:  # No champions chosen for this role: take the three you really played most.
        played = [g["champion"] for g in own if g["champion"] in champions]
        mine = sorted(set(played), key=lambda c: (-played.count(c), c))[:3]
    if not role or not mine:
        return []
    out = {p["champion"] for p in select["allies"] + select["enemies"]} | select["bans"] | set(mine)
    everyone = sum(games for games, _ in lanes.values()) / 2  # Every game is counted for both sides.
    average = {c: careful(*add_up(lanes, c)) for c in mine}
    who = champions[mine[0]]["name"] if len(mine) == 1 else "Your champions"
    ideas = []
    for enemy in ({rival for _, rival in lanes} | {g["rival"]["champion"] for g in own}) - out:
        if enemy not in champions:
            continue
        name, harm, reasons = champions[enemy]["name"], 0, []
        met = [(c, *lanes[c, enemy]) for c in mine if (c, enemy) in lanes]
        games, wins = sum(m[1] for m in met), sum(m[2] for m in met)
        share = add_up(lanes, enemy)[0] / everyone if everyone else 0
        if games >= LANE_ENOUGH:
            expected = sum(m[1] * average[m[0]] for m in met) / games
            harm = expected - careful(games, wins, expected)
            if harm >= .01:
                reasons.append(f"{who} won {wins / games:.0%} of {games} real games against {name}, "
                               f"who is in {share:.0%} of all games")
        faced = [g["win"] for g in own if g["rival"]["champion"] == enemy]
        if faced.count(False) >= 3 and faced.count(False) * 3 >= len(faced) * 2:
            harm = max(harm, 0) + (faced.count(False) + 5) / (len(faced) + 10) - .5
            reasons.append(f"you lost {faced.count(False)} of {len(faced)} games against {name}")
        if reasons:
            ideas.append((harm * max(share, .03), name, enemy, ", and ".join(reasons)))
    ideas.sort(key=lambda i: (-i[0], i[1]))

    if len(ideas) < 3:
        ruled = []
        for enemy in {c for c, usual in ROLE_OF.items() if usual == role and c in champions} - out - {i[2] for i in ideas}:
            alone = {**select, "allies": [], "enemies": [{"champion": enemy, "role": role}]}
            hurt = [(c, next((t for t in rate_pick(c, role, alone, champions)["bad"] if "outranges" not in t), None)) for c in mine]
            texts = [text for _, text in hurt if text]  # Range alone is no reason to ban someone.
            if texts:
                reason = max(sorted(set(texts)), key=texts.count)
                names = [champions[c]["name"] for c, text in hurt if text == reason]
                names = " and ".join(filter(None, (", ".join(names[:-1]), names[-1])))
                ruled.append((-len(texts), -add_up(lanes, enemy)[0], champions[enemy]["name"], enemy,
                              f"{names}: {reason} (our own rule)"))
        ideas += [r[1:] for r in sorted(ruled)[:3 - len(ideas)]]
    return [(name, reason[0].upper() + reason[1:]) for _, name, _, reason in ideas[:3]]


# ---------- Runes ----------

# keystone, three main-tree runes, second tree, two runes, three small stats
PAGES = {
    "crit": ("Precision", ["Lethal Tempo", "Presence of Mind", "Legend: Bloodline", "Cut Down"],
             "Inspiration", ["Magical Footwear", "Biscuit Delivery"], ["Attack speed", "Adaptive force", "Health"]),
    "onhit": ("Precision", ["Press the Attack", "Triumph", "Legend: Alacrity", "Cut Down"],
              "Inspiration", ["Magical Footwear", "Biscuit Delivery"], ["Attack speed", "Adaptive force", "Health"]),
    "adcaster": ("Precision", ["Press the Attack", "Presence of Mind", "Legend: Alacrity", "Cut Down"],
                 "Inspiration", ["Magical Footwear", "Biscuit Delivery"], ["Adaptive force", "Adaptive force", "Health"]),
    "lethality": ("Domination", ["Electrocute", "Sudden Impact", "Sixth Sense", "Treasure Hunter"],
                  "Sorcery", ["Transcendence", "Scorch"], ["Adaptive force", "Adaptive force", "Health"]),
    "fighter": ("Precision", ["Conqueror", "Triumph", "Legend: Haste", "Last Stand"],
                "Resolve", ["Bone Plating", "Overgrowth"], ["Adaptive force", "Adaptive force", "Health"]),
    "mage": ("Sorcery", ["Arcane Comet", "Manaflow Band", "Transcendence", "Gathering Storm"],
             "Inspiration", ["Magical Footwear", "Biscuit Delivery"], ["Attack speed", "Adaptive force", "Health"]),
    "burst": ("Domination", ["Electrocute", "Sudden Impact", "Sixth Sense", "Ultimate Hunter"],
              "Sorcery", ["Transcendence", "Scorch"], ["Attack speed", "Adaptive force", "Health"]),
    "battlemage": ("Precision", ["Conqueror", "Triumph", "Legend: Haste", "Last Stand"],
                   "Sorcery", ["Transcendence", "Gathering Storm"], ["Attack speed", "Adaptive force", "Health"]),
    "aphit": ("Precision", ["Press the Attack", "Triumph", "Legend: Alacrity", "Cut Down"],
              "Sorcery", ["Transcendence", "Gathering Storm"], ["Attack speed", "Adaptive force", "Health"]),
    "enchanter": ("Sorcery", ["Summon Aery", "Manaflow Band", "Transcendence", "Scorch"],
                  "Resolve", ["Bone Plating", "Revitalize"], ["Ability haste", "Adaptive force", "Health"]),
    "tank": ("Resolve", ["Grasp of the Undying", "Demolish", "Second Wind", "Overgrowth"],
             "Inspiration", ["Magical Footwear", "Biscuit Delivery"], ["Ability haste", "Scaling health", "Health"]),
    "engage": ("Resolve", ["Aftershock", "Font of Life", "Bone Plating", "Unflinching"],
               "Inspiration", ["Biscuit Delivery", "Cosmic Insight"], ["Ability haste", "Scaling health", "Health"]),
    # Pages for champions whose usual main rune is not in the usual tree of their style.
    "hunter": ("Domination", ["Hail of Blades", "Sudden Impact", "Sixth Sense", "Treasure Hunter"],
               "Precision", ["Triumph", "Legend: Alacrity"], ["Attack speed", "Adaptive force", "Health"]),
    "hunter tank": ("Domination", ["Hail of Blades", "Taste of Blood", "Sixth Sense", "Ultimate Hunter"],
                    "Resolve", ["Second Wind", "Overgrowth"], ["Ability haste", "Scaling health", "Health"]),
    "first strike": ("Inspiration", ["First Strike", "Magical Footwear", "Biscuit Delivery", "Cosmic Insight"],
                     "Sorcery", ["Transcendence", "Gathering Storm"], ["Attack speed", "Adaptive force", "Health"]),
    "first strike attack": ("Inspiration", ["First Strike", "Magical Footwear", "Biscuit Delivery", "Cosmic Insight"],
                            "Domination", ["Sudden Impact", "Treasure Hunter"], ["Adaptive force", "Adaptive force", "Health"]),
    "glacial": ("Inspiration", ["Glacial Augment", "Hextech Flashtraption", "Biscuit Delivery", "Cosmic Insight"],
                "Resolve", ["Bone Plating", "Unflinching"], ["Ability haste", "Scaling health", "Health"]),
    "guardian": ("Resolve", ["Guardian", "Font of Life", "Bone Plating", "Revitalize"],
                 "Inspiration", ["Biscuit Delivery", "Cosmic Insight"], ["Ability haste", "Scaling health", "Health"]),
    "grasp fighter": ("Resolve", ["Grasp of the Undying", "Demolish", "Second Wind", "Overgrowth"],
                      "Precision", ["Triumph", "Last Stand"], ["Adaptive force", "Adaptive force", "Health"]),
    "sorcery attack": ("Sorcery", ["Deathfire Touch", "Manaflow Band", "Transcendence", "Gathering Storm"],
                       "Precision", ["Presence of Mind", "Cut Down"], ["Adaptive force", "Adaptive force", "Health"]),
    "sorcery fighter": ("Sorcery", ["Stormraider's Surge", "Manaflow Band", "Transcendence", "Gathering Storm"],
                        "Precision", ["Triumph", "Last Stand"], ["Adaptive force", "Adaptive force", "Health"]),
    "sorcery tank": ("Sorcery", ["Stormraider's Surge", "Manaflow Band", "Transcendence", "Gathering Storm"],
                     "Resolve", ["Bone Plating", "Overgrowth"], ["Adaptive force", "Adaptive force", "Health"]),
}
# Champions with a second tree and small stats of their own: {champion: (main tree it belongs to, second tree, runes, small stats, why)}.
OWN_SECOND = {
    "viktor": ("Sorcery", "Precision", ["Legend: Haste", "Cut Down"], ["Attack speed", "Adaptive force", "Scaling health"],
               "Legend: Haste and Cut Down: your abilities come back faster and hurt healthy enemies more"),
}
TREES = {"Precision": ("Lethal Tempo", "Press the Attack", "Fleet Footwork", "Conqueror"),
         "Domination": ("Electrocute", "Dark Harvest", "Hail of Blades"),
         "Sorcery": ("Summon Aery", "Arcane Comet", "Stormraider's Surge", "Deathfire Touch"),
         "Resolve": ("Grasp of the Undying", "Aftershock", "Guardian"),
         "Inspiration": ("First Strike", "Glacial Augment", "Unsealed Spellbook")}
BURST_MAGES = name_set("Akali Ekko Elise Evelynn Fizz Katarina Kassadin Leblanc Locke Annie Nidalee Diana Sylas Ahri Neeko "
                       "Lissandra")
KEYSTONES = {  # Our own choice for champions whose players do not agree on one. Must be in the tree of their page.
    "ashe": "Lethal Tempo", "caitlyn": "Fleet Footwork", "draven": "Press the Attack", "lucian": "Press the Attack",
    "missfortune": "Press the Attack", "jhin": "Fleet Footwork", "sivir": "Fleet Footwork", "samira": "Conqueror",
    "tristana": "Press the Attack", "ezreal": "Conqueror", "kogmaw": "Lethal Tempo", "varus": "Lethal Tempo",
    "twitch": "Lethal Tempo", "yasuo": "Lethal Tempo", "yone": "Lethal Tempo", "jax": "Conqueror",
    "warwick": "Press the Attack", "vayne": "Press the Attack", "gwen": "Conqueror", "thresh": "Aftershock",
}


def choose_page(key, role, style):
    """Return (name of the rune page, main rune). The main rune is the usual one when most players take the same."""
    kind = style
    if style == "mage" and key in BURST_MAGES:
        kind = "burst"
    if style == "tank" and role in ("Support", "Jungle"):
        kind = "engage"
    usual = builds.main_rune(key, role)
    if not usual:
        own = KEYSTONES.get(key)
        return kind, own if own in TREES[PAGES[kind][0]] else PAGES[kind][1][0]
    tree = next(t for t, names in TREES.items() if usual in names)
    if tree != PAGES[kind][0]:
        magic = style in ("mage", "battlemage", "aphit")
        kind = {
            "Precision": "onhit" if usual != "Conqueror" else "battlemage" if magic else "fighter",
            "Domination": "burst" if magic or style == "enchanter" else "hunter tank" if style == "tank" else "hunter",
            "Inspiration": "glacial" if usual == "Glacial Augment" else "first strike" if magic else "first strike attack",
            "Resolve": "guardian" if style == "enchanter" else "grasp fighter",
            "Sorcery": "mage" if magic else "sorcery tank" if style == "tank" else
                       "sorcery fighter" if style in ("fighter", "lethality") else "sorcery attack",
        }[tree]
    return kind, usual


def pick_runes(key, role, select, champions):
    """Return the rune page and why parts of it were changed for this match."""
    rival = select.get("rival")
    enemies = sorted((e["champion"] for e in select["enemies"]), key=lambda e: e != rival)  # Your opponent is named first.
    style = style_of(key, champions)
    kind, main_rune = choose_page(key, role, style)
    tree, runes, second, extra, small = PAGES[kind]
    runes, extra, small, why = [main_rune, *runes[1:]], list(extra), list(small), []
    if builds.main_rune(key, role):
        counted_as = builds.for_champion(key, role)[0]["role"]
        why.append(f"{main_rune}: usual main rune for {champions[key]['name']}"
                   + (f" as {counted_as}" if counted_as != role else ""))
    if key in OWN_SECOND and OWN_SECOND[key][0] == tree:
        _, second, extra, small, reason = OWN_SECOND[key]
        extra, small = list(extra), list(small)
        why.append(reason)
    if small[0] == "Attack speed" and style in ("mage", "battlemage"):
        why.append("Attack speed as the first small stat: last hits and hits between your abilities get easier")
    if not champions[key].get("mana", True):  # These runes give mana.
        runes = [{"Manaflow Band": "Nimbus Cloak", "Presence of Mind": "Triumph"}.get(r, r) for r in runes]
        extra = [{"Manaflow Band": "Nimbus Cloak", "Presence of Mind": "Triumph"}.get(r, r) for r in extra]
    if role == "Jungle" and tree == "Inspiration":
        runes[2] = "Triple Tonic"  # Biscuits are for the lane.

    tanks = [e for e in enemies if style_of(e, champions) == "tank"]
    lockers = [e for e in enemies if e in HEAVY_CC]
    divers = [e for e in enemies if e in DIVERS]
    poke = [e for e in enemies if e in LONG_RANGE]
    soft = [e for e in enemies if style_of(e, champions) in SOFT_STYLES]
    if tree == "Precision" and runes[3] != "Last Stand":
        if len(tanks) >= 1:
            runes[3] = "Cut Down"
            why.append(f"Cut Down: extra damage to high-health enemies like {named(tanks, champions)}")
        elif len(soft) >= 3:
            runes[3] = "Coup de Grace"
            why.append(f"Coup de Grace: finishes low-health enemies like {named(soft, champions)}")
    if second == "Resolve" and kind != "enchanter" or tree == "Resolve":
        spot = (runes, 2) if tree == "Resolve" else (extra, 0)
        if rival in LONG_RANGE and role != "Jungle":
            spot[0][spot[1]] = "Second Wind"
            why.append(f"Second Wind: heals back damage from {champions[rival]['name']} in your lane")
        elif rival in DIVERS and role != "Jungle":
            spot[0][spot[1]] = "Bone Plating"
            why.append(f"Bone Plating: softens the burst of {champions[rival]['name']} in your lane")
        elif len(poke) > len(divers):
            spot[0][spot[1]] = "Second Wind"
            why.append(f"Second Wind: heals back damage from {named(poke, champions)}")
        elif divers:
            spot[0][spot[1]] = "Bone Plating"
            why.append(f"Bone Plating: softens the burst of {named(divers, champions)}")
    if role == "Jungle" and second == "Inspiration":
        extra = ["Magical Footwear", "Cosmic Insight"]
    if len(lockers) >= 3:
        small[2] = "Tenacity and slow resist"
        why.append(f"Tenacity: shortens crowd control from {named(lockers, champions)}")
    elif tree == "Domination" and len(tanks) >= 2:
        why.append(f"Burst runes are weaker against {named(tanks, champions)}")
    return {"tree": tree, "runes": runes, "second": second, "extra": extra, "small": small, "why": why}


# ---------- Summoner spells ----------

def pick_spells(key, role, select, champions):
    """Return ([spell, spell], reason, other option or None)."""
    enemies = sorted((e["champion"] for e in select["enemies"]), key=lambda e: e != select.get("rival"))
    style = style_of(key, champions)
    lockers = [e for e in enemies if e in HEAVY_CC]
    divers = [e for e in enemies if e in DIVERS]
    healers = [e for e in enemies if e in HEALERS]
    if select["aram"]:
        return ["Flash", "Ghost" if style in ("fighter", "tank") else "Barrier"], "Good in constant fights", None
    if role == "Jungle":
        if key in name_set("Hecarim Nunu Shyvana Udyr MasterYi Lillia Olaf Rammus"):
            return ["Smite", "Ghost"], "Ghost helps you run at enemies", "Flash is the safer choice"
        return ["Smite", "Flash"], "Smite is needed in the jungle", None
    if role == "Bot" or style in ("crit", "onhit", "adcaster") and role != "Top":
        if len(lockers) >= 3:
            return ["Flash", "Cleanse"], f"Cleanse removes crowd control from {named(lockers, champions)}", \
                "Barrier if their burst is the bigger problem"
        why = f"Barrier absorbs the burst of {named(divers, champions)}" if divers else "Barrier wins close fights in lane"
        return ["Flash", "Barrier"], why, "Cleanse if you keep getting locked down" if lockers else None
    if role == "Support":
        if style == "enchanter" and divers:
            return ["Flash", "Exhaust"], f"Exhaust weakens {named(divers, champions)} when they jump in", "Ignite for more kill pressure"
        why = f"Ignite also cuts the healing of {named(healers, champions)}" if healers else "Ignite adds kill pressure in lane"
        return ["Flash", "Ignite"], why, f"Exhaust against {named(divers, champions)}" if divers else None
    if role == "Mid":
        if key in BURST_MAGES or style == "lethality":
            return ["Flash", "Ignite"], "Ignite helps you finish kills", "Teleport for a safer lane"
        if len(lockers) >= 3:
            return ["Flash", "Cleanse"], f"Cleanse removes crowd control from {named(lockers, champions)}", "Teleport for a safer lane"
        return ["Flash", "Teleport"], "Teleport lets you come back to lane and join fights", \
            f"Barrier against {named(divers, champions)}" if divers else "Ignite for more kill pressure"
    if key in name_set("Olaf Singed Nasus Darius Garen Tryndamere"):
        return ["Flash", "Ghost"], "Ghost helps you stay on enemies", "Teleport for a safer lane"
    return ["Flash", "Teleport"], "Teleport lets you come back to lane and join fights", "Ignite for more kill pressure"


def advise_select(select, mains, champions, lanes=None):
    """Rank your champions for the role you have. Everything here is optional input."""
    role = select["me"]["role"]
    chosen = mains.get(role, []) if role else sorted({c for names in mains.values() for c in names})
    taken = {p["champion"] for p in select["allies"] + select["enemies"]} | select["bans"]
    ranked = [rate_pick(c, role, select, champions, lanes) for c in chosen if c in champions and c not in taken]
    ranked.sort(key=lambda r: (-r["score"], r["name"]))
    return {"role": role, "ranked": ranked, "had_list": bool(chosen),
            "out": [champions[c]["name"] for c in chosen if c in taken and c in champions]}


def setup_for(key, select, champions, lanes=None):
    role = select["me"]["role"] or ROLE_OF.get(key, "Top")
    return {"name": champions[key]["name"], "role": role, "runes": pick_runes(key, role, select, champions),
            "spells": pick_spells(key, role, select, champions),
            "rating": rate_pick(key, role, select, champions, lanes)}
