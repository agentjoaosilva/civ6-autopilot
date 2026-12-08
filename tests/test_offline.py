"""Offline checks of the autopilot: parsers on real tool outputs (tests/fixtures/, game 2, T242), the
settings and strategy files, and decisions on canned answers. No game or bridge needed: every bridge call
is faked, and runtime files go to a temporary folder.

Run: python -I tests/test_offline.py   (exit status 1 if a check fails)
"""
import json
import os
import re
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp()
# pinned settings: no .env, the default strategy from this repo, runtime files in a temporary folder
os.environ.update(CIV6_ENV_FILE=os.path.join(TMP, "none.env"), CIV6_STRATEGY="trajan", CIV6_VAR_DIR=TMP,
                  CIV6_STRATEGY_DIR=os.path.join(ROOT, "strategies"))
sys.path.insert(0, ROOT)
from autopilot import (army, cities, civilians, client, config, core, endturn, gamedata, lua, parse, perf,  # noqa: E402
                       plan, research, review, turn, watch)

FIXTURES = os.path.join(ROOT, "tests", "fixtures")
CANNED, CALLS, FAILED = {}, [], []
R = core.R


def fixture(name):
    with open(os.path.join(FIXTURES, name + ".txt"), encoding="utf-8") as f:
        return f.read()


def fake_call(tool, args=None):
    CALLS.append((tool, args))
    out = CANNED.get(tool, "")
    return out(args) if callable(out) else out


def fake_lua(code, name, ctx="gamecore", locked=False, writes=False):
    return fake_call("lua:" + name, {"code": code})


client.call = fake_call
client.lua = fake_lua
perf.PERF_FILE = os.path.join(TMP, "perf.jsonl")  # never the real perf log
gamedata._DB.update(gamedata.parse(fixture("game_units")))  # the unit database of a live game


def reset(dry=True, mem=None):
    """A fresh pass without touching var/ (core.begin would load the memory file)."""
    R.dry = dry
    for lst in (R.did, R.warns, R.needs, R.watch):
        lst.clear()
    R.cache.clear()
    R.mem = dict(mem or {})
    CALLS.clear()


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (f"  [{detail}]" if detail and not cond else ""))
    if not cond:
        FAILED.append(name)


# ================================================================ parsers on real outputs

us, threats = parse.units(fixture("get_units"))
check("units: all 45 parsed", len(us) == 45, len(us))
b = us[0]
check("units: builder fields", (b["type"], b["id"], (b["x"], b["y"]), b["charges"], b["mv"]) ==
      ("UNIT_BUILDER", 12517376, (71, 22), 1, 6.0), b)
check("units: trader on a route", any(u["type"] == "UNIT_TRADER" and u["route"] for u in us))
fc = next(u for u in us if u["type"] == "UNIT_FIELD_CANNON")
check("units: combat strengths", (fc["cs"], fc["rs"]) == (50, 60), fc)
THREATS = """Nearby threats (2):
  Barbarian (1 unit):
    UNIT_HORSEMAN at (12,9) — CS:36 HP:100/100
  Byzantium (1 unit):
    UNIT_BOMBARD at (14,9) — CS:43 RS:55 HP:80/100
"""
_, th = parse.units(fixture("get_units") + "\n" + THREATS)
check("units: threats with their owner", [(t["owner"], t["type"], t["hp"]) for t in th] ==
      [("Barbarian", "UNIT_HORSEMAN", 100), ("Byzantium", "UNIT_BOMBARD", 80)], th)

cl = parse.cities(fixture("get_cities"))
rome = cl[0]
check("cities: Rome", (rome["name"], rome["id"], rome["pop"], (rome["x"], rome["y"])) == ("Rome", 65536, 16, (59, 16)), rome)
check("cities: queue, garrison, HP", rome["building"].startswith("PROJECT_ENHANCE_DISTRICT_CAMPUS")
      and rome["garrison"] == "FIELD_CANNON" and rome["hpmax"] == 200, rome)
check("cities: districts and buildings", "CAMPUS" in rome["districts"] and "PALACE" in rome["buildings"]
      and "LIBRARY" not in rome["buildings"], rome)
ravenna = cl[2]
check("cities: a stagnant city is not growing; no loyalty line, no loyalty", rome["growing"] and not ravenna["growing"]
      and ravenna["surplus"] == -1.0 and rome["loyalty"] is None and not rome["pillaged"], ravenna)
# a city losing loyalty, with pillaged districts, buildings and tiles (the lines civ6-mcp's narrator writes)
PALMYRA = ("  Palmyra (pop 8) at (66,18) — Food 19 Prod 3 Gold 2 Sci 1 Cul 1 | Housing 14 Amenities 7 | "
           "Growth: 12/40 food (5t, +3.0/t) | Building: UNIT_BUILDER (2 turns) | Walls 400/400 Garrison 200/200 "
           "Def:60 Gar:none | !! Loyalty: 40/100 (-5.0/turn, flips in 8 turns) [id:589832]\n"
           "    Districts: CAMPUS(65,19)\n"
           "    Buildings: MONUMENT, LIBRARY\n"
           "    !! PILLAGED: CAMPUS, LIBRARY (repair via set_city_production)\n"
           "    !! PILLAGED TILES: MINE, FARM (send builder to repair)\n")
palmyra = parse.cities(PALMYRA)[0]
check("cities: loyalty, pillaged districts and buildings, pillaged tiles",
      palmyra["loyalty"] == (40.0, -5.0, 8) and palmyra["pillaged"] == ["CAMPUS", "LIBRARY"]
      and palmyra["pillaged_tiles"] == ["MINE", "FARM"] and palmyra["growing"], palmyra)
check("cities: loyalty without a flip countdown", parse.cities(PALMYRA.replace(", flips in 8 turns", ""))[0]["loyalty"]
      == (40.0, -5.0, None))

pr = parse.prod(fixture("get_city_production"))
check("production: buy price", pr["BUILDING_LIBRARY"]["buy"] == 180 and pr["BUILDING_LIBRARY"]["kind"] == "Buildings",
      pr.get("BUILDING_LIBRARY"))
check("production: district without a price", pr["DISTRICT_AERODROME"]["buy"] is None, pr.get("DISTRICT_AERODROME"))

ov = parse.overview(fixture("get_game_overview"))
check("overview", (ov["turn"], ov["gold"], ov["gpt"], ov["faith"], ov["research"], ov["civic"]) ==
      (242, 2546, 392, 4039.0, "Advanced Ballistics", "Cold War"), ov)
check("overview: era score against the Dark and Golden Age lines",
      (ov["era_name"], ov["era_score"]) == ("Future Era", (114, 129, 140)), (ov["era_name"], ov["era_score"]))

ar, info = parse.notes(fixture("get_notifications"))
check("notifications", ar == ["Unit available for promotion"] and len(info) == 14, (ar, len(info)))

gov, slots, avail = parse.policies(fixture("get_policies"))
check("policies", gov == "GOVERNMENT_FASCISM" and len(slots) == 8 and all(c for _, _, c in slots)
      and "POLICY_DISCIPLINE" in avail.get("Military", []), (gov, slots))

check("trade routes: capacity and the idle trader", parse.trade_routes(fixture("get_trade_routes")) == ((15, 16), [9568281]),
      parse.trade_routes(fixture("get_trade_routes")))

tasks, idle = parse.builder_tasks(fixture("get_builder_tasks"))
check("builder tasks: antiquity sites left out", [(t["verb"], t["imp"], t["pri"]) for t in tasks] ==
      [("repair", "MINE", "URGENT"), ("build", "LUMBER_MILL", "NORMAL")], tasks)
