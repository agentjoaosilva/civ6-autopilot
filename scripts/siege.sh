#!/bin/bash
# siege.sh X Y "id x y"... : every listed unit fires at (X,Y) if it can, else moves to its tile.
# A melee unit below SIEGE_MIN_HP (default 40) holds instead of attacking (rule 13: never suicide a
# unit) and walks back to RALLY="x y" when set (a wounded unit left in reach of the city was killed).
# A support unit (strength 0) only moves to its tile. The rest keep attacking: at a 70 HP gate the siege stalled, and the city healed and built walls.
CIV="$(dirname "$0")/../civ"
X=$1; Y=$2; shift 2
MIN=${SIEGE_MIN_HP:-40}
for a in "$@"; do set -- $a
  hp=$("$CIV" run_lua "{\"code\":\"local u=UnitManager.GetUnit(Game.GetLocalPlayer(),$1) if u then print('HP|'..(u:GetMaxDamage()-u:GetDamage())..'|'..u:GetRangedCombat()..'|'..u:GetCombat()..'|'..Map.GetPlotDistance(u:GetX(),u:GetY(),$X,$Y)) end\"}" 2>/dev/null | grep -oE 'HP\|[0-9]+\|[0-9]+\|[0-9]+\|[0-9]+')
  [ -z "$hp" ] && { echo "$1: gone"; continue; }
  IFS='|' read -r _ h rs cs dist <<< "$hp"
  if [ "$rs" = 0 ] && [ "$h" -lt "$MIN" ]; then
    if [ -n "$RALLY" ]; then set -- $1 $RALLY
      echo "$1 falls back ($h HP): $("$CIV" unit_action "{\"unit_id\":$1,\"action\":\"move\",\"target_x\":$2,\"target_y\":$3}" | tail -1 | cut -c1-60)"
    else echo "$1 holds: $h HP"; fi
    continue
  fi
  # a support unit (Siege Tower, Battering Ram: strength 0) only moves: its "attack" hits for nothing
  [ "$rs" = 0 ] && [ "$cs" = 0 ] && { "$CIV" unit_action "{\"unit_id\":$1,\"action\":\"move\",\"target_x\":$2,\"target_y\":$3}" | tail -1 | cut -c1-70; continue; }
  # melee attacks only from next to the city: an attack order from further off walks the unit there
  # by any path, and two melee units wandered away while the city sat at 7 HP
  [ "$rs" = 0 ] && [ "$dist" -gt 1 ] && { "$CIV" unit_action "{\"unit_id\":$1,\"action\":\"move\",\"target_x\":$2,\"target_y\":$3}" | tail -1 | cut -c1-70; continue; }
  o=$("$CIV" unit_action "{\"unit_id\":$1,\"action\":\"attack\",\"target_x\":$X,\"target_y\":$Y}" 2>&1 | grep -E "RANGE_ATTACK|MELEE_ATTACK" | cut -c1-130)
  if [ -n "$o" ]; then echo "$1 fired: $o"; else "$CIV" unit_action "{\"unit_id\":$1,\"action\":\"move\",\"target_x\":$2,\"target_y\":$3}" | tail -1 | cut -c1-70; fi
done
