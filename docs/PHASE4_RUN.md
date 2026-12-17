# Phase 4 Windows combat demonstration

This is a record of one unseeded run of the official Windows 4.0.3 game in an isolated profile. Python 3.14 issued every input. A fresh dungeon will differ. No fixture, injected stats or human gameplay input was used.

```powershell
Set-Location C:\SPD-AI
.\.venv\Scripts\python.exe -B -m bridge.combat --show --max-actions 30
```

The Rogue started at [0,0] on floor 1 with 20/20 HP, no shield and 0 XP. Shield stayed at zero. All enemies in this run were marsupial rats. Enemy entries show position and health band **after** the action. Band 4 means above 75% of the displayed bar, band 3 above 50% through 75%, band 2 above 25% through 50%, and band 1 above zero through 25%. An unchanged band cannot distinguish a miss from mitigation or a small hit.

Each row advanced exactly one game tick. MOVE and OPEN_DOOR give the destination. ATTACK gives the current handle and target coordinate. WAIT and ATTACK leave the Rogue in place. The game emitted the public defeat message at ticks 8, 11 and 29.

| Tick | Decision | Input | HP (change) | XP | Visible rats as (x,y) band and public outcome |
|---:|---|---|---:|---:|---|
| 1 | Explore | MOVE (1,0) | 20 | 0 | — |
| 2 | Explore | MOVE (2,0) | 20 | 0 | — |
| 3 | Explore | MOVE (3,0) | 20 | 0 | — |
| 4 | Explore | OPEN_DOOR (4,-1) | 20 | 0 | (10,-4) 4 and (8,-3) 4 |
| 5 | Approach | MOVE (5,-2) | 20 | 0 | (9,-4) 4 and (8,-3) 4 |
| 6 | Approach | MOVE (6,-2) | 20 | 0 | (8,-4) 4 and (7,-3) 4 |
| 7 | Attack | ATTACK r6_1 (7,-3) | 20 | 0 | (7,-4) 4 and (7,-3) 3 |
| 8 | Attack | ATTACK r7_1 (7,-3) | 20 | 1 | Defeat, (6,-3) 4 remains |
| 9 | Attack | ATTACK r8_0 (6,-3) | 20 | 1 | (6,-3) 2 |
| 10 | Attack | ATTACK r9_0 (6,-3) | 18 (-2) | 1 | (6,-3) 2 |
| 11 | Attack | ATTACK r10_0 (6,-3) | 18 | 2 | Defeat, none visible |
| 12 | Resume exploration | MOVE (7,-2) | 18 | 2 | — |
| 13 | Explore | MOVE (8,-2) | 18 | 2 | — |
| 14 | Explore | MOVE (9,-2) | 18 | 2 | — |
| 15 | Explore | MOVE (10,-2) | 18 | 2 | — |
| 16 | Explore | OPEN_DOOR (11,-3) | 18 | 2 | — |
| 17 | Explore | MOVE (12,-3) | 18 | 2 | — |
| 18 | Explore | MOVE (13,-3) | 18 | 2 | — |
| 19 | Explore | MOVE (14,-4) | 18 | 2 | — |
| 20 | Explore | MOVE (15,-4) | 19 (+1) | 2 | — |
| 21 | Explore | MOVE (16,-4) | 19 | 2 | — |
| 22 | Explore | MOVE (17,-4) | 19 | 2 | — |
| 23 | Explore | MOVE (18,-3) | 19 | 2 | — |
| 24 | Explore | OPEN_DOOR (18,-2) | 19 | 2 | (17,2) 4 |
| 25 | Approach | MOVE (18,-1) | 19 | 2 | (17,1) 4 |
| 26 | Hold | WAIT | 19 | 2 | (17,0) 4 |
| 27 | Attack | ATTACK r26_0 (17,0) | 17 (-2) | 2 | (17,0) 4 |
| 28 | Attack | ATTACK r27_0 (17,0) | 16 (-1) | 2 | (17,0) 2 |
| 29 | Attack | ATTACK r28_0 (17,0) | 16 | 3 | Defeat, none visible |
| 30 | Resume exploration | MOVE (18,0) | 17 (+1) | 3 | — |

The Rogue survived and stopped at the requested action limit. The observed HP decreases occurred during adjacent combat with one visible rat, consistent with retaliation. They are net HP changes across game turns. The adapter never reports internal damage rolls, future intentions or exact enemy HP. The run demonstrates the loop and gives no estimate of survival probability.
