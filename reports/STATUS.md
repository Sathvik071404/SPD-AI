# SPD-AI tournament status

## Latest result · v9 guide trial

The two user guides informed seven trainable action features. [The study](../knowledge/guide_training.json) records source hashes, implementation references and hypotheses. No guide text enters the game. The new observation compares Goo's displayed animation only for visible Goo sprites. A door is an opportunity to break sight. Standing in one does not certify surprise. Distance two can still be in range of Goo's charged attack.

The v8 control retained its actor and critic with additional rows initialized to zero. The initial challenger received guide biases and mutation. It lost the first selection after an episode timeout. PPO continued training the surviving lineage including the new feature rows. The policy was never steered during play. Three generations recorded 3,723 valid training inputs, two timeout faults and no victories. The post-training 12-seed evaluation returned mean depth 2.67, return -0.850 and 154 enemy defeats. The trainer promoted g2_m0 with an incomplete baseline (11/12). Treat this as provisional. Subsequent promotion now requires both complete evaluations. Population folders must be fresh, and current code logs both candidates and counts repeat visits toward a 1,000-input per-floor limit.

The independent comparison used existing benchmark seeds, greedy action selection, separate game processes and 1,000 inputs per run. DFG-HJK-LZX timed out for v9 on the first attempt and v8 on the paired retry. The table uses the first valid run for each checkpoint and seed. A budget stop is counted separately from death.

| Model | Mean depth | Best depth | Mean return | Enemy defeats | Deaths | Budget stops | Wins |
|---|---:|---:|---:|---:|---:|---:|---:|
| v8 | 2.33 | 3 | -1.027 | 123 | 11 | 1 | 0 |
| v9 | 2.67 | 5 | -1.065 | 132 | 11 | 1 | 0 |

v9 went deeper on five seeds, tied on four and fell short on three. Its depth 5 game ended in death after 364 inputs. No boss defeat verified. ZXC-VBN-MAS exhausted 1,000 inputs on floor 1 including 809 moves and 85 searches. Mean return fell. One trial cannot isolate the effects of guide features from mutation, PPO and combat randomness. Keep both checkpoints. No completion or post-victory evaluation is claimed.

* [Training](logs/tournament_v9_guides.jsonl), [comparison](logs/v9_pair.jsonl) and [paired retry](logs/v9_retry.jsonl)
* Local v8_champion.pt SHA-256 170dba4ec07995af2db572baf4624ae23b63afdd68a0e165c022bd5708836f74
* Local v9_guides.pt SHA-256 29fb6cd288b1f99951f89908745de2bb67794a94d7e3d1a7b86f77389a8c5f78

Run from the project root. The evolution command below records the original arguments. Use new output paths for a new trial. The comparison was run as an inline Python job with collect_episode and two workers. The equivalent compare module also records checkpoint hashes. The four focused integrations cover projection, seeded play, locked profile and timeout. Scripted live controllers were excluded.

~~~powershell
.\.venv\Scripts\python.exe -B -m bridge.evolve --init checkpoints/v8_champion.pt --pop-dir checkpoints/pop_v9_guides --champion checkpoints/v9_guides.pt --log checkpoints/tournament_v9_guides.jsonl --generations 3 --pop-size 2 --elites 1 --matches 3 --workers 4 --max-steps 1000 --eval-steps 1000 --eval-every 3 --sigma 0.025 --seed 91227
.\.venv\Scripts\python.exe -B -m bridge.compare checkpoints/v8_champion.pt checkpoints/v9_guides.pt --out checkpoints/pair_new.jsonl
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p 'live_*.py' -k SeedTest -k ProjectionTest -k locked_profile -k timeout_discards -v
~~~

## Earlier milestones

The baseline is 4.0.3 (932), commit `d4022f6` of `spd-ai-windows`. Gameplay evidence must come from policy checkpoints with isolated profiles. Engine fixtures and throughput trials do not count toward advancement. The official 4.0.3 binaries and main branch stay unchanged.

## Phase A · Evidence

