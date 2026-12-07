# Civ6 playbook

Rules and lessons for playing Civ6 through civ-mcp and this repo's autopilot (`t`), whatever the strategy. **User rules** are standing instructions from the user. Everything else is strategy and lessons from play.

The active strategy adds the plan: `strategies/<name>.md` for the player and `strategies/<name>.toml` for the autopilot. It is set by `CIV6_STRATEGY` in `.env`; the default is `trajan`, and `./t CONFIG` shows which one is active. Read this file and the active strategy's plan at the start of every session.

**How to write entries** (user feedback):
- Every entry must hold for any game: write the lesson, not the story. No turn numbers, no names of one game's rivals, no record of single deals. A short clause of evidence from a past game is fine.
- Give turn counts at **Online** speed, the fastest (see Pace).
- A lesson that holds for any strategy goes here, in the section it belongs to. A lesson about one plan goes in that strategy's file.

Numbers come from the live game database (Gathering Storm, all leader packs, UI-only mods), read with `run_lua`.

## Goal
- **Win before the turn limit** with the active strategy's victory.
- **Know every rival and every victory track.** Meet every civ early, and stop any civ that gets close to winning. All three games so far were lost to a rival's victory. Games 1 (Science) and 2 (Diplomacy, won by a civ met only near the end) were lost to victories nobody was watching. Game 3 (Science) was lost to one seen about 40 turns ahead and set aside while the rival had 0 points. Plan the counter as soon as a threat shows (see Every 5 turns).
- **Spend what you earn.** Gold, faith and Favor in the bank win nothing: all three games ended with thousands unspent.
- Aim for Golden Ages. Play turns until the user says stop.

## Pace: Online speed
- An Online game has a 250-turn limit (Standard: 500).
- Techs, civics, production and gold purchases cost half of Standard. **Production and gold costs in this playbook and the strategy files are Online values.**
- Per-turn yields are not scaled, so each turn and each point of gold counts about double compared with Standard.
- **A world era lasts about 30 turns.** In game 2 (Prince) the Classical era began around T30, Medieval T60, Renaissance T90, Industrial T120, Modern T150, Atomic T175, Information T195 and Future T225. The strategies' phases use these turns.
- Bonuses the database marks as speed-scaled are halved too, such as Native Conquest gold. Game text ending in "(on Standard Speed)" quotes the Standard amount.
- Diplomatic timers in the database: friendship, alliances and denouncements last 30 turns; peace and war last at least 10 turns. It's unclear whether they scale with speed, so go by what `get_diplomacy` offers.

## User rules
**Civilians**

1. **Protect builders and settlers.** Pull them back when a hostile unit is within 2 tiles. Never walk them into danger. Protection must not turn into idling: when a threat pins them, remove the threat (rule 9).
2. **Settlers matter.** Keep expanding while good sites exist, and never leave a settler idle. Escort each one in a formation with a healthy melee unit, and hold it only until the escort arrives.
3. **Idle builders are a liability.** Spend every charge.
4. **Capture lone settlers and builders**, barbarian or enemy, by moving a military unit onto them. It wins back earlier losses.

**Economy**

5. **Never sell luxury or strategic resources** to other civs. Refuse every deal that asks for any of our resources.
6. **Buy missing luxuries for a lump sum of gold, never gold per turn.** Find the cheapest seller the Quick Deals way (below).
7. **Keep every policy slot filled.**
8. **Aim for a Golden Age** (see Era score).

**Military**

9. **Destroy barbarian camps.** Left alone, they keep spawning and will overwhelm you.
10. **Every city center holds a combat unit, preferably ranged, and the city shoots every turn** at any enemy in range, barbarians included. A ranged unit in the city attacks every turn from safety; melee units stand next to the city.
11. **Troops on standby stay grouped next to a city.** No idle units in open fields. **Idle units are fortified**, in a city or beside it: the autopilot fortifies every full-move unit it gives no order to.
12. **Fight in formations.** Units next to each other support each other: gather, then attack together, never one by one. Never lead with a strong unit alone, least of all in a siege, and never leave a strong unit idle.
13. **Never suicide a unit for a kill.** Letting them attack you is often better: a fortified unit is very strong.
14. **When one of our cities is attacked, kill the enemy's siege units first.** They do the most damage to walls and buildings.
15. **Tell barbarians from enemy civ units.** Barbarians attack everyone: let them wear an enemy down, then take its city.
16. **Finish a civ off:** once its capital is secured, take its remaining cities.
17. **During an Emergency, units' stats change.** Expect the enemy to hit harder than listed, and fight defensively while it lasts.
18. **In a breather, take a defensive stance:** a formation along the border, let the enemy come to us, and use the time to check the cities and repair damage.

**How to play**

19. **Play strategically, not as an autopilot mechanic.** The autopilot only does the routine work. Most of each session goes to decisions:
    - Every 5 turns, run the review in "Every 5 turns" below.
    - Write a plan for each era (cities to found, districts, wonders, techs and civics, who to befriend, contain or attack) and check progress against it.
    - Spend gold and faith every turn on what moves the plan forward. Use Great People as soon as they appear.
    - Once a rival leads any victory track, act on it: war, spies, World Congress votes or alliances.
    - Fix autopilot bugs only when they cost us something. Don't let bug fixing crowd out strategy.
