# Rogue mechanics · Shattered Pixel Dungeon 4.0.3

## A. Character configuration and evidence

Use [the fixed build](../config/rogue_build.json). Rogue → Assassin → Smoke Bomb is a progression target. Start a normal run with no subclass or armor ability. Never inject points, replace talents, select a fallback or spend bonus points beyond the targets. The order of purchases remains open.

Source baseline is [official v4.0.3, code 932](https://github.com/00-Evan/shattered-pixel-dungeon/releases/tag/v4.0.3), [commit 0fbf411](https://github.com/00-Evan/shattered-pixel-dungeon/tree/0fbf411d7e785c4cd99e2459d5361e2c534d65f6). Paths below are relative to [the core package](https://github.com/00-Evan/shattered-pixel-dungeon/tree/v4.0.3/core/src/main/java/com/shatteredpixel/shatteredpixeldungeon). Line numbers refer only to this pin. Shorthand H = `actors/hero`, B = `actors/buffs`, M = `actors/mobs`, I = `items`. English labels come from `core/src/main/assets/messages/{actors/actors,items/items}.properties`. All mechanics below are static source findings, with model choices and outstanding checks labeled separately. Times are game ticks or scheduled durations. They need not equal the number of decisions.

| Tier | Fixed targets | Base levels | Points |
|---|---|---|---:|
| 1 | Protective Shadows 2, Sucker Punch 1, Cached Rations 2 | 2–6 | 5 |
| 2 | Mystical Meal 1, Inscribed Stealth 2, Wide Search 1, Silent Steps 2 | 7–12 | 6 |
| 3 | Enhanced Lethality 3, Assassin's Reach 3, Enhanced Rings 2 | 13–20 | 8 |
| 4 | Hasty Retreat 4, Body Replacement 2, Heroic Energy 4 | 21–30 | 10 |

**Total 29.** H/Talent.java:133–143,201,436–445,963–1136 defines caps, thresholds and talent pools. H/Hero.java:380–419 tracks purchases, gates tiers 3 and 4 and allows two extra points in a boosted tier. Enhanced Rings belongs to the Rogue's tier 3 pool, while the other two selected tier 3 talents require Assassin. Extra points stay unused.

- **Rogue** has no ranks. H/HeroClass.java:100–151,204–219,330–344 checks `UNLOCK_ROGUE` on release builds. Earn it through ten surprise attacks in one eligible game (M/Mob.java:851, Statistics.java:107, Badges.java:980–983,1180–1219). Custom seeded runs restrict badge awards. Do not use debug unlocks. Refuse reset if the isolated profile lacks the badge.
- Normal start gives cloth armor, food, velvet pouch, waterskin, identified dagger, equipped active artifact slot with an identified Cloak of Shadows, and three identified throwing knives (I/weapon/missiles/MissileWeapon.java:69,357). Passive cloak recharge starts equipped. Stealth starts off. Cloak and knives occupy the first quickslots. Identify, Magic Mapping and Invisibility item types become known through `identify()`, which does not itself put those consumables in the backpack. Challenge settings can block starting gear.
- **Assassin** has no ranks. Tengu drops Tengu's Mask (M/Tengu.java:215). Choosing consumes the mask, spends one tick, sets subclass, initializes tier 3 and attaches Preparation if already invisible (I/TengusMask.java:94–107).
- **Smoke Bomb** has no ranks. Dwarf King drops the Dwarf King's Crown (M/DwarfKing.java:563–565). Equip the intended armor first. I/KingsCrown.java:63–78 opens the choice for the currently worn armor. Lines 90–125 consume the crown, spend one tick, upgrade the armor, set the ability and initialize tier 4. H/HeroClass.java:285–286 lists it for Rogue. The class armor must be worn for use.

## B. Talent mechanics

Ranks below run from +1 through the indicated maximum. Unless a cost is listed, each talent is passive and adds no separate activation charge or action. Effects require the point to have been allocated. Sections C–G give the timing, exceptions and source details for the linked systems.

| Talent | Max | Verified effect by rank and trigger | Implementation |
|---|---:|---|---|
| Protective Shadows | 2 | While invisible gain 1 Barrier every other tick to 3 / every tick to 5. First tick can grant 1 at either rank. See D. | H/Talent.java:217–239,534 |
| Sucker Punch | 2 | First qualifying surprise attack proc per mob adds a random integer 1–2 / exactly 2. A tracker on that mob prevents repeats with no timed reset. | H/Talent.java:883–888,941, H/Hero.java:1545 |
| Cached Rations | 2 | Up to 2 / 3 Supply Rations placed in chests during eligible generation. Each is a one-use item. See G. | levels/RegularLevel.java:533–562 |
| Mystical Meal | 2 | Food takes 1 tick at either rank, Supply Rations take 0. Eating requests 3 / 5 turns of artifact recharge. See G. | H/Talent.java:614–616,670–677, I/food/Food.java:101–110 |
| Inscribed Stealth | 2 | Successful scroll or spell talent hook adds 3 / 5 ticks of Invisibility times the item factor. Double factor gives 6 / 10. See C. | H/Talent.java:763–771, I/scrolls/Scroll.java:196–207 |
| Wide Search | 2 | Rogue radius 2 square becomes radius 3 rounded / radius 3 square. Applies to intentional and passive searches. | H/Hero.java:2502–2639 |
| Silent Steps | 2 | Sleeping mob excludes the hero as a wake candidate at distance ≥3 / ≥2. Other hostiles can wake it. No effect on already awake pursuit. | M/Mob.java:1220–1268, Sleeping |
| Enhanced Lethality | 3 | Raises the post-hit execution fraction at each Preparation stage. Exact four-stage values in E. | B/Preparation.java:78–109,162–164 |
| Assassin's Reach | 3 | Raises Prepared Strike landing distance by stage. Exact four-stage values in E. | B/Preparation.java:90–100,269–327 |
| Enhanced Rings | 3 | Artifact-use hook grants +1 effective ring level for 3 / 6 / 9 ticks. Refresh via prolong, no accumulating levels. | H/Talent.java:805–808, I/rings/Ring.java:349–358, B/EnhancedRings.java:38–49 |
| Hasty Retreat | 4 | Normal Smoke Bomb grants effective 1 / 2 / 3 / 4 turns of Haste and Invisibility. See F. | H/abilities/rogue/SmokeBomb.java:132–137 |
| Body Replacement | 4 | Normal Smoke Bomb leaves one wooden decoy with 20 / 40 / 60 / 80 HP and additional reduction 1–3 / 2–6 / 3–9 / 4–12. | H/abilities/rogue/SmokeBomb.java:119–130,165–198 |
| Heroic Energy | 4 | Every armor use costs 12 / 23 / 32 / 40 percent less. See F. | H/abilities/ArmorAbility.java:71–90 |

**Search.** H/Hero.java:210–211,2502–2639 uses ShadowCaster rounding for the 7×7 circle and clips to map bounds. Normally only other cells in field of view qualify. Foresight overrides shape, range and detection. Intentional search finds ordinary searchable secrets, costs 2 time and applies an additional 4 hunger on an unlocked floor (10 with cursed Talisman). Passive base chances are `0.4 − depth/250` for secret traps and `0.2 − depth/100` for secret doors. A cursed Talisman suppresses passive success. Unsearchable traps normally stay hidden. The intro overrides detection chance to zero. Search eligibility must never imply a secret exists.

**Surprise.** M/Mob.java:907–915 tests hero invisibility, lack of prior detection or exclusion from the mob's valid view, plus ability to surprise. H/Hero.java:752–759 rules out an insufficient-strength weapon and a flail on the ordinary weapon path. I/weapon/melee/Dagger.java:62–79 and I/weapon/missiles/ThrowingKnife.java:56 onward bias surprise rolls toward the top quarter. Sucker Punch is a separate attack proc. Never export the mob's private perception or tracker.

## C. Stealth system

`Char.invisible` counts overlapping sources. B/Invisibility.java:36–120 and I/artifacts/CloakOfShadows.java:303–315,374–380 independently increment/decrement it. Each attach requests one shared Preparation for Assassin and one Protective Shadows tracker when trained. Time stasis can also change the counter without running those same hooks. Observe actual displayed effects.

- B/Buff.java:175–194 reuses an existing matching buff. Timed `affect` spends additional duration, while `prolong` postpones expiry to at least the requested delay, subject to resistance. I/potions/PotionOfInvisibility.java:42 uses prolong with 20. B/Shadows.java:58–112 and `actors/blobs/Foliage.java:88` apply a related foliage effect, refreshed to 2, blocked or broken by an adjacent differently aligned mob.
- I/scrolls/Scroll.java:71,95–97,196–207 dispels first, spends 1, then checks `talentChance` for Inscribed Stealth. Ordinary defaults are chance and factor 1. Upgrade, Transmutation and exotic Enchantment and Metamorphosis set factor 2. I/spells/Spell.java:38–40, TargetedSpell.java:62–67 and InventorySpell.java:92–101 show item-specific costs, dispel and chance checks. MagicalInfusion and Recycle set factor 2. Recycle and PhaseShift illustrate chance `1 / Recipe.OUT_QUANTITY`. A canceled use or spell without a successful hook cannot be counted on. Metamorphosis conflicts with the build.
- H/Hero.java:475–486,2366–2381 resolves ordinary melee and missile attacks before dispelling, including after a miss. `Invisibility.dispel` clears matching invisibility buffs, cloak stealth and Preparation together. A scroll can therefore end a long preparation before generating fresh stealth. Natural expiry of one source can leave another active.

**Cloak of Shadows** (artifact level 0–10, I/artifacts/CloakOfShadows.java:51–137,176–203,229–365). Starts 3/3. Capacity rises by one per upgrade to 10. This build excludes Light Cloak. Require equipped, uncursed, no Magic Immune and either positive charge or active stealth to toggle. Activation spends 1 and calls `Talent.onArtifactUsed`. Manual deactivation has no explicit spend, removes the cloak's contribution and clears Preparation if no invisibility remains.

`turnsToCost` starts at zero. The first active tick decrements charge, then sets the counter to 4 after a successful payment. Repeat every 4 ticks. Zero charges can coexist with paid time. The next unaffordable payment detaches and interrupts. Early dispel can still deduct a charge if payment is due. Use icon countdown and charge separately. A paid tick grants experience with `d = hero level − (1 + 2 × cloak level) − max(0, cloak level − 6)`. Gain rounded `10 × 1.1^d` for nonnegative d or `10 × 0.75^(-d)` otherwise. At `50 × (level + 1)` experience consume the threshold and upgrade below cap.

Passive gain per tick is `Artifact.rechargeSpeedMultiplier / (45 − missing)` with `missing = capacity − charge + 5 × max(0, level − 7)/3`. Requires non-full, equipped, uncursed, no Magic Immune, cloak stealth inactive and `Regeneration.regenOn()`. Other invisibility alone does not pause it. External `charge` adds 0.25 per unit when eligible, even during stealth. `directCharge` adds whole charges up to cap. I/artifacts/Artifact.java:261–274 and I/rings/RingOfEnergy.java:36–44 apply `1.175^buffedBonus` to natural recharge.

## D. Defensive system

H/Talent.java:217–239,534 starts the tracker on eligible attachment or talent upgrade while invisible. Its initial accumulator is 0.5. Below the rank cap add `0.5 × rank` per tick. At ≥1 reset to zero and add 1 to the shared Barrier. Otherwise even `incShield(0)` resets decay. A larger existing Barrier is not clipped. Leaving invisibility stops generation on the next tracker check. Remaining shielding persists subject to damage and decay.

B/Barrier.java:39–65,90–96 accumulates `min(1, shielding/20) × HoldFast.buffDecayFactor(target)` per tick and absorbs 1 when the accumulator reaches 1. The player sees Barrier strength. No attribution to an individual producer is available. Avoid treating five as a cap on all shields.

## E. Assassin system

**Preparation / Prepared Strike** is automatic, has four stages and no separate resource cost. B/Preparation.java:56–164,189–214 acts after ordinary buffs, increments while invisible and detaches otherwise. Highest reached threshold wins, with stage I as fallback even before tick one. The counter can continue beyond nine. The indicator caps its number at nine. Higher stages affect damage, execution and blink together.

| Stage | Invisible ticks | Best of rolls | Bonus | KO threshold % at Lethality 0 / 1 / 2 / 3 | Blink tiles at Reach 0 / 1 / 2 / 3 |
|---|---:|---:|---:|---|---|
| I | 1 | 1 | 10% | 3 / 4 / 5 / 6 | 1 / 1 / 2 / 2 |
| II | 3 | 1 | 20% | 10 / 13 / 17 / 20 | 2 / 3 / 4 / 5 |
| III | 5 | 2 | 35% | 20 / 27 / 33 / 40 | 3 / 4 / 6 / 7 |
| IV | 9 | 3 | 50% | 50 / 67 / 83 / 100 | 4 / 6 / 8 / 10 |

`actors/Char.java:388–418,483–532` uses the rounded best roll times the stage multiplier (multiply before rounding), then applies combat modifiers, defense proc, reduction and attack proc on the normal path. After damage and imbues, a surviving different-alignment target must be vulnerable to the attacker and have **HP / HT strictly below** the threshold. Divide the fraction by five for bosses and minibosses. At full build, stage IV against a boss requires under 20%, and 100% for ordinary targets still excludes full HP. The KO branch sets HP to zero and handles special survival effects. Do not infer guaranteed death from a bar.

B/Preparation.java:265–327 targets a visible character, excluding self, NPCs and targets charming the hero. If already attackable, queue a normal attack. Otherwise compute a bounded path over passable or avoid cells, crossing hazards and actors. Choose a vacant passable neighbor of the target (flying permits avoid), minimizing path distance then true distance from the hero. Reject rooted relocation or no reachable landing. Occupy the cell, refresh view and queue attack. No separate blink time is charged. The range limits the landing path, not raw distance to the enemy. No user-selected landing exists for this strike.

## F. Smoke Bomb system

I/armor/ClassArmor.java:141,164–205,335–347 starts converted armor at 50, displays floored percent, and charges while active by `0.2 × RingOfEnergy.rechargeSpeedMultiplier` per tick to 100 if regeneration is enabled. H/abilities/ArmorAbility.java:40–55,71–90 and H/abilities/rogue/SmokeBomb.java:60–152 require the chosen ability, equipped class armor and sufficient actual charge. Base 50 costs nominally 44 / 38.5 / 34 / **30** with Heroic Energy. Preserve Java float comparisons. No Shadow Step is allocated, so existing invisibility grants no discount or instant cast.

1. Use the cell selector. Cancel spends nothing. Target must be in hero FOV and reachable within 6 path steps over passable or avoid cells. Occupied other destinations and rooted relocation fail before deduction. Self is allowed even rooted. A reachable hazard may be dangerous.
2. Deduct cost. At the origin, adjacent non-allied mobs receive prolong of half `Blindness.DURATION`, nominally 5 ticks (B/Blindness.java:29). Hunting mobs switch to wandering. No promise of permanent escape.
3. Body Replacement removes existing `NinjaLog` actors and spawns a passive allied **wooden decoy** at the origin. H/abilities/rogue/SmokeBomb.java:165–198 and M/npcs/NPC.java:28–44 give defense skill 0, inorganic property, `20 × rank` HP and additional `Random.NormalIntRange(rank, 3 × rank)` reduction. Immune to Dread, Terror, Amok, Charm, Sleep and AllyBuff. No fixed lifetime in this implementation and no guaranteed taunt.
4. Hasty Retreat uses timed affect for Haste and Invisibility, each `0.67 + rank` before the cast spends one tick. Haste multiplies movement speed by 3 (`actors/Char.java:775`). The hero appears at the target, occupies the cell and refreshes vision. Invisibility can start Preparation and shielding. This is an armor use, with no cloak charge cost or artifact-use hook.

## G. Resource management

- **Cached supply.** levels/RegularLevel.java:533–562 tries one chest per eligible generation. Starting counter 0 advances by 2 on success. Depth gate is `2 + count` plus one only if `count > 4`, with `count < 2 + 2 × rank`. Thus minimum depths for a fresh counter are **2, 4, 6** despite the comment saying 2/4/7. Placement needs a valid special room excluding secret and shop rooms, EMPTY_SP, water and pedestals. Failed placement or late investment can delay supply. Never expose generated locations.
- I/food/SupplyRation.java:34–69 supplies 200 base food, heals 5 up to HT and directly restores 1 charge to a carried cloak. Costs 1 tick without meal training. I/food/Food.java:47–51,87–123 gives ordinary food 300 energy and 3 ticks before training. No Food and cursed Horn can reduce satiety. H/Talent.java:670–677 raises remaining Artifact Recharge to the requested amount only if lower. Horn-sourced refresh excludes the horn itself. B/ArtifactRecharge.java:44–79 iterates eligible artifact buffs per tick. Do not hard-code a net cloak gain, especially with multiple active buffs.
- B/Hunger.java:40–41,64–106,128–170 normally adds one per tick, hungry at 300 and starving at 450. Starvation transition deals 1, then accumulates HT/1000 per tick and deals the integer part when above 1. Locked floors, Well Fed, intro and Challenge Arena pause normal ticking. B/Regeneration.java:43–120 normally restores 1 HP per 10 ticks below cap while alive, enabled and not starving. `regenOn` itself tests Locked Floor, so starvation alone does not disable cloak or armor recharge. I/potions/PotionOfHealing.java:52–66 normally cures and schedules healing of integer `0.8 × HT + 14`, with a separate No Healing challenge path.
- **Equipment.** Keep cloak charge and armor percent separate. Enhanced Rings refreshes on cloak activation and other actual artifact-use callbacks, not every cloak tick. Energy can then accelerate eligible passive recharge. Ring bonuses can be suppressed by Magic Immune. See I/rings/Ring.java:349 onward and B/EnhancedRings.java:38–49 for effective levels and maximum-HP refresh.

## H. Dependencies and outstanding checks

The fixed build can use a Supply Ration to fund cloak stealth, accrue Barrier and Preparation together, then strike or use Smoke Bomb for relocation and renewed stealth. This is a candidate strategy, never a guaranteed sequence. Waiting costs time, burns paid cloak turns and may advance hunger. Recheck the current visible state after each action.

All 24 supplied JPGs were reviewed. The 13 selected talent panels, Assassin and Smoke Bomb agree with the rank tables. `Silent_Steps` is the reference filename form of **Silent Steps**. `Assasin.jpg` and `Rouge.jpg` are filename spellings only. Extra panels such as Shadow Step, Light Cloak and Bounty Hunter confer no points. The Smoke Bomb panel shows base cost, Hasty Retreat shows effective turns and the Assassin panel describes the nine-turn benefit ceiling. The Cached Rations panel promises counts, not floors.

**Unresolved until Windows replay.** Check first paid cloak tick versus first decision, concurrent artifact recharge callbacks, displayed fractional durations, self-target Smoke Bomb with a decoy on the same tile, blink interruptions and late cache placement. No screenshot proves event order or confirms the local profile unlock. No live run was used to infer these mechanics.
