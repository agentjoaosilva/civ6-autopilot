"""Parsers for the text the civ-mcp tools return. Pure functions: tests/test_offline.py feeds them
canned outputs. When a tool's output format changes the autopilot silently stops acting, so check
these regexes first."""
import re

_UNIT = re.compile(r"^  (?P<name>.+?) \((?P<type>UNIT_\w+)\) at \((?P<x>\d+),(?P<y>\d+)\) —"
                   r"(?: CS:(?P<cs>\d+))?(?: RS:(?P<rs>\d+))? moves (?P<mv>[\d.]+)/(?P<mmax>\d+)"
                   r"(?P<rest>.*?) \[id:(?P<id>\d+), idx:(?P<idx>\d+)\]\s*$")
_THREAT = re.compile(r"^    (UNIT_\w+) at \((\d+),(\d+)\) — CS:(\d+)(?: RS:\d+)? HP:(\d+)/\d+")
_THREAT_GROUP = re.compile(r"^  (.+) \(\d+ units?\):\s*$")
_TARGET = re.compile(r"^    >> CAN ATTACK: (UNIT_\w+)@(\d+),(\d+)\((\d+)hp\)")


def units(txt):
    """get_units -> (our units, visible hostile units with their owner)."""
    out, threats, cur, owner, in_threats = [], [], None, None, False
    for line in txt.splitlines():
        if line.startswith("Nearby threats"):
            in_threats = True
            continue
        if in_threats:
            g = _THREAT_GROUP.match(line)
            if g:
                owner = g.group(1)
                continue
            m = _THREAT.match(line)
            if m:
                threats.append({"type": m.group(1), "x": int(m.group(2)), "y": int(m.group(3)),
                                "cs": int(m.group(4)), "hp": int(m.group(5)), "owner": owner})
            continue
        m = _UNIT.match(line)
        if m:
            d, rest = m.groupdict(), m.group("rest")
            hp = re.search(r"\[HP: (\d+)/(\d+)\]", rest)
            ch = re.search(r"charges:(\d+)", rest)
            cur = {"name": d["name"], "type": d["type"], "x": int(d["x"]), "y": int(d["y"]),
                   "cs": int(d["cs"] or 0), "rs": int(d["rs"] or 0), "mv": float(d["mv"]),
                   "mmax": int(d["mmax"]), "id": int(d["id"]), "idx": int(d["idx"]),
                   "hp": int(hp.group(1)) if hp else 100, "charges": int(ch.group(1)) if ch else 0,
                   "route": "[ON ROUTE" in rest, "promo": "NEEDS PROMOTION" in rest, "targets": []}
            out.append(cur)
            continue
        t = _TARGET.match(line)
        if t and cur:
            cur["targets"].append({"type": t.group(1), "x": int(t.group(2)), "y": int(t.group(3)),
                                   "hp": int(t.group(4))})
    return out, threats


def upgrades(units_txt):
    """'CAN UPGRADE' lines of get_units -> [(unit type, gold cost, unit id)]."""
    return [(m.group(1), int(m.group(2)), int(m.group(3)))
            for m in re.finditer(r"CAN UPGRADE to (\w+) \((\d+)g\)\*\* \[id:(\d+)", units_txt)]


def _names(listing):
    """'CAMPUS, LIBRARY (repair via ...)' -> ['CAMPUS', 'LIBRARY']."""
    return [p.strip() for p in listing.split("(", 1)[0].split(",") if p.strip()]


