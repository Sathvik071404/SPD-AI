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
            if ("identify".equals(item.optString("use"))) {
                for (Object other : items) {
                    JSONObject target = (JSONObject) other;
                    String kind = target.getString("category");
                    if (target.getBoolean("identified") || !(GEAR.contains(kind) || kind.equals("potion"))) continue;
                    actions.put(new JSONObject().put("id", "IDENTIFY").put("params", new JSONObject()
                            .put("item", item.getString("handle")).put("target", target.getString("handle"))));
                    mask.put(!threatened && player.getJSONArray("effects").length() == 0);
                }
            }
            String use = item.optString("use");
            if (use.isEmpty() || use.equals("identify") || !item.getBoolean("identified")) continue;
            boolean injured = player.getInt("hp") < player.getInt("max_hp") && !player.getBoolean("healing");
            boolean food = category.equals("food");
            boolean allowed = switch (use) {
                case "ration", "small_ration", "pasty" -> !threatened && !player.getString("hunger").equals("normal");
                case "healing" -> injured;
                case "dew" -> injured && item.getInt("drops") > 0;
                case "strength" -> !threatened;
                default -> false;
            };
            actions.put(new JSONObject().put("id", "USE_ITEM").put("params", params.put("verb", food ? "EAT" : "DRINK")));
            mask.put(allowed);
        }
    }
}
