# Windows Rogue survival

## Collection

In the [pinned 4.0.3 sources](ROGUE_MECHANICS_SPEC.md), see actors/hero/Hero.handle and actPickUp, items/Heap.peek and title, Item.doPickUp and collect, Gold.doPickUp, keys/Key.doPickUp, journal/Notes.KeyRecord, actors/hero/Belongings.getAllItems and items/bags/Bag.iterator. A visible, seen, nonhidden ordinary heap contributes only its top item's displayed name, category, count and identification flag under cells[].loot. Sale goods and containers have no loot action. The inventory object includes accessible items (including equipped and nested), backpack free_slots, gold and total journal keys. Item handles expire every revision.

After combat slots comes PICK_UP with cell [x,y]. Require current local sight, same or adjacent walkable cell, no hostile in sight, occupant, plant, visible trap or container, and mobility for an approach. Unknown collection behaviors are skipped. Require a free top-level slot except for gold, keys and dew that fits the waterskin, conservatively skipping possible merges at capacity. Unsupported tuples are rejected before input.

Hero.handle routes to PickUp. An adjacent request may take a step and a pickup, spending multiple ticks. At the next ready frame the bridge compares total quantity by public category and name across bags and equipment, or the corresponding counter. Only arrival plus the full expected increase yields pickup.verified. Arrival with time spent, zero increase and a newly visible hostile returns interrupted. The next decision can fight and later recheck the item. Other mismatches return blocked with the measured delta. Terminal frames omit the receipt. Re-reading returns only the snapshot.

The survival controller delegates threats to combat. Otherwise it stages near remembered loot using known terrain and enabled first steps, checks sight again, collects and resumes. It stops on a blocked action. No chest, shop, stair, journal page or automatic inventory disposal support.

## Equipment knowledge

See Item.visiblyUpgraded, visiblyCursed, isIdentified, weapon/melee/MeleeWeapon.info, armor/Armor.info and rings/Ring.name, info and isIdentified. The public weapon damage or armor absorption range, tier and strength requirement follow the inspection panel. A null known_level means the range and strength use the displayed level-zero estimate. Null known_curse means unknown. Once revealed, the safety flag includes a cursed enchantment or glyph. Unknown rings keep their gem label. Type knowledge is distinct from full identification. Only fully identified rings include their inspection text. No underlying item.value(), raw levels, private class names or undiscovered effects enter the policy.

EQUIP and UNEQUIP take one current item handle. The public mask requires no visible enemy and identified, curse-free melee weapon, armor or ring. Equipping checks strength, safe replacement or an open ring/misc slot. Removal requires bag space. The cloak is never displaced. The bridge calls EquipableItem.execute, following KindOfWeapon, Armor and KindofMisc.doEquip and doUnequip. It checks the resulting slot or bag membership and reports blocked on failure.

IDENTIFY takes item and target handles for a known ScrollOfIdentify and an unidentified weapon, armor, ring or potion, with no threat or visible effects. The worker selects mixed desktop UI in its temporary settings so GameScene.selectItem opens WndBag. Scroll.execute and InventoryScroll.doRead open the real selector. The adapter checks itemSelectable, hides the bag and calls onSelect as in WndBag. ScrollOfIdentify performs identification. Missing selectors fail closed as unsupported_prompt. Other inventory prompts remain unsupported.

## Equipment strategy

Python compares the sum of displayed endpoints within the same slot, preferring strict improvements and preserving ties. This proxy omits speed, excess strength damage and dagger surprise bonuses. It stores heavy gear and avoids known curses. A nonnegative identified ring is eligible in a free slot. Ring synergies and effect-specific tradeoffs remain open. The controller proposes spending a known identification scroll on unknown usable-looking gear. These scores express tactical preferences, independent of game prices.

## Consumable knowledge

These are the supported mechanics in an ordinary unchallenged Rogue run. USE_ITEM takes an item handle and the exact advertised verb EAT or DRINK. The worker calls Item.execute on that item, then compares the public totals at the next decision. The consumption receipt reports label and spent in items or waterskin drops. Zero spend yields blocked. A turn's net HP can also include incoming damage, regeneration and other effects.

| Public signal | Official behavior and source under the pinned Java root |
|---|---|
| Hunger | actors/buffs/Hunger.act, icon and isStarving supply normal, hungry and starving. Thresholds are 300 and 450. Pauses include locked floors and WellFed. The bridge never sends the internal hunger meter. |
| Food | items/food/Food.execute, eatingTime and satisfy consume one ration, usually over three ticks, or one with Mystical Meal. Standard energy is 300 and SmallRation supplies half. Pasty has holiday-specific effects in Pasty.satisfy. Only these foods have EAT, only outside visible danger and when hungry or starving. |
| Dew | items/Waterskin.status displays drops/capacity. Dewdrop.doPickUp stores drops when possible. The bridge requires room for the entire stack. Waterskin.execute chooses how many drops to drink. Dewdrop.consumeDew uses rounded 5% of maximum health per drop combined and caps healing at missing HP for this build. |
| Healing | items/potions/Potion.isKnown, execute and drink guard the ordinary healing potion. PotionOfHealing.apply cures listed ailments and starts Healing with an initial budget of floor(0.8 × maximum HP + 14) under normal rules. Healing.icon makes ongoing recovery public. The bridge withholds additional drinks for healing while full or this effect is active. |
| Strength | PotionOfStrength.apply increases base strength by one. DRINK requires a known ordinary strength potion and no visible threat. Unidentified potions have no use tag or drink action. |

## Strategic choices

The default Reserves thresholds use current HP divided by maximum HP. Keep the starter ration while healthy and merely hungry. At starvation prefer a pasty, then a ration, then a small ration. At or below 60% HP consider earlier food when hungry and use available dew outside combat. At or below 35% HP prefer known healing over dew even during supported combat. Save healing potions above that threshold. Conserve unidentified potions. When no healing potion is known, an identification scroll may be spent on a potion after considering gear. Prefer a known strength increase in safety. These are adjustable baseline decisions without a learned performance claim.

Try `.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p live_survival.py -v` from PowerShell. The ration test supplies only WAIT until natural starvation. The controller selects the food and next move. Ordinary 80-action runs can finish well before hunger. Natural potion, gear and dew availability varies. The probe reports and tests in [AGENTS.md](../AGENTS.md) distinguish observations from release-class fixtures. The mask is computed independently.
