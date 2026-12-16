# SPD-AI

Windows desktop bridge for a fixed Rogue → Assassin → Smoke Bomb player in Shattered Pixel Dungeon 4.0.3. The `spd-ai-windows` branch runs the first live demonstration. `main` preserves the Phase 1 specifications.

## Watch Python play one turn

Use Windows Python 3.14, JDK 17, a working desktop graphics session and the [official Windows 4.0.3 release](https://github.com/00-Evan/shattered-pixel-dungeon/releases/tag/v4.0.3). Extract the package to `$HOME\Downloads\ShatteredPD-v4.0.3-Windows` or provide the extracted directory with `--game`. The normal desktop profile must already have earned the Rogue unlock.

From the repository root in PowerShell, run the venv command once and then start the demo.

```powershell
git switch spd-ai-windows
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -B -m bridge.demo --show
```

The client compiles a separate Java launcher, opens the real game in a disposable profile, starts a fresh Rogue, compares two observations, sends WAIT and checks that the game clock advances exactly one tick. The spectator window closes automatically. Omit `--show` to hide it. Set `$env:SPD_AI_JDK` to the JDK root if needed.

Only a copy of the earned badge file enters the worker. No save slot or game binary is edited in the original installation. The game currently accepts WAIT, MOVE and OPEN_DOOR. No model has been trained.

## Run tests

The first command runs the configuration tests. The second launches the game and verifies isolation using the default package location. Close the regular game first so its own saves do not change during the integrity check.

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p "live_*.py" -v
```

See the [bridge contract](docs/GAME_ADAPTER_SPEC.md), [fixed build](config/rogue_build.json) and [engineering handover](AGENTS.md).