20. **Keep the user posted** on major decisions: one line per batch of turns, plus anything that needs their decision.
21. **Read the game state.** When the autopilot stops or a notification looks final, check that the game is still on before playing further.
22. **Vote in every World Congress session**, including Special (emergency) Sessions.
23. **Always `dismiss_popup`** when a turn is slow or stalls, then retry. Never do it while AI diplomacy is open.

A strategy file may add user rules that hold only for its plan.

### Rule details
- **Escorts:**
  - The escort must be a healthy melee unit, not a siege or campaign unit. A barbarian spearman once captured a settler escorted by a slinger.
  - A ranged escort must never attack: in a formation it melee-attacks and drags the settler along.
  - A melee escort may attack an **isolated** enemy next to it (user rule) when the odds are high: no other hostile within 2 tiles of the target, and the estimate leaves the escort with 70+ HP (`escort_strike_min_hp`). Otherwise it holds.
  - An escort that leaves the stack, to fight or to garrison, exposes the settler, and a lone settler next to barbarians is captured the same turn. Most lost civilians were lost this way.
  - A formation can't enter a city tile that already holds a military unit.
  - Link them with Lua in the ingame context: `UnitManager.RequestCommand(settler, UnitCommandTypes.ENTER_FORMATION, {PARAM_UNIT_PLAYER=me, PARAM_UNIT_ID=mil})`. Check with `u:GetFormationUnitCount()`.
- **Garrisons:**
  - Never empty a threatened city's tile. A city was razed the turn its only warrior moved out. Buy the defender in another city instead.
  - Coastal cities need walls early, because barbarian galleys raid.
  - A purchase can be blocked by a unit standing on the city tile: move that unit off first.
  - **Ranged units inside the walls, melee beside them** (rule 10). Keep at least one ranged unit per city: the autopilot trains ranged units first until it has one per city, and walks a free ranged unit up to any city held by a melee unit. To fix one by hand, step the melee unit out and buy the ranged unit in the city. A game reached the Renaissance with melee units in 6 of 11 city centers.
  - **Rotate the wounded** (user rule): a wounded unit next to a city whose garrison is a healthy unit of the same kind trades places with it, so it heals inside and the fresh unit holds the field. An archer left wounded outside a city with a full-health archer in it was lost. A ranged unit next to a city held by a melee unit swaps in as well, wounded or not (rule 10). The autopilot swaps at 60 HP or less (`swap_wounded_hp`).
- **Builders:** a builder sent to farm next to barbarians was lost. Clear the nearest camps before improving outlying tiles, and build or buy defenders before civilians when barbarians are near. With no resource task left, builders improve the nearest bare tile we own (farm, mine, lumber mill).
- **Captures:** kill a civilian's guard first, then step on it; never shoot it. Great Generals and other Great People can't be captured: a lone one can only be killed.
- **Standby:** rule 10 keeps a unit in every city, so Retainers (+1 Amenity in garrisoned cities) is worth a slot until Mass Media makes it obsolete.
- **Diplomacy auto-answers** (`END` checks every 2.5 s):
  - Greetings and statements: POSITIVE.
  - Deals that ask for any of our resources: reject (rule 5). Every other deal waits for the player: a peace deal reads as a gift (a Great Work and gold per turn for nothing), and accepting "gifts" ended two wars mid-siege.
  - Anything from a civ at war with us, and any peace offer, is left to the player. An automatic answer once signed a peace mid-siege, ending the war with no city taken.
  - Anything else is left to the player.
  - Never send end turn while diplomacy is pending. The game queues it and later ends an extra turn.
  - `t POP` reaches the lock-free /urgent endpoint during a hung end_turn.

## Early game: barbarians first
Game 2's camps pinned its settlers for 15+ turns, captured two settlers and the scout, and held it to 2 cities through the Classical era. Camps left alone get the world era's units: later they sent Musketmen (55) against our Men-at-Arms (45).
- **Beeline Archery** (user rule) and train two combat units before the first settler, Archers as soon as Archery allows. Archers are very strong early: they clear camps, and later they sit in city centers and defend (rule 10). A Slinger start lost its slinger in the open and spent 30 turns on Warriors.
- A barbarian scout that finds our city fetches a raiding party from its camp. Kill scouts near our borders before they get home.
- **Scouts flee, never engage** (user rule): a scout can't win a fight, and one left exploring next to a barbarian horseman was killed. The autopilot sends a scout home when a hostile is within 2 tiles.
- **The first Trader goes only where barbarians aren't.** One sent past barbarians near the capital was plundered on its first turn, losing its 90 gold. The autopilot skips any route that passes within 2 tiles of a hostile unit or a revealed camp; while none is safe, a domestic route or waiting beats a lost Trader.
- Clear every camp within about 8 tiles of the capital with a group of 3 before settlers head that way (rules 9 and 12).
- **Meet every civ.** Keep a scout exploring (the autopilot rebuilds a lost one). **Don't rely on auto-explore** (user rule): it stops at closed borders and left two scouts idle for 20+ turns with four civs unmet. The autopilot walks scouts to the nearest unexplored edge of the map instead; a rival's closed borders may still need Open Borders, and after Cartography send a Caravel to find the civs across the ocean. A civ we haven't met is missing from `get_victory_progress`. Game 2 met the eventual winner only near the end, and never met one civ at all.

