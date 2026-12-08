"""Army: city-center shots, attacks, captures, promotions, barbarian camps and standby positions.

Only barbarians and civs at war with us are fought (core.threats). Units listed with `t ARMY + ids`
are left to a manual campaign: no camp hunts, escorts or standby moves.
"""
import os
import re
import sys

from . import client, config, core, gamedata, lua, parse, plan
from .core import R, act, hexdist, neighbors, now_at, pos, warn
from .gamedata import is_civilian, is_siege

CIVILIANS = ("UNIT_SETTLER", "UNIT_BUILDER")  # the civilians a military unit can capture
EXPLORER_SHIPS = ("UNIT_CARAVEL",)          # ships that explore the ocean to meet every civ (playbook)
FRONTIER_TRIES = 8                             # frontier tiles an explorer tries per turn before giving up
CITY_RANGE = 2                                 # tiles a city center's ranged attack reaches


def do_city_attacks():
    """User rule: city centers shoot whenever an enemy is in range (2 tiles, '>> CAN ATTACK' lines of
    get_cities): siege units first, then the weakest; the next target when one is out of range or sight."""
    names = {c["id"]: c["name"] for c in core.cities()}
    for cid, (cpos, targets) in parse.city_targets(core.cities_text()).items():
        targets = [e for e in targets if hexdist(cpos, (e[1], e[2])) <= CITY_RANGE and e[3] not in CIVILIANS]
        for _, x, y, t in sorted(targets, key=lambda e: (not is_siege(e[3]), e[0])):
            out = act("city_action", {"city_id": cid, "action": "attack", "target_x": x, "target_y": y},
                      f"{names.get(cid, cid)} shoots {t[5:]}@{x},{y}", quiet=True)
            if not any(k in str(out) for k in ("OUT_OF_RANGE", "NO_LOS", "NO_ENEMY")):
                break


def do_military(units, threats):
    """Scouts explore (or fall back to the nearest city when a hostile is near: a scout can't fight), promotions are taken, and units attack the enemies next to them: siege units
    first (user rule 14), a ranged attack always, a melee attack only to finish a weak unit safely."""
    foes = {pos(t) for t in threats}
    form = core.formations() if any(u["type"] == "UNIT_SETTLER" for u in units) else {}
    do_captures(units, threats, form)
    for u in units:
        if u["type"] == "UNIT_SCOUT" and foes and core.nearest_dist(pos(u), foes) <= plan.DANGER:
            homes = [pos(c) for c in core.cities()]
            if homes and u["mv"] > 0:
                home = min(homes, key=lambda c: hexdist(pos(u), c))
                act("unit_action", {"unit_id": u["id"], "action": "move", "target_x": home[0], "target_y": home[1]},
                    f"scout {u['id']} flees -> {home}")
            continue
        if u["type"] in EXPLORER_SHIPS and u["mv"] > 0:
            # a Caravel built to meet the civs overseas sat idle in port: it sails to the nearest
            # unexplored water every turn
            if not scout_frontier(u, foes, lua.FRONTIER_SEA):
                warn(f"{u['name']} {u['id']}: no unexplored water left")
            continue
        if u["type"] == "UNIT_SCOUT" and u["mv"] >= u["mmax"]:
            if scout_frontier(u, foes):
                continue  # auto-explore fails often (closed borders, idle scouts): it is only the fallback
            act("unit_action", {"unit_id": u["id"], "action": "automate"}, f"scout {u['id']} explores")
        if u["promo"]:
            m = re.search(r"\((PROMOTION_\w+)\)", client.call("get_unit_promotions", {"unit_id": u["id"]}))
            if m:
                act("promote_unit", {"unit_id": u["id"], "promotion_type": m.group(1)},
                    f"promote {u['name']} {m.group(1)[10:]}")
        if not u["targets"] or u["mv"] <= 0 or form.get(u["id"], 1) > 1:
            continue  # escorts stay with their settler (an attack from a formation can drag the settler along)
        targets = [t for t in u["targets"] if pos(t) in foes]
        if not targets:
            continue
        t = min(targets, key=lambda t: (not is_siege(t["type"]), t["hp"]))
        if (u["rs"] > 0 or (t["hp"] <= 35 and u["hp"] >= 50)) and melee_safe(u, t["x"], t["y"]):
            act("unit_action", {"unit_id": u["id"], "action": "attack", "target_x": t["x"], "target_y": t["y"]},
                f"{u['name']} attacks {t['type'][5:]}({t['x']},{t['y']})")


