# Strategy: Rome (Trajan), gold economy into Domination

The default strategy (`CIV6_STRATEGY=trajan`). This file is the plan for the player; [trajan.toml](trajan.toml) holds the autopilot's settings for it. Read [PLAYBOOK.md](../PLAYBOOK.md) first: its user rules, war test and lessons hold for every strategy, and this file only adds what belongs to this plan. Costs are Online values and turns are Online turns (see Pace in the playbook).

## Goal
- **Win a Domination victory as Rome under Trajan:** hold every other civ's original capital before the turn limit.
- **Gold is the engine, not the goal.** Trade routes make it; spend it every turn on settlers, science and the army. Game 2 kept 500 to 3,600 gold in the bank for most of the game and still lost.
- **Conquer early, one civ at a time.** Attack the weakest neighbor as soon as the war test passes, in the Classical era if possible, while its units are still Ancient. AIs out-research us, so waiting only makes the next war harder. Game 2 started its first war in the Modern era and held 2 of the 6 original capitals when it lost.

## User rule for this plan
- **Civics: beeline Feudalism first, and slot Serfdom** (+2 builder charges). Keep Serfdom slotted until Public Works (Civil Engineering) replaces it. The autopilot's first civic targets are this beeline.

## At a glance (Online turns)

| | Early: Ancient–Classical, ~T1–60 | Mid: Medieval–Renaissance, ~T60–120 | Late: Industrial on, ~T120–end |
|---|---|---|---|
| Stance | Clear barbarians and expand, then a Legion war on the weakest neighbor if the war test passes | Build up; the next conquest as soon as the war test passes | Take every remaining original capital, one civ at a time |
| Rival capitals held | 1, if a weak neighbor is within reach | 2 or more | All of them, by about T220 |
| Government | Chiefdom, then Classical Republic (Oligarchy for the Legion war) | Merchant Republic | Fascism |
| Key policies | Discipline or Agoge, Colonization, Caravansaries | Triangular Trade, Town Charters, Veterancy, Professional Army | Ecommerce, Economic Union, Levée en Masse, Third Alternative |
| Tech goals | Bronze Working, Archery, Currency, Iron Working, Engineering | Stirrups, Military Engineering, Banking, Metal Casting | Military Science, Economics, Steel, Combustion |
| Civic goals | Foreign Trade, Political Philosophy, Feudalism | Mercenaries, Exploration, Guilds, Mercantilism | Nationalism, Mobilization, Ideology, Totalitarianism |
| Build goals | 6–8 cities, a Hub and Market in each | 10+ cities; Hub, Market, Encampment and Barracks everywhere | Stock Exchanges, Military Academies, Corps and Armies |
| Spend on | Settlers, Builders, Traders, Markets, Legions | Barracks, Banks, Libraries and Universities, upgrades, war chest | Units, upgrades, Stock Exchanges |

## Rome under Trajan
- **Pick Trajan** when setting up a game. The autopilot warns once if the game's leader is someone else.
- **Trajan's Column:** every city except the capital starts with its cheapest City Center building for free, a Monument (worth 30 production). Each new city adds culture at once, so civics keep pace with expansion. The capital builds its own Monument early.
- **All Roads Lead to Rome:**
  - Every city we found *or conquer* starts with a Trading Post, and with a road to the capital if it's in trade range.
  - Trade routes get +1 gold for each of our Trading Posts they pass through. Long routes through our own cities pay more, and conquered cities join the network.
- **Legion** (Iron Working) replaces the Swordsman:
  - 40 strength (Swordsman 35, Spearman 25, Warrior 20) for 55 production, and half the Iron a Swordsman needs. It's the best land unit of the Classical era, which is why the first war comes early.
  - 1 build charge for a Roman Fort, which gives the unit in it +4 defense and 2 turns of fortification at once.
  - Upgrades to Man-at-Arms. Upkeep: 2 gold per turn.
- **Bath** (Engineering) replaces the Aqueduct at half the cost, and gives +2 more Housing and +1 Amenity. It must touch the City Center and doesn't count toward the district limit.