check("builder tasks: nearest builder and distance", (tasks[0]["near"], tasks[0]["dist"]) == (11665419, 0), tasks[0])
check("builder tasks: idle builders, not the busy one", len(idle) == 7 and 11665419 not in idle, idle)

tokens, states = parse.city_states(fixture("get_city_states"))
check("city-states", tokens == 0 and states[0] == ("Preslav", "Militaristic", 33, False, 6, "Rome"), states)
CS = [("Lahore", "Militaristic", 6, True, 10, "Rome"), ("Valletta", "Religious", 4, True, 11, "Rome"),
      ("Chinguetti", "Religious", 2, True, 12, "")]
check("envoys: a city-state a rival ties or leads comes first",
      cities.envoy_target(CS, {10: (0, True), 11: (1, True), 12: (2, False)}) == ("Chinguetti", 12))
check("envoys: 6+ envoys and suzerain is skipped for the next city-state",
      cities.envoy_target(CS[:2], {10: (0, True), 11: (0, True)}) == ("Valletta", 11)
      and cities.envoy_target(CS[:1], {10: (0, False)}) == ("Lahore", 10))
check("envoys: held when every city-state is secure",
      cities.envoy_target(CS[:1], {10: (2, True)}) is None)

v = parse.victory(fixture("get_victory_progress"))
check("victory: us and science", v["me"] == "Rome" and v["techs"]["Rome"] == 47 and v["techs"]["Byzantium"] == 76
      and v["ports"]["Portugal"] == 4, v)
check("victory: diplomatic", v["dvp"] == {"Byzantium": 21, "Portugal": 16, "Norway": 13, "Rome": 3}
      and v["dvp_goal"] == 20, v["dvp"])
check("victory: religion", v["religion"]["Byzantium"] == ("Orthodoxy", "Eastern Orthodoxy", 43), v["religion"])
check("victory: the science goal comes from the rows, not the header's 50", v["space_goal"] == 25, v["space_goal"])

# ================================================================ victory watch

kinds = sorted((k, c) for k, c, _, _ in watch.standing(v, 242, 0))
check("watch: alerts", kinds == [("dvp", "Byzantium"), ("dvp", "Portugal"), ("space", "Byzantium"),
                                 ("space", "Portugal"), ("tech", "Byzantium")], kinds)
space = [m for k, c, _, m in watch.standing(v, 242, 0) if k == "space" and c == "Portugal"]
check("watch: the space race alert shows the goal", space == ["Portugal is on the space race (0/25 VP, 4 spaceports)"],
      space)
check("watch: turn limit near", any(k == "turns" for k, *_ in watch.standing(v, 240, 250)))
check("watch: unmet civs", ("unmet", "") in [(k, c) for k, c, _, _ in watch.standing(v, 242, 0, 1)])
reset(mem={})
CANNED["get_victory_progress"] = fixture("get_victory_progress")
CANNED["lua:facts"] = "FACTS|242|8|50|1|1340076639|0|-1|true|1"
watch.victory_watch()
check("watch: an unmet civ stops the autopilot", any("not met" in n for n in R.needs), R.needs)
CANNED["lua:facts"] = "FACTS|20|0|50|1|1340076639|0|-1|true|3"
reset(mem={})
watch.victory_watch()
check("watch: unmet civs are normal in the Ancient era", not any("not met" in n for n in R.needs + R.warns), R.needs)
reset(mem={})
CANNED["get_victory_progress"] = fixture("get_victory_progress")
CANNED["lua:facts"] = "FACTS|242|8|50|1|1340076639|0|-1|true"
watch.victory_watch()
check("watch: first sighting stops the autopilot", len(R.needs) == 5 and R.mem["tech_gap"] == 29, R.needs)
R.needs.clear()
R.warns.clear()
watch.victory_watch(force=True)
check("watch: the same standing only warns", not R.needs and len(R.warns) == 5, (R.needs, R.warns))
reset(mem={"watch_turn": 240})
watch.victory_watch()
check("watch: runs every WATCH_EVERY turns", not [c for c in CALLS if c[0] == "get_victory_progress"], CALLS)

# ================================================================ stops


def ostia(flips):
    """A get_cities line of a city losing loyalty (the format civ6-mcp's narrator writes)."""
    loyalty = f" | !! Loyalty: 40/100 (-5.0/turn, flips in {flips} turns)" if flips else ""
    return ("  Ostia (pop 3) at (60,13) — Food 4 Prod 2 Gold 3 Sci 1 Cul 1 | Housing 5 Amenities -1 | "
            f"Growth: STAGNANT (+0.0 food/t) | Building: UNIT_BUILDER (4 turns) | Gar:WARRIOR{loyalty} [id:262147]")


reset(mem={})
turn.loyalty_stops(ostia(9) + "\n" + ostia(0))
check("loyalty: no stop more than loyalty_turns from flipping", not R.needs and not R.warns, (R.needs, R.warns))
turn.loyalty_stops(ostia(8))
check("loyalty: a city loyalty_turns from flipping stops",
      R.needs == ["Ostia loses loyalty (40, -5.0/turn): flips in 8 turns"], R.needs)
turn.loyalty_stops(ostia(8))
check("loyalty: the same countdown only warns", len(R.needs) == 1 and len(R.warns) == 1, (R.needs, R.warns))
turn.loyalty_stops(ostia(7))
check("loyalty: a shorter countdown stops again", len(R.needs) == 2, R.needs)
turn.loyalty_stops(ostia(0))
turn.loyalty_stops(ostia(8))
check("loyalty: a city that recovered stops again when it slides back", len(R.needs) == 3, R.needs)
reset(mem={})
turn.notices(["Consider Changing Governments", "Choose a Pantheon", "Policy Slot Available"])
check("notices: a government change warns on every pass, an unhandled notice stops",
      R.warns == ["Consider Changing Governments"] and R.needs == ["Choose a Pantheon"], (R.warns, R.needs))

# ================================================================ governors

GOV_START = """Governor Points: 1 available, 0 spent

Available to appoint (7):
  Reyna — The Financier (GOVERNOR_THE_MERCHANT)
    Base: Land Acquisition — x
    L1: Harbormaster (GOVERNOR_PROMOTION_MERCHANT_HARBORMASTER) — x
  Victor — The Castellan (GOVERNOR_THE_DEFENDER)
  Magnus — The Steward (GOVERNOR_THE_RESOURCE_MANAGER)
  Liang — The Surveyor (GOVERNOR_THE_BUILDER)
  Amani — The Diplomat (GOVERNOR_THE_AMBASSADOR)
  Pingala — The Educator (GOVERNOR_THE_EDUCATOR)
  Moksha — The Cardinal (GOVERNOR_THE_CARDINAL)
"""
pts, app, free = parse.governors(GOV_START)
check("governors parse: points and free list", pts == 1 and free[0] == "GOVERNOR_THE_MERCHANT" and len(free) == 7
      and not app, (pts, free, app))
