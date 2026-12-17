# Windows game adapter · proposed protocol v1

**Phase 5 scope** — The [Java bridge](../bridge/java/Bridge.java) supports one real, unseeded Rogue reset per JVM, player and public floor observations, WAIT, MOVE, OPEN_DOOR, adjacent ATTACK, PICK_UP, EQUIP, UNEQUIP, IDENTIFY, USE_ITEM and status. Remaining fields, actions and error cases below describe the intended full protocol. All game references use the [4.0.3 source pin and package root](ROGUE_MECHANICS_SPEC.md). The desktop package lives under `desktop/src/main/java/com/shatteredpixel/shatteredpixeldungeon/desktop`. Java owns the game rules. Python can ask for a player decision and submit one player input at a time.

## Run the Windows demonstration

From the project root use `py -3.14 -m venv .venv` once, then `.\.venv\Scripts\python.exe -B -m bridge.demo --show`. Omit `--show` to render in a hidden window. The same graphical game loop runs either way. The spectator window suppresses ordinary keyboard and mouse gameplay. Set `--game` to the Windows release directory if it is outside Downloads. The [Python client](../bridge/client.py) prefers Microsoft JDK 17, or set `SPD_AI_JDK` to a JDK directory containing bin\\javac.exe and bin\\java.exe.

The client checks the normalized fixed build against its Phase 1 SHA-256. It compiles the adapter classes into a new Windows temporary directory, copies only `%APPDATA%\.shatteredpixel\Shattered Pixel Dungeon\badges.dat` if present, and launches with private working directory and user.home. The adapter verifies the desktop manifest, uses absolute preferences and FileUtils paths, and checks the game's own Rogue unlock. No original game slot is opened. The client closes stdin on exit, waits for the worker, stops only that child on timeout and removes the temporary directory. Use a new context for each reset.

```python
from bridge.client import GameClient

with GameClient() as game:
    initial = game.reset_game()
    assert initial == game.get_observation() == game.get_observation()
    after = game.perform_action({"id": "WAIT", "params": {}})
    assert after["observation"]["elapsed_ticks"] == initial["observation"]["elapsed_ticks"] + 1
    print(game.get_game_status())
```

The client returns the data object and tracks episode and revision separately. A fresh request reads the last committed public snapshot after checking the game clock. The clock is `Statistics.duration + Actor.now()` because Actor.fixTime moves whole ticks between the two. This diagnostic is separate from the protocol revision. The origin is the starting cell. The current snapshot has player class, subclass, armor ability, relative cell, floor, HP, max HP, shield, hunger, level, rooted state (Hero.rooted), invisibility and displayed cloak charge and capacity. No hidden state, internal enemy identifiers, seeds or raw game logs enter the protocol.

### Inventory and resources

[InventoryView](../bridge/java/InventoryView.java) adds inventory.items, gold, keys, free_slots and dew_space. [ItemActions](../bridge/java/ItemActions.java) uses public inspection results only. The player includes a healing indicator. See [survival](SURVIVAL.md) for implemented signals, pickup and consumption receipts, source paths, and how to handle interrupted acquisitions. Other inventory fields in the proposed schema below remain future work.

### Combat observations

[CombatView](../bridge/java/CombatView.java) extends the public snapshot at each ready decision. Player armor and weapon are equipped item titles. Strength, shielded HP, xp and next_level_xp follow windows/WndHero.java:191–197. Effects are sorted public names for non-NONE icons as in ui/BuffIndicator.java:192. Any displayed Charm conservatively blocks the initial melee controller. Root restricts stepping. Escape options are the currently enabled steps, without a guarantee of safety.

Each visible hostile gets a handle scoped to the episode and observation revision, formed from the revision and public row-order index. Only displayed names matching the localized Rat or Snake names receive those stable type tags. Other types keep their public label. Distance is max(abs(dx), abs(dy)), adjacent means distance one, and observed_at is the snapshot tick. These fields are threat cues. No internal awareness, attack intent, damage rolls or perception targets are exposed.

windows/WndInfoMob.java:51–65 displays a health bar and buff icons for non-object enemies. ui/HealthBar.java:93–100 scales the health fill by the larger of maximum health and current health plus shielding. Report only the upper quartile boundary (1 to 4), omitting exact values. A 4 can mean any fill above 75%. Only current entities carry handles. Historical reports in Python retain position, label, kind and last_seen without targetability.