## Loyalty
A city whose loyalty reaches 0 becomes a free city. Loyalty below 50 also cuts its yields (a new city near a rival's capital made 0 production and 0 culture).
- **Settle with loyalty in mind.** A small new city about 6 tiles from a rival's bigger capital, or far from our own cities, loses loyalty every turn. Avoid sites the settle advisor flags, and settle new cities close to our own.
- **Fixes, fastest first:**
  - Move a governor in: it counts at once, before it is established (+8).
  - Garrison it, with Limitanei slotted (+2).
  - Policy cards: Martial Law (+4 in garrisoned cities; a wildcard card, so a military slot refuses it) and Praetorium (+2 per governor). Together they cut a city near three big rival cities from -9 to -3 per turn.
  - Amenities: improve the luxury next to it.
  - Growth: fresh water or a Granary when housing stops it.
- The autopilot stops when a city is 8 turns or fewer from flipping (`loyalty_turns`). Check loyalty in every review: `get_cities` shows `!! Loyalty`.

## Every 5 turns
The autopilot's victory watch reads `get_victory_progress` every 5 turns and stops (NEEDS YOU) when a rival nears a win or a civ is still unmet. Then run `./t REVIEW`: it prints the facts for most items below, one line each, with `!!` where something needs action. It reads no diplomacy, culture, rival ages or runaways, so still review every item by hand:
- **Every rival on every track:** techs and spaceports, diplomatic victory points, religion, culture, and our tech gap. A rival close to any victory is the first problem to solve, before any weak neighbor:
  - Science: war on it; take or pillage its spaceport cities; spies. **Act at a rival's first Spaceport, not its first space point:** the Spaceports came about 40 turns before the win and the first point only 6, so a stop for a Spaceport at 0 VP is the time to plan the counter, not a note for later. **Read the goal from the rows** (`science_vp/needed`, shown in the watch's alert): it depends on game settings and was 25, not 50. A rival went from 5 to 20 points in 5 turns and won the next turn.
  - Diplomacy: B on its Diplomatic Victory resolution with all our Favor, every session; first place in Aid Requests ourselves; take its capital.
  - Religion: at war, military units can kill its religious units (Condemn Heretic); take its Holy City.
- **Every civ met?** A civ we haven't met is missing from `get_victory_progress` and from the rankings. Explore until all are met.
- **Watch for a runaway.** An AI that takes a neighbor's cities or a city-state snowballs: game 1's winner eliminated a neighbor and ended with 25 cities. Contain it early: join a war against it, ally with its victims, vote for emergencies against it.
- `get_diplomacy`: military ratios, defensive pacts, grievances. Run the war test against the weakest neighbor. Re-declare expired friendships.
- Gold and faith spent down to the reserve; Favor kept for votes. Late in the game the autopilot's buy list runs dry: buy by hand (naval units don't block a city tile held by a land unit; an oil-free unit adds military strength). A Great Scientist with a foreign-Campus ability needs Open Borders and a land path to that Campus: check both before it is born. Every trade slot filled; no routes to the next target.
- Every city: the strategy's core districts queued or built? Any city not growing? Check its food and sea tiles. Any idle builder or settler?
- Civics against techs, and our tech count against the leader's.
- `get_policies`: empty or obsolete slots after new civics (rule 7).
- Era score against the Golden Age threshold, and every rival's age: a rival in a Dark Age is the next target (see the war test).
- Loyalty in every city, above all new ones near a rival (see Loyalty).

## The war test: when to go hostile
Declare war only when **all** of these hold, and once they do, go: AIs out-research us, so a later war is a harder war. Game 2's first target showed 0.1x our military for most of the game, but by the time we attacked it defended its capital with Line Infantry (65) against our Men-at-Arms (45).
1. **Strength:** `get_diplomacy` shows the target at **0.5x our military or less**, counting its **defensive pact partners** together, since they join the war. No other civ that can reach us is above 1.0x. A civ at about 1.5x ours declares war on us.
2. **Units, seen on the map:** look at the units around the target's cities, not only the ratio. Our main line must be a tier ahead (Knight against Spearman, Musketman against Pikeman, Infantry against Line Infantry) or level with Oligarchy or Fascism bonuses. Never go in more than about 10 strength behind, and then only with siege and a Great General. Bring 2 siege units for each walled city, or be suzerain of Akkad. Renaissance Walls (Siege Tactics) need Bombards or Artillery.
   - **Walls come in tiers** (Ancient, Medieval, Renaissance): each adds 100 wall HP and +3 to the city's strength, so a fully walled city has 300-400 wall HP. Only siege units (Catapult, Trebuchet, Bombard, Artillery) hit walls at full strength; their number is the unit's Bombard strength, not a ranged one. Ranged units (Archers, Crossbows, Field Cannon) barely scratch walls: a Crossbow did 1 damage.
   - **Compare siege strength with the city's defense** before declaring (the city center district's `GetDefenseStrength()`, ingame). Bombards (55) against a 76-defense city did about 15 wall damage a shot, so 400 walls would take 25+ shots. Wait for siege at or above the city's defense (Artillery, 80) or don't besiege it.
   - **A city's defense follows its owner's best unit**, so it rises the turn the owner fields a new tier: one city went from 76 to 91 in a single turn, cancelling our new Artillery. Re-read it the turn the army steps into range, and compare every rival's cities (all of them in one Lua loop) to pick the softest target: they differ by up to 40 between civs.
   - **Siege can't move and fire on the same turn**, so it spends one turn in range before its first shot. A lone Artillery placed two tiles from the city was killed before it fired. Step in only beside a screen of melee units, and with targets in the fog, expect losses.
