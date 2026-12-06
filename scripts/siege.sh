#!/bin/bash
# siege.sh X Y "id x y"... : every listed unit fires at (X,Y) if it can, else moves to its tile
CIV="$(dirname "$0")/../civ"
X=$1; Y=$2; shift 2
for a in "$@"; do set -- $a
  o=$("$CIV" unit_action "{\"unit_id\":$1,\"action\":\"attack\",\"target_x\":$X,\"target_y\":$Y}" 2>&1 | grep -E "RANGE_ATTACK|MELEE_ATTACK" | cut -c1-130)
  if [ -n "$o" ]; then echo "$1 fired: $o"; else "$CIV" unit_action "{\"unit_id\":$1,\"action\":\"move\",\"target_x\":$2,\"target_y\":$3}" | tail -1 | cut -c1-70; fi
done