### Public floor snapshot

[FloorView](../bridge/java/FloorView.java) projects local sight from the first entry origin for each branch and floor. Signed [x,y] coordinates increase right and down. No dimensions, raw indexes or offscreen updates are sent. See [vision and memory](VISION_AND_MEMORY.md) for source references, Halls behavior and testing limits.

- The wire carries current `cells` with cell, visible, terrain and walkable. Visible extras can include trap, plant, item, item_kind or container. Secret doors look like walls and hidden traps like floor. The default Python client adds timestamps and remembered terrain. Unknown coordinates have no record.
- `vision` includes ordinary view_distance, local sense_distance, displayed effects and accessible torch_count. The client adds fov from the visible coordinate list. `branch` and player.floor select the appropriate memory within the episode.
- `entities` includes cell, public label and kind for living visible occupants. Require local vision and a visible sprite. Exclude invisible and mind-vision-only mobs. Disguised chests get a container label. Historical sightings stay in client memory outside the current entity list.

The bridge accepts version 1 objects with ASCII identifiers, integer versions, signed integer coordinate pairs and nested action objects. One request at a time. Only an identical replay of the most recent valid request can use the cached reply. Older IDs are rejected. Unseeded play only. A lost connection or timeout invalidates the worker. A supported endgame flow, general prompts, full observation fields and the rest of the action table are future work.

## Source map and lifecycle

| Responsibility | Verified entry points and implications |
|---|---|
| Windows startup | Packaged `app\Shattered Pixel Dungeon.cfg` selects `DesktopLauncher.main` (desktop package, lines 50–192). It configures LWJGL3, preferences and FileUtils before creating ShatteredPixelDungeon with DesktopPlatformSupport. The supplied app includes desktop and core 4.0.3 JARs. |
| New game | `scenes/StartScene.java:357–358` picks a slot. `scenes/HeroSelectScene.java:155–161,415` selects class, clears the hero, initializes the seed and descends. `scenes/InterlevelScene.java:622–648` calls `Dungeon.init` for a fresh hero. `Dungeon.java:217–297` resets actors, creates the Hero and calls the selected class initializer. `resetLevel` at 406 is not an episode reset. |
| Generation and travel | `Dungeon.newLevel/switchLevel` (297,464), `levels/Level.java:219,569–597,865` and `levels/RegularLevel.java:106,221,382` select and generate a level, build geometry, spawn mobs and place items. Returning may load an existing level. `Dungeon.saveAll/deleteGame` (706,842) affect real files. |
| Decision boundary | `scenes/GameScene.java:851–938,1440,1612–1621,1707,1820–1825` coordinates the actor thread, windows, selectors and hero input. `actors/Actor.java:254–348` processes actors. `actors/hero/Hero.java:948–958,1932–2019` marks ready and routes cells to `HeroAction`. |
| Player and progression | `actors/Char.java` owns HP, HT, position and buffs. `actors/hero/Hero.java` owns level, belongings, class, subclass, armor ability and talents. `HeroClass.initHero/initRogue`, `Talent.initClassTalents/initSubclassTalents/initArmorTalents`, `Hero.talentPointsAvailable/upgradeTalent` and `ui/TalentButton.java:249` govern purchases. See the [mechanics spec](ROGUE_MECHANICS_SPEC.md). |
| Enemies and combat | `actors/mobs/Mob.java` owns behavior and internal perception. `Hero.checkVisibleMobs`, `Hero.canAttack`, `Char.attack/hit`, `Mob.defenseProc/surprisedBy`, `Hero.attackProc/onAttackComplete/shoot` resolve the attack. Never simulate attacks by running these methods during observation. |
| Inventory and abilities | `actors/hero/Belongings.java:102–158,239,418` handles slots, bags and accessibility. `items/Item.java:110–183` and `windows/WndUseItem.java:56` expose action dispatch. CloakOfShadows.execute, Preparation.doAction, ClassArmor.execute and ArmorAbility.use enter the relevant game paths. |
| Death | `Hero.die/reallyDie/resurrect` (2183,2253,2653) and `windows/WndResurrect.java` handle Ankhs. A blessed revival continues, and an outstanding resurrection choice is a prompt. `Dungeon.fail` (872) skips submission during that prompt. Final death requires confirmed irreversible game over. HP zero alone is insufficient. |
| Victory | `scenes/AmuletScene.java:78–83` and `levels/SewerLevel.java:146–167` reach `Dungeon.win` (880), which sets `Statistics.gameWon`. Acquiring the Amulet or killing a boss alone is insufficient. Latch the actual outcome before rankings or scene teardown. |

