# SPD-AI

Windows desktop bridge for a fixed Rogue → Assassin → Smoke Bomb player in Shattered Pixel Dungeon 4.0.3. The `spd-ai-windows` branch runs autonomous floor 1 exploration with optional melee combat, collection and resource management. `main` preserves the Phase 1 specifications.

## Watch the Rogue manage supplies

From an initialized Windows environment run `.\.venv\Scripts\python.exe -B -m bridge.survival --show --max-actions 80`. Watch the Rogue explore, fight, seek loot, verify pickups and manage food, equipment and healing. This is a deterministic baseline. The default run may end before hunger starts. See [survival](docs/SURVIVAL.md).

## Watch the Rogue explore and fight

Use Windows Python 3.14, JDK 17, a working desktop graphics session and the [official Windows 4.0.3 release](https://github.com/00-Evan/shattered-pixel-dungeon/releases/tag/v4.0.3). Extract the package to `$HOME\Downloads\ShatteredPD-v4.0.3-Windows` or provide the extracted directory with `--game`. The normal desktop profile must already have earned the Rogue unlock.

From the repository root in PowerShell, run the venv command once and then start the demo.

```powershell
git switch spd-ai-windows
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -B -m bridge.combat --show --max-actions 30
```

[Combat mode](bridge/combat.py) takes one decision at a time. It explores, approaches, holds, attacks or retreats, then resumes exploration once no hostile remains visible. Watch the HP, XP, visible health bands and confirmed defeats in PowerShell. The default budget is 80 actions, including waits and attacks. See the [30-turn live run](docs/PHASE4_RUN.md). Dungeon layouts and outcomes vary.

Ordinary melee is enabled for marsupial rats and sewer snakes. The controller stops on unsupported enemies, an unsupported prompt, a blocked turn, no safe route, exhausted limits or game end. It can still take damage or die. Use survival mode for equipment decisions. Cloak use and training remain pending.

## Watch exploration only

To stop at the first enemy sighting, use the original command.

```powershell
.\.venv\Scripts\python.exe -B -m bridge.explore --show
```

Python starts the official game in a disposable profile. The Rogue chooses a route toward doors and the edge of the known map. Watch the steps in the game window and follow the coordinates, clock, known cell count and HP in PowerShell. The window stays open for four seconds at the end. Omit `--show` to hide it. Set `$env:SPD_AI_JDK` to the JDK root if needed.

The explorer stops when an enemy appears, a step is blocked, no suitable route remains, the game ends or the step limit is reached. Use `--max-steps 20` to shorten the default 80-step budget. Each dungeon is random. In one Windows demonstration the Rogue opened doors on steps 4 and 18, expanded its map from 81 to 204 cells and stopped next to a marsupial rat. The separate attack interface supports ordinary adjacent melee.

To repeat the original one-turn test instead, run `.\.venv\Scripts\python.exe -B -m bridge.demo --show`. It checks two identical reads followed by a single WAIT.

Only a copy of the earned badge file enters the worker. No save slot or game binary is edited in the original installation. The game currently accepts WAIT, MOVE, OPEN_DOOR, ATTACK, PICK_UP, EQUIP, UNEQUIP, IDENTIFY and USE_ITEM. No model has been trained.

## Run tests

The explorer prints ordinary sight distance, currently visible cells and total known cells separately. [Vision and memory](docs/VISION_AND_MEMORY.md) describes how the agent handles fog, lighting and per-floor history. To check the planner against generated Demon Halls, boss and final-floor entrances in an isolated JVM, run the following from PowerShell.

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p live_projection.py -v
```

This checks decisions on generated observations. All playable demos start on floor 1. Only exploration-only mode stops on sight.

The first command checks the fixed build, exploration, memory, combat, equipment and resource decisions. The second launches the game and verifies isolation using the default package location. Close the regular game first so its own saves do not change during the integrity check.

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p "live_*.py" -v
```

See the [bridge contract](docs/GAME_ADAPTER_SPEC.md), [fixed build](config/rogue_build.json) and [engineering handover](AGENTS.md).
