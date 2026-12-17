# Windows exploration baseline and training design

**Objective.** Learn to finish official Shattered Pixel Dungeon 4.0.3 using the [fixed Rogue → Assassin → Smoke Bomb build](../config/rogue_build.json). A game-confirmed win measures success. Track ascent separately. The Windows bridge supports a scripted exploration baseline. The learning environment, neural policy and training remain planned.

## Phase 5 decision boundary

1. **Game knowledge** comes from the official Windows engine. InventoryView exposes inspected facts and uncertainty. StepActions and ItemActions produce the bridge's conservative supported subset from that public information. They do not calculate a strategy score.
2. **Strategic knowledge** lives in [strategy.py](../bridge/strategy.py), [survival.py](../bridge/survival.py), CombatController and Explorer. They propose current enabled actions with reasons, using remembered sightings only to plan. See [resource and equipment decisions](SURVIVAL.md) for assumptions.
3. **Selection** receives a public observation and tuple of proposed options. The current selector takes the highest priority, with deterministic proposal order for ties. A replacement can rank the same options. The controller checks membership and mask before dispatch. A future masked PPO implementation will need a stable encoding and wider proposal coverage. Currently combat proposes a single tactical action and most loot routing proposes one next step. This limits what a learner could discover. No learning, optimization or model weights are present.

## Running baseline

Phase 3.5 separates [spatial memory, strategic search and tactical control](VISION_AND_MEMORY.md). The active controller reads a variable-sized current view. It can plan across remembered rooms without exposing distant cells as actionable. The full memory is independent of any future neural input crop.

[Explorer](../bridge/explore.py) consumes the same public snapshot and action mask a learned policy will receive. The goal is an unvisited ordinary door or a traversable cell next to at least one unknown neighbor. Breadth-first search finds a shortest route in eight directions with cardinal directions first on ties. The search can backtrack through known cells, remembers objects last seen in fog and avoids occupied cells and known hazards. Only an enabled adjacent move can start a route. Python sends that single input and replans from the reply.

Stop before another action on detecting a visible enemy. Other stops include terminal state, a blocked step, lack of enabled steps, no reachable frontier or an 80-step default budget. Unsupported prompts still terminate the worker with an error. Frontier exhaustion does not establish a fully explored floor. Loot, stairs and secret searches can gate further progress. Track cells learned, actual moves and the reason for stopping. Floor generation is unseeded, so a single run demonstrates behavior without estimating a win rate.

## Optional deterministic combat

[CombatController](../bridge/combat.py) is an alternative decision policy above the same GameClient. With no visible hostile it delegates to Explorer. With a current rat or snake it considers only visible positions and the latest advertised mask. Enemy reports in memory cannot authorize attacks. Unsupported hostiles, blocked steps, prompts and terminal states stop further inputs. Only an official defeat message confirms a kill. A clear field permits exploration even if a previously visible enemy moved away.

- Tactics is an immutable configuration passed into CombatController. The default retreat threshold is (HP + shield) / max HP at or below 35%. Use 60% if more than one enemy is visible or ordinary sight is at most 3. These values are adjustable policy choices.
- Compare escape steps by greatest minimum distance to visible enemies, fewest adjacent enemies, fewest known neighboring traps or chasms, then preference for previously visited ground. Require an improvement in separation or immediate exposure to retreat. If trapped with a legal attack, fight. Stop if there is no safe alternative.
- Among adjacent legal targets, prefer a lower remaining health band. Favor a rat on ties because sewer snakes are difficult to hit directly (actors/mobs/Snake.java). Do not estimate hidden damage or read intent.
- At distance two, allow one WAIT per encounter to let the opponent close. Otherwise reuse the strategic breadth-first search toward a cell beside the current target. Reject initial steps between two opponents. Consider repositioning when the approach fails. Only the first action is submitted.
- Default caps are four retreat moves and 30 decisions per continuous sighting. Losing sight resets these counters. The run budget defaults to 80 actions. No learned weights or training dependencies are used.