GOV_MID = """Governor Points: 1 available, 3 spent

Appointed (3):
  Reyna (GOVERNOR_THE_MERCHANT) — Rome (established)
    Available promotions:
      Harbormaster (GOVERNOR_PROMOTION_MERCHANT_HARBORMASTER): double adjacency
      Forestry Management (GOVERNOR_PROMOTION_MERCHANT_FORESTRY_MANAGEMENT): x
  Victor (GOVERNOR_THE_DEFENDER) — Unassigned
    Available promotions:
      Garrison Commander (GOVERNOR_PROMOTION_GARRISON_COMMANDER): x
  Magnus (GOVERNOR_THE_RESOURCE_MANAGER) — Antium (2 turns to establish)
    Available promotions:
      Surplus Logistics (GOVERNOR_PROMOTION_RESOURCE_MANAGER_SURPLUS_LOGISTICS): x
      Provision (GOVERNOR_PROMOTION_RESOURCE_MANAGER_EXPEDITION): x

Available to appoint (4):
  Liang — The Surveyor (GOVERNOR_THE_BUILDER)
  Amani — The Diplomat (GOVERNOR_THE_AMBASSADOR)
  Pingala — The Educator (GOVERNOR_THE_EDUCATOR)
  Moksha — The Cardinal (GOVERNOR_THE_CARDINAL)
"""
pts, app, free = parse.governors(GOV_MID)
check("governors parse: appointed cities", app["GOVERNOR_THE_MERCHANT"]["city"] == "Rome"
      and app["GOVERNOR_THE_DEFENDER"]["city"] is None and app["GOVERNOR_THE_RESOURCE_MANAGER"]["city"] == "Antium", app)
check("governors parse: promotions", "GOVERNOR_PROMOTION_RESOURCE_MANAGER_EXPEDITION"
      in app["GOVERNOR_THE_RESOURCE_MANAGER"]["promos"], app)

CITIES = [
    {"name": "Rome", "id": 1, "x": 10, "y": 10, "pop": 6, "prod": 12, "buildings": {"PALACE", "MONUMENT"},
     "districts": {"COMMERCIAL_HUB": (11, 10)}, "garrison": "WARRIOR", "amen": 2, "housing": 10, "building": "nothing"},
    {"name": "Antium", "id": 2, "x": 14, "y": 10, "pop": 3, "prod": 6, "buildings": set(), "districts": {},
     "garrison": "?", "amen": 1, "housing": 6, "building": "nothing"},
    {"name": "Cumae", "id": 3, "x": 20, "y": 12, "pop": 4, "prod": 9, "buildings": set(), "districts": {},
     "garrison": "SLINGER", "amen": 0, "housing": 5, "building": "nothing"},
]
reset()
CANNED["get_governors"] = GOV_START
cities.do_governors(CITIES, [])
check("governors: first title appoints Reyna", R.did[:1] == ["appoint MERCHANT"], R.did)
reset()
CANNED["get_governors"] = GOV_MID
cities.do_governors(CITIES, [])
check("governors: Provision before Harbormaster and Liang",
      R.did[:1] == ["promote RESOURCE_MANAGER: RESOURCE_MANAGER_EXPEDITION (if allowed)"], R.did)
check("governors: idle Victor goes to the city farthest from the capital", "DEFENDER -> Cumae" in R.did, R.did)
reset()
cities.do_governors(CITIES, [{"x": 15, "y": 11}])
check("governors: Victor goes to the free city nearest a threat", "DEFENDER -> Cumae" in R.did, R.did)
reset()
CANNED["get_governors"] = "Governor Points: 0 available, 5 spent\n\nAppointed (1):\n  Amani (GOVERNOR_THE_AMBASSADOR) — Unassigned\n"
cities.do_governors(CITIES, [])
check("governors: the Ambassador is left for me (placement \"ask\")",
      any("Ambassador" in n for n in R.needs) and not R.did, (R.needs, R.did))

GOV_BLOCKED = """Governor Points: 1 available, 6 spent

Appointed (1):
  Magnus (GOVERNOR_THE_RESOURCE_MANAGER) — Antium (established)
    Available promotions:
      Vertical Integration (GOVERNOR_PROMOTION_RESOURCE_MANAGER_VERTICAL_INTEGRATION): x
      Surplus Logistics (GOVERNOR_PROMOTION_RESOURCE_MANAGER_SURPLUS_LOGISTICS): x
"""
promoted = []


def promote(args):
    promoted.append(args["promotion_type"])
    if args["promotion_type"].endswith("VERTICAL_INTEGRATION"):
        return "Error: ERR:PREREQ_NOT_MET|needs Industrialist or Black Marketeer"
    return "OK:PROMOTED"


reset(dry=False)
CANNED["get_governors"] = lambda a: GOV_BLOCKED if not promoted else GOV_BLOCKED.replace("1 available", "0 available")
CANNED["promote_governor"] = promote
cities.do_governors(CITIES, [])
check("governors: a blocked promotion is skipped, the next one taken",
      R.did == ["promote RESOURCE_MANAGER: RESOURCE_MANAGER_SURPLUS_LOGISTICS"], R.did)

# ================================================================ Great People and faith

GP = """3 Great People:
  Great Writer: Homer (Classical Era) — Unclaimed — your points: 10/90
    Ability: writes
    Patronize: 300g / 150f
    (individual_id: 7)
  Great General: Boudica (Classical Era) — Unclaimed — your points: 0/60
    Ability: x
    Patronize: 500g / 260f
    (individual_id: 3)
  Great Merchant: Zhang Qian (Classical Era) — Unclaimed — your points: 40/60 [CAN RECRUIT]
    Ability: +1 trade route
    Patronize: 400g / 210f
    (individual_id: 11)
"""


def overview(gold, faith):
    return (f"Turn 100 | Rome (Trajan) | Score: 300 | Prince\nGold: {gold} (+20/turn) | Science: 40.0 | "
            f"Culture: 20.0 | Faith: {faith} | Favor: 10 (+1/turn)\nResearch: Banking | Civic: Guilds")


CANNED["get_great_people"] = GP
ctx = {"chapel": False, "n_mil": 5, "mil_need": 5, "mil_queued": False, "n_melee": 3, "n_ranged": 2, "reserve": 100}
reset()
CANNED["get_game_overview"] = overview(150, 300)
cities.do_patronage(ctx, CITIES)
check("patronage: faith buys the General (the Merchant is recruitable, Writers not wanted)",
      R.did == ["patronize Boudica (Great General) 260f"], R.did)
reset()
CANNED["get_game_overview"] = overview(150, 200)
cities.do_patronage(ctx, CITIES)
check("patronage: nothing affordable, nothing bought", not R.did, R.did)
reset()
CANNED["get_game_overview"] = overview(900, 50)
cities.do_patronage(ctx, CITIES)
check("patronage: gold above twice the reserve buys one too", R.did == ["patronize Boudica (Great General) 500g"], R.did)
reset()
CANNED["get_game_overview"] = overview(150, 300)
CANNED["get_city_production"] = lambda a: {1: "Units:\n  UNIT_ROMAN_LEGION (cost 55, 3 turns, buy: 220g)",
                                           2: "Units:\n  UNIT_ROMAN_LEGION (cost 55, 3 turns, buy: 220g)\n"
                                              "  UNIT_ARCHER (cost 30, 2 turns, buy: 120g)",
                                           3: ""}[a["city_id"]]
cities.do_patronage(dict(ctx, chapel=True, n_mil=3), CITIES)
check("patronage: the Chapel buys a unit, in the city without a garrison first",
      R.did[:1] == ["buy ROMAN_LEGION @Antium with faith (if allowed)"], R.did)

# ================================================================ production order


