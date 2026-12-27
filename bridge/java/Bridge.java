package spdai;

import com.shatteredpixel.shatteredpixeldungeon.*;
import com.shatteredpixel.shatteredpixeldungeon.actors.Actor;
import com.shatteredpixel.shatteredpixeldungeon.actors.Char;
import com.shatteredpixel.shatteredpixeldungeon.actors.mobs.Mob;
import com.shatteredpixel.shatteredpixeldungeon.messages.Messages;
import com.shatteredpixel.shatteredpixeldungeon.utils.GLog;
import com.watabou.utils.Signal;
import com.shatteredpixel.shatteredpixeldungeon.actors.buffs.Hunger;
import com.shatteredpixel.shatteredpixeldungeon.actors.buffs.Healing;
import com.shatteredpixel.shatteredpixeldungeon.actors.hero.*;
import com.shatteredpixel.shatteredpixeldungeon.items.artifacts.CloakOfShadows;
import com.shatteredpixel.shatteredpixeldungeon.items.Item;
import com.shatteredpixel.shatteredpixeldungeon.items.EquipableItem;
import com.shatteredpixel.shatteredpixeldungeon.items.scrolls.Scroll;
import com.shatteredpixel.shatteredpixeldungeon.windows.WndBag;
import com.shatteredpixel.shatteredpixeldungeon.windows.WndUpgrade;
import com.shatteredpixel.shatteredpixeldungeon.items.wands.Wand;
import com.shatteredpixel.shatteredpixeldungeon.ui.BuffIndicator;
import com.shatteredpixel.shatteredpixeldungeon.windows.WndResurrect;
import org.json.JSONArray;
import org.json.JSONObject;

import java.util.Set;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;

/** One request at a time. Only the render callbacks touch game objects. */
public final class Bridge extends WindowsGame {
    private record Request(JSONObject body, CompletableFuture<JSONObject> reply) {}
    private volatile Request pending;
    private volatile boolean closed;
    private String episode;
    private int revision;
    private int origin;
    private record FloorKey(int depth, int branch) {}
    private final java.util.Map<FloorKey, FloorView> floors = new java.util.HashMap<>();
    private int destination = -1;
    private JSONObject pickup;
    private Item changed;
    private String change;
    private JSONObject used;
    private Signal.Listener<String> defeatListener;
    private volatile boolean defeated;
    private boolean advancing;
    private final ShopActions shop = new ShopActions();
    private boolean lost;
    private boolean won;
    private float lastTick;
    private JSONObject snapshot;

    public static void main(String[] args) throws Exception {
        var output = System.out;
        System.setOut(System.err);
        Bridge game = new Bridge();
        Thread reader = new Thread(() -> {
            try {
                Protocol.serve(System.in, output, game::submit);
            } finally {
                synchronized (game) {
                    game.closed = true;
                    game.notifyAll();
                }
            }
        }, "SPD-AI pipe");
        reader.setDaemon(true);
        reader.start();
        game.launch();
        if (HEADLESS) System.exit(0);
    }

    private JSONObject submit(JSONObject body) {
        Request request = new Request(body, new CompletableFuture<>());
        synchronized (this) {
            pending = request;
            notifyAll();
        }
        return request.reply.join();
    }

    @Override synchronized void awaitInput() {
        while (pending == null && !closed) {
            try { wait(); }
            catch (InterruptedException e) { closed = true; }
        }
    }

    @Override boolean stopping() { return closed; }

    private void reply(String error, JSONObject data) {
        Request request = pending;
        JSONObject response = new JSONObject().put("v", 1).put("id", request.body.get("id"))
                .put("episode", episode == null ? JSONObject.NULL : episode)
                .put("revision", episode == null ? JSONObject.NULL : revision)
                .put("ok", error == null);
        if (error == null) response.put("data", data);
        else response.put("error", new JSONObject().put("code", error).put("consumed", advancing));
        if (defeatListener != null) {
            GLog.update.remove(defeatListener);
            defeatListener = null;
            if (error == null && !lost) data.put("defeated", defeated);
        }
        pending = null;
        advancing = false;
        request.reply.complete(response);
    }

