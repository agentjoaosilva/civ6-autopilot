"""Lua run in the game by the autopilot. `me` is the local player (Game.GetLocalPlayer() works in both
contexts).

Each snippet prints tagged lines (TAG|field|field) that its caller parses. The context to run it
in is given where it matters: 'gamecore' (game rules, the default) or 'ingame' (the UI state).
"""

# --- turn state
TURN = "print(Game.GetCurrentGameTurn())"
TURN_ACTIVE = ('local me=Game.GetLocalPlayer(); print("S|"..Game.GetCurrentGameTurn().."|"'
               '..tostring(Players[me]:IsTurnActive()))')
WATCHDOG = ('local me=Game.GetLocalPlayer(); print("STATE|"..Game.GetCurrentGameTurn().."|"'
            '..tostring(Players[me]:IsTurnActive()).."|"..tostring(UI.CanEndTurn()))')       # ingame
CAN_END_TURN = "print(tostring(UI.CanEndTurn()))"                                         # ingame
END_TURN = "UI.RequestAction(ActionTypes.ACTION_ENDTURN)"                                 # ingame
LEADER_SCREEN = ('local s="" for _,n in ipairs({"/InGame/LeaderScene","/InGame/DiplomacyActionView",'
                 '"/InGame/DiplomacyDealView"}) do local c=ContextPtr:LookUpControl(n) '
                 'if c and not c:IsHidden() then s="UP" end end print(s)')                # ingame
ACTIVE_PLAYERS = ('local o={} for p=0,62 do local pl=Players[p] if pl and pl:IsAlive() and pl:IsTurnActive() '
                  'then table.insert(o, p) end end print(table.concat(o, ","))')

# --- facts read once per pass: turn, era (0 = Ancient), the speed's cost multiplier (Online 50,
# Standard 100), Grand Master's Chapel (faith buys land units), the game's seed (a new game resets
# the autopilot's memory), the turn limit, the winning team (>= 0: the game is over), whether we
# are alive, how many living major civs we have not met (the victory watch can't see them), and our
# leader (the strategy names the leader it is for)
FACTS = '''
local me = Game.GetLocalPlayer()
local p = Players[me]
local sp = GameInfo.GameSpeeds[GameConfiguration.GetGameSpeedType()]
local b = GameInfo.Buildings["BUILDING_GOV_FAITH"]
local chapel = 0
for _, c in p:GetCities():Members() do if b and c:GetBuildings():HasBuilding(b.Index) then chapel = 1 end end
local win = -1
pcall(function() win = Game.GetWinningTeam() or -1 end)
local maxTurns = 0
pcall(function() maxTurns = Game.GetMaxTurns() or 0 end)
if maxTurns == 0 then maxTurns = GameConfiguration.GetValue("GAME_MAX_TURNS") or 0 end
local unmet = 0
pcall(function()
  local d = p:GetDiplomacy()
  for _, id in ipairs(PlayerManager.GetAliveMajorIDs()) do
    if id ~= me and not d:HasMet(id) then unmet = unmet + 1 end
  end
end)
print("FACTS|" .. Game.GetCurrentGameTurn() .. "|" .. Game.GetEras():GetCurrentEra() .. "|"
  .. (sp and sp.CostMultiplier or 100) .. "|" .. chapel .. "|"
  .. tostring(GameConfiguration.GetValue("GAME_SYNC_RANDOM_SEED") or "") .. "|"
  .. tostring(maxTurns) .. "|" .. tostring(win) .. "|" .. tostring(p:IsAlive()) .. "|" .. unmet .. "|"
  .. tostring(PlayerConfigurations[me]:GetLeaderTypeName() or "") .. "|" .. me)'''

WARS = ('local me=Game.GetLocalPlayer(); local d=Players[me]:GetDiplomacy(); local o={} '
        'for pid=0,62 do local p=Players[pid] '
        'if pid~=me and p and p:IsAlive() and p:IsMajor() and d:IsAtWarWith(pid) then '
        'table.insert(o, Locale.Lookup(PlayerConfigurations[pid]:GetCivilizationShortDescription())) end end '
        'print("WAR|"..table.concat(o, ","))')

# cities of every other living major civ (the front line)
FOREIGN_CITIES = ('local me=Game.GetLocalPlayer(); for pid=0,62 do local p=Players[pid] '
                  'if pid~=me and p and p:IsAlive() and p:IsMajor() then for _,c in p:GetCities():Members() do '
                  'print("FC|"..c:GetX().."|"..c:GetY()) end end end')