def order(city, names, **over):
    base = {"capital": 1, "low_gold": False, "threat_pos": [], "n_mil": 5, "mil_need": 5, "mil_queued": False,
            "n_melee": 3, "n_ranged": 2, "scout": True, "n_cities": 3, "settlers": 0, "builder_need": False,
            "builder_queued": False, "trade_free": 0, "trader_queued": False, "top_prod": {1, 2, 3}, "behind": False,
            "free_sites": 3}
    base.update(over)
    return list(cities.production_candidates(city, {n: {"kind": "x", "cost": 10, "turns": 3, "buy": 40} for n in names},
                                             base))


names = ["DISTRICT_COMMERCIAL_HUB", "BUILDING_MARKET", "DISTRICT_ENCAMPMENT", "BUILDING_BARRACKS", "DISTRICT_CAMPUS",
         "DISTRICT_GOVERNMENT", "BUILDING_MONUMENT", "UNIT_SETTLER", "UNIT_ROMAN_LEGION", "UNIT_ARCHER", "DISTRICT_THEATER",
         "BUILDING_WALLS"]
o = order(CITIES[0], names, n_cities=12)
check("production: capital core order", o[:7] == ["BUILDING_MONUMENT", "DISTRICT_COMMERCIAL_HUB", "BUILDING_MARKET",
                                               "DISTRICT_CAMPUS", "DISTRICT_GOVERNMENT", "DISTRICT_ENCAMPMENT",
                                               "BUILDING_BARRACKS"], o)
check("production: Campus right after the Hub in a top-production city", o[3] == "DISTRICT_CAMPUS", o)
more = names + ["BUILDING_BANK", "BUILDING_WORKSHOP"]
o = order(CITIES[1], more, n_cities=12, top_prod={1})
check("production: a small city builds its Campus late", o.index("DISTRICT_CAMPUS") > o.index("BUILDING_WORKSHOP"), o)
o = order(CITIES[1], more, n_cities=12, top_prod={1}, behind=True)
check("production: Campus everywhere while behind in techs", o.index("DISTRICT_CAMPUS") < o.index("BUILDING_BANK"), o)
o = order(CITIES[1], names, n_mil=2, mil_need=5, n_cities=2)
check("production: defenders first, melee first when ranged are enough", o[:2] == ["UNIT_ROMAN_LEGION", "UNIT_ARCHER"], o)
o = order(CITIES[1], names, n_mil=2, mil_need=5, n_cities=4)
check("production: ranged first while fewer ranged units than cities", o[0] == "UNIT_ARCHER", o)
o = order(CITIES[1], names, n_mil=2, mil_need=5, n_melee=3, n_ranged=1)
check("production: ranged first when under half the melee", o[:2] == ["UNIT_ARCHER", "UNIT_ROMAN_LEGION"], o)
o = order(CITIES[1], names, threat_pos=[(15, 12)])
check("production: walls first with hostiles within 4 tiles", o[0] == "BUILDING_WALLS", o)
o = order(CITIES[2], names)
check("production: no Government Plaza outside the capital", "DISTRICT_GOVERNMENT" not in o, o)
check("production: settler before the core when below target", o.index("UNIT_SETTLER") < o.index("DISTRICT_COMMERCIAL_HUB"), o)
o = order(CITIES[1], names, foreign_cities=[(CITIES[1]["x"], CITIES[1]["y"] + 3)])
check("production: a frontier city builds its Encampment before the Hub", o.index("DISTRICT_ENCAMPMENT") < o.index("DISTRICT_COMMERCIAL_HUB"), o)
o = order(CITIES[2], names, free_sites=0)
check("production: no settler with no site left", "UNIT_SETTLER" not in o[:3], o)
o = order(CITIES[1], names + ["REPAIR:DISTRICT_CAMPUS", "PROJECT_ENHANCE_DISTRICT_CAMPUS", "UNIT_SCOUT"], scout=False)
check("production: repairs first, a prefix item takes every match, the scout in one city only",
      o[0] == "REPAIR:DISTRICT_CAMPUS" and "PROJECT_ENHANCE_DISTRICT_CAMPUS" in o and o.count("UNIT_SCOUT") == 1, o)

# ================================================================ purchases (dry run)

reset(mem={})
CANNED["get_game_overview"] = overview(600, 0)
CANNED["get_city_production"] = lambda a: ("Buildings:\n  BUILDING_LIBRARY (cost 45, 4 turns, buy: 180g)\n"
                                           "  BUILDING_GRANARY (cost 33, 3 turns, buy: 130g)")
eco_ctx = {"threat_pos": [], "reserve": 200, "min_buy": 50, "builder_need": False, "trade_free": 0, "settlers": 1,
           "n_cities": 3, "builder_queued": True, "trader_queued": True, "settler_bought": False}
city_list = [dict(c, building="UNIT_WARRIOR (2 turns)") for c in CITIES]
cities.do_city_economy(city_list, eco_ctx)
check("purchases: best worth per gold first, one per city, the reserve kept",
      R.did == ["buy LIBRARY @Rome 180g", "buy LIBRARY @Antium 180g"], R.did)
reset(mem={})
CANNED["get_game_overview"] = overview(230, 0)
cities.do_city_economy(city_list, eco_ctx)
check("purchases: no gold to spend, no city list read", not R.did and not [c for c in CALLS if c[0] == "get_city_production"],
      CALLS)

# ================================================================ builders

reset(mem={})
CANNED["get_builder_tasks"] = fixture("get_builder_tasks")
CANNED["lua:sea resources"] = ""
CANNED["lua:filler jobs"] = "FILL|" + ";".join(["none"] * 7)
left, n = civilians.do_builders([{"type": "UNIT_BUILDER", "id": 1}], hostile=[])
check("builders: the job under a builder without moves waits for it", not any("MINE(44, 21)" in d for d in R.did), R.did)
check("builders: a far NORMAL job is left for later", [t["imp"] for t in left] == ["LUMBER_MILL"], left)

# ================================================================ research

pr_tree = {"TECH_C": ["TECH_A", "TECH_B"], "TECH_B": ["TECH_A"]}
check("research: cheapest available prerequisite of the first target",
      research.choose_next({"TECH_B": 5, "TECH_X": 1}, {"TECH_A"}, pr_tree, ["TECH_C"]) == "TECH_B")
check("research: known targets are skipped", research.choose_next({"TECH_X": 4, "TECH_Y": 2}, {"TECH_A", "TECH_B", "TECH_C"},
                                                                  pr_tree, ["TECH_C"]) == "TECH_Y")

# ================================================================ diplomacy and the World Congress

DIP = """2 pending diplomacy session(s):
  Byzantium — session 7, player 5
    Deal: You offer: RESOURCE_IRON x2; They offer: 50 gold
  Norway — session 8, player 3
    Deal: They offer: 30 gold
  Portugal — session 9, player 1
    Greeting. Responses: POSITIVE, NEGATIVE
  Taruga — session 10, player 8
    Deal: You offer: 20 gold; They offer: open borders
"""
reset(dry=False)
CANNED["respond_to_trade"] = "OK"
CANNED["respond_to_diplomacy"] = "OK"
left = endturn.auto_answer(DIP)
answers = [(t, a["other_player_id"], a.get("accept", a.get("response"))) for t, a in CALLS if t.startswith("respond")]
check("diplomacy: resources never sold, greetings answered, no deal accepted (a peace deal looks like a gift)",
      answers == [("respond_to_trade", 5, False), ("respond_to_diplomacy", 1, "POSITIVE")] and "player 3" in left,
      answers)
