"""What every phase of an autopilot pass shares.

- R: the pass state (dry run, the did/warn/needs lists, the memory file, the read cache).
- act(): every state-changing call; a dry run only logs it.
- Cached game reads (overview, units, cities, production, wars, formations, facts): each is
  fetched once and reused until an action changes what it shows (see _DROPS).
- The memory file (auto_state.json in the runtime folder, CIV6_VAR_DIR), reset automatically when a
  different game is loaded.
- Hex-grid helpers.
"""
import json
import os
import re

from . import client, config, lua, parse, plan

VAR = config.VAR_DIR
MEMORY_FILE = os.path.join(VAR, "auto_state.json")


class Run:
    def __init__(self):
        self.dry = False
        self.did, self.warns, self.needs, self.watch = [], [], [], []
        self.mem = {}
        self.cache = {}
        self.task_repeat = {}  # builder order -> turns it "succeeded" without finishing (whole run)


R = Run()


def begin(dry):
    """Start a pass over the current turn."""
    R.dry = dry
    for lst in (R.did, R.warns, R.needs, R.watch):
        lst.clear()
    R.cache.clear()
    R.mem = load_memory()


def did(msg):
    R.did.append(msg)


def warn(msg):
    R.warns.append(msg)


def need(msg):
    R.needs.append(msg)


def ok(out):
    return not str(out).lstrip().startswith("Error")


def first_line(out):
    s = str(out).strip()
    return s.splitlines()[0] if s else ""


def now_at(out):
    """Where a move left the unit ('now_at:x,y' in the move result), or None."""
    m = re.search(r"now_at:(\d+),(\d+)", str(out))
    return (int(m.group(1)), int(m.group(2))) if m else None


def act(tool, args, label, quiet=False):
    """A state-changing call. quiet: an attempt that may fail; a failure is returned, not logged."""
    if R.dry:
        did(label + (" (if allowed)" if quiet else ""))
        return "DRY"
    try:
        out = client.call(tool, args)
    except Exception as e:
        out = f"Error: {e}"
    invalidate(tool, args)
    if ok(out):
        did(label)
    elif not quiet:
        did(f"{label} FAILED({first_line(out)[:90]})")
    return out


def lua_act(code, name, ctx="ingame"):
    """A state-changing Lua call (formation links); changes units like a unit action does."""
    out = client.lua(code, name, ctx=ctx, locked=True, writes=True)
    invalidate("unit_action")
    return out


# ---------------------------------------------------------------- cached reads

# What each kind of action makes stale. "prod" drops the production options of the city acted on.
_DROPS = {
    "unit_action": ("units", "cities", "formations"),
    "city_action": ("units", "cities"),
    "upgrade_unit": ("units", "overview"),
    "promote_unit": ("units",),
    "purchase_item": ("units", "cities", "overview", "prod"),
    "set_city_production": ("cities", "prod"),
    "recruit_great_person": ("units", "overview"),
    "patronize_great_person": ("units", "overview"),
    "set_research": ("overview",),
}


def invalidate(tool, args=None):
    for key in _DROPS.get(tool, ()):
        if key != "prod":
            R.cache.pop(key, None)
            continue
        cid = (args or {}).get("city_id")
        for k in [k for k in R.cache if isinstance(k, tuple) and k[0] == "prod" and cid in (None, k[1])]:
            del R.cache[k]


def _cached(key, fetch):
    if key not in R.cache:
        R.cache[key] = fetch()
    return R.cache[key]


def overview():
    return _cached("overview", lambda: parse.overview(client.call("get_game_overview")))


def notes_text():
    return _cached("notes", lambda: client.call("get_notifications"))


def _units():
    def fetch():
        txt = client.call("get_units")
        return (txt,) + parse.units(txt)
    return _cached("units", fetch)


def units():
    return _units()[1]


def units_text():
    return _units()[0]


def threats():
    """Visible units of barbarians and of civs at war with us (others are no threat)."""
    foes = enemies()
    return [t for t in _units()[2] if t["owner"] in foes]


def _cities():
    def fetch():
        txt = client.call("get_cities")
        return txt, parse.cities(txt)
    return _cached("cities", fetch)


def cities():
    return _cities()[1]


def cities_text():
    return _cities()[0]


def production(city_id):
    return _cached(("prod", city_id),
                   lambda: parse.prod(client.call("get_city_production", {"city_id": city_id})))


def wars():
    """Names of the civs at war with us (the autopilot never declares war, so once per pass)."""
    def fetch():
        m = re.search(r"WAR\|(.*)", client.lua(lua.WARS, "wars", locked=True))
        return sorted(x.strip() for x in (m.group(1).split(",") if m else []) if x.strip())
    return _cached("wars", fetch)


def enemies():
    return set(wars()) | {"Barbarian"}


def foreign_cities():
    """Tiles of every other major civ's cities (once per pass)."""
    def fetch():
        out = client.lua(lua.FOREIGN_CITIES, "foreign cities", locked=True)
        return [(int(a), int(b)) for a, b in re.findall(r"FC\|(\d+)\|(\d+)", out)]
    return _cached("foreign_cities", fetch)


