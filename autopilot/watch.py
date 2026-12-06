"""Victory watch: every WATCH_EVERY turns, how close each rival is to winning and how far behind in
science we are, and whether any civ is still unmet (it is invisible to get_victory_progress). Game 2
was lost to a Diplomatic victory the autopilot never looked at, won by a civ met only near the end.

A rival past an alert line stops the autopilot once (NEEDS YOU); it stops again only when that rival
gets clearly closer (STEP), otherwise the alert is repeated as a warning. The tech gap it measures
also drives the build order: 3+ techs behind the leader, every city builds science.
"""
from . import client, core, parse, plan
from .core import R, need, warn


def _same_religion(a, b):
    return a != "none" and b and (a in b or b in a)  # "Orthodoxy" is the majority of "Eastern Orthodoxy"


def standing(v, turn, max_turns, unmet=0):
    """Alerts from parsed victory progress: [(kind, civ, value, message)]; value grows as it gets worse."""
    me, alerts = v["me"], []
    if unmet:
        alerts.append(("unmet", "", unmet, f"{unmet} living civ(s) not met yet: explore (ships once Cartography "
                                           "allows the ocean); a civ we haven't met is missing from this watch"))
    if me in v["techs"]:
        lead = max(v["techs"], key=v["techs"].get)
        gap = v["techs"][lead] - v["techs"][me]
        if gap >= plan.TECH_ALERT:
            alerts.append(("tech", lead, gap, f"{lead} is {gap} techs ahead"))
    of = f"/{v['space_goal']}" if v.get("space_goal") else ""  # the game's goal, which can be 25 or 50
    for civ, vp in v["space"].items():
        ports = v["ports"].get(civ, 0)
        if civ != me and (vp or ports):
            alerts.append(("space", civ, vp * 10 + ports,
                           f"{civ} is on the space race ({vp}{of} VP, {ports} spaceports)"))
    goal = v["dvp_goal"]
    for civ, pts in v["dvp"].items():
        if civ != me and pts >= goal - plan.DVP_ALERT:
            alerts.append(("dvp", civ, pts, f"{civ} has {pts}/{goal} diplomatic victory points"))
    civs = list(v["religion"])
    for civ, (_, founded, _) in v["religion"].items():
        if civ == me or not founded:
            continue
        held = sum(_same_religion(m, founded) for m, _, _ in v["religion"].values())
        if held >= len(civs) - 1:
            alerts.append(("religion", civ, held, f"{founded} ({civ}) is the majority in {held}/{len(civs)} civs"))
    if max_turns and max_turns - turn <= plan.TURN_LIMIT_ALERT:
        top = max(v["score"], key=v["score"].get) if v["score"] else "?"
        alerts.append(("turns", "", turn - max_turns,
                       f"turn limit in {max_turns - turn} turns; score leader {top} {v['score'].get(top, '')}"))
    return alerts


def summary(v):
    """One line: our techs against the leader, diplomatic points, spaceports."""
    me = v["me"]
    parts = []
    if v["techs"]:
        lead = max(v["techs"], key=v["techs"].get)
        parts.append(f"techs {v['techs'].get(me, '?')} (leader {lead} {v['techs'][lead]})")
    if v["dvp"]:
        parts.append("DVP " + ", ".join(f"{c} {p}" for c, p in sorted(v["dvp"].items(), key=lambda kv: -kv[1]))
                     + f" /{v['dvp_goal']}")
    ports = {c: n for c, n in v["ports"].items() if n}
    if ports:
        parts.append("spaceports " + ", ".join(f"{c} {n}" for c, n in ports.items()))
    return " | ".join(parts)


def victory_watch(force=False):
    turn = core.turn()
    if not force and turn - R.mem.get("watch_turn", -99) < plan.WATCH_EVERY:
        return
    R.mem["watch_turn"] = turn
    v = parse.victory(client.call("get_victory_progress"))
    if not v["me"]:
        warn("victory watch: could not read get_victory_progress")
        return
    if v["techs"]:
        R.mem["tech_gap"] = max(0, max(v["techs"].values()) - v["techs"].get(v["me"], 0))
    R.watch.append(f"T{turn} {summary(v)}")
    seen = R.mem.setdefault("alerts", {})
    f = core.facts()
    unmet = f["unmet"] if f["era"] >= plan.MEET_ALL_ERA else 0
    for kind, civ, value, msg in standing(v, turn, f["max_turns"], unmet):
        key = f"{kind}|{civ}"
        if key not in seen or value >= seen[key] + plan.WATCH_STEP[kind]:
            need(f"victory watch: {msg}")
            seen[key] = value
        else:
            warn(f"victory watch: {msg}")