    private void reject(String code) { reply(code, null); }

    @Override void idleFrame() {
        if (won && pending != null) { dispatch(Dungeon.hero); return; }
        if (pending != null && scene instanceof com.shatteredpixel.shatteredpixeldungeon.scenes.AmuletScene) {
            if (!advancing) { dispatch(Dungeon.hero); return; }
            if (Dungeon.depth != 26 || Dungeon.hero.belongings.getItem(com.shatteredpixel.shatteredpixeldungeon.items.Amulet.class) == null) {
                reject("unsupported_prompt");
                return;
            }
            JSONObject last = new JSONObject(snapshot.getJSONObject("observation").toString());
            last.put("revision", ++revision).put("prompt", "amulet").put("entities", new JSONArray());
            snapshot = status().put("observation", last)
                    .put("candidates", new JSONArray().put(new JSONObject().put("id", "AMULET_EXIT")
                            .put("params", new JSONObject()))).put("mask", new JSONArray().put(true));
            reply(null, snapshot);
            return;
        }
        if (pending == null || advancing) return;
        JSONObject body = pending.body;
        if (!"reset_game".equals(body.getString("op"))) { reject("no_episode"); return; }
        JSONObject args = body.getJSONObject("args");
        String seed = "";
        if (args.has("seed_text")) {
            if (!(args.opt("seed_text") instanceof String s) || !s.matches("[A-Z]{3}-[A-Z]{3}-[A-Z]{3}")) {
                reject("bad_request");
                return;
            }
            seed = s;
        }
        if (args.length() != (seed.isEmpty() ? 1 : 2) || !Integer.valueOf(1).equals(args.opt("config_version"))) {
            reject("build_mismatch");
            return;
        }
        if (!HeroClass.ROGUE.isUnlocked()) { reject("rogue_locked"); return; }
        if (GamesInProgress.gameExists(1)) { reject("unsafe_profile"); return; }
        episode = UUID.randomUUID().toString();
        advancing = true;
        startRogue(seed);
    }

    @Override void readyFrame(Hero hero) {
        if (pending == null) return;
        if (advancing && shop.waitForDialog()) return;
        if (!RogueActions.validBuild(hero)) {
            reject("build_mismatch");
            return;
        }
        // fixTime transfers whole ticks from the actor clock to Statistics.duration.
        float tick = Statistics.duration + Actor.now();
        if (advancing) {
            if (snapshot != null) revision++;
            lastTick = tick;
            JSONObject previous = snapshot;
            snapshot = observe(hero, tick);
            String outcome = destination < 0 || hero.pos == destination ? "applied" : "blocked";
            destination = -1;
            JSONObject result = new JSONObject(snapshot.toString());
            if (shop.purchaseFailed(previous, result)) outcome = "blocked";
            if (used != null) {
                int spent = InventoryView.total(previous.getJSONObject("observation").getJSONObject("inventory"), used)
                        - InventoryView.total(snapshot.getJSONObject("observation").getJSONObject("inventory"), used);
                if (spent <= 0) outcome = "blocked";
                result.put("consumption", new JSONObject().put("label", used.getString("label")).put("spent", spent));
                used = null;
            }
            if (changed != null) {
                boolean success = switch (change) {
                    case "EQUIP" -> changed.isEquipped(hero);
                    case "UNEQUIP" -> !changed.isEquipped(hero) && hero.belongings.backpack.contains(changed);
                    case "IDENTIFY" -> changed.isIdentified();
                    default -> false;
                };
                if (!success) outcome = "blocked";
                changed = null;
            }
            if (pickup != null) {
                int delta = InventoryView.total(snapshot.getJSONObject("observation").getJSONObject("inventory"), pickup)
                        - InventoryView.total(previous.getJSONObject("observation").getJSONObject("inventory"), pickup);
                boolean collected = outcome.equals("applied") && delta == pickup.getInt("count");
                result.put("pickup", new JSONObject().put("label", pickup.getString("label"))
                        .put("delta", delta).put("verified", collected));
                if (!collected) {
                    boolean interrupted = delta == 0 && outcome.equals("applied") && tick > previous
                            .getJSONObject("observation").getDouble("elapsed_ticks");
                    outcome = "blocked";
                    for (Object value : snapshot.getJSONObject("observation").getJSONArray("entities")) {
                        if (interrupted && ((JSONObject) value).getString("kind").equals("enemy"))
                            outcome = "interrupted";
                    }
                }
                pickup = null;
            }
            reply(null, revision == 0 ? snapshot : result.put("outcome", outcome));
        } else if (tick != lastTick) {
            reject("unexpected_progress");
        } else {
            dispatch(hero);
        }
    }

