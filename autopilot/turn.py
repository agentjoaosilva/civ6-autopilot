"""One autopilot pass over the current turn (plan_and_act), the AUTO loop and the state printouts.

The pass stops before ending the turn when something needs a human decision (NEEDS YOU): a city
attacked or lost, a change of wars, an Emergency, a rival close to winning, an unhandled
notification, the end of the game.
"""
import re
import time

from . import army, civilians, client, core, endturn, parse, perf, plan, research, watch
from . import cities as city
from .core import R, need, pos, warn

# Action-required notifications the pass takes care of; any other one stops the autopilot.
HANDLED = ("Policy Slot", "Unit Captured", "Spy", "Dedication", "WORLD_CONGRESS_RESULTS", "Discussion", "overnor",
           "Technology", "Civic", "Production", "Great Person", "nvoy", "romotion", "Command Units", "Trade",
           "Builder", "Settle", "World Congress")
# Action-required notifications that only warn: the player acts on them, but a stop on every pass would block AUTO.
# The game repeats "Consider Changing Governments" every turn; research stops once, the turn the government unlocks.
WARN_ONLY = ("Changing Governments",)
# a get_cities line of a city losing loyalty: "  Ostia (pop 3) ... | !! Loyalty: 28/100 (-4.7/turn, flips in 6 turns)"
LOYALTY = re.compile(r"^\s*(\S[^(]*?) \(pop.*Loyalty: ([\d.]+)/100 \(([-\d.]+)/turn, flips in (\d+) turns")


def loyalty_stops(cities_text):
    """A city losing loyalty flips to a free city: governor, garrison + Limitanei, amenities, growth.
    Stops when a city is LOYALTY_WARN_TURNS or fewer from flipping, and again only when its countdown
    gets shorter. A city that recovers is forgotten, so it stops again if it slides back."""
    seen, now = R.mem.get("loyalty_stops", {}), {}
    for line in cities_text.splitlines():
        m = LOYALTY.search(line)
        if not m or int(m.group(4)) > plan.LOYALTY_WARN_TURNS:
            continue
        name, left = m.group(1), int(m.group(4))
        msg = f"{name} loses loyalty ({m.group(2)}, {m.group(3)}/turn): flips in {left} turns"
        if left < seen.get(name, 99):
            need(msg)
        else:
            warn(msg)
        now[name] = left
    R.mem["loyalty_stops"] = now


def notices(ar):
    """Action-required notifications: a WARN_ONLY one warns, any other the pass doesn't handle stops it."""
    for a in ar:
        if any(k in a for k in WARN_ONLY):
            warn(a)
        elif not any(k in a for k in HANDLED):
            need(a)


def stop_checks(cities, ar, info):
    prev = R.mem.get("city_hp", {})
    for c in cities:
        p = prev.get(str(c["id"]))
        if p is not None and c["hp"] < p and (p - c["hp"] >= 40 or c["hp"] < 0.6 * c["hpmax"]):
            need(f"{c['name']} attacked (HP {p} -> {c['hp']})")
    lost = set(prev) - {str(c["id"]) for c in cities}
    if lost and prev:
        need(f"lost {len(lost)} city(ies)")
    R.mem["city_hp"] = {str(c["id"]): c["hp"] for c in cities}
    loyalty_stops(core.cities_text())
    w = core.wars()
    if w != R.mem.get("wars", []):
        need(f"wars changed: {R.mem.get('wars', [])} -> {w}")
    R.mem["wars"] = w
    turn = core.turn()
    # an Emergency against us (after taking a city-state or a capital) gives its members combat bonuses
    seen = {n: t for n, t in R.mem.get("emergencies", {}).items() if turn - t < 30}
    for n in info + ar:
        low = n.lower()
        if "razed" in low:
            need(f"notification: {n}")
        if "you have been defeated" in low:
            need(f"GAME OVER? notification: {n}")
        elif n.strip().rstrip(".").lower() in ("defeated!", "- defeated!"):
            # also sent when any civ or city-state is eliminated: our own end is caught by facts() below
            warn(f"notification: {n} (a civ or city-state was eliminated)")
        if "emergency" in low and n not in seen:
            need(f"notification: {n} (read its terms: members fight us with bonuses)")
            seen[n] = turn
    R.mem["emergencies"] = seen
    f = core.facts()
    if f["winner"] >= 0 or not f["alive"]:
        need(f"GAME OVER: winning team {f['winner']}, we are alive={f['alive']}")