## Integration boundary

`Official Windows desktop game ↔ SPD-AI Java adapter ↔ UTF-8 JSON lines ↔ Python client`

[WindowsGame](../bridge/java/WindowsGame.java) subclasses the official ShatteredPixelDungeon application. It runs the release JARs with DesktopPlatformSupport and LWJGL3 under a separate JDK. The adapter starts from an idle scene, follows the class selection and descent sequence, and sends the release interlevel story listener its Continue key release. It uses a non-tutorial profile and disables game audio in the worker. The normal game schedules actors, generates the dungeon and runs Hero.rest(false). No upstream changes have been made. Do not edit the installed EXE, JARs, shared core or existing platform builds. Any unavoidable shared edit requires dependency inspection and a written record of necessity, affected components, other-platform impact and isolation or reversal before editing.

Launch one isolated child JVM per environment. Before startup, prove that preferences, badges, saves and rankings resolve only under a dedicated Windows test profile. Fail closed on path ambiguity. Never reset a personal slot. Verify a legitimately unlocked Rogue there. Prefer a fresh process between runs to clear static state. A new child accepts one reset. The Python supervisor owns process replacement and must end or explicitly truncate the prior episode first.

The child uses stdin/stdout with Python binary streams and explicit UTF-8 encoding. Stdout is reserved for single JSON objects ending in LF. Game diagnostics go to stderr, discarded by the client. One outstanding request, 1 MiB maximum per line, configurable response deadline (default 30 seconds). Reject malformed UTF-8, duplicate keys, non-finite numbers, unknown parameters and versions. Keep raw debugging data outside agent inputs.

The pipe reader validates framing and enqueues work. Only the game thread at a verified stable boundary can copy a snapshot or submit input. Never mutate actors from a reader thread or block a rendering callback waiting for Python. Require the correct scene, a parked actor thread, ready non-paralyzed hero, no pending transition or movement and no blocking window for ordinary play. In 4.0.3, Actor.process waits on its thread monitor while the hero still owns the turn, so `Actor.processing()` remains true. The launcher checks the thread state under that monitor. A supported modal or cell selector has its own boundary and takes priority. Check the actual prompt before relying on `hero.ready`. Unsupported windows halt with `unsupported_prompt`. No default clicks.

## Request and response contract

Each request has integer `v=1`, unique string `id`, string `op` and object `args`. Operations after reset include an opaque `episode` at top level. `perform_action` also requires the current integer `revision`. Identifiers and revisions are transport metadata, excluded from learning. Cache the last request and response so an identical retry with the same ID cannot execute again. A reused ID with a different payload fails. Never replay an uncertain write after reconnect.

```json
{"v":1,"id":"r1","op":"reset_game","args":{"config_version":1}}
{"v":1,"id":"r2","op":"get_observation","episode":"e1","args":{}}
{"v":1,"id":"r3","op":"perform_action","episode":"e1","revision":0,"args":{"action":{"id":"WAIT","params":{}}}}
{"v":1,"id":"r4","op":"get_game_status","episode":"e1","args":{}}
```

| Operation | Input and responsibility | Success result | Specific errors |
|---|---|---|---|
| `reset_game()` | Required config_version, optional seed_text string only via a permitted in-game custom seed flow. Check game code 932, fixed config, isolated unused slot and Rogue unlock. Release builds gate custom seeds on the VICTORY badge (HeroSelectScene.java:236–239,642). Start normal Rogue and await first decision. | Snapshot with fresh episode, revision 0 and actual starting state | `version_mismatch`, `build_mismatch`, `unsafe_profile`, `rogue_locked`, `seed_unavailable`, `already_started` |
| `get_observation()` | Empty args. Read the last committed snapshot without running game code, advancing time or consuming randomness. | Same snapshot at the same revision | `no_episode`, `busy` |
| `perform_action(action)` | Exactly one [advertised action](AGENT_ACTION_SPEC.md). Recheck revision, prompt and public preconditions. Submit once and wait for a new stable boundary. | New snapshot, revision advanced once even for a zero-time input. Include outcome `applied`, `interrupted`, `prompt`, `blocked` or `terminal` based on public feedback. | `stale_revision`, `invalid_action`, `busy`, `unsupported_prompt` |
| `get_game_status()` | Empty args. Read last committed phase and final outcome, including during transitions. | `phase` and `result` only, plus envelope metadata | `no_episode` for wrong or expired handle |

