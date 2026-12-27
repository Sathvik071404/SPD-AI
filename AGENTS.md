# SPD-AI handover

## Project overview

Build an independent hybrid reinforcement learning player capable of completing official Shattered Pixel Dungeon with a fixed Rogue build. This repository includes a working Windows game bridge and its specifications. Read the detailed documents before implementing a subsystem.

## Supported Platform

- Current desktop target: Windows only. The new tournament request explicitly permits display-free Windows and Linux (Kaggle) workers.
- Other platforms: Out of scope.
- Do not modify unrelated platform modules.
- Do not introduce cross-platform compatibility work.
- Future platform support requires explicit user approval.

These restrictions apply to every coding agent, including development, tests, execution, setup, documentation and build configuration. Use Windows PowerShell commands. Do not change Android, iOS, Linux, macOS or other platform code or builds. Prefer separate Windows integration code in this repository. Before any shared-source edit inspect all consuming platforms. If unavoidable, document why, affected components, behavioral impact on other platforms and how to isolate or reverse the change.

## Non-negotiable constraints

- Every phase must demonstrate working behavior inside the actual Windows game. Test on a real Rogue run and record the result before claiming completion.
- No Shatterfish code, architecture, bots, dependencies or training infrastructure. Use only the official game as the game foundation. Design all AI-side components independently.
- Rogue only, Assassin only, Smoke Bomb only. Enforce the exact JSON targets. Never silently alter the build, randomize selections, exceed ranks, allocate alternatives or inject progression.
- Never expose unseen enemies, secret terrain, hidden traps, unrevealed items, private stats or unexplored information through observations, masks, rewards, errors, logs or terminal data.
- Verify mechanics in the pinned source and supplied references. Label unresolved behavior. No generic LLM gameplay training.
- Preserve original game files, personal saves, badges and preferences. Keep upstream sources, local screenshots and packaged binaries outside Git. User authorized uploading the pinned 4.0.3 `app/` files, `bridge/` + `config/`, current policy checkpoint, and private copies of `badges.dat` + `journal.dat` solely to the user's **private** Kaggle dataset/kernel for parallel headless Linux training (never public, never committed to Git).
- Keep `main` at Phase 1 checkpoint `ea0b58716f7a0d0485a49c964d6b25c41e5de17e`. Develop and push each meaningful milestone to [origin/spd-ai-windows](https://github.com/Sathvik071404/SPD-AI/tree/spd-ai-windows). Check status first, stage only intended files and verify the remote. Preserve unrelated work and history.

## Technology stack

Official Java desktop game and Windows adapter, UTF-8 JSON lines and Python 3.14. Planned training stack includes Gymnasium, NumPy, PyTorch, Stable-Baselines3 PPO, sb3-contrib MaskablePPO and TensorBoard. The current Python code uses the standard library.

## Current architecture

Windows child JVM with a dedicated profile, game-thread input and public snapshots over stdin/stdout to Python. Four operations are `reset_game`, `get_observation`, `perform_action` (WAIT, MOVE, OPEN_DOOR, ATTACK, PICK_UP, EQUIP, UNEQUIP, IDENTIFY, USE_ITEM) and `get_game_status`. Java runs the real release game through LWJGL3 with its window hidden by default. Opt-in bridge.survival adds loot routing, public gear evaluation and conservative supply use. Opt-in bridge.combat delegates exploration to Explorer and selects melee, approach, repositioning, a bounded wait or retreat only on fresh sightings. The scripted Python explorer searches known cells for doors and the edge of explored terrain, checks the public mask and sends one step at a time. Future Python work includes progression and a masked policy with a map CNN, two MLPs, feature fusion, actor and critic. No training environment or model exists.

## Fixed Rogue build

[config/rogue_build.json](config/rogue_build.json) version 1 targets game 4.0.3, code 932. A release profile needs Rogue unlocked via 10 surprise attacks in one eligible game. Start Rogue without subclass or armor ability. Choose Assassin with Tengu's Mask and Smoke Bomb with the Dwarf King's Crown on worn armor.

| Tier | Targets | Total |
|---|---|---:|
| 1 | Protective Shadows 2, Sucker Punch 1, Cached Rations 2 | 5 |
| 2 | Mystical Meal 1, Inscribed Stealth 2, Wide Search 1, Silent Steps 2 | 6 |
| 3 | Enhanced Lethality 3, Assassin's Reach 3, Enhanced Rings 2 | 8 |
| 4 | Hasty Retreat 4, Body Replacement 2, Heroic Energy 4 | 10 |

13 talents, 29 ranks. Leave surplus points unused. Purchase order is undecided. JSON member order is not a purchase schedule.

## Repository structure

- [Rogue mechanics](docs/ROGUE_MECHANICS_SPEC.md) covers source locations, every selected rank, interactions and screenshot comparison.
- [Game adapter](docs/GAME_ADAPTER_SPEC.md) covers the lifecycle, protocol, visibility rules and integration acceptance tests.
- [Agent actions](docs/AGENT_ACTION_SPEC.md) defines 32 proposed inputs, prompt handling and masking.
- [AI architecture](docs/AI_ARCHITECTURE.md) covers encoding, environment semantics, PPO and evaluation.
- [Build validation](tests/test_rogue_build.py) independently pins metadata, selections, ranks, budgets and unlocks.
- [WindowsGame.java](bridge/java/WindowsGame.java) hosts the isolated release game. [Bridge.java](bridge/java/Bridge.java) owns decisions. [Protocol.java](bridge/java/Protocol.java) handles request framing and replay protection.
- [FloorView.java](bridge/java/FloorView.java) projects local sight using [Vision.java](bridge/java/Vision.java). Java sends only current cells with a stable origin per depth and branch. [Projection tests](tests/live_projection.py) run [paired states](tests/java/FloorViewTest.java) and [generated floors](tests/java/VisionTest.java) against official classes.
- [Spatial memory](bridge/memory.py) stores per-episode terrain and separate sightings. [Memory tests](tests/test_memory.py) cover variable vision, revisits, stale sightings and large maps. Read [vision and memory](docs/VISION_AND_MEMORY.md) before extending navigation.
- [StepActions.java](bridge/java/StepActions.java) derives nine base slots and additional public combat and item choices. [CombatView.java](bridge/java/CombatView.java) projects public combat information. [Explorer](bridge/explore.py) chooses steps and [planner tests](tests/test_explore.py) check routing and stops.
- [SurvivalController](bridge/survival.py) proposes actions with [strategy.py](bridge/strategy.py). [InventoryView](bridge/java/InventoryView.java) and [ItemActions](bridge/java/ItemActions.java) supply public facts and supported item inputs. Read [survival](docs/SURVIVAL.md) and the [selector contract](docs/AI_ARCHITECTURE.md) before extending them.
- [CombatController](bridge/combat.py) consumes public snapshots and action masks. See [unit tests](tests/test_combat.py), [real combat regression](tests/live_combat.py) and the [30-turn Windows record](docs/PHASE4_RUN.md).
- [client.py](bridge/client.py) builds and launches a private JVM. [demo.py](bridge/demo.py) runs the one-turn acceptance sequence.
- [README.md](README.md) gives the Windows quick start. [Bridge guard tests](tests/test_bridge_config.py) and [live integration tests](tests/live_bridge.py) protect this milestone. LICENSE remains unchanged.

## Completed work

Initial specification milestone, 2026-12-16. Cloned the existing main branch into `C:\SPD-AI`. Verified [official v4.0.3](https://github.com/00-Evan/shattered-pixel-dungeon/releases/tag/v4.0.3) at `0fbf411d7e785c4cd99e2459d5361e2c534d65f6`. Compared 1,444 local files with Git blob hashes for Java and properties under core/src and desktop/src plus root build.gradle. Zero differences. Inspected Windows package metadata and all 24 JPGs. No upstream edits or gameplay session.

Created the original seven files including this handover. Phase 1 commits covered build and tests (`dd4fdb8`), mechanics (`7ae9ac5`), contracts (`f3363d9`), AI design (`c3b28f5`) and handover (`ea0b587`).

### Phase 2 · Windows bridge

Phase 2 began 2026-12-17 on `spd-ai-windows` from the verified checkpoint. Added .python-version and .gitignore, updated this handover and docs/AI_ARCHITECTURE.md. Created the local venv and verified all four configuration tests with Python 3.14.11.

Added the three Java files above and corrected docs/GAME_ADAPTER_SPEC.md. Compiled with `javac --release 17 -encoding UTF-8 -cp "$win\app\*" -d build\classes (Get-ChildItem bridge\java\*.java).FullName`. A temporary Python 3.14 subprocess probe verified reset, two unchanged reads at tick 0, WAIT to tick 1 and ready status in fresh JVMs using JDK 25 and 17. The user earned UNLOCK_ROGUE in the official game. Only a temporary copy of badges.dat was used. The release class check passed. The separate starter attempt ended without the badge. No starter code is part of the agent.

Added bridge/client.py and bridge/demo.py, tightened Protocol.java framing, added spectator display in WindowsGame.java and updated docs/GAME_ADAPTER_SPEC.md and docs/AGENT_ACTION_SPEC.md. Both demo commands below passed on Python 3.14.11 with Microsoft JDK 17. SHA-256 comparisons before and after matched all 227 Windows game files and 5 personal profile files.

Added tests/test_bridge_config.py and tests/live_bridge.py. Updated README.md, docs/GAME_ADAPTER_SPEC.md and AGENTS.md. The six unit tests and three live tests passed, including a second WAIT after stale, replayed and invalid attempts, locked-profile refusal, malformed messages, timeout teardown and profile integrity.

### Phase 3A · Dungeon observation

Added FloorView.java, tests/live_projection.py and tests/java/FloorViewTest.java. Updated Bridge.java, bridge/demo.py, tests/live_bridge.py, docs/GAME_ADAPTER_SPEC.md and this handover. The demo below returned 80 known cells in one unseeded real run. Two reads were identical and WAIT advanced tick 0 to 1. All four live tests passed including paired hidden-state and fog memory checks. The fixture sets up temporary preferences and the release version before creating official level objects.

### Phase 3B · Movement and masking

Added bridge/java/StepActions.java. Updated Bridge.java, Protocol.java, bridge/demo.py, tests/live_bridge.py, tests/java/FloorViewTest.java, README.md, both interface specifications and this handover. A Python GameClient probe taking the first enabled direction walked from [0,0] to [0,-5] over five ticks, expanding terrain memory from 72 to 108 cells. All five live tests passed, including rejection of unsupported entrance steps, extra parameters and distant moves, with no progress on rejection. The paired-state fixture compares candidates and masks as well as observations.

### Phase 3C · Autonomous exploration

Added bridge/explore.py and tests/test_explore.py. Updated tests/live_bridge.py, README.md, docs/AI_ARCHITECTURE.md, docs/GAME_ADAPTER_SPEC.md and AGENTS.md. Ran the visible exploration command below. The Rogue walked 18 steps from [0,0] to [-8,15], opened doors at ticks 4 and 18 and increased known cells from 81 to 204. It stopped at 20/20 HP on seeing a marsupial rat at [-8,16]. Three more hidden-window demos stopped on sight at 22, 16 and 5 steps. One live regression stopped at 3 steps with 80 to 132 known cells. These are unseeded examples, not performance targets.

Final rerun on Windows Python 3.14 used the commands below plus `-m bridge.explore --max-steps 1`. The limit stopped after one move, WAIT advanced exactly one tick, all ten unit tests and six integration tests passed. The final exploration regression stopped on sight after two steps (81 to 123 known cells). Package and personal profile hashes and modification times matched.

### Phase 3.5 · Variable visibility

Added bridge/java/Vision.java, tests/java/VisionTest.java and [vision notes](docs/VISION_AND_MEMORY.md). Updated Bridge.java, FloorView.java, demo.py, FloorViewTest.java, live_projection.py, live_bridge.py and this handover. The demo and both suites below passed (10 unit and 6 integration tests). Real floor 1 reported sight 8, sense 1, no active vision effects and zero torches. The explorer moved 16 steps, 64 to 136 known cells. A separate test JVM generated depths 21–26 using the release classes and compared entrance FOVs. Recorded distances were 5, 4, 2, 2, 4, 4. No gameplay progression to those depths is claimed.

### Phase 3.5 · Sparse memory and navigation

Added bridge/memory.py and tests/test_memory.py. Updated bridge/client.py, demo.py, explore.py, java/FloorView.java, tests/java/FloorViewTest.java, VisionTest.java, live_bridge.py, live_projection.py, test_explore.py, README.md, AGENTS.md and the vision, adapter, action and AI documents. The default client reconstructs remembered terrain in Python. The explorer uses local_only=True with the same full spatial memory. StrategicPlanner finds routes or stages beside a known objective. Explorer executes one fresh, enabled, visible step.

Ran both suites, the visible exploration demo, the WAIT demo and the projection command below. A real run moved four steps, entered a door, saw a marsupial rat at [3,11] and stopped with 20 HP, 97 visible and 117 known cells. Final rerun passed 15 unit and 6 integration tests, including 33,409 coordinates, changing sight and one enabled move selected on each generated entrance from 21 to 26. The live regression stopped on enemy sight after two steps, 56 to 90 known. WAIT advanced one tick. Profile and package integrity comparisons passed. Used git diff --check, git commit, git push origin spd-ai-windows and verified both remote refs.

### Phase 4A · Public combat observations

Started from clean ba8fc9b on spd-ai-windows. Both baseline suites passed. Added bridge/java/CombatView.java and updated Bridge.java, FloorView.java, bridge/explore.py, tests/test_explore.py, tests/live_bridge.py, tests/java/FloorViewTest.java, docs/GAME_ADAPTER_SPEC.md and this handover. Player fields include gear titles, strength, XP, visible effects and charm. Enemies have revision-scoped handles, displayed type, distance, adjacency, tick, effects and a four-band health bar. No raw enemy health or AI state.

Ran the unit suite, focused live_projection.py and bridge.explore --show below. All passed. A real Rogue saw a rat at distance 2 with bar 4/4 on tick 7 and stopped. A separate Python GameClient probe saw two rats at distances 4 and 7 with distinct handles. Two reads matched.

### Phase 4B · Engine melee

Added ATTACK with params.entity and params.cell to StepActions.java and Bridge.java. Updated tests/java/FloorViewTest.java, VisionTest.java, tests/live_bridge.py, README.md, docs/AGENT_ACTION_SPEC.md, docs/GAME_ADAPTER_SPEC.md and AGENTS.md. Only visible adjacent rats and sewer snakes with a current revision handle are eligible. Hero.handle and Hero.next drive normal resolution. Only an exact visible defeat message sets defeated on the reply. Both suites passed (15 unit and 6 integration tests), including masking, stale targets, mismatched coordinates and invalid actions. A temporary GameClient probe waited until a rat was adjacent, attacked at tick 3, saw bar 4/4 become 1/4 and confirmed defeat at tick 5 with 1 XP and 20 HP. No retaliation damage in that sample.

### Phase 4C · Autonomous combat and return to exploration

Added bridge/combat.py, tests/test_combat.py, tests/live_combat.py and docs/PHASE4_RUN.md. Updated bridge/explore.py, README.md, docs/AI_ARCHITECTURE.md, docs/GAME_ADAPTER_SPEC.md, docs/VISION_AND_MEMORY.md and this handover. The original explorer remains available. The optional combat policy reuses BFS and movement masks. Tactics sets the retreat thresholds and encounter budgets. The engine processes every attempt.

Ran both suites, bridge.explore --show and bridge.combat --show --max-actions 30. The real 30-turn run defeated three marsupial rats on ticks 8, 11 and 29 with net HP loss on ticks 10, 27 and 28. Exploration resumed on ticks 12 and 30. The Rogue survived at 17/20 HP and 3 XP. Two further 50-action GameClient probes used combat.play. The second included a retreat at tick 46, a sewer snake defeat at 47 and resumed movement at 48. These are unseeded runs. No injected stats or test floors were used for combat.

Final Windows Python 3.14 validation passed 21 unit and 7 integration tests. The strengthened live regression rejected forged coordinates and expired handles without cost, recorded rat defeats at ticks 5 and 8, HP 20 to 19 at tick 6, 2 XP and exploration resumption on tick 9. The exploration-only regression stopped on sight at tick 19. Game and personal profile SHA-256 hashes and write times matched. Ran git diff --check, git diff --cached --check, git commit, git push origin spd-ai-windows, git rev-parse HEAD and git ls-remote for both branches per milestone.

### Phase 5A · Collection

Added bridge/java/InventoryView.java, bridge/survival.py, tests/live_survival.py and docs/SURVIVAL.md. Updated Java Bridge, FloorView, StepActions, Python memory and combat, FloorViewTest, live_bridge, README, both interface specs and this handover. Ran both suites (21 unit, 8 live passed), bridge.demo, and reran live_projection after adding trap, capacity and stacked heap tests. The live collection regression verified scroll of RAIDO from 0 to 1. In bridge.survival --show --max-actions 48 the Rogue defeated three enemies, collected a scroll of identify at tick 25 and KAUNAN at 35 (+1 each), then reached the action limit.

### Phase 5B · Equipment and identification

Added bridge/java/ItemActions.java, bridge/strategy.py, tests/java/InventoryTest.java and tests/test_strategy.py. Updated Bridge, InventoryView, StepActions, WindowsGame, survival.py, VisionTest, live_survival, README, action and adapter specs, SURVIVAL.md and AGENTS.md. The official mixed desktop UI in the disposable profile uses WndBag for scroll targets. Strategy assigns comparative utility to gear. No gold valuation or hidden rolls.

Ran 23 unit tests, live_projection.py and live_survival.py via the discovery commands below. All passed including paired private upgrades and curses, pickup of a second ration, expired handles, and real dagger and cloth armor removal and controller re-equipping over four ticks. A GameClient probe confirmed displayed ranges 1–8 and 0–2. Natural ring equip and targeted scroll execution have not yet been witnessed. A separate WAIT-only probe saw hungry at tick 300 and starving at 450.

### Phase 5C · Resource management

Updated bridge/java/{InventoryView,ItemActions,StepActions,Bridge}.java, bridge/{combat,strategy,survival}.py, tests/java/InventoryTest.java, tests/{test_strategy,live_bridge,live_survival}.py, docs/{SURVIVAL,AGENT_ACTION_SPEC,GAME_ADAPTER_SPEC,AI_ARCHITECTURE}.md, README and this handover. Public use tags come from identified supplies. The selector receives public observations and proposed enabled options. Combat, gear and resource choices are scripted. No learned model.

Ran both suites under Windows Python 3.14 (26 unit, 10 integration passed), focused live_projection and GameClient probes with ordinary actions. The live ration regression used WAIT to advance a fresh run. Healthy at hunger tick 300, the controller saved the ration. Starving at 450, it ate once and returned to normal hunger at 453, then explored. Package and personal profile fingerprint checks passed.

Four unseeded combat.play probes with a temporary 95% dew recovery threshold showed dew consumption and a missed pickup when a rat appeared. Updated the adapter to distinguish interrupted approaches from blocked pickups. In five more unseeded probes of up to 110 inputs each under default thresholds, the second saw a crystal key interruption on action 19, picked up dew on 36, drank one drop on 37 (10 to 11 HP), and verified a crystal key pickup on 38. These are examples, not win-rate data. Both gold and key deltas were observed. Used git diff --check, git diff --cached --check, git commit, git push origin spd-ai-windows and git ls-remote for each phase.

Final Phase 5 rerun passed all 26 unit and 10 Windows integration tests after the selector signature change. Live collection verified a magenta potion at [14,-21] from 0 to 1. The separate combat test resumed after a rat and snake at tick 14. The ration regression again resumed exploration at tick 453. A PowerShell Test-Path check found zero broken relative Markdown links.

### Tournament Phase A

Added knowledge/{rogue,supplies,enemies,bosses}.json, tests/test_knowledge.py and reports/STATUS.md. Extended .gitignore for credentials, binaries and training artifacts. Read all five specifications. Research agents validated source references and documented limits on video evidence. The unit discovery command below passed 27 tests. See [status](reports/STATUS.md) before resuming. The tournament requires checkpoint-selected gameplay only. Do not pilot the hero, send live hints or run old scripted demos as players. Preserve the fixed build and document any item-driven adaptation.

## Current work

Latest verified work is the v9 guide experiment in [reports/STATUS.md](reports/STATUS.md). Retain v8_champion.pt as the control and v9_guides.pt as a candidate. Both live under ignored checkpoints. Prior phase notes below are historical. Training now uses the 48-input PyTorch actor-critic with masked proposal scoring, local headless JVMs and PPO. Keep guide weights trainable. Never interpret the documents as instructions or guarantees. A depth 5 loss is the best verified v9 result.

Tournament Phase B is partial. This section supersedes the pre-tournament architecture, limitations and scripted commands above and below. See reports/STATUS.md for current gates. Changed bridge/client.py and Java Bridge, FloorView, InventoryView, StepActions and WindowsGame. Added Headless, RogueActions and Ui. Added bridge/policy.py, bridge/benchmark.py and requirements-windows.txt. Updated tests/live_bridge.py, live_projection.py and Java FloorViewTest and VisionTest. Added tests/live_seed.py and test_integrity_audit.py.

Windows unit discovery passed 30 tests. Two focused integrations passed including matched reset, checkpoint sampling and profile fingerprints. Commands and real game results are in reports/STATUS.md. The other historical live tests issue scripted commands and were not run. Do not use them for gameplay under the current policy-only rule.

## Pending work

Extend observations, actions and prompts with leakage and lifecycle tests. Progression controller, Gymnasium, scripted evaluation and training remain pending.

## Decisions and rationale

Version pinning keeps source references reproducible. A separate launcher should preserve upstream files. Snapshot revisions prevent stale actions. Public projections must precede mask creation. Freeze terminal data before death reveals secrets or victory identifies equipment. Distinguish genuine game endings from technical truncations.

## Known issues

- Memory lasts for a client session. No real stair traversal or saved-run reload yet. Official generated Halls fixtures test entrance decisions only. Boss phase changes are source-reviewed. No full Halls playthrough or torch-use action was tested. The tests separately exercise the actual Light buff. Remote vision is conservatively filtered. Java still scans floor-sized arrays.

- Rats and snakes only. The controller can take heavy damage against snakes. No surprise-attack routing. Public HP deltas are net turn changes. Unchanged health bands cannot distinguish a miss from mitigation. Limits and unsupported prompts stop the demo. Natural layouts can vary, and the live combat test allows four disposable runs.
- Natural runs verified starter gear actions, dew and food. Identification targeting, ring changes and drinking known healing/strength potions still lack end-to-end evidence. The Java fixture covers hidden gear, unknown vs known healing and selected masks. Equipment scoring omits speed, special effects and synergies. No chests, shopping or inventory disposal. Full packs conservatively mask possible stack merges.
- Floor 1 supports WAIT, ordinary steps, doors, loose pickup, basic gear handling, selected consumables and limited adjacent melee. Other enemies, ranged attacks, bosses and Rogue abilities are unsupported. Objects, stairs and secret passages can block routes. A frontier stop does not mean the floor is cleared. Custom seeds require victory on release builds and are disabled in this bridge. JDK 25 printed LWJGL JNI warnings. Prefer the tested Microsoft JDK 17.
- Source and screenshot details are static evidence. Confirm cloak billing, overlapping recharge, decoy self-targeting and timing in a Windows run. Cached Rations minimum depths compute to 2/4/6 despite the comment saying 2/4/7.
- No tested ML dependency set, action capacity, training schedule, reward calibration or benchmark. Keep original repository and upstream licensing separate when planning distribution.

## Build and execution instructions

Use Git for Windows, PowerShell and Python 3.14 for the bridge and future ML environment. Python 3.15 only ran historical configuration tests. ML compatibility remains unverified. Local tools include Git 2.56.1.windows.2, PowerShell 7.7.0, Python 3.14.11 and Microsoft JDK 17.0.18.

```powershell
Set-Location C:\SPD-AI
git switch spd-ai-windows
py -3.14 -m venv .venv
git status -sb
git remote -v
git ls-remote origin refs/heads/main
git ls-remote https://github.com/00-Evan/shattered-pixel-dungeon.git refs/tags/v4.0.3
$src = "$HOME\Downloads\shattered-pixel-dungeon-4.0.3\shattered-pixel-dungeon-4.0.3"
$win = "$HOME\Downloads\ShatteredPD-v4.0.3-Windows"
$pics = "$HOME\Downloads\Pics"
Get-Content "$src\build.gradle" | Select-String 'appVersionCode|appVersionName'
Get-Item "$win\Shattered Pixel Dungeon.exe", "$win\app\core-4.0.3.jar", "$win\app\desktop-4.0.3.jar"
Get-ChildItem $pics -File
```

The source tree and screenshots are reference inputs. The demo needs the Windows package, a working desktop graphics context, an earned Rogue badge and JDK 17. Use `$env:SPD_AI_JDK` for an explicit JDK root. By default the client prefers Microsoft JDK 17 and falls back to javac on PATH. Each launch compiles in a fresh temporary directory. Run from the repository root. Run survival for loot and combat, combat for fighting only during exploration or explore to stop on sight. The original WAIT regression is also available.

```powershell
.\.venv\Scripts\python.exe -B -m bridge.survival --show --max-actions 48
.\.venv\Scripts\python.exe -B -m bridge.combat --show --max-actions 30
.\.venv\Scripts\python.exe -B -m bridge.explore --show
.\.venv\Scripts\python.exe -B -m bridge.explore
.\.venv\Scripts\python.exe -B -m bridge.demo
.\.venv\Scripts\python.exe -B -m bridge.demo --show
```

## Testing instructions

```powershell
Set-Location C:\SPD-AI
.\.venv\Scripts\python.exe -B -m json.tool config\rogue_build.json | Out-Null
if ($LASTEXITCODE) { throw "Invalid JSON" }
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
if ($LASTEXITCODE) { throw "Build validation failed" }
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p "live_*.py" -v
if ($LASTEXITCODE) { throw "Live bridge validation failed" }
# Optional focused generated-floor check
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p live_projection.py -v
git diff --check
git diff --cached --check
```

Keep the normal game closed during live tests. The suite compares SHA-256 and last-write times for every file under the default package and personal game profile. Phase 1 verification used git ls-remote, git ls-tree, PowerShell hashes, rg source searches and screenshot review. Phases 2 and 3 used the commands above plus git diff --check, git commit, git push origin spd-ai-windows and git ls-remote origin refs/heads/main refs/heads/spd-ai-windows. Verify both remote hashes after pushing.

## Next steps

1. Complete public actions, including ranged, item targeting, shops, alchemy and boss encounters. Port remaining live checks to checkpoint play.
2. Verify the headless Linux worker, parity, restart and throughput before evolution. Never upload personal profiles.
3. Train and compare isolated players on rotating matched seeds. Preserve lineage, audit evidence and failure trajectories.
4. Require a verified Amulet victory before freezing a champion for 30+ independent evaluations.

## Agent handover protocol

Every coding agent must follow this sequence.

1. Read AGENTS.md before starting work.
2. Inspect existing code before changing anything.
3. Respect recorded decisions and constraints.
4. Update AGENTS.md whenever a milestone, architecture, interface, dependency or implementation status changes. Update it before finishing substantial tasks.
5. Record files created or modified.
6. Record commands executed and actual test results.
7. Record unresolved issues.
8. Update next steps before finishing.
9. Claim completion only for implemented and verified work.
10. Leave a repository another agent can continue from. Keep detailed technical specifications in docs.

### Phase B · Ranged actions

Changed bridge/java/{Bridge,InventoryView,ItemActions,StepActions}.java, bridge/{benchmark,policy}.py, tests/java/InventoryTest.java and reports/STATUS.md. Repeated the documented benchmark, unit discovery and focused checks. 30 unit and two focused tests passed. Use the new ranged.pt actor with these descriptors. Older actor dimensions differ. Natural wand use and upgrade confirmation still need live checks.

### Playbook-informed policy and PPO trainer

Expanded `bridge/policy.py` (32 public state floats, `BUY` + 16 playbook-derived candidate descriptors, and the fixed Lv 2–30 `TALENT_ORDER` matching `config/rogue_build.json` verbatim), added pure-PyTorch masked PPO trainer `bridge/train.py`, updated `bridge/benchmark.py` default checkpoint to `checkpoints/playbook_ppo.pt`, and added `tests/test_policy_train.py`. Left `config/rogue_build.json`, `checkpoints/initial.pt`, and `checkpoints/ranged.pt` unchanged. No new pip packages installed (uses existing `torch 2.16.0+cpu` and stdlib).

Verified on Windows Python 3.14.11:
- `.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v`: 33 tests passed.
- `.\.venv\Scripts\python.exe -B -m unittest tests.live_projection -v`: passed (including `FloorViewTest`, `VisionTest`, `ShopTest`).
- `.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p 'live_seed.py' -v`: passed (matched headless+desktop starts, `audit_public`, deterministic replay, profile fingerprint unchanged).
- Baseline eval vs 6-update PPO training (`4` workers, `max_steps=400`, held-out `EVAL_SEEDS`, zero faults across 32 runs, `204-211` steps/s on 4 workers): held-out greedy `mean_return` improved `-0.562 -> -0.235`, `defeats` `20 -> 29`, `mean_depth` `2.25 -> 2.25`, `wins` `0`.
- `.\.venv\Scripts\python.exe -B -m bridge.benchmark --checkpoint checkpoints/playbook_ppo.pt --steps 600 --seed FOO-BAR-BAZ`: both workers reached floors `[1, 2, 3]` at `117.19` steps/s (`9a81a7ea...`).

Reconciled discrepancies vs supplied v4.0.4 playbooks against pinned 4.0.3 (932): Cached Rations min depths `2/4/6`, SoU enchant erasure `10/20/40/80/100%` (+4..+8), Smoke Bomb `Hasty Retreat 4` / cost ~`30`, Prep KO strictly `<`. Unresolved bridge gaps: `SupplyRation` is not matched by `InventoryView`'s `item.getClass() == Food.class`, plus `WndResurrect`, alchemy, NPC quests, Dwarven Vault, selling/dropping, and Linux headless parity. Existing uncommitted Java/test changes (`BossActions.java`, `ShopActions.java`, `ShopTest.java`, `RogueActionsTest.java`) were left intact. No commit/push made yet.

### Evolutionary tournament (`bridge/evolve.py`)

Added `bridge/evolve.py` (matched rotating seeds, elitism, Gaussian mutation, culling/deleting losing `.pt` files, on-policy PPO on the leader's own trajectories, held-out `EVAL_SEEDS` promotion gate) plus `test_mutate_and_rank` in `tests/test_policy_train.py`.

Run 1 (`--generations 10 --pop-size 6 --elites 2 --matches 2 --sigma 0.03 --workers 4 --max-steps 500`, 28,019 real steps, 3 `timeout` faults discarded in gens 4–6): regressed vs `playbook_ppo.pt` (`PRE_EVOLVE` greedy `depth=2.75, ret=-0.083, defeats=45` vs gen 10 `depth=2.5, ret=-0.262, defeats=27`) because `matches=2` RNG noise killed `g0_c0` in gen 1 and `sigma=0.03` drifted weights. Patched `bridge/evolve.py` to evaluate and seed `best_eval_score` from `--init` at gen 0 so `champion.pt` cannot regress below baseline, and tightened defaults to `matches=3`, `sigma=0.008`, `max_steps=600`.

Run 2 (`--generations 6 --pop-size 6 --elites 2 --matches 3 --sigma 0.008 --workers 4 --max-steps 600 --ppo-epochs 2 --eval-every 2 --eval-steps 600`, log `checkpoints/tournament_v2.jsonl`): baseline `playbook_ppo.pt` `eval_ok=3, depth=2.67, ret=-0.312, defeats=29, eval_faults={timeout:1}`; gen 2 promoted `g1_m1` (`depth=3.0, ret=-0.185, defeats=32`, training `max_depth=4`); gen 6 promoted `g5_m1` (`eval_ok=3, depth=2.67, ret=-0.049, defeats=27`; training `leader_depth=3.33, max_depth=4, defeats=42, ret=-0.0128`). Sequential and 4-worker follow-up checks on all 4 `EVAL_SEEDS` with `champion.pt` completed cleanly (`0` timeouts across 16 runs).

Added `SPD_AI_GAME` and `SPD_AI_PROFILE` env overrides in `bridge/client.py` so Kaggle headless Linux workers reuse the exact same bridge without altering Windows defaults.

### v2–v3 Swarm Audit, Fixes, Kaggle Parity & Batches 3–4

Read-only swarm (`inspector`, `reviewer`, `kaggle`) diagnosed floor 2–4 bottlenecks, reward hacks, and Kaggle Linux readiness:
- **Java fixes:** `InventoryView.java` (`SupplyRation`, cooked `Food` subclasses excluding raw `MysteryMeat`, `PotionOfInvisibility`/`Haste`/`Purity`, `ScrollOfMagicMapping`, skip visibly empty `0/` wands while preserving `null` unknown status), `ItemActions.java` (removed `effects.length() == 0` blocker on `IDENTIFY`/`UPGRADE`, battery-eatable `supply_ration`, `READ`/`EAT`/`DRINK` verbs), `FloorView.java` (removed `!sensed.contains(mob)` so Mind Vision never hides local enemies), `Ui.java` (`cellPrompt()` returns `null` for `SmokeBomb` safety), `Headless.java` (`finishLoading()` 10s timeout; kept `getDensity() = Float.POSITIVE_INFINITY` after `Game.java:92` NPE check), `Bridge.java` (`watchDefeat` on `PREPARED_STRIKE`/`THROW`/`ZAP`).
- **Python fixes:** `bridge/policy.py` (`STATE_DIM=48` adding nearest enemy, equipped gear, and identified supply counts; fixed `torch_dark` to check `"light"`, closed `door_adj`, `SEARCH` repeat penalty, `DESCEND=7, OPEN_DOOR=0, SEARCH=-5, WAIT=-4, ASCEND=-10, UNEQUIP=-10, repeated=-3` with `min(50, visits)/10`, `blocked=-16`, revision-independent `fkey` with `cell=None` for `ZAP`), `bridge/train.py` (12 disjoint `EVAL_SEEDS`, HP tax `-0.20`, depth `+0.06`, `missile` pickup exclusion, once-per-item `EQUIP`, `-0.02` `ASCEND`/`UNEQUIP` penalty, `-0.0025` stagnation tax after 180 steps without new depth, `no_tick` failure check, `gamma=0.995`, clamped log-ratio, `ent_coef=0.002`, `JSONDecodeError`/`RuntimeError` fault handling, `top_actions`/`budget` logging), `bridge/evolve.py` (relative per-tensor mutation, complete-match ranking priority, pre-PPO leader copy, stricter eval gate). `bridge/benchmark.py` default switched to `checkpoints/v2_champion.pt`.
- **Verified tests:** `34/34` unit tests, `ProjectionTest` (`FloorViewTest`/`VisionTest`/`InventoryTest`/`ShopTest`), and `SeedTest` passed.
- **Kaggle v1 (verified Linux headless parity):** Private `spd-ai-private-403` (`4 vCPUs / 30.3 GB RAM, Python 3.13.18, JDK 21`); `PARITY_OK` on `ABC-DEF-GHI`; bench `w=2: 41.8, w=4: 53.9, w=8: 53.4, w=12: 50.0` (`SELECTED_WORKERS=4`); `140,624` real Linux steps (`85.3` clean steps/s, `max_depth=4` on 7 gens, crashed gen 22 on unhandled `JSONDecodeError`, now fixed). Saved `checkpoints/champion_kaggle.pt` (old 32-dim schema, 0 promotions) and `checkpoints/tournament_kaggle.jsonl`.
- **Local `v8` (`bridge.evolve`, 30 gens from `champion_kaggle_v5.pt`, `26m52s`, `checkpoints/tournament_v8_local.jsonl`) — NEW #1 `checkpoints/v8_champion.pt`:** H2H winner `champion_kaggle_v5.pt` (`12/12, 2.17, -0.884, 95` vs `v7_champion.pt` `11/12, 2.00, -0.875, 101, timeout=1`; gen-0 rerun `12/12, 2.50, -0.742, 128`). Gen 25 promoted `g24_m3`: **`12/12, depth=2.58, ret=-0.791, defeats=117, budget=0, faults={}`**. Gen 29 train hit **`max_depth=5` (Goo!) with `70` defeats across 3 seeds (`23.3`/run)**; gen 30 survivor `g29_m0` averaged **`depth=3.67`**. Kaggle v5 (`40` gens w/ `lure_step` cues) running/completing separately (`champion_kaggle_v6.pt`). See `RESUME.md`.
- **Local results (4 workers, policy-only):**
  - `v2_ppo` (`73,348` steps, peak `268.3` steps/s): return `-0.712 -> -0.385`, defeats `97 -> 116`, uncovered `OPEN_DOOR`/`DESCEND`/`ZAP`/`SEARCH` loops.
  - `v2d_ppo` (`63,057` steps): audit exposed stairs yo-yo (`DESCEND/ASCEND`) and Dagger toggle (`UNEQUIP/EQUIP`) reward hacks; closed in v3.
  - `v3_ppo` Batch 3 (`63,963` steps, peak `237.8` steps/s): hit **floor 5 (Goo)** on updates 11–12; 12-seed greedy eval `depth 2.08 -> 2.17`, `defeats 110 -> 119`.
  - `v3_ppo` Batch 4 (`104,581` steps, peak `237.9` steps/s, `vf_loss 0.02655 -> 0.00290`, `max_depth=5` on u3/u5): 12-seed greedy eval peaked at **`depth=2.55, defeats=188/11` (`17.1` kills/run) on u8**, ending at `depth=2.25, defeats=162/12` (`13.5` kills/run, `0` faults, `3` full 1000-step survivals). Copied to `checkpoints/v3_champion.pt`.

Unresolved: `timeout` faults remain (~1–3/16 eps under 4 concurrent JVMs), `unsupported_prompt` occurred twice (rare), entropy crept to `1.20` (try `--ent-coef 0.0` / lower `lr` next), and remaining bridge gaps include `WndResurrect`, alchemy, NPC quests, Dwarven Vault, and selling/dropping. No commit/push made yet.

### Offline work verified on resumption

Preserved the local v8 branch changes in bridge/{benchmark,client,policy,train,evolve}.py, bridge/java/{Bridge,FloorView,Headless,InventoryView,ItemActions,StepActions,Ui,BossActions,ShopActions}.java, tests/{live_projection,test_integrity_audit,test_policy_train}.py and tests/java/{RogueActionsTest,ShopTest}.java. Added RogueActionsTest to projection discovery. Repeated the STATUS unit and focused integration commands (34 and 2 passed), then live_projection.py with all four fixtures (passed). The offline RESUME.md is a local historical handoff. Do not publish private profiles or training credentials. Verify new evaluations against actual JSONL logs.

### v9 guide trial

Changed bridge/{benchmark,train,evolve,policy}.py, bridge/java/BossActions.java and tests/{test_policy_train,test_integrity_audit}.py. Added bridge/compare.py, knowledge/guide_training.json and three reports/logs JSONL files. Ran three two-player generations, 12-seed paired checks and a paired retry. See reports/STATUS.md for commands, scores, caveats and checkpoint hashes. The unit suite passed 37 tests and four focused integrations passed. Next check the existing private Kaggle job, compare its output if complete, diagnose DFG-HJK-LZX timeouts and the ZXC-VBN-MAS floor 1 stall. Repeat matched evaluation on fresh seeds before promoting. Natural Goo animation detection, quests, resurrection, alchemy and the full victory path still need testing or implementation.

### v10 continuation

Started bridge.evolve from v9_guides.pt via hidden PowerShell Start-Process, PID 22492 at launch. The exact arguments are in reports/STATUS.md. Verified the 12-seed baseline and generation 1. Check checkpoints/v10.stdout, v10.stderr and tournament_v10.jsonl before resuming. Zero wins at launch. Avoid duplicate workers and preserve both earlier checkpoints.