def cities(txt):
    """get_cities -> one dict per city (yields, HP, garrison, districts, buildings, growth, loyalty
    as (loyalty, per turn, turns to flip or None) when the city line shows it, pillaged districts and
    buildings, pillaged tiles)."""
    out, cur = [], None
    for line in txt.splitlines():
        m = re.match(r"^  (.+?) \(pop (\d+)\) at \((\d+),(\d+)\) — (.*)\[id:(\d+)\]\s*$", line)
        if m:
            body = m.group(5)

            def num(pat, default=0.0):
                mm = re.search(pat, body)
                return float(mm.group(1)) if mm else default
            b = re.search(r"\| Building: (.*?) \|", body)
            hp = re.search(r"HP:(\d+)/(\d+)", body) or re.search(r"Garrison (\d+)/(\d+)", body)
            gar = re.search(r"Gar:(\S+)", body)
            lo = re.search(r"Loyalty: ([\d.]+)/[\d.]+ \(([+-]?[\d.]+)/turn(?:, flips in (\d+) turns)?\)", body)
            cur = {"name": m.group(1), "pop": int(m.group(2)), "x": int(m.group(3)), "y": int(m.group(4)),
                   "id": int(m.group(6)), "food": num(r"Food (-?[\d.]+)"), "prod": num(r"Prod (-?[\d.]+)"),
                   "sci": num(r"Sci (-?[\d.]+)"), "housing": num(r"Housing (-?[\d.]+)"),
                   "amen": num(r"Amenities (-?[\d.]+)"), "surplus": num(r"([+-][\d.]+)(?: food)?/t"),
                   "growing": "Growth: STAGNANT" not in body,
                   "building": b.group(1).strip() if b else "?",
                   "hp": int(hp.group(1)) if hp else 0, "hpmax": int(hp.group(2)) if hp else 0,
                   "garrison": gar.group(1) if gar else "?", "districts": {}, "buildings": set(),
                   "loyalty": (float(lo.group(1)), float(lo.group(2)), int(lo.group(3)) if lo.group(3) else None)
                   if lo else None, "pillaged": [], "pillaged_tiles": []}
            out.append(cur)
            continue
        s = line.strip()
        if cur and s.startswith("Districts:"):
            for n, x, y in re.findall(r"(\w+)\((\d+),(\d+)\)", s):
                cur["districts"][n] = (int(x), int(y))
        elif cur and s.startswith("Buildings:"):
            cur["buildings"] = {p.strip() for p in s.split(":", 1)[1].split(",") if p.strip()}
        elif cur and s.startswith("!! PILLAGED:"):
            cur["pillaged"] = _names(s.split(":", 1)[1])
        elif cur and s.startswith("!! PILLAGED TILES:"):
            cur["pillaged_tiles"] = _names(s.split(":", 1)[1])
    return out


def city_targets(txt):
    """'>> CAN ATTACK' lines of get_cities -> {city id: ((x, y), [(hp, x, y, unit type)])}."""
    out, cid = {}, None
    for line in txt.splitlines():
        m = re.search(r" at \((\d+),(\d+)\).*\[id:(\d+)\]", line)
        if m:
            cid = int(m.group(3))
            out[cid] = ((int(m.group(1)), int(m.group(2))), [])
        a = re.search(r">> CAN ATTACK: (.+)", line)
        if a and cid is not None:
            for t, x, y, h in re.findall(r"(\w+)@(\d+),(\d+)\((\d+)hp\)", a.group(1)):
                out[cid][1].append((int(h), int(x), int(y), t))
    return out


def prod(txt):
    """get_city_production -> {item: {kind, cost, turns, buy}}; pillaged items as 'REPAIR:<item>'."""
    opts, kind = {}, None
    for line in txt.splitlines():
        s = line.strip()
        if s in ("Units:", "Buildings:", "Districts:", "Projects:"):
            kind = s[:-1]
            continue
        r = re.match(r"(\w+) \[REPAIR\](?: at \((\d+),(\d+)\))? \(cost (\d+), (\d+) turns", s)
        if r:
            opts["REPAIR:" + r.group(1)] = {"kind": "Repairs", "cost": int(r.group(4)), "turns": int(r.group(5)),
                                            "buy": None, "x": int(r.group(2)) if r.group(2) else None,
                                            "y": int(r.group(3)) if r.group(3) else None}
            continue
        m = re.match(r"(\w+) \(cost (\d+), (\d+) turns(?:, buy: (\d+)g)?", s)
        if m and kind:
            opts[m.group(1)] = {"kind": kind, "cost": int(m.group(2)), "turns": int(m.group(3)),
                                "buy": int(m.group(4)) if m.group(4) else None}
    return opts


