"""HTTP bridge to the civ-mcp stdio server, so any shell or agent session can drive the game.

Endpoints:
  POST /call   {"tool":..., "args":{...}}  -> serialized through a lock (one game command at a time)
  POST /urgent {"tool":..., "args":{...}}  -> bypasses the lock (for dismiss_popup / read-only checks
                                              while a long end_turn is in flight)
  GET  /tools                              -> one-line list of tools
  GET  /schema?name=TOOL                   -> full description + input schema
  GET  /perf[?reset=1]                     -> call counts, time in the server and time waiting for the
                                              lock, per tool, since start (or reset); `t PERF bridge`
  POST /shutdown                           -> stop the bridge and the civ-mcp server

Start it with scripts/bridge.sh start (or: python -I bridge.py). Settings come from the environment
and .env (see .env.example): CIV6_BRIDGE_HOST, CIV6_BRIDGE_PORT, CIV6_MCP_DIR, CIV6_MCP_COMMAND,
CIV6_TOOL_TIMEOUT. CIV_MCP_* variables are passed through to the civ-mcp server.
"""
import asyncio
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # python -I leaves the script's folder out
from autopilot import config  # noqa: E402

import uvicorn  # noqa: E402
from mcp import ClientSession, StdioServerParameters  # noqa: E402
from mcp.client.stdio import get_default_environment, stdio_client  # noqa: E402
from starlette.applications import Starlette  # noqa: E402
from starlette.responses import PlainTextResponse  # noqa: E402
from starlette.routing import Route  # noqa: E402

PID_FILE = os.path.join(config.VAR_DIR, "bridge.pid")
S = {}
# per tool: [calls, seconds in the server, slowest, lock-free calls]; lock: [waits, seconds, longest]
STATS = {"since": time.time(), "tools": {}, "lock": [0, 0.0, 0.0]}


# MCP SDK 1 uses camelCase fields (inputSchema, isError); SDK 2 uses snake_case.
def _schema(tool):
    return getattr(tool, "input_schema", None) or getattr(tool, "inputSchema", None)


def _is_error(res):
    return bool(getattr(res, "is_error", None) or getattr(res, "isError", None))


async def tools(req):
    t = await S["s"].list_tools()
    out = []
    for x in t.tools:
        props = (_schema(x) or {}).get("properties", {})
        d = (x.description or "").strip().splitlines()
        out.append(f"{x.name}({', '.join(props)}): {d[0] if d else ''}")
    return PlainTextResponse("\n".join(out))


async def schema(req):
    name = req.query_params["name"]
    t = await S["s"].list_tools()
    for x in t.tools:
        if x.name == name:
            return PlainTextResponse((x.description or "") + "\n" + json.dumps(_schema(x), indent=1))
    return PlainTextResponse("not found")


def _label(body):
    """Unit and city actions by action (a move costs ~20x a fortify), Lua by context."""
    tool, args = body.get("tool", "?"), body.get("args") or {}
    if tool in ("unit_action", "city_action") and args.get("action"):
        return f"{tool}:{args['action']}"
    if tool == "run_lua":
        return f"run_lua:{args.get('context', 'gamecore')}"
    return tool


async def _do(body, urgent=False):
    t0 = time.perf_counter()
    try:
        res = await asyncio.wait_for(S["s"].call_tool(body["tool"], body.get("args", {})), timeout=config.TOOL_TIMEOUT)
        txt = "\n".join(getattr(c, "text", str(c)) for c in res.content)
        if _is_error(res):
            txt = "ERROR: " + txt
    except Exception as e:
        txt = f"EXCEPTION: {e!r}"
    secs = time.perf_counter() - t0
    t = STATS["tools"].setdefault(_label(body), [0, 0.0, 0.0, 0])
    t[0] += 1
    t[1] += secs
    t[2] = max(t[2], secs)
    t[3] += urgent
    return txt


async def call(req):
    body = await req.json()
    t0 = time.perf_counter()
    async with S["lock"]:
        waited = time.perf_counter() - t0
        lock = STATS["lock"]
        lock[0] += 1
        lock[1] += waited
        lock[2] = max(lock[2], waited)
        txt = await _do(body)
    return PlainTextResponse(txt)


async def urgent(req):
    body = await req.json()
    return PlainTextResponse(await _do(body, urgent=True))


async def perf(req):
    if req.query_params.get("reset"):
        STATS.update(since=time.time(), tools={}, lock=[0, 0.0, 0.0])
        return PlainTextResponse("bridge counters reset")
    up = max(time.time() - STATS["since"], 1e-9)
    rows = sorted(STATS["tools"].items(), key=lambda kv: -kv[1][1])
    busy = sum(v[1] for v in STATS["tools"].values())
    n, waited, longest = STATS["lock"]
    lines = [f"BRIDGE  {sum(v[0] for v in STATS['tools'].values())} calls in {up / 60:.0f} min, "
             f"{busy:.0f}s in the server ({100 * busy / up:.0f}% of the time)",
             f"  lock: {n} locked calls waited {waited:.1f}s in all (mean {1000 * waited / max(n, 1):.0f} ms, "
             f"longest {longest:.1f}s)",
             f"  {'tool':30s}{'calls':>7s}{'urgent':>8s}{'total s':>9s}{'mean ms':>9s}{'max s':>7s}"]
    for name, (c, s, m, u) in rows[:25]:
        lines.append(f"  {name:30s}{c:7d}{u:8d}{s:9.1f}{1000 * s / c:9.0f}{m:7.1f}")
    return PlainTextResponse("\n".join(lines))


async def shutdown(req):
    S["server"].should_exit = True
    return PlainTextResponse("bridge stopping")


async def main():
    command = config.mcp_command()
    # The SDK only inherits an allowlist of variables (PATH, APPDATA, ...); forward the server's
    # own CIV_MCP_* settings (e.g. CIV_MCP_FAST_END_TURN) from the bridge's environment and .env too.
    env = get_default_environment() | {k: v for k, v in os.environ.items() if k.startswith("CIV_MCP_")}
    cwd = config.MCP_DIR if os.path.isdir(config.MCP_DIR) else None
    params = StdioServerParameters(command=command[0], args=command[1:], cwd=cwd, env=env)
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            S["s"] = s
            S["lock"] = asyncio.Lock()
            app = Starlette(routes=[
                Route("/tools", tools), Route("/schema", schema), Route("/perf", perf),
                Route("/call", call, methods=["POST"]), Route("/urgent", urgent, methods=["POST"]),
                Route("/shutdown", shutdown, methods=["POST"]),
            ])
            cfg = uvicorn.Config(app, host=config.BRIDGE_HOST, port=config.BRIDGE_PORT, log_level="warning")
            S["server"] = uvicorn.Server(cfg)
            os.makedirs(config.VAR_DIR, exist_ok=True)
            with open(PID_FILE, "w") as f:
                f.write(str(os.getpid()))
            print(f"bridge ready on {config.BRIDGE_URL} (civ-mcp: {' '.join(command)})", flush=True)
            try:
                await S["server"].serve()
            finally:
                if os.path.exists(PID_FILE):
                    os.remove(PID_FILE)
    print("bridge stopped", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