Completed the first [enemy](../knowledge/enemies.json), [boss](../knowledge/bosses.json), [Rogue](../knowledge/rogue.json) and [supply](../knowledge/supplies.json) studies. Each record separates source-backed facts from public cues, candidate features, strategic hypotheses and reward suggestions. Boss strategy covers the worn key, arena changes, pylon phases, barrier waves and fist mechanics. The release code takes precedence over older videos and challenge-specific guides. The English Fandom site was inaccessible. Japanese wiki and Reddit material were cross-checked, and video references are limited to accessible metadata and descriptions.

## Gates

| Gate | Evidence |
|---|---|
| B | Partial. Windows display-free parallel play and real descent to depth 3 verified. |
| Tournament | No training or completed matches yet. |
| M1–M6 | None established. |
| D | Locked until a verified neural champion reaches depth 26 and wins via the Amulet. |

Run from the checkout with Windows Python 3.14. Do not run the historical scripted demonstrations as tournament players. No credentials, personal badges or external game packages belong here.

## Phase B · Seed and throughput checks

Use the release package and JDK in AGENTS.md. The client copies earned badges and the journal to disposable storage. EntranceRoom.placeEarlyGuidePages uses a separate random generator when the introduction is unread. This can affect grass and sight. Use the same journal with the introduction already read. No RNG override. The launcher passes a custom seed through SPDSettings before Dungeon.initSeed. The official jars remain unchanged.

~~~powershell
$python = '.\.venv\Scripts\python.exe'
& $python -m pip install -r requirements-windows.txt
& $python -B -m unittest discover -s tests -v
& $python -B -m unittest discover -s tests -p 'live_[ps]*.py' -k SeedTest -k ProjectionTest -v
& $python -B -m bridge.benchmark --steps 600 --seed FOO-BAR-BAZ
~~~

30 unit tests and both focused integrations passed. The isolated Java fixture compared whole floor 1 terrain arrays for equal and different seed codes. Two fresh headless workers and a desktop worker agreed on visible starting cells for ABC-DEF-GHI. Eight checkpoint decisions per worker were independently recomputed. The benchmark used the initial untrained PyTorch actor with trainable action biases, public BFS features and masked sampling. Checkpoint SHA-256 was 72b3bf8768c28b31c180fcbf0036367479af48841ad91ed646a051ca21cfef6e. Two workers took 83 and 332 actions and died on floors 1 and 3 at 89.46 aggregate inputs/s including startup. The second picked up 12 times, descended twice, used two supplies and purchased a talent. Earlier pre-journal trials also exercised unlock, chest and cloak actions. These trials do not measure learned skill.

Add --show for one desktop spectator. The headless adapter drives real game updates with graphics stubs. Linux execution, full event parity, advanced prompts, bosses and victory handling remain unverified. Legacy scripted gameplay regressions were excluded. No training, Kaggle job or champion yet.

### Ranged checkpoint

The same 600-action command now initializes ranged.pt (SHA-256 c48c32fbdaed9d0bd4e91eb5ef2fb761a5d36dfc4939755d56586c0b8c49dd40). Two real runs made 3 and 5 THROW requests and lost on floors 1 and 2. The action counts do not establish hits. THROW and ZAP bind current item, hostile handle and visible cell to the displayed selector. UPGRADE targets identified gear via WndBag and the WndUpgrade button. The fixture covers candidate masking, charge availability and unknown potion/scroll handling. No natural wand or upgrade confirmation yet. Inventory now includes visible energy and lost inventory status.

### Playbook-informed PPO (`playbook_ppo.pt`)

Encoded both supplied v4.0.x guides (reconciled against pinned 4.0.3 code 932) into `bridge/policy.py` (32-float public state, `BUY` + 16 public playbook descriptors, Lv 2–30 `TALENT_ORDER` matching `config/rogue_build.json`) and added pure-PyTorch masked PPO trainer `bridge/train.py`. Older `initial.pt` and `ranged.pt` remain untouched on disk with previous tensor shapes.

~~~powershell
$python = '.\.venv\Scripts\python.exe'
& $python -B -m unittest discover -s tests -v
& $python -B -m unittest tests.live_projection -v
& $python -B -m unittest discover -s tests -p 'live_seed.py' -v
& $python -B -m bridge.train --out checkpoints/playbook_ppo.pt --log checkpoints/playbook_ppo.jsonl --updates 6 --episodes-per-update 4 --workers 4 --max-steps 400 --eval-every 6 --seed 314
& $python -B -m bridge.benchmark --checkpoint checkpoints/playbook_ppo.pt --steps 600 --seed FOO-BAR-BAZ
~~~

