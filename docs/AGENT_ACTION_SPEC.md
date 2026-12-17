# Agent actions and masking · proposed v1

Applies only to the [Windows bridge](GAME_ADAPTER_SPEC.md) and [fixed build](../config/rogue_build.json). Phase 5 implements WAIT, MOVE, OPEN_DOOR, ATTACK, PICK_UP, EQUIP, UNEQUIP, IDENTIFY and USE_ITEM. See [survival](SURVIVAL.md) for the implemented subset. Other rows are future requirements and are rejected by the current adapter. References use the [mechanics source root](ROGUE_MECHANICS_SPEC.md). H means `actors/hero/Hero.java`.

## One input per decision

`perform_action` takes the exact object advertised in `candidates` and the enclosing episode and revision. A cell is `[x,y]` in the observation frame. An entity, item, option, verb or prompt is an opaque string from that revision. Zero parameters means `{}`. No extra parameters, auto-targets, free text or arbitrary Java method names. A policy requests an input. The game determines movement, elapsed time, inventory changes, prompts, hits, misses and death.

```json
{"v":1,"id":"p8","op":"perform_action","episode":"e1","revision":7,"args":{"action":{"id":"MOVE","params":{"cell":[1,0]}}}}
```

Global failures apply to every row. Reject unknown or masked tuples, bad types, wrong prompt and publicly invalid conditions with `invalid_action`, and expired revisions with `stale_revision`. No dispatch, cost or hidden reason. If a valid input is dispatched, report actual public outcome, including `blocked` or `prompt`, and a new revision. No synthetic wait, refund or repeated action. A displayed game warning is allowed. Internal validation failures must not reveal hidden details. A failure to reach another stable boundary truncates the worker.

## Implemented Windows mask

Phase 3.5 derives these slots only from current local sight. The Python controller can use remembered cells for planning but requires the next cell in the current FOV and an enabled slot. Shrinking sight cannot turn historical terrain into an actionable destination.

[StepActions](../bridge/java/StepActions.java) uses only the public observation. The first nine slots are WAIT, NW, N, NE, W, E, SW, S, SE. Directions carry the adjacent destination in spawn-relative coordinates. A visible ordinary closed door gets OPEN_DOOR. Every other direction gets MOVE. Missing and remembered-only neighbors always have a false mask. Root, visible occupants, items, containers, plants and nonwalkable terrain (including stairs, known active traps and locks) also disable movement.

[Bridge](../bridge/java/Bridge.java) validates the complete enabled tuple. As in scenes/CellSelector.moveFromActions, it calls Hero.handle and then Hero.next for a move. It interrupts a different routed action before submission. A dispatched step ends with applied at the requested cell, blocked otherwise, or terminal on death. Use elapsed_ticks for actual cost. Unexpected prompts stop the worker. Automatic search, door changes, terrain effects and enemies remain under game control.

### Items

After attacks come ordinary pickup candidates in current cell order, then inventory actions in accessible item order. Each known identification scroll contributes one tuple per supported unidentified target. Use the latest candidate and mask, never a cached slot. Example shapes include `{"id":"USE_ITEM","params":{"item":"i450_4","verb":"EAT"}}` and `{"id":"IDENTIFY","params":{"item":"i8_5","target":"i8_6"}}`. [Survival](SURVIVAL.md) specifies the exact supported items, safety restrictions and feedback including interrupted approaches.

### Ordinary melee

```json
{"id":"ATTACK","params":{"entity":"r7_0","cell":[3,4]}}
```

One extra slot per current hostile follows movement slots, in observation order. Copy the exact advertised tuple for this revision. Eligibility requires a current visible adjacent rat or sewer snake and no displayed player Charm. Root alone allows adjacent melee. No speculative reach, attackDelay, damage or accuracy calls. Unsupported enemy types and distant enemies are masked. Java checks the entire tuple, current occupant, sight and adjacency, and requires Hero.handle to route HeroAction.Attack for that same target before Hero.next. Bad targets cost no turn.