check("diplomacy: a real trade-off is left to me", left and "player 8" in left, left)
reset(dry=False)
CANNED["lua:wars"] = "WAR|Poland"
left = endturn.auto_answer("2 pending diplomacy session(s):\n  Poland — session 11, player 3\n"
                           "    Make peace? Responses: POSITIVE, NEGATIVE\n  Norway — session 12, player 4\n"
                           "    Deal: They offer: 30 gold, Peace Treaty\n")
check("diplomacy: a civ at war and any peace offer are left to me, never answered",
      not [t for t, _ in CALLS if t.startswith("respond")] and "player 3" in left and "player 4" in left, (CALLS, left))
CANNED["lua:wars"] = ""

reset(dry=False)
CANNED["lua:facts"] = "FACTS|242|8|50|1|1340076639|0|-1|true|0|LEADER_TRAJAN|2"
check("facts: our leader and player id", (core.facts()["leader"], core.facts()["me"]) == ("LEADER_TRAJAN", 2),
      core.facts())
CANNED["get_world_congress"] = "World Congress: FIRES THIS TURN\nFavor: 120\n"
CANNED["lua:resolutions"] = ("RES|WC_RES_DIPLOVICTORY|334823573|PLAYER\nRES|WC_RES_LUXURY|2038705868|RESOURCE\n"
                             "RES|WC_RES_MIGRATION_TREATY|-1699105862|PLAYER")
CANNED["lua:dvp"] = "ME|2\nDVP|0|3\nDVP|2|16\nDVP|5|21"
CANNED["queue_wc_votes"] = "OK:WC_VOTER_REGISTERED"
endturn.resolutions = lambda: [[t, int(h), k] for t, h, k in re.findall(r"RES\|(\w+)\|(-?\d+)\|(\w+)",
                                                                         CANNED["lua:resolutions"])]
endturn.congress_votes()
queued = json.loads(next(a["votes"] for t, a in CALLS if t == "queue_wc_votes"))
by_hash = {q["hash"]: q for q in queued}
check("congress: Diplomatic Victory B on the leader with all the votes",
      by_hash[334823573] == {"hash": 334823573, "option": 2, "target": 5, "votes": plan.WC_DIPLO_VOTES}, queued)
check("congress: a preference for every resolution, free vote only",
      len(queued) == 3 and by_hash[2038705868]["votes"] == 1 and by_hash[-1699105862]["option"] == 2, queued)
check("congress: a player resolution targets our own player id, the others their first choice",
      by_hash[-1699105862]["target"] == 2 and by_hash[2038705868]["target"] == 0, queued)
CANNED["lua:dvp"] = "DVP|0|8\nDVP|1|5"
check("congress: no rival ahead of us, no leader", endturn.dvp_leader() == -1)
check("congress: regular-session Lua names the leader and the votes",
      "local leader, maxVotes = 5, 5" in lua.regular_session(5, 5))

# ================================================================ core: memory, cache, act

reset(mem={"game": "111", "settle": {"5": [1, 2]}})
core.check_game("222")
check("memory: another game resets it", R.mem == {"game": "222"} and R.warns, R.mem)
reset(mem={"game": "222", "settle": {"5": [1, 2]}})
core.check_game("222")
check("memory: the same game keeps it", R.mem["settle"] == {"5": [1, 2]})

reset(dry=False)
CANNED["get_units"] = fixture("get_units")
CANNED["unit_action"] = "OK now_at:5,5"
core.units()
core.units()
check("cache: one read until something changes", sum(t == "get_units" for t, _ in CALLS) == 1, CALLS)
core.act("unit_action", {"unit_id": 1, "action": "move"}, "move 1")
core.units()
check("cache: an action makes the units stale", sum(t == "get_units" for t, _ in CALLS) == 2, CALLS)
check("act: logged, now_at parsed", R.did == ["move 1"] and core.now_at("OK now_at:5,5") == (5, 5), R.did)
reset(dry=True)
check("act: a dry run changes nothing", core.act("unit_action", {"unit_id": 1}, "x") == "DRY" and not CALLS)
check("hex distance", core.hexdist((0, 0), (2, 2)) == 3 and core.hexdist((5, 5), (5, 5)) == 0
      and len(core.neighbors((5, 5))) == 6)


# ================================================================ settings (.env)

env_file = os.path.join(TMP, "test.env")
with open(env_file, "w", encoding="utf-8") as f:
    f.write("# a comment\nCIV6_T_A=1\nexport CIV6_T_B = \"two words\"\nCIV6_T_C=x # trailing comment\n"
            "CIV6_T_D='q'\nCIV6_T_SET=from-file\n")
os.environ["CIV6_T_SET"] = "from-env"
config.load_env_file(env_file)
check("config: .env values, quotes, export and comments",
      [os.environ.get(k) for k in ("CIV6_T_A", "CIV6_T_B", "CIV6_T_C", "CIV6_T_D")] == ["1", "two words", "x", "q"])
check("config: the real environment wins over .env", os.environ["CIV6_T_SET"] == "from-env")
if os.name == "nt":
    check("config: a Windows command line keeps its backslashes",
          config._split('"C:\\a b\\civ-mcp.exe" --flag') == ["C:\\a b\\civ-mcp.exe", "--flag"],
          config._split('"C:\\a b\\civ-mcp.exe" --flag'))

spaced = os.path.join(TMP, "a b", "civ-mcp.exe")
os.makedirs(os.path.dirname(spaced), exist_ok=True)
open(spaced, "w").close()
os.environ["CIV6_MCP_COMMAND"] = spaced
check("config: CIV6_MCP_COMMAND may be a bare path with spaces", config.mcp_command() == [spaced],
      config.mcp_command())
os.environ["CIV6_MCP_COMMAND"] = "civ-mcp --verbose"
check("config: ... or a command line", config.mcp_command() == ["civ-mcp", "--verbose"], config.mcp_command())
del os.environ["CIV6_MCP_COMMAND"]
check("config: a relative settings path is relative to the repo, ~ is home",
      config._from_root("var") == os.path.join(ROOT, "var")
      and config._from_root("~/x") == os.path.normpath(os.path.expanduser("~/x")))

# ================================================================ strategy files

for name in plan.available():
    try:
        loaded, problem = plan.load(name), ""
    except plan.StrategyError as e:
        loaded, problem = None, str(e)
    check(f"strategy {name}: loads", loaded is not None, problem)
    if loaded:
        check(f"strategy {name}: its plan document exists", os.path.exists(loaded["DOC_PATH"]), loaded["DOC_PATH"])
        check(f"strategy {name}: research and policies are game types",
              all(t.startswith("TECH_") for t in loaded["TECH_TARGETS"])
              and all(c.startswith("CIVIC_") for c in loaded["CIVIC_TARGETS"])
              and all(p.startswith("POLICY_") for p in loaded["POLICY_PREF"]))
check("strategy: trajan is the default", plan.STRATEGY == "trajan" and plan.LEADER == "LEADER_TRAJAN", plan.STRATEGY)
check("strategy: every build condition is implemented", set(plan.BUILD_CONDITIONS) == set(cities.CONDITIONS))

bad = os.path.join(TMP, "strategies")
os.makedirs(bad, exist_ok=True)
shutil.copy(os.path.join(ROOT, "strategies", "defaults.toml"), bad)
with open(os.path.join(bad, "broken.toml"), "w", encoding="utf-8") as f:
    f.write('[strategy]\nname = "x"\n[cities]\ntarget_citys = 3\n'
            'build = [{ when = "sunny", items = ["BUILDING_MARKET"] }, { items = [] }]\n'
            '[government]\nunlocks = [{ civic = "CIVIC_FEUDALISM" }]\n'
            '[governors]\nplacement = { GOVERNOR_THE_MERCHANT = "biggest" }\n')
