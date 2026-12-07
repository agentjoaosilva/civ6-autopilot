#!/bin/bash
# siege.sh X Y "id x y"... : every listed unit fires at (X,Y) if it can, else moves to its tile.
# A melee unit below SIEGE_MIN_HP (default 40) holds instead of attacking (rule 13: never suicide a
# unit) and walks back to RALLY="x y" when set (a wounded unit left in reach of the city was killed).
# Siege units count by their bombard strength. A support unit (strength 0) only moves to its tile. The rest keep attacking: at a 70 HP gate the siege stalled, and the city healed and built walls.
CIV="$(dirname "$0")/../civ"
X=$1; Y=$2; shift 2
MIN=${SIEGE_MIN_HP:-40}
# a city with no walls and little HP left falls to the first melee attack: melee goes first, so no
# ranged shot is spent on a city one attack takes (SIEGE_CAPTURE_HP, default 40)
c=$("$CIV" run_lua "{\"code\":\"local c=CityManager.GetCityAt($X,$Y) if c then local d=c:GetDistricts():GetDistrict(GameInfo.Districts['DISTRICT_CITY_CENTER'].Index) print('C|'..(d:GetMaxDamage(DefenseTypes.DISTRICT_OUTER)-d:GetDamage(DefenseTypes.DISTRICT_OUTER))..'|'..(d:GetMaxDamage(DefenseTypes.DISTRICT_GARRISON)-d:GetDamage(DefenseTypes.DISTRICT_GARRISON))) end\"}" 2>/dev/null | grep -oE 'C\|[0-9]+\|[0-9]+')
IFS='|' read -r _ cwalls chp <<< "$c"
if [ "${cwalls:-1}" = 0 ] && [ "${chp:-999}" -le "${SIEGE_CAPTURE_HP:-40}" ]; then
  first=(); rest=()
  for a in "$@"; do set -- $a
    r=$("$CIV" run_lua "{\"code\":\"local u=UnitManager.GetUnit(Game.GetLocalPlayer(),$1) if u then print('R|'..math.max(u:GetRangedCombat(),u:GetBombardCombat())..'|'..u:GetCombat()) end\"}" 2>/dev/null | grep -oE 'R\|[0-9]+\|[0-9]+')
    case "$r" in "R|0|0"|"") rest+=("$a");; R\|0\|*) first+=("$a");; *) rest+=("$a");; esac
  done
  set -- "${first[@]}" "${rest[@]}"
fi
for a in "$@"; do set -- $a
  hp=$("$CIV" run_lua "{\"code\":\"local u=UnitManager.GetUnit(Game.GetLocalPlayer(),$1) if u then print('HP|'..(u:GetMaxDamage()-u:GetDamage())..'|'..math.max(u:GetRangedCombat(),u:GetBombardCombat())..'|'..u:GetCombat()..'|'..Map.GetPlotDistance(u:GetX(),u:GetY(),$X,$Y)) end\"}" 2>/dev/null | grep -oE 'HP\|[0-9]+\|[0-9]+\|[0-9]+\|[0-9]+')
  [ -z "$hp" ] && { echo "$1: gone"; continue; }
  IFS='|' read -r _ h rs cs dist <<< "$hp"
  if [ "$rs" = 0 ] && [ "$h" -lt "$MIN" ]; then
    if [ -n "$RALLY" ]; then set -- $1 $RALLY
      # the rally tile is often taken by another unit of the same class: then a tile next to it
      for d in "0 0" "1 0" "-1 0" "0 1" "0 -1" "1 1" "-1 1" "1 -1" "-1 -1"; do set -- $1 $2 $3 $d
        o=$("$CIV" unit_action "{\"unit_id\":$1,\"action\":\"move\",\"target_x\":$(( $2 + $4 )),\"target_y\":$(( $3 + $5 ))}" | tail -1)
        set -- $1 $2 $3
        case "$o" in *STACKING*|*BLOCKED*|*IMPASSABLE*) continue;; esac
        break
      done
      echo "$1 falls back ($h HP): $(echo "$o" | cut -c1-60)"
    else echo "$1 holds: $h HP"; fi
    continue
  fi
  # a support unit (Siege Tower, Battering Ram: strength 0) only moves: its "attack" hits for nothing
  [ "$rs" = 0 ] && [ "$cs" = 0 ] && { "$CIV" unit_action "{\"unit_id\":$1,\"action\":\"move\",\"target_x\":$2,\"target_y\":$3}" | tail -1 | cut -c1-70; continue; }
  # melee hits intact walls only with a Siege Tower on its tile: without one, two units fell to under
  # 20 HP against full walls in a turn
  if [ "$rs" = 0 ] && [ "$cs" != 0 ]; then
    w=$("$CIV" run_lua "{\"code\":\"local u=UnitManager.GetUnit(Game.GetLocalPlayer(),$1) local t=0 for _,o in ipairs(Units.GetUnitsInPlot(Map.GetPlot(u:GetX(),u:GetY()))) do local i=GameInfo.Units[o:GetType()] if i and i.FormationClass=='FORMATION_CLASS_SUPPORT' then t=1 end end local c=CityManager.GetCityAt($X,$Y) local w=0 if c then local d=c:GetDistricts():GetDistrict(GameInfo.Districts['DISTRICT_CITY_CENTER'].Index) w=d:GetMaxDamage(DefenseTypes.DISTRICT_OUTER)-d:GetDamage(DefenseTypes.DISTRICT_OUTER) end print('W|'..w..'|'..t)\"}" 2>/dev/null | grep -oE 'W\|[0-9]+\|[01]')
    IFS='|' read -r _ walls tower <<< "$w"
    [ "${walls:-0}" -gt 0 ] && [ "$tower" != 1 ] && [ "$dist" -le 1 ] && { echo "$1 waits: walls $walls, no Siege Tower"; continue; }
  fi
  # melee attacks only from next to the city: an attack order from further off walks the unit there
  # by any path, and two melee units wandered away while the city sat at 7 HP
  [ "$rs" = 0 ] && [ "$dist" -gt 1 ] && { "$CIV" unit_action "{\"unit_id\":$1,\"action\":\"move\",\"target_x\":$2,\"target_y\":$3}" | tail -1 | cut -c1-70; continue; }
  o=$("$CIV" unit_action "{\"unit_id\":$1,\"action\":\"attack\",\"target_x\":$X,\"target_y\":$Y}" 2>&1 | grep -E "RANGE_ATTACK|MELEE_ATTACK" | cut -c1-130)
  if [ -n "$o" ]; then echo "$1 fired: $o"; else "$CIV" unit_action "{\"unit_id\":$1,\"action\":\"move\",\"target_x\":$2,\"target_y\":$3}" | tail -1 | cut -c1-70; fi
done
