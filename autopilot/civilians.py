"""Civilians: protecting builders and settlers, escorts, settling, builder jobs and Great People.

Memory kept between turns (var/auto_state.json): settle (settler id -> claimed site), bad_tasks
(builder jobs that keep failing), gp_warned and gp_failed (Great People with nothing to do, sites
that failed), seen_hostiles (hostiles remembered for 4 turns after they drop out of sight).
"""
import re

from . import client, core, lua, parse, plan
from .core import R, act, did, hexdist, need, now_at, ok, pos, warn
from .gamedata import is_civilian, is_siege

PROTECTED = ("UNIT_BUILDER", "UNIT_SETTLER")
ESCORT_MIN_CS = 20      # a settler escort is a melee unit at least this strong (a Warrior) ...
ESCORT_MIN_HP = 60      # ... and this healthy


def do_protect(units, threats, cities):
    """User rule 1: always protect builders and settlers. One within DANGER tiles of a hostile unit
    goes into the nearest city, or onto a guarded tile. Returns the ids handled here, which the
    settler and builder phases then leave alone."""
    hostile = [pos(t) for t in threats]
    if not hostile:
        return set()
    city_tiles = [pos(c) for c in cities]
    guard = {pos(u) for u in units if u["cs"] > 0 and not is_civilian(u["type"])}
    form = core.formations()
    sites = {tuple(v) for v in R.mem.get("settle", {}).values()}
    held = set()
    for u in units:
        if u["type"] not in PROTECTED:
            continue
        p = pos(u)
        if u["type"] == "UNIT_SETTLER" and p in sites and u["mv"] > 0:
            continue  # standing on its site: the city is founded this turn
        d = core.nearest_dist(p, hostile)
        if d > plan.DANGER:
            continue
        held.add(u["id"])
        if p in city_tiles or (p in guard and d > 1) or (form.get(u["id"], 1) > 1 and d > 1):
            warn(f"{u['name']} {u['id']} holding at {p} (hostile {d} tiles away)")
            continue
        if u["mv"] <= 0:
            (warn if core.nearest_dist(p, city_tiles) <= 2 else need)(f"{u['name']} {u['id']} at {p} exposed, no moves")
            continue
        safe = sorted(city_tiles + [g for g in guard if core.nearest_dist(g, hostile) > 1],
                      key=lambda c: (hexdist(p, c), c not in city_tiles))
        if not safe or hexdist(p, safe[0]) > 6:
            need(f"{u['name']} {u['id']} at {p} threatened, no safe tile nearby")
            continue
        out = act("unit_action", {"unit_id": u["id"], "action": "move", "target_x": safe[0][0], "target_y": safe[0][1]},
                  f"{u['name']} {u['id']} retreats -> {safe[0]}")
        here = now_at(out) or p
        if here != safe[0]:
            guarded = here in guard or core.nearest_dist(here, city_tiles) <= 2
            warn(f"{u['name']} {u['id']} " + (f"could not retreat; guarded at {here}" if guarded
                                               else f"retreating, not yet safe at {here}"))
    return held


def link_units(civ_id, mil_id):
    """Put a civilian and a military unit on the same tile into one formation (they move together)."""
    if R.dry:
        did(f"link {civ_id}+{mil_id}")
        return True
    good = "LINKED" in core.lua_act(lua.link(civ_id, mil_id), "link units")
    did(f"escort {civ_id}+{mil_id}" + ("" if good else " FAILED"))
    return good