def scout_frontier(u, foes, code=None):
    """A scout walks to the nearest revealed land tile next to unrevealed land, away from hostiles. Auto-explore stopped at closed borders and left scouts idle for many turns
    while civs stayed unmet."""
    sea = code is not None
    out = client.lua(code or lua.FRONTIER, "frontier sea" if sea else "frontier", locked=True)
    tiles = [(int(a), int(b)) for a, b in re.findall(r"FR\|(\d+)\|(\d+)", out)]
    tiles = [t for t in tiles if t != pos(u) and core.nearest_dist(t, foes) > plan.DANGER]
    if not tiles:
        return False
    # the nearest tile can be unreachable (polar ice, a lake, closed borders): a Caravel sat at the
    # map's edge for turns. The next nearest are tried until a move gets somewhere.
    # tiles a full turn's move away come first: the nearest one, a tile or two off, left a Caravel
    # with most of its moves unused every turn
    far = lambda t: (hexdist(pos(u), t) < u["mv"], hexdist(pos(u), t))
    # a goal still on the frontier is kept: re-picking every turn bounced a scout between two
    # tiles on opposite sides of the capital for 15 turns while civs stayed unmet
    goals = R.mem.setdefault("explore_goal", {})
    goal = tuple(goals.get(str(u["id"]), ()))
    order = sorted(tiles, key=far)[:FRONTIER_TRIES]
    if goal in tiles:
        order = [goal] + [t for t in order if t != goal]
    for t in order:
        goals[str(u["id"])] = list(t)
        out = act("unit_action", {"unit_id": u["id"], "action": "move", "target_x": t[0], "target_y": t[1]},
                  f"{'ship' if sea else 'scout'} {u['id']} -> frontier {t}")
        if moved(out, pos(u)):
            return True
    return False


def moved(out, start):
    """Whether a move result left the unit somewhere else (a dry run counts as moved)."""
    return out == "DRY" or now_at(out) not in (None, start)


def do_captures(units, threats, form):
    """User rule: capture lone enemy settlers and builders (barbarian-held ones too) by stepping a
    military unit onto their tile. One guard next to it: only from an adjacent tile; two: leave it."""
    hostile = list(threats)
    seen = {pos(t) for t in hostile}
    # enemy civilians are not in the threat list
    for line in client.lua(lua.ENEMY_CIVILIANS, "enemy civilians").splitlines():
        f = line.split("|")
        if len(f) == 4 and f[0] == "CIV" and (int(f[2]), int(f[3])) not in seen:
            hostile.append({"type": f[1], "x": int(f[2]), "y": int(f[3]), "cs": 0, "hp": 100, "owner": "enemy"})
    mil = {pos(t) for t in hostile if not is_civilian(t["type"])}
    towns = set(core.foreign_cities())  # a civilian inside a city: stepping in attacks the city itself
    for t in hostile:
        p = pos(t)
        if t["type"] not in CIVILIANS or p in mil or p in towns:
            continue
        guards = sum(hexdist(p, m) <= 1 for m in mil)
        cands = [u for u in units if not is_civilian(u["type"]) and u["cs"] > 0 and u["mv"] > 0
                 and "GREAT" not in u["type"] and form.get(u["id"], 1) <= 1
                 and hexdist(pos(u), p) <= (1 if guards else 2)]
        if guards > 1 or not cands:
            continue
        u = max(cands, key=lambda u: (u["hp"], u["cs"]))
        act("unit_action", {"unit_id": u["id"], "action": "move", "target_x": p[0], "target_y": p[1]},
            f"{u['name']} captures {t['type'][5:]}({p[0]},{p[1]})")
        u["mv"] = 0


def _combat_lua():
    """civ6-mcp's combat-estimate Lua: from the installed civ_mcp package (civ6-mcp's own Python), else
    from the checkout's src folder (CIV6_MCP_DIR)."""
    try:
        from civ_mcp.lua import units
    except ImportError:
        src = os.path.join(config.MCP_DIR, "src")
        if src not in sys.path:
            sys.path.insert(0, src)
        from civ_mcp.lua import units
    return units


