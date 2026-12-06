"""Usage: t CMD [CMD ...]   (each argument is one command; they run in order)

  STATE                compact state: overview, units that need a look, threats, one line per city
  FULL                 full dump: every unit, every city
  AUTO [n]             autopilot: routine decisions and end turn, up to n turns (default 1). Stops
                       before ending a turn when something needs a human decision (NEEDS YOU)
  DRY                  autopilot dry run of the current turn: prints the decisions, changes nothing
  REVIEW               the playbook's every-5-turns review in one printout, one line per item, !! where
                       something needs action (read-only: takes no game action)
  END [note]           fast end turn (answers simple AI diplomacy, queues Congress votes), then STATE
  SEND [note]          the server's full end_turn (diary, events, autosave), then STATE
  POP                  dismiss_popup through the lock-free /urgent endpoint
  ARMY                 units kept for a manual campaign: no camp hunts, escorts or standby moves.
                       ARMY + 12 34 | ARMY - 12 | ARMY clear | ARMY goal 14 (military units to keep)
  PERF [n] [mode]      where the time goes over the last n turns (default 20; mode auto|dry|end|send|all)
  PERF server          the civ-mcp server's own log of the current game, manual calls included
  PERF bridge [reset]  the bridge's call and lock-wait counters
  CONFIG               the effective settings (.env) and the active strategy
  'tool {json}'        call a tool (json args optional)
  'URG tool {json}'    lock-free call (safe reads and unsticking only)
"""
import json
import sys

from . import client, config, core, endturn, parse, perf, plan, review, turn


def army(args):
    """Show or change the manual-campaign units and the army goal (kept in the memory file)."""
    words = args.split()
    core.R.dry, core.R.mem = False, core.load_memory()
    f = core.facts()
    core.check_game(f["seed"], f["leader"])
    mem = core.R.mem
    ids = set(mem.get("army", []))
    try:
        if words[:1] == ["+"]:
            ids |= {int(x) for x in words[1:]}
        elif words[:1] == ["-"]:
            ids -= {int(x) for x in words[1:]}
        elif words[:1] == ["clear"]:
            ids = set()
        elif words[:1] == ["goal"]:
            mem["army_goal"] = int(words[1]) if len(words) > 1 else 0
        elif words:
            raise ValueError
    except ValueError:
        print("usage: ARMY [+ ids | - ids | clear | goal N]")
        return
    if words:
        mem["army"] = sorted(ids)
        core.save_memory()
    units = {u["id"]: u for u in parse.units(client.call("get_units"))[0]}
    listed = [f"{units[i]['name']}[{i}] ({units[i]['x']},{units[i]['y']})" if i in units else f"[{i}] gone"
              for i in sorted(ids)]
    print(f"army goal: {mem.get('army_goal', 0)} military units; manual campaign: {', '.join(listed) or 'none'}")


def perf_cmd(args):
    words = args.split()
    if words[:1] == ["server"]:
        perf.server_report()
    elif words[:1] == ["bridge"]:
        perf.bridge_report(client.BASE, reset=words[1:2] == ["reset"])
    else:
        n = next((int(w) for w in words if w.isdigit()), 20)
        perf.report(n, next((w for w in words if not w.isdigit()), "auto"))


def show_config():
    """CONFIG: the settings in effect and the strategy they select."""
    print("settings:")
    print(config.summary())
    print(f"strategy: {plan.NAME}  [{plan.STRATEGY}; plan: {plan.DOC_PATH}]")
    print(f"  leader {plan.LEADER or 'any'}; {plan.TARGET_CITIES} cities; first techs "
          + ", ".join(t[5:] for t in plan.TECH_TARGETS[:4]) + "; first civics "
          + ", ".join(c[6:] for c in plan.CIVIC_TARGETS[:3]))
    print(f"  available: {', '.join(plan.available())} (set CIV6_STRATEGY in .env)")


def timed_end(mode, end, note):
    """END or SEND, recorded in the perf log."""
    start = endturn.current_turn()
    perf.start(mode)
    end(note or "Routine turn.")
    perf.finish(turn=start)
    turn.compact_state()


def main(argv):
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)  # each line shows at once in background logs
    if not argv or argv[0] in ("-h", "--help", "HELP"):
        print(__doc__)
        return
    for cmd in argv:
        if cmd.startswith("SEND"):
            timed_end("send", endturn.end_turn, cmd[4:].strip())
        elif cmd.startswith("END"):
            timed_end("end", endturn.fast_end_turn, cmd[3:].strip())
        elif cmd.startswith("AUTO"):
            turn.auto(int(cmd[4:].strip() or 1))
        elif cmd == "DRY":
            turn.auto(1, dry=True)
        elif cmd == "REVIEW":
            review.show()
        elif cmd == "STATE":
            turn.compact_state()
        elif cmd == "FULL":
            turn.full_state()
        elif cmd == "POP":
            print("[dismiss_popup/urgent]", client.post("/urgent", "dismiss_popup", timeout=120))
        elif cmd.startswith("PERF"):
            perf_cmd(cmd[4:])
        elif cmd.startswith("ARMY"):
            army(cmd[4:])
        elif cmd == "CONFIG":
            show_config()
        elif cmd.startswith("URG "):
            tool, _, a = cmd[4:].partition(" ")
            print(f"[{tool}/urgent]", client.post("/urgent", tool, json.loads(a) if a.strip() else {}, timeout=120))
        else:
            tool, _, a = cmd.partition(" ")
            print(f"[{tool}]", client.call(tool, json.loads(a) if a.strip() else {}))
