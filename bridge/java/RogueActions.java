package spdai;

import com.shatteredpixel.shatteredpixeldungeon.Dungeon;
import com.shatteredpixel.shatteredpixeldungeon.actors.buffs.*;
import com.shatteredpixel.shatteredpixeldungeon.actors.hero.*;
import com.shatteredpixel.shatteredpixeldungeon.actors.hero.abilities.rogue.SmokeBomb;
import com.shatteredpixel.shatteredpixeldungeon.items.*;
import com.shatteredpixel.shatteredpixeldungeon.items.armor.ClassArmor;
import com.shatteredpixel.shatteredpixeldungeon.items.artifacts.CloakOfShadows;
import com.shatteredpixel.shatteredpixeldungeon.items.potions.Potion;
import com.shatteredpixel.shatteredpixeldungeon.items.potions.exotic.PotionOfDivineInspiration;
import com.shatteredpixel.shatteredpixeldungeon.messages.Messages;
import com.shatteredpixel.shatteredpixeldungeon.scenes.AmuletScene;
import com.shatteredpixel.shatteredpixeldungeon.scenes.GameScene;
import com.shatteredpixel.shatteredpixeldungeon.ui.ActionIndicator;
import com.shatteredpixel.shatteredpixeldungeon.ui.TalentButton;
import com.shatteredpixel.shatteredpixeldungeon.ui.TalentsPane;
import com.shatteredpixel.shatteredpixeldungeon.windows.*;
import com.watabou.noosa.Game;
import java.util.*;
import org.json.JSONArray;
import org.json.JSONObject;
import static com.shatteredpixel.shatteredpixeldungeon.actors.hero.Talent.*;

/** Player-visible Rogue controls. Only the policy selects a tuple or a purchase order. */
final class RogueActions {
    private record Target(int tier, Talent talent, int cap) {}
    private static final Target[] TARGETS = {
            new Target(1, PROTECTIVE_SHADOWS, 2), new Target(1, SUCKER_PUNCH, 1), new Target(1, CACHED_RATIONS, 2),
            new Target(2, MYSTICAL_MEAL, 1), new Target(2, INSCRIBED_STEALTH, 2),
            new Target(2, WIDE_SEARCH, 1), new Target(2, SILENT_STEPS, 2),
            new Target(3, ENHANCED_LETHALITY, 3), new Target(3, ASSASSINS_REACH, 3), new Target(3, ENHANCED_RINGS, 2),
            new Target(4, HASTY_RETREAT, 4), new Target(4, BODY_REPLACEMENT, 2), new Target(4, HEROIC_ENERGY, 4)
    };

    private static boolean unlocked(Hero hero, int tier) {
        return hero.lvl + 1 >= tierLevelThresholds[tier] && (tier < 3 || hero.subClass == HeroSubClass.ASSASSIN)
                && (tier < 4 || hero.armorAbility instanceof SmokeBomb);
    }

    private static int cap(int tier, Talent talent) {
        for (Target target : TARGETS) {
            if (target.tier == tier && target.talent == talent) return Math.min(target.cap, talent.maxPoints());
        }
        return 0;
    }

    static boolean validBuild(Hero hero) {
        if (hero.heroClass != HeroClass.ROGUE || !hero.metamorphedTalents.isEmpty()
                || (hero.subClass != HeroSubClass.NONE && hero.subClass != HeroSubClass.ASSASSIN)
                || (hero.armorAbility != null && (!(hero.armorAbility instanceof SmokeBomb)
                || hero.subClass != HeroSubClass.ASSASSIN)) || hero.talents.size() != MAX_TALENT_TIERS) return false;
        for (int tier = 1; tier <= MAX_TALENT_TIERS; tier++) {
            if (hero.talentPointsAvailable(tier) < 0) return false;
            for (var entry : hero.talents.get(tier - 1).entrySet()) {
                int rank = entry.getValue();
                if (rank < 0 || rank > cap(tier, entry.getKey()) || (rank > 0 && !unlocked(hero, tier))) return false;
            }
        }
        for (Target target : TARGETS) {
            if (unlocked(hero, target.tier) && !hero.talents.get(target.tier - 1).containsKey(target.talent))
                return false;
        }
        return true;
    }

