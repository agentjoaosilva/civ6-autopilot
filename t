#!/bin/sh
# The autopilot and batch runner: ./t CMD [CMD ...]   (./t HELP lists the commands)
D=$(cd "$(dirname "$0")" && pwd)
. "$D/scripts/env.sh"
exec "$PY" -I "$D/t.py" "$@"
