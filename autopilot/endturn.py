"""Ending the turn: AI diplomacy answers, World Congress votes, and two ways to end it.

- fast_end_turn (END, AUTO): sends ACTION_ENDTURN and polls the turn number every 0.5 s, answering
  simple AI diplomacy on the way. Skips the server's heavy end_turn (diary, snapshots, autosave).
- end_turn (SEND): the server's full end_turn, with a watchdog thread that dismisses popups and
  re-sends the end turn if the game sits idle on our turn.

Never dismiss_popup while AI diplomacy is open: it hides the leader screen and the AI's turn hangs.
Perf phases here start with "end", which the perf report counts as the game's turn, not ours.
"""
import json
import re
import threading
import time

from . import client, core, lua, perf, plan

SESSION_HEADER = re.compile(r"— session \d+, player (\d+)")
_congress_done = set()  # turns a regular session was voted on during the end turn


def current_turn():
    try:
        return int(client.lua(lua.TURN, "turn").strip().splitlines()[0])
    except Exception:
        return None


def can_end_turn():
    return "true" in client.lua(lua.CAN_END_TURN, "can end turn", ctx="ingame")


def request_end_turn():
    client.lua(lua.END_TURN, "end turn", ctx="ingame", writes=True)


# ---------------------------------------------------------------- AI diplomacy

def diplo_pending():
    """Text of pending diplomacy sessions and deals, or None."""
    dip = client.urgent("get_pending_diplomacy")
    return None if "No pending" in dip else dip


def _answer(pid, verdict, what):
    print(f"[auto] {what}")
    if isinstance(verdict, bool):
        out = client.call("respond_to_trade", {"other_player_id": pid, "accept": verdict})
    else:
        out = client.call("respond_to_diplomacy", {"other_player_id": pid, "response": verdict})
    print("  ", out.splitlines()[0] if out.strip() else "")


def auto_answer(dip):
    """Answer simple AI interactions: greetings and statements POSITIVE; a deal asking for any of our
    resources is rejected (user rule 5: never sell resources); every other deal is left to the player,
    since a peace deal looks like a gift. Returns the text of
    the sessions left for a decision, or None."""
    left = []
    try:
        at_war = set(core.wars())
    except Exception:
        at_war = set()
    for b in re.split(r"\n(?=\s+\S.*— session \d+, player \d+)", dip):
        m = SESSION_HEADER.search(b)
        if not m:
            continue  # the "N pending diplomacy session(s):" header
        pid = int(m.group(1))
        if b.strip().split(" — ")[0] in at_war or re.search(r"peace", b, re.I):
            # war and peace are the player's call: an automatic answer signed a peace in the middle
            # of a siege, so the war ended without a city
            left.append(b)
            continue
        deal = re.search(r"Deal: (.*)", b)
        if deal and "Reason:" in b:
            # a statement carrying a stale copy of an already signed deal: answer the statement
            _answer(pid, "POSITIVE", f"player {pid} statement (stale deal attached) -> POSITIVE")
        elif deal:
            parts = [p.strip() for p in deal.group(1).split(";")]
            mine = [p[len("You offer:"):].strip() for p in parts if p.startswith("You offer:")]
            theirs = [p[len("They offer:"):].strip() for p in parts if p.startswith("They offer:")]
            if any(re.match(r"RESOURCE_\w+", x) for x in mine):
                _answer(pid, False, f"reject deal from player {pid}: {deal.group(1)}")
            else:
                # never accepted automatically: a peace deal reads as a gift (they give a Great Work and
                # gold per turn, we give nothing) and ended two wars mid-siege
                left.append(b)
        elif "POSITIVE" in b:
            _answer(pid, "POSITIVE", f"player {pid} says something -> POSITIVE")
        else:
            left.append(b)
    return "\n".join(left) if left else None


def handle_diplomacy():
    """Auto-answer pending diplomacy, several rounds (a greeting is often followed by a deal).
    Returns (text left for me or None, whether anything was answered)."""
    answered = False
    with perf.phase("end: diplomacy"):
        for _ in range(6):
            dip = diplo_pending()
            if not dip:
                return None, answered
            left = auto_answer(dip)
            if left:
                return left, answered
            answered = True
            time.sleep(0.8)  # let a follow-up statement or deal of the same session appear
        return diplo_pending(), answered


# ---------------------------------------------------------------- World Congress

def resolutions():
    """[(type, hash, target kind)] of every World Congress resolution (game database, cached)."""
    def build():
        out = client.lua(lua.RESOLUTIONS, "resolutions", locked=True)
        return [[t, int(h), k] for t, h, k in re.findall(r"RES\|(\w+)\|(-?\d+)\|(\w+)", out)]
    return core.cache_file("resolutions.json", build)


