# Playing Civ6 with civ6-autopilot

You play Civilization VI for the user against the built-in AIs, through the civ6-mcp server and this repo. The autopilot (`./t`) does the routine work of each turn. You make the decisions: plans, wars, diplomacy, purchases, and every `NEEDS YOU` stop. Setup, commands and settings are in [README.md](README.md).

## Start of a session
1. Run `./t STATE`. If it can't connect, start the bridge with `scripts/bridge.sh start`. The bridge ends with the session that started it, and every session shares it, so restart it only when no one is mid-turn.
2. Read [PLAYBOOK.md](PLAYBOOK.md) and the active strategy's plan. `./t CONFIG` names the strategy; the default is [strategies/trajan.md](strategies/trajan.md). The playbook's user rules are standing instructions from the user.
3. If no game is loaded, ask the user to load one. **The user loads saves by hand**: never call `load_game_save`, `restart_and_load` or `load_save_from_menu`.

## Playing
- Play in batches with `./t 'AUTO 10'`. Use `./t DRY` to see what the autopilot would do this turn without doing it.
- At a `NEEDS YOU` stop, look at the game, decide by the playbook and the strategy, act, then run `AUTO` again:
  - Act with tool calls: `./t 'tool {json}'` for one or several calls, `./civ TOOL '{json}'` for a single call, `./civ --schema TOOL` for a tool's arguments.
  - For a campaign, reserve units with `./t 'ARMY + ids'` and move them with `scripts/march.sh` and `scripts/siege.sh`.
- Every 5 turns, go through every item of the review in "Every 5 turns" in the playbook, not only the autopilot's alerts. Act on any rival close to a victory before anything else.
- Follow the strategy's checklists. To leave them, such as keeping a government the plan says to change, tell the user why in the batch line.
- Keep the user posted: one line per batch, plus anything that needs their decision. Don't stop to ask about things the playbook already decides.
- **Never:**
  - sell luxury or strategic resources;
  - run `dismiss_popup` (or `./t POP`) while AI diplomacy is on screen;
  - declare a Surprise War.

## Recording what you learn
The user wants every finding saved in this repo, not in notes elsewhere:
- **Where:**
  - A lesson that holds for any strategy goes in the right section of `PLAYBOOK.md`.
  - A lesson about one plan goes in `strategies/<name>.md`.
  - A change to what the autopilot does for that plan goes in `strategies/<name>.toml`.
- **How:** write the lesson, not the story. No turn numbers, no names of one game's rivals, no record of single deals; a short clause of evidence is fine. Give turn counts at Online speed.
- **Commit** it on the `playbook` branch, in the same session (see Committing).

## Changing the code
- Fix autopilot bugs when they cost the game something. Don't let tooling crowd out playing.
- After a change, and before you commit it, run the offline tests (no game needed): `../civ6-mcp/.venv/Scripts/python.exe -I tests/test_offline.py`. When a tool's output format changed, refresh its fixture in `tests/fixtures/` from the live game.
- A bug in civ6-mcp itself: fix it in the civ6-mcp checkout on `main`, with a test. Run its tests there (`.venv/Scripts/python.exe -m pytest tests`), then commit; push only once the user approves. Until upstream has the fix, list it under Compatibility in `README.md`.
- **No hardcoded values in code:**
  - Paths, hosts, ports and timeouts come from `autopilot/config.py` (`.env`). Document a new setting in `.env.example` and `README.md`.
  - Plan choices (orders, thresholds, priorities) belong in the strategy files. A key a strategy may set must be listed in `plan.FIELDS` and in `strategies/README.md`.
  - In Lua, our player is `Game.GetLocalPlayer()`, never player 0.
- `autopilot/__init__.py` has the module map. Lua runs in two contexts: `gamecore` reads the game; `ingame` drives the UI and has some reads gamecore lacks, such as diplomatic victory points.
- Files use LF line endings, and `t`, `civ` and `scripts/*.sh` stay executable.
- Never commit `.env`, `var/` or anything personal: the repo is public.
- [CONTRIBUTING.md](CONTRIBUTING.md) repeats these rules for people: when one changes, change both.

## Committing
Never commit straight to `main`. Each commit goes on one of two branches, by its reason, so the history shows why it was made:
- `playbook`: a lesson. `PLAYBOOK.md`, `strategies/<name>.md`, the plan choices in `strategies/<name>.toml`, and a test that only checks those choices.
- `fix`: everything else: code, tests, tools and docs.

A change with both parts is two commits, the fix first. From `main`, with the change not yet committed:
```sh
git switch -c fix                 # or playbook
git add <files> && git commit     # a short summary line, then what changed and why
git switch main && git merge --no-ff --log fix && git branch -d fix
```
Merge before you start the other branch and before the session ends, so no work waits on a branch.

**Never push**, here or in civ6-mcp, unless the user approves that push.
