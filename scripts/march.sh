#!/bin/bash
# march.sh "id x y" ... : move each listed unit toward its tile
CIV="$(dirname "$0")/../civ"
for a in "$@"; do set -- $a; "$CIV" unit_action "{\"unit_id\":$1,\"action\":\"move\",\"target_x\":$2,\"target_y\":$3}"|tail -1|cut -c1-90; done