Hero.actAttack triggers sprite.attack. Hero.onAttackComplete calls Char.attack, dispels invisibility and spends the engine attack delay. Actor.process schedules subsequent turns including enemy responses. Mob.destroy awards eligible XP. A nonterminal attack reply has `outcome="applied"` for a submitted attempt including a miss. `defeated=true` requires the exact localized public hero defeat message for the selected enemy (actors/Char.java:562–578, utils/GLog.java). No other log content crosses the bridge. Disappearance alone proves nothing. A steady bar may mean a miss, mitigation or damage inside the same band.

## Ready phase

Route normal cell inputs through `scenes/GameScene.java:1612,1820–1825` → `Hero.handle` (1932–2019) → `actors/hero/HeroAction.java`. Respect routing priority. Expose only the appropriate public intent for a given click. Avoid automatic long-distance pathing in v1. A door step, pickup, shop or stair click can have additional consequences. Do not force state or call a resolution method to bypass a prompt.

| ID | Required params | When offered | Expected result and game-side failure |
|---|---|---|---|
| `MOVE` | cell | Adjacent in eight directions, publicly traversable, no known blocking occupant or root, ordinary step route | Attempt one step, process terrain. May prompt for hazard, be interrupted or blocked. H:1025–1041, levels/Level.occupyCell. |
| `WAIT` | none | Ordinary controllable turn | `Hero.rest(false)` spends one constant rest tick. New effects or death may follow. No continuous rest. H:209,1516–1533. |
| `SEARCH` | none | Alive with intentional search available | `Hero.search(true)` pays search costs even on no discovery. H:2502–2639. |
| `ATTACK` | entity, cell | Visible attackable target in publicly supported weapon reach, no displayed charm restriction | Resolve one attack request, possibly miss or fail if unreachable. Natural Preparation applies. H:762–789,1469–1509,2366–2381. |
| `INTERACT` | entity | Visible NPC, ally or object advertising interaction within public reach | Use normal interaction, including conversation or swap. May decline or open a choice. H:1043–1065. |
| `OPEN_DOOR` | cell | Adjacent ordinary closed door, normal step available | Enter and open through `levels/Level.java:1223,1266` and `levels/features/Door.enter`. Movement failure can prevent entry. |
| `UNLOCK` | cell | Adjacent visible locked door or exit, matching publicly held key or applicable special-door rule | Request unlock. Game handles key use or refusal. H:1259–1319 checks iron, crystal, worn and hero-locked cases. Never inspect an undisclosed curse. |
| `OPEN_CHEST` | cell | Visible reachable container presentation, including same-looking disguises. Known lock requires appropriate key | Click container. May open, reveal danger or fail. No preview of contents. H:1206–1258,1977–1995. |
| `PICK_UP` | cell | Shown ordinary heap on hero or adjacent with the public pickup route | Approach if needed and request pickup of displayed top item. Full pack or interruption may leave it. H:1125–1205,1977–1995. |
| `BUY` | cell | Accessible displayed sale heap in the buy route | Open trade prompt. Price, inventory or shop rules may prevent purchase. H:1067–1094, windows/WndTradeItem.java. |
| `ALCHEMY` | cell | Publicly usable adjacent alchemy station | Enter alchemy interaction or receive game refusal. H:1095–1124,1955, scenes/AlchemyScene.java. |
| `MINE` | cell | Shown mine terrain, relevant pickaxe accessible and adjacent | Issue game mining input. Blocked terrain or interruption may prevent completion. H:1323 onward,1968–1976. |
| `DESCEND` | cell | Shown downward transition under the hero or adjacent with no visible enemies, no known lock, root, plant or route exclusion | Approach if necessary and request transition. May prompt, refuse or load a level. H:1440–1467,2003–2009. |
| `ASCEND` | cell | Same conditions for displayed upward transition | Request return or surface choice. Surface restrictions or confirmation can prevent travel. `levels/SewerLevel.activateTransition`. |
| `USE_ITEM` | item, verb | Accessible item and displayed allowed verb for food, drink, read, throw, zap, cast, activate, drop, Amulet end or other audited use | Invoke visible item action. Time, consumption, selection and refusal depend on item. `items/Item.java:110–183`, `windows/WndUseItem.java:56`. Exclude dedicated actions below. |
| `IDENTIFY` | item, target | Known scroll of identify and an unidentified supported bag or equipped target | Read and select the target via WndBag. See [survival](SURVIVAL.md). |
| `EQUIP` | item | Accessible unequipped item with equip action and no known blocking replacement | Equip or open slot choice. A curse or slot rule may prevent it. `items/EquipableItem.java:49–94`. |
| `UNEQUIP` | item | Worn item with unequip action and no known effective curse lock | Remove, refuse or drop to floor if collection fails. `items/EquipableItem.java:124–151`. |
| `CLOAK_ON` | none | Equipped inactive Cloak of Shadows, displayed positive charge, permitted stealth action, no known curse or Magic Immune | Start stealth and spend 1. Recheck actual buff and charges after processing. Failure leaves stealth off. `items/artifacts/CloakOfShadows.java:69–102`. |
| `CLOAK_OFF` | none | Active cloak with toggle available, including paid time at zero charge | Stop cloak contribution without explicit time spend. Overlapping effects may persist. Unavailable toggle fails. Same file:103–110. |
| `PREPARED_STRIKE` | none | Assassin with the actual Preparation action indicator available | Open the enemy cell selector via `actors/buffs/Preparation.doAction`. No separate charge. Expired preparation invalidates the request. |
| `SMOKE_BOMB` | none | Smoke Bomb chosen, class armor worn, ability available and charge adequate per public display | Invoke armor ability to open its destination selector. Insufficient actual charge can be refused. `items/armor/ClassArmor.java:189–205`, `actors/hero/abilities/ArmorAbility.use`. |
| `WEAR_MASK` | item | Accessible Tengu's Mask, Rogue with no subclass and wear offered | Open WndChooseSubclass. A missing item or earlier selection invalidates the request. `items/TengusMask.java:58–75`. |
| `WEAR_CROWN` | item | Accessible Dwarf King's Crown, no ability yet, armor already worn and wear offered | Open WndChooseAbility for current armor. No armor fails. `items/KingsCrown.java:63–78`. |
| `UPGRADE_TALENT` | tier, talent | Integer tier 1–4, exact configured name, unlocked, point available and current rank below both target and game cap | Use the normal talent purchase flow for one rank. Reject wrong tier, replacement or extra rank. `ui/TalentButton.java:249` and H:380–419. |