[The live trace](PHASE4_RUN.md) records the first full combat demonstration. A separate 50-action game showed the cost of direct snake attacks. HP dropped from 19 to 11 between ticks 40 and 45. The Rogue retreated at tick 46, defeated a snake at tick 47 (XP 2 to 4) and resumed exploration at tick 48. This is basic support. Door ambushes and deliberate surprise attacks remain future work.

## Ownership and data flow

```text
Windows desktop game
  ↕  player input and UI-equivalent state on game thread
Java adapter  ↔  UTF-8 JSON lines  ↔  Python client
                                        ↓
                       Gymnasium environment + NumPy encoder
                         ├─ map and visible entities → CNN
                         ├─ stats and inventory      → MLP
                         └─ Rogue effects and costs  → MLP
                                        ↓
                                 feature fusion
                              ┌─────────┴──────────┐
                     actor logits              critic V(s)
                              ↓
                   Boolean mask → valid action sample
                              ↓
                   tuple lookup → client → adapter
```

- Java owns all rules, timing, saves, visibility, input dispatch and result detection. The [adapter contract](GAME_ADAPTER_SPEC.md) defines episode and revision handling.
- Python owns the client, public memory, deterministic progression controller, observation encoding, Gymnasium environment, training and evaluation. NumPy prepares fixed-shape arrays. PyTorch implements the feature extractor and heads. Stable-Baselines3 provides the PPO framework. Use sb3-contrib MaskablePPO for constrained decisions and TensorBoard for metrics.
- Only the policy chooses tactics such as exploration, attack timing, retreat, waiting and item use. Deterministic code enforces the build, deals with transport and validates [action tuples](AGENT_ACTION_SPEC.md). No generic language model, alternative character policy, external bot or imported training stack.

## Environment contract

Plan one isolated Windows process pair per worker. Begin with one game and a scripted client. Add workers only after save isolation, independent RNG, resource usage, shutdown and reset tests pass. Use guarded Python entry points for Windows process spawning. Use a Windows Python 3.14 virtual environment for the bridge and ML. Verify and pin compatible dependencies, including CPU or GPU build, before training. Configuration and bridge tests alone cannot establish ML compatibility.