# diplomatic victory points of every living major civ (the World Congress votes against the leader),
# and which player we are; ingame only: in gamecore GetStats() has no GetDiplomaticVictoryPoints
DVP = ('print("ME|"..Game.GetLocalPlayer()) '
       'for pid=0,62 do local p=Players[pid] if p and p:IsAlive() and p:IsMajor() then '
       'local ok, v = pcall(function() return p:GetStats():GetDiplomaticVictoryPoints() end) '
       'print("DVP|"..pid.."|"..tostring(ok and v or -1)) end end')                         # ingame

# --- static game data (cached in var/)
PREREQS = ('for r in GameInfo.TechnologyPrereqs() do print("T|"..r.Technology.."|"..r.PrereqTech) end '
           'for r in GameInfo.CivicPrereqs() do print("C|"..r.Civic.."|"..r.PrereqCivic) end')
RESOLUTIONS = ('for r in GameInfo.Resolutions() do '
               'print("RES|"..r.ResolutionType.."|"..r.Hash.."|"..tostring(r.TargetKind)) end')
KNOWN = ('local p=Players[Game.GetLocalPlayer()]; local t=p:GetTechs(); local c=p:GetCulture() '
         'for r in GameInfo.Technologies() do if t:HasTech(r.Index) then print("H|"..r.TechnologyType) end end '
         'for r in GameInfo.Civics() do if c:HasCivic(r.Index) then print("H|"..r.CivicType) end end')

# policy cards: the gold a change would cost now (0 the turn a civic completes) and whether this turn's
# change was made, then each unlocked card the game marks obsolete (true, or ? when it can't tell).
# get_policies doesn't mark obsolete cards: it lists them as available, and shows them in their slots.
POLICY_STATE = ('local c=Players[Game.GetLocalPlayer()]:GetCulture() '
                'local function q(f) local ok,v=pcall(f) return ok and tostring(v) or "?" end '
                'print("CHANGE|"..q(function() return c:GetCostToUnlockPolicies() end).."|"'
                '..q(function() return c:PolicyChangeMade() end)) '
                'for p in GameInfo.Policies() do if c:IsPolicyUnlocked(p.Index) then '
                'local o=q(function() return c:IsPolicyObsolete(p.Hash) end) '
                'if o~="false" then print("OBS|"..p.PolicyType.."|"..o) end end end')  # ingame

# unit classes (gamedata.py): promotion class, domain, formation class, melee, ranged and bombard strength
UNITS = ('for r in GameInfo.Units() do print("U|"..r.UnitType.."|"..tostring(r.PromotionClass).."|"'
         '..r.Domain.."|"..tostring(r.FormationClass).."|"..r.Combat.."|"..r.RangedCombat.."|"..r.Bombard) end')

# --- units
FORMATIONS = ('local me=Game.GetLocalPlayer(); for _,u in Players[me]:GetUnits():Members() do '
              'print("F|"..u:GetID().."|"..u:GetFormationUnitCount()) end')                 # ingame


def link(civ_id, mil_id):
    """Put a civilian and a military unit on the same tile into one formation (ingame)."""
    return ('local me=Game.GetLocalPlayer(); local s=UnitManager.GetUnit(me,%d); local p={}; '
            'p[UnitCommandTypes.PARAM_UNIT_PLAYER]=me; p[UnitCommandTypes.PARAM_UNIT_ID]=%d; '
            'if UnitManager.CanStartCommand(s, UnitCommandTypes.ENTER_FORMATION, p) then '
            'UnitManager.RequestCommand(s, UnitCommandTypes.ENTER_FORMATION, p); print("LINKED") else print("NOLINK") end'
            % (civ_id, mil_id))


# Settlers and builders of barbarians and of civs at war with us (they are not in the threat list).
ENEMY_CIVILIANS = ("local id=Game.GetLocalPlayer(); local me=Players[id]:GetDiplomacy() for pid=0,63 do "
                   "local p=Players[pid] "
                   "if p and p:IsAlive() and pid~=id and (p:IsBarbarian() or me:IsAtWarWith(pid)) then "
                   "for _,u in p:GetUnits():Members() do local t=GameInfo.Units[u:GetType()].UnitType "
                   "if t=='UNIT_SETTLER' or t=='UNIT_BUILDER' then print('CIV|'..t..'|'..u:GetX()..'|'..u:GetY()) "
                   "end end end end")
# per city-state: the most envoys any other major civ has there, and 1 if we are its suzerain
CS_RIVALS = ('local me=Game.GetLocalPlayer(); for cs=0,62 do local p=Players[cs] if p and p:IsAlive() and not p:IsMajor() '
             'and not p:IsBarbarian() then local ok,inf=pcall(function() return p:GetInfluence() end) if ok and inf then '
             'local best=0 for m=0,62 do local q=Players[m] if m~=me and q and q:IsAlive() and q:IsMajor() then '
             'local n=inf:GetTokensReceived(m) or 0 if n>best then best=n end end end '
             'print("CSR|"..cs.."|"..best.."|"..(inf:GetSuzerain()==me and 1 or 0)) end end end')