try:
    plan.load("broken", bad)
    problem = ""
except plan.StrategyError as e:
    problem = str(e)
check("strategy: typos, missing keys, bad build steps, unlocks and placements are all reported",
      all(k in problem for k in ("unknown key cities.target_citys", "missing research.techs",
                                 "unknown condition 'sunny'", "step 2", "government.unlocks entry 1",
                                 "unknown rule 'biggest'")), problem)

reset(mem={"game": "1"})
core.check_game("1", "LEADER_GORGO")
check("strategy: a game with another leader warns", len(R.warns) == 1 and "LEADER_GORGO" in R.warns[0], R.warns)
R.warns.clear()
core.check_game("1", "LEADER_GORGO")
check("strategy: ... once per game", not R.warns, R.warns)
reset(mem={"game": "1"})
core.check_game("1", "LEADER_TRAJAN")
check("strategy: the strategy's own leader is quiet", not R.warns, R.warns)

# ================================================================ unit classes from the game database

check("units db: melee strongest first, unique units included",
      gamedata.melee()[0] == "UNIT_MECHANIZED_INFANTRY" and "UNIT_ROMAN_LEGION" in gamedata.melee(), gamedata.melee()[:4])
check("units db: a garrison is ranged first, then melee and anti-cavalry",
      gamedata.garrison()[0] == "UNIT_MACHINE_GUN" and "UNIT_SPEARMAN" in gamedata.garrison()
      and gamedata.garrison().index("UNIT_ARCHER") < gamedata.garrison().index("UNIT_WARRIOR"))
check("units db: civilians, siege and land combat",
      gamedata.is_civilian("UNIT_SCOUT") and gamedata.is_civilian("UNIT_TRADER") and not gamedata.is_civilian("UNIT_WARRIOR")
      and gamedata.is_siege("UNIT_BATTERING_RAM") and gamedata.is_siege("UNIT_CATAPULT") and not gamedata.is_siege("UNIT_ARCHER")
      and gamedata.is_land("UNIT_CATAPULT") and not gamedata.is_land("UNIT_GALLEY")
      and not gamedata.is_land("UNIT_MILITARY_ENGINEER"))

# ================================================================ Lua: the local player

lua_text = "".join(v for v in vars(lua).values() if isinstance(v, str)) + lua.filler([(1, 2)]) + lua.regular_session()
check("lua: no hardcoded player id", "Players[0]" not in lua_text)
reset()
CANNED["lua:dvp"] = "ME|2\nDVP|0|19\nDVP|2|5"
check("congress: our points are read by our own player id", endturn.dvp_leader() == 0)

# ================================================================ governors: placement rules

capital = CITIES[0]
check("governors: largest:<district> takes the biggest city with it, else the biggest",
      cities._post("largest:COMMERCIAL_HUB", CITIES, capital, [])["name"] == "Rome"
      and cities._post("largest:CAMPUS", CITIES[1:], capital, [])["name"] == "Cumae")
check("governors: capital, and the most productive city otherwise",
      cities._post("capital", CITIES, capital, [])["name"] == "Rome"
      and cities._post("capital", CITIES[1:], capital, [])["name"] == "Cumae")

# ================================================================ REVIEW: the every-5-turns review (read-only)

SEED = "1340076639"
PALMYRA_ID = 589832


def review_lines(mem, **canned):
    """REVIEW on the fixtures (game 2, T242) plus Palmyra, with this memory file and these tool outputs."""
    reset(dry=False)
    CANNED.update({
        "lua:facts": f"FACTS|242|8|50|1|{SEED}|0|-1|true|1|LEADER_TRAJAN|2",
        "get_game_overview": fixture("get_game_overview"),
        "get_victory_progress": fixture("get_victory_progress"),
        "lua:known techs": "H|TECH_ARCHERY\nH|CIVIC_EXPLORATION\nH|CIVIC_TOTALITARIANISM",
        "get_policies": fixture("get_policies").replace("Bastions (POLICY_BASTIONS)", "EMPTY"),
        "lua:policy state": "CHANGE|0|true\nOBS|POLICY_GRANDE_ARMEE|true\nOBS|POLICY_AGOGE|true",
        "get_trade_routes": fixture("get_trade_routes"),
        "get_units": fixture("get_units"),
        "get_cities": fixture("get_cities") + PALMYRA,
        # Palmyra could build a Stable (no build step names it) and an Encampment, a core district
        "get_city_production": lambda a: fixture("get_city_production") + (
            "\nBuildings:\n  BUILDING_STABLE (cost 60, 2 turns, buy: 240g)\nDistricts:\n"
            "  DISTRICT_ENCAMPMENT (cost 54, 2 turns)" if a["city_id"] == PALMYRA_ID else ""),
    }, **canned)
    with open(core.MEMORY_FILE, "w", encoding="utf-8") as f:
        json.dump(mem, f)
    lines = review.report()
    return lines, {line[3:].split(":")[0]: line for line in lines[1:]}


PLAYED = {"game": SEED, "pass_turn": 242, "gp_warned": [10354697]}
lines, rv = review_lines(PLAYED)
check("review: a header, then one line per item", lines[0].startswith("REVIEW T242, Future Era")
      and "hasn't played" not in lines[0] and len(lines) == 1 + len(review.ITEMS) and len(rv) == len(review.ITEMS), lines)


def flagged(item, *parts, absent=()):
    line = rv.get(item, "")
    return line.startswith(review.ACT) and all(p in line for p in parts) and not any(p in line for p in absent)


check("review: every rival's spaceports against the game's goal, even at 0 points",
      flagged("space race", "Portugal 0/25 VP, 4 spaceports; Byzantium 0/25 VP, 3 spaceports", absent=("Norway",)),
      rv.get("space race"))
check("review: diplomatic points near the goal", flagged("victory", "Byzantium 21/20, Portugal 16/20"), rv.get("victory"))
check("review: the tech gap past behind_in_techs, our civics beside it",
      flagged("techs", "techs: 47 (civics 2), 29 behind Byzantium (76)"), rv.get("techs"))
check("review: an unmet civ", flagged("civs", "1 living civ"), rv.get("civs"))
check("review: gold above the reserve and faith past the thresholds",
      flagged("bank", "gold 2546 (reserve 400)", "faith 4039"), rv.get("bank"))
check("review: a free trade route and the idle trader", flagged("trade", "15/16 routes", "9568281"), rv.get("trade"))
check("review: a melee unit in a city center, a city with none (ranged and Spec Ops are fine)",
      flagged("garrisons", "melee in Ravenna (INFANTRY)", "no garrison in Palmyra", absent=("Rome", "Ostia")),
      rv.get("garrisons"))
check("review: pillaged districts and buildings no one repairs, and pillaged tiles",
      flagged("repairs", "Palmyra CAMPUS, LIBRARY", "2 pillaged tile(s)"), rv.get("repairs"))
check("review: a building the build order never names (not a wonder, not a named one)",
      flagged("buildings", "STABLE (Palmyra)", absent=("LIBRARY", "EIFFEL", "PANAMA")), rv.get("buildings"))
check("review: a core district the city could build", flagged("districts", "Palmyra ENCAMPMENT", absent=("Rome",)),
      rv.get("districts"))
