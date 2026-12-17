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
                    if (target.getBoolean("identified") || !GEAR.contains(target.getString("category"))) continue;
                    actions.put(new JSONObject().put("id", "IDENTIFY").put("params", new JSONObject()
                            .put("item", item.getString("handle")).put("target", target.getString("handle"))));
                    mask.put(!threatened && player.getJSONArray("effects").length() == 0);
                }
            }
        }
    }
}
