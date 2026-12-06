# civ6-autopilot

Play Civilization VI (Gathering Storm) through the [civ6-mcp](https://github.com/lmwilki/civ6-mcp) server with an autopilot. It has three parts:
- **A bridge** (`bridge.py`): one civ-mcp server shared over HTTP, so any shell, script or agent session can drive the game.
- **An autopilot** (`./t`): it plays the routine part of each turn and ends it, and stops when something needs a decision.
- **Strategies and a playbook:** the autopilot follows the active strategy file. The player (an AI agent such as Claude Code, or a person) follows `PLAYBOOK.md` and the strategy's plan.

```
Civ6 (Tuner on) <-TCP-> civ-mcp server <-stdio-> bridge.py (HTTP, 127.0.0.1:8765) <-> ./t, ./civ, agents
```

Civ6 accepts one tuner connection at a time. The bridge holds it and serves it to everyone:
- `/call` runs game commands one at a time, through a lock.
- `/urgent` skips the lock, so a popup can be dismissed while an end turn hangs.

## Requirements
- Civilization VI with Gathering Storm (Steam). Tested on Windows 11. civ6-mcp also supports macOS and Linux, but the autopilot hasn't been tried there.
- civ6-mcp from the fork [agentjoaosilva/civ6-mcp](https://github.com/agentjoaosilva/civ6-mcp) (branch `main`), with Python 3.12+ and [uv](https://docs.astral.sh/uv/). The fork is upstream civ6-mcp plus fixes the autopilot needs that upstream hasn't merged yet (see [Compatibility](#compatibility)).
- A POSIX shell for `./t`, `./civ` and `scripts/` (on Windows: Git Bash).

## Setup
1. **Enable the Tuner in Civ6** and restart the game. On Windows, turn on "Tuner (disables achievements)" in the game options. On macOS and Linux, set `EnableTuner 1` in `AppOptions.txt`. civ6-mcp's README has the details and the recommended settings: Auto End Turn off, windowed mode.
2. **Install civ6-mcp** from the fork:
   ```sh
   git clone https://github.com/agentjoaosilva/civ6-mcp.git
   cd civ6-mcp && uv sync
   ```
   With a game loaded, `uv run python scripts/test_connection.py` checks the tuner connection. To update civ6-mcp later, run `git pull && uv sync` there, then `scripts/bridge.sh restart` here.
3. **Get this repo next to it** (`../civ6-mcp` is the default location):
   ```sh
   git clone https://github.com/agentjoaosilva/civ6-autopilot.git
   cd civ6-autopilot
   cp .env.example .env    # edit it if civ6-mcp is elsewhere, or to choose a strategy
   ```
   No install step: `./t`, `./civ` and the bridge run on civ6-mcp's Python environment, which already has everything they need. To use a separate environment instead, run `uv sync` here and set `CIV6_PYTHON=.venv/Scripts/python.exe` (`.venv/bin/python` on macOS and Linux).
4. **Start a game.** The default strategy plays Rome under Trajan. Load saves by hand from the game's menu.
5. **Start the bridge and check:**
   ```sh
   scripts/bridge.sh start   # waits until the bridge answers; log in var/bridge.log
   ./t CONFIG                # settings and the active strategy
   ./t STATE                 # the game as the autopilot sees it
   ./t DRY                   # what the autopilot would do this turn, without doing it
   ```

## Auto-run
### From a shell
```sh
./t 'AUTO 20'
```
This plays up to 20 turns. Each turn it researches, sets production, buys, moves and fights with units, protects civilians, answers simple AI diplomacy, votes in the World Congress, and ends the turn. It stops **before** ending a turn when something needs a decision. The stop is printed as `NEEDS YOU: ...`, for example a war, a city under attack, a new government to adopt, a rival close to winning, or a governor to post. Decide in the game or with tool calls, then run `AUTO` again.

Each `AUTO` turn prints what the autopilot did, its warnings, the turn's notifications and a one-line time summary. Its memory of the game (`var/auto_state.json`) belongs to one game: loading another game sets it aside and starts a fresh one.

### With Claude Code (or another agent)
Open Claude Code in this folder. [CLAUDE.md](CLAUDE.md) tells the agent how to play: start the bridge, read the playbook and the active strategy, play in `AUTO` batches, take the decisions at each stop, keep you posted and record lessons. A starting prompt:

> Play the Civ6 game that is loaded, with civ6-autopilot. Read CLAUDE.md, PLAYBOOK.md and the active strategy first. Play in AUTO batches and handle every NEEDS YOU stop yourself. Give me one line per batch, and ask me only for what needs me (loading a save, an approval). Keep playing until I say stop.

The bridge runs as long as the terminal or agent session that started it: agent apps end a session's processes when the session ends. If `./t` can't connect, start the bridge again.

## Strategies
A strategy is `strategies/<name>.toml` (the autopilot's settings: research order, policies, build order, purchases, governors, votes) plus `strategies/<name>.md` (the plan in prose). Choose one with `CIV6_STRATEGY` in `.env`. The default is `trajan`, [Rome under Trajan: a gold economy into an early Domination victory](strategies/trajan.md).

[strategies/README.md](strategies/README.md) describes the format and how to write a new strategy. [PLAYBOOK.md](PLAYBOOK.md) holds what every strategy shares: the user rules, the war test, tactics, and lessons from past games.

## Commands
`./t CMD [CMD ...]` runs each argument as one command, in order, for example `./t get_diplomacy STATE` or `./t 'unit_action {"unit_id": ID, "action": "fortify"}'` with an id from `get_units`. `./t HELP` lists the commands.

| Command | What it does |
|---|---|
| `STATE` / `FULL` | A compact state (overview, units that need a look, threats, one line per city) / every unit and city. |
| `AUTO [n]` | The autopilot for up to n turns (default 1). Stops before ending a turn when something needs a decision. |
| `DRY` | One autopilot pass that only prints its decisions. |
| `REVIEW` | The facts for the playbook's "Every 5 turns" review in one printout, one line per item, `!!` on what needs action: rivals near a victory, the tech gap, unmet civs, banked gold and faith, trade routes, garrisons, repairs, unqueued buildings and districts, idle units, loyalty, the government, policy slots, era score. Takes no game action. |
| `END [note]` | A fast end turn: answers simple AI diplomacy, queues World Congress votes, sends end turn and waits for the next turn. Then `STATE`. |
| `SEND [note]` | The server's full `end_turn` (diary, turn events, autosave). Then `STATE`. |
| `POP` | `dismiss_popup` through the lock-free endpoint, for a hung turn. Never while AI diplomacy is on screen. |
| `ARMY + ids` / `ARMY - ids` / `ARMY clear` / `ARMY goal N` | Units kept for a manual campaign (the autopilot leaves them alone) / the number of military units to keep. |
| `PERF [n] [mode]` / `PERF server` / `PERF bridge [reset]` | Where the time goes (below). |
| `CONFIG` | The effective settings and the active strategy. |
| `'tool {json}'` / `'URG tool {json}'` | Any civ-mcp tool, through the lock / lock-free (safe reads and unsticking only). |

`./civ TOOL '{json}'` makes a single call; `./civ --tools` lists the tools and `./civ --schema NAME` describes one. `scripts/march.sh` and `scripts/siege.sh` move or fire a list of units in one go.

`scripts/bridge.sh start|run|stop|restart|status|log` manages the bridge. `run` keeps it in the foreground, for a terminal or an agent's background task.

## Configuration
Settings come from the environment, then `.env`, then the defaults. Real environment variables win over `.env`, and relative paths are relative to this folder. [.env.example](.env.example) lists them all.

| Variable | Default | Meaning |
|---|---|---|
| `CIV6_STRATEGY` | `trajan` | The strategy the autopilot plays. |
| `CIV6_STRATEGY_DIR` | `strategies` | Where strategy files are. |
| `CIV6_MCP_DIR` | `../civ6-mcp` | The civ6-mcp checkout. The bridge runs its `.venv`'s `civ-mcp`. |
| `CIV6_MCP_COMMAND` | | The full command that starts the civ-mcp server over stdio, instead of the one in `CIV6_MCP_DIR`. |
| `CIV6_MCP_LOG_DIR` | `~/.civ6-mcp` | civ6-mcp's logs, read by `PERF server`. |
| `CIV6_PYTHON` | civ6-mcp's `.venv` | The Python for `./t`, `./civ` and the bridge. |
| `CIV6_BRIDGE_HOST`, `CIV6_BRIDGE_PORT` | `127.0.0.1`, `8765` | The bridge's address. |
| `CIV6_VAR_DIR` | `var` | Runtime files: the autopilot's memory, the perf log, game-data caches, the bridge log. |
| `CIV6_TOOL_TIMEOUT` | `900` | Seconds one tool call may take inside the bridge. |
| `CIV6_CALL_TIMEOUT`, `CIV6_URGENT_TIMEOUT`, `CIV6_LUA_TIMEOUT` | `1500`, `60`, `120` | Seconds a client waits for a locked call, a lock-free call and `run_lua`. |
| `CIV6_ENV_FILE` | `.env` | Another settings file. |
| `CIV_MCP_*` | | civ6-mcp's own settings, such as `CIV_MCP_FAST_END_TURN`. The bridge passes them to the server. |

## Performance monitor
Every bridge call made by `./t` is timed and charged to the phase running at the time: research, army, economy and so on, and the `end:` phases of the end turn. `AUTO`, `DRY`, `END` and `SEND` add one record per turn to `var/perf.jsonl`, and each `AUTO` turn prints a one-line summary.

| Report | Shows |
|---|---|
| `./t PERF [n] [auto\|dry\|end\|send\|all]` | The last n turns (default 20 `AUTO` turns): turn time split between the autopilot and the game's end turn, time and calls per phase, the costliest calls, repeated reads (cache candidates), the slowest calls, and the trend as the empire grows. |
| `./t 'PERF server'` | civ6-mcp's own log of the current game (`log_<civ>_<seed>_*.jsonl` in `CIV6_MCP_LOG_DIR`): server time per tool, manual calls included. |
| `./t 'PERF bridge'` | The bridge's counters since it started: calls and time per tool, and time spent waiting for the lock (autopilot and manual calls queueing). `PERF bridge reset` zeroes them. |

Where the time went in a 250-turn game (about 18,000 server calls):
- Unit moves took 38% of the server's time, at about 0.75 s each.
- Lua took 23%, and attacks 11% at about 1.8 s each.
- Reads take 20–150 ms. A `DRY` pass over 16 cities takes about 1 s and 35 calls.

So the levers are fewer moves and attacks per turn, then fewer reads. The game's own AI turn is the rest.

## Tests
```sh
../civ6-mcp/.venv/Scripts/python.exe -I tests/test_offline.py    # or: python3 -I tests/test_offline.py
```
No game or bridge is needed:
- The parsers run on real tool outputs in `tests/fixtures/`, and every bridge call is faked.
- Every strategy in `strategies/` is loaded and checked.
- The settings files and the unit classes are tested too.

When a tool's output format changes, the parser tests fail first. Refresh the fixture from the live game and fix the parser.

## Troubleshooting
- **`./t` can't connect:** start the bridge with `scripts/bridge.sh start`. `scripts/bridge.sh status` shows whether it answers, and the end of its log.
- **The bridge can't reach the game:** the tuner takes one connection. Close FireTuner and any other civ6-mcp server, such as one an MCP client starts from civ6-mcp's `.mcp.json`. Then restart the bridge. If that fails, restart Civ6: the tuner often hangs after a bad handshake.
- **A turn hangs:** run `./t POP` to dismiss popups without the lock. Never do it while AI diplomacy is on screen: it can strand an AI's offer and leave the AI's turn unfinished. Look at the game first. The autopilot gives up on a stuck turn after 2 minutes and names the player whose turn it is.
- **Saves:** load them by hand. civ6-mcp's `restart_and_load` needs Windows OCR support, and `load_game_save` in a running game has crashed Civ6.
- **uv fails inside a sandboxed agent app:** some apps redirect files under the user profile (on Windows, AppData\Roaming), which breaks uv's default folders. Set `UV_PYTHON_INSTALL_DIR` and `UV_CACHE_DIR` to folders you control before `uv sync`.
- **A strategy doesn't load:** the error names the strategy and lists every problem: unknown or missing keys, bad build steps, government unlocks or governor placements.
- **The autopilot stops acting:** a tool's output format may have changed. Run the offline tests.

## Compatibility
Tested with civ6-mcp 1.1.11 (MCP SDK 2; the bridge also works with SDK 1), from the `main` branch of the fork [agentjoaosilva/civ6-mcp](https://github.com/agentjoaosilva/civ6-mcp). That branch is upstream's `main` plus changes that help the autopilot. Three are proposed upstream:
- [lmwilki/civ6-mcp#47](https://github.com/lmwilki/civ6-mcp/pull/47): a fix for `get_gp_advisor`. Without it the autopilot can't activate Great People.
- [lmwilki/civ6-mcp#48](https://github.com/lmwilki/civ6-mcp/pull/48): faster tuner round trips, and an opt-in fast `end_turn` (`CIV_MCP_FAST_END_TURN`).
- [lmwilki/civ6-mcp#49](https://github.com/lmwilki/civ6-mcp/pull/49): an optional streamable HTTP transport. The bridge doesn't need it; it's the upstream way to share one server between clients.

Nine smaller fixes aren't proposed yet:
- The district advisor's budget of 20 calls per turn should reset when the turn changes. Without the fix it resets only in the server's own `end_turn`, so after `END` turns the autopilot may get no district tiles until a `SEND`.
- A city's ranged attack is wrongly reported as already fired when the game lists no targets.
- `unit_action attack` on an enemy city with no unit on its tile fails with `NO_ENEMY`, so siege units can't fire at an ungarrisoned city. The fix targets the city's walls and garrison.
- `unit_action attack` can't target an enemy Encampment or other district with its own defenses, which shoots like a city center. The fix targets the district's walls and garrison.
- After `respond_to_trade` answers an AI's deal, the leader screen can stay up with no session behind it, and the game won't end the turn. The fix closes that view (never a session), there and in `dismiss_popup`.
- `assign_governor` can't post the Ambassador to a city-state: city ids repeat across players and it only searched our own cities. The fix adds an optional `owner_player_id`.
- `propose_trade` accepted any counter-offer the AI sent back, even one that added our strategic resources, Favor and gold per turn to a plain Open Borders swap. The fix clears the working deal first and reports a counter that asks more of us as `COUNTERED`, accepting nothing.
- `get_victory_progress` headed the science race with a fixed "50 VP" while the game's goal can be 25. The fix shows the game's own goal.
- `get_cities` showed a city's "flips in N turns" countdown even while its loyalty rose, because the game counts turns to conversion either way. The fix shows it only while loyalty falls.

Upstream's own `main` also runs the autopilot, minus these changes: Great People stay idle, round trips are slower, and the nine bugs above remain.

## Layout
| Path | What it is |
|---|---|
| `PLAYBOOK.md` | User rules, tactics and lessons for every strategy. Read it first. |
| `strategies/` | Strategy files (`<name>.toml` and `<name>.md`), `defaults.toml`, and the format in `README.md`. |
| `CLAUDE.md` | Instructions for an AI agent playing with this repo. |
| `CONTRIBUTING.md` | How to report a problem and send a change. |
| `bridge.py` | The HTTP bridge to the civ-mcp server (`/call`, `/urgent`, `/perf`, `/tools`, `/schema`, `/shutdown`). |
| `t`, `t.py` | The autopilot and batch runner. |
| `civ`, `c.py` | One tool call. |
| `autopilot/` | The autopilot package. The module map is in `autopilot/__init__.py`. |
| `scripts/` | `bridge.sh` (start and stop the bridge), `env.sh` (settings for the sh scripts), `march.sh` and `siege.sh` (move or fire a list of units). |
| `tests/` | Offline tests, with real tool outputs in `tests/fixtures/`. |
| `var/` | Runtime files, not in git. |
| `.env.example` | Every setting, documented. Copy it to `.env`. |
| `LICENSE` | MIT. |

## Contributing
Bug reports, fixes, strategies and playbook lessons are welcome. [CONTRIBUTING.md](CONTRIBUTING.md) says where a problem belongs, how to report it and how to send a change.

## License and credits
MIT: see [LICENSE](LICENSE).

Built on [civ6-mcp](https://github.com/lmwilki/civ6-mcp) by lmwilki (also MIT), which does the hard part: the FireTuner protocol and the game tools.