def escort(u, units, cities, form, busy):
    """User rule 2: settlers travel with an escort. Makes sure settler u is in a formation with a melee
    unit (a slinger escort once lost its settler). Returns True when the settler may move this turn."""
    if form.get(u["id"], 1) > 1:
        return True
    p = pos(u)
    city_tiles = {pos(c) for c in cities}
    army = set(R.mem.get("army", []))
    mil = sorted((m for m in units if m["cs"] >= ESCORT_MIN_CS and m["rs"] == 0 and not is_civilian(m["type"])
                  and m["id"] not in busy and form.get(m["id"], 1) == 1 and m["hp"] >= ESCORT_MIN_HP
                  and m["id"] not in army and not is_siege(m["type"])), key=lambda m: -m["cs"])
    here = [m for m in mil if pos(m) == p]
    if here:
        busy.add(here[0]["id"])
        return link_units(u["id"], here[0]["id"])

    def spare(m):  # a city keeps its last defender
        return pos(m) not in city_tiles or sum(pos(o) == pos(m) for o in mil) > 1
    near = sorted((hexdist(p, pos(m)), m["id"], m) for m in mil if spare(m) and m["mv"] > 0)
    near = [n for n in near if n[0] <= 6]
    if not near:
        warn(f"settler {u['id']} at {p}: no escort available, holding")
        return False
    m = near[0][2]
    busy.add(m["id"])
    out = act("unit_action", {"unit_id": m["id"], "action": "move", "target_x": p[0], "target_y": p[1]},
              f"{m['name']} {m['id']} -> escort settler {u['id']} at {p}")
    if "STACKING" not in str(out):
        return now_at(out) == p and link_units(u["id"], m["id"])
    # another military unit holds the settler's tile: the settler goes to its escort instead
    out = act("unit_action", {"unit_id": u["id"], "action": "move", "target_x": m["x"], "target_y": m["y"]},
              f"settler {u['id']} -> escort {m['id']} at {pos(m)}")
    if now_at(out) == pos(m):
        link_units(u["id"], m["id"])
    return False  # linked or not, it moves on next turn


def do_settlers(units, threats, cities, held=(), busy=()):
    """Settlers claim the best safe site (no loyalty trouble, no hostiles within DANGER tiles) and found
    a city there; a settler on its claimed site founds at once, hostiles or not. Units in `busy`
    (camp hunters) are not called over as escorts."""
    claimed = R.mem.setdefault("settle", {})
    hostile = [pos(t) for t in threats]
    live = {str(u["id"]) for u in units}
    for k in [k for k in claimed if k not in live]:
        claimed.pop(k)
    form, busy = None, set(busy)
    for u in units:
        if u["type"] != "UNIT_SETTLER" or u["mv"] <= 0 or u["id"] in held:
            continue
        p, key = pos(u), str(u["id"])
        if key in claimed and tuple(claimed[key]) == p:
            act("unit_action", {"unit_id": u["id"], "action": "found_city"}, f"found city {p}")
            if not R.dry:
                claimed.pop(key, None)
            continue
        if form is None:
            form = core.formations()
        if not escort(u, units, cities, form, busy):
            continue
        if core.nearest_dist(p, hostile) <= plan.DANGER:
            escort_strike(u, units, threats)
            warn(f"settler {u['id']} at {p}: hostiles within {plan.DANGER} tiles, holding")
            continue
        tgt = tuple(claimed[key]) if key in claimed else None
        if not tgt:
            taken = {tuple(v) for k, v in claimed.items() if k != key}

            def safe(sites):
                return [(c, s) for c, s, rest in sites if "Loyalty" not in rest and c not in taken
                        and core.nearest_dist(c, hostile) > plan.DANGER]
            near = safe(parse.settle_sites(client.call("get_settle_advisor", {"unit_id": u["id"]})))
            if near:
                tgt = near[0][0]
            else:  # nothing safe nearby: the best safe site in reach, minus 2 points per tile of travel
                far = [(s - 2 * hexdist(p, c), c) for c, s in safe(parse.settle_sites(
                    client.call("get_global_settle_advisor"))) if hexdist(p, c) <= 12]
                tgt = max(far)[1] if far else None
            if not tgt:
                warn(f"settler {u['id']} at {p}: no safe site")
                continue
            claimed[key] = list(tgt)
        if p != tgt:
            out = act("unit_action", {"unit_id": u["id"], "action": "move", "target_x": tgt[0], "target_y": tgt[1]},
                      f"settler {u['id']} -> {tgt}")
            if not ok(out):
                claimed.pop(key, None)
            if now_at(out) != tgt:
                continue
        act("unit_action", {"unit_id": u["id"], "action": "found_city"}, f"found city {tgt}")
        if not R.dry:
            claimed.pop(key, None)  # founded, or failed: a new site is picked next turn


