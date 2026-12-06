# Sourced by ./t, ./civ and scripts/bridge.sh (with D set to the repo folder): reads settings from the
# environment or the settings file (CIV6_ENV_FILE, default .env), the way autopilot/config.py reads
# them, and picks the Python to run (PY).

abspath() {  # a path from the settings is relative to the repo folder; ~ is the home folder
  case $1 in
    "~"|"~/"*) printf '%s' "$HOME${1#\~}" ;;
    /*|[A-Za-z]:*) printf '%s' "$1" ;;
    *) printf '%s' "$D/$1" ;;
  esac
}

ENV_FILE=$(abspath "${CIV6_ENV_FILE:-.env}")

envget() {  # envget NAME: $NAME from the environment, else its last value in the settings file
  eval "v=\${$1:-}"
  if [ -z "$v" ] && [ -f "$ENV_FILE" ]; then
    # the value after NAME=, an optional `export ` prefix, a trailing comment on an unquoted value,
    # surrounding quotes
    v=$(sed -n "s/^[[:space:]]*\(export[[:space:]]\{1,\}\)\{0,1\}$1[[:space:]]*=[[:space:]]*//p" "$ENV_FILE" \
        | tail -n 1 \
        | sed "/^[\"']/!s/[[:space:]]\{1,\}#.*\$//; s/[[:space:]]*\$//; s/^\"\(.*\)\"\$/\1/; s/^'\(.*\)'\$/\1/")
  fi
  printf '%s' "$v"
}

# Python: CIV6_PYTHON, else civ6-mcp's virtual environment (it has mcp, starlette and uvicorn for the
# bridge, and civ_mcp for combat estimates), else this repo's .venv, else python3 or python on PATH.
PY=$(envget CIV6_PYTHON)
if [ -n "$PY" ]; then
  PY=$(abspath "$PY")
else
  MCP=$(envget CIV6_MCP_DIR)
  MCP=$(abspath "${MCP:-../civ6-mcp}")
  for c in "$MCP/.venv/Scripts/python.exe" "$MCP/.venv/bin/python" "$D/.venv/Scripts/python.exe" "$D/.venv/bin/python"; do
    if [ -x "$c" ]; then PY=$c; break; fi
  done
  if [ -z "$PY" ]; then PY=$(command -v python3 || command -v python); fi
fi
if [ -z "$PY" ]; then
  echo "no Python found: set CIV6_PYTHON in .env, or CIV6_MCP_DIR to a civ6-mcp checkout after \`uv sync\` there" >&2
  exit 1
fi