3. **Gold:** a war chest of at least the price of 4 units, income still at least +20 per turn after war upkeep, and Traders already moved off routes to the target.
4. **Home is safe:** walls in every city within 6 tiles of the target, a garrison in each, Victor in the front-line city, no barbarian threat.
5. **Casus belli:** never a Surprise War (+50% grievances, and a warmonger penalty with every civ).
   - At least a Formal War: denounce the target, wait until `get_diplomacy` offers Formal War, and **declare before the denouncement expires**. Once it has expired, the Formal War declaration fails without an error and only a Surprise War is left. Check the result: `Players[Game.GetLocalPlayer()]:GetDiplomacy():IsAtWarWith(id)`.
   - **`get_diplomacy` lists only "Declare War" and hides the casus belli.** Ask the game (ingame context): `Players[me]:GetDiplomacy():IsDiplomaticActionValid("DIPLOACTION_DECLARE_RECONQUEST_WAR", id, true)`, and the same for FORMAL, COLONIAL, TERRITORIAL, GOLDEN_AGE, LIBERATION and so on. The result's FailureReasons say what is missing. A Reconquest War against a civ holding one of our former cities was valid while the tool showed nothing.
   - Better when available: Golden Age War (To Arms!), Colonial (target two eras behind, half grievances), Territorial (Mobilization, 25% fewer), Ideological (Ideology, half), Retribution (broken promise, half), and Protectorate, Reconquest or Liberation (no grievances for those cities).
6. **Not a friend or ally:** don't declare friendship with the next target. Attacking a friend or ally can trigger a Betrayal emergency.
7. **Reachable:** the target's original capital is within about 10 tiles of a staging city with an Encampment, or we have the navy to land there.

**Timing: strike a rival in a Dark Age** (user rule). Its cities lose loyalty and are easier to flip or hold once taken, all the more against our own Golden Age. At each new era, read every rival's age in the ingame context: `Game.GetEras():HasDarkAge(pid)` / `HasGoldenAge(pid)`. A war target entering a Dark Age moves the war forward, and the next target is the rival in a Dark Age.

Make peace once the game allows it when:
- a second civ declares war on us,
- our army falls below 1.2x the target's,
- war weariness costs amenities in several cities, or
- the goal is met: its capital, and its remaining cities if they're within reach (rule 16).

Peace teleports every unit inside the other civ's borders back to our territory, so finish captures before signing.

## Fighting a war
- **Check the route before declaring.** City-state land and coastal water are closed without suzerainty or Open Borders, and a former enemy's land is closed after peace. A narrow route through either needs an Ambassador or envoys first, or a sea route. Embarked units are defenseless: land them all on one turn, outside the reach of the city and of its Encampment, which shoots like a city center (range 2) and blocks entry to its tile.
- **Strategic upkeep:** from the Industrial era, units burn a resource each turn (Infantry and Artillery 1 Oil, Ironclads Coal). At zero stock, units lose up to 20 strength and can't heal, and units needing the resource can't be bought or upgraded. Before upgrading a line to Infantry, improve Oil (Oil Wells, Refining) and compare the per-turn income with the demand; a stockpile only buys a few turns. Don't disband short-supplied units to balance the books (user rule): they still count toward military strength and score.
- **Mobilize before declaring** (user rule): march the whole army into formation at one staging point next to the target (siege, melee screen, ranged) before the declaration, so it strikes on the first turn of the war. Units converging on one place read as an attack coming, to the AI as well: the target reinforces, so keep the staging short and declare as soon as the army is in place.
- **Objective:** an original capital counts toward a Domination victory. Take it first, then the civ's other cities (rule 16): a civ with no cities left is out of the game for good.
  - Never raze: razing adds grievances. Original capitals can't be razed anyway.
  - Leave city-states alone unless one blocks the way to a capital: capturing one can trigger a City-State emergency, and we lose our envoys there.
