"""Cities and money: production, gold and faith purchases, garrisons, upgrades, Great People,
governors, envoys and trade routes."""
import re

from . import client, core, gamedata, lua, parse, plan
from .core import R, act, hexdist, need, ok, pos, warn
from .gamedata import is_civilian, is_siege


# ---------------------------------------------------------------- context for the city phases


def _free_sites():
    """Settle sites left on the revealed map without a loyalty warning, from the global settle advisor
    (cached for 5 turns): with none left, no settler is trained or bought (settlers were queued with
    nowhere to go)."""
    turn = core.turn()
    cached = R.mem.get("free_sites")
    if cached and turn - cached[0] < 5:
        return cached[1]
    try:
        sites = parse.settle_sites(client.call("get_global_settle_advisor"))
    except Exception as e:
        warn(f"settle advisor: {e}")
        return 1
    n = sum(1 for _, _, rest in sites if "Loyalty" not in rest)
    R.mem["free_sites"] = [turn, n]
    return n


def gold_reserve(facts):
    """Gold kept back in the current era: the strategy's reserve_by_era, scaled to the game's speed."""
    return plan.RESERVE_BY_ERA[min(facts["era"], len(plan.RESERVE_BY_ERA) - 1)] * facts["speed"] // 50


def build_ctx(cities, units, threats, facts, ov, trade_free, left_tasks, n_builders, camps_near):
    """Numbers the build order and the purchases decide on."""
    def queued(prefix):
        return any(c["building"].startswith(prefix) for c in cities)
    urgent_left = [t for t in left_tasks if t["pri"] in ("URGENT", "HIGH")]
    # one unit per city (user rule 10), up to `escorts` escorts (rule 2), more while hostiles or
    # barbarian camps are near (they are hunted in groups); `t ARMY goal N` raises it for a war
    defense = (len(cities) + min(plan.ESCORTS, len(cities)) + (plan.EXTRA_WHEN_THREATENED if threats else 0)
               + (plan.EXTRA_WHEN_CAMPS_NEAR if camps_near else 0))
    melee, ranged = set(gamedata.melee()), set(gamedata.ranged())
    return {
        "trade_free": trade_free, "trader_queued": queued("UNIT_TRADER"),
        "low_gold": ov["gpt"] < plan.LOW_GOLD_INCOME,
        "builder_need": (n_builders < len(cities) // 2 + 1 and len(left_tasks) > 0) or bool(urgent_left)
                        or (len(left_tasks) > 6 and n_builders < max(2, len(cities) // 2)),
        "builder_queued": queued("UNIT_BUILDER"),
        "n_cities": len(cities),
        "free_sites": _free_sites() if len(cities) < plan.TARGET_CITIES else 0,
        "settlers": sum(u["type"] == "UNIT_SETTLER" for u in units) + sum(
            c["building"].startswith("UNIT_SETTLER") for c in cities),
        "n_mil": sum(u["cs"] > 0 and not is_civilian(u["type"]) for u in units),
        "n_melee": sum(u["type"] in melee for u in units),
        "n_ranged": sum(u["type"] in ranged for u in units),
        "mil_need": max(defense, int(R.mem.get("army_goal", 0))),
        "threat_pos": [pos(t) for t in threats],
        "foreign_cities": core.foreign_cities(),
        "mil_queued": queued(gamedata.military()),
        "scout": any(u["type"] == "UNIT_SCOUT" for u in units) or queued("UNIT_SCOUT"),
        "capital": next((c["id"] for c in cities if "PALACE" in c["buildings"]), None),
        "top_prod": {c["id"] for c in sorted(cities, key=lambda c: -c["prod"])[:plan.TOP_PRODUCTION_CITIES]},
        "behind": R.mem.get("tech_gap", 0) >= plan.BEHIND_IN_TECHS,
        "reserve": gold_reserve(facts),
        "min_buy": plan.MIN_BUY * facts["speed"] // 50,
        "chapel": facts["chapel"],
        "settler_bought": False,
    }


def defender_order(ctx):
    """Unit types to train or buy as defenders, best first: ranged until there is one per city (rule 10:
    ranged units hold the city centers) and at least half as many as melee, then melee."""
    if 2 * ctx["n_ranged"] < ctx["n_melee"] or ctx["n_ranged"] < ctx.get("n_cities", 0):
        return gamedata.ranged() + gamedata.melee()
    return gamedata.melee() + gamedata.ranged()


# ---------------------------------------------------------------- production

def _threatened(c, ctx):
    return any(hexdist(pos(c), t) <= plan.WALLS_THREAT_RADIUS for t in ctx["threat_pos"])


# The conditions a build step of the strategy may name (plan.BUILD_CONDITIONS).
CONDITIONS = {
    "always": lambda c, ctx: True,
    "low_gold": lambda c, ctx: ctx.get("low_gold", False),
    "threatened": _threatened,
    "short_of_army": lambda c, ctx: ctx["n_mil"] < ctx["mil_need"] and not ctx["mil_queued"],
    "no_scout": lambda c, ctx: not ctx["scout"],
    "below_city_target": lambda c, ctx: (ctx["n_cities"] + ctx["settlers"] < plan.TARGET_CITIES
                                         and ctx["free_sites"] > ctx["settlers"]
                                         and c["pop"] >= plan.MIN_POP_FOR_SETTLER
                                         and ctx["settlers"] < plan.MAX_SETTLERS),
    "needs_builder": lambda c, ctx: ctx["builder_need"] and not ctx["builder_queued"],
    "free_trade_route": lambda c, ctx: (ctx["trade_free"] > 0 and not ctx["trader_queued"]
                                        and c["pop"] >= plan.MIN_POP_FOR_SETTLER),
    "capital": lambda c, ctx: c["id"] == ctx["capital"],
    "unhappy": lambda c, ctx: c["amen"] < 0,
    "housing_tight": lambda c, ctx: c["housing"] - c["pop"] <= 1,
    "behind": lambda c, ctx: ctx["behind"],
    "top_production": lambda c, ctx: c["id"] in ctx["top_prod"],
    "frontier": lambda c, ctx: core.nearest_dist(pos(c), ctx.get("foreign_cities", [])) <= plan.FRONTIER_RADIUS,
}


def production_candidates(c, opts, ctx):
    """The strategy's build order (plan.BUILD) for city c: from each step whose condition holds, the
    items the city can build, in order. DEFENDERS is the best defender for the army's mix; an item
    ending in * is every option with that prefix (REPAIR:*, PROJECT_ENHANCE_DISTRICT*)."""
    names = set(opts)
    for step in plan.BUILD:
        when = step.get("when", "always")
        if not any(CONDITIONS[w](c, ctx) for w in ([when] if isinstance(when, str) else when)):
            continue
        for item in step["items"]:
            if item == "DEFENDERS":
                yield from (n for n in defender_order(ctx) if n in names)
            elif item.endswith("*"):
                yield from sorted(n for n in names if n.startswith(item[:-1]))
            elif item in names:
                if item == "UNIT_SCOUT":
                    ctx["scout"] = True  # one city trains it
                yield item


def district_tile(city_id, district):
    """Best-adjacency tile from the district advisor (budget 20 calls per turn). Cached in memory:
    a tile for 3 turns, 'no valid tile' for 10."""
    cache = R.mem.setdefault("dist_cache", {})
    key, turn = f"{city_id},{district}", core.turn()
    hit = cache.get(key)
    if hit and turn - hit[0] < (3 if hit[1] is not None else 10):
        return (hit[1], hit[2]) if hit[1] is not None else None
    txt = client.call("get_district_advisor", {"city_id": city_id, "district_type": district})
    if "BUDGET_EXCEEDED" in txt:
        return None  # not cached: ask again next turn
    m = re.search(r"#1 \((\d+),(\d+)\)", txt)
    cache[key] = [turn, int(m.group(1)), int(m.group(2))] if m else [turn, None, None]
    return (int(m.group(1)), int(m.group(2))) if m else None


def set_production(c, opts, ctx):
    for n in production_candidates(c, opts, ctx):
        if n.startswith("REPAIR:"):
            name = n[7:]
            args = {"city_id": c["id"], "item_type": name.split("_")[0], "item_name": name}
            if opts[n].get("x") is not None:
                args.update(target_x=opts[n]["x"], target_y=opts[n]["y"])
            if ok(act("set_city_production", args, f"{c['name']}: repair {name.split('_', 1)[1]}")):
                return True
            continue
        kind = n.split("_")[0]
        args = {"city_id": c["id"], "item_type": kind, "item_name": n}
        where = ""
        if kind == "DISTRICT":
            tile = district_tile(c["id"], n)
            if not tile:
                continue
            args.update(target_x=tile[0], target_y=tile[1])
            where = f"{tile}"
        if ok(act("set_city_production", args, f"{c['name']}: {n.split('_', 1)[1]}{where}")):
            if n == "UNIT_TRADER":
                ctx["trader_queued"] = True
            elif n == "UNIT_BUILDER":
                ctx["builder_queued"] = True
            elif n == "UNIT_SETTLER":
                ctx["settlers"] += 1
            if n in gamedata.military():
                ctx["mil_queued"] = True
            return True
    return False


# ---------------------------------------------------------------- spending

def do_city_economy(cities, ctx):
    """Buy buildings (best worth per gold first, one per city), set production in idle cities, then
    buy a builder, a trader and a settler when needed. A city's options and prices are read only
    when there is gold to spend or the city needs production (one call per city)."""
    gold, reserve = core.overview()["gold"], ctx["reserve"]
    cands = []
    for c in cities if gold - reserve >= ctx["min_buy"] else ():
        opts, cur = core.production(c["id"]), c["building"].split(" ")[0]
        values = dict(plan.BUY_VALUE)
        if _threatened(c, ctx):
            values["BUILDING_WALLS"] = plan.WALLS_BUY_VALUE
        for b, val in values.items():
            o = opts.get(b)
            if not o or not o["buy"]:
                continue
            if cur == b and o["turns"] < 0.8 * o["cost"] / max(c["prod"], 1):
                continue  # well under way: let it finish
            cands.append((o["buy"] / val, c, b, o["buy"]))
    bought = set()
    for _, c, b, price in sorted(cands, key=lambda x: x[0]):
        if c["id"] in bought or gold - price < reserve:
            continue
        if ok(act("purchase_item", {"city_id": c["id"], "item_type": "BUILDING", "item_name": b},
                  f"buy {b[9:]} @{c['name']} {price}g")):
            gold -= price
            bought.add(c["id"])
            if R.dry:  # the list isn't read again: don't queue what was just bought
                core.production(c["id"]).pop(b, None)
            if c["building"].split(" ")[0] == b:
                c["building"] = "nothing"
    for c in cities:
        if c["building"] == "nothing" and not set_production(c, core.production(c["id"]), ctx):
            need(f"production for {c['name']}")
    # a bought settler waits for its escort (user rule 2)
    for want, flag, cond in (("UNIT_BUILDER", "builder_queued", ctx["builder_need"]),
                             ("UNIT_TRADER", "trader_queued", ctx["trade_free"] > 0),
                             ("UNIT_SETTLER", "settler_bought",
                              ctx["settlers"] == 0 and ctx["n_cities"] < plan.TARGET_CITIES
                              and ctx["free_sites"] > 0)):
        if not cond or ctx[flag] or gold - reserve < ctx["min_buy"]:
            continue
        for c in sorted(cities, key=lambda c: -c["pop"]):
            o = core.production(c["id"]).get(want)
            if not o or not o["buy"] or gold - o["buy"] < reserve:
                continue
            out = act("purchase_item", {"city_id": c["id"], "item_type": "UNIT", "item_name": want},
                      f"buy {want[5:]} @{c['name']} {o['buy']}g")
            if ok(out):
                gold -= o["buy"]
                ctx[flag] = True
                break
            if "STACKING" not in out:
                break  # a unit on the city tile blocks the purchase there: try the next city


def do_garrisons():
    """User rule 10: every city center holds a combat unit. Buy one (ranged first) where none is there."""
    on = {pos(u) for u in core.units() if not is_civilian(u["type"]) and u["cs"] > 0
          and not is_siege(u["type"])}
    for c in core.cities():
        if (c["garrison"] not in ("none", "?") and not is_siege(c["garrison"])) or pos(c) in on:
            continue
        opts = core.production(c["id"])
        for n in gamedata.garrison():
            if n not in opts:
                continue
            out = act("purchase_item", {"city_id": c["id"], "item_type": "UNIT", "item_name": n},
                      f"garrison {c['name']}: buy {n[5:]}")
            if ok(out) or "STACKING" in out or "gold" in out.lower():
                break
        else:
            warn(f"{c['name']} has no garrison")
    swap_melee_garrison()


def swap_melee_garrison():
    """Rule 10: ranged inside the walls, melee beside them. One city a turn whose center holds only a melee
    unit, with no free ranged unit to walk in: the melee unit steps beside the city and gold above the
    reserve buys the best ranged unit there. A frontier city held by two Spearmen had no archer for many
    turns, since a purchase was only made for an empty center."""
    ranged = set(gamedata.ranged())
    units = core.units()
    taken = {pos(u) for u in units}
    gold, reserve = core.overview()["gold"], gold_reserve(core.facts())
    campaign = set(R.mem.get("army", []))
    for c in core.cities():
        here = [u for u in units if pos(u) == pos(c) and u["cs"] > 0 and not is_civilian(u["type"])]
        # a campaign's melee unit in a city it just took is the army's, not a garrison to swap out
        if not here or any(u["type"] in ranged or u["id"] in campaign for u in here):
            continue
        opts = core.production(c["id"])
        buy = next(((n, opts[n]["buy"]) for n in gamedata.ranged() if n in opts and opts[n]["buy"]), None)
        if not buy or gold - buy[1] < reserve:
            continue
        free = [t for t in core.neighbors(pos(c)) if t not in taken]
        if not free:
            continue
        mel = here[0]
        for t in free:  # water or mountains refuse the move: try the next tile
            out = act("unit_action", {"unit_id": mel["id"], "action": "move", "target_x": t[0], "target_y": t[1]},
                      f"{mel['name']} {mel['id']} steps out of {c['name']} for a ranged garrison")
            if R.dry or core.now_at(out) == t:
                break
        else:
            continue
        act("purchase_item", {"city_id": c["id"], "item_type": "UNIT", "item_name": buy[0]},
            f"garrison {c['name']}: buy {buy[0][5:]} (ranged inside, melee beside)")
        return


def do_upgrades(reserve):
    """Gold above the reserve goes to unit upgrades (cheaper than new units, no extra upkeep)."""
    gold = core.overview()["gold"]
    for to, cost, uid in parse.upgrades(core.units_text()):
        if gold - cost < reserve:
            continue
        if "UPGRADED" in str(act("upgrade_unit", {"unit_id": uid}, f"upgrade {uid} -> {to[5:]} {cost}g")):
            gold -= cost


def do_patronage(ctx, cities):
    """Faith, then gold above GP_GOLD_RESERVES times the reserve, buys Great People of the strategy's
    classes (game 1 ended with ~5,800 faith unspent, game 2 with ~4,000 faith and ~2,500 gold). With the
    Grand Master's Chapel, faith first buys a land unit while the army is short."""
    ov = core.overview()
    faith = int(ov["faith"])
    if (ctx["chapel"] and ctx["n_mil"] < ctx["mil_need"] and not ctx["mil_queued"]
            and faith >= plan.GP_FAITH_MIN):
        # cities without a garrison first: a unit can't be bought onto a tile holding one of its kind
        for c in sorted(cities, key=lambda c: c["garrison"] not in ("?", "none")):
            opts = core.production(c["id"])
            n = next((u for u in defender_order(ctx) if u in opts), None)
            if not n:
                continue
            out = act("purchase_item", {"city_id": c["id"], "item_type": "UNIT", "item_name": n,
                                        "yield_type": "YIELD_FAITH"}, f"buy {n[5:]} @{c['name']} with faith",
                      quiet=True)
            if ok(out):
                return  # one per turn; the balance changed
            if "STACKING" not in out:
                break
    spare_gold = ov["gold"] - plan.GP_GOLD_RESERVES * ctx["reserve"]
    if faith < plan.GP_FAITH_MIN and spare_gold < plan.GP_GOLD_MIN:
        return
    gps = [g for g in parse.great_people(client.call("get_great_people"))
           if g["cls"] in plan.GP_CLASSES and g["id"] is not None and not g["recruit"]]

    def rank(g, cost):
        return plan.GP_CLASSES.index(g["cls"]), g[cost]
    for cost, have, yield_type, unit in (("faith", faith, "YIELD_FAITH", "f"), ("gold", spare_gold, "YIELD_GOLD", "g")):
        cands = [g for g in gps if g[cost] and g[cost] <= have]
        if cands:
            g = min(cands, key=lambda g: rank(g, cost))
            act("patronize_great_person", {"individual_id": g["id"], "yield_type": yield_type},
                f"patronize {g['name']} ({g['cls']}) {g[cost]}{unit}")
            return


# ---------------------------------------------------------------- governors, envoys, trade

def _post(rule, open_, capital, threats):
    """The city an idle governor goes to under a placement rule of the strategy (plan.GOV_PLACEMENT)."""
    if rule.startswith("largest:"):
        district = rule.split(":", 1)[1]
        return max([c for c in open_ if district in c["districts"]] or open_, key=lambda c: c["pop"])
    if rule == "front" and threats:
        return min(open_, key=lambda c: min(hexdist(pos(c), pos(t)) for t in threats))
    if rule == "front":
        return max(open_, key=lambda c: hexdist(pos(c), pos(capital)))
    if rule == "capital" and capital in open_:
        return capital
    return max(open_, key=lambda c: c["prod"])


def do_governors(cities, threats):
    """Spend governor titles in the strategy's order and post idle governors by its placement rules
    (Merchant Republic: +10% gold in each city with an established governor). A governor placed by
    "ask" stops the autopilot: a city-state may want them."""
    if not cities:
        return
    points, appointed, free = parse.governors(client.call("get_governors"))
    for _ in range(points):
        steps = []
        for item in plan.GOV_PLAN:
            if item in free:
                steps.append(("appoint", item, None))
            steps += [("promote", g, item) for g, v in appointed.items() if item in v["promos"]]
        steps += [("promote", g, p) for g in plan.GOV_ORDER if g in appointed for p in appointed[g]["promos"]]
        # get_governors lists promotions whose prerequisite is missing too: those fail, so try the
        # next step quietly instead of retrying the same one every turn
        done = False
        for kind, g, p in steps[:8]:
            if kind == "appoint":
                out = act("appoint_governor", {"governor_type": g}, f"appoint {g[13:]}")
            else:
                out = act("promote_governor", {"governor_type": g, "promotion_type": p},
                          f"promote {g[13:]}: {p[19:]}", quiet=True)
            if ok(out):
                done = True
                break
        if R.dry or not done:
            break
        points, appointed, free = parse.governors(client.call("get_governors"))
    capital = next((c for c in cities if "PALACE" in c["buildings"]), cities[0])
    taken = {v["city"] for v in appointed.values() if v["city"]}
    for g in plan.GOV_ORDER:
        if g not in appointed or appointed[g]["city"]:
            continue
        rule = plan.GOV_PLACEMENT.get(g, "productive")
        if rule == "ask":
            label = g[len("GOVERNOR_THE_"):].replace("_", " ").title()
            need(f"governor {label} is unassigned: post it by hand (a city-state counts the Ambassador "
                 "as 2 envoys)")
            continue
        open_ = [c for c in cities if c["name"] not in taken]
        if not open_:
            break
        city = _post(rule, open_, capital, threats)
        if ok(act("assign_governor", {"governor_type": g, "city_id": city["id"]}, f"{g[13:]} -> {city['name']}")):
            taken.add(city["name"])


def envoy_target(states, rivals):
    """The city-state for the next envoy, or None to hold the tokens (user rule).
    First a city-state where a rival civ has as many envoys as we do or more, closest first: a tie
    leaves no suzerain, and a rival a step ahead takes it. Then the one closest to its next envoy bonus,
    trade and military types first, skipping any where we have 6+ envoys and are suzerain. With none
    left, envoys wait for strategic spending."""
    contested, cands = [], []
    for name, kind, n, can_send, pid, _ in states:
        if not can_send:
            continue
        r, ours = rivals.get(pid, (0, False))
        if r and r >= n and r - n < 6:
            contested.append((r - n, plan.CS_TYPE_PRI.get(kind, 6), name, pid))
            continue
        if n >= 6 and ours:
            continue
        need_n = 1 - n if n < 1 else 3 - n if n < 3 else 6 - n if n < 6 else 9
        cands.append((need_n, plan.CS_TYPE_PRI.get(kind, 6), name, pid))
    pick = sorted(contested) or sorted(cands)
    return (pick[0][2], pick[0][3]) if pick else None


def do_envoys(ar):
    """Envoys by envoy_target; tokens are held when every city-state is secure."""
    if not any("nvoy" in a for a in ar):
        return
    tokens, states = parse.city_states(client.call("get_city_states"))
    for _ in range(tokens):
        out = client.lua(lua.CS_RIVALS, "city-state rivals", locked=True)
        rivals = {int(a): (int(b), c == "1") for a, b, c in re.findall(r"CSR\|(\d+)\|(\d+)\|(\d)", out)}
        t = envoy_target(states, rivals)
        if not t:
            warn(f"envoys: {tokens} held, every city-state secure")
            break
        act("send_envoy", {"player_id": t[1]}, f"envoy -> {t[0]}")
        if R.dry:
            break
        _, states = parse.city_states(client.call("get_city_states"))


def _yield_score(text):
    return sum(plan.TRADE_W[k] * float(n) for k, n in re.findall(r"(Food|Prod|Gold|Sci|Cul|Faith):(-?[\d.]+)", text))


def route_exposed(start, dest, dangers):
    """A route whose straight line passes within plan.DANGER tiles of a barbarian or enemy unit or camp
    gets plundered: one was lost a few tiles out of the capital, its first turn on the road."""
    return any(core.nearest_dist(t, dangers) <= plan.DANGER for t in core.hexline(start, dest))


def do_traders(threats=()):
    """Start routes for idle traders, weighted toward gold, avoiding routes past hostiles or camps.
    Returns (free route slots, idle traders left)."""
    (active, cap), idle = parse.trade_routes(client.call("get_trade_routes"))
    stuck = 0
    dangers = [core.pos(t) for t in threats] + list(core.camps()) if idle else []
    where = {u["id"]: core.pos(u) for u in core.units()} if idle else {}
    for uid in idle:
        best = None
        for domestic, name, x, y, rest in parse.trade_destinations(
                client.call("get_trade_destinations", {"unit_id": uid})):
            if uid in where and dangers and route_exposed(where[uid], (x, y), dangers):
                continue
            origin, _, dest = rest.partition("-> dest:")
            score = (_yield_score(origin) + (_yield_score(dest) if domestic else 0)
                     + (plan.TRADE_QUEST_BONUS if "[QUEST]" in rest else 0))
            if best is None or score > best[0]:
                best = (score, name, x, y)
        if not best:
            stuck += 1
            warn(f"trader {uid}: no safe destination")
            continue
        out = act("unit_action", {"unit_id": uid, "action": "trade_route", "target_x": best[2], "target_y": best[3]},
                  f"trader {uid} -> {best[1]}")
        if ok(out):
            active += 1
        else:
            stuck += 1
    return max(0, cap - active - stuck), stuck