33 unit tests, `ProjectionTest` (including `ShopTest`), and `SeedTest` passed. Across 24 training episodes (7,265 steps, 105–211 steps/s on 4 headless Windows workers, 0 faults), training hit depth 3 (`max_depth=3`, up to 42 defeats/update). On the 4 held-out `EVAL_SEEDS` (greedy): baseline `playbook_init.pt` scored `mean_depth=2.25`, `mean_return=-0.562`, `defeats=20`, `wins=0`, `faults={}`; after 6 updates `playbook_ppo.pt` (SHA-256 `9a81a7ea6d3cc174122e25451b14539d5ef4b1d1feaf2de64206a61cd2c6e576`) scored `mean_depth=2.25`, `mean_return=-0.235`, `defeats=29`, `wins=0`, `faults={}`. On `bridge.benchmark --seed FOO-BAR-BAZ --steps 600`, both workers reached `[1, 2, 3]` at `117.19` steps/s.

Next: run longer `--resume` PPO training (plus `--sparse-only` ablation), fix `SupplyRation` recognition in `InventoryView.java`, and add remaining bridge actions (Ankh, alchemy, quests, Dwarven Vault, selling/dropping).

### Local evolutionary tournament (`bridge/evolve.py`, run 1)

Added `bridge/evolve.py` (matched rotating seeds, elitism, deleting killed `.pt` files in `checkpoints/pop/`, Gaussian mutation, on-policy PPO strictly on the leader's own trajectories, disjoint `EVAL_SEEDS` promotion gate).

Run 1 (`--init checkpoints/playbook_ppo.pt --generations 10 --pop-size 6 --elites 2 --matches 2 --workers 4 --max-steps 500 --sigma 0.03 --ppo-epochs 2 --eval-every 2 --eval-steps 600`): 28,019 real steps across 120 training + 20 eval runs (`44–220` steps/s; 3 `timeout` faults discarded cleanly in gens 4–6, causing 30s waits).
- `PRE_EVOLVE` (`playbook_ppo.pt`, 600 steps, greedy): `eval_mean_depth=2.75`, `eval_mean_return=-0.083`, `eval_defeats=45`, `eval_wins=0`.
- `gen 10` leader (`g9_e0`, greedy): `eval_mean_depth=2.5`, `eval_mean_return=-0.262`, `eval_defeats=27`, `eval_wins=0`.
- **Finding:** `sigma=0.03` + `matches=2` caused RNG selection noise (killed `g0_c0` parent in gen 1) and drifted below `playbook_ppo.pt`; `best_eval_score` previously started at `None`, allowing gen 2 to overwrite `champion.pt` below baseline. Patched `bridge/evolve.py` to gate promotions on the gen-0 baseline eval of `--init` and lowered defaults to `matches=3`, `sigma=0.008`, `max_steps=600`.

Run 2 (`--generations 6 --pop-size 6 --elites 2 --matches 3 --workers 4 --max-steps 600 --sigma 0.008 --ppo-epochs 2 --eval-every 2 --eval-steps 600`, `checkpoints/tournament_v2.jsonl`): baseline `playbook_ppo.pt` `eval_ok=3, depth=2.67, ret=-0.312, defeats=29, faults={timeout:1}`; gen 2 promoted `g1_m1` (`depth=3.0, ret=-0.185, defeats=32`, train `max_depth=4`); gen 6 promoted `g5_m1` (`depth=2.67, ret=-0.049, defeats=27`, train `leader_depth=3.33, max_depth=4, defeats=42, ret=-0.0128`). Follow-up 4-worker × 3-round diagnostic on `champion.pt` finished `12/12` runs in `21s` with `0` timeouts. Added `SPD_AI_GAME` and `SPD_AI_PROFILE` env overrides in `bridge/client.py` for private Kaggle Linux headless workers.

### Kaggle Linux Parity & Local v3 Batches 3–4

- **Kaggle v1 (`tournament_kaggle.jsonl`, pre-fix 32-dim):** Linux `PARITY_OK` on `ABC-DEF-GHI` (`4 vCPUs / 30.3 GB RAM, Python 3.13.18, JDK 21`); `SELECTED_WORKERS=4` (`w=2: 41.8, w=4: 53.9, w=8: 53.4, w=12: 50.0`). Ran `140,624` real steps (`85.3` clean steps/s, `max_depth=4` on 7 gens) before gen-22 `JSONDecodeError` crash (now handled in `bridge/train.py`).
- **v2/v3 fixes verified:** `34/34` unit tests, `ProjectionTest`, and `SeedTest` passed. Resolved blocked `IDENTIFY`/`UPGRADE`, `SupplyRation`/foods/safe potions/scrolls, Mind Vision hiding local mobs, `SmokeBomb` null prompt, ranged/prep `defeatListener`, 48-float public state, `DOOR`/`DESCEND`/`ZAP`/`SEARCH`/`WAIT` loops, stairs/Dagger yo-yo reward hacks, and revision-scoped `failed_key`.
- **Local `v3_ppo` Batch 3 (`63,963` steps, peak `237.8` steps/s):** Hit **floor 5 (Goo)** on u11–u12; 12-seed greedy eval `depth 2.08 → 2.17`, `defeats 110 → 119`.
- **Local `v3_ppo` Batch 4 (`104,581` steps, peak `237.9` steps/s, `vf_loss 0.02655 → 0.00290`, `max_depth=5` on u3/u5):** 12-seed greedy eval peaked at **`depth=2.55, defeats=188/11` (`17.1`/run)** on u8, finishing at `depth=2.25, defeats=162/12` (`13.5`/run, `0` faults, `3` full 1,000-step survivals). Saved as `checkpoints/v3_champion.pt`.
- **Local `v8` COMPLETE (`30` gens from `champion_kaggle_v5.pt`, `26m52s`) → NEW #1 `checkpoints/v8_champion.pt`:** gen 25 (`g24_m3`) hit **`12/12, depth=2.58, ret=-0.791, defeats=117, budget=0, faults={}`** (gen 29 train: **`max_depth=5`, `70` defeats/3 seeds**; gen 30 survivor: **`depth=3.67`**). Kaggle v4 (`champion_kaggle_v5.pt`) beat `v7_champion.pt` in H2H; Kaggle v5 (`40` gens w/ `lure_step`) pushed separately. See `RESUME.md`.

## Resume audit

The local tournament_v8_local.jsonl ends at generation 30. Generation 25 promoted g24_m3 with 12 valid benchmark episodes, zero victories, mean depth 2.58, return -0.791, 117 defeats counted and zero evaluation faults. Generation 29 recorded maximum depth 5. Generation 30 had a timeout. This does not verify Goo's defeat. Kaggle's kernel was running on first check. 34 unit and two focused integrations passed. The extra Rogue action fixture passed alongside shop, projection and vision checks.

## v10 launch

Started a separate local two-worker continuation with v9 weights and a 1,000-input per-floor cap. The 12-game baseline completed with no faults, no budget stops, zero wins, mean depth 2.50, mean return -0.721 and 146 confirmed defeats. Generation 1 completed six games and 1,062 training inputs. The challenger survived selection with a maximum depth of 3. The candidate file initially contains the baseline. Check promoted_champion in the log before claiming a new champion. The prior private Kaggle job remained RUNNING at the last query and is separate from this experiment.

~~~powershell
.\.venv\Scripts\python.exe -B -m bridge.evolve --init checkpoints/v9_guides.pt --pop-dir checkpoints/pop_v10 --champion checkpoints/v10_candidate.pt --log checkpoints/tournament_v10.jsonl --generations 10 --pop-size 2 --elites 1 --matches 3 --workers 2 --max-steps 4000 --eval-steps 1000 --eval-every 5 --sigma 0.025 --seed 101227
Get-Content checkpoints\v10.stdout -Tail 2
Get-Content checkpoints\v10.stderr -Tail 5
~~~

These are launch arguments for the existing job. Do not start a duplicate. Use a fresh population and separate log for any further run.