def overview(txt):
    d = {"raw": txt}
    m = re.search(r"Turn (\d+)", txt)
    d["turn"] = int(m.group(1)) if m else None
    m = re.search(r"Gold: (-?\d+) \(([+-]?\d+)/turn\)", txt)
    d["gold"], d["gpt"] = (int(m.group(1)), int(m.group(2))) if m else (0, 0)
    for k, pat in (("sci", r"Science: ([\d.]+)"), ("cul", r"Culture: ([\d.]+)"),
                   ("faith", r"Faith: (\d+)"), ("favor", r"Favor: (\d+)")):
        m = re.search(pat, txt)
        d[k] = float(m.group(1)) if m else 0.0
    m = re.search(r"Research: (.*?) \| Civic: (.*)", txt)
    d["research"], d["civic"] = (m.group(1).strip(), m.group(2).strip()) if m else ("?", "?")
    # "Era: Future Era | Score: 114 (Dark: 129, Golden: 140)": era score against the Dark and Golden lines
    m = re.search(r"Era: (.+?) \| Score: (\d+) \(Dark: (\d+), Golden: (\d+)\)", txt)
    d["era_name"] = m.group(1) if m else "?"
    d["era_score"] = (int(m.group(2)), int(m.group(3)), int(m.group(4))) if m else None
    return d


def notes(txt):
    """get_notifications -> (action required, other notifications)."""
    ar, info, sec = [], [], None
    for line in txt.splitlines():
        if line.startswith("== Action Required"):
            sec = ar
            continue
        if line.startswith("== Notifications"):
            sec = info
            continue
        m = re.match(r"^  [*-] (.*?)(?:  -> .*)?$", line)
        if m and sec is not None:
            sec.append(m.group(1).strip())
    return ar, info


def compact_notes(info):
    counts = {}
    for n in info:
        if "Command Units" not in n:
            counts[n] = counts.get(n, 0) + 1
    return ", ".join(f"{n}x{c}" if c > 1 else n for n, c in counts.items())


def available(txt, kind):
    """Available techs ('TECH') or civics ('CIVIC') of get_tech_civics -> {type: turns}."""
    avail, section = {}, None
    for line in txt.splitlines():
        if line.startswith("Available techs"):
            section = "TECH"
        elif line.startswith("Available civics"):
            section = "CIVIC"
        elif line.startswith("Locked"):
            section = None
        elif section == kind:
            m = re.search(r"\((%s_\w+)\) \[\w+\] — (\d+)%%, (\d+) turns" % kind, line)
            if m:
                avail[m.group(1)] = int(m.group(3))
    return avail


def policies(txt):
    """get_policies -> (government type or None, [(slot, kind, card or None)], {kind: [unused cards]})."""
    gov = re.search(r"Government: .*?\((GOVERNMENT_\w+)\)", txt)
    slots = []
    for i, kind, val in re.findall(r"Slot (\d+) \((\w+)\): (.*)", txt):
        card = re.search(r"\((POLICY_\w+)\)", val)
        slots.append((int(i), kind, card.group(1) if card else None))
    used = {c for _, _, c in slots if c}
    avail, cat = {}, None
    for line in txt.split("Available policies:", 1)[-1].splitlines():
        m = re.match(r"^  (\w+):\s*$", line)
        if m:
            cat = m.group(1)
            continue
        m = re.search(r"\((POLICY_\w+)\)", line)
        if m and cat and m.group(1) not in used:
            avail.setdefault(cat, []).append(m.group(1))
    return (gov.group(1) if gov else None), slots, avail


