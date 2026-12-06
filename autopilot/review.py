"""REVIEW: the facts of the playbook's every-5-turns review (PLAYBOOK.md, "Every 5 turns") in one
printout, one line per item, with `!!` on each line that needs action. Reviewing by hand, game 3
missed about ten of these, from an obsolete policy card and melee units in city centers to an idle
Great Scientist and every rival Spaceport.

Read-only: it takes no game action and doesn't write the autopilot's memory (like any read, it may
fill the game-data caches in var/). It reads that memory to tell builders and settlers left idle by
this turn's pass from ones the autopilot hasn't moved yet.
"""
from . import client, core, gamedata, parse, plan, research, watch
from .cities import gold_reserve
from .core import pos

ACT, UNREAD = "!!", "??"  # a line that needs action; an item whose read failed


def show():
    for line in report():
        print(line)


def report():
    """The review: a header, then one line per item of ITEMS, then any warning the reads raised."""
    dry, core.R.dry = core.R.dry, True  # no item acts; were one to, a dry run only logs it
    core.R.cache.clear()                # fresh reads, not what an earlier pass cached
    warned = len(core.R.warns)
    try:
        f = core.facts()
        mem = core.load_memory()
        mem = mem if mem.get("game") == f["seed"] else {}  # another game's memory says nothing here
        ctx = {"facts": f, "mem": mem, "played": mem.get("pass_turn") == f["turn"]}
        lines = [f"REVIEW T{f['turn']}, {core.overview()['era_name']} ({ACT} needs action)"
                 + ("" if ctx["played"] else ": the autopilot hasn't played this turn yet")]
        for item in ITEMS:
            try:
                act, text = item(ctx)
            except Exception as e:  # one failed read must not hide the other items
                act, text = None, f"{item.__name__.replace('_', ' ')}: could not read ({e})"
            lines.append(f"{UNREAD if act is None else ACT if act else '  '} {text}")
        return lines + [f"{UNREAD} {w}" for w in core.R.warns[warned:]]
    finally:
        core.R.dry = dry


# ---------------------------------------------------------------- reads shared by several items

def _victory(ctx):
    if "victory" not in ctx:
        ctx["victory"] = parse.victory(client.call("get_victory_progress"))
    if not ctx["victory"]["me"]:
        raise ValueError("get_victory_progress has no row for us")
    return ctx["victory"]


def _policies(ctx):
    if "policies" not in ctx:
        ctx["policies"] = parse.policies(client.call("get_policies"))
    return ctx["policies"]


def _known(ctx):
    if "known" not in ctx:
        ctx["known"] = research.known()
    return ctx["known"]


def _short(name):
    """A game type without its kind: BUILDING_FOOD_MARKET -> FOOD_MARKET."""
    return name.split("_", 1)[-1]


def _n(count, word):
    return f"{count} {word}" + ("" if count == 1 else "s")


# ---------------------------------------------------------------- the items, in the playbook's order
# Each returns (needs action, line).

def space_race(ctx):
    """Every rival's spaceports and space points against the game's goal (it can be 25, not 50).
    Act at a rival's first Spaceport, not its first point."""
    v = _victory(ctx)
    goal = f"/{v['space_goal']}" if v["space_goal"] else ""
    rivals = sorted(((vp, v["ports"].get(civ, 0), civ) for civ, vp in v["space"].items()
                     if civ != v["me"] and (vp or v["ports"].get(civ))), reverse=True)
    if not rivals:
        return False, f"space race: no rival spaceport (goal {v['space_goal'] or '?'} VP)"
    return True, ("space race: " + "; ".join(f"{civ} {vp}{goal} VP, {_n(ports, 'spaceport')}"
                                              for vp, ports, civ in rivals)
                  + ": act now (war, take or pillage its spaceport cities, spies)")


def victory(ctx):
    """The victory watch's other alerts: diplomatic points, a religion near every civ, the turn limit."""
    v, f = _victory(ctx), ctx["facts"]
    alerts, goal = watch.standing(v, f["turn"], f["max_turns"]), v["dvp_goal"]
    dvp = sorted(((value, civ) for kind, civ, value, _ in alerts if kind == "dvp"), reverse=True)
    msgs = ["diplomatic points " + ", ".join(f"{civ} {value}/{goal}" for value, civ in dvp)] if dvp else []
    msgs += [m for kind, _, _, m in alerts if kind in ("religion", "turns")]
    if msgs:
        return True, "victory: " + "; ".join(msgs)
    lead = max(v["dvp"], key=v["dvp"].get) if v["dvp"] else None
    return False, ("victory: no rival near a diplomatic or religious win"
                   + (f" (most diplomatic points: {lead} {v['dvp'][lead]}/{v['dvp_goal']})" if lead else ""))