- **After capturing a capital, expect an Emergency against us.** Its members get combat bonuses and may declare war (rule 17). Hold the new city and fight defensively until it ends.
- **Barbarians help:** they raid the enemy's cities too. A city they have worn down falls to a single unit (rule 15).
- **Siege:**
  - **Keep up the pressure every turn** (user rule): losing a unit in a siege is normal, so never pull the whole army back because one unit is hurt. A siege that paused let the city heal, build walls mid-fight and bring in reinforcements. Only a unit about to die steps back, and a fresh one takes its tile.
  - Surround the city so it can't heal, break the walls with siege units, then take it with melee.
  - Focus fire on the weakest unit, and finish wounded units with melee.
  - **Only melee takes a city:** ranged fire can't capture it. Before the walls fall, post melee units next to the city so they attack the turn its HP gets low; a city left at a few HP while only ranged units fire heals back.
  - **An open World Congress session freezes the turn:** every move is refused, until its votes are submitted. A hand-played turn must vote (the autopilot's end turn does it).
  - **Giant Death Robots siege and capture alone.** Advanced Power Cells gives them the siege laser; before it, a shot took about 5 off a city's walls. A Robot also takes a city, but only by moving into it: an attack order fires its ranged shot.
  - A Siege Tower is a support unit, worth almost nothing alone. It shares a tile with a melee unit and can form a formation with it: that unit attacks the city past its walls, so a tower plus one healthy melee unit takes a city long before siege units break the walls.
- **Buy the current unit:** the game refuses to sell an obsolete one (a Musketman once its line has moved on, a Man-at-Arms) and civ-mcp gives no reason. Check what each city can buy (`CityManager.CanStartCommand`, ingame) before planning on a purchase.
- **Buying into a garrisoned city:** step the garrison one tile out, buy, then post it back once the new unit leaves. A unit of the same class on the city tile blocks the purchase, a siege unit included.
- **Merge into corps** once Nationalism allows it: two units of the same type on adjacent tiles (siege units too) form one stronger unit, three into an army after Mobilization, and stop blocking each other's routes. civ-mcp has no action for it: `UnitManager.RequestCommand(a, UnitCommandTypes.FORM_CORPS, {[PARAM_UNIT_PLAYER]=me, [PARAM_UNIT_ID]=b:GetID()})`, ingame.
- **After a capture, consolidate:** repair, heal the army and review upgrades before planning the next, harder target.
- **March as one group** (rule 12): siege, a melee screen and ranged units move together, each next to another. Move orders don't carry over to the next turn through civ-mcp: re-issue them every turn (`scripts/march.sh`). Reserve campaign units with `t 'ARMY + ids'` so the autopilot leaves them alone.
- **Wounded units heal inside our borders**, not in enemy territory.
- **Great Generals** march with the army: +5 strength for units of their era nearby.
  - El Cid forms a Corps, Napoleon an Army.
  - Gustavus Adolphus, Rani Lakshmibai and MacArthur bring a free Bombard, Cavalry and Tank.
  - Trung Trac cuts war weariness by 25%.
- **Upgrade instead of rebuilding:** Swordsman → Man-at-Arms → Musketman → Line Infantry → Infantry, and Catapult → Trebuchet → Bombard → Artillery. Professional Army and Force Modernization halve the gold cost; Retinues halves the resources.
- **Loyalty in conquered cities:**
  - Garrison every captured city.
  - Limitanei (+2 with a garrison), Praetorium (+2 with a governor), Victor's Garrison Commander (+4 to our cities within 9 tiles), Preslav, Martial Law.
- **After each capture:** repair pillaged buildings and districts, queue the strategy's core districts, and send a domestic trade route from the city to grow it.
- **Gold from war:** Native Conquest kill gold, pillaging (Raid +50%), plundering enemy trade routes (Total War +50%).
- **World Congress:** Military, City-State and Betrayal emergencies can be called against an aggressor. Keep Diplomatic Favor to vote them down.

## Era score and Golden Ages
- Never leave a dedication unchosen. The strategy sets the order (`[era_score]` in its `.toml`); the useful ones:
  - **Monumentality** (Classical to Renaissance): +1 era score per specialty district we build. In a Golden Age, Builders and Settlers are 30% cheaper with gold or faith, and civilian units can be bought with faith.
  - **Free Inquiry** (Classical to Renaissance): era score for Eurekas and specialty districts with high adjacency.
  - **Reform the Coinage** (Renaissance to Modern): +1 era score per completed trade route. In a Golden Age our Traders can't be plundered and international routes get +3 gold per specialty district in the destination.
  - **To Arms!** (Industrial to Atomic): +1 era score per enemy Corps killed and +2 per Army. In a Golden Age it adds a casus belli with 75% fewer grievances, usable right after denouncing, and +15% military production. The autopilot takes it first while at war.
- Sources of era score:
  - Activating Great People quickly.
  - Building districts and wonders.
  - Clearing barbarian camps.
  - Completing trade routes.
  - First-time historic moments: meeting civs, new continents, natural wonders.
- `get_dedications` shows the era score against the Dark and Golden Age thresholds. Check it a few turns before each era ends. If it's short, push districts, camps or Great People that finish in time. Neither game so far reached a Golden Age. Game 2 started the Classical era in a Dark Age (few cities, barbarians), missed one Golden Age by 3 points, and ended five eras within 5 points of the Dark Age line.

## Great People
- Recruit them, or patronize them with faith, as soon as possible (rule 19).
- Requirements come from the game database (`GreatPersonIndividuals`), not from the GP advisor:
  - Engineers like Brunelleschi and Eiffel need a **wonder under construction**.
  - Sinan and Ada Lovelace activate on a **city center**.
  - Hildegard needs a **Holy Site**, Darwin a **natural wonder** tile, and Mary Leakey a Theater Square in a city that holds an **Artifact**.
  - **Shah Jahān spends the whole treasury** on the wonder in progress. Spend the gold first, or activate him only to buy a wonder.
  - Check a GP's effect in `GreatPersonIndividualActionModifiers` before activating.
- A Great Person uses one charge per turn. Multi-charge ones take several turns at the site.
- A failed `activate` lists the valid tiles ("Valid tiles: x,y=..."). The autopilot tries in place first, then moves to the nearest valid tile.
- The wonder advisor is broken (it suggests ice and mountains). Get valid wonder tiles from the UI: `CityManager.GetOperationTargets(city, CityOperationTypes.BUILD, {[CityOperationTypes.PARAM_BUILDING_TYPE]=hash})[CityOperationResults.PLOTS]` (ingame context).

## Economy rules
- **Spend gold above a reserve every turn.** The strategy sets the reserve by era (the autopilot keeps it and buys with the rest); set a war chest aside by hand before a war. Game 2 kept 500 to 3,600 gold in the bank most of the game while its science and army fell behind.
- **Faith:** spend it. Patronize Great People with `patronize_great_person`, buy land units once the Grand Master's Chapel stands, and buy Builders and Settlers during a Monumentality Golden Age. Game 1 ended with about 5,800 faith unspent.
- **Faith without a religion of our own** (user rule): build one Holy Site (Astrology) with a Shrine in a city whose majority is the religion we want, and buy that religion's Missionaries there with faith. Adopt a religion only if it can't hand a rival the Religious victory: choose an ally's or the weakest religion, never the one that leads `get_victory_progress`. Converting our cities away from the leading religion removes our civ from its count.
- **Diplomatic Favor** buys World Congress votes: spend it against the leader for a Diplomatic victory (see Diplomacy). Game 2 sat on 400–500 Favor while a rival climbed to a Diplomatic victory.
- Districts can't be bought with gold, except with Reyna's Contractor promotion in her city.
- Change policy cards when a civic completes; changing them at any other time costs gold.
- After every civic, re-read `get_policies`. Obsolete cards are still listed, but `set_policies` "succeeds" without slotting them. A card that goes obsolete may empty its slot without warning, or stay in it, still shown as slotted (an obsolete Retainers stayed to the end of a game). When Ideology arrives several slots come back empty. Valid cards: `IsPolicyUnlocked and not IsPolicyObsolete`. The autopilot refills empty slots every turn and replaces obsolete cards the turn a civic completes (rule 7); `./t REVIEW` names any left.
- Switch government the turn a new tier unlocks; the first switch after a new tier unlocks is free. Game 1 adopted its first tier-1 government past the game's midpoint.
- **Civics stay level with techs.** Culture unlocks governments and policy cards. If the current civic is an era behind the current tech, add culture: a Theater Square with an Amphitheater in 1–2 cities, and Trade Confederation. Game 1 finished with the fewest civics of any civ, so its governments and policy cards came late.
- Building upkeep jumps in the Industrial era (factories, power plants). Plan the income first.
- AIs pay for Diplomatic Favor with gold per turn, not lump sums.
- Improve sea resources. `get_builder_tasks` doesn't list them; the autopilot scans water tiles and queues Fishing Boats. In game 1 several cities starved next to unimproved fish for a long time.
- Unit upkeep per turn: Knight 4 gold, Line Infantry 5, Infantry and Artillery 6. Conscription saves 1 per unit, Levée en Masse 2. Between wars, keep the army sized for defense, deterrence and the next war.

### Trade routes

| Source of capacity | Routes | Unlocked by |
|---|---|---|
| Foreign Trade civic | +1 | Ancient era |
| Market, or a Lighthouse in a city without a Market | +1 per city | Currency |
| Colossus (on the coast next to a Harbor) | +1 and a free Trader | Shipbuilding |
| Great Zimbabwe (next to a Hub with a Market and next to Cattle) | +1 | Banking |
| Great Merchants Zhang Qian, Marco Polo (with a free Trader), Ibn Fadlan, Melitta Bentz | +1 each | Classical to Atomic |
| Great Admiral Zheng He | +1 | Medieval |

- Keep every slot filled. A Trader costs 20 production; buying one is the best early way to turn gold into more gold.
- **Gold comes from international routes.** The route's home city gets +3 gold for each of these in the destination city: City Center, Commercial Hub, Harbor; +2 for a Government Plaza. Policies add more.
- **Domestic routes** give the home city food and production instead (+1 for most districts in the destination). Use them to grow new cities: send a route from the new city to the capital.
- Best foreign destinations: big cities with a Hub and a Harbor that hold many luxuries (Venice, Market Economy and Torre de Belém pay per luxury). City-states count as international.
- **Before a war,** move Traders off routes to the target about 5 turns ahead: those routes end when war starts. Keep routes away from the front and from barbarians, because a plundered Trader is lost.

## Military and defense
- Keep a real army. An AI with about 1.5x our military declares war. In game 1 the leader's army was 7x ours: no deterrent, and no way to stop it.
- Walls in border cities and the capital before any war: a city without walls can't shoot, and ships can bleed even the capital.
- When a stronger neighbor masses units, put walls in every city within 6 tiles and buy defenders. Never leave a weak ranged unit alone in a city without walls: a pop-12 city fell that way after the enemy sat beside it for a few turns.
- Upgrade old units when gold allows. Pre-gunpowder archers barely scratch a Pike and Shot.
- **A city within about 6 tiles of a stronger rival is a front-line city:** walls, two ranged defenders and a melee unit beside it, and the Encampment and Barracks before the Hub (user rule): the Encampment makes its own ranged attack, a second shot beside the city's. The autopilot does this in `frontier` cities (another civ's city within `frontier_radius`). A pop-8 city 6 tiles from a rival's capital fell to Trebuchets, Pike and Shot and Archers while one Crossbowman held it. Once lost, a city next to their army can't be retaken an era behind. Losing one city costs more than the Hub it was building.
- **Science decides the wars.** At 20 techs behind, a rival an era ahead (Cavalry, Field Cannon against our Men-at-Arms) took a city and raided the capital twice. Get Campuses in early (see the strategy's build order), and keep the war test's tier rule for defense too.
- After a war, repair pillaged buildings and districts. They're listed under "Repairs" in `get_city_production`. Repair a district with `set_city_production(DISTRICT, name, x, y)` (about 1 turn), and a building by queuing it. The autopilot queues repairs first.
- Tactics:
  - **Groups** (rule 12): units get support (+2 each) and flanking bonuses from adjacent friendly units. Gather 3+ next to the target, then attack together. The autopilot's camp hunt waits 2 tiles out until 3 hunters are there.
  - **Safe attacks** (rule 13): melee attacks only when the combat estimate leaves the attacker with 30+ HP. Losing a unit costs more than a kill gains.
  - **Defense** (rule 13): a fortified unit on hills, forest or behind a river, next to friends and in range of a walled city, wins more fights than it starts. Against equal enemies, fortify and let the city and archers shoot; strike with melee only to finish.
  - **Defending a city** (rule 14): shoot the siege units first (Catapults, Trebuchets, Bombards, Artillery, Battering Rams, Siege Towers), then the weakest unit.
  - **Defensive stance** (rule 18): a line of fortified units on good ground along the border, each next to another and in range of a walled city.
  - Focus ranged fire on the weakest enemy. Finish wounded enemies with melee units.
  - Keep cavalry away from anti-cavalry units (Spearman, Pikeman, Pike and Shot).
  - A city's ranged attack reaches 2 tiles. The CAN ATTACK lines from `get_cities` may list targets that are out of range.
- Keep Great People and civilians at least 4 tiles from enemies.

## Diplomacy and the World Congress
- Declare friendship with every civ that accepts, except the next war target. It's the cheapest defense, and even far stronger AIs accept. Friendships expire: re-declare when `get_diplomacy` offers it again.
- Answer greetings positively. Refuse requests for luxuries (rule 5).
- **Alliances** (user rule): an ally joins our wars. When a war looks likely (a neighbor at 1.3x+ our military, units massing on the border, a denouncement), ally with someone first. It needs Diplomatic Service and a declared friendship: keep friendships with the likely allies alive so the alliance is ready, and use `form_alliance` (a Military alliance for defense, a Research alliance while behind in techs).
- `get_diplomacy` lists defensive pacts. Attacking one civ brings its pact partners into the war.
- `propose_trade` sends can differ from their test: the AI may answer with a bigger counter-offer. An unpatched tool accepted one that added strategic resources, Favor and gold per turn to an Open Borders swap. The patched tool returns `COUNTERED` and accepts nothing; read the terms, then send exactly what you accept. Its ACCEPTED/REJECTED and terms can be the previous call's reply, because the AI decides on the proposal itself: after a series of trades, check resources and gold in the game. Four lump-sum luxury buys reported as rejected went through.
- Three AI turns hung in turns where we had sent deals, twice with the trade partner and once with a civ we never traded with. Keep deals few; when an AI's turn runs past 2 minutes with no session open, the user reloads, and the reload rolls back that turn's deals and policy changes.
- AI deal replies: `propose_trade` may come back REJECTED, then the AI re-offers the same deal during the end turn ("more to my liking"). Accept it with `respond_to_trade`.
- **Diplomatic victory: 20 points wins** (the goal in `get_victory_progress`). Points come from the Diplomatic Victory resolution (A gives a civ +2, B takes 2), first place in Aid Requests and other scored competitions (+1 or +2), and a few wonders and late techs (Statue of Liberty +4, Mahabodhi Temple +2, Potala Palace +1, Seasteads and Global Warming Mitigation +1 each). When a rival comes within about 6 points, vote B on it with all the Favor we have, every session, and plan to take its capital.
- Regular sessions: vote on every resolution. Resolutions that target a player are voted on us; the strategy names the resolutions where it wants B (`[congress]` in its `.toml`).
- Special Sessions:
  - Vote **yes** on emergencies against others, using the free vote.
  - Vote **no** with all the votes we can afford when the emergency targets us. Keep Favor for that.
- "New Discussion Available for Proposal" is only an invitation to *propose* an emergency, not a vote. Check `wc:GetProposals(me)` (0 = nothing to vote on) and `get_world_congress` for the next session.

## City-states
- **Envoys** (user rule): once we have 6 envoys at a city-state and are its suzerain, the next envoy goes to the next one. When every city-state is secure, hold the envoys for strategic spending. First, defend any city-state where a rival matches or leads our envoys: a neutral one tied with our war target can flip to its side. The autopilot does all three.
- **City-states fight our wars** (user rule): a suzerain city-state joins our wars, and one already at war with the target is an ally on its doorstep. Before a war, check which city-states border the target and push envoys there.

## Quick Deals mod (workshop 2460661464)
- Optional. It shows every AI's offer for an item side by side, using the game's own `DealManager` INSPECT/EQUALIZE calls.
- Claude can't click its UI, but `propose_trade(..., mode="test")` uses the same mechanism. To find the cheapest seller of a missing luxury, test `request_resources="RESOURCE_X", offer_gold=N` with each AI that has it, compare the counter-offers, then send the best one as a lump sum.
- An AI may refuse to trade its only copy of a luxury, and the game then swaps in another item. Always read the "Actual deal terms" line, and check the luxury list in `get_trade_options` afterward. Re-buying a luxury we already hold wastes gold.

## Autopilot: known pitfalls
- A stalled turn: `dismiss_popup`, but never while LeaderScene, DiplomacyActionView or DiplomacyDealView is visible. It once hid an AI trade offer made during the AI's turn: the offer was stranded (missing from `get_pending_trades` and `get_pending_diplomacy`) and the AI's turn never ended. `fast_end_turn` checks this. If an AI turn hangs, ask the user what is on screen before trying anything drastic.
- The autopilot gives up after 2 minutes on a stuck turn and names the player whose turn is active.
- **Game over:** a "Defeated!" notification without a location means we lost (one with coordinates is a unit or city event), and `Game.GetWinningTeam() >= 0` means the game has ended. The autopilot stops on both. Before it checked, it played about 20 turns past a lost game.
- World Congress:
  - The server marks a session due this turn with "FIRES THIS TURN". Before it, the autopilot queues a vote for every resolution type in the database, because an upcoming session still lists the last session's outcomes. If a regular session is already open during the end turn, it votes directly. After every session, check the batch log for a "[congress]" line.
  - A session with nothing to vote on must still be submitted (WORLD_CONGRESS_SUBMIT_TURN), or the turn hangs.
- Lua: diplomatic victory points (`GetStats():GetDiplomaticVictoryPoints()`) only read in the ingame context. `Game.GetLocalPlayer()` works in both contexts.
- The district advisor has a budget of 20 calls per turn and ranks tiles by adjacency. The server resets the budget when the turn number changes; it used to reset only in its own end_turn, which fast end-turn skips. The autopilot caches answers (a tile for 3 turns, "no tile" for 10).
- Lumber mills or mines on features: remove the feature first. Repeat failures go on a blacklist (`bad_tasks`).
- `load_game_save` in a running game crashed Civ6. `restart_and_load` and `load_save_from_menu` need Windows OCR support; without it, load saves by hand.
- The output formats of the game tools change (the GP advisor, city HP with walls). When the autopilot stops acting, run the offline tests: the parser tests on `tests/fixtures/` fail first.

## What the autopilot does
`t` runs the `autopilot/` package (module map in `autopilot/__init__.py`, commands in `README.md`). The active strategy's `.toml` sets its priorities (see `strategies/README.md`); `strategies/defaults.toml` holds the numbers behind the user rules. Each pass it does the routine work below, and stops with NEEDS YOU for anything else.
- **Research:** the strategy's tech and civic targets, in order (the cheapest available prerequisite of the first target not yet known). Empty policy slots are refilled every turn from the strategy's card list, and obsolete cards replaced the turn a civic completes, while the change is free (rule 7). Dedications follow the strategy, with To Arms! first while at war.
- **Builds:** an idle city takes the first item it can build from the strategy's build order. Gold buys buildings by the strategy's worth-per-gold list, plus walls under threat, then builders, traders and settlers, keeping the strategy's reserve.
- **Army:**
  - Size: one unit per city plus escorts, more while hostiles or a barbarian camp are near (`defaults.toml`, `[army]`). `t 'ARMY goal N'` raises it. It trains the strongest melee unit it can and keeps about one ranged unit per two melee. Unit classes come from the game database, so every civ's unique units count.
  - Every city shoots at hostiles in range, siege units first, never at capturable civilians (rules 10 and 14). Ranged units attack; melee units attack only when the estimate leaves them 30+ HP (rule 13).
  - Barbarian camps within 12 tiles of a city are hunted by groups of 3 (rules 9 and 12). Lone enemy and barbarian civilians are captured (rule 4).
  - Standby: empty city centers get the nearest idle unit, ranged first; the rest stand next to their nearest city, fortified (rules 10 and 11). A city left empty buys a ranged garrison when gold allows.
  - `t 'ARMY + ids'` reserves units for a manual campaign: the autopilot never uses them as escorts, hunters or garrisons.
- **Civilians:** builders and settlers within 2 tiles of a hostile unit are pulled back (rule 1). Settlers always travel in a formation with a healthy melee escort (rule 2). Builders do resource and repair tasks first, then improve bare tiles (rule 3), plus Fishing Boats from a scan of the water tiles.
- **Faith:** buys a land unit when the army is short and the Grand Master's Chapel stands. Otherwise it recruits Great People of the strategy's classes with faith (`patronize_great_person`), and with gold above twice the reserve.
- **Governors:** titles and promotions in the strategy's order; idle governors posted by its placement rules. A governor placed by `ask` (the Ambassador) stops for the player: a city-state counts her as 2 envoys.
- **Trade and envoys:** idle Traders take the route with the best yields by the strategy's weights. Envoys go to the city-state closest to its next bonus, by the strategy's type order.
- **World Congress** (rule 22): B on the Diplomatic Victory resolution against the rival with the most points, with up to the strategy's vote count. One vote on every other resolution: A, except the strategy's B list; a resolution that targets a player targets us. Special Sessions too.
- **Victory watch:** every 5 turns it stops for a rival 8+ techs ahead, any rival space progress or spaceport, a rival within 6 points of a Diplomatic victory, a religion that is the majority in all civs but one, an unmet civ from the Medieval era on, and the last 20 turns. It stops again only when a threat grows; otherwise it repeats it as a warning.
- **It stops for the player** when a government of the strategy unlocks, for wars, damaged or lost cities, Emergencies, the game's end, and anything it doesn't cover. The war test, the war chest and the war itself stay manual.
- **Memory:** the memory file (`var/auto_state.json`) belongs to one game; loading a different game starts a fresh one. It warns once when the game's leader isn't the strategy's.
- **Speed:** `t PERF` shows where turn time goes (see `README.md`). Unit moves and attacks take most of the server's time, so pointless moves are the main thing to cut.
