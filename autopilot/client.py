"""HTTP calls to the bridge (bridge.py). Every call is timed and charged to the running perf phase."""
import json
import time
import urllib.request

from . import config, perf

BASE = config.BRIDGE_URL
_END = '; print("---END---")'


def post(path, tool, args=None, timeout=None, label=None, read=None):
    """POST one tool call and return its text. `label` names it in perf records; `read` marks calls
    that change nothing (default: tools named get_*)."""
    body = json.dumps({"tool": tool, "args": args or {}}).encode()
    req = urllib.request.Request(BASE + path, data=body, headers={"Content-Type": "application/json"})
    t0, out = time.perf_counter(), ""
    try:
        out = urllib.request.urlopen(req, timeout=timeout or config.CALL_TIMEOUT).read().decode()
        return out
    finally:
        perf.call_done(label or perf.label_of(tool, args), args, time.perf_counter() - t0, len(out),
                       tool.startswith("get_") if read is None else read)


def call(tool, args=None):
    """A game command through the bridge's lock (one command at a time)."""
    return post("/call", tool, args)


def urgent(tool, args=None, timeout=None):
    """Lock-free call, for safe reads and unsticking while a long end_turn holds the lock."""
    return post("/urgent", tool, args, timeout or config.URGENT_TIMEOUT)


def lua(code, name, ctx="gamecore", locked=False, writes=False):
    """Run Lua in the game ('gamecore' or 'ingame'); `name` labels it in perf records as lua:name."""
    return post("/call" if locked else "/urgent", "run_lua", {"code": code + _END, "context": ctx},
                timeout=config.LUA_TIMEOUT, label="lua:" + name, read=not writes)
