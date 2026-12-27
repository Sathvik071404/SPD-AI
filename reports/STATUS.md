# SPD-AI tournament status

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
