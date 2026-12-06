"""Performance monitor: where each autopilot turn spends its time.

client.post times every bridge call and charges it to the phase running at the time
(`with perf.phase(name)`; phase times are exclusive, so they add up to the turn). AUTO, DRY and
END write one record per turn to var/perf.jsonl. Reports (`t PERF ...`):

  PERF [n] [auto|dry|end|all]  the last n turns: turn time split into our decisions and the game's
                               AI turn, then time per phase and per call, repeated reads (cache
                               candidates), the slowest calls and the trend as the empire grows
  PERF server                  the civ-mcp server's own log of the current game (CIV6_MCP_LOG_DIR):
                               every call, also manual ones, with server-side times
  PERF bridge [reset]          the bridge's counters since it started (or was reset): calls, time in
                               the server and time waiting for its lock (autopilot vs manual calls)
"""
import collections
import glob
import json
import os
import statistics
import time
import urllib.request

from . import config

VAR = config.VAR_DIR
PERF_FILE = os.path.join(VAR, "perf.jsonl")
SERVER_LOGS = os.path.join(config.MCP_LOG_DIR, "log_*.jsonl")
SLOW_KEPT = 5

_rec = None     # the turn being recorded
_stack = []     # open phases: [name, start, exclusive seconds so far]
_seq = 0        # calls made by this process
_changed = 0    # _seq of the last call that changed the game
_reads = {}     # (label, args) -> _seq of its last call, to spot repeated reads


def label_of(tool, args):
    """Perf name of a call: unit and city actions by action (a move costs ~20x a fortify)."""
    if tool in ("unit_action", "city_action") and args and args.get("action"):
        return f"{tool}:{args['action']}"
    return tool


def start(mode):
    """Start recording one turn (mode: auto, dry or end)."""
    global _rec
    _rec = {"ts": round(time.time()), "mode": mode, "t0": time.perf_counter(), "phases": {}, "tools": {},
            "repeat": {}, "slow": []}
    _reads.clear()
    _stack[:] = [["other", time.perf_counter(), 0.0]]


class phase:
    """`with perf.phase("economy"):` charges the time and calls inside to that phase."""

    def __init__(self, name):
        self.name = name

    def __enter__(self):
        now = time.perf_counter()
        if _stack:
            _stack[-1][2] += now - _stack[-1][1]
        _stack.append([self.name, now, 0.0])
        return self

    def __exit__(self, *exc):
        now = time.perf_counter()
        name, t0, acc = _stack.pop()
        if _rec is not None:
            _rec["phases"].setdefault(name, [0.0, 0])[0] += acc + now - t0
        if _stack:
            _stack[-1][1] = now
        return False


def call_done(label, args, seconds, nbytes, read):
    """Record one finished bridge call (client.post)."""
    global _seq, _changed
    _seq += 1
    if not read:
        _changed = _seq
    if _rec is None:
        return
    ph = _stack[-1][0] if _stack else "other"
    tool = _rec["tools"].setdefault(label, [0, 0.0, 0, int(bool(read))])
    tool[0] += 1
    tool[1] += seconds
    tool[2] += nbytes
    _rec["phases"].setdefault(ph, [0.0, 0])[1] += 1
    if read and not ph.startswith("end"):  # end-turn polling repeats on purpose
        key = (label, json.dumps(args, sort_keys=True) if args else "")
        if _reads.get(key, -1) > _changed:
            _rec["repeat"][label] = _rec["repeat"].get(label, 0) + 1
        _reads[key] = _seq
    slow = _rec["slow"]
    if len(slow) < SLOW_KEPT or seconds > slow[-1][0]:
        brief = "" if label.startswith("lua:") or not args else json.dumps(args)[:70]
        slow.append([round(seconds, 3), label, ph, brief])
        slow.sort(key=lambda s: -s[0])
        del slow[SLOW_KEPT:]


