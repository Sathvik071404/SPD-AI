# Windows Rogue survival

## Collection

In the [pinned 4.0.3 sources](ROGUE_MECHANICS_SPEC.md), see actors/hero/Hero.handle and actPickUp, items/Heap.peek and title, Item.doPickUp and collect, Gold.doPickUp, keys/Key.doPickUp, journal/Notes.KeyRecord, actors/hero/Belongings.getAllItems and items/bags/Bag.iterator. A visible, seen, nonhidden ordinary heap contributes only its top item's displayed name, category, count and identification flag under cells[].loot. Sale goods and containers have no loot action. The inventory object includes accessible items (including equipped and nested), backpack free_slots, gold and total journal keys. Item handles expire every revision.

After combat slots comes PICK_UP with cell [x,y]. Require current local sight, same or adjacent walkable cell, no hostile in sight, occupant, plant, visible trap or container, and mobility for an approach. Unknown collection behaviors are skipped. Require a free top-level slot except for gold and keys, conservatively skipping possible merges at capacity. Unsupported tuples are rejected before input.

Hero.handle routes to PickUp. An adjacent request may take a step and a pickup, spending multiple ticks. At the next ready frame the bridge compares total quantity by public category and name across bags and equipment, or the corresponding counter. Only arrival plus the full expected increase yields pickup.verified. A mismatch returns blocked with the measured delta, even if time passed. Terminal frames omit the receipt. Re-reading returns only the snapshot.

The survival controller delegates threats to combat. Otherwise it stages near remembered loot using known terrain and enabled first steps, checks sight again, collects and resumes. It stops on a blocked action. No chest, shop, stair, journal page or automatic inventory disposal support.

## Equipment knowledge

See Item.visiblyUpgraded, visiblyCursed, isIdentified, weapon/melee/MeleeWeapon.info, armor/Armor.info and rings/Ring.name, info and isIdentified. The public weapon damage or armor absorption range, tier and strength requirement follow the inspection panel. A null known_level means the range and strength use the displayed level-zero estimate. Null known_curse means unknown. Once revealed, the safety flag includes a cursed enchantment or glyph. Unknown rings keep their gem label. Type knowledge is distinct from full identification. Only fully identified rings include their inspection text. No underlying item.value(), raw levels, private class names or undiscovered effects enter the policy.

EQUIP and UNEQUIP take one current item handle. The public mask requires no visible enemy and identified, curse-free melee weapon, armor or ring. Equipping checks strength, safe replacement or an open ring/misc slot. Removal requires bag space. The cloak is never displaced. The bridge calls EquipableItem.execute, following KindOfWeapon, Armor and KindofMisc.doEquip and doUnequip. It checks the resulting slot or bag membership and reports blocked on failure.

IDENTIFY takes item and target handles for a known ScrollOfIdentify and unknown gear, with no threat or visible effects. The worker selects mixed desktop UI in its temporary settings so GameScene.selectItem opens WndBag. Scroll.execute and InventoryScroll.doRead open the real selector. The adapter checks itemSelectable, hides the bag and calls onSelect as in WndBag. ScrollOfIdentify performs identification. Missing selectors fail closed as unsupported_prompt. Other inventory prompts remain unsupported.

## Equipment strategy

Python compares the sum of displayed endpoints within the same slot, preferring strict improvements and preserving ties. This proxy omits speed, excess strength damage and dagger surprise bonuses. It stores heavy gear and avoids known curses. A nonnegative identified ring is eligible in a free slot. Ring synergies and effect-specific tradeoffs remain open. The controller proposes spending a known identification scroll on unknown usable-looking gear. These scores express tactical preferences, not game prices. The mask is computed independently.