def great_people(txt):
    """get_great_people -> [{cls, name, recruit, gold, faith, id}] (costs to patronize)."""
    out, cur = [], None
    for line in txt.splitlines():
        m = re.match(r"^  (.+?): (.+?) \(.+?\) — .+ — your points: \d+/\d+( \[CAN RECRUIT\])?", line)
        if m:
            cur = {"cls": m.group(1), "name": m.group(2), "recruit": bool(m.group(3)),
                   "gold": None, "faith": None, "id": None}
            out.append(cur)
        elif cur and line.strip().startswith("Patronize:"):
            g, f = re.search(r"(\d+)g\b", line), re.search(r"(\d+)f\b", line)
            cur["gold"] = int(g.group(1)) if g else None
            cur["faith"] = int(f.group(1)) if f else None
        elif cur:
            i = re.search(r"\(individual_id: (\d+)\)", line)
            if i:
                cur["id"] = int(i.group(1))
    return out


def governors(txt):
    """get_governors -> (points, {type: {"city": name or None, "promos": [...]}}, [appointable types])."""
    m = re.search(r"Governor Points: (\d+) available", txt)
    points, appointed, free, cur, section = int(m.group(1)) if m else 0, {}, [], None, None
    for line in txt.splitlines():
        if line.startswith("Appointed"):
            section = "app"
        elif line.startswith("Available to appoint"):
            section = "free"
        a = re.match(r"^  .+? \((GOVERNOR_\w+)\) — (.+)$", line)
        if section == "app" and a:
            city = None if a.group(2).startswith("Unassigned") else re.sub(r" \(.*\)$", "", a.group(2)).strip()
            cur = appointed[a.group(1)] = {"city": city, "promos": []}
            continue
        p = re.match(r"^      .+? \((GOVERNOR_PROMOTION_\w+)\):", line)
        if section == "app" and p and cur is not None:
            cur["promos"].append(p.group(1))
        f = re.match(r"^  .+? — .+ \((GOVERNOR_\w+)\)\s*$", line)
        if section == "free" and f:
            free.append(f.group(1))
    return points, appointed, free


def city_states(txt):
    """get_city_states -> (envoy tokens, [(name, type, envoys, can send, player id, suzerain or "")])."""
    m = re.search(r"Envoy tokens available: (\d+)", txt)
    out = []
    for line in txt.splitlines():
        mm = re.match(r"^  (.+?) \((\w+)\) — (\d+) envoys(?: \(Suzerain: (.+?)\))?( \[can send\])? \[player (\d+)\]", line)
        if mm:
            out.append((mm.group(1), mm.group(2), int(mm.group(3)), bool(mm.group(5)), int(mm.group(6)),
                        mm.group(4) or ""))
    return (int(m.group(1)) if m else 0), out


def trade_routes(txt):
    """get_trade_routes -> (active routes, capacity, ids of idle traders)."""
    m = re.search(r"Trade Routes: (\d+)/(\d+) active", txt)
    idle = [int(x) for x in re.findall(r"Trader \(id:(\d+)\) at \(\d+,\d+\) — needs trade_route", txt)]
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0), idle


def trade_destinations(txt):
    """get_trade_destinations -> [(domestic?, city name, x, y, yields text)]."""
    out, section = [], None
    for line in txt.splitlines():
        if line.startswith("Domestic"):
            section = "dom"
        elif line.startswith("International"):
            section = "intl"
        else:
            m = re.match(r"^  (.+?) at \((\d+),(\d+)\)(.*)$", line)
            if m and section:
                out.append((section == "dom", m.group(1), int(m.group(2)), int(m.group(3)), m.group(4)))
    return out


_TASK = re.compile(r"^  \((\d+),(\d+)\): (?:(\w+)[+*]? — )?(build|repair) (\w+) \[city: ([^\]]+)\]"
                   r"(?: — nearest builder id:(\d+), (\d+) tiles?)?")