def plan_and_act():
    """Make this turn's routine decisions. Returns (overview, notifications, size)."""
    with perf.phase("reads"):
        f = core.facts()
        core.check_game(f["seed"], f["leader"])
        ov = core.overview()
        ar, info = parse.notes(core.notes_text())
        units, threats, cities = core.units(), core.threats(), core.cities()
        stop_checks(cities, ar, info)
    with perf.phase("research"):
        research.do_research(ov, ar)
        research.do_dedication(ar, cities, f["era"], bool(core.wars()))
        try:
            research.do_policies()
        except Exception as e:
            warn(f"policies: {e}")
    with perf.phase("great people"):
        civilians.do_great_people(ar, units, threats)
    with perf.phase("army"):
        if core.wars() or threats:
            army.do_city_attacks()
        held = civilians.do_protect(units, threats, cities)
        army.do_swaps([u for u in units if u["id"] not in set(R.mem.get("army", []))], cities)
        units = core.units()
        army.do_military(units, threats)
    with perf.phase("governors"):
        city.do_envoys(ar)
        city.do_governors(cities, threats)
    reserved = set(R.mem.get("army", []))  # `t ARMY + ids`: a manual campaign
    with perf.phase("camps"):
        units, threats = core.units(), core.threats()  # fresh moves and targets after the fights
        hunters = army.do_camps([u for u in units if u["id"] not in reserved], threats, cities) if cities else set()
    with perf.phase("settlers"):
        civilians.do_settlers(units, threats, cities, held, busy=hunters | reserved)
    with perf.phase("standby"):
        units, threats = core.units(), core.threats()  # what is left idle after the camps and escorts
        army.do_standby([u for u in units if u["id"] not in reserved], threats, cities, busy=hunters)
    with perf.phase("builders"):
        left_tasks, n_builders = civilians.do_builders(units, civilians.remembered_hostiles(threats), held)
    with perf.phase("trade"):
        trade_free, _ = city.do_traders(core.threats())
    with perf.phase("economy"):
        cities = core.cities()  # with a city founded this turn
        homes = [pos(c) for c in cities]
        camps_near = any(core.nearest_dist(c, homes) <= plan.CAMP_RANGE for c in core.camps())
        ctx = city.build_ctx(cities, core.units(), threats, f, core.overview(), trade_free, left_tasks,
                             n_builders, camps_near)
        city.do_city_economy(cities, ctx)
    with perf.phase("garrisons"):
        try:
            city.do_garrisons()
        except Exception as e:
            warn(f"garrisons: {e}")
    with perf.phase("upgrades"):
        city.do_upgrades(ctx["reserve"])
    with perf.phase("patronage"):
        city.do_patronage(ctx, cities)
    with perf.phase("watch"):
        watch.victory_watch()
    notices(ar)
    R.mem["pass_turn"] = f["turn"]  # REVIEW calls builders and settlers left with moves after a pass idle
    with perf.phase("memory"):
        core.save_memory()
    return ov, info, {"cities": len(cities), "units": len(units)}


def print_pass(ov, info, secs):
    print(f"T{ov['turn']} gold {ov['gold']}({ov['gpt']:+d}) sci {ov['sci']:g} cul {ov['cul']:g} | "
          f"Research: {ov['research']} | Civic: {ov['civic']}  [{secs:.1f}s]")
    if info:
        print("  notes:", parse.compact_notes(info))
    for label, lines in (("did", R.did), ("warn", R.warns), ("watch", R.watch)):
        if lines:
            print(f"  {label}:", "; ".join(lines))


def auto(n, dry=False):
    """AUTO n: up to n turns of routine decisions and end turns; DRY: one pass that changes nothing."""
    for _ in range(n):
        core.begin(dry)
        perf.start("dry" if dry else "auto")
        t0 = time.time()
        ov, info, size = plan_and_act()
        print_pass(ov, info, time.time() - t0)
        if R.needs or dry:
            rec = perf.finish(turn=ov["turn"], stopped=bool(R.needs), **size)
            if R.needs:
                print("  NEEDS YOU:", "; ".join(R.needs))
            else:
                print("  (dry run: nothing was changed, turn not ended)")
            print("  perf:", perf.brief(rec))
            if R.needs:
                compact_state()
            return
        ended = endturn.fast_end_turn("auto", show_notes=False)
        print("  perf:", perf.brief(perf.finish(turn=ov["turn"], **size)))
        if not ended:
            compact_state()
            return
    ar, info = parse.notes(client.call("get_notifications"))
    if info:
        print("  notes:", parse.compact_notes(info))
    if ar:
        print("  next turn needs:", ", ".join(a for a in ar if "Command Units" not in a))
    compact_state()


# ---------------------------------------------------------------- printouts

def compact_state():
    """Overview, the units that need a look, visible foreign units, one line per city."""
    ov = client.call("get_game_overview").splitlines()
    print("---", " | ".join(x.strip() for x in ov[:3]))
    units, threats = parse.units(client.call("get_units"))
    rows = []
    for u in units:
        if u["type"] == "UNIT_TRADER" and u["route"]:
            continue
        flags = []
        if u["targets"]:
            flags.append("targets " + ",".join(f"{t['type'][5:]}@{t['x']},{t['y']}({t['hp']}hp)" for t in u["targets"]))
        if u["hp"] < 100:
            flags.append(f"hp{u['hp']}")
        if u["promo"]:
            flags.append("PROMO")
        if flags or u["charges"] or u["type"] in ("UNIT_SETTLER", "UNIT_TRADER") or u["type"].startswith("UNIT_GREAT_"):
            rows.append(f"  {u['name']}[{u['id']}] ({u['x']},{u['y']}) mv{u['mv']:g}"
                        + (f" ch{u['charges']}" if u["charges"] else "") + (" " + " ".join(flags) if flags else ""))
    print(f"units {len(units)}, needing a look {len(rows)}:")
    if rows:
        print("\n".join(rows))
    if threats:
        print("threats: " + "; ".join(f"{t['owner']} {t['type'][5:]}@{t['x']},{t['y']} hp{t['hp']}" for t in threats))
    for c in parse.cities(client.call("get_cities")):
        hp = f" HP{c['hp']}/{c['hpmax']}" if c["hp"] < c["hpmax"] else ""
        print(f"  {c['name']}[{c['id']}] p{c['pop']} F{c['food']:g}({c['surplus']:+g}) P{c['prod']:g} S{c['sci']:g} "
              f"H{c['housing']:g} A{c['amen']:g}{hp} | {c['building']}")


def full_state():
    """Overview line, every unit, every city (without building lists)."""
    print("---", client.call("get_game_overview").splitlines()[0])
    print(client.call("get_units"))
    print("\n".join(x for x in client.call("get_cities").splitlines() if not x.strip().startswith("Buildings")))