def finish(**extra):
    """Close the turn record, append it to var/perf.jsonl and return it."""
    global _rec
    if _rec is None:
        return None
    now = time.perf_counter()
    if _stack:
        base = _stack[0]
        _rec["phases"].setdefault("other", [0.0, 0])[0] += base[2] + now - base[1]
    rec = {k: v for k, v in _rec.items() if k != "t0"}
    rec["wall"] = round(now - _rec["t0"], 3)
    rec["phases"] = {k: [round(s, 3), n] for k, (s, n) in rec["phases"].items()}
    rec["tools"] = {k: [n, round(s, 3), b, r] for k, (n, s, b, r) in rec["tools"].items()}
    rec.update(extra)
    _rec = None
    _stack.clear()
    try:
        os.makedirs(VAR, exist_ok=True)
        with open(PERF_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
    except OSError as e:
        print("[perf] could not write", PERF_FILE, e)
    return rec


# ---------------------------------------------------------------- reports

def _load(mode):
    try:
        with open(PERF_FILE, encoding="utf-8") as f:
            recs = [json.loads(line) for line in f if line.strip()]
    except OSError:
        return []
    if mode == "all":
        return recs
    want = [r for r in recs if r.get("mode") == mode]
    return want or recs  # nothing in that mode yet: show everything


def _is_end(phase_name):
    return phase_name.startswith("end")


def _secs(s):
    return f"{s:.1f}s" if s >= 1 else f"{1000 * s:.0f}ms"


def brief(rec):
    """One line for a finished turn: our decisions (top phases) against the game's end turn."""
    if not rec:
        return ""
    end = sum(s for p, (s, _) in rec["phases"].items() if _is_end(p))
    top = sorted(((s, p) for p, (s, _) in rec["phases"].items() if not _is_end(p) and s >= 0.05), reverse=True)
    calls = sum(t[0] for t in rec["tools"].values())
    return (f"autopilot {rec['wall'] - end:.1f}s (" + ", ".join(f"{p} {s:.1f}" for s, p in top[:4])
            + f") + end turn {end:.1f}s; {calls} calls")


def report(n=20, mode="auto"):
    recs = _load(mode)[-n:]
    if not recs:
        print(f"no perf records yet in {PERF_FILE}: run AUTO, DRY or END first")
        return
    k = len(recs)
    walls = [r["wall"] for r in recs]
    ends = [sum(s for p, (s, _) in r["phases"].items() if _is_end(p)) for r in recs]
    plans = [w - e for w, e in zip(walls, ends)]
    turns = [r.get("turn") for r in recs if r.get("turn") is not None]
    span = f"T{min(turns)}-T{max(turns)}" if turns else "?"
    modes = "/".join(sorted({r.get("mode", "?") for r in recs}))
    print(f"PERF  {k} {modes} turn(s), {span}  ({PERF_FILE})")
    mean_wall = statistics.mean(walls)
    print(f"  turn     {mean_wall:.1f}s mean, {statistics.median(walls):.1f}s median, {max(walls):.1f}s max"
          f"  =  autopilot {statistics.mean(plans):.1f}s ({100 * sum(plans) / max(sum(walls), 1e-9):.0f}%)"
          f" + end turn {statistics.mean(ends):.1f}s")
    reads = acts = rs = as_ = 0.0
    for r in recs:
        for cnt, s, _, is_read in r["tools"].values():
            if is_read:
                reads, rs = reads + cnt, rs + s
            else:
                acts, as_ = acts + cnt, as_ + s
    rep = sum(sum(r["repeat"].values()) for r in recs)
    print(f"  calls    {(reads + acts) / k:.1f}/turn: {reads / k:.1f} reads ({rs / k:.1f}s), "
          f"{acts / k:.1f} actions ({as_ / k:.1f}s); repeated reads {rep / k:.1f}/turn")
    last = recs[-1]
    if last.get("cities") is not None:
        print(f"  size     {last.get('cities')} cities, {last.get('units')} units (last turn)")

    ph = collections.defaultdict(lambda: [0.0, 0, 0.0])
    for r in recs:
        for p, (s, cnt) in r["phases"].items():
            ph[p][0] += s
            ph[p][1] += cnt
            ph[p][2] = max(ph[p][2], s)
    print(f"\n  {'phase':24s}{'s/turn':>8s}{'share':>7s}{'calls/turn':>12s}{'max s':>8s}")
    total = sum(v[0] for v in ph.values()) or 1e-9
    for p, (s, cnt, mx) in sorted(ph.items(), key=lambda kv: -kv[1][0]):
        if s / k < 0.005 and not cnt:
            continue
        print(f"  {p:24s}{s / k:8.2f}{100 * s / total:6.0f}%{cnt / k:12.1f}{mx:8.1f}")

    tl = collections.defaultdict(lambda: [0, 0.0])
    for r in recs:
        for label, (cnt, s, _, _) in r["tools"].items():
            tl[label][0] += cnt
            tl[label][1] += s
    print(f"\n  {'call (top 12 by time)':28s}{'s/turn':>8s}{'calls/turn':>12s}{'mean ms':>9s}")
    for label, (cnt, s) in sorted(tl.items(), key=lambda kv: -kv[1][1])[:12]:
        print(f"  {label:28s}{s / k:8.2f}{cnt / k:12.1f}{1000 * s / max(cnt, 1):9.0f}")

    reps = collections.Counter()
    for r in recs:
        reps.update(r["repeat"])
    if reps:
        print("\n  repeated reads (same call, nothing changed since; cache candidates): "
              + ", ".join(f"{lb} {c / k:.1f}/turn" for lb, c in reps.most_common(6)))
    slow = sorted((s + [r.get("turn")] for r in recs for s in r["slow"]), key=lambda s: -s[0])[:6]
    print("  slowest calls: " + "; ".join(f"{_secs(s)} {lb} ({p}) T{t}" for s, lb, p, _, t in slow))
    if k >= 4:
        q = max(1, k // 4)
        parts = []
        for i in range(0, k, q):
            chunk = recs[i:i + q]
            ts = [r.get("turn") for r in chunk if r.get("turn") is not None]
            label = f"T{min(ts)}-{max(ts)}" if ts else "?"
            size = chunk[-1].get("cities")
            parts.append(f"{label} {statistics.mean(r['wall'] for r in chunk):.1f}s"
                         + (f" ({size} cities)" if size is not None else ""))
        print("  trend: " + " | ".join(parts))


def server_report(top=16):
    """Summarize the civ-mcp server's log of the newest game (all of its sessions)."""
    files = sorted(glob.glob(SERVER_LOGS), key=os.path.getmtime)
    if not files:
        print("no server logs in", os.path.dirname(SERVER_LOGS))
        return
    game = os.path.basename(files[-1])[4:].rsplit("_", 1)[0]  # log_<civ>_<seed>_<session>.jsonl
    files = [f for f in files if os.path.basename(f).startswith(f"log_{game}_")]
    agg, per_turn = collections.defaultdict(list), collections.defaultdict(float)
    for path in files:
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                if d.get("type") != "tool_call" or d.get("duration_ms") is None:
                    continue
                label = label_of(d.get("tool", "?"), d.get("params") or {})
                agg[label].append(d["duration_ms"])
                per_turn[d.get("turn")] += d["duration_ms"]
    total = sum(sum(v) for v in agg.values()) or 1
    turns = [t for t in per_turn if isinstance(t, int)]
    span = f"T{min(turns)}-T{max(turns)}" if turns else "?"
    n = sum(len(v) for v in agg.values())
    print(f"SERVER  {game}: {len(files)} session log(s), {n} calls, {span}, {total / 1000:.0f}s server time"
          f" ({total / 1000 / max(len(turns), 1):.1f}s/turn)")
    print(f"  {'call':28s}{'calls':>7s}{'share':>7s}{'total s':>9s}{'mean ms':>9s}{'p95 ms':>8s}{'max ms':>8s}")
    for label, v in sorted(agg.items(), key=lambda kv: -sum(kv[1]))[:top]:
        v.sort()
        print(f"  {label:28s}{len(v):7d}{100 * sum(v) / total:6.1f}%{sum(v) / 1000:9.1f}"
              f"{sum(v) / len(v):9.0f}{v[int(0.95 * (len(v) - 1))]:8.0f}{v[-1]:8.0f}")


def bridge_report(base, reset=False):
    try:
        print(urllib.request.urlopen(base + "/perf" + ("?reset=1" if reset else ""), timeout=10).read().decode())
    except Exception as e:
        print(f"bridge counters unavailable ({e}); restart bridge.py to get /perf")