def dvp_leader():
    """Player id of the rival with the most diplomatic victory points (above 0 and at least ours), or -1."""
    out = client.lua(lua.DVP, "dvp", ctx="ingame")
    pts = {int(p): int(v) for p, v in re.findall(r"DVP\|(\d+)\|(-?\d+)", out)}
    me = re.search(r"ME\|(\d+)", out)
    mine = pts.pop(int(me.group(1)) if me else 0, 0)
    if not pts:
        return -1
    pid = max(pts, key=pts.get)
    return pid if pts[pid] > 0 and pts[pid] >= mine else -1


def congress_votes():
    """Queue World Congress votes when a session is on or due this turn, so the end turn never stops at
    the Congress screen. Until a session opens the game lists the last session's resolutions, so a
    preference is queued for every resolution type: without one the server's handler spends all our
    Favor on the first resolution it meets. Diplomatic Victory: B (-2 points) on the rival with the
    most points with all the Favor there is (game 2 was lost to a Diplomatic victory); player
    resolutions: the option that suits a warmonger, on us (plan.WC_OPTION_B); the rest: the free vote."""
    with perf.phase("end: congress"):
        wc = client.call("get_world_congress")
        if not ("IN SESSION" in wc or "FIRES THIS TURN" in wc or re.search(r"Next session in 0 turns", wc)):
            return
        if "IN SESSION" in wc and not re.search(r"\nResolution #\d+: ", wc):
            special_session()  # emergency proposals only
            return
        leader, me = dvp_leader(), core.facts()["me"]
        votes = []
        for rtype, h, kind in resolutions():
            if rtype == "WC_RES_DIPLOVICTORY" and leader >= 0:
                votes.append({"hash": h, "option": 2, "target": leader, "votes": plan.WC_DIPLO_VOTES})
            else:  # a player resolution targets us (by player id); the others take their first choice
                votes.append({"hash": h, "option": 2 if rtype in plan.WC_OPTION_B else 1,
                              "target": me if kind == "PLAYER" else 0, "votes": 1})
        r = client.call("queue_wc_votes", {"votes": json.dumps(votes)})
        print(f"[congress] votes queued for {len(votes)} resolution types"
              + (f"; Diplomatic Victory: B on player {leader}" if leader >= 0 else "") + f" -> {r.strip()[:60]}")


def special_session():
    """A Congress session open during the end turn. Special (emergency) session: yes with the free
    vote on each proposal, no with all the Favor allowed if it targets us; then submit. A regular
    session opened without queued votes (the queued handler can no longer fire): vote now, once per
    turn. Returns True if a session was handled."""
    with perf.phase("end: congress"):
        # a read first: as a write call the check cost ~3 s (the post-write settle) on every poll,
        # nearly always to find no session
        if "SS|none" in client.lua(lua.CONGRESS_IN_SESSION, "congress in session", ctx="ingame"):
            return False
        out = client.lua(lua.SPECIAL_SESSION, "special session", ctx="ingame", writes=True)
        if "SS|submitted" in out:
            print("[congress] special session:", " ; ".join(x for x in out.splitlines() if x.startswith("SS|")))
            return True
        turn = current_turn()
        if "SS|regular" in out and turn not in _congress_done:
            _congress_done.add(turn)
            print("[congress] regular session open during the end turn: voting")
            res = client.lua(lua.regular_session(dvp_leader(), plan.WC_DIPLO_VOTES), "regular session",
                             ctx="ingame", writes=True)
            print("[congress]", " ; ".join(x for x in res.splitlines() if x.startswith("RS|")))
            return True
        return False


# ---------------------------------------------------------------- ending the turn

def _watchdog(stop, start_turn):
    """While the server end_turn runs: every 45 s dismiss popups (unless diplomacy is open) and re-send
    ACTION_ENDTURN if the game is still idle on our turn."""
    while not stop.wait(45):
        try:
            if diplo_pending():
                continue
            pop = client.urgent("dismiss_popup")
            if "Dismissed" in pop:
                print("[watchdog] dismiss_popup:", pop)
            m = re.search(r"STATE\|(\d+)\|(\w+)\|(\w+)", client.lua(lua.WATCHDOG, "watchdog", ctx="ingame"))
            if m and int(m.group(1)) == start_turn and m.group(2) == "true" and m.group(3) == "true":
                print("[watchdog] still our turn and idle: re-sending end turn")
                request_end_turn()
        except Exception as e:
            print("[watchdog] error:", e)