## Core districts
**Commercial Hub (Currency): every city, usually the first district**
- **The Market (+2 gold) adds +1 trade route capacity.** It is our main source of trade routes, so each Hub with a Market means one more Trader.
- Bank (Banking): +5 gold. Stock Exchange (Economics): +4 gold, +7 more when the city is powered.
- The Hub and its buildings cost no upkeep. Each specialist working the Hub gives +4 gold.
- Gold adjacency:
  - +2 from a river, +2 from a Harbor, +1 from the Government Plaza.
  - +1 for every 2 adjacent districts. Put the Hub next to the Encampment, the Bath or the Plaza.
  - Always take the district advisor's #1 tile.
  - Town Charters (Guilds) doubles it, later Economic Union (Ideology). Reyna's Harbormaster doubles it in her city.
- A city may hold one specialty district at pop 1, two at pop 4, and three at pop 7.

**Encampment and Barracks (Bronze Working): every city, the second district**
- The Encampment can't touch the City Center. Upkeep: 1 gold.
- **Barracks:** +25% XP for melee and ranged units trained in the city, +1 production, +1 Housing, +10 strategic resource stockpile, +1 Great General point. Upkeep: 1 gold. A city can't have both a Barracks and a Stable.
- Armory (Military Engineering): +25% XP for all land units, +3 production. Upkeep: 2 gold.
- Military Academy (Military Science): trains Corps and Armies directly at 25% off, +4 production. Upkeep: 2 gold.
- Train military units only in cities with a Barracks.
- The Encampment anchors three wonders: Terracotta Army and Statue of Zeus need one with a Barracks; Alhambra goes on Hills next to one.

**Government Plaza (State Workforce): once, in the capital**
- It gives +1 adjacency to every district touching it, and a governor title. Make it the capital's second or third district, touching the Hub.
- Tier 1 building: Ancestral Hall (+50% Settler production in the city, a free Builder in every new city). Take Warlord's Throne instead only if expansion is over and a war is near: each city captured gives +20% production in all cities for a few turns.
- Tier 2: Grand Master's Chapel, which lets faith buy land units.
- Tier 3: War Department: units heal 20 HP whenever they destroy a unit.

