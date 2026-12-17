package spdai;

import java.util.HashMap;
import java.util.Map;
import java.util.HashSet;
import java.util.Set;
import org.json.JSONArray;
import org.json.JSONObject;

/** This class deliberately has no game dependencies. Use only the public snapshot. */
final class StepActions {
    private record Cell(int x, int y) {
        static Cell of(JSONObject record) {
            JSONArray xy = record.getJSONArray("cell");
            return new Cell(xy.getInt(0), xy.getInt(1));
        }
    }

    static JSONObject append(JSONObject snapshot) {
        JSONObject obs = snapshot.getJSONObject("observation");
        JSONObject player = obs.getJSONObject("player");
        Cell here = Cell.of(player);
        Map<Cell, JSONObject> visible = new HashMap<>();
        Set<Cell> occupied = new HashSet<>();
        for (Object value : obs.getJSONArray("cells")) {
            JSONObject tile = (JSONObject) value;
            if (tile.getBoolean("visible")) visible.put(Cell.of(tile), tile);
        }
        for (Object value : obs.getJSONArray("entities")) occupied.add(Cell.of((JSONObject) value));

        JSONArray actions = new JSONArray().put(new JSONObject().put("id", "WAIT")
                .put("params", new JSONObject()));
        JSONArray mask = new JSONArray().put(true);
        for (int dy = -1; dy <= 1; dy++) {
            for (int dx = -1; dx <= 1; dx++) {
                if (dx == 0 && dy == 0) continue;
                Cell target = new Cell(here.x + dx, here.y + dy);
                JSONObject tile = visible.get(target);
                boolean door = tile != null && tile.getString("terrain").equals("door");
                JSONArray xy = new JSONArray().put(target.x).put(target.y);
                actions.put(new JSONObject().put("id", door ? "OPEN_DOOR" : "MOVE")
                        .put("params", new JSONObject().put("cell", xy)));
                mask.put(!player.getBoolean("rooted") && tile != null && tile.getBoolean("walkable")
                        && !tile.has("item") && !tile.has("container") && !tile.has("plant")
                        && !occupied.contains(target));
            }
        }
        boolean threatened = false;
        // Preserve WAIT and the eight movement slots. Append one choice per public hostile.
        for (Object value : obs.getJSONArray("entities")) {
            JSONObject enemy = (JSONObject) value;
            if (!"enemy".equals(enemy.optString("kind"))) continue;
            threatened = true;
            Cell target = Cell.of(enemy);
            int distance = Math.max(Math.abs(here.x - target.x), Math.abs(here.y - target.y));
            JSONObject params = new JSONObject().put("entity", enemy.getString("handle"))
                    .put("cell", enemy.getJSONArray("cell"));
            actions.put(new JSONObject().put("id", "ATTACK").put("params", params));
            String type = enemy.getString("type");
            mask.put(distance == 1 && visible.containsKey(target) && !player.getBoolean("charmed")
                    && (type.equals("rat") || type.equals("snake")));
        }
        for (Object value : obs.getJSONArray("cells")) {
            JSONObject tile = (JSONObject) value;
            if (!tile.getBoolean("visible") || !tile.has("loot") || !obs.has("inventory")) continue;
            String category = tile.getJSONObject("loot").getString("category");
            if (category.equals("other")) continue;
            Cell target = Cell.of(tile);
            boolean space = category.equals("gold") || category.equals("key")
                    || obs.getJSONObject("inventory").getInt("free_slots") > 0;
            if (category.equals("dew")) space = obs.getJSONObject("inventory").getInt("dew_space")
                    >= tile.getJSONObject("loot").getInt("count");
            actions.put(new JSONObject().put("id", "PICK_UP")
                    .put("params", new JSONObject().put("cell", tile.getJSONArray("cell"))));
            mask.put(space && !threatened && !occupied.contains(target)
                    && tile.getBoolean("walkable") && !tile.has("plant") && !tile.has("trap")
                    && !tile.has("container") && (here.equals(target) || (!player.getBoolean("rooted")
                    && Math.max(Math.abs(here.x - target.x), Math.abs(here.y - target.y)) == 1)));
        }
        if (obs.has("inventory")) {
            ItemActions.append(obs.getJSONObject("inventory"), player, threatened, actions, mask);
        }
        return snapshot.put("candidates", actions).put("mask", mask);
    }

    static boolean enabled(JSONObject snapshot, JSONObject action) {
        JSONArray actions = snapshot.getJSONArray("candidates");
        JSONArray mask = snapshot.getJSONArray("mask");
        for (int i = 0; i < actions.length(); i++) {
            if (mask.getBoolean(i) && actions.getJSONObject(i).similar(action)) return true;
        }
        return false;
    }
}