def techs(ctx):
    """Our tech count against the leader's (flagged from the strategy's behind_in_techs), our civics beside it."""
    v = _victory(ctx)
    ours, lead = v["techs"].get(v["me"], 0), max(v["techs"], key=v["techs"].get)
    gap = v["techs"][lead] - ours
    head = f"techs: {ours} (civics {sum(k.startswith('CIVIC_') for k in _known(ctx))})"
    if gap <= 0:
        return False, head + ", no civ has more"
    return gap >= plan.BEHIND_IN_TECHS, head + f", {gap} behind {lead} ({v['techs'][lead]})"


def civs(ctx):
    """Living civs not met: they are missing from get_victory_progress and the rankings."""
    n = ctx["facts"]["unmet"]
    if n:
        return True, f"civs: {n} living civ(s) not met: explore (ships once Cartography allows the ocean)"
    return False, "civs: every living civ met"


def bank(ctx):
    """Gold above the reserve and faith past the strategy's review thresholds (scaled to the speed)."""
    f, ov = ctx["facts"], core.overview()
    reserve, faith = gold_reserve(f), int(ov["faith"])
    over = []
    if ov["gold"] - reserve > plan.REVIEW_GOLD_BANKED * f["speed"] // 50:
        over.append(f"gold {ov['gold']} (reserve {reserve})")
    if faith > plan.REVIEW_FAITH_BANKED * f["speed"] // 50:
        over.append(f"faith {faith}")
    if over:
        return True, f"bank: {', '.join(over)}: spend it (buy by hand when the autopilot's list runs dry)"
    return False, f"bank: gold {ov['gold']} (reserve {reserve}), faith {faith}"


def trade(ctx):
    """Every trade route slot filled, no trader idle."""
    (active, cap), idle_traders = parse.trade_routes(client.call("get_trade_routes"))
    text = f"trade: {active}/{cap} routes"
    if idle_traders:
        text += "; idle trader(s) " + ", ".join(map(str, idle_traders)) + ("" if active < cap else ", no free slot")
    if active < cap:
        return True, text + ": fill every slot"
    return bool(idle_traders), text


def _guard(u):
    """What a unit on a city tile counts as under rule 10: 'ranged', 'melee', or None for no garrison
    (civilians, scouts, siege and support units, ships)."""
    r = gamedata.row(u["type"])
    if not r or r["domain"] != "DOMAIN_LAND" or gamedata.is_siege(u["type"]):
        return None
    if u["rs"] > 0:
        return "ranged"
    return "melee" if u["cs"] > 0 and not gamedata.is_civilian(u["type"]) else None


def garrisons(ctx):
    """Rule 10: every city center holds a combat unit, ranged inside the walls, melee beside them."""
    on = {}
    for u in core.units():
        kind = _guard(u)
        if kind:
            on.setdefault(pos(u), []).append((kind, u["type"]))
    melee, empty = [], []
    for c in core.cities():
        held = on.get(pos(c), [])
        if any(kind == "ranged" for kind, _ in held):
            continue
        if held:
            melee.append(f"{c['name']} ({_short(held[0][1])})")
        else:
            empty.append(c["name"])
    if not melee and not empty:
        return False, "garrisons: a ranged unit in every city center"
    parts = ([f"melee in {', '.join(melee)}"] if melee else []) + ([f"no garrison in {', '.join(empty)}"]
                                                                  if empty else [])
    return True, "garrisons: " + "; ".join(parts) + ": ranged inside, melee beside (rule 10)"


def repairs(ctx):
    """Pillaged districts and buildings. A city repairs one at a time, through production (the build
    order puts repairs first), so a city repairing any of its own is in hand."""
    waiting, busy, tiles = [], [], 0
    for c in core.cities():
        tiles += len(c["pillaged_tiles"])
        if c["pillaged"]:
            cur = c["building"].split(" ")[0]
            fixing = any(cur in ("DISTRICT_" + p, "BUILDING_" + p) for p in c["pillaged"])
            (busy if fixing else waiting).append(f"{c['name']} {', '.join(c['pillaged'])}")
    tail = (f"; repairing {'; '.join(busy)}" if busy and waiting else "") + (
        f"; {tiles} pillaged tile(s) for builders" if tiles else "")
    if waiting:
        return True, "repairs: pillaged, not being repaired: " + "; ".join(waiting) + tail
    return False, "repairs: " + (f"repairing {'; '.join(busy)}" if busy else "nothing pillaged") + tail


def buildings(ctx):
    """Buildings a city can build now that the strategy's build order never names: the autopilot never
    queues them (cities idled on filler projects beside an Amphitheater or a Food Market for that)."""
    order = [item for step in plan.BUILD for item in step["items"]]

    def named(n):
        return n in order or any(i.endswith("*") and n.startswith(i[:-1]) for i in order)
    left = {}
    for c in core.cities():
        for n, o in core.production(c["id"]).items():
            if o["kind"] == "Buildings" and o["buy"] and not named(n):  # a wonder has no gold price
                left.setdefault(n, []).append(c["name"])
    if not left:
        return False, "buildings: the build order names every building the cities can build"
    return True, ("buildings: never queued by the build order: "
                  + "; ".join(f"{_short(n)} ({', '.join(names)})" for n, names in sorted(left.items()))
                  + ": build them by hand or name them in the strategy")