def melee_safe(u, x, y, min_hp=None):
    """User rule: no suicide attacks. A melee attack goes ahead only if the game's combat estimate
    leaves the attacker with MELEE_MIN_HP (or min_hp). Ranged attacks take no damage."""
    if u.get("rs", 0) > 0:
        return True
    try:
        lu = _combat_lua()
        lines = client.lua(lu.build_combat_estimate_query(u["idx"], x, y), "combat estimate",
                           ctx="ingame").splitlines()
        est = lu.parse_combat_estimate(lines, 0, 0)
    except Exception as e:
        warn(f"combat estimate failed for {u['id']}: {e}")
        return False
    if not est:
        return False
    if u["hp"] - est.est_damage_to_attacker >= (plan.MELEE_MIN_HP if min_hp is None else min_hp):
        return True
    warn(f"{u['name']} {u['id']} skips attack on ({x},{y}): est -{est.est_damage_to_attacker} of {u['hp']} HP")
    return False


def do_camps(units, threats, cities):
    """User rule: barbarian camps keep spawning raiders until destroyed, so spare units hunt the camps
    within CAMP_RANGE of our cities. They fight together (support and flanking bonuses): hunters gather
    2 tiles out and attack once CAMP_GROUP of them are there. Each city keeps its garrison, a ranged unit
    first (rule 10: a slinger sent hunting while warriors sat in the city was lost in the open). A camp
    with fewer than CAMP_GROUP hunters in reach is left alone, so its units stay free as escorts (hunters
    waiting for a group that never formed held two settlers for 10 turns). Returns the ids of the hunters."""
    city_tiles = {pos(c) for c in cities}
    camps = [c for c in core.camps() if core.nearest_dist(c, city_tiles) <= plan.CAMP_RANGE]
    if not camps:
        return set()
    form = core.formations()
    hostile = {pos(t): t for t in threats}
    mil = [m for m in units if m["cs"] > 0 and not is_civilian(m["type"]) and form.get(m["id"], 1) == 1
           and m["mv"] > 0 and m["hp"] >= 50]
    keep = set()
    for ct in city_tiles:
        here = sorted((m for m in mil if pos(m) == ct), key=lambda m: (m["rs"] == 0, -m["cs"]))
        if here:
            keep.add(here[0]["id"])
    hunters = {}
    for m in mil:
        camp = min(camps, key=lambda c: hexdist(pos(m), c))
        if m["id"] not in keep and hexdist(pos(m), camp) <= plan.CAMP_RANGE + 4:
            hunters.setdefault(camp, []).append(m)
    used = set()
    # an unguarded camp is taken at once by the nearest melee unit: it stops the spawns and pays out
    for camp, group in hunters.items():
        if hostile.get(camp):
            continue
        melee = sorted((hexdist(pos(m), camp), m["id"], m) for m in group if m["rs"] == 0)
        if melee and melee[0][0] <= 3:
            m = melee[0][2]
            used.add(m["id"])
            act("unit_action", {"unit_id": m["id"], "action": "move", "target_x": camp[0], "target_y": camp[1]},
                f"{m['name']} {m['id']} takes the empty camp {camp}")
    hunters = {c: [m for m in g if m["id"] not in used] for c, g in hunters.items()
               if hostile.get(c) and len(g) >= plan.CAMP_GROUP}
    for camp, group in hunters.items():
        ready = sum(1 for g in group if hexdist(pos(g), camp) <= 2)
        defender = hostile.get(camp)
        for m in group:
            used.add(m["id"])
            d = hexdist(pos(m), camp)
            move = {"unit_id": m["id"], "action": "move", "target_x": camp[0], "target_y": camp[1]}
            if ready < plan.CAMP_GROUP and d <= 2:
                act("unit_action", {"unit_id": m["id"], "action": "fortify"},
                    f"{m['name']} {m['id']} waits for the group at {pos(m)}")
            elif ready < plan.CAMP_GROUP and d == 3:
                # a move onto the camp stops beside it (or razes it when nobody guards it)
                act("unit_action", move, f"{m['name']} {m['id']} joins the group near camp {camp}")
            elif d == 1 and not defender and m["rs"] == 0:
                act("unit_action", move, f"{m['name']} {m['id']} razes camp {camp}")
            elif (defender and camp in {pos(t) for t in m["targets"]}
                  and (m["rs"] > 0 or defender["hp"] <= 50 or m["hp"] >= 90) and melee_safe(m, *camp)):
                act("unit_action", {"unit_id": m["id"], "action": "attack", "target_x": camp[0], "target_y": camp[1]},
                    f"{m['name']} attacks the camp's defender {camp}")
            elif d > 1:
                act("unit_action", move, f"{m['name']} {m['id']} -> camp {camp}")
    if used:
        warn(f"camp hunt: {len(used)} units vs camps {camps}")
    return used


