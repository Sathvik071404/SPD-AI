package spdai;

import com.badlogic.gdx.Gdx;
import com.badlogic.gdx.backends.lwjgl3.Lwjgl3Files;
import com.shatteredpixel.shatteredpixeldungeon.actors.mobs.Rat;
import com.shatteredpixel.shatteredpixeldungeon.items.Gold;
import com.shatteredpixel.shatteredpixeldungeon.items.Heap;
import com.shatteredpixel.shatteredpixeldungeon.levels.SewerLevel;
import com.shatteredpixel.shatteredpixeldungeon.levels.traps.WornDartTrap;
import static com.shatteredpixel.shatteredpixeldungeon.levels.Terrain.*;
import com.watabou.utils.SparseArray;
import java.util.HashSet;
import java.util.List;
import org.json.JSONObject;

public final class FloorViewTest {
    private static JSONObject read(FloorView view, SewerLevel level) {
        JSONObject result = new JSONObject();
        view.append(result, level, 24, List.of());
        return result;
    }

    public static void main(String[] args) {
        Gdx.files = new Lwjgl3Files();
        com.watabou.utils.GameSettings.set(new com.badlogic.gdx.backends.lwjgl3.Lwjgl3Preferences(
                Gdx.files.local("settings.xml")));
        com.watabou.noosa.Game.version = "4.0.3";
        SewerLevel level = new SewerLevel();
        level.setSize(7, 7);
        level.discoverable = new boolean[49];
        level.mobs = new HashSet<>();
        level.heaps = new SparseArray<>();
        level.plants = new SparseArray<>();
        level.traps = new SparseArray<>();
        for (int i = 23; i <= 26; i++) level.discoverable[i] = level.heroFOV[i] = true;
        level.map[24] = ENTRANCE;
        level.map[25] = EMPTY;
        level.map[26] = DOOR;

        FloorView view = new FloorView();
        JSONObject before = read(view, level);
        assert before.getJSONArray("cells").length() == 4;
        level.map[23] = SECRET_DOOR;
        level.map[25] = SECRET_TRAP;
        var trap = new WornDartTrap();
        trap.visible = false;
        level.traps.put(25, trap);
        Heap heap = new Heap();
        heap.items.add(new Gold(10));
        heap.hidden = heap.seen = true;
        level.heaps.put(25, heap);
        level.map[17] = WATER;
        level.discoverable[17] = level.visited[17] = true;
        Rat rat = new Rat();
        rat.pos = 17;
        level.mobs.add(rat);
        assert before.similar(read(view, level));
        level.map[25] = TRAP;
        assert before.similar(read(view, level));
        trap.visible = true;
        heap.hidden = false;
        JSONObject tile = read(view, level).getJSONArray("cells").getJSONObject(2);
        assert tile.has("trap") && tile.has("item");
        heap.type = Heap.Type.CHEST;
        JSONObject chest = read(view, level);
        heap.items.addFirst(new Gold(42));
        assert chest.similar(read(view, level));
        level.heroFOV[25] = false;
        JSONObject remembered = read(view, level);
        level.map[25] = WATER;
        level.heaps.clear();
        level.traps.clear();
        assert remembered.similar(read(view, level));
        tile = remembered.getJSONArray("cells").getJSONObject(2);
        assert !tile.getBoolean("visible") && tile.getString("terrain").equals("trap");
        assert !tile.has("container") && !tile.has("trap");
        level.heroFOV[25] = true;
        assert read(view, level).getJSONArray("cells").getJSONObject(2).getString("terrain").equals("water");
    }
}
