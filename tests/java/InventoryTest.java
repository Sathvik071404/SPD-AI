package spdai;

import com.shatteredpixel.shatteredpixeldungeon.items.weapon.melee.Dagger;
import com.shatteredpixel.shatteredpixeldungeon.items.rings.RingOfMight;
import com.shatteredpixel.shatteredpixeldungeon.items.armor.LeatherArmor;
import com.shatteredpixel.shatteredpixeldungeon.items.scrolls.ScrollOfIdentify;
import com.shatteredpixel.shatteredpixeldungeon.items.potions.PotionOfHealing;
import com.shatteredpixel.shatteredpixeldungeon.items.Waterskin;
import com.shatteredpixel.shatteredpixeldungeon.items.food.Food;
import org.json.JSONArray;
import org.json.JSONObject;

/** Called after official item appearance tables initialize in the isolated fixture. */
final class InventoryTest {
    static void check() {
        for (var item : new com.shatteredpixel.shatteredpixeldungeon.items.Item[]{
                new Dagger(), new LeatherArmor(), new RingOfMight()}) {
            JSONObject unknown = InventoryView.describe(item);
            assert unknown.isNull("known_level") && unknown.isNull("known_curse") && !unknown.has("effect");
            item.cursed = true;
            item.level(3);
            assert unknown.similar(InventoryView.describe(item));
            item.cursedKnown = true;
            assert InventoryView.describe(item).getBoolean("known_curse");
        }
        Dagger dagger = new Dagger();
        JSONObject gear = InventoryView.describe(dagger).put("slot", "bag").put("handle", "i0_1");
        JSONObject scroll = InventoryView.describe(new ScrollOfIdentify()).put("slot", "bag").put("handle", "i0_0");
        JSONObject inv = new JSONObject().put("items", new JSONArray().put(scroll).put(gear)).put("free_slots", 1);
        JSONObject player = new JSONObject().put("strength", 10).put("effects", new JSONArray());
        JSONArray actions = new JSONArray(), mask = new JSONArray();
        ItemActions.append(inv, player, false, actions, mask);
        assert actions.getJSONObject(0).getString("id").equals("IDENTIFY");
        assert mask.getBoolean(0) && !mask.getBoolean(1);
        gear.put("identified", true).put("known_curse", false);
        for (boolean threat : new boolean[]{true, false}) {
            mask = new JSONArray();
            ItemActions.append(inv, player, threat, new JSONArray(), mask);
            assert mask.length() == 1 && mask.getBoolean(0) != threat;
        }
        PotionOfHealing potion = new PotionOfHealing();
        JSONObject unknown = InventoryView.describe(potion);
        assert !unknown.has("use") && !unknown.getBoolean("identified");
        potion.setKnown();
        JSONArray supplies = new JSONArray();
        for (var item : new com.shatteredpixel.shatteredpixeldungeon.items.Item[]{potion, new Food(), new Waterskin()}) {
            supplies.put(InventoryView.describe(item).put("slot", "bag").put("handle", "i0_" + supplies.length()));
        }
        inv.put("items", supplies);
        player.put("hp", 5).put("max_hp", 20).put("healing", false).put("hunger", "starving");
        mask = new JSONArray();
        ItemActions.append(inv, player, true, new JSONArray(), mask);
        assert mask.toString().equals("[true,false,false]");
        mask = new JSONArray();
        player.put("healing", true);
        ItemActions.append(inv, player, false, new JSONArray(), mask);
        assert mask.toString().equals("[false,true,false]");
    }
}