    private static CloakOfShadows cloak(Hero hero) {
        if (hero.belongings.artifact() instanceof CloakOfShadows cloak) return cloak;
        return hero.belongings.misc() instanceof CloakOfShadows cloak ? cloak : null;
    }

    private static Object displayedTurns(Preparation prep) {
        if (prep.attackLevel() == 4) return 9;
        String text = prep.desc();
        for (int i = 0; i < 9; i++) {
            if (text.contains(Messages.get(prep, "desc_invis_time", i))) return i;
        }
        return JSONObject.NULL;
    }

    static void observe(JSONObject obs, Hero hero) {
        JSONObject player = obs.getJSONObject("player");
        JSONObject talents = new JSONObject();
        JSONArray points = new JSONArray(), bonuses = new JSONArray();
        for (int tier = 1; tier <= MAX_TALENT_TIERS; tier++) {
            boolean shown = unlocked(hero, tier);
            points.put(shown ? hero.talentPointsAvailable(tier) : JSONObject.NULL);
            bonuses.put(shown ? hero.bonusTalentPoints(tier) : JSONObject.NULL);
            if (shown) hero.talents.get(tier - 1).forEach((talent, rank) -> talents.put(talent.name(), rank));
        }
        player.put("subclass", hero.subClass == HeroSubClass.ASSASSIN ? "Assassin" : JSONObject.NULL)
                .put("armor_ability", hero.armorAbility instanceof SmokeBomb ? "Smoke Bomb" : JSONObject.NULL)
                .put("talents", talents).put("points", points).put("bonus_points", bonuses);

        JSONObject rogue = obs.optJSONObject("rogue");
        if (rogue == null) obs.put("rogue", rogue = new JSONObject());
        var stealth = hero.buff(CloakOfShadows.cloakStealth.class);
        var invisibility = hero.buff(Invisibility.class);
        var barrier = hero.buff(Barrier.class);
        var prep = hero.buff(Preparation.class);
        var amulet = hero.belongings.getItem(Amulet.class);
        rogue.put("invisible", hero.invisible > 0).put("cloak_active", stealth != null)
                .put("magic_immune", hero.buff(MagicImmune.class) != null)
                .put("cloak_ticks", stealth == null ? JSONObject.NULL : Integer.parseInt(stealth.iconTextDisplay()))
                .put("invisibility_turns", invisibility == null ? JSONObject.NULL : Integer.parseInt(invisibility.iconTextDisplay()))
                .put("barrier", barrier == null ? 0 : barrier.shielding())
                .put("preparation_stage", prep == null ? JSONObject.NULL : prep.attackLevel())
                .put("prepared_turns", prep == null ? JSONObject.NULL : displayedTurns(prep))
                .put("blink_range", prep == null ? JSONObject.NULL : Preparation.AttackLevel.values()[prep.attackLevel()-1].blinkDistance())
                .put("prepared_strike_available", prep != null && ActionIndicator.action == prep)
                .put("amulet_end", amulet != null && amulet.actions(hero).contains("END"));

        var cloak = cloak(hero);
        if (cloak != null && cloak.status() != null) {
            String[] charge = cloak.status().split("/");
            if (charge.length == 2) rogue.put("cloak_charge", Integer.parseInt(charge[0]))
                    .put("cloak_cap", Integer.parseInt(charge[1])).put("cloak_level", cloak.visiblyUpgraded());
        }
        if (hero.armorAbility instanceof SmokeBomb smoke && hero.belongings.armor() instanceof ClassArmor armor) {
            rogue.put("smoke_charge", Integer.parseInt(armor.status().replace("%", "")))
                    .put("smoke_cost", Math.round(smoke.chargeUse(hero) * 100f) / 100d);
        }
    }

