"""Civ6 autopilot over the civ-mcp bridge (bridge.py). Entry point: t.py -> cli.main.

  cli        the commands (STATE, AUTO, DRY, REVIEW, END, PERF, ARMY, CONFIG, raw tool calls)
  turn       one pass over the turn (plan_and_act), the AUTO loop, the state printouts
  config     settings from the environment and .env: paths, the bridge address, the strategy
  plan       the active strategy as constants (strategies/<name>.toml over strategies/defaults.toml)
  gamedata   unit classes from the game database (civilian, melee, ranged, siege, land combat)
  research   techs, civics, government switches, policy slots, dedications
  cities     production (the strategy's build order), purchases, garrisons, upgrades, Great People
             patronage, governors, envoys, trade routes
  army       city-center shots, attacks, captures, promotions, barbarian camps, standby
  civilians  protecting builders and settlers, escorts, settling, builders, Great People
  watch      victory watch: rivals close to winning, the tech gap, unmet civs
  review     REVIEW: the facts of the playbook's every-5-turns review in one printout (read-only)
  endturn    AI diplomacy answers, World Congress votes, fast and full end turn
  core       pass state, act(), cached game reads, the memory file, hex grid
  parse      parsers for tool output (pure functions, tested offline)
  lua        Lua snippets run in the game
  client     HTTP calls to the bridge, each timed for perf
  perf       performance monitor: perf.jsonl and the PERF reports
"""