Preparation builds automatically by remaining invisible while time passes. Use `WAIT` or another legal input. There is no free charge-up operation. Ordinary attack, cloak and spell interactions are specified in [sections C–F](ROGUE_MECHANICS_SPEC.md).

## Prompt phase

Only the owning prompt can receive inputs. Each row requires `prompt` in addition to the params shown. Bind a confirmation to the specific pending choice and regenerate handles after every response. Unsupported dialog semantics are a fault, never an invitation to guess.

| ID | Additional params | When offered | Expected result and game-side failure |
|---|---|---|---|
| `STRIKE_TARGET` | entity | Active Preparation selector, visible qualifying non-self, non-NPC target, no charm, direct attack or plausible public landing in range without rooted relocation | Select target cell. Direct attack or game-chosen blink then attack. Invalid target or no landing can fail. `actors/buffs/Preparation.java:269–327`. |
| `SMOKE_DESTINATION` | cell | Active Smoke Bomb selector, visible self or publicly unoccupied destination reachable within 6 via known passable or avoid cells, self only if rooted | Game validates, deducts charge, blinds near origin, triggers trained talents and relocates. Invalid destination costs no charge. `actors/hero/abilities/rogue/SmokeBomb.java:87–152`. |
| `SELECT_CELL` | cell | Other audited item or skill selector and a permitted public cell | Submit target. Effects, collision or rejection are game controlled. `GameScene.selectCell`. Exclude the two selectors above. |
| `SELECT_ITEM` | item | Active displayed item chooser with selectable public entry | Submit one item for use, equipment, trade, crafting or revival. Can reprompt or reject. `windows/WndBag.java`, `windows/WndResurrect.java:147–158`. |
| `CHOOSE_ASSASSIN` | none | Mask choice shows Assassin and no prior subclass | Pick Assassin only. Confirmation leads to `TengusMask.choose`. On mismatch stop. `windows/WndChooseSubclass.java:102–119`. |
| `CHOOSE_SMOKE_BOMB` | none | Crown ability choice offers Smoke Bomb on intended worn armor | Pick Smoke Bomb only. Confirmation leads to `KingsCrown.upgradeArmor`. On mismatch stop. `windows/WndChooseAbility.java:109–126`. |
| `CHOOSE_OPTION` | option | Visible enabled allowlisted option for confirmation, dialogue, shop, alchemy, resurrection, Amulet or surface choice | Submit one option. May return another prompt, resume, fail or end. Exclude random selection, build changes and confirmations unrelated to recorded intent. |
| `CANCEL` | none | Selector or window explicitly permits cancellation | Use its ordinary cancel path. Existing costs can persist. Never synthesize back on a mandatory choice. `scenes/GameScene.java:1616–1621` and individual window handlers. |

