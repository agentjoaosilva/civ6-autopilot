"""Settings: the environment, then the repo's .env file (see .env.example), then the defaults below.

Real environment variables win over .env. Relative paths are relative to the repo root. This module
only uses the standard library, so bridge.py, t.py and c.py can all import it first.
"""
import os
import shlex

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _strip_quotes(value):
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
        return value[1:-1]
    return value


def load_env_file(path):
    """KEY=VALUE lines into os.environ, without overriding variables that are already set.
    Blank lines, comments (#) and an `export ` prefix are allowed."""
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        return
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip().removeprefix("export ").strip()
        value = value.strip()
        if value[:1] not in "'\"" and " #" in value:
            value = value.split(" #", 1)[0].rstrip()  # trailing comment on an unquoted value
        if key:
            os.environ.setdefault(key, _strip_quotes(value))


def _from_root(path):
    """A settings path: ~ is the home folder, a relative path is relative to the repo root."""
    path = os.path.expanduser(path)
    return os.path.normpath(path if os.path.isabs(path) else os.path.join(ROOT, path))


ENV_FILE = _from_root(os.environ.get("CIV6_ENV_FILE") or ".env")
load_env_file(ENV_FILE)


def _get(name, default):
    return os.environ.get(name) or default


def _path(name, default):
    return _from_root(_get(name, default))


# --- where things are
MCP_DIR = _path("CIV6_MCP_DIR", "../civ6-mcp")            # the civ6-mcp checkout
MCP_LOG_DIR = _path("CIV6_MCP_LOG_DIR", "~/.civ6-mcp")    # civ6-mcp's logs (PERF server reads them)
VAR_DIR = _path("CIV6_VAR_DIR", "var")                    # runtime files: memory, perf log, caches
STRATEGY_DIR = _path("CIV6_STRATEGY_DIR", "strategies")
STRATEGY = _get("CIV6_STRATEGY", "trajan")                # strategies/<name>.toml and <name>.md

# --- the bridge
BRIDGE_HOST = _get("CIV6_BRIDGE_HOST", "127.0.0.1")
BRIDGE_PORT = int(_get("CIV6_BRIDGE_PORT", "8765"))
BRIDGE_URL = f"http://{BRIDGE_HOST}:{BRIDGE_PORT}"
TOOL_TIMEOUT = float(_get("CIV6_TOOL_TIMEOUT", "900"))    # seconds one tool call may take in the bridge
CALL_TIMEOUT = float(_get("CIV6_CALL_TIMEOUT", "1500"))   # seconds a client waits for a locked call
URGENT_TIMEOUT = float(_get("CIV6_URGENT_TIMEOUT", "60"))  # seconds a client waits for a lock-free call
LUA_TIMEOUT = float(_get("CIV6_LUA_TIMEOUT", "120"))      # seconds a client waits for run_lua


def _split(command):
    """A command line into its arguments; on Windows backslashes stay and quotes are removed."""
    if os.name == "nt":
        return [_strip_quotes(a) for a in shlex.split(command, posix=False)]
    return shlex.split(command)


def mcp_command():
    """The command that starts the civ-mcp server over stdio: CIV6_MCP_COMMAND, else the civ-mcp
    executable in the civ6-mcp checkout's virtual environment."""
    command = os.environ.get("CIV6_MCP_COMMAND", "").strip()
    if command:
        # a bare path to the executable may contain spaces (its quotes are gone after .env parsing)
        exe = os.path.expanduser(command)
        return [exe] if os.path.isfile(exe) else _split(command)
    for exe in (os.path.join(MCP_DIR, ".venv", "Scripts", "civ-mcp.exe"),
                os.path.join(MCP_DIR, ".venv", "bin", "civ-mcp")):
        if os.path.exists(exe):
            return [exe]
    raise SystemExit(f"civ-mcp not found in {MCP_DIR}/.venv: set CIV6_MCP_DIR to the civ6-mcp checkout "
                     "(after `uv sync` there) or CIV6_MCP_COMMAND to the command that starts it")


def summary():
    """The effective settings, one per line (`t CONFIG`)."""
    rows = [("env file", ENV_FILE + ("" if os.path.exists(ENV_FILE) else "  (missing: defaults in use)")),
            ("strategy", f"{STRATEGY}  ({STRATEGY_DIR})"), ("bridge", BRIDGE_URL),
            ("civ6-mcp", MCP_DIR), ("civ6-mcp logs", MCP_LOG_DIR), ("runtime files", VAR_DIR)]
    return "\n".join(f"  {k:14s}{v}" for k, v in rows)
