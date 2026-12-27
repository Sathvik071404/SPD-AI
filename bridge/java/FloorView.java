package spdai;

import com.shatteredpixel.shatteredpixeldungeon.actors.Char.Alignment;
import com.shatteredpixel.shatteredpixeldungeon.actors.mobs.*;
import com.shatteredpixel.shatteredpixeldungeon.items.Heap;
import com.shatteredpixel.shatteredpixeldungeon.items.Torch;
import com.shatteredpixel.shatteredpixeldungeon.levels.Level;
import static com.shatteredpixel.shatteredpixeldungeon.levels.Terrain.*;

import java.util.Collection;
import java.util.Map;
import java.util.TreeMap;
import org.json.JSONArray;
import org.json.JSONObject;

/** Stable origin for each branch and depth in this worker. */
final class FloorView {
    final int origin;

    FloorView(int origin) { this.origin = origin; }

    static JSONArray cell(int pos, int origin, int width) {
        return new JSONArray().put(pos % width - origin % width).put(pos / width - origin / width);
    }

    private static String terrain(int tile, boolean revealedTrap) {
        return switch (tile) {
            case SECRET_DOOR, WALL, WALL_DECO -> "wall";
            case SECRET_TRAP, EMPTY, EMPTY_SP, EMPTY_DECO, CUSTOM_DECO_EMPTY -> "floor";
            case TRAP -> revealedTrap ? "trap" : "floor";
            case INACTIVE_TRAP -> "inactive_trap";
            case GRASS -> "grass";
            case HIGH_GRASS -> "high_grass";
            case FURROWED_GRASS -> "furrowed_grass";
            case WATER -> "water";
            case DOOR -> "door";
            case OPEN_DOOR -> "open_door";
            case LOCKED_DOOR, HERO_LKD_DR -> "locked_door";
            case CRYSTAL_DOOR -> "crystal_door";
            case ENTRANCE, ENTRANCE_SP -> "stairs_up";
            case EXIT, UNLOCKED_EXIT -> "stairs_down";
            case LOCKED_EXIT -> "locked_exit";
            case CHASM -> "chasm";
            case PEDESTAL -> "pedestal";
            case EMBERS -> "embers";
            case EMPTY_WELL -> "empty_well";
            case WELL -> "well";
            case BARRICADE -> "barricade";
            case BOOKSHELF -> "bookshelf";
            case ALCHEMY -> "alchemy";
            case STATUE, STATUE_SP -> "statue";
            default -> "obstacle";
        };
    }

    private static boolean walkable(String terrain) {
        return switch (terrain) {
            case "floor", "grass", "high_grass", "furrowed_grass", "water", "door",
                 "open_door", "inactive_trap", "pedestal", "embers", "empty_well" -> true;
            default -> false;
        };
    }

    void append(JSONObject observation, Level level, boolean[] local, Collection<Mob> sensed) {
        Map<Integer, Mob> occupants = new TreeMap<>();
        for (Mob mob : level.mobs) {
            if (local[mob.pos] && mob.invisible <= 0
                    && mob.sprite != null && mob.sprite.visible && mob.isAlive()) {
                occupants.put(mob.pos, mob);
            }
        }
        JSONArray cells = new JSONArray();
        JSONArray entities = new JSONArray();
        for (int i = 0; i < local.length; i++) {
            if (!local[i]) continue;
            var trap = level.traps.get(i);
            String terrain = terrain(level.map[i], trap != null && trap.visible);
            JSONArray position = cell(i, origin, level.width());
            JSONObject tile = new JSONObject().put("cell", position).put("visible", true)
                    .put("terrain", terrain).put("walkable", walkable(terrain));
            cells.put(tile);

            if (terrain.equals("trap")) tile.put("trap", trap.name());
            var plant = level.plants.get(i);
            if (plant != null) tile.put("plant", plant.name());
            Heap heap = level.heaps.get(i);
            if (heap != null && heap.seen && !heap.hidden && heap.peek() != null) {
                boolean loose = heap.type == Heap.Type.HEAP || heap.type == Heap.Type.FOR_SALE;
                tile.put(loose ? "item" : "container", heap.title());
                if (heap.type == Heap.Type.LOCKED_CHEST) tile.put("requires", "golden");
                if (heap.type == Heap.Type.CRYSTAL_CHEST) tile.put("requires", "crystal");
                if (heap.type == Heap.Type.HEAP) tile.put("loot", InventoryView.describe(heap.peek()));
                if (loose && heap.peek() instanceof Torch) tile.put("item_kind", "torch");
                ShopActions.observe(tile, heap);
            }
            BossActions.cell(tile, level, i);
            Mob mob = occupants.get(i);
            if (mob == null) continue;
            if (mob instanceof Mimic && mob.alignment == Alignment.NEUTRAL) {
                if (!(mob instanceof EbonyMimic)) tile.put("container", mob.name());
                continue;
            }
            entities.put(BossActions.entity(CombatView.entity(mob, position, observation, entities.length()), mob));
        }
        observation.put("cells", cells).put("entities", entities);
    }
}