Success envelope has `v,id,ok=true,episode,revision,data`. A snapshot in data contains `phase,result,observation,candidates,mask` plus outcome for performed actions. Phases are `starting, ready, prompt, busy, terminal, fault`. Result is null until `won` or `lost`. A transport fault or timeout truncates the episode and never counts as a death. For example, a successful status reply and a rejected write look like this.

```json
{"v":1,"id":"r4","ok":true,"episode":"e1","revision":1,"data":{"phase":"ready","result":null}}
{"v":1,"id":"r5","ok":false,"episode":"e1","revision":1,"error":{"code":"stale_revision","consumed":false}}
```

Errors use `ok=false` and `error.code, error.consumed`. Episode, revision or id may be null when unavailable. Also support `bad_request`, `unsupported_version`, `duplicate_id` and `timeout`. Rejection before dispatch leaves revision and time unchanged. After dispatch, surface ordinary in-game failure as an observed transition. If dispatch status is uncertain use `consumed=null`, stop the worker and truncate. Do not expose raw exceptions or hidden reasons.

## Observation contract and source of each value

This is a proposed allowlist. Project only demonstrably player-visible information, including inspection panels. Unknown scalar values are null. Omit undiscovered entities entirely. Empty lists mean no public entries. Use opaque handles scoped to a decision, assigned in public display order. Represent cells as integer `[x,y]` with right/down positive, relative to a stable origin at first entry on that floor. Translate internally with `Level.width()`. This avoids revealing grid dimensions or absolute indices. Preserve legitimate memories across revisits to the same floor, and clear them on reset.

| Proposed fields | Source and disclosure rule |
|---|---|
| `player.hp,max_hp,shield,level,strength,xp,xp_next` | Hero HP, HT, shielding(), lvl, STR(), exp and maxExp() as presented by `windows/WndHero.java:162–197`. |
| `player.cell,floor,gold,energy,keys` | Hero.pos, Dungeon.depth (`ui/MenuPane.java:91`), Dungeon.gold and energy (`ui/InventoryPane.java:334–338`), displayed key records (`ui/KeyDisplay.java:76–79`). Do not substitute deepest floor for current depth. |
| `player.hunger,effects[]` | `actors/buffs/Hunger.java:178–206` yields normal, hungry or starving by indicator. Separate Well Fed where shown. No private hunger meter. `ui/BuffIndicator.java:193,347–386` and `windows/WndInfoBuff.java:45–50` give visible names, icons, displayed timers and descriptions for buffs and debuffs. Exclude invisible trackers. |
| `player.class,subclass,armor_ability,talents,points` | Current Hero values and displayed ranks and spendable points by tier (`ui/TalentsPane.java`). Locked choices remain null. Never substitute final targets for actual ranks. |
| `cells[].cell,visible,explored,mapped,terrain,objects` | `Dungeon.observe` (908–932), `levels/Level.java:1321–1532,1586–1613` and `scenes/GameScene.java:1726–1777`. Gate by actual UI visibility and visited/mapped knowledge. Include shown walls, obstructions, doors, stairs, traps, plants and interactive terrain. Separate currently visible, remembered and mapping-only information. |
| `entities[].handle,cell,label,health_bar,effects,cue` | `Hero.checkVisibleMobs` (1726), `Level.updateFieldOfView` and the actual rendered or inspectable sprite. `windows/WndInfoMob.java:51–65`, `ui/HealthBar.java:93–100` and `sprites/CharSprite.java:637–728` support displayed names, bar segments at displayed precision, visible buffs, sleep, alert or lost cues. No exact hidden HP, target, threat score, enemySeen, AI state or private FOV. Use public distance and cues for inferred threat in Python. |
| `inventory.items[].handle,label,category,count,slot,identified,known_level,known_curse,effects,status,verbs` | Belongings and accessible bags. `items/Item.java:435–452,499–540,572`, `windows/WndInfoItem.java:83–100` and WndUseItem. Show actual equipment and known effects on weapons, armor, rings, artifacts, food, scrolls, potions and spell items. Use displayed action labels and quantities. Unknown curse or level stays null. `items/rings/Ring.java:154–204`, `items/scrolls/Scroll.java:211–262` and `items/potions/Potion.java:349–395` gate identity by knowledge. Return only appearance for unknown types. |
| `rogue.cloak_charge,cloak_cap,cloak_ticks,invisible,invisibility_turns` | `items/artifacts/Artifact.java:197–218` status, `CloakOfShadows.cloakStealth` icon and description (275–300), Invisibility and FlavourBuff indicators. Use displayed countdown per source. No partial charge or fabricated single expiry for overlapping sources. |
| `rogue.barrier,preparation_stage,prepared_turns,blink_range,prepared_strike_available` | `actors/buffs/Barrier.java:90–96` and `Preparation.java:154–155,189–214,251–255`. Use shared Barrier and displayed Preparation details. Availability means the public selector can be invoked. Target candidates follow the action spec. |
| `rogue.smoke_charge,smoke_cost,decoy,escape_actions` | `items/armor/ClassArmor.java:183–184,303–306` and SmokeBomb.chargeUse. Show floored percent and UI cost. For a visible wooden decoy use the same cell and bar rules as other visible entities. Escape options are references to public move, cloak, item and Smoke Bomb candidates. No safety oracle. |
| `prompt,events` | Only active visible selector or window, displayed options and public messages from that decision. Use null for no prompt. Suppress debug logs, seeds and private causes. Audit each supported modal before exposing it. |

