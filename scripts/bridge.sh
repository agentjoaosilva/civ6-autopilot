#!/bin/sh
# scripts/bridge.sh start|run|stop|restart|status|log
#
#   start    start the bridge in the background and wait until it answers (log: <runtime folder>/bridge.log)
#   run      run it in the foreground (for an agent's background task or a terminal of its own)
#   stop     stop it (POST /shutdown, else end its process tree)
#   status   whether it answers, its process id and the end of its log
#
# The bridge lives as long as the terminal or agent session that started it: agent apps end a
# session's processes with the session. Start it again when ./t can't connect. Settings: .env.
D=$(cd "$(dirname "$0")/.." && pwd)
. "$D/scripts/env.sh"
VAR=$(envget CIV6_VAR_DIR)
VAR=$(abspath "${VAR:-var}")
HOST=$(envget CIV6_BRIDGE_HOST)
PORT=$(envget CIV6_BRIDGE_PORT)
URL="http://${HOST:-127.0.0.1}:${PORT:-8765}"
LOG="$VAR/bridge.log"
PIDFILE="$VAR/bridge.pid"

up() {  # the bridge answers on its URL
  "$PY" -I -c "import sys, urllib.request; urllib.request.urlopen(sys.argv[1] + '/perf', timeout=5)" "$URL" 2>/dev/null
}

is_bridge_pid() {  # the process is still a Python (not a reused process id)
  if command -v tasklist >/dev/null 2>&1; then
    tasklist //FI "PID eq $1" //NH 2>/dev/null | grep -qi python
  else
    ps -p "$1" -o comm= 2>/dev/null | grep -qi python
  fi
}

start() {
  if up; then echo "bridge already running on $URL"; return 0; fi
  mkdir -p "$VAR"
  if [ -f "$LOG" ]; then mv -f "$LOG" "$VAR/bridge.prev.log"; fi
  nohup "$PY" -I "$D/bridge.py" < /dev/null > "$LOG" 2>&1 &
  child=$!
  i=0
  while [ "$i" -lt 60 ]; do
    sleep 1
    i=$((i + 1))
    if grep -q "bridge ready" "$LOG" 2>/dev/null && up; then
      echo "bridge ready on $URL (log: $LOG)"
      return 0
    fi
    if ! kill -0 "$child" 2>/dev/null; then
      echo "the bridge exited while starting:"
      tail -n 20 "$LOG"
      return 1
    fi
  done
  echo "the bridge is not answering after 60 s: see $LOG"
  return 1
}

stop() {
  if up; then
    "$PY" -I -c "import sys, urllib.request; urllib.request.urlopen(urllib.request.Request(sys.argv[1] + '/shutdown', data=b''), timeout=10)" "$URL" >/dev/null 2>&1
    i=0
    while [ "$i" -lt 15 ] && up; do sleep 1; i=$((i + 1)); done
  fi
  if [ -f "$PIDFILE" ]; then  # still running, or it died without cleaning up
    pid=$(cat "$PIDFILE")
    if is_bridge_pid "$pid"; then
      if command -v taskkill >/dev/null 2>&1; then
        taskkill //PID "$pid" //T //F >/dev/null 2>&1
      else
        kill "$pid" 2>/dev/null
      fi
    fi
    rm -f "$PIDFILE"
  fi
  if up; then echo "something still answers on $URL"; return 1; fi
  echo "bridge stopped"
}

status() {
  if up; then echo "bridge running on $URL"; else echo "bridge not answering on $URL"; fi
  if [ -f "$PIDFILE" ]; then echo "process id $(cat "$PIDFILE")"; fi
  if [ -f "$LOG" ]; then echo "--- $LOG"; tail -n 5 "$LOG"; fi
}

case "$1" in
  start) start ;;
  run) mkdir -p "$VAR"; exec "$PY" -I "$D/bridge.py" ;;
  stop) stop ;;
  restart) stop && start ;;
  status) status ;;
  log) tail -n 40 "$LOG" ;;
  *) sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//'; exit 2 ;;
esac