check("review: a city not growing", flagged("growth", "Ravenna (-1 food/t)", absent=("Rome", "Palmyra")), rv.get("growth"))
check("review: an unused Great Person, and builders with moves left after the pass",
      flagged("idle", "Great Engineer Sergei Korolev[10354697] (57,21): no valid site",
              "Builder[12517376] (71,22) 1 charge;", "Builder[12386311] (66,22) 3 charges",
              absent=("11665419", "hasn't played")), rv.get("idle"))
check("review: a city losing loyalty", flagged("loyalty", "Palmyra 40 (-5/turn, flips in 8 turns)"), rv.get("loyalty"))
check("review: the plan's government adopted", rv.get("government") == "   government: Fascism", rv.get("government"))
check("review: an obsolete card and an empty slot",
      flagged("policies", "slot 1 GRANDE_ARMEE obsolete", "slot 7 (Wildcard) empty"), rv.get("policies"))
check("review: era score short of the Dark Age line", flagged("era", "114, 15 short of avoiding a Dark Age"), rv.get("era"))
check("review: reads only (no game action, the memory file untouched, the dry flag restored)",
      all(t.startswith("get_") or t in ("lua:facts", "lua:known techs", "lua:policy state", "lua:unit classes")
          for t, _ in CALLS) and not R.did and not R.dry and core.load_memory() == PLAYED,
      [t for t, _ in CALLS if not t.startswith("get_")])

lines, rv = review_lines(dict(PLAYED, pass_turn=241))
check("review: before this turn's pass, builders and settlers aren't called idle, Great People are",
      "hasn't played" in lines[0] and flagged("idle", "Sergei Korolev", "hasn't played", absent=("Builder",)),
      rv.get("idle"))
lines, rv = review_lines(dict(PLAYED, game="999"))
check("review: another game's memory is ignored", "hasn't played" in lines[0] and "no valid site" not in rv.get("idle", ""),
      rv.get("idle"))
lines, rv = review_lines(PLAYED, get_policies=fixture("get_policies").replace(
    "Fascism (GOVERNMENT_FASCISM)", "Merchant Republic (GOVERNMENT_MERCHANT_REPUBLIC)"))
check("review: a government of the plan unlocked and not adopted",
      flagged("government", "Merchant Republic; Totalitarianism is done: switch to Fascism"), rv.get("government"))
lines, rv = review_lines(PLAYED, get_policies=fixture("get_policies"),
                         **{"lua:policy state": "CHANGE|0|true\nOBS|POLICY_AGOGE|true"})
check("review: every slot filled, none obsolete", rv.get("policies") == "   policies: 8 slots filled, none obsolete",
      rv.get("policies"))
RISING = PALMYRA.replace("-5.0/turn, flips in 8", "+13.7/turn, flips in 31")
lines, rv = review_lines(PLAYED, get_cities=fixture("get_cities") + RISING)
check("review: a low city whose loyalty rises isn't flagged, and its flip countdown is dropped (the game keeps one)",
      rv.get("loyalty") == "   loyalty: no city losing loyalty (low but rising: Palmyra 40 (+13.7/turn))",
      rv.get("loyalty"))


def broken(args):
    raise OSError("bridge down")


lines, rv = review_lines(PLAYED, get_trade_routes=broken)
check("review: a failed read shows ?? and the other items still print",
      rv.get("trade", "").startswith(review.UNREAD + " trade: could not read (bridge down)")
      and len(lines) == 1 + len(review.ITEMS) and flagged("space race", "Portugal"), rv.get("trade"))
check("government: due once the plan's civic is known and the government is of a lower tier",
      research.government_due("GOVERNMENT_MERCHANT_REPUBLIC", {"CIVIC_TOTALITARIANISM"}).startswith(
          "Totalitarianism is done: switch to Fascism")
      and research.government_due("GOVERNMENT_FASCISM", {"CIVIC_TOTALITARIANISM"}) is None
      and research.government_due("GOVERNMENT_CHIEFDOM", set()) is None)
check("government: a Future-era government is above every plan switch",
      research.government_due("GOVERNMENT_SYNTHETIC_TECHNOCRACY", {"CIVIC_TOTALITARIANISM"}) is None)
# ================================================================ policies: empty slots, obsolete cards

CANNED["lua:policy state"] = "CHANGE|0|false\nOBS|POLICY_AGOGE|?"
check("policies: obsolete cards unknown when the game can't tell; a change free at cost 0 before this turn's",
      research.policy_state() == (None, True))
CANNED["lua:policy state"] = "CHANGE|285|false\nOBS|POLICY_AGOGE|true"
check("policies: a change that costs gold isn't free", research.policy_state() == ({"POLICY_AGOGE"}, False))
CANNED["lua:policy state"] = "CHANGE|0|true"
check("policies: nor one after this turn's change; no card obsolete", research.policy_state() == (set(), False))
CANNED["lua:policy state"] = ""
check("policies: a failed read tells nothing", research.policy_state() == (None, False))

_, SLOTS, AVAIL = parse.policies(fixture("get_policies"))
SLOTTED = {i: card for i, _, card in SLOTS}
EMPTY3 = [(i, kind, None if i == 3 else card) for i, kind, card in SLOTS]
OLD = {"POLICY_GRANDE_ARMEE", "POLICY_RETAINERS"}  # slotted in slot 1; the strategy's first military card
check("policies: an empty slot takes the strategy's first card that fits, every slot named",
      research.policy_changes(EMPTY3, AVAIL, None, False) == ({**SLOTTED, 3: "POLICY_RETAINERS"}, []))
check("policies: never an obsolete card (set_policies 'succeeds' without slotting one)",
      research.policy_changes(EMPTY3, AVAIL, OLD, False) == ({**SLOTTED, 3: "POLICY_THIRD_ALTERNATIVE"}, []))
check("policies: an obsolete card is replaced while the change is free",
      "POLICY_GRANDE_ARMEE" not in research.policy_changes(SLOTS, AVAIL, OLD, True)[0].values()
      and "POLICY_THIRD_ALTERNATIVE" in research.policy_changes(SLOTS, AVAIL, OLD, True)[0].values())
ECON = [(0, "Economic", "POLICY_URBAN_PLANNING"), (1, "Economic", "POLICY_COLONIZATION"), (2, "Wildcard", "POLICY_DISCIPLINE")]
ECON_AVAIL = {"Economic": ["POLICY_URBAN_PLANNING", "POLICY_COLONIZATION", "POLICY_CARAVANSARIES", "POLICY_SERFDOM"],
              "Military": ["POLICY_DISCIPLINE", "POLICY_AGOGE"]}
check("policies: a card in use is kept while the change is free, even when the plan ranks another higher",
      research.policy_changes(ECON, ECON_AVAIL, set(), True) == (None, []))
check("policies: ... and not while it costs gold", research.policy_changes(ECON, ECON_AVAIL, set(), False) == (None, []))
check("policies: ... and kept while it would cost gold", research.policy_changes(SLOTS, AVAIL, OLD, False) == (None, []))
check("policies: an obsolete card with nothing to replace it stays",
      research.policy_changes(SLOTS, {}, OLD, True) == (None, []))
check("policies: an empty slot with no card left is reported",
      research.policy_changes(EMPTY3, {}, None, True) == (None, [(3, "Military")]))

CANNED["get_policies"] = fixture("get_policies")
reset(dry=False)
CANNED["lua:policy state"] = "CHANGE|0|false\nOBS|POLICY_GRANDE_ARMEE|true\nOBS|POLICY_RETAINERS|true"
research.do_policies()
_sent = [a for t, a in CALLS if t == "set_policies"]
check("policies: the turn a civic completes, the obsolete card goes, in one call naming every slot",
      len(_sent) == 1 and "POLICY_GRANDE_ARMEE" not in _sent[0]["assignments"]
      and _sent[0]["assignments"].count("=") == len(SLOTTED), _sent)