### Preventing leaks

1. Build a public projection first. For unknown cells use no record. Normalize secret doors to walls and secret traps to floor even in sight (`levels/Level.tileName` and `tiles/DungeonTileSheet.java:261,431,470`). Reveal traps only when actually displayed and `Trap.visible`. Never export raw terrain IDs, passability bitsets or hidden transition lists.
2. Cache displayed terrain and objects when learned. In fog return only that memory or explicitly presented map updates. Never refresh from unseen live state. `heroFOV` can include special senses. Confirm presentation, including Mind Vision, before revealing any entity or surroundings. No unseen enemies, even as stale entity handles.
3. `Heap.seen` is only a prerequisite. WndInfoItem:41–56 shows the top of an ordinary heap or the container presentation. Never expose unopened contents, stack internals or generated loot. Respect `actors/mobs/Mimic.java:112–130,148–150` disguises. A displayed chest gets chest actions. No internal class names, trueName, secret effects or identification by ordering.
4. Generate masks, errors, reward inputs and handles from the same public view. Never call pathfinding through hidden cells, roll combat, identify, inspect secret inventory or use enemy perception to rank actions. Preserve visible failures without revealing their private explanation.
5. Freeze the last lawful snapshot before terminal processing. `Hero.reallyDie` reveals secrets and identifies belongings, and `Dungeon.win` identifies them too. Send terminal outcome with null observation and empty candidates and mask. Never feed postmortem or victory revelations to Python.

## Acceptance tests for implementation

[Live tests](../tests/live_bridge.py) verify an actual Rogue reset, identical reads across render frames, WAIT advancing exactly one tick, ready status, replay protection, rejection of stale and foreign inputs, a second valid WAIT, clean shutdown, missing unlock, malformed requests, timeout and unchanged game and profile file hashes and modification times. The [live combat test](../tests/live_combat.py) runs unseeded games with a four-run limit, rejects forged and expired attack tuples without progress, checks real turn advancement, net HP loss during melee and XP, and requires a confirmed kill followed by actual exploration movement. See the [recorded Windows run](PHASE4_RUN.md). The [one-turn demo](../bridge/demo.py) stops after the first WAIT. The [exploration demo](../bridge/explore.py) replans from each returned snapshot. The live suite checks enabled one-cell moves, monotonic terrain memory, the stop decision and an unchanged subsequent read.

Pending checks include RNG invariance, canceled selectors, zero-time actions, real revival and endgame. Before exporting map or inventory data, compare states differing only by an unseen mob, hidden trap, secret door, container contents, unidentified type, disguised entity or offscreen change. Require identical public payloads, order, masks and pre-dispatch errors after normalizing request metadata.