    private static void offer(JSONArray actions, JSONArray mask, String id, JSONObject params, boolean enabled) {
        actions.put(new JSONObject().put("id", id).put("params", params));
        mask.put(enabled);
    }

    static void append(JSONObject obs, JSONArray actions, JSONArray mask) {
        JSONObject rogue = obs.optJSONObject("rogue");
        if (rogue == null || !rogue.has("cloak_active")) return;
        JSONObject player = obs.getJSONObject("player");
        boolean toggle = rogue.has("cloak_charge") && !rogue.getBoolean("magic_immune");
        boolean active = rogue.getBoolean("cloak_active");
        offer(actions, mask, "CLOAK_ON", new JSONObject(), toggle && !active && rogue.getInt("cloak_charge") > 0);
        offer(actions, mask, "CLOAK_OFF", new JSONObject(), toggle && active);
        JSONObject ranks = player.getJSONObject("talents");
        JSONArray points = player.getJSONArray("points");
        for (Target target : TARGETS) {
            String token = target.talent.name();
            offer(actions, mask, "UPGRADE_TALENT", new JSONObject().put("tier", target.tier).put("talent", token),
                    points.optInt(target.tier - 1, 0) > 0 && ranks.has(token)
                    && ranks.getInt(token) < cap(target.tier, target.talent));
        }
        for (Object value : obs.getJSONObject("inventory").getJSONArray("items")) {
            JSONObject item = (JSONObject) value;
            if (!item.getBoolean("identified")) continue;
            String handle = item.getString("handle");
            JSONObject params = new JSONObject().put("item", handle);
            switch (item.getString("category")) {
                case "mask" -> offer(actions, mask, "WEAR_MASK", params, player.isNull("subclass"));
                case "crown" -> offer(actions, mask, "WEAR_CROWN", params, !player.isNull("armor")
                        && "Assassin".equals(player.optString("subclass")) && player.isNull("armor_ability"));
                case "torch" -> offer(actions, mask, "LIGHT_TORCH", params, item.getInt("count") > 0);
                case "amulet" -> offer(actions, mask, "END_AMULET", params, rogue.getBoolean("amulet_end"));
                case "potion" -> {
                    if (!"divine_inspiration".equals(item.optString("use"))) continue;
                    for (int tier = 1; tier <= MAX_TALENT_TIERS; tier++) {
                        offer(actions, mask, "BOOST_TALENT_TIER", new JSONObject().put("item", handle).put("tier", tier),
                                player.getJSONArray("bonus_points").optInt(tier - 1, -1) == 0);
                    }
                }
            }
        }
        if (rogue.getBoolean("prepared_strike_available") || rogue.has("smoke_charge"))
            targets(obs, actions, mask);
    }

    private record Cell(int x, int y) {
        static Cell at(JSONObject obj) {
            JSONArray xy = obj.getJSONArray("cell");
            return new Cell(xy.getInt(0), xy.getInt(1));
        }
        boolean adjacent(Cell other) {
            return Math.max(Math.abs(x - other.x), Math.abs(y - other.y)) == 1;
        }
    }

