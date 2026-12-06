"""Techs, civics, government switches, policy slots and dedications."""
import re

from . import client, lua, parse, plan
from .core import act, cache_file, need, warn


def prereqs():
    """{tech or civic: [prerequisites]} from the game database (cached in var/prereqs.json)."""
    def build():
        pr = {}
        for line in client.lua(lua.PREREQS, "prereqs", locked=True).splitlines():
            p = line.strip().split("|")
            if len(p) == 3 and p[0] in ("T", "C"):
                pr.setdefault(p[1], []).append(p[2])
        return pr
    return cache_file("prereqs.json", build)


def known():
    out = client.lua(lua.KNOWN, "known techs", locked=True)
    return {line.strip()[2:] for line in out.splitlines() if line.strip().startswith("H|")}


def government_due(gov, has):
    """The switch the plan asks for while one of its governments is unlocked (its civic in `has`) and
    the current government `gov` is of a lower tier, else None."""
    for civic, tier, what in plan.GOV_UNLOCKS:
        if civic in has and gov and plan.GOV_TIER.get(gov, 0) < tier:
            return f"{civic[6:].replace('_', ' ').title()} is done: switch to {what} and reslot policies"
    return None


def policy_state():
    """(obsolete, free): the unlocked policy cards the game marks obsolete (None when it can't tell), and
    whether changing cards is free now: the turn a civic completes, before this turn's change. At any
    other time set_policies pays gold for the change."""
    out = client.lua(lua.POLICY_STATE, "policy state", ctx="ingame", locked=True)
    change = re.search(r"CHANGE\|(\S+)\|(\S+)", out)
    rows = re.findall(r"OBS\|(\w+)\|(\S+)", out)
    obsolete = {p for p, _ in rows} if change and all(o == "true" for _, o in rows) else None
    return obsolete, bool(change) and change.groups() == ("0", "false")


def policy_changes(slots, avail, obsolete, free):
    """(assignment, short): the set_policies assignment, every slot named, that fills each empty slot and,
    while changing cards is free, replaces each obsolete card; None when nothing changes. Cards come from
    the strategy's list, else the first that fits, and are never obsolete: set_policies "succeeds" without
    slotting one. `short` lists the (slot, kind) left empty for lack of a card."""
    obsolete = obsolete or set()
    assign = {i: card for i, _, card in slots if card}
    used, short = set(assign.values()), []
    rank = {p: n for n, p in enumerate(plan.POLICY_PREF)}
    for i, kind, card in slots:
        pool = [p for cat, cards in avail.items() if kind == "Wildcard" or cat == kind for p in cards
                if p not in used and p not in obsolete]
        if card and free and card not in obsolete and kind != "Wildcard":
            # while the change is free, a card the plan ranks higher replaces this one (wildcards keep
            # the player's pick): refilling only empty slots left Serfdom out for turns after Feudalism
            better = [p for p in pool if rank.get(p, 999) < rank.get(card, 999)]
            if better:
                assign[i] = min(better, key=lambda p: rank[p])
                used.discard(card)
                used.add(assign[i])
            continue
        if card and not (free and card in obsolete):
            continue
        if pool:
            assign[i] = next((p for p in plan.POLICY_PREF if p in pool), pool[0])
            used.add(assign[i])
        elif not card:
            short.append((i, kind))  # an obsolete card with nothing to replace it stays
    return (assign if any(assign.get(i) != card for i, _, card in slots) else None), short


def choose_next(avail, has, pr, targets):
    """The cheapest available prerequisite of the first target not yet known."""
    if not avail:
        return None
    for tgt in targets:
        if tgt in has:
            continue
        anc, stack = set(), [tgt]
        while stack:
            t = stack.pop()
            if t in has or t in anc:
                continue
            anc.add(t)
            stack.extend(pr.get(t, []))
        cands = [a for a in anc if a in avail]
        if cands:
            return min(cands, key=lambda a: avail[a])
    return min(avail, key=avail.get)


def do_research(ov, ar):
    need_t = ov["research"].startswith("None") or any("Technology" in a for a in ar)
    need_c = ov["civic"].startswith("None") or any("Civic" in a for a in ar)
    if not (need_t or need_c):
        return
    tc, has, pr = client.call("get_tech_civics"), known(), prereqs()
    if need_t:
        t = choose_next(parse.available(tc, "TECH"), has, pr, plan.TECH_TARGETS)
        if t:
            act("set_research", {"tech_or_civic": t}, f"research {t[5:]}")
        else:
            need("no tech to research?")
    if need_c:
        # A government of the plan unlocked: stop so it is switched by hand this turn (free switch).
        due = government_due(parse.policies(client.call("get_policies"))[0], has)
        if due:
            need(due)
        c = choose_next(parse.available(tc, "CIVIC"), has, pr, plan.CIVIC_TARGETS)
        if c:
            act("set_research", {"tech_or_civic": c, "category": "civic"}, f"civic {c[6:]}")
        else:
            need("no civic to research?")


def do_policies():
    """Keep every policy slot filled with a card that isn't obsolete (user rule 7). Cards go obsolete
    silently: some empty their slot, some stay in it. An obsolete card is replaced the turn a civic
    completes, while the change is free, never for gold."""
    _, slots, avail = parse.policies(client.call("get_policies"))
    assign, short = policy_changes(slots, avail, *policy_state())
    for i, kind in short:
        warn(f"policy slot {i} ({kind}) empty, no card")
    if assign:
        # one call naming every slot: a call naming only some slots clears the others
        act("set_policies", {"assignments": ",".join(f"{i}={p}" for i, p in sorted(assign.items()))},
            "policies " + ",".join(p[7:] for p in assign.values()))


def do_dedication(ar, cities, era, at_war):
    """Never leave a dedication unchosen (user rule 8: aim for Golden Ages). The strategy's early choices
    hold through DEDICATION_EARLY_THROUGH_ERA, and one era longer while half the cities still lack one
    of its core districts; then its late choices. At war, DEDICATION_AT_WAR comes first."""
    if not any("Dedication" in a for a in ar):
        return
    txt = client.call("get_dedications")
    lacking = sum(1 for c in cities if not set(plan.CORE_DISTRICTS) <= set(c["districts"]))
    last = plan.DEDICATION_EARLY_THROUGH_ERA
    early = era <= last or (era == last + 1 and 2 * lacking >= len(cities))
    order = list(plan.DEDICATIONS_EARLY if early else plan.DEDICATIONS_LATE)
    if at_war:
        order.insert(0, plan.DEDICATION_AT_WAR)
    for k in order + list(plan.DEDICATIONS_FALLBACK) + [""]:
        m = re.search(r"\[(\d+)\] (COMMEMORATION_" + k + r"\w*)", txt)
        if m:
            act("choose_dedication", {"dedication_index": int(m.group(1))}, f"dedication {m.group(2)[14:]}")
            return
