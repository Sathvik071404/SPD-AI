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

## Validation boundaries

[VisionTest.java](../tests/java/VisionTest.java) runs separately in a disposable JVM. It checks open test layouts using official Halls and boss level classes, public masks, local sensing, Light attachment, weakening and removal, Magical Sight, Blindness and the final floor's fresh build. It also invokes Dungeon.newLevel for depths 21–26 and compares the projected entrance FOV against release vision on each generated layout. These are fixtures without a played descent. The worker never accepts a depth override. A normal Windows Rogue run separately verifies the live adapter. Boss combat, ongoing late-game play, torch use through the UI and final-floor reload behavior remain unverified.