def escort_strike(settler, units, threats):
    """User rule: a settler's melee escort may attack an isolated enemy next to it (no other hostile
    within 2 tiles of it) when the combat estimate leaves the escort with ESCORT_STRIKE_MIN_HP. The
    settler stays in the formation; a kill moves both onto the cleared tile."""
    from . import army
    p = pos(settler)
    escorts = [m for m in units if pos(m) == p and m["id"] != settler["id"] and not is_civilian(m["type"])
               and m["rs"] == 0 and m["cs"] > 0 and m["mv"] > 0]
    if not escorts:
        return
    m = escorts[0]
    for t in sorted(threats, key=lambda t: t["hp"]):
        tp = pos(t)
        if hexdist(p, tp) != 1 or is_civilian(t.get("type", "")):
            continue
        if any(hexdist(tp, pos(o)) <= 2 for o in threats if o is not t):
            continue  # not isolated: its friends would hit the formation next
        if army.melee_safe(m, *tp, min_hp=plan.ESCORT_STRIKE_MIN_HP):
            act("unit_action", {"unit_id": m["id"], "action": "attack", "target_x": tp[0], "target_y": tp[1]},
                f"escort {m['name']} {m['id']} strikes isolated {t.get('type', '?')} at {tp}")
            return


def remembered_hostiles(threats):
    """Hostiles drop out of sight when a builder steps back into a city, so each one is remembered for
    4 turns: otherwise the builder walks straight back out and retreats again every turn."""
    seen = [s for s in ([x, y, ttl - 1] for x, y, ttl in R.mem.get("seen_hostiles", [])) if s[2] > 0]
    for t in threats:
        seen = [s for s in seen if (s[0], s[1]) != pos(t)] + [[t["x"], t["y"], 4]]
    R.mem["seen_hostiles"] = seen
    return [(x, y) for x, y, _ in seen]


def do_builders(units, hostile, held=()):
    """Builders take the jobs of get_builder_tasks (most urgent first) plus the sea resources it leaves
    out; builders left idle improve the nearest bare tile (user rule 3: idle builders are a liability).
    Returns (jobs left without a builder, number of builders)."""
    builders = [u for u in units if u["type"] == "UNIT_BUILDER"]
    if not builders:
        return [], 0
    bad = R.mem.setdefault("bad_tasks", {})
    tasks, idle = parse.builder_tasks(client.call("get_builder_tasks"), held)
    taken = {(t["x"], t["y"]) for t in tasks}
    for line in client.lua(lua.SEA, "sea resources").splitlines():  # Fishing Boats
        f = line.split("|")
        if len(f) == 3 and f[0] == "SEA" and (int(f[1]), int(f[2])) not in taken:
            tasks.append({"x": int(f[1]), "y": int(f[2]), "res": "SEA", "verb": "build", "imp": "FISHING_BOATS",
                          "city": "", "pri": "HIGH", "near": None, "dist": None})
    order = {"URGENT": 0, "HIGH": 1, "NORMAL": 2}
    left = []
    for t in sorted(tasks, key=lambda t: order.get(t["pri"], 3)):
        tgt, job = (t["x"], t["y"]), f"{t['x']},{t['y']},{t['imp']}"
        if bad.get(job, 0) >= 2 or core.nearest_dist(tgt, hostile) <= 3:
            continue  # keeps failing (missing tech etc.), or hostiles nearby
        if t["dist"] == 0 and t["near"] not in idle:
            continue  # a builder without moves stands on the tile: it does the job next turn
        if not idle:
            left.append(t)
            continue
        bid = t["near"] if t["near"] in idle else min(idle, key=lambda i: hexdist(idle[i], tgt))
        if core.nearest_dist(idle[bid], hostile) <= plan.DANGER:
            idle.pop(bid)  # the builder itself is near hostiles: it stays where do_protect put it
            left.append(t)
            continue
        if t["pri"] == "NORMAL" and hexdist(idle[bid], tgt) > 6:
            left.append(t)
            continue
        at = idle.pop(bid)
        label = f"builder {bid} {t['imp']}{tgt}"
        if at == tgt:
            # an order that "succeeds" every turn without finishing (a repair on a tile lost to
            # coastal flooding) is given up after 3 turns
            rk = f"{bid}|{job}"
            R.task_repeat[rk] = R.task_repeat.get(rk, 0) + 1
            if R.task_repeat[rk] > 3:
                bad[job] = 2
                warn(f"builder {bid}: {t['imp']}{tgt} never completes, given up")
                continue
        else:
            out = act("unit_action", {"unit_id": bid, "action": "move", "target_x": tgt[0], "target_y": tgt[1]},
                      f"builder {bid} -> {t['imp']}{tgt}")
            if now_at(out) != tgt:
                continue
        if t["verb"] == "repair":
            act("unit_action", {"unit_id": bid, "action": "repair", "target_x": tgt[0], "target_y": tgt[1]}, label)
            continue
        out = act("unit_action", {"unit_id": bid, "action": "improve", "target_x": tgt[0], "target_y": tgt[1],
                                  "improvement": "IMPROVEMENT_" + t["imp"]}, label)
        if "CANNOT_IMPROVE" in out and "no moves" not in out:
            if "FEATURE_" in out and t["imp"] in ("MINE", "FARM", "QUARRY", "PASTURE", "PLANTATION"):
                act("unit_action", {"unit_id": bid, "action": "remove_feature"}, f"builder {bid} clears {tgt}")
            else:
                bad[job] = bad.get(job, 0) + 1
    filler_jobs(idle, hostile)
    return left, len(builders)