def do_standby(units, threats, cities, busy=()):
    """User rules: every city center holds a unit, ranged first, and troops on standby wait close to a
    city, together and fortified (let the enemy attack fortified units; damaged units heal there).
    Idle land units fill empty city centers (the nearest, a ranged unit counting as 3 tiles nearer),
    the rest move next to their nearest city and fortify. Units near enemies, in a formation, that
    already acted or that are listed in `busy` are left alone."""
    if not cities:
        return
    city_tiles = [pos(c) for c in cities]
    hostile = [pos(t) for t in threats]
    form = core.formations()
    occupied = {pos(u) for u in units}
    land = [u for u in units if gamedata.is_land(u["type"]) and (u["cs"] > 0 or u["rs"] > 0)
            and form.get(u["id"], 1) == 1 and u["id"] not in busy and not u["route"]]
    garrisoned = {pos(u) for u in land if pos(u) in city_tiles and not is_siege(u["type"])}
    free = [u for u in land if u["mv"] >= u["mmax"] and not u["targets"] and core.nearest_dist(pos(u), hostile) > 3
            and (pos(u) not in city_tiles or sum(pos(o) == pos(u) for o in land) > 1)]  # a lone defender stays
    for ct in city_tiles:
        defenders = [u for u in free if not is_siege(u["type"])]
        if ct in garrisoned or not defenders:
            continue
        u = min(defenders, key=lambda u: (hexdist(pos(u), ct) + (0 if u["rs"] else 3), -max(u["cs"], u["rs"])))
        if hexdist(pos(u), ct) > 12:
            continue
        free.remove(u)
        out = act("unit_action", {"unit_id": u["id"], "action": "move", "target_x": ct[0], "target_y": ct[1]},
                  f"{u['name']} {u['id']} -> garrison city {ct}")
        if now_at(out) == ct:
            act("unit_action", {"unit_id": u["id"], "action": "fortify"}, f"{u['name']} {u['id']} fortifies {ct}")
    # rule 10: a city held by a melee unit calls the nearest free ranged unit beside it; do_swaps puts
    # it inside next turn (melee units sat inside walls while archers stood in the open)
    for ct in city_tiles:
        inside = [u for u in land if pos(u) == ct and not is_siege(u["type"])]
        if not inside or any(u["rs"] > 0 for u in inside):
            continue
        if any(u["rs"] > 0 and hexdist(pos(u), ct) == 1 for u in land):
            continue  # one is already beside it: the swap takes it in
        ranged = sorted((hexdist(pos(u), ct), u["id"], u) for u in free
                        if u["rs"] > 0 and not is_siege(u["type"]) and pos(u) not in city_tiles
                        and hexdist(pos(u), ct) <= 8)
        if not ranged:
            continue
        u = ranged[0][2]
        spots = sorted((t for t in neighbors(ct) if t not in occupied), key=lambda t: (hexdist(pos(u), t), t))
        for t in spots[:4]:
            out = act("unit_action", {"unit_id": u["id"], "action": "move", "target_x": t[0], "target_y": t[1]},
                      f"{u['name']} {u['id']} -> beside melee-held city {ct} at {t}")
            if "Error" in str(out) and "now_at" not in str(out):
                continue
            occupied.add(t)
            free.remove(u)
            break
    for u in free:
        p = pos(u)
        if p in city_tiles:
            continue  # a spare unit in a city is close enough
        near = min(city_tiles, key=lambda c: hexdist(p, c))
        if hexdist(p, near) <= 1:
            continue
        spots = sorted((t for t in neighbors(near) if t not in occupied), key=lambda t: (hexdist(p, t), t))
        for t in spots[:4]:
            out = act("unit_action", {"unit_id": u["id"], "action": "move", "target_x": t[0], "target_y": t[1]},
                      f"{u['name']} {u['id']} -> standby next to city {near} at {t}")
            if "Error" in str(out) and "now_at" not in str(out):
                continue  # impassable or taken: try the next spot
            occupied.add(t)
            if now_at(out) == t:
                act("unit_action", {"unit_id": u["id"], "action": "fortify"}, f"{u['name']} {u['id']} fortifies {t}")
            break
    fortify_idle([u["id"] for u in land if u["mv"] >= u["mmax"] and not u["targets"]])


