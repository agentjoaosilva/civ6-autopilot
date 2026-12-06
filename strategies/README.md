# Strategies

A strategy is a pair of files:
- `<name>.toml`: the autopilot's settings for the plan: research order, policies, build order, purchases, governors, votes.
- `<name>.md`: the plan in prose, for the player (Claude or a person). It adds to [PLAYBOOK.md](../PLAYBOOK.md), whose user rules and lessons hold for every strategy.

[defaults.toml](defaults.toml) holds what every strategy shares: the numbers behind the user rules, the victory watch, and game data. A strategy file is merged over it: tables merge key by key, and any other value (a number, text or list) replaces the default.

| Strategy | Plan |
|---|---|
| `trajan` (default) | [Rome under Trajan: a gold economy into an early Domination victory](trajan.md) |

## Choosing a strategy
Set `CIV6_STRATEGY` in `.env`, or in the environment for one run:

```sh
CIV6_STRATEGY=trajan ./t CONFIG
```

`./t CONFIG` shows the active strategy, its leader, its first research targets and the strategies available. The autopilot reads the strategy when it starts, so a change applies from the next `./t` command. If the game's leader isn't the strategy's `leader`, the autopilot warns once per game and plays on.

## Writing a new strategy
1. Copy `trajan.toml` to `<name>.toml` and `trajan.md` to `<name>.md`.
2. Rewrite both for the plan. Use game database names (`TECH_...`, `CIVIC_...`, `POLICY_...`, `BUILDING_...`, `DISTRICT_...`, `UNIT_...`, `GOVERNOR_...`). To check a name, query the live game: `./civ run_lua '{"code": "print(GameInfo.Policies[\"POLICY_AGOGE\"] ~= nil)"}'`.
3. Check it: `CIV6_STRATEGY=<name> ./t CONFIG`, then `python -I tests/test_offline.py`. The tests load every strategy in this folder, check that its plan document exists and that its research and policies are game types.
4. Lessons that only hold for the plan go in `<name>.md`; lessons for any strategy go in the playbook.

A strategy that fails to load stops the autopilot with a list of every problem found: unknown keys (typos), missing keys, and bad build steps, government unlocks or governor placements.

## Format
`required` keys must be set by the strategy; the others have a default in `defaults.toml` (or below) that the strategy may override. Gold amounts are Online-speed values: the autopilot scales them to the game's speed.

### `[strategy]`
| Key | | Meaning |
|---|---|---|
| `name` | required | One line naming the plan (shown by `t CONFIG`). |
| `doc` | `<name>.md` | The plan document, relative to this folder. |
| `civilization`, `leader` | none | Game types (`CIVILIZATION_ROME`, `LEADER_TRAJAN`). The autopilot warns once per game when the game's leader differs. |

### `[diary]`
| Key | | Meaning |
|---|---|---|
| `strategic`, `planning` | the name; "Follow the strategy file." | Lines for the diary that the server's own end turn (`t SEND`) asks for. |

### `[research]`
| Key | | Meaning |
|---|---|---|
| `techs`, `civics` | required | Targets in order. The autopilot researches the cheapest available prerequisite of the first target not yet known; prerequisites come from the game database. |

### `[government]`
| Key | | Meaning |
|---|---|---|
| `unlocks` | required | `{ civic, tier, switch_to }` entries, highest tier first. When `civic` is known and the current government is below `tier`, the autopilot stops and asks for the switch to `switch_to` (text for the player). |
| `policies` | required | Policy cards in order of preference. Every turn, each empty slot gets the first unlocked, non-obsolete card that fits it; the turn a civic completes, while the change is free, an obsolete card is replaced the same way (user rule 7). |
| `tiers` | defaults | Game data: the tier of each government. |

### `[era_score]`
Dedications are named by the part after `COMMEMORATION_`: `INFRASTRUCTURE` (Monumentality), `ECONOMIC` (Reform the Coinage), `MILITARY` (To Arms!), `SCIENTIFIC` (Free Inquiry), `INDUSTRIAL`, `EXPLORATION`, `CULTURAL`, `RELIGIOUS`.

| Key | | Meaning |
|---|---|---|
| `dedications_early`, `dedications_late` | required | Choices in order. The early list holds through era `early_through_era` (0 = Ancient), and one era longer while half the cities still lack one of the `core_districts`; then the late list. |
| `early_through_era` | required | See above. |
| `dedication_at_war` | `MILITARY` | Goes first while at war. |
| `dedications_fallback` | defaults | Taken when none of the strategy's choices is offered; then anything offered. |