# revealed passable land tiles next to unrevealed land: where a scout still finds something
FRONTIER = ('local v=PlayersVisibility[Game.GetLocalPlayer()]; for i=0,Map.GetPlotCount()-1 do '
            'local p=Map.GetPlotByIndex(i); if not p:IsWater() and not v:IsRevealed(p:GetX(),p:GetY()) then '
            'for _,q in ipairs(Map.GetAdjacentPlots(p:GetX(),p:GetY())) do if q and not q:IsWater() and '
            'not q:IsImpassable() and v:IsRevealed(q:GetX(),q:GetY()) then '
            'print("FR|"..q:GetX().."|"..q:GetY()); break end end end end')

# revealed water tiles next to unrevealed tiles: where an exploring ship still finds something
# polar ice is water a ship can't enter: a Caravel kept steering for it and never moved
FRONTIER_SEA = ('local v=PlayersVisibility[Game.GetLocalPlayer()]; for i=0,Map.GetPlotCount()-1 do '
                'local p=Map.GetPlotByIndex(i); if p:IsWater() and not p:IsImpassable() and v:IsRevealed(p:GetX(),p:GetY()) then '
                'for _,q in ipairs(Map.GetAdjacentPlots(p:GetX(),p:GetY())) do if q and '
                'not v:IsRevealed(q:GetX(),q:GetY()) then print("FR|"..p:GetX().."|"..p:GetY()); break end end end end')

CAMPS = ('local c=GameInfo.Improvements["IMPROVEMENT_BARBARIAN_CAMP"].Index; local v=PlayersVisibility[Game.GetLocalPlayer()]; '
         'for i=0,Map.GetPlotCount()-1 do local p=Map.GetPlotByIndex(i); if p:GetImprovementType()==c and '
         'v:IsRevealed(p:GetX(),p:GetY()) then print("CAMP|"..p:GetX().."|"..p:GetY()) end end')

# --- builders: sea resources get_builder_tasks leaves out, and filler jobs for idle builders
SEA = '''
local me = Game.GetLocalPlayer()
for _,c in Players[me]:GetCities():Members() do
  for dx=-3,3 do for dy=-3,3 do
    local q=Map.GetPlotXYWithRangeCheck(c:GetX(),c:GetY(),dx,dy,3)
    if q and q:IsWater() and q:GetOwner()==me and q:GetImprovementType()<0 and q:GetResourceType()>=0 then
      local rt=GameInfo.Resources[q:GetResourceType()].ResourceType
      if rt=="RESOURCE_FISH" or rt=="RESOURCE_CRABS" or rt=="RESOURCE_WHALES" or rt=="RESOURCE_PEARLS"
         or rt=="RESOURCE_TURTLES" or rt=="RESOURCE_AMBER" then print("SEA|"..q:GetX().."|"..q:GetY()) end
    end
  end end
end'''

_FILL = '''
local me = Game.GetLocalPlayer()
local out = {}
for _, pos in ipairs({%s}) do
  local best, bd = nil, 99
  for dx = -4, 4 do for dy = -4, 4 do
    local p = Map.GetPlot(pos[1] + dx, pos[2] + dy)
    if p and p:GetOwner() == me and p:GetImprovementType() < 0 and p:GetDistrictType() < 0
       and not p:IsWater() and not p:IsCity() then
      local d = Map.GetPlotDistance(pos[1], pos[2], p:GetX(), p:GetY())
      if d < bd then
        for _, imp in ipairs({"IMPROVEMENT_MINE", "IMPROVEMENT_FARM", "IMPROVEMENT_LUMBER_MILL", "IMPROVEMENT_CAMP",
                              "IMPROVEMENT_PASTURE", "IMPROVEMENT_PLANTATION", "IMPROVEMENT_QUARRY"}) do
          local r = GameInfo.Improvements[imp]
          if r and ImprovementBuilder.CanHaveImprovement(p, r.Index, me) then
            if not (imp == "IMPROVEMENT_MINE" and not p:IsHills() and p:GetResourceType() < 0) then
              best, bd = p:GetX() .. "|" .. p:GetY() .. "|" .. imp, d
              break
            end
          end
        end
      end
    end
  end end
  table.insert(out, (best or "none"))
end
print("FILL|" .. table.concat(out, ";"))'''


def filler(positions):
    """For each builder position, the nearest bare owned land tile and an improvement it can take."""
    return _FILL % ",".join(f"{{{x},{y}}}" for x, y in positions)


# --- World Congress (ingame): a session opened during the end turn
CONGRESS_IN_SESSION = ('local wc = Game.GetWorldCongress() '
                       'print((wc and wc:IsInSession()) and "SS|open" or "SS|none")')  # ingame

