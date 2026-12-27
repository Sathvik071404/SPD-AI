package spdai;

import com.shatteredpixel.shatteredpixeldungeon.Dungeon;
import com.shatteredpixel.shatteredpixeldungeon.actors.hero.Hero;
import com.shatteredpixel.shatteredpixeldungeon.items.*;
import com.shatteredpixel.shatteredpixeldungeon.items.armor.Armor;
import com.shatteredpixel.shatteredpixeldungeon.items.artifacts.Artifact;
import com.shatteredpixel.shatteredpixeldungeon.items.food.ChargrilledMeat;
import com.shatteredpixel.shatteredpixeldungeon.items.food.Food;
import com.shatteredpixel.shatteredpixeldungeon.items.food.FrozenCarpaccio;
import com.shatteredpixel.shatteredpixeldungeon.items.food.MeatPie;
import com.shatteredpixel.shatteredpixeldungeon.items.food.Pasty;
import com.shatteredpixel.shatteredpixeldungeon.items.food.PhantomMeat;
import com.shatteredpixel.shatteredpixeldungeon.items.food.SmallRation;
import com.shatteredpixel.shatteredpixeldungeon.items.food.StewedMeat;
import com.shatteredpixel.shatteredpixeldungeon.items.food.SupplyRation;
import com.shatteredpixel.shatteredpixeldungeon.items.keys.Key;
import com.shatteredpixel.shatteredpixeldungeon.items.potions.Potion;
import com.shatteredpixel.shatteredpixeldungeon.items.potions.PotionOfHaste;
import com.shatteredpixel.shatteredpixeldungeon.items.potions.PotionOfHealing;
import com.shatteredpixel.shatteredpixeldungeon.items.potions.PotionOfInvisibility;
import com.shatteredpixel.shatteredpixeldungeon.items.potions.PotionOfPurity;
import com.shatteredpixel.shatteredpixeldungeon.items.potions.PotionOfStrength;
import com.shatteredpixel.shatteredpixeldungeon.items.rings.Ring;
import com.shatteredpixel.shatteredpixeldungeon.items.scrolls.Scroll;
import com.shatteredpixel.shatteredpixeldungeon.items.scrolls.ScrollOfIdentify;
import com.shatteredpixel.shatteredpixeldungeon.items.scrolls.ScrollOfMagicMapping;
import com.shatteredpixel.shatteredpixeldungeon.items.scrolls.ScrollOfUpgrade;
import com.shatteredpixel.shatteredpixeldungeon.items.spells.Spell;
import com.shatteredpixel.shatteredpixeldungeon.items.stones.Runestone;
import com.shatteredpixel.shatteredpixeldungeon.items.wands.Wand;
import com.shatteredpixel.shatteredpixeldungeon.items.weapon.melee.MeleeWeapon;
import com.shatteredpixel.shatteredpixeldungeon.items.weapon.missiles.MissileWeapon;
import com.shatteredpixel.shatteredpixeldungeon.journal.Notes;
import com.shatteredpixel.shatteredpixeldungeon.plants.Plant;
import org.json.JSONArray;
import org.json.JSONObject;

/** Public item descriptions. Never serialize implementation names or hidden identities. */
final class InventoryView {
    private static String category(Item item) {
        if (item instanceof Gold) return "gold";
        if (item instanceof TengusMask) return "mask";
        if (item instanceof KingsCrown) return "crown";
        if (item instanceof Amulet) return "amulet";
        if (item instanceof Dewdrop) return "dew";
        if (item instanceof Waterskin) return "waterskin";
        if (item instanceof Key) return "key";
        if (item instanceof Food) return "food";
        if (item instanceof MeleeWeapon) return "weapon";
        if (item instanceof MissileWeapon) return "missile";
        if (item instanceof Armor) return "armor";
        if (item instanceof Ring) return "ring";
        if (item instanceof Artifact) return "artifact";
        if (item instanceof Wand) return "wand";
        if (item instanceof Potion) return "potion";
        if (item instanceof Scroll) return "scroll";
        if (item instanceof Spell) return "spell";
        if (item instanceof Plant.Seed) return "seed";
        if (item instanceof Runestone) return "stone";
        if (item instanceof Torch) return "torch";
        return "other";
    }