    @Override void blockedFrame(Hero hero) {
        if (pending == null) return;
        try {
            if (advancing && hero.isAlive() && shop.confirm(hero)) return;
        } catch (IllegalStateException unsupported) {
            reject("unsupported_prompt");
            return;
        }
        if (hero.isAlive() || WndResurrect.instance != null) {
            reject("unsupported_prompt");
            return;
        }
        if (GamesInProgress.gameExists(1)) return; // Wait for Hero.reallyDie() to finish.
        if (!lost) {
            lost = true;
            revision++;
            snapshot = status().put("observation", JSONObject.NULL)
                    .put("candidates", new JSONArray()).put("mask", new JSONArray());
        }
        if (advancing) reply(null, new JSONObject(snapshot.toString()).put("outcome", "terminal"));
        else dispatch(hero);
    }

    private JSONObject status() {
        return new JSONObject().put("phase", lost || won ? "terminal" : "ready")
                .put("result", won ? "won" : lost ? "lost" : JSONObject.NULL);
    }

    private void dispatch(Hero hero) {
        JSONObject body = pending.body;
        String op = body.getString("op");
        JSONObject args = body.getJSONObject("args");
        if (op.equals("reset_game")) { reject("already_started"); return; }
        if (!episode.equals(body.opt("episode"))) { reject("no_episode"); return; }
        if (!op.equals("perform_action")) {
            if (args.length() != 0) reject("bad_request");
            else reply(null, op.equals("get_game_status") ? status() : snapshot);
            return;
        }
        if (!Integer.valueOf(revision).equals(body.opt("revision"))) { reject("stale_revision"); return; }
        JSONObject action = args.optJSONObject("action");
        if (lost || args.length() != 1 || action == null || !StepActions.enabled(snapshot, action)) {
            reject("invalid_action");
            return;
        }
        if (action.getString("id").equals("ATTACK")) {
            attack(hero, action.getJSONObject("params").getJSONArray("cell"));
            return;
        }
        advancing = true;
        String id = action.getString("id");
        if (id.equals("SEARCH")) {
            hero.search(true);
            return;
        }
        if (Set.of("OPEN_CHEST", "UNLOCK", "DESCEND", "ASCEND").contains(id)) {
            JSONArray cell = action.getJSONObject("params").getJSONArray("cell");
            int target = origin + cell.getInt(0) + cell.getInt(1) * Dungeon.level.width();
            if (hero.handle(target) && switch (id) {
                case "UNLOCK" -> hero.curAction instanceof HeroAction.Unlock;
                case "OPEN_CHEST" -> hero.curAction instanceof HeroAction.OpenChest
                        || hero.curAction instanceof HeroAction.Interact || hero.curAction instanceof HeroAction.Attack;
                default -> hero.curAction instanceof HeroAction.LvlTransition;
            }) hero.next();
            else hero.interrupt();
            return;
        }
        try {
            if (id.equals("AMULET_EXIT")) {
                RogueActions.amuletChoice(action);
                if (!Statistics.gameWon) { reject("unsupported_prompt"); return; }
                won = true;
                revision++;
                snapshot = status().put("observation", JSONObject.NULL).put("candidates", new JSONArray())
                        .put("mask", new JSONArray());
                reply(null, new JSONObject(snapshot.toString()).put("outcome", "terminal"));
                return;
            }
            if (shop.dispatch(hero, action, origin, snapshot.getJSONObject("observation"))) return;
            if (id.equals("PREPARED_STRIKE")) watchTargetDefeat(action.getJSONObject("params"));
            if (RogueActions.dispatch(hero, action, origin, revision)) return;
        } catch (IllegalStateException unsupported) {
            reject("unsupported_prompt");
            return;
        }
        if (action.getJSONObject("params").has("item")) {
            try {
                if (id.equals("THROW") || id.equals("ZAP")) watchTargetDefeat(action.getJSONObject("params"));
                inventoryAction(hero, action);
            } catch (IllegalStateException unsupported) {
                reject("unsupported_prompt");
            }
            return;
        }
        if (action.getString("id").equals("WAIT")) {
            hero.rest(false);
            return;
        }
        JSONArray xy = action.getJSONObject("params").getJSONArray("cell");
        destination = origin + xy.getInt(0) + xy.getInt(1) * Dungeon.level.width();
        if (action.getString("id").equals("PICK_UP")) {
            for (Object value : snapshot.getJSONObject("observation").getJSONArray("cells")) {
                JSONObject tile = (JSONObject) value;
                if (tile.getJSONArray("cell").similar(xy)) pickup = tile.getJSONObject("loot");
            }
            if (hero.handle(destination) && hero.curAction instanceof HeroAction.PickUp) hero.next();
            else hero.interrupt();
            return;
        }
        // Match directional input. Never submit a pickup, attack or transition as a step.
        if (hero.handle(destination) && hero.curAction instanceof HeroAction.Move) {
            hero.next();
        } else {
            hero.interrupt();
        }
    }

