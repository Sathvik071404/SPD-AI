package spdai;

import com.shatteredpixel.shatteredpixeldungeon.Dungeon;
import com.shatteredpixel.shatteredpixeldungeon.actors.hero.Hero;
import com.shatteredpixel.shatteredpixeldungeon.actors.hero.HeroAction;
import com.shatteredpixel.shatteredpixeldungeon.actors.mobs.npcs.Shopkeeper;
import com.shatteredpixel.shatteredpixeldungeon.items.Heap;
import com.shatteredpixel.shatteredpixeldungeon.items.bags.Bag;
import com.shatteredpixel.shatteredpixeldungeon.items.bombs.Bomb;
import com.shatteredpixel.shatteredpixeldungeon.messages.Messages;
import com.shatteredpixel.shatteredpixeldungeon.ui.RenderedTextBlock;
import com.shatteredpixel.shatteredpixeldungeon.windows.IconTitle;
import com.shatteredpixel.shatteredpixeldungeon.windows.WndTradeItem;
import org.json.JSONArray;
import org.json.JSONObject;

/** One policy-authorized transaction, bound to the displayed title, price and cell. */
final class ShopActions {
    private JSONObject offer;
    private String title;
    private int target;
    private boolean deferred;
    private boolean confirmed;

    static void observe(JSONObject tile, Heap heap) {
        if (!tile.optBoolean("visible") || !heap.seen || heap.hidden || heap.type != Heap.Type.FOR_SALE
                || heap.peek() == null || !tile.has("item")) return;
        var item = heap.peek();
        String shown = tile.getString("item");
        if (shown.equals(item.title())) {
            // A loose drop covering merchandise has the ordinary pickup presentation.
            tile.put("loot", InventoryView.describe(item));
            return;
        }
        int price = Shopkeeper.sellPrice(item);
        if (!shown.equals(Messages.get(Heap.class, "for_sale", price, item.title()))) return;
        JSONObject sale = InventoryView.describe(item).put("price", price);
        if (item instanceof Bag) sale.put("bag", true);
        if (item instanceof Bomb.DoubleBomb) sale.put("bundle", InventoryView.describe(new Bomb().quantity(2)));
        tile.put("sale", sale);
    }

    static void append(JSONObject obs, JSONArray actions, JSONArray mask) {
        JSONObject player = obs.getJSONObject("player"), inventory = obs.getJSONObject("inventory");
        JSONArray here = player.getJSONArray("cell");
        for (Object value : obs.getJSONArray("cells")) {
            JSONObject tile = (JSONObject) value;
            if (!tile.optBoolean("visible") || !tile.has("sale")) continue;
            JSONArray cell = tile.getJSONArray("cell");
            int distance = Math.max(Math.abs(here.getInt(0) - cell.getInt(0)), Math.abs(here.getInt(1) - cell.getInt(1)));
            if (distance > 1) continue;
            JSONObject sale = tile.getJSONObject("sale");
            int price = sale.getInt("price");
            boolean allowed = price > 0 && price <= inventory.getInt("gold") && !inventory.optBoolean("lost_inventory")
                    && (inventory.getInt("free_slots") > 0 || sale.optBoolean("bag"))
                    && (distance == 0 || (!player.getBoolean("rooted") && tile.getBoolean("walkable")
                    && !tile.has("plant") && !tile.has("trap")));
            for (Object occupant : obs.getJSONArray("entities")) {
                JSONObject entity = (JSONObject) occupant;
                if (cell.similar(entity.getJSONArray("cell")) || (distance != 0 && "enemy".equals(entity.optString("kind"))))
                    allowed = false;
            }
            actions.put(new JSONObject().put("id", "BUY")
                    .put("params", new JSONObject().put("cell", cell).put("price", price)));
            mask.put(allowed);
        }
    }

    boolean dispatch(Hero hero, JSONObject action, int origin, JSONObject obs) {
        if (!"BUY".equals(action.getString("id"))) return false;
        JSONObject params = action.getJSONObject("params");
        JSONArray cell = params.getJSONArray("cell");
        for (Object value : obs.getJSONArray("cells")) {
            JSONObject tile = (JSONObject) value;
            if (!tile.optBoolean("visible") || !cell.similar(tile.getJSONArray("cell"))) continue;
            if (offer != null || !tile.has("sale") || tile.getJSONObject("sale").getInt("price") != params.getInt("price"))
                throw new IllegalStateException();
            offer = tile.getJSONObject("sale");
            title = Messages.titleCase(tile.getString("item"));
            target = origin + cell.getInt(0) + cell.getInt(1) * Dungeon.level.width();
            deferred = confirmed = false;
            if (hero.handle(target) && hero.curAction instanceof HeroAction.Buy buy && buy.dst == target) hero.next();
            else hero.interrupt();
            return true;
        }
        throw new IllegalStateException();
    }

    boolean waitForDialog() {
        // Hero.actBuy posts the trade window to the render queue after marking the hero ready.
        if (offer == null || confirmed || deferred) return false;
        deferred = true;
        return true;
    }

    boolean confirm(Hero hero) {
        if (offer == null || confirmed) return false;
        WndTradeItem window = Ui.top(WndTradeItem.class);
        var headers = Ui.children(window, IconTitle.class);
        if (hero.pos != target || headers.size() != 1 || hero.belongings.lostInventory())
            throw new IllegalStateException();
        var labels = Ui.children(headers.get(0), RenderedTextBlock.class);
        if (labels.size() != 1 || !title.equals(labels.get(0).text())) throw new IllegalStateException();
        Ui.click(window, Messages.get(WndTradeItem.class, "buy", offer.getInt("price")));
        confirmed = true;
        return true;
    }

    static JSONObject receipt(JSONObject offer, JSONObject before, JSONObject after, boolean confirmed) {
        int spent = before.getInt("gold") - after.getInt("gold");
        JSONObject item = offer.has("bundle") ? offer.getJSONObject("bundle") : offer;
        int delta = InventoryView.total(after, item) - InventoryView.total(before, item);
        int price = offer.getInt("price");
        return new JSONObject().put("label", offer.getString("label")).put("price", price)
                .put("spent", spent).put("delta", delta)
                .put("verified", confirmed && spent == price && delta == item.getInt("count"));
    }

    boolean purchaseFailed(JSONObject previous, JSONObject result) {
        if (offer == null) return false;
        JSONObject purchase = receipt(offer, previous.getJSONObject("observation").getJSONObject("inventory"),
                result.getJSONObject("observation").getJSONObject("inventory"), confirmed);
        result.put("purchase", purchase);
        offer = null;
        return !purchase.getBoolean("verified");
    }
}