Smoke Bomb selects a landing cell. Prepared Strike selects an enemy and cannot request a particular neighbor. Keep these two control flows distinct. Avoid paths through unknown terrain during public feasibility checks. Record conservative exclusions in evaluation.

## Mask generation and enforcement

1. Freeze the sanitized observation at a stable decision. First restrict by phase and current prompt, then enumerate typed tuples in a fixed ID order (tables above), row-major cell order and public inventory or option order. No private IDs or RNG. Use one canonical tuple per input.
2. Compute a same-length Boolean `mask` solely from public preconditions and the fixed build. Include disabled entries only when their existence is public. A true bit authorizes a player attempt, without guaranteeing success. Keep uncertain enemy reactions, unidentified item effects and hidden collisions out of eligibility. If only a rounded value is visible, leave plausible attempts to the game.
3. Never use engine queries that inspect unseen actors, roll damage or consume effects to generate a mask. In particular `Hero.canAttack` can invoke reach logic and `Hero.attackDelay` can detach a buff. Do not call these as speculative probes. Use the public geometry, known equipment, UI and documented restrictions. Recheck the actual input through normal game handling only on dispatch.
4. Python maps complete tuples to stable action indices and masks unused slots. Java validates the exact candidate again. Neither side permits bypass via generic verbs, selectors, random class buttons, crown trades, talent replacement or bonus-point spending. For unknown item outcomes handle any unexpected build-changing prompt by safe cancellation or halt. Verify the actual build after each transition and fault on any divergence.
5. Terminal snapshots carry no actions. A busy state receives no policy call. A stable nonterminal decision with no safe supported input raises `unsupported_prompt` or a worker fault and truncates. Do not enable an illegal fallback or sample an all-false mask.

**Pending verification.** Test at least one valid, invalid and stale input per ID. Include adjacent occupied cells, fog changes, secret-equivalent maps, unknown curses, last cloak charge, already-in-range and rooted strikes, self Smoke Bomb, exactly sufficient displayed charge, a two-stage item use, ordinary doors versus locks, pending revival and all talent caps. Check canceled and blocked inputs against the actual game clock. Verify every supported prompt against Windows UI before enabling it.