    static JSONObject describe(Item item) {
        JSONObject result = new JSONObject().put("label", item.name()).put("category", category(item))
                .put("count", item.quantity()).put("identified", item.isIdentified());
        if (item instanceof ScrollOfIdentify && item.isIdentified()) result.put("use", "identify");
        if (item instanceof ScrollOfUpgrade && item.isIdentified()) result.put("use", "upgrade");
        if (item instanceof ScrollOfMagicMapping && item.isIdentified()) result.put("use", "magic_mapping");
        if (item instanceof Wand wand) {
            String status = wand.status();
            result.put("charge_display", status);
            result.put("zap", wand.actions(Dungeon.hero).contains(Wand.AC_ZAP)
                    && (status == null || !status.startsWith("0/")));
        }
        if (item instanceof Runestone || item instanceof Plant.Seed || item instanceof MissileWeapon
                || (item instanceof Potion && item.isIdentified())) {
            result.put("throwable", Item.AC_THROW.equals(item.defaultAction()));
        }
        if (item.getClass() == Food.class) result.put("use", "ration");
        if (item instanceof SmallRation) result.put("use", "small_ration");
        if (item instanceof SupplyRation) result.put("use", "supply_ration");
        if (item.getClass() == Pasty.class) result.put("use", "pasty");
        if (item instanceof MeatPie || item instanceof ChargrilledMeat || item instanceof StewedMeat
                || item instanceof FrozenCarpaccio || item instanceof PhantomMeat) result.put("use", "food");
        if (item instanceof Waterskin skin) {
            String[] status = skin.status().split("/");
            result.put("use", "dew").put("drops", Integer.parseInt(status[0]))
                    .put("capacity", Integer.parseInt(status[1]));
        }
        if (item instanceof Potion potion && potion.isKnown()) {
            if (item instanceof com.shatteredpixel.shatteredpixeldungeon.items.potions.exotic.PotionOfDivineInspiration)
                result.put("use", "divine_inspiration");
            if (item.getClass() == PotionOfHealing.class) result.put("use", "healing");
            if (item.getClass() == PotionOfStrength.class) result.put("use", "strength");
            if (item.getClass() == PotionOfInvisibility.class) result.put("use", "invisibility");
            if (item.getClass() == PotionOfHaste.class) result.put("use", "haste");
            if (item.getClass() == PotionOfPurity.class) result.put("use", "purity");
        }
        boolean known = item.levelKnown;
        if (item instanceof MeleeWeapon w) {
            result.put("tier", w.tier).put("strength", known ? w.STRReq() : w.STRReq(0))
                    .put("damage", new JSONArray().put(known ? w.augment.damageFactor(w.min()) : w.min(0))
                            .put(known ? w.augment.damageFactor(w.max()) : w.max(0)));
        } else if (item instanceof Armor a) {
            result.put("tier", a.tier).put("strength", known ? a.STRReq() : a.STRReq(0))
                    .put("absorption", new JSONArray().put(known ? a.DRMin() : a.DRMin(0))
                            .put(known ? a.DRMax() : a.DRMax(0)));
        } else if (item instanceof Ring ring) {
            result.put("identity_known", ring.isKnown());
            if (ring.isIdentified()) result.put("effect", ring.info());
        } else return result;
        if (item.cursedKnown) {
            result.put("known_curse", item.visiblyCursed()
                    || (item instanceof MeleeWeapon w && w.hasCurseEnchant())
                    || (item instanceof Armor a && a.hasCurseGlyph()));
        } else result.put("known_curse", JSONObject.NULL);
        return result.put("known_level", known ? item.visiblyUpgraded() : JSONObject.NULL);
    }

    static Item resolve(Hero hero, String handle, int revision) {
        // Only called after an exact enabled candidate and revision match.
        int index = Integer.parseInt(handle.substring(handle.indexOf('_') + 1));
        if (!handle.equals("i" + revision + "_" + index)) throw new IllegalArgumentException();
        return hero.belongings.getAllItems(Item.class).get(index);
    }

    static JSONObject read(Hero hero, int revision) {
        var bag = hero.belongings;
        JSONArray items = new JSONArray();
        for (Item item : bag.getAllItems(Item.class)) {
            String slot = item == bag.weapon() ? "weapon" : item == bag.armor() ? "armor"
                    : item == bag.artifact() ? "artifact" : item == bag.ring() ? "ring"
                    : item == bag.misc() ? "misc" : "bag";
            items.put(describe(item).put("slot", slot).put("handle", "i" + revision + "_" + items.length()));
        }
        int keys = Notes.getRecords(Notes.KeyRecord.class).stream().mapToInt(Notes.KeyRecord::quantity).sum();
        JSONObject localKeys = new JSONObject();
        for (var key : Notes.getRecords(Notes.KeyRecord.class)) {
            if (key.depth() != Dungeon.depth || Dungeon.branch != 0) continue;
            String type = switch (key.type().getSimpleName()) {
                case "IronKey" -> "iron";
                case "GoldenKey" -> "golden";
                case "CrystalKey" -> "crystal";
                case "WornKey" -> "worn";
                default -> "other";
            };
            localKeys.put(type, key.quantity());
        }
        int space = 0;
        for (Object value : items) {
            JSONObject item = (JSONObject) value;
            if (item.has("drops")) space = item.getInt("capacity") - item.getInt("drops");
        }
        return new JSONObject().put("items", items).put("gold", Dungeon.gold).put("keys", keys)
                .put("energy", Dungeon.energy).put("lost_inventory", bag.lostInventory())
                .put("dew_space", space)
                .put("local_keys", localKeys)
                .put("free_slots", bag.backpack.capacity() - bag.backpack.items.size());
    }

    static int total(JSONObject inventory, JSONObject target) {
        String category = target.getString("category");
        if (category.equals("gold")) return inventory.getInt("gold");
        if (category.equals("key")) return inventory.getInt("keys");
        int count = 0;
        for (Object value : inventory.getJSONArray("items")) {
            JSONObject item = (JSONObject) value;
            if (category.equals("dew") || category.equals("waterskin")) {
                count += item.optInt("drops", 0);
                continue;
            }
            if (category.equals(item.getString("category")) && target.getString("label").equals(item.getString("label")))
                count += item.getInt("count");
        }
        return count;
    }
}
