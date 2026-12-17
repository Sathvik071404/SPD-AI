# Windows Rogue survival

## Collection

In the [pinned 4.0.3 sources](ROGUE_MECHANICS_SPEC.md), see actors/hero/Hero.handle and actPickUp, items/Heap.peek and title, Item.doPickUp and collect, Gold.doPickUp, keys/Key.doPickUp, journal/Notes.KeyRecord, actors/hero/Belongings.getAllItems and items/bags/Bag.iterator. A visible, seen, nonhidden ordinary heap contributes only its top item's displayed name, category, count and identification flag under cells[].loot. Sale goods and containers have no loot action. The inventory object includes accessible items (including equipped and nested), backpack free_slots, gold and total journal keys. Item handles expire every revision.

After combat slots comes PICK_UP with cell [x,y]. Require current local sight, same or adjacent walkable cell, no hostile in sight, occupant, plant, visible trap or container, and mobility for an approach. Unknown collection behaviors are skipped. Require a free top-level slot except for gold and keys, conservatively skipping possible merges at capacity. Unsupported tuples are rejected before input.

Hero.handle routes to PickUp. An adjacent request may take a step and a pickup, spending multiple ticks. At the next ready frame the bridge compares total quantity by public category and name across bags and equipment, or the corresponding counter. Only arrival plus the full expected increase yields pickup.verified. A mismatch returns blocked with the measured delta, even if time passed. Terminal frames omit the receipt. Re-reading returns only the snapshot.

The survival controller delegates threats to combat. Otherwise it stages near remembered loot using known terrain and enabled first steps, checks sight again, collects and resumes. It stops on a blocked action. No chest, shop, stair, journal page or automatic inventory disposal support.