def districts(ctx):
    """The strategy's core districts, built or under way in every city that can build them now (a city
    building one of them is under way)."""
    lacking, wanted = [], ["DISTRICT_" + d for d in plan.CORE_DISTRICTS]
    for c in core.cities():
        if c["building"].split(" ")[0] in wanted:
            continue
        opts = core.production(c["id"])
        miss = [d for d in plan.CORE_DISTRICTS if d not in c["districts"] and "DISTRICT_" + d in opts]
        if miss:
            lacking.append(f"{c['name']} {', '.join(miss)}")
    core_districts = ", ".join(plan.CORE_DISTRICTS)
    if lacking:
        return True, f"districts: a core district ({core_districts}) could be built and isn't: " + "; ".join(lacking)
    return False, f"districts: {core_districts} built or under way wherever a city can build them"


def growth(ctx):
    """Cities not growing."""
    stuck = [f"{c['name']} ({c['surplus']:+g} food/t)" for c in core.cities() if not c["growing"]]
    if stuck:
        return True, "growth: not growing: " + ", ".join(stuck) + ": check food, sea tiles and housing"
    return False, "growth: every city grows"


def idle(ctx):
    """Great People not used yet (rule 19: use them as soon as they appear) and, once the autopilot has
    played this turn, builders with charges and settlers left with moves (rules 2 and 3)."""
    units, stuck = core.units(), set(ctx["mem"].get("gp_warned", []))
    out = [f"{_short(u['type']).replace('_', ' ').title()} {u['name']}[{u['id']}] ({u['x']},{u['y']})"
           + (": no valid site" if u["id"] in stuck else "") for u in units if u["type"].startswith("UNIT_GREAT_")]
    note = ""
    if ctx["played"]:
        out += [f"{u['name']}[{u['id']}] ({u['x']},{u['y']})"
                + (f" {u['charges']} charge{'s' if u['charges'] != 1 else ''}" if u["charges"] else "")
                for u in units if u["mv"] > 0 and (u["type"] == "UNIT_SETTLER"
                                                   or (u["type"] == "UNIT_BUILDER" and u["charges"]))]
    else:
        note = " (builders and settlers: the autopilot hasn't played this turn)"
    if out:
        return True, "idle: " + "; ".join(out) + note
    return False, "idle: no Great Person waiting" + (", no builder or settler left with moves" if ctx["played"]
                                                     else "") + note


def loyalty(ctx):
    """Cities losing loyalty (at 0 a city becomes a free city; below 50 its yields drop)."""
    losing, low = [], []
    for c in core.cities():
        if c["loyalty"]:
            value, per_turn, flips = c["loyalty"]
            flips = flips if per_turn < 0 else None  # the game reports a flip countdown even while loyalty rises
            text = f"{c['name']} {value:g} ({per_turn:+g}/turn" + (f", flips in {flips} turns)" if flips else ")")
            (losing if per_turn < 0 else low).append(text)
    if losing:
        return True, ("loyalty: losing: " + "; ".join(losing)
                      + ": governor, garrison with Limitanei, Martial Law, Praetorium, amenities")
    return False, "loyalty: no city losing loyalty" + (f" (low but rising: {'; '.join(low)})" if low else "")


def government(ctx):
    """A government of the plan unlocked but not adopted: the autopilot stops only the turn it unlocks."""
    gov = _policies(ctx)[0]
    name = _short(gov).replace("_", " ").title() if gov else "?"
    due = research.government_due(gov, _known(ctx))
    return (True, f"government: {name}; {due}") if due else (False, f"government: {name}")


def policies(ctx):
    """Rule 7: every policy slot filled, and no card the game marks obsolete (the autopilot replaces one
    the turn a civic completes, when the change is free)."""
    slots = _policies(ctx)[1]
    empty = [f"slot {i} ({kind}) empty" for i, kind, card in slots if card is None]
    obsolete = research.policy_state()[0]
    stale = [f"slot {i} {_short(card)} obsolete" for i, _, card in slots if card in (obsolete or ())]
    if empty or stale:
        return True, "policies: " + ", ".join(stale + empty) + ": reslot (rule 7)"
    return False, f"policies: {len(slots)} slots filled" + (", none obsolete" if obsolete is not None
                                                             else " (obsolete cards unread)")


def era(ctx):
    """Era score against the Dark and Golden Age lines (rule 8: aim for Golden Ages)."""
    s = core.overview()["era_score"]
    if not s:
        return None, "era: get_game_overview shows no era score"
    score, dark, golden = s
    if score < dark:
        return True, (f"era: score {score}, {dark - score} short of avoiding a Dark Age (Golden {golden}): "
                      "districts, Great People, camps, trade routes")
    return False, f"era: score {score}" + (f", {golden - score} short of a Golden Age" if score < golden
                                           else f", Golden Age reached ({golden})")


ITEMS = (space_race, victory, techs, civs, bank, trade, garrisons, repairs, buildings, districts, growth, idle,
         loyalty, government, policies, era)