def formations():
    """{unit id: formation size} for our units (1 = alone)."""
    def fetch():
        out = client.lua(lua.FORMATIONS, "formations", ctx="ingame", locked=True)
        return {int(a): int(b) for a, b in re.findall(r"F\|(\d+)\|(\d+)", out)}
    return _cached("formations", fetch)


def camps():
    """Revealed barbarian camps (a scan of the whole map, once per pass)."""
    def fetch():
        out = client.lua(lua.CAMPS, "camps", locked=True)
        return [(int(a), int(b)) for a, b in re.findall(r"CAMP\|(\d+)\|(\d+)", out)]
    return _cached("camps", fetch)


def facts():
    """Turn, era, speed, chapel, seed, turn limit, game-over state, unmet civs, our leader and our
    player id (see lua.FACTS)."""
    def fetch():
        out = client.lua(lua.FACTS, "facts", locked=True)
        m = re.search(r"FACTS\|(\d+)\|(\d+)\|(\d+)\|(\d)\|([^|]*)\|(\d+)\|(-?\d+)\|(\w+)(?:\|(\d+))?(?:\|(\w*))?"
                      r"(?:\|(\d+))?", out)
        if not m:
            return {"turn": overview()["turn"] or 0, "era": 0, "speed": 50, "chapel": False, "seed": None,
                    "max_turns": 0, "winner": -1, "alive": True, "unmet": 0, "leader": "", "me": 0}
        return {"turn": int(m.group(1)), "era": int(m.group(2)), "speed": int(m.group(3)),
                "chapel": m.group(4) == "1", "seed": m.group(5), "max_turns": int(m.group(6)),
                "winner": int(m.group(7)), "alive": m.group(8) != "false", "unmet": int(m.group(9) or 0),
                "leader": m.group(10) or "", "me": int(m.group(11) or 0)}
    return _cached("facts", fetch)


def turn():
    return facts()["turn"]


# ---------------------------------------------------------------- memory file

def load_memory():
    try:
        with open(MEMORY_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_memory():
    if R.dry:
        return
    os.makedirs(VAR, exist_ok=True)
    tmp = MEMORY_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(R.mem, f, indent=1)
    os.replace(tmp, MEMORY_FILE)


def check_game(seed, leader=""):
    """A different game was loaded: archive the old memory and start a fresh one (settle sites,
    city HP and army ids from the last game confused the autopilot at the start of game 2). Warns once
    per game when the game's leader is not the strategy's."""
    old = R.mem.get("game")
    if seed and R.mem and old != seed:  # memory with no seed predates seed tracking: another game
        if not R.dry and os.path.exists(MEMORY_FILE):
            os.replace(MEMORY_FILE, os.path.join(VAR, f"auto_state.{old or 'old'}.json"))
        R.mem = {}
        warn(f"another game is loaded (seed {seed}): autopilot memory reset")
    if seed:
        R.mem["game"] = seed
    if leader and plan.LEADER and leader != plan.LEADER and not R.mem.get("leader_warned"):
        R.mem["leader_warned"] = True
        warn(f"this game's leader is {leader}, but the strategy {plan.STRATEGY!r} is for {plan.LEADER}: "
             f"pick another with CIV6_STRATEGY (available: {', '.join(plan.available())})")


def cache_file(name, build, rebuild=False):
    """Static game data cached in the runtime folder (built when missing, or when rebuild is set)."""
    path = os.path.join(VAR, name)
    if not rebuild:
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            pass
    data = build()
    if data:
        os.makedirs(VAR, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
    return data


# ---------------------------------------------------------------- hex grid (offset coordinates)

def _cube(x, y):
    q = x - (y - (y & 1)) // 2
    return q, y, -q - y


def hexdist(a, b):
    a, b = _cube(*a), _cube(*b)
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]), abs(a[2] - b[2]))


def neighbors(p):
    return [(x, y) for x in range(p[0] - 1, p[0] + 2) for y in range(p[1] - 1, p[1] + 2)
            if (x, y) != p and hexdist(p, (x, y)) == 1]


def hexline(a, b):
    """Tiles on the straight line from a to b (cube lerp, rounded), both ends included."""
    ca, cb = _cube(*a), _cube(*b)
    n = hexdist(a, b)
    out = []
    for i in range(n + 1):
        t = i / n if n else 0
        f = [ca[k] + (cb[k] - ca[k]) * t + 1e-6 for k in range(3)]
        r = [round(v) for v in f]
        d = [abs(r[k] - f[k]) for k in range(3)]
        if d[0] > d[1] and d[0] > d[2]:
            r[0] = -r[1] - r[2]
        elif d[1] > d[2]:
            r[1] = -r[0] - r[2]
        q, y = r[0], r[1]
        out.append((q + (y - (y & 1)) // 2, y))
    return out


def pos(u):
    return u["x"], u["y"]


def nearest_dist(p, points):
    return min((hexdist(p, q) for q in points), default=99)