reset(dry=False)
CANNED["lua:policy state"] = "CHANGE|285|false\nOBS|POLICY_GRANDE_ARMEE|true"
research.do_policies()
check("policies: on other turns it waits: no call, no warning",
      not [t for t, _ in CALLS if t == "set_policies"] and not R.warns, (CALLS, R.warns))

# ================================================================ scouts and traders keep away from hostiles

line = core.hexline((35, 36), (32, 30))
check("hexline: ends included, each step one tile",
      line[0] == (35, 36) and line[-1] == (32, 30) and all(core.hexdist(a, b) == 1 for a, b in zip(line, line[1:])), line)
check("trade: a route past a barbarian camp is exposed", cities.route_exposed((35, 36), (35, 26), [(36, 31)]))
check("trade: a route far from hostiles is safe", not cities.route_exposed((35, 36), (35, 26), [(42, 31)]))

_saved = core.cities, core.units, core.camps
core.cities = lambda: [{"id": 1, "name": "Rome", "x": 35, "y": 36}]
reset(dry=True)
scout = {"id": 7, "type": "UNIT_SCOUT", "name": "Scout", "x": 24, "y": 26, "mv": 3, "mmax": 3, "hp": 80,
         "cs": 10, "rs": 0, "promo": False, "targets": []}
army.do_military([scout], [{"type": "BARBARIAN_HORSEMAN", "x": 24, "y": 27, "hp": 100, "cs": 36, "owner": "Barbarian"}])
check("scout: a hostile within 2 tiles sends it home, not exploring",
      R.did == ["scout 7 flees -> (35, 36)"], R.did)
reset(dry=True)
CANNED["lua:frontier"] = ""
army.do_military([scout], [])
check("scout: with no hostile near and no frontier it auto-explores", R.did == ["scout 7 explores"], R.did)

reset(dry=True)
CANNED["lua:frontier"] = "FR|24|26\nFR|20|27\nFR|26|21"
army.do_military([scout], [])
check("scout: it walks to the nearest frontier tile, not auto-explore",
      R.did == ["scout 7 -> frontier (26, 21)"] or R.did == ["scout 7 -> frontier (20, 27)"], R.did)
reset(dry=True)
R.mem["explore_goal"] = {"7": [20, 27]}
CANNED["lua:frontier"] = "FR|24|26\nFR|20|27\nFR|26|21"
army.do_military([scout], [])
check("scout: it keeps last turn's frontier goal instead of bouncing to another",
      R.did == ["scout 7 -> frontier (20, 27)"], R.did)
R.mem.pop("explore_goal", None)
reset(dry=True)
CANNED["lua:frontier"] = ""
army.do_military([scout], [])
check("scout: with no frontier left it keeps auto-exploring", R.did == ["scout 7 explores"], R.did)

reset(dry=True)
ship = dict(scout, id=8, type="UNIT_CARAVEL", name="Caravel", x=40, y=40, mv=4, mmax=4)
CANNED["lua:frontier sea"] = "FR|44|40\nFR|20|20"
army.do_military([ship], [])
check("ship: a Caravel sails to the nearest unexplored water", R.did == ["ship 8 -> frontier (44, 40)"], R.did)
reset(dry=True)
CANNED["lua:frontier sea"] = "FR|41|40\nFR|45|40\nFR|20|20"
army.do_military([dict(ship, mv=5)], [])
check("ship: a frontier tile a full move away beats the nearest", R.did == ["ship 8 -> frontier (45, 40)"], R.did)

core.units = lambda: [{"id": 9, "x": 35, "y": 36}]
core.camps = lambda: [(36, 31)]
reset(dry=False)
CANNED["get_trade_routes"] = "Trade Routes: 0/1 active\n  Trader (id:9) at (35,36) — needs trade_route"
CANNED["get_trade_destinations"] = ("International:\n  Northtown at (35,26) Gold:6\n"
                                    "  Westtown at (28,37) Gold:3\n")
cities.do_traders([])
sent = [a for t, a in CALLS if t == "unit_action"]
check("trade: the richer route past a camp is skipped for a safe one",
      [(a["target_x"], a["target_y"]) for a in sent] == [(28, 37)], sent)
core.cities, core.units, core.camps = _saved

_saved = core.cities, core.units, core.overview, core.facts, core.production
RANGED = gamedata.ranged()[-1]
core.cities = lambda: [{"id": 4, "name": "Arretium", "x": 28, "y": 33}]
core.units = lambda: [{"id": 41, "name": "Spearman", "type": "UNIT_SPEARMAN", "x": 28, "y": 33, "cs": 25},
                      {"id": 42, "name": "Spearman", "type": "UNIT_SPEARMAN", "x": 27, "y": 33, "cs": 25}]
core.facts = lambda: {"era": 3, "speed": 50}
core.production = lambda cid: {RANGED: {"kind": "Units", "cost": 180, "turns": 4, "buy": 360}}
core.overview = lambda: {"gold": 700}
reset(dry=True)
cities.swap_melee_garrison()
check("garrison: a melee-held center steps its unit out and buys a ranged one",
      len(R.did) == 2 and "steps out of Arretium" in R.did[0] and RANGED[5:] in R.did[1], R.did)
core.overview = lambda: {"gold": 300}
reset(dry=True)
cities.swap_melee_garrison()
check("garrison: ... never below the gold reserve", R.did == [], R.did)
core.overview = lambda: {"gold": 700}
reset(dry=True)
R.mem["army"] = [41]
cities.swap_melee_garrison()
R.mem["army"] = []
check("garrison: ... never a campaign's unit in a city it took", R.did == [], R.did)
core.cities, core.units, core.overview, core.facts, core.production = _saved

# ================================================================ perf

perf.start("auto")
with perf.phase("army"):
    perf.call_done("get_units", None, 0.10, 100, True)
    perf.call_done("get_units", None, 0.10, 100, True)
    perf.call_done("unit_action:move", {"unit_id": 1}, 0.75, 10, False)
    perf.call_done("get_units", None, 0.10, 100, True)
with perf.phase("end: wait"):
    perf.call_done("lua:turn", None, 0.03, 4, True)
    perf.call_done("lua:turn", None, 0.03, 4, True)
rec = perf.finish(turn=7, cities=3, units=10)
check("perf: one repeated read (the second, before any change)", rec["repeat"] == {"get_units": 1}, rec["repeat"])
check("perf: calls charged to their phase", rec["phases"]["army"][1] == 4 and rec["phases"]["end: wait"][1] == 2,
      rec["phases"])
check("perf: record written", os.path.exists(perf.PERF_FILE) and json.loads(open(perf.PERF_FILE).read())["turn"] == 7)
check("perf: one-line summary", perf.brief(rec).startswith("autopilot "), perf.brief(rec))

check("army: a move that went nowhere is not progress",
      not army.moved("MOVING_TO|27,2|from:28,5|now_at:28,5|BLOCKED", (28, 5))
      and army.moved("MOVING_TO|27,2|from:28,5|now_at:27,4|moved", (28, 5))
      and not army.moved("Error: unreachable", (28, 5)) and army.moved("DRY", (28, 5)))

print(f"\n{'ALL PASSED' if not FAILED else f'{len(FAILED)} FAILED: ' + ', '.join(FAILED)}")
sys.exit(1 if FAILED else 0)