def end_turn(note):
    """The server's full end_turn (diary, events, victory snapshot, autosave)."""
    diary = {"tactical": note, "strategic": plan.DIARY_STRATEGIC, "tooling": "No issues",
             "planning": plan.DIARY_PLANNING, "hypothesis": "On track."}
    with perf.phase("end: server end_turn"):
        for attempt in range(3):
            if not diplo_pending():
                pop = client.call("dismiss_popup")
                if "Dismissed" in pop:
                    print("[dismiss_popup]", pop)
            start = current_turn() or -1
            stop = threading.Event()
            threading.Thread(target=_watchdog, args=(stop, start), daemon=True).start()
            try:
                out = client.call("end_turn", diary)
            finally:
                stop.set()
            print(out)
            if re.search(r"Turn \d+ -> \d+", out) or "GAME OVER" in out:
                return
            if any(k in out.lower() for k in ("cannot end turn", "respond_to_diplomacy", "diplomatic proposal",
                                              "trade deal", "world congress", "action required", "blocker")):
                return
            print(f"[retry {attempt + 1}] the turn did not advance: dismissing popups and retrying")


def fast_end_turn(note, show_notes=True):
    """End the turn fast (see the module doc). Falls back to the server end_turn when the game won't
    end the turn, for its blocker details. Returns True if the turn advanced."""
    t0 = time.time()
    start = current_turn()
    # never send ACTION_ENDTURN while a diplomacy screen is open: the game queues the request and
    # later ends an extra turn on its own
    left, _ = handle_diplomacy()
    if left:
        print("[fast-end] diplomacy needs a decision: answer it, then run END again:\n" + left)
        return False
    try:
        congress_votes()
    except Exception as e:
        print("[congress] vote error:", e)

    def advanced():
        now = current_turn()
        return now is not None and start is not None and now > start, now
    with perf.phase("end: wait"):
        if not can_end_turn():
            pop = client.call("dismiss_popup")  # user rule 23: always dismiss_popup
            if "Dismissed" in pop:
                print("[dismiss_popup]", pop)
            if not can_end_turn():
                print("[fast-end] the game won't end the turn yet: using the server end_turn for blocker details")
                end_turn(note)
                return advanced()[0]
        request_end_turn()
        last_dip = last_pop = last_act = time.time()
        resent = False
        while True:
            time.sleep(0.5)
            done, now = advanced()
            if done:
                print(f"Turn {start} -> {now}  (fast end, {time.time() - t0:.1f}s)")
                break
            el = time.time() - t0
            if time.time() - last_dip >= 2.5:
                last_dip = time.time()
                left, answered = handle_diplomacy()
                if answered:
                    last_act = time.time()  # the turn usually resumes by itself once answered
                if left:
                    done, now = advanced()
                    if done:
                        print(f"Turn {start} -> {now}  (fast end, {time.time() - t0:.1f}s)")
                    print("[fast-end] diplomacy needs a decision: answer it. The turn may finish by itself once "
                          "answered: check the turn number before running END again:\n" + left)
                    return False
                # a Congress session can open during the AI turn: vote on it before dismissing popups
                if el > 4 and time.time() - last_pop >= 5:
                    try:
                        if special_session():
                            last_act = last_pop = time.time()
                    except Exception as e:
                        print("[congress] special session error:", e)
                # no diplomacy open: dismiss stray popups now and then, never while a leader screen is up
                if el > 8 and time.time() - last_pop >= 15 and "UP" not in client.lua(
                        lua.LEADER_SCREEN, "leader screen", ctx="ingame"):
                    last_pop = time.time()
                    pop = client.urgent("dismiss_popup")
                    if "Dismissed" in pop:
                        print("[fast-end] dismiss_popup:", pop)
                        last_act = time.time()
                # still our turn and idle long after the last request or answer: the request was lost
                if not resent and time.time() - last_act > 8:
                    m = re.search(r"S\|(\d+)\|(\w+)", client.lua(lua.TURN_ACTIVE, "turn active"))
                    if m and m.group(2) == "true" and int(m.group(1)) == start and can_end_turn():
                        print("[fast-end] the end-turn request was lost: re-sending once")
                        request_end_turn()
                        resent = True
            if el > 120:
                who = client.lua(lua.ACTIVE_PLAYERS, "active players").strip()
                print(f"[fast-end] turn not advanced after 2 min (active players: {who}): check the game")
                return False
    if show_notes:
        notes = client.call("get_notifications")
        print("\n".join(x for x in notes.splitlines() if x.strip() and "Command Units" not in x))
    return True
