package spdai;

import com.badlogic.gdx.Gdx;
import com.badlogic.gdx.backends.lwjgl3.Lwjgl3Files;
import com.badlogic.gdx.backends.lwjgl3.Lwjgl3Preferences;
import com.shatteredpixel.shatteredpixeldungeon.actors.mobs.npcs.Shopkeeper;
import com.shatteredpixel.shatteredpixeldungeon.items.Heap;
import com.shatteredpixel.shatteredpixeldungeon.items.Torch;
import com.shatteredpixel.shatteredpixeldungeon.items.bags.ScrollHolder;
import com.shatteredpixel.shatteredpixeldungeon.items.bombs.Bomb;
import com.shatteredpixel.shatteredpixeldungeon.items.food.SmallRation;
import com.watabou.utils.GameSettings;
import org.json.JSONArray;
import org.json.JSONObject;

/** Public fixtures only. No dungeon, actor loop or shop interaction. */
public final class ShopTest {
    private static JSONObject tile(Heap heap) {
        JSONObject result = new JSONObject().put("visible", true).put("walkable", true)
                .put("cell", new JSONArray("[1,0]")).put("item", heap.title());
        ShopActions.observe(result, heap);
        return result;
    }

    private static JSONObject inventory(int gold, int space) {
        return new JSONObject().put("gold", gold).put("free_slots", space).put("items", new JSONArray());
    }

    private static boolean enabled(JSONObject obs) {
        JSONArray actions = new JSONArray(), mask = new JSONArray();
        ShopActions.append(obs, actions, mask);
        assert actions.length() == mask.length() && actions.length() <= 1;
        if (actions.length() == 0) return false;
        JSONObject action = actions.getJSONObject(0), tile = obs.getJSONArray("cells").getJSONObject(0);
        assert action.getString("id").equals("BUY");
        assert action.getJSONObject("params").similar(new JSONObject().put("cell", tile.getJSONArray("cell"))
                .put("price", tile.getJSONObject("sale").getInt("price")));
        return mask.getBoolean(0);
    }

    public static void main(String[] args) {
        Gdx.files = new Lwjgl3Files();
        GameSettings.set(new Lwjgl3Preferences(Gdx.files.local("settings.xml")));
        com.watabou.noosa.Game.version = "4.0.3";
        Heap heap = new Heap();
        heap.seen = true;
        heap.type = Heap.Type.FOR_SALE;
        heap.items.add(new Torch());
        JSONObject tile = tile(heap), offer = tile.getJSONObject("sale");
        int price = Shopkeeper.sellPrice(heap.peek());
        assert price > 0 && offer.getInt("price") == price && !tile.has("loot");
        heap.hidden = true;
        assert !tile(heap).has("sale");
        heap.hidden = heap.seen = false;
        assert !tile(heap).has("sale");
        heap.seen = true;
        heap.items.addFirst(new SmallRation());
        JSONObject covered = tile(heap);
        assert covered.has("loot") && !covered.has("sale");
        heap.items.removeLast();
        heap.items.addLast(new ScrollHolder());
        assert tile(heap).similar(covered);
        heap.items.removeFirst();
        JSONObject bag = tile(heap);
        assert bag.getJSONObject("sale").getBoolean("bag");

        JSONObject inv = inventory(price, 1);
        JSONObject player = new JSONObject().put("cell", new JSONArray("[0,0]")).put("rooted", false);
        JSONArray entities = new JSONArray(), cells = new JSONArray().put(tile);
        JSONObject obs = new JSONObject().put("inventory", inv).put("player", player)
                .put("entities", entities).put("cells", cells);
        assert enabled(obs);
        inv.put("gold", price - 1);
        assert !enabled(obs);
        inv.put("gold", 100000).put("free_slots", 0);
        assert !enabled(obs);
        cells.put(0, bag);
        assert enabled(obs);
        inv.put("lost_inventory", true);
        assert !enabled(obs);
        inv.put("lost_inventory", false).put("free_slots", 1);
        cells.put(0, tile);
        tile.put("visible", false);
        assert !enabled(obs);
        tile.put("visible", true).put("cell", new JSONArray("[2,0]"));
        assert !enabled(obs);
        tile.put("cell", new JSONArray("[1,0]"));
        entities.put(new JSONObject().put("kind", "other").put("cell", tile.getJSONArray("cell")));
        assert !enabled(obs);
        entities.getJSONObject(0).put("kind", "enemy").put("cell", new JSONArray("[0,2]"));
        assert !enabled(obs);
        entities.remove(0);
        player.put("rooted", true);
        assert !enabled(obs);
        player.put("cell", tile.getJSONArray("cell"));
        assert enabled(obs);

        JSONObject before = inventory(price, 1), after = inventory(0, 0);
        assert !ShopActions.receipt(offer, before, after, true).getBoolean("verified");
        after.getJSONArray("items").put(InventoryView.describe(new Torch()));
        assert ShopActions.receipt(offer, before, after, true).getBoolean("verified");
        assert !ShopActions.receipt(offer, before, after, false).getBoolean("verified");
        after.put("gold", 1);
        assert !ShopActions.receipt(offer, before, after, true).getBoolean("verified");
        heap.items.clear();
        heap.items.add(new Bomb.DoubleBomb());
        JSONObject pair = tile(heap).getJSONObject("sale");
        before.put("gold", pair.getInt("price"));
        after.put("gold", 0).getJSONArray("items").put(0, InventoryView.describe(new Bomb().quantity(2)));
        assert ShopActions.receipt(pair, before, after, true).getBoolean("verified");
        var shop = new ShopActions();
        assert !shop.waitForDialog() && !shop.confirm(null) && !shop.purchaseFailed(null, null);
    }
}