def filler_jobs(idle, hostile):
    """Builders with charges and no job improve the nearest bare owned tile (farm, mine, ...)."""
    ids = [b for b in idle if core.nearest_dist(idle[b], hostile) > 2]
    if not ids:
        return
    m = re.search(r"FILL\|(.*)", client.lua(lua.filler([idle[b] for b in ids]), "filler jobs"))
    if not m:
        return
    claimed = set()
    for bid, r in zip(ids, m.group(1).split(";")):
        f = r.split("|")
        if len(f) != 3:
            continue
        tgt, imp = (int(f[0]), int(f[1])), f[2]
        if tgt in claimed or core.nearest_dist(tgt, hostile) <= 2:
            continue
        claimed.add(tgt)
        if idle[bid] != tgt:
            out = act("unit_action", {"unit_id": bid, "action": "move", "target_x": tgt[0], "target_y": tgt[1]},
                      f"builder {bid} -> filler {imp[12:]}{tgt}")
            if now_at(out) != tgt:
                continue
        out = act("unit_action", {"unit_id": bid, "action": "improve", "target_x": tgt[0], "target_y": tgt[1],
                                  "improvement": imp}, f"builder {bid} filler {imp[12:]}{tgt}")
        if "FEATURE_" in out and "CANNOT_IMPROVE" in out:
            act("unit_action", {"unit_id": bid, "action": "remove_feature"}, f"builder {bid} clears {tgt}")


# ---------------------------------------------------------------- Great People

def _valid_tiles(out):
    """'Valid tiles: 60,29=DISTRICT_WONDER; ...' of a failed activation -> [(x, y)]."""
    m = re.search(r"Valid tiles: ([\d,=\w; ]+)", str(out))
    return [(int(a), int(b)) for a, b in re.findall(r"(\d+),(\d+)=", m.group(1))] if m else []


