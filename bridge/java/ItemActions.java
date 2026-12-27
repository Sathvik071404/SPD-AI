package spdai;

import java.util.HashMap;
import java.util.Set;
import org.json.JSONArray;
import org.json.JSONObject;

/** Supported item inputs built exclusively from the public decision. */
final class ItemActions {
    private static final Set<String> GEAR = Set.of("weapon", "armor", "ring");

    private static boolean safe(JSONObject item) {
        return item.getBoolean("identified") && Boolean.FALSE.equals(item.opt("known_curse"));
    }

    static void ranged(JSONObject obs, JSONArray actions, JSONArray mask) {
        for (Object entry : obs.getJSONObject("inventory").getJSONArray("items")) {
            JSONObject item = (JSONObject) entry;
            boolean wand = item.optBoolean("zap");
            if (!wand && !item.optBoolean("throwable")) continue;
            for (Object value : obs.getJSONArray("entities")) {
                JSONObject enemy = (JSONObject) value;
                if (!enemy.optString("kind").equals("enemy")) continue;
                JSONObject params = new JSONObject().put("item", item.getString("handle"))
                        .put("entity", enemy.getString("handle")).put("cell", enemy.getJSONArray("cell"));
                actions.put(new JSONObject().put("id", wand ? "ZAP" : "THROW").put("params", params));
                mask.put(!obs.getJSONObject("player").getBoolean("charmed")
                        && (!wand || !obs.getJSONObject("rogue").getBoolean("magic_immune")));
            }
        }
    }

    static void append(JSONObject inventory, JSONObject player, boolean threatened, JSONArray actions, JSONArray mask) {
        JSONArray items = inventory.getJSONArray("items");
        var worn = new HashMap<String, JSONObject>();
        for (Object value : items) {
            JSONObject item = (JSONObject) value;
            if (!item.getString("slot").equals("bag")) worn.put(item.getString("slot"), item);
        }
        for (Object value : items) {
            JSONObject item = (JSONObject) value;
            String category = item.getString("category");
            JSONObject params = new JSONObject().put("item", item.getString("handle"));
            if (GEAR.contains(category)) {
                boolean equip = item.getString("slot").equals("bag");
                boolean allowed = !threatened && safe(item);
                if (!equip) allowed &= inventory.getInt("free_slots") > 0;
                else if (category.equals("ring")) {
                    allowed &= !worn.containsKey("ring") || !worn.containsKey("misc");
                } else {
                    allowed &= item.getInt("strength") <= player.getInt("strength")
                            && (!worn.containsKey(category) || safe(worn.get(category)));
                }
                actions.put(new JSONObject().put("id", equip ? "EQUIP" : "UNEQUIP").put("params", params));
                mask.put(allowed);
            }
            String use = item.optString("use");
            if ("identify".equals(use) || "upgrade".equals(use)) {
                boolean upgrade = use.equals("upgrade");
                for (Object other : items) {
                    JSONObject target = (JSONObject) other;
                    String kind = target.getString("category");
                    if (upgrade != target.getBoolean("identified")) continue;
                    if (!(GEAR.contains(kind) || kind.equals("wand")
                            || (!upgrade && (kind.equals("potion") || kind.equals("scroll"))))) continue;
                    actions.put(new JSONObject().put("id", upgrade ? "UPGRADE" : "IDENTIFY").put("params", new JSONObject()
                            .put("item", item.getString("handle")).put("target", target.getString("handle"))));
                    mask.put(!threatened);
                }
                continue;
            }
            if (use.isEmpty() || !item.getBoolean("identified")) continue;
            boolean injured = player.getInt("hp") < player.getInt("max_hp") && !player.getBoolean("healing");
            boolean food = category.equals("food");
            boolean scroll = category.equals("scroll");
            boolean allowed = switch (use) {
                case "ration", "small_ration", "pasty", "food" -> !threatened && !player.getString("hunger").equals("normal");
                case "supply_ration" -> !threatened;
                case "healing" -> injured;
                case "dew" -> injured && item.getInt("drops") > 0;
                case "strength", "magic_mapping" -> !threatened;
                case "invisibility", "haste", "purity" -> true;
                default -> false;
            };
            String verb = scroll ? "READ" : food ? "EAT" : "DRINK";
            actions.put(new JSONObject().put("id", "USE_ITEM").put("params", params.put("verb", verb)));
            mask.put(allowed);
        }
    }
}