Follow the [Gymnasium Env API](https://gymnasium.farama.org/api/env/).

| Operation | Proposed behavior |
|---|---|
| `reset(seed=None, options=None)` | Initialize the environment RNG, create a fresh worker, verify game and config versions, reset, then return encoded observation and public info. A Python RNG seed does not seed SPD. Request game seed text separately only if officially enabled. Never silently swap a rejected seed. |
| `action_masks()` | Return a Boolean vector for the current revision. True means a legal public attempt. Repeated reads must be identical. |
| `step(index)` | Check range and mask, translate index to a complete candidate, submit once, process the response and return observation, reward, terminated, truncated and info. Reject masked indices locally with no dispatch. Handle deliberate invalid-input tests in an isolated harness. |
| `close()` | Close pipes and stop only the worker owned by this environment. Ensure no pending run writes to personal saves. |

**Boundaries.** One learning step starts at a policy decision and ends at the next one, including meaningful prompts. Required build choices may be resolved by a bounded deterministic sequence of separately acknowledged adapter requests. Record each revision, public outcome and intermediate cost. Stop at any unrelated prompt. The exact per-tier purchase order has not been chosen. Freeze one deterministic schedule before experiments, check all ranks against the config after each input and leave excess points unspent. Do not let the policy try alternatives.

Only a confirmed win or final loss sets `terminated`. For terminal wire observations of null, return a fixed-shape empty observation with an end flag. Do not request another action. A decision budget sets `truncated` with the last valid state for bootstrapping. Mark crashes, unexpected build changes, unsupported prompts, uncertain writes and protocol faults as interrupted trials. Discard unreliable transitions from training and report these failures separately. Never convert a fault to a death or invent a successor state. A pending Ankh decision continues the episode.

## Representation and policy

| Branch | Candidate inputs from the public snapshot | Representation |
|---|---|---|
| Dungeon CNN | Hero-relative cells, sight, exploration, mapping, remembered surfaces, doors, stairs, shown traps, items, visible enemies, NPCs and decoy | Separate spatial planes for knowledge and terrain. Unknown differs from wall and empty floor. Encode displayed health bands and cues only where visible. |
| Player and inventory MLP | HP fraction, shielding, level, experience, strength, floor, hunger category, status indicators, gold, keys, accessible slots and quantities | Normalize known values. Use explicit presence and knowledge bits. Encode unidentified appearances consistently without looking up their identities. |
| Rogue MLP | Actual ranks, spendable points, cloak charge and countdown, visible invisibility sources, Barrier, Preparation stage and turns, blink range, Smoke Bomb charge and cost, decoy and prompt context | Separate locked, unavailable, unknown and zero states. Use UI precision. No exact hidden enemy health or passive fractional charge. |

Propose a Gymnasium Dict observation and custom PyTorch [SB3 feature extractor](https://stable-baselines3.readthedocs.io/en/master/guide/custom_policy.html). Concatenate branches before separate actor and scalar critic heads. Include public candidate descriptors such as action type, relative destination, item slot, target or option in aligned fixed slots so logits have interpretable targets. Do not encode arbitrary handle strings. Determine map extent, vocabulary, normalization bounds and maximum slot counts from permitted Windows fixtures before freezing an encoder version.

Use one `Discrete(N)` distribution over complete candidates. Assign stable index ranges per action family and deterministic public ordering within each range. Pad unused entries false. Reveal meaningful candidate metadata to both heads. Apply the mask to actor logits **before** sampling or greedy selection, and use the stored rollout mask for PPO log probabilities and entropy. Do not mask the value output. Avoid independent verb and target masks that admit invalid pairings. Fail explicitly if any supported decision exceeds capacity. Never drop legal actions silently or sample an all-false mask.

Follow the [MaskablePPO guide](https://sb3-contrib.readthedocs.io/en/master/modules/ppo_mask.html) for MultiInputPolicy, environment-provided masks and mask-aware prediction and evaluation. Use MaskableEvalCallback and the maskable evaluate_policy helper. Generic environment checks can sample masked actions. Use a separate contract harness for invalid inputs and a mask-aware rollout test for gameplay.

## Learning and evaluation plan

1. **Prove the bridge.** Run reset, repeated reads, wait and status. Verify no hidden-state dependence, duplicate dispatch, unintended profile writes or cross-episode memory. Record a sanitized trace.
2. **Establish baselines.** Run deterministic scripted smoke cases and a legal random policy with identical progression rules. Cover prompt cancellation, full inventory, visible and hidden hazards, starvation, missed attacks, cloak exhaustion, subclass and crown selection, resurrection and victory.
3. **Freeze experiments.** Version the source, protocol, build hash, acquisition order, encoder, action registry, dependencies, seed policy, settings, step budget and evaluation split. Keep seed manifests outside the observation, reward and agent-facing info. Verify replay empirically. Do not assume a seed determines every runtime event.
4. **Train only after acceptance.** Start with a proposed terminal reward of +1 for victory, −1 for irreversible loss and 0 otherwise. Test any later shaping against this baseline using only observable progress. Check for repeated-floor, waiting, free-toggle and prompt loops. No rewards from hidden exploration totals, private inventory values, unseen kills or postmortem discoveries.
5. **Evaluate on separate runs.** Hold out game seeds if the profile supports them. Otherwise use independent random runs and state the replay limitation. Report wins per attempted run and per completed run with counts and uncertainty, ascents, maximum depth reached, survival decisions, fixed-build compliance, invalid inputs, truncations by cause and throughput. Use the same budget and policies for each comparison. Distinguish a legal partial build at death from a prohibited allocation.
6. **Audit traces.** TensorBoard should show return, win rate, depth, action distribution, mask density, blocked attempts, entropy, value loss, approximate KL, training speed and bridge failures. Store only sanitized decision records with chosen tuple, mask, outcome and version metadata. Keep run-control metadata separate. Replay a sample against the actual Windows UI before trusting scores.

All numerical training hyperparameters, hardware choice, reward refinements, episode limits and sample sizes remain experimental decisions. The initial specification authorizes no model implementation or training.