    private void inventoryAction(Hero hero, JSONObject action) {
        JSONObject params = action.getJSONObject("params");
        Item item = InventoryView.resolve(hero, params.getString("item"), revision);
        change = action.getString("id");
        if (change.equals("THROW") || change.equals("ZAP")) {
            JSONArray target = params.getJSONArray("cell");
            boolean zap = change.equals("ZAP");
            item.execute(hero, zap ? Wand.AC_ZAP : Item.AC_THROW);
            Ui.target(Messages.get(zap ? Wand.class : Item.class, "prompt"),
                    origin + target.getInt(0) + target.getInt(1) * Dungeon.level.width());
            return;
        }
        if (change.equals("USE_ITEM")) {
            used = InventoryView.describe(item);
            item.execute(hero, params.getString("verb"));
            return;
        }
        changed = item;
        switch (change) {
            case "EQUIP" -> item.execute(hero, EquipableItem.AC_EQUIP);
            case "UNEQUIP" -> item.execute(hero, EquipableItem.AC_UNEQUIP);
            case "IDENTIFY", "UPGRADE" -> {
                changed = InventoryView.resolve(hero, params.getString("target"), revision);
                item.execute(hero, Scroll.AC_READ);
                if (!(WndBag.INSTANCE instanceof WndBag bag) || bag.getSelector() == null
                        || !bag.getSelector().itemSelectable(changed)) {
                    reject("unsupported_prompt");
                    return;
                }
                var selector = bag.getSelector();
                bag.hide();
                selector.onSelect(changed);
                if (change.equals("UPGRADE")) {
                    Ui.click(Ui.top(WndUpgrade.class), Messages.get(WndUpgrade.class, "upgrade"));
                    changed = null;
                }
            }
            default -> throw new IllegalStateException();
        }
    }