def fortify_idle(ids):
    """User rule: idle units stand fortified. Units already in place (in a city, beside one) got no order,
    so they stood unfortified; the game refuses FORTIFY to units already fortified or unable to."""
    if not ids:
        return
    code = ('local me=Game.GetLocalPlayer(); local n=0; '
            f'for _,id in ipairs({{{",".join(str(i) for i in ids)}}}) do local u=UnitManager.GetUnit(me,id); '
            'if u and UnitManager.CanStartOperation(u, UnitOperationTypes.FORTIFY, nil, true) then '
            'UnitManager.RequestOperation(u, UnitOperationTypes.FORTIFY, {}); n=n+1 end end; print("FORTIFIED|"..n)')
    if core.R.dry:
        return
    m = re.search(r"FORTIFIED\|(\d+)", str(client.call("run_lua", {"code": code, "context": "ingame"})))
    if m and int(m.group(1)):
        core.did(f"{m.group(1)} idle units fortified")


def do_swaps(units, cities, busy=()):
    """User rules: a ranged unit next to a city held by a healthy melee unit trades places with it (rule 10:
    ranged units hold city centers), and a wounded unit next to a city whose garrison is a healthy unit of
    the same kind trades places with it, so it heals inside and the fresh one holds the field (an archer
    left wounded outside a city with a full-health archer in it was lost)."""
    city_tiles = {pos(c) for c in cities}
    mil = [u for u in units if gamedata.is_land(u["type"]) and (u["cs"] > 0 or u["rs"] > 0) and u["mv"] > 0
           and u["id"] not in busy and not is_siege(u["type"]) and not is_civilian(u["type"])]
    done = set()
    for ct in city_tiles:
        inside = [u for u in mil if pos(u) == ct and u["hp"] >= plan.SWAP_HEALTHY_HP and u["id"] not in done]
        for g in inside:
            def wants_in(u):
                if u["rs"] > 0 and g["rs"] == 0:
                    return True  # rule 10: the ranged unit holds the city center, the melee unit stands beside it
                return u["hp"] <= plan.SWAP_WOUNDED_HP and (u["rs"] > 0) == (g["rs"] > 0)
            hurt = sorted((u for u in mil if hexdist(pos(u), ct) == 1 and wants_in(u) and u["id"] not in done),
                          key=lambda u: (u["rs"] == 0, u["hp"]))
            if not hurt:
                continue
            w = hurt[0]
            code = (f'local me=Game.GetLocalPlayer(); local g=UnitManager.GetUnit(me,{g["id"]}); '
                    f'local t={{}}; t[UnitOperationTypes.PARAM_X]={w["x"]}; t[UnitOperationTypes.PARAM_Y]={w["y"]}; '
                    f'if UnitManager.CanStartOperation(g, UnitOperationTypes.SWAP_UNITS, nil, t) then '
                    f'UnitManager.RequestOperation(g, UnitOperationTypes.SWAP_UNITS, t); print("OK:SWAPPED") '
                    f'else print("ERR:CANNOT_SWAP") end')
            out = act("run_lua", {"code": code + ' print("---END---")', "context": "ingame"},
                      f"swap {w['name']} {w['id']} ({w['hp']} HP) into {ct} for {g['name']} {g['id']}")
            if "SWAPPED" in str(out) or out == "DRY":
                done |= {g["id"], w["id"]}
                act("unit_action", {"unit_id": w["id"], "action": "fortify"}, f"{w['name']} {w['id']} heals in {ct}",
                    quiet=True)
            break
    return done