def builder_tasks(txt, held=()):
    """get_builder_tasks -> (tasks, {idle builder id with charges: (x, y)}), skipping `held` builders."""
    tasks, idle, pri, in_idle = [], {}, None, False
    for line in txt.splitlines():
        s = line.strip()
        if s in ("URGENT:", "HIGH:", "NORMAL:"):
            pri = s[:-1]
            continue
        if s.startswith("IDLE BUILDERS"):
            in_idle = True
            continue
        if line and not line.startswith(" "):
            in_idle = False
        m = _TASK.match(line)
        if m:
            if m.group(5) != "UNKNOWN":  # antiquity sites etc. are for archaeologists
                tasks.append({"x": int(m.group(1)), "y": int(m.group(2)), "res": m.group(3), "verb": m.group(4),
                              "imp": m.group(5), "city": m.group(6), "pri": pri,
                              "near": int(m.group(7)) if m.group(7) else None,
                              "dist": int(m.group(8)) if m.group(8) else None})
            continue
        b = re.match(r"^  id:(\d+) at \((\d+),(\d+)\) — (\d+) charges", line)
        if b and in_idle and int(b.group(4)) > 0 and int(b.group(1)) not in held:
            idle[int(b.group(1))] = (int(b.group(2)), int(b.group(3)))
    return tasks, idle


def settle_sites(txt):
    """get_settle_advisor / get_global_settle_advisor -> [((x, y), score, rest of the line)]."""
    return [((int(x), int(y)), int(s), rest)
            for x, y, s, rest in re.findall(r"#\d+ \((\d+),(\d+)\): Score (\d+)([^\n]*)", txt)]


def victory(txt):
    """get_victory_progress -> each civ's standing on every track; "me" is our civ's name."""
    v = {"me": None, "techs": {}, "space": {}, "space_goal": 0, "ports": {}, "dvp": {}, "dvp_goal": 20, "military": {},
         "capital": {}, "religion": {}, "score": {}}
    sec = None
    for line in txt.splitlines():
        head = re.match(r"^([A-Z][A-Z ]+?)(?: VICTORY)?(?: \(|$)", line)
        if head and not line.startswith(" "):
            sec = head.group(1).strip()
            g = re.search(r"\((\d+) VP from World Congress", line)
            if g:
                v["dvp_goal"] = int(g.group(1))
            continue
        me = line.rstrip().endswith("<--")
        line = line.rstrip().removesuffix("<--").rstrip()
        civ = None
        if sec == "SCIENCE":
            # the goal comes from the rows: it depends on game settings (25 in some games, 50 in others)
            m = re.match(r"^  (.+?): (\d+)/(\d+) VP \| (\d+) techs \| (\d+) spaceport", line)
            if m:
                civ = m.group(1)
                v["space"][civ], v["techs"][civ], v["ports"][civ] = int(m.group(2)), int(m.group(4)), int(m.group(5))
                v["space_goal"] = max(v["space_goal"], int(m.group(3)))
        elif sec == "DOMINATION":
            m = re.match(r"^  (.+?): (.+?) \| military (\d+)", line)
            if m:
                civ = m.group(1)
                v["capital"][civ], v["military"][civ] = m.group(2), int(m.group(3))
        elif sec == "RELIGION":
            m = re.match(r"^  (.+?): majority=(.+?)(?: \(FOUNDED: (.+?)\))? \| (\d+) cities converted", line)
            if m:
                civ = m.group(1)
                v["religion"][civ] = (m.group(2), m.group(3), int(m.group(4)))
        elif sec == "DIPLOMATIC":
            m = re.match(r"^  (.+?): (\d+)/(\d+) VP", line)
            if m:
                civ = m.group(1)
                v["dvp"][civ], v["dvp_goal"] = int(m.group(2)), int(m.group(3))
        elif sec == "SCORE":
            m = re.match(r"^  (.+?): (\d+)$", line)
            if m:
                civ = m.group(1)
                v["score"][civ] = int(m.group(2))
        if civ and me:
            v["me"] = civ
    return v