**Build order for a new city**
1. It starts with a Trading Post and a Monument (Trajan's Column). Train a Warrior or Slinger first only if the city is exposed.
2. A Builder (Serfdom gives it 2 extra charges).
3. Commercial Hub, then Market. In a border city facing a stronger neighbor, the Encampment comes first.
4. Encampment, then Barracks, once the city reaches pop 4.
5. A Bath when housing stops growth.
6. Bank, Armory, Stock Exchange and Military Academy as their techs arrive.

Other districts only when needed:
- A Campus with a Library and University whenever we fall 3+ techs behind the leader (see Mid game).
- A Harbor in a coastal city with poor land, or to reach overseas targets.
- An Industrial Zone in the 2–3 best production cities in the late game, for Factories and to power the Stock Exchanges.
- An Entertainment Complex if amenities run out.
- An Aerodrome in 1–2 front-line cities once we want bombers.
- A Theater Square only to fix a lag in civics (see Mid game).

Once a district stands, its own buildings come before filler projects (Amphitheater, Food Market, Shrine, Shipyard, Research Lab and so on): an order that never named them left cities idle on Research Grants with those buildings available.

## The gold engine
**Trade routes.** The playbook lists every source of capacity and how routes pay. For this plan:
- Every Hub with a Market is one more Trader, so the expected number of routes is about 1 + cities + wonders and Great Merchants.
- International routes pay the most, plus +1 gold per Roman Trading Post on the way: send them long, through our own cities.
- Domestic routes grow new and conquered cities: send one from each new city to the capital.

**Gold multipliers**
- **Policies**, in the order they arrive:
  - Caravansaries (Foreign Trade): +2 gold per route. Triangular Trade (Mercantilism) replaces it: +4 gold and +1 faith per route. Ecommerce (Globalization) replaces that: +5 gold and +2 production per route.
  - Town Charters (Guilds): +100% Hub adjacency. Economic Union (Ideology) replaces it: +100% Hub and Harbor adjacency.
  - Free Market (The Enlightenment): Hub buildings make +50% gold in cities of pop 15+, and +50% more in Hubs with adjacency 4+.
  - Merchant Confederation (Medieval Faires, diplomatic): +1 gold per envoy we have at city-states.
  - Market Economy (Capitalism): international routes get +1 gold per luxury and strategic resource at the destination, plus +2 culture and +2 science.
  - Native Conquest (Colonialism, military): every kill of an older-era unit pays gold.
  - Raj (Colonialism, diplomatic): +2 science, culture, faith and gold per city-state we're suzerain of; routes to city-states +2 gold.
  - Third Alternative (Fascism only, military): +4 gold and +2 culture per Military Academy, Research Lab and power plant.
- **Reyna**, the Financier governor, in the biggest Hub city:
  - Promotions in order: Land Acquisition, Harbormaster (doubles Hub adjacency), Tax Collector (+2 gold per citizen), **Contractor**.
  - Contractor lets her city buy districts with gold. Later, station her in a new or conquered city to buy its Hub and Encampment, then move her on.
- **Merchant Republic** gives +10% gold in every city with an established governor. Appoint every governor title we earn.
- **Great Merchants:** collect every one (Traveling Merchants, later Laissez-Faire).
  - Extra trade routes: Zhang Qian, Marco Polo, Ibn Fadlan, Melitta Bentz.
  - Giovanni de' Medici builds a Market and a Bank instantly.
  - Lump sums of gold: Adam Smith and John Jacob Astor (the largest), Piero de' Bardi and Jakob Fugger (gold plus envoys), Marcus Licinius Crassus (gold three times, plus tiles).
  - John Rockefeller: +2 gold per strategic resource at route destinations, and 3 Oil per turn.
- **City-states to be suzerain of:**
  - Trade: Hunza (+1 gold per 5 tiles a route travels), Venice (+1 gold per luxury at the destination), Bandar Brunei (our Trading Posts in foreign cities +1 gold), Samarkand and Cahokia (gold improvements), Muscat (+1 Amenity in cities with a Hub), Mogadishu (Traders can't be plundered at sea).
  - Military:
    - **Ngazargamu:** land units are 20% cheaper to buy for each Encampment building in the city, so up to 60% with a Barracks, an Armory and a Military Academy.
    - Akkad: melee and anti-cavalry attacks do full damage to walls. Very strong with Legions.
    - Kabul: double XP from fights our units start.
    - Preslav: +2 Loyalty per Encampment building, which helps hold conquered cities.
    - Valletta: buy Encampment and City Center buildings with faith.
- **Wonders worth building:**
  - Colossus and Great Zimbabwe (trade routes).
  - **Big Ben:** +1 economic slot, and +50% of the treasury when it completes. Finish it with a full treasury, then spend.
  - Machu Picchu: mountains add adjacency to every Hub.
  - Terracotta Army: all current units gain a promotion level. Finish it right before a war.
  - Alhambra: +1 military slot.
  - Optional: Statue of Zeus (free army), Torre de Belém, Kilwa Kisiwani. Don't chase other wonders.

**Spending gold and faith**
- Keep a reserve of about 100 gold early, 250 mid and 400 late, plus a war chest of about 600 (the price of 4 units) before a big war. **Spend everything above it every turn.**
- What to buy:
  - Early: Settlers and Builders (30% cheaper during a Monumentality Golden Age), Traders, Markets, the capital's Monument, and Archers or walls when barbarians press.
  - Mid: Barracks, Banks, Libraries and Universities while behind in techs, unit upgrades (half price with Professional Army). Units once the war test passes.
  - Late: units during wars (use the Ngazargamu discount), upgrades (Force Modernization), Stock Exchanges, Military Academies.
- **Faith:** this plan founds no religion, so spend it all: Great People, land units once the Grand Master's Chapel stands, Builders and Settlers during a Monumentality Golden Age, and Encampment buildings as Valletta's suzerain.
- Reyna's city can buy districts once she has Contractor.

## Early game: Ancient–Classical (~T1–60)
Barbarians first: see "Early game" in the playbook.

**Objectives**
- [ ] 4 cities by about T35, 6–8 by T60, and 10+ by T95, not counting conquests (rule 2). Settle on rivers (Hub +2) and coasts (Harbor option). Game 1 stopped at 8 cities against the winner's 25; game 2 had 6 at the halfway point.
- [ ] Meet every civ (see the playbook).
- [ ] First Trader as soon as Foreign Trade completes. Its first route also gives the Currency boost.
- [ ] Currency by about T25. The capital starts its Hub at once and builds the Market right after. Then a Hub in every city.
- [ ] Encampment and Barracks in the capital and in the city nearest the closest civ.
- [ ] Government Plaza in the capital, then the Ancestral Hall.
- [ ] Clear every barbarian outpost. Clearing one boosts Military Tradition, and killing 3 barbarians boosts Bronze Working.
- [ ] Send delegations and open embassies. Declare friendship with every civ except the one we plan to attack first.
- [ ] Classical Republic the turn Political Philosophy completes, or Oligarchy for the Legion war.
- [ ] Pantheon: **City Patron Goddess** (+25% production toward each city's first district). Initiation Rites instead with many camps nearby (+50 faith per outpost cleared, and the unit heals). God of the Forge if the Legion war is planned.
- [ ] Army: one defender per city plus two escorts, with Archers in the city centers. Legions once an Iron mine is built.
- [ ] Improve sea resources with Fishing Boats; the autopilot queues them.

**The Legion war**
- Target: the weakest neighbor whose capital is within about 10 tiles of one of our cities, once the war test passes. A capital defended by Warriors, Spearmen and Archers falls to Legions.
- Army: 4+ Legions, 2 Archers, and a Battering Ram (Masonry) for walls, or Catapults after Engineering.
- Government: Oligarchy (2 military slots, +4 strength for melee units, +20% combat XP), with Agoge for production.
- Take the capital first, then the civ's other cities (rule 16). Then make peace and settle the land around them.

**Tech order** (the autopilot's order)
1. Animal Husbandry, **Archery** first (user rule: Archers are the strongest early unit, clear camps and hold city centers for the rest of the game).
2. Mining, Bronze Working (Encampment, Barracks, Spearman; boost: kill 3 barbarians).
3. Pottery, Writing, **Currency** (Hub, Market; boost: make a trade route).
4. **Iron Working** (Legion; boost: build an Iron mine).
5. Masonry (walls, Battering Ram).
6. The Wheel, Engineering (Bath, Catapult; boost: build Ancient Walls).
7. Horseback Riding, Construction (Terracotta Army).
- Sailing comes right after Iron Working: without it the autopilot's Fishing Boats can't be built, and a game reached the Renaissance without it. On a coastal start, add Celestial Navigation (Harbor) and Shipbuilding (Colossus).
- Cartography (Caravel) follows Stirrups in the Medieval era: two civs stayed unmet past the halfway point without a ship.

**Civic order.** This is the Feudalism beeline (this plan's user rule); Foreign Trade and Political Philosophy are on its path.
1. Code of Laws, **Foreign Trade** (Trader, +1 route, Caravansaries), Craftsmanship.
2. State Workforce (Government Plaza), Early Empire, **Political Philosophy** (Classical Republic, Oligarchy; boost: meet 3 city-states).
3. Games and Recreation, Defensive Tactics, **Feudalism** (Serfdom, Feudal Contract).

**Government and policies**
- **Chiefdom** (1 military, 1 economic):
  - Military: Discipline (+5 against barbarians) while clearing camps; Agoge (+50% production toward Ancient and Classical melee and ranged units) while training units.
  - Economic: Urban Planning, then Colonization (+50% Settler production) while settling, then Caravansaries once the first Trader runs.
- **Classical Republic** (2 economic, 1 diplomatic, 1 wildcard). It gives +1 Housing and +1 Amenity in every city with a district, and +15% Great Person points.
  - Economic: Caravansaries and Colonization while settling, then Caravansaries and Urban Planning (or Land Surveyors to buy tiles). Once Feudalism completes: Caravansaries and Serfdom.
  - Diplomatic: Charismatic Leader (+2 influence: envoys toward the trade and military city-states) or Diplomatic League.
  - Wildcard: Agoge while training units, otherwise a third economic card.
- **Oligarchy** (2 military, 1 economic, 1 wildcard) for the Legion war: Agoge and Conscription in the military slots, Caravansaries, and Colonization or Serfdom in the wildcard.

## Mid game: Medieval–Renaissance (~T60–120)
**Objectives**
- [ ] Every city has a Hub, Market, Encampment and Barracks. Banks in the cities with the best Hub adjacency.
- [ ] Every trade slot filled, mostly international.
- [ ] Gold income of about +50 per turn by T80 and +120 by T110 (scale with map size).
- [ ] Merchant Republic the turn Exploration completes.
- [ ] Governors:
  - Reyna in the capital.
  - Victor in the front-line city.
  - Magnus: Provision while settling, later Black Marketeer (units need 80% fewer strategic resources).
  - Liang: Zoning Commissioner, +20% district production.
- [ ] **Techs stay within 3 of the leader.** We need a unit tier ahead to win wars. At 3 or more behind, every city builds a Campus with a Library and University, and gold buys them; the autopilot does both and tracks the gap. Game 2 fell 24 techs behind; at the halfway point it had 6 cities and 25 science per turn.
- [ ] Civics level with techs (see Economy rules in the playbook).
- [ ] Every civ met: a Caravel explores until `get_victory_progress` lists them all.
- [ ] Professional Army slotted before upgrading Legions to Men-at-Arms.
- [ ] The next war as soon as the war test passes. Army: Knights, Trebuchets or Bombards, Men-at-Arms, Crossbowmen.
- [ ] Terracotta Army right before that war. Great Zimbabwe and Alhambra if the sites exist.
- [ ] Alliances (Civil Service) with civs we won't fight soon. Never with the next target.

**Tech order**
1. Apprenticeship (Man-at-Arms; boost: build 3 mines).
2. Machinery (Crossbowman, Siege Tower).
3. Stirrups (Knight; boost: have Feudalism).
4. Military Engineering (Armory, Trebuchet, Military Engineer).
5. Castles (Alhambra).
6. Mathematics, Education (University), **Banking** (Bank, Great Zimbabwe; boost: have Guilds).
7. Gunpowder (Musketman; boost: build an Armory).
8. **Metal Casting** (Bombard).

**Civic order**
1. Military Tradition, Military Training (Veterancy; boost: build an Encampment).
2. Mercenaries (Professional Army, Trade Confederation; boost: have 8 land units).
3. Medieval Faires (Merchant Confederation; boost: maintain 4 trade routes).
4. **Exploration** (Merchant Republic).
5. Drama and Poetry, Recorded History, Civil Service (alliances; boost: a city of 10).
6. **Guilds** (Town Charters, Traveling Merchants; boost: build 2 Markets).
7. Humanism, **Mercantilism** (Triangular Trade; boost: earn a Great Merchant).
8. Diplomatic Service, The Enlightenment (Free Market).

**Government and policies**
- **Merchant Republic** (1 military, 2 economic, 2 diplomatic, 1 wildcard). It gives +10% gold in cities with a governor and +15% production toward districts.
  - Military: Veterancy (+30% production toward Encampments, Harbors and their buildings) during a peaceful build-up; Professional Army (half-price upgrades) before upgrading; Feudal Contract (+50% production toward Ancient to Renaissance melee, anti-cavalry and ranged units) while training the army.
  - Economic: Caravansaries, then Triangular Trade. The second slot holds Serfdom while Builders are being trained, then Town Charters.
  - Diplomatic: Merchant Confederation and Charismatic Leader.
  - Wildcard: Town Charters while Serfdom holds the economic slot, otherwise Traveling Merchants. During a war, a second military card (Conscription or Retinues).

## Late game: Industrial onward (~T120–end)
**Objectives**
- [ ] A Stock Exchange in every city, powered. Military Academies in the 3–4 best production cities.
- [ ] Big Ben in a river city whose Hub has a Bank. Finish it with a full treasury.
- [ ] Corps (Nationalism), then Armies (Mobilization), trained in Military Academy cities.
- [ ] Take every remaining original capital, one civ at a time, by about T220. Make peace between wars if needed.
- [ ] Fascism the turn Totalitarianism completes, even at peace. Staying in Merchant Republic for its gold delayed the switch for many turns. Peace is when the army must be built and upgraded, and Fascism's +5 strength, 4 military slots, Levée en Masse and Force Modernization serve exactly that.
- [ ] Keep income positive under war upkeep: Levée en Masse, Third Alternative, Ecommerce.

**Tech order**
1. Printing, Siege Tactics, **Military Science** (Line Infantry, Cavalry, Military Academy; boost: kill a unit with a Knight).
2. Astronomy, Scientific Theory, **Economics** (Stock Exchange, Big Ben; boost: build 2 Banks).
3. Industrialization (Factory and Coal Power Plant, which power the Stock Exchanges).
4. Ballistics, Rifling, **Steel** (Artillery).
5. Replaceable Parts (Infantry).
6. Refining, Combustion (Tank).
7. Flight (Aerodrome), Radio, Advanced Flight (Bomber).
8. Advanced Ballistics, Combined Arms, Composites (Modern Armor). Robotics (Giant Death Robot) if the game runs that long.

**Civic order**
1. Colonialism (Native Conquest, Raj).
2. **Nationalism** (Corps, Grande Armée, National Identity, Colonial War).
3. Civil Engineering (Public Works, which replaces Serfdom).
4. Scorched Earth (Total War), Urbanization (Force Modernization), **Mobilization** (Armies, Levée en Masse, Territorial War).
5. Natural History, Mass Media (Propaganda), **Ideology** (Economic Union, Lightning Warfare, Ideological War).
6. **Totalitarianism** (Fascism, Third Alternative, Martial Law).
7. Capitalism (Market Economy, Laissez-Faire), Cold War, Rapid Deployment (Military First), Space Race, Globalization (Ecommerce).

**Government and policies**
- **Fascism** (4 military, 1 economic, 1 diplomatic, 2 wildcard). All units get +5 strength, war weariness is 15% lower, and units get +50% production.
  - Military: Levée en Masse (2 gold less upkeep per unit) and Third Alternative, plus a production card: Military First (Rapid Deployment) when available, else Grande Armée (Industrial-era and older melee, anti-cavalry and ranged units) or Lightning Warfare (cavalry and tanks). The fourth slot: Propaganda (25% less war weariness), or Force Modernization (half-price upgrades) while upgrading.
  - Economic: Triangular Trade, later Ecommerce.
  - Diplomatic: Merchant Confederation, or Raj once we're suzerain of 4 or more city-states.
  - Wildcard: Economic Union and Free Market. Martial Law (25% less war weariness, +4 Loyalty in garrisoned cities) once we hold many conquered cities.
- Until Totalitarianism, stay in Merchant Republic. Take Democracy (15% off gold purchases) only if no war is planned for 15+ turns: it has a single military slot.
- In the Future era: Corporate Libertarianism, where Hubs and Encampments give their cities +10% production, with 5 wildcard slots.

## Fighting the wars of this plan
The war test and how to fight are in the playbook. For Rome:
- Every original capital counts toward the victory. Never raze: a captured city joins our Trading Post network.
- Upgrade path: Legion → Man-at-Arms → Musketman → Line Infantry → Infantry. Slot Professional Army before upgrading the Legions.
- Spend Legion charges on Roman Forts at chokepoints and river crossings near the front.
- **After each capture:**
  - The city gets a Trading Post at once, and a road to the capital if within trade range.
  - Repair pillaged buildings and districts.
  - Queue Hub, Market, Encampment.
  - Send a domestic route from the city to grow it, and station Reyna there if Contractor is free.

## Era score
Dedication order for this plan (the mechanics are in the playbook):
- Classical and Medieval: **Monumentality**, then Free Inquiry.
- Renaissance: **Reform the Coinage**. Stay on Monumentality if many districts are still to come; it lasts through the Renaissance.
- Industrial to Atomic, in an era with planned wars: **To Arms!** In peaceful eras, Reform the Coinage (available through the Modern era).

## What the autopilot does for this plan
[trajan.toml](trajan.toml) sets these; the playbook describes what the autopilot does for every strategy.
- **Research:** the tech and civic orders above; the first civic targets keep the Feudalism beeline.
- **Policies:** an empty slot gets the first card that fits from the plan's list: in economic slots the trade route card, then Serfdom, then the Hub cards; in military slots the gold, upkeep and unit production cards.
- **Dedications:** Monumentality, then Reform the Coinage. Monumentality stays in the Renaissance while half the cities still lack a Hub or an Encampment; To Arms! comes first while at war.
- **Builds:**
  - First: repairs, walls under threat, defenders, builders, a scout (rebuilt if lost), settlers up to 12 cities, a Monument, then Market and Hub while income is low, traders. A Hub ahead of builders once left every resource, Iron included, unimproved for 50 turns: a new city makes 1–3 production, so its Hub takes 30–50 turns.
  - Then the core: Hub, Market, Encampment, Barracks, plus the Government Plaza and Ancestral Hall in the capital.
  - Then amenities and housing (Bath first), Bank, Armory, Stock Exchange, Military Academy, and the Grand Master's Chapel and War Department in the capital.
  - 3 or more techs behind the leader, every city builds a Campus, Library and University.
  - An Industrial Zone only in the 3 best production cities. Theater Square only when nothing else is left.
- **Army:** it trains the strongest melee unit it can, which is the Legion once Iron allows.
- **Gold:**
  - It buys, by worth per gold: Markets, Stock Exchanges, Banks, Libraries, Universities, Military Academies, Barracks, Armories, Monuments, Granaries and Workshops, and walls under threat; then builders, traders and settlers.
  - It keeps a reserve of 100 gold in the Ancient and Classical eras, 250 in the Medieval and Renaissance eras, and 400 from the Industrial era, and buys nothing with less than 50 above it. These are Online amounts, scaled to the game's speed. The war chest is set aside by hand.
  - Trade routes are weighted toward gold and production. Envoys go to trade city-states first, then military ones.
- **Great People:** a Great Merchant, General, Scientist, Engineer or Admiral, with faith and with gold above twice the reserve.
- **Governors:**
  - It appoints Reyna, Victor, Magnus and Liang, taking Provision and Harbormaster early, then Reyna's Tax Collector and Contractor.
  - It posts them: Reyna to the biggest Hub city, Victor to the city nearest a threat (else the farthest one), Magnus to the capital, the others to the most productive free city.
  - It stops for the player when Amani needs a post: a city-state counts her as 2 envoys.
- **World Congress:** B on the Diplomatic Victory resolution against the leader with up to 5 votes; B for Migration Treaty (+5 Loyalty) and Public Relations (half grievances), which suit a warmonger.
- **It stops for the player** when Political Philosophy (Classical Republic or Oligarchy), Exploration (Merchant Republic) or Totalitarianism (Fascism) completes.

## Past games
- **Game 1** (Trajan, Prince, Standard speed, aiming for Science): lost to an AI Technology victory shortly before the turn limit, and finished last in score. The winner had eliminated a neighbor and taken a city-state, ending with 25 cities to our 8.
- **Game 2** (Trajan, Prince, Online speed, aiming for Domination): lost to an AI Diplomatic victory (21 of 20 points) about 30 turns before the turn limit, holding 2 of the 6 original capitals. Barbarians held us to 2 cities for the first quarter of the game and 6 at the halfway point; we finished 24+ techs behind the winner, kept gold in the bank instead of spending it, started the first war in the Modern era, and met the winner only near the end.
- **Game 3** (Trajan, Prince, Online speed, aiming for Domination): lost to an AI Science victory about 6 turns before the turn limit; we finished 5th of 6 in score with 10 cities, 22 techs behind the winner. One city taken early was lost again, and two later wars ended in peace without a capture: our siege (Bombards, then Artillery) stayed below the defense of cities whose owners fielded newer units, and two Oil Wells could not fuel the Industrial army, so it fought at -20. Gold piled up past 3,000 and faith past 4,000 with little left to buy, and Fascism came many turns after it unlocked.
- **Game 4** (Trajan, Prince, Online speed, aiming for Domination): won a Score victory at the turn limit, with 19 cities. We took a neighbor's 4 cities and eliminated it, then took 2 cities from the AI racing for space and diplomacy (4 spaceports, 17 of 20 diplomatic points at its peak). Early sieges bled units to Machine Guns a tech ahead. The turn came from Giant Death Robots after Advanced Power Cells: two of them broke a 400-wall city in two turns. Rivals still finished 10 techs ahead, and two of them sat 4 points short of a Diplomatic victory.
- Their lessons are folded into this file and the playbook.
