# Windows dungeon vision and memory

All paths below use the [official 4.0.3 source root](ROGUE_MECHANICS_SPEC.md). The released Windows JARs supply the game classes.

## What the Rogue can see

`Dungeon.newLevel` selects the following main-branch classes. These distances apply before equipment and active effects.

| Depth | Level | Standard distance | DARK feeling if rolled |
|---|---|---:|---:|
| 21 | HallsLevel | 5 | 3 |
| 22 | HallsLevel | 4 | 3 |
| 23 | HallsLevel | 3 | 2 |
| 24 | HallsLevel | 2 | 1 |
| 25 | HallsBossLevel | 4 initially | No ordinary feeling roll |
| 26 | LastLevel | 4 on fresh build | Build clears feeling |

- `levels/Level.java:159,219–277,455–456` starts at 8 or 2 under Darkness. Regular DARK floors apply Java round(5 × distance / 8) on creation or restoration. `levels/HallsLevel.java:66,119–122` caps the initial value at 26 minus depth and queues two torches for generation. A spawn request guarantees neither possession nor visibility.
- `levels/HallsBossLevel.java:68,329` and `actors/mobs/YogDzewa.java:411–415,474–489,533` start at 4. While alive the boss lowers sight to 3, 2 and 1 in phases 2, 3 and 4, with a minimum of 1 thereafter. Darkness caps this at 2. The update restores the baseline on death and leaves a lit hero's distance alone. The adapter never reads the boss phase.
- `levels/LastLevel.java:51,123–157` initially caps at 4, then sets 4 even under Darkness during build. Do not apply this fresh-build override to a loaded floor by assumption. The hero's current value governs.
- `Dungeon.switchLevel:505–506` and `actors/buffs/Light.java:32–64` use max(level distance, 6) while lit. Detach restores the current level distance. `items/Torch.execute` spends one time unit, consumes one torch and uses Buff.affect for 250 nominal turns. Buff.affect adds time to an existing buff. Dark Fist can subtract 50 on hit and remove Light at its half-health event or death (`actors/mobs/YogFist.java:568–641`). The Wand of Prismatic Light can also prolong Light on a floor below 6 (`items/wands/WandOfPrismaticLight.java:72–76`). Never infer torch consumption from Light alone.
- `levels/Level.updateFieldOfView:1321–1533` and `mechanics/ShadowCaster.java:30–99` use rounded hero distance, with a distance-2 corner exception. For this fixed Rogue, Eye of Newt multiplies ordinary range by 0.875 minus 0.125 per trinket level when equipped (`items/trinkets/EyeOfNewt.java:52–72`). Blindness and Shadows suppress ordinary sight. Local sensing defaults to 1. Mind Vision can increase it and Magical Sight raises it to at least 12 for a nominal 50 turns, clearing and preventing Blindness. See the corresponding classes under actors/buffs and items/potions/exotic/PotionOfMagicalSight.java. Dungeon.observe's minimum refresh area of 8 is not a vision guarantee.

## Observation contract

[Vision.java](../bridge/java/Vision.java) exposes `vision.view_distance` for ordinary shadow casting (0 when suppressed), `sense_distance` for local sensing, `effects` and `torch_count`. Effects are keyed by light, blindness, shadows, magical_sight or mind_vision when present. Values are displayed integer turns from FlavourBuff.iconTextDisplay, or null for Shadows whose description omits its private counter. An absent light key means inactive, including after expiry. Do not predict expiry from elapsed ticks alone.

The inventory count sums accessible Torch stacks through Belongings.getAllItems. Loose, visible, seen top-of-heap torches carry `item_kind="torch"`. Never inspect container contents or hidden stacks to mark torches. A future resource policy can compare current visibility, known hazards, available torches and remaining light before requesting use. No torch action or inventory management is enabled here.

The agent's FOV is the set of cells with visible=true. Never expand it from the distance alone. `Level.heroFOV` can include remote areas around unseen actors, heaps and allies. Intersect that field with discoverable cells and a local-only view using the official ShadowCaster over displayed terrain (unseen cells count as opaque) plus local sensing. Omit remote patches and sensed-only enemy records. This conservative filter can underreport visibility in unusual terrain. Never use visited alone, remote patch locations or map dimensions as observations.

## Spatial memory

The Java worker owns one episode. Each (depth, branch) keeps the first entry position as its origin. Re-entry uses the original coordinates even when arriving by a different route. The wire sends current local cells only, in row order. The Windows client adds `vision.fov` as signed [x,y] pairs, and `last_seen` to each cell using elapsed game ticks. This list of coordinates is authoritative even if a visible area is irregular. Both current and remembered cells count as discovered. No record means unknown.

[SpatialMemory](../bridge/memory.py) keys each floor by (episode, branch, depth) and uses sparse (x, y) dictionaries. Storage grows with discovered cells rather than the bounding rectangle. Negative coordinates and very distant points cost one entry each. Switching floors clears current visibility on the old floor without touching its historical records. Memory lasts for the client session. There is no save reload or disk persistence.

- `game.memory.current.status((x, y))` returns visible, remembered or unknown. The tile record keeps terrain, walkability, last observation tick, revealed trap, plant and container. The visited set means the Rogue actually stood there. Walls can be discovered without being visited.
- `items` and `entities` are separate last reports by position with label, kind and tick. A report is current only if the position is in `visible`. A fresh look at an empty cell clears its report. A stale rat location never claims that the rat remains there. There are no tracking IDs or guesses about which rat moved. Remembered loot still blocks planning to prevent unintended clicks.
- `GameClient()` returns visible cells followed by remembered terrain without live objects. `GameClient(local_only=True)` skips this expansion and is used by the explorer. Both modes retain the full sparse memory. Each frame still has a 1 MiB transport limit. Neither mode sends a full floor from Java. Java's vision calculation scans level-sized arrays. Python updates memory in proportion to visible cells and sightings in local mode.

## Navigation

The implicit graph connects known traversable cells in eight directions, including paths through rooms, doors and corridors. A changed tile immediately changes available edges. [StrategicPlanner](../bridge/explore.py) uses breadth-first search with a queue and a visited set. Each reachable coordinate is queued at most once per decision. The search takes linear time and space in the reachable graph. Goals are unvisited doors or reachable cells bordering unknown space. An optional objective such as `stairs_down` searches for a staging cell beside the known target. No transition action is issued.

The exploration-only Explorer stops on visible hostiles and validates the first step against current visibility, remembered obstacles and the fresh Java mask. It discards the rest of the route after each input. A smaller radius can hide an enemy behind a newly unknown approach. The [optional combat controller](AI_ARCHITECTURE.md) uses reduced sight to raise the retreat threshold. The future policy should receive local visibility, elapsed time since sightings, the two distances, torch inventory and the Light timer separately. Compare active effect keys between decisions to detect lost Light. Absence cannot identify whether the cause was expiry or early removal.

## Validation boundaries

[VisionTest.java](../tests/java/VisionTest.java) runs separately in a disposable JVM. It checks open test layouts using official Halls and boss level classes, public masks, local sensing, Light attachment, weakening and removal, Magical Sight, Blindness and the final floor's fresh build. It also invokes Dungeon.newLevel for depths 21–26 and compares the projected entrance FOV against release vision on each generated layout. These are fixtures without a played descent. The worker never accepts a depth override. A normal Windows Rogue run separately verifies the live adapter. Boss combat, ongoing late-game play, torch use through the UI and final-floor reload behavior remain unverified.