    private void watchDefeat(String mobName) {
        String expected = Messages.capitalize(Messages.get(Char.class, "defeat", mobName));
        defeated = false;
        defeatListener = message -> {
            if (expected.equals(message)) defeated = true;
            return false;
        };
        GLog.update.add(defeatListener);
    }

    private void watchTargetDefeat(JSONObject params) {
        String handle = params.optString("entity");
        if (handle.isEmpty() || snapshot == null) return;
        for (Object value : snapshot.getJSONObject("observation").getJSONArray("entities")) {
            JSONObject entity = (JSONObject) value;
            if (handle.equals(entity.optString("handle"))) {
                watchDefeat(entity.getString("label"));
                return;
            }
        }
    }

    private void attack(Hero hero, JSONArray xy) {
        int cell = origin + xy.getInt(0) + xy.getInt(1) * Dungeon.level.width();
        // Only reached after matching the entire public candidate, including its handle.
        if (!Dungeon.level.adjacent(hero.pos, cell) || !Dungeon.level.heroFOV[cell]
                || !(Actor.findChar(cell) instanceof Mob mob) || mob.alignment != Char.Alignment.ENEMY
                || mob.invisible != 0 || !mob.isAlive() || hero.isCharmedBy(mob)) {
            reject("invalid_action");
            return;
        }
        if (!hero.handle(cell) || !(hero.curAction instanceof HeroAction.Attack routed)
                || routed.target != mob) {
            hero.interrupt();
            reject("invalid_action");
            return;
        }
        // Char.attack publishes this exact message only for a visible hero defeat of an enemy.
        // Never forward the general log or infer death from a disappearing sprite.
        watchDefeat(mob.name());
        advancing = true;
        hero.next();
    }

    private JSONObject observe(Hero hero, float tick) {
        FloorKey key = new FloorKey(Dungeon.depth, Dungeon.branch);
        FloorView floor = floors.computeIfAbsent(key, ignored -> new FloorView(hero.pos));
        origin = floor.origin;
        int width = Dungeon.level.width();
        JSONArray cell = FloorView.cell(hero.pos, origin, width);
        Hunger hunger = hero.buff(Hunger.class);
        String state = hunger == null || hunger.icon() == BuffIndicator.NONE ? "normal"
                : hunger.isStarving() ? "starving" : "hungry";
        JSONObject player = new JSONObject().put("class", "Rogue").put("subclass", JSONObject.NULL)
                .put("armor_ability", JSONObject.NULL).put("cell", cell).put("floor", Dungeon.depth)
                .put("hp", hero.HP).put("max_hp", hero.HT).put("level", hero.lvl)
                .put("shield", hero.shielding()).put("hunger", state).put("rooted", hero.rooted);
        CombatView.player(player, hero);
        player.put("healing", hero.buff(Healing.class) != null);
        JSONObject rogue = new JSONObject().put("invisible", hero.invisible > 0);
        if (hero.belongings.artifact() instanceof CloakOfShadows cloak && cloak.status() != null) {
            String[] charge = cloak.status().split("/");
            if (charge.length == 2) rogue.put("cloak_charge", Integer.parseInt(charge[0]))
                    .put("cloak_cap", Integer.parseInt(charge[1]));
        }
        JSONObject observation = new JSONObject().put("player", player).put("rogue", rogue)
                .put("elapsed_ticks", tick).put("branch", Dungeon.branch).put("revision", revision);
        observation.put("inventory", InventoryView.read(hero, revision));
        RogueActions.observe(observation, hero);
        Vision vision = Vision.read(hero);
        observation.put("vision", vision.json());
        floor.append(observation, Dungeon.level, vision.local(Dungeon.level, hero.pos), hero.mindVisionEnemies);
        return StepActions.append(status().put("observation", observation));
    }
}