### `[cities]`
| Key | | Meaning |
|---|---|---|
| `target_cities` | required | Settlers are trained and bought until this many cities exist (condition `below_city_target`). |
| `core_districts` | required | Districts every city should have (`COMMERCIAL_HUB`, without `DISTRICT_`). Used by the dedication choice. |
| `reserve_by_era` | required | Gold kept back in each era (Ancient, Classical, ...; the last value holds for later eras). |
| `min_buy` | required | With less than this above the reserve, nothing is bought. |
| `buy_value` | required | `{ BUILDING_X = worth }`: buildings bought with gold, best worth per gold first. |
| `walls_buy_value` | required | The worth of walls in a city with hostiles near. |
| `behind_in_techs` | required | This many techs behind the leader, the condition `behind` holds. |
| `build` | required | The build order (below). |
| `walls_threat_radius` | 4 | Hostiles this close make a city `threatened`. |
| `frontier_radius` | 7 | Another major civ's city this close makes a city `frontier`. |
| `low_gold_income` | 8 | Gold per turn below this: `low_gold`. |
| `top_production_cities` | 3 | How many cities `top_production` means. |
| `max_settlers` | 2 | Settlers trained or waiting at once. |
| `min_pop_for_settler` | 2 | A city trains settlers and traders from this size. |

### `[cities].build`: the build order
An idle city takes the first item it can build from the steps whose condition holds, in order. Each step is `{ when = ..., items = [...] }`:
- `when` is a condition, or a list of conditions (any of them); without `when` the step always applies.
- `items` are game types the city may build (`BUILDING_MARKET`, `DISTRICT_COMMERCIAL_HUB`, `UNIT_BUILDER`, `PROJECT_...`), plus:
  - `DEFENDERS`: the best unit for the army's mix, from the game database (melee, or ranged while ranged units are fewer than half the melee ones). Every civ's unique units count.
  - A name ending in `*` means every option with that prefix, such as `REPAIR:*` (repairs) or `PROJECT_ENHANCE_DISTRICT*`.
- Districts are placed on the district advisor's best tile.

| Condition | Holds when |
|---|---|
| `always` | always |
| `low_gold` | gold income is below `low_gold_income` |
| `threatened` | a hostile unit is within `walls_threat_radius` of the city |
| `frontier` | another major civ's city is within `frontier_radius` of the city |
| `short_of_army` | the army is below its size goal (`[army]`, `t 'ARMY goal N'`) and no city is training a unit |
| `no_scout` | we have no scout and no city is training one (one city takes it) |
| `below_city_target` | cities plus settlers are below `target_cities`, the city has `min_pop_for_settler`, and fewer than `max_settlers` settlers exist |
| `needs_builder` | builder tasks are waiting and builders are few (fewer than half the cities plus one), or an urgent task waits; and no city is training one |
| `free_trade_route` | a trade route slot is free, no city is training a trader, and the city has `min_pop_for_settler` |
| `capital` | the city is the capital |
| `unhappy` | the city's amenities are negative |
| `housing_tight` | the city is within 1 of its housing |
| `behind` | we are `behind_in_techs` or more techs behind the leader |
| `top_production` | the city is one of the `top_production_cities` most productive |

### `[trade]`
| Key | | Meaning |
|---|---|---|
| `weights` | required | `{ Food, Prod, Gold, Sci, Cul, Faith }`: an idle trader takes the route with the best weighted yields (domestic routes count both ends). |
| `city_state_priority` | required | City-state types for envoys, first preferred: `Trade`, `Militaristic`, `Industrial`, `Scientific`, `Cultural`, `Religious`. Envoys go to the city-state closest to its next envoy bonus, then by this order. |
| `quest_bonus` | 4 | Added to a route that completes a city-state quest. |

### `[congress]`
| Key | | Meaning |
|---|---|---|
| `diplo_votes` | required | Votes (as Favor allows) for B on the Diplomatic Victory resolution against the rival with the most points. |
| `option_b` | required | Resolutions (`WC_RES_...`) voted B; every other resolution gets one vote on A. A resolution that targets a player targets us. |

### `[governors]`
| Key | | Meaning |
|---|---|---|
| `order` | required | Governors (`GOVERNOR_THE_MERCHANT`, ...) in the order titles are spent on them. |
| `promotions` | required | Governors and promotions (`GOVERNOR_PROMOTION_...`) in order: a governor is appointed, a promotion is taken. Then any promotion of a governor in `order`. |
| `placement` | required | `{ GOVERNOR_X = rule }`: where an idle governor goes. A governor without a rule goes to the most productive free city. |

| Placement rule | City |
|---|---|
| `largest:<DISTRICT>` | the biggest city with that district (`largest:COMMERCIAL_HUB`), else the biggest city |
| `front` | the city nearest a hostile unit, else the farthest from the capital |
| `capital` | the capital, if free |
| `productive` | the most productive free city |
| `ask` | stop and ask the player (an Ambassador may be better in a city-state) |

### `[great_people]`
| Key | | Meaning |
|---|---|---|
| `classes` | required | Great Person classes to recruit with faith and gold, best first, as the game names them (`Great Merchant`, `Great General`, ...). |
| `faith_min` | 100 | The least faith worth spending on a Great Person or a land unit. |
| `gold_min`, `gold_reserves` | 300, 2 | Great People are bought with the gold above `gold_reserves` times the reserve, once that spare gold reaches `gold_min`. |

### `[civilians]`, `[army]`, `[watch]` and `[review]`
The numbers behind the user rules, the victory watch and `t REVIEW` (`[review]`: the gold above the reserve and the faith it calls banked), in [defaults.toml](defaults.toml), with a comment on each. A strategy may override them, for example a larger `escorts` count for a wide plan or a lower `tech_alert` for a science plan.