SPECIAL_SESSION = r'''
local me = Game.GetLocalPlayer()
local wc = Game.GetWorldCongress()
if not wc or not wc:IsInSession() then print("SS|none") return end
local ress = wc:GetResolutions()
if ress and #ress > 0 then print("SS|regular") return end
local props = wc:GetProposals(me)
local list = props and props.Proposals or {}
local favor = Players[me]:GetFavor()
local costs = wc:GetVotesandFavorCost()
for _, p in ipairs(list) do
  local n, dir = 1, 1
  if p.Target == me then
    dir = -1
    for k = 5, 1, -1 do if costs[k] and costs[k] <= favor then n = k break end end
  end
  local k = {}
  k[PlayerOperations.PARAM_PLAYER_ONE] = p.Sender
  k[PlayerOperations.PARAM_PLAYER_TWO] = p.Target
  k[PlayerOperations.PARAM_WORLD_CONGRESS_VOTES] = n * dir
  UI.RequestPlayerOperation(me, PlayerOperations.WORLD_CONGRESS_DISCUSSION_VOTE, k)
  print("SS|vote|" .. tostring(p.TypeName) .. "|sender " .. tostring(p.Sender) .. "|target " .. tostring(p.Target) .. "|" .. (n * dir))
end
for _, nm in ipairs({"/InGame/WorldCongressIntro", "/InGame/WorldCongressPopup"}) do
  local c = ContextPtr:LookUpControl(nm); if c then c:SetHide(true) end end
UI.RequestPlayerOperation(me, PlayerOperations.WORLD_CONGRESS_SUBMIT_TURN, {})
UI.RequestAction(ActionTypes.ACTION_ENDTURN)
local em = wc:GetEmergencies(me); local ne = em and em.Proposals and #em.Proposals or -1
local ei = Game.GetEmergencyManager():GetEmergencyInfoTable(me); local ninfo = ei and #ei or -1
print("SS|submitted|" .. #list .. "|emergencies " .. ne .. "|info " .. ninfo)'''

_REGULAR_SESSION = r'''
-- A regular session already open (queued votes can no longer fire): one free vote per resolution,
-- option A with us or a gold/trade choice as the target; on Diplomatic Victory, option B against
-- the rival with the most diplomatic victory points, with as many votes as Favor allows.
local me = Game.GetLocalPlayer()
local leader, maxVotes = %d, %d
local wc = Game.GetWorldCongress()
if not wc or not wc:IsInSession() then print("RS|none") return end
local diplo = GameInfo.Resolutions["WC_RES_DIPLOVICTORY"]
local favor = Players[me]:GetFavor()
local costs = wc:GetVotesandFavorCost()
for _, r in ipairs(wc:GetResolutions() or {}) do
  local idx, option, votes = 0, 1, 1
  local isDiplo = diplo and r.Type == diplo.Hash and leader >= 0
  for i, t in ipairs(r.PossibleTargets or {}) do
    local st = tostring(t)
    if isDiplo then
      if tonumber(t) == leader then idx = i - 1 option = 2 break end
      if tonumber(t) == me then idx = i - 1 end
    elseif (r.TargetType == "PlayerType" and t == me) or st:find("GOLD") or st:find("COMMERCIAL") or st:find("TRADE") then
      idx = i - 1 break
    end
  end
  if isDiplo and option == 2 then
    for v = maxVotes, 2, -1 do if costs[v - 1] and costs[v - 1] <= favor then votes = v favor = favor - costs[v - 1] break end end
  end
  local k = {}
  k[PlayerOperations.PARAM_RESOLUTION_TYPE] = r.Type
  k[PlayerOperations.PARAM_WORLD_CONGRESS_VOTES] = votes
  k[PlayerOperations.PARAM_RESOLUTION_OPTION] = option
  k[PlayerOperations.PARAM_RESOLUTION_SELECTION] = idx
  UI.RequestPlayerOperation(me, PlayerOperations.WORLD_CONGRESS_RESOLUTION_VOTE, k)
  print("RS|vote|" .. tostring(r.Type) .. "|option " .. option .. "|target " .. idx .. "|votes " .. votes)
end
for _, nm in ipairs({"/InGame/WorldCongressIntro", "/InGame/WorldCongressPopup"}) do
  local c = ContextPtr:LookUpControl(nm); if c then c:SetHide(true) end end
UI.RequestPlayerOperation(me, PlayerOperations.WORLD_CONGRESS_SUBMIT_TURN, {})
UI.RequestAction(ActionTypes.ACTION_ENDTURN)
print("RS|submitted")'''


def regular_session(leader=-1, max_votes=1):
    return _REGULAR_SESSION % (leader, max_votes)
