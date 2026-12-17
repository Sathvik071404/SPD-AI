package spdai;

import com.shatteredpixel.shatteredpixeldungeon.Dungeon;
import com.shatteredpixel.shatteredpixeldungeon.actors.hero.Hero;
import com.shatteredpixel.shatteredpixeldungeon.items.*;
import com.shatteredpixel.shatteredpixeldungeon.items.armor.Armor;
import com.shatteredpixel.shatteredpixeldungeon.items.artifacts.Artifact;
import com.shatteredpixel.shatteredpixeldungeon.items.food.Food;
import com.shatteredpixel.shatteredpixeldungeon.items.keys.Key;
import com.shatteredpixel.shatteredpixeldungeon.items.potions.Potion;
import com.shatteredpixel.shatteredpixeldungeon.items.rings.Ring;
import com.shatteredpixel.shatteredpixeldungeon.items.scrolls.Scroll;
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
        return new JSONObject().put("label", item.name()).put("category", category(item))
                .put("count", item.quantity()).put("identified", item.isIdentified());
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
        return new JSONObject().put("items", items).put("gold", Dungeon.gold).put("keys", keys)
                .put("free_slots", bag.backpack.capacity() - bag.backpack.items.size());
    }

    static int total(JSONObject inventory, JSONObject target) {
        String category = target.getString("category");
        if (category.equals("gold")) return inventory.getInt("gold");
        if (category.equals("key")) return inventory.getInt("keys");
        int count = 0;
        for (Object value : inventory.getJSONArray("items")) {
            JSONObject item = (JSONObject) value;
            if (category.equals(item.getString("category")) && target.getString("label").equals(item.getString("label")))
                count += item.getInt("count");
        }
        return count;
    }
}
