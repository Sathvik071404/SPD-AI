package spdai;

import com.badlogic.gdx.Gdx;
import com.badlogic.gdx.backends.lwjgl3.Lwjgl3Files;
import com.shatteredpixel.shatteredpixeldungeon.actors.mobs.Rat;
import com.shatteredpixel.shatteredpixeldungeon.items.Torch;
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
        JSONObject result = new JSONObject().put("revision", 0).put("elapsed_ticks", 0);
        result.put("inventory", new JSONObject().put("free_slots", 1).put("items", new org.json.JSONArray()));
        result.put("player", new JSONObject().put("cell", FloorView.cell(24, 24, 7))
                .put("rooted", false).put("charmed", false));
        view.append(result, level, level.heroFOV, List.of());
        JSONObject decision = StepActions.append(new JSONObject().put("observation", result));
        result.put("mask", decision.getJSONArray("mask")).put("candidates", decision.getJSONArray("candidates"));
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

        FloorView view = new FloorView(24);
        JSONObject before = read(view, level);
        assert before.getJSONArray("cells").length() == 4;
        assert before.getJSONArray("mask").toString().equals("[true,false,false,false,false,true,false,false,false]");
        level.map[25] = DOOR;
        JSONObject door = read(view, level);
        assert door.getJSONArray("candidates").getJSONObject(5).getString("id").equals("OPEN_DOOR");
        assert door.getJSONArray("mask").getBoolean(5);
        level.map[25] = EMPTY;
        JSONObject player = before.getJSONObject("player");
        player.put("rooted", true);
        JSONObject rooted = StepActions.append(new JSONObject().put("observation", before));
        assert !rooted.getJSONArray("mask").getBoolean(5);
        player.put("rooted", false);
        before.getJSONArray("entities").put(new JSONObject().put("cell", FloorView.cell(25, 24, 7)));
        assert !StepActions.append(new JSONObject().put("observation", before)).getJSONArray("mask").getBoolean(5);
        before.getJSONArray("entities").remove(0);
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
        JSONObject shown = CombatView.entity(rat, FloorView.cell(25, 24, 7), before, 0);
        assert shown.getBoolean("adjacent") && shown.getString("type").equals("rat");
        assert shown.getInt("health_bar") == 4 && !shown.has("hp") && !shown.has("state");
        assert shown.getString("handle").equals("r0_0");
        checkAttacks(before, rat);
        rat.pos = 17;
        level.mobs.add(rat);
        assert before.similar(read(view, level));
        level.map[25] = TRAP;
        assert before.similar(read(view, level));
        trap.visible = true;
        assert !read(view, level).getJSONArray("mask").getBoolean(5);
        heap.hidden = false;
        JSONObject tile = read(view, level).getJSONArray("cells").getJSONObject(2);
        assert tile.has("trap") && tile.has("item");
        assert !read(view, level).getJSONArray("mask").getBoolean(9);
        level.map[25] = EMPTY;
        level.traps.clear();
        assert read(view, level).getJSONArray("mask").getBoolean(9);
        heap.items.addFirst(new Torch());
        JSONObject full = read(view, level);
        full.getJSONObject("inventory").put("free_slots", 0);
        assert !StepActions.append(new JSONObject().put("observation", full)).getJSONArray("mask").getBoolean(9);
        heap.items.addLast(new Gold(99));
        assert read(view, level).getJSONArray("cells").similar(full.getJSONArray("cells"));
        assert read(view, level).getJSONArray("cells").getJSONObject(2).getString("item_kind").equals("torch");
        heap.type = Heap.Type.CHEST;
        JSONObject chest = read(view, level);
        assert chest.getJSONArray("mask").length() == 9;
        assert !chest.getJSONArray("cells").getJSONObject(2).has("item_kind");
        heap.items.addFirst(new Gold(42));
        assert chest.similar(read(view, level));
        level.heroFOV[25] = false;
        JSONObject remembered = read(view, level);
        level.map[25] = WATER;
        level.heaps.clear();
        level.traps.clear();
        assert remembered.similar(read(view, level));
        // The wire carries current sight only. Python owns previously seen cells.
        assert remembered.getJSONArray("cells").length() == 3;
        assert !remembered.getJSONArray("mask").getBoolean(5);
        level.heroFOV[25] = true;
        assert read(view, level).getJSONArray("cells").getJSONObject(2).getString("terrain").equals("water");
    }

    private static void checkAttacks(JSONObject baseline, Rat rat) {
        JSONObject obs = new JSONObject(baseline.toString());
        var enemies = obs.getJSONArray("entities");
        for (int pos : new int[]{25, 23, 26, 17}) {
            enemies.put(CombatView.entity(rat, FloorView.cell(pos, 24, 7), obs, enemies.length()));
        }
        // Two adjacent choices, one distant and one outside current sight.
        obs.getJSONArray("cells").getJSONObject(0).put("terrain", "floor").put("walkable", true);
        JSONObject data = StepActions.append(new JSONObject().put("observation", obs));
        var options = data.getJSONArray("candidates");
        JSONObject first = options.getJSONObject(9);
        assert StepActions.enabled(data, first);
        assert StepActions.enabled(data, options.getJSONObject(10));
        assert !StepActions.enabled(data, options.getJSONObject(11));
        assert !StepActions.enabled(data, options.getJSONObject(12));
        assert !data.getJSONArray("mask").getBoolean(5);
        JSONObject forged = new JSONObject(first.toString());
        forged.getJSONObject("params").put("entity", "r0_1");
        assert !StepActions.enabled(data, forged);
        enemies.getJSONObject(0).put("type", "other");
        assert !StepActions.enabled(StepActions.append(data), first);
        enemies.getJSONObject(0).put("type", "snake");
        assert StepActions.enabled(StepActions.append(data), first);
        obs.getJSONObject("player").put("charmed", true);
        assert !StepActions.enabled(StepActions.append(data), first);
        obs.getJSONObject("player").put("charmed", false).put("rooted", true);
        assert StepActions.enabled(StepActions.append(data), first);
        enemies.getJSONObject(0).put("handle", "r1_0");
        assert !StepActions.enabled(StepActions.append(data), first);
        enemies.remove(0);
        assert !StepActions.enabled(StepActions.append(data), first);
    }
}