    private static void targets(JSONObject obs, JSONArray actions, JSONArray mask) {
        JSONObject player = obs.getJSONObject("player"), rogue = obs.getJSONObject("rogue");
        Cell here = Cell.at(player);
        boolean rooted = player.getBoolean("rooted");
        int blink = rogue.optInt("blink_range", 0);
        Map<Cell, JSONObject> visible = new LinkedHashMap<>();
        Set<Cell> passable = new HashSet<>(), avoid = new HashSet<>(), occupied = new HashSet<>();
        for (Object value : obs.getJSONArray("cells")) {
            JSONObject tile = (JSONObject) value;
            if (!tile.getBoolean("visible")) continue;
            Cell cell = Cell.at(tile);
            visible.put(cell, tile);
            switch (tile.getString("terrain")) {
                case "stairs_up", "stairs_down" -> passable.add(cell);
                case "chasm", "trap", "well" -> avoid.add(cell);
                default -> { if (tile.getBoolean("walkable")) passable.add(cell); }
            }
        }
        if (!visible.containsKey(here)) return;
        for (Object value : obs.getJSONArray("entities")) occupied.add(Cell.at((JSONObject) value));
        // Both selectors permit crossing actors and hazards. Only the landing needs a vacancy.
        Map<Cell, Integer> distance = new HashMap<>();
        var queue = new ArrayDeque<Cell>();
        distance.put(here, 0);
        queue.add(here);
        while (!queue.isEmpty()) {
            Cell from = queue.remove();
            int next = distance.get(from) + 1;
            if (next > Math.max(6, blink)) continue;
            for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
                Cell to = new Cell(from.x + x, from.y + y);
                if ((passable.contains(to) || avoid.contains(to)) && distance.putIfAbsent(to, next) == null)
                    queue.add(to);
            }
        }
        if (rogue.getBoolean("prepared_strike_available")) {
            for (Object value : obs.getJSONArray("entities")) {
                JSONObject entity = (JSONObject) value;
                Cell target = Cell.at(entity);
                if (!"enemy".equals(entity.optString("kind")) || !visible.containsKey(target)) continue;
                boolean reachable = here.adjacent(target) || (!rooted && passable.stream().anyMatch(cell ->
                        cell.adjacent(target) && !occupied.contains(cell) && distance.getOrDefault(cell, Integer.MAX_VALUE) <= blink));
                offer(actions, mask, "PREPARED_STRIKE", new JSONObject().put("cell", entity.getJSONArray("cell"))
                        .put("entity", entity.getString("handle")), !player.getBoolean("charmed") && reachable);
            }
        }
        if (rogue.has("smoke_charge")) {
            boolean enough = rogue.getInt("smoke_charge") >= Math.floor(rogue.getDouble("smoke_cost"));
            for (var entry : visible.entrySet()) {
                Cell cell = entry.getKey();
                if (distance.getOrDefault(cell, Integer.MAX_VALUE) > 6) continue;
                offer(actions, mask, "SMOKE_BOMB", new JSONObject().put("cell", entry.getValue().getJSONArray("cell")),
                        enough && (here.equals(cell) || (!rooted && !occupied.contains(cell))));
            }
        }
    }

    private static String tierLabel(int tier) {
        return Messages.titleCase(Messages.get(TalentsPane.class, "tier", tier));
    }

    private static void purchase(Hero hero, int tier, Talent talent) {
        if (cap(tier, talent) <= hero.pointsInTalent(talent) || !unlocked(hero, tier)
                || hero.talentPointsAvailable(tier) <= 0) throw new IllegalStateException();
        var talents = new ArrayList<>(hero.talents.get(tier - 1).keySet());
        var window = new WndHero();
        GameScene.show(window);
        window.select(1);
        for (var tab : Ui.children(Ui.top(WndHero.class), WndHero.TalentsTab.class)) {
            for (var pane : Ui.children(tab, TalentsPane.class)) {
                for (var row : Ui.children(pane.content(), TalentsPane.TalentTierPane.class)) {
                    if (!row.title.text().equals(tierLabel(tier))) continue;
                    var buttons = Ui.children(row, TalentButton.class);
                    if (!talents.contains(talent) || buttons.size() != talents.size()) throw new IllegalStateException();
                    pane.scrollTo(0, row.top());
                    Ui.click(buttons.get(talents.indexOf(talent)));
                    Ui.click(Ui.top(WndInfoTalent.class), Messages.titleCase(Messages.get(WndInfoTalent.class, "upgrade")));
                    Ui.top(WndHero.class).hide();
                    return;
                }
            }
        }
        throw new IllegalStateException();
    }

    /** Called only after the bridge matches the entire enabled tuple and revision. */
    static boolean dispatch(Hero hero, JSONObject action, int origin, int revision) {
        JSONObject params = action.getJSONObject("params");
        String id = action.getString("id");
        switch (id) {
            case "CLOAK_ON", "CLOAK_OFF" -> {
                var cloak = cloak(hero);
                if (cloak == null || !cloak.actions(hero).contains(CloakOfShadows.AC_STEALTH)
                        || (hero.buff(CloakOfShadows.cloakStealth.class) != null) != id.equals("CLOAK_OFF"))
                    throw new IllegalStateException();
                cloak.execute(hero, CloakOfShadows.AC_STEALTH);
            }
            case "UPGRADE_TALENT" -> purchase(hero, params.getInt("tier"), Talent.valueOf(params.getString("talent")));
            case "PREPARED_STRIKE", "SMOKE_BOMB" -> {
                JSONArray xy = params.getJSONArray("cell");
                int cell = origin + xy.getInt(0) + xy.getInt(1) * Dungeon.level.width();
                if (id.equals("PREPARED_STRIKE")) {
                    var prep = hero.buff(Preparation.class);
                    if (prep == null || ActionIndicator.action != prep) throw new IllegalStateException();
                    prep.doAction();
                    int blink = Preparation.AttackLevel.values()[prep.attackLevel()-1].blinkDistance();
                    Ui.target(Messages.get(Preparation.class, "prompt", blink), cell);
                } else {
                    if (!(hero.belongings.armor() instanceof ClassArmor armor)
                            || !(hero.armorAbility instanceof SmokeBomb smoke)) throw new IllegalStateException();
                    armor.execute(hero, "ABILITY");
                    // A floored percentage can straddle a fractional cost. A refusal leaves the default selector.
                    if (Ui.cellPrompt() != null) Ui.target(smoke.targetingPrompt(), cell);
                }
            }
            case "WEAR_MASK", "WEAR_CROWN", "LIGHT_TORCH", "END_AMULET", "BOOST_TALENT_TIER" -> {
                Item item = InventoryView.resolve(hero, params.getString("item"), revision);
                if (!item.isIdentified()) throw new IllegalStateException();
                if (id.equals("WEAR_MASK") && item instanceof TengusMask && hero.subClass == HeroSubClass.NONE) {
                    item.execute(hero, "WEAR");
                    Ui.click(Ui.top(WndChooseSubclass.class), HeroSubClass.ASSASSIN.shortDesc());
                    Ui.click(Ui.top(WndOptions.class), Messages.get(WndChooseSubclass.class, "yes"));
                } else if (id.equals("WEAR_CROWN") && item instanceof KingsCrown && hero.armorAbility == null
                        && hero.belongings.armor() != null && hero.subClass == HeroSubClass.ASSASSIN) {
                    item.execute(hero, "WEAR");
                    Ui.click(Ui.top(WndChooseAbility.class), new SmokeBomb().shortDesc());
                    Ui.click(Ui.top(WndOptions.class), Messages.get(WndChooseAbility.class, "yes"));
                } else if (id.equals("LIGHT_TORCH") && item instanceof Torch) {
                    item.execute(hero, Torch.AC_LIGHT);
                } else if (id.equals("END_AMULET") && item instanceof Amulet && item.actions(hero).contains("END")) {
                    item.execute(hero, "END");
                } else if (id.equals("BOOST_TALENT_TIER") && item instanceof PotionOfDivineInspiration) {
                    item.execute(hero, Potion.AC_DRINK);
                    Ui.click(Ui.top(WndOptions.class), tierLabel(params.getInt("tier")));
                } else throw new IllegalStateException();
            }
            default -> { return false; }
        }
        return true;
    }

    static void amuletChoice(JSONObject action) {
        if (!(Game.scene() instanceof AmuletScene scene) || !"AMULET_EXIT".equals(action.optString("id"))
                || action.getJSONObject("params").length() != 0) throw new IllegalStateException();
        Ui.click(scene, Messages.get(AmuletScene.class, "exit"));
    }
}
