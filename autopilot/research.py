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


def obsolete_policies():
    """[(slot, card)] for the slotted policy cards the game marks obsolete, or None when it can't tell.
    An obsolete card stays in its slot, so filling empty slots (do_policies) never replaces it."""
    out = client.lua(lua.SLOTTED_POLICIES, "slotted policies", ctx="ingame", locked=True)
    rows = re.findall(r"POL\|(\d+)\|(\w+)\|([\w?]+)", out)
    if not rows or any(o == "?" for _, _, o in rows):
        return None
    return [(int(s), card) for s, card, o in rows if o == "true"]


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
    """Keep every policy slot filled (user rule 7): cards go obsolete and their slots empty silently."""
    _, slots, avail = parse.policies(client.call("get_policies"))
    empty = [(i, kind) for i, kind, card in slots if card is None]
    if not empty:
        return
    assign = {i: card for i, _, card in slots if card}
    used = set(assign.values())
    for i, kind in empty:
        pool = [p for cat, cards in avail.items() if kind == "Wildcard" or cat == kind for p in cards
                if p not in used]
        if not pool:
            warn(f"policy slot {i} ({kind}) empty, no card")
            continue
        assign[i] = next((p for p in plan.POLICY_PREF if p in pool), pool[0])
        used.add(assign[i])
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
