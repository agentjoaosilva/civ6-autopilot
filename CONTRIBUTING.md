# Contributing to civ6-autopilot

Bug reports, fixes, new strategies and lessons for the playbook are all welcome. [README.md](README.md) explains the setup. This file explains where a problem belongs, how to report it and how to send a change.

## Where a problem belongs
civ6-autopilot drives the game through [civ6-mcp](https://github.com/lmwilki/civ6-mcp). Before you report a problem, check which side it is on:
- **Here:** the autopilot does the wrong thing with the right data, a `./t` command or the bridge fails, or a strategy or the docs are wrong.
- **civ6-mcp:** a tool returns wrong data or fails when you call it on its own, with `./civ TOOL '{json}'`. Report it to [lmwilki/civ6-mcp](https://github.com/lmwilki/civ6-mcp/issues). If it comes from one of the fork's changes listed under [Compatibility](README.md#compatibility), report it here.
- **The game:** Civ6 itself crashes or hangs. [Troubleshooting](README.md#troubleshooting) lists the known cases and how to avoid them.

## Reporting a bug
Open an issue with:
- what you ran, what happened and what you expected, with the output;
- `./t STATE` if the game state matters, and `./t PERF` if the problem is speed;
- the strategy (`./t CONFIG`), your OS, the game version, your mods, and the civ6-mcp commit (`git -C ../civ6-mcp log -1 --oneline`);
- for a bridge problem, the end of its log (`scripts/bridge.sh log`).

Remove anything personal before you paste: paths often contain your user name. Never paste your `.env`.

## Sending a change
Small fixes can go straight to a pull request. For a bigger change, such as a new command, a new setting or a change to how the autopilot decides, open an issue first to agree on the approach.

1. Fork the repo and create a branch named for the change's reason: `fix/<topic>` for code, tests, tools or docs, `playbook/<topic>` for a lesson (see Adding a lesson).
2. Make the change, following the rules below.
3. Run the offline tests. They need no game and no bridge, and any Python 3.12 or later will do:
   ```sh
   python3 -I tests/test_offline.py    # on Windows: python, or ../civ6-mcp/.venv/Scripts/python.exe
   ```
4. If the change affects play, try it on a live game too: `./t DRY`, then a few `AUTO` turns.
5. Open a pull request with one change in it. Say what changed, why, and what you tried in the game.

### Rules for code
- **No hardcoded values:**
  - Paths, hosts, ports and timeouts are settings, read through `autopilot/config.py`. Document a new setting in `.env.example` and in the README's configuration table.
  - Plan choices (orders, thresholds, priorities) belong in the strategy files, not in code. A new strategy key goes in `plan.FIELDS` and in `strategies/README.md`, with a default in `strategies/defaults.toml` unless every strategy must set it.
- **In Lua, our player is `Game.GetLocalPlayer()`**, never player 0. Lua runs in two contexts: `gamecore` reads the game; `ingame` drives the UI and has some reads gamecore lacks. The module map is in `autopilot/__init__.py`.
- **Dependencies:** the autopilot and the tests use only the standard library, and the bridge's few dependencies are in `pyproject.toml`. Ask in an issue before adding one.
- **Tests:** add a check to `tests/test_offline.py` with a fix or a new decision. When a tool's output format changes, refresh its fixture in `tests/fixtures/` from a live game, then fix the parser.
- **Docs:** keep `README.md` (commands and settings), `./t HELP` and `strategies/README.md` (strategy keys) in step with the change.
- **Files** use LF line endings (`.gitattributes` sees to it). `t`, `civ` and `scripts/*.sh` stay executable; on Windows, add a new script with `git add --chmod=+x`.
- **Nothing personal or local:** no `.env`, `var/`, logs or saves, and no user names, emails or absolute paths.
- **Commits:** a short summary line, then what changed and why. A fix and a lesson go in separate commits and separate pull requests, so the history shows why each change was made.

## Adding a strategy
A strategy is two files: `strategies/<name>.toml` for the autopilot and `strategies/<name>.md`, the plan for the player. [strategies/README.md](strategies/README.md) gives the format and the steps. In short:
- Start from a copy of `trajan.toml` and `trajan.md`, and use game database names (`TECH_...`, `POLICY_...`).
- Check it with `CIV6_STRATEGY=<name> ./t CONFIG` and the offline tests, which load every strategy.
- Add it to the table in `strategies/README.md`.
- In the pull request, say what you played it on (difficulty, map size, speed) and how far it got.

## Adding a lesson
[PLAYBOOK.md](PLAYBOOK.md) and the strategy plans hold what past games taught. A new lesson is welcome when it holds beyond one game:
- **Where:** a lesson for any strategy goes in its section of `PLAYBOOK.md`. A lesson for one plan goes in `strategies/<name>.md`, and a change to what the autopilot does for that plan in `strategies/<name>.toml`.
- **How:** write the lesson, not the story. No turn numbers, no names of one game's rivals, no record of single deals; a short clause of evidence is fine. Give turn counts at Online speed.
- **User rules:** the numbered rules in `PLAYBOOK.md` are standing instructions that every strategy plays by. Propose a change to one in an issue first.

## Working with Claude Code
[CLAUDE.md](CLAUDE.md) gives an agent the same rules, so Claude Code follows them when it changes the code or records a lesson. Review its changes as you would your own before you open a pull request, especially for personal details and for lessons that tell one game's story.

## License
civ6-autopilot is under the [MIT License](LICENSE). By contributing, you agree that your contributions are licensed under it too.