def do_great_people(ar, units, threats):
    """Recruit Great People when offered, then activate each one. Activating in place first asks the
    game itself: it works, or fails with the list of valid tiles (the advisor ignores real requirements
    such as a wonder in progress, which left six Great People idle for 40 turns)."""
    if any("Great Person" in a for a in ar):
        flag, name = False, ""
        for line in client.call("get_great_people").splitlines():
            if "[CAN RECRUIT]" in line:
                flag, name = True, line.strip().split(" — ")[0]
            m = re.search(r"\(individual_id: (\d+)\)", line)
            if m and flag:
                act("recruit_great_person", {"individual_id": int(m.group(1))}, f"recruit {name}")
                flag = False
    warned = R.mem.setdefault("gp_warned", [])
    failed = R.mem.setdefault("gp_failed", [])
    hostile = [pos(t) for t in threats]
    reserved = set()  # (type, x, y) claimed this turn

    def usable(u, c):
        return (core.nearest_dist(c, hostile) > 3 and (u["type"],) + c not in reserved
                and f"{u['id']},{c[0]},{c[1]}" not in failed)
    for u in units:
        if not u["type"].startswith("UNIT_GREAT_") or u["mv"] <= 0:
            continue
        activate = {"unit_id": u["id"], "action": "activate"}
        if u["id"] in warned:
            # nothing valid last time: retry quietly every turn (a wonder may have started since)
            here = "DRY" if R.dry else client.call("unit_action", activate)
            if "GP_ACTIVATED" in str(here):
                did(f"activate {u['name']} in place")
                warned.remove(u["id"])
                continue
            if not [c for c in _valid_tiles(here) if f"{u['id']},{c[0]},{c[1]}" not in failed]:
                continue
            warned.remove(u["id"])
        else:
            here = act("unit_action", activate, f"activate {u['name']} in place", quiet=True)
        if "GP_ACTIVATED" in str(here):
            continue
        tiles = _valid_tiles(here)
        if tiles:
            cands = [c for c in tiles if usable(u, c)]
            if cands:
                tgt = min(cands, key=lambda c: hexdist(c, pos(u)))
                reserved.add((u["type"],) + tgt)
                out = act("unit_action", {"unit_id": u["id"], "action": "move", "target_x": tgt[0], "target_y": tgt[1]},
                          f"{u['name']} -> valid site {tgt}")
                if now_at(out) == tgt:
                    act("unit_action", activate, f"activate {u['name']} @{tgt}")
                elif now_at(out) in (None, pos(u)):
                    failed.append(f"{u['id']},{tgt[0]},{tgt[1]}")  # no path (closed borders): give it up
                continue
            if u["id"] not in warned:  # the game's own list is all unreachable or unsafe: wait
                warn(f"{u['name']}: valid sites unreachable, waiting")
                warned.append(u["id"])
            continue
        if "CANNOT_ACTIVATE" in str(here):
            if u["id"] not in warned:
                warn(f"{u['name']}: nothing valid to activate on (needs e.g. a wonder in progress)")
                warned.append(u["id"])
            continue
        # no answer from the game (dry run): ask the advisor; its unit_index is the unit id
        txt = client.call("get_gp_advisor", {"unit_index": u["id"]})
        busy = {pos(o) for o in units if o["type"] == u["type"] and o["id"] != u["id"]}
        site = None
        for m in re.finditer(r"^\s+\d+\. (.+?) \((\d+),(\d+)\) — (?:CAN ACTIVATE|needs move|ready)", txt, re.M):
            tgt = (int(m.group(2)), int(m.group(3)))
            if usable(u, tgt) and tgt not in busy:
                site = (m.group(1), tgt)
                break
        if not site:
            if u["id"] not in warned:
                warn(f"{u['name']}: no valid activation site")
                warned.append(u["id"])
            continue
        name, tgt = site
        reserved.add((u["type"],) + tgt)
        if pos(u) != tgt:
            out = act("unit_action", {"unit_id": u["id"], "action": "move", "target_x": tgt[0], "target_y": tgt[1]},
                      f"{u['name']} -> {name} {tgt}")
            if now_at(out) != tgt:
                continue
        if "CANNOT_ACTIVATE" in str(act("unit_action", activate, f"activate {u['name']} @{name}")):
            failed.append(f"{u['id']},{tgt[0]},{tgt[1]}")
