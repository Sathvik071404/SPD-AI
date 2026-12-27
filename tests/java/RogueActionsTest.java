package spdai;

import com.badlogic.gdx.Gdx;
import com.badlogic.gdx.backends.lwjgl3.Lwjgl3Files;
import com.badlogic.gdx.backends.lwjgl3.Lwjgl3Preferences;
import com.shatteredpixel.shatteredpixeldungeon.actors.hero.Hero;
import com.shatteredpixel.shatteredpixeldungeon.actors.hero.Talent;
import com.watabou.utils.GameSettings;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;
import org.json.JSONArray;
import org.json.JSONObject;

/** A detached level-one model and synthetic public records. No game or input dispatch. */
public final class RogueActionsTest {
    private static JSONArray choices(JSONObject obs, String id) {
        JSONArray actions = new JSONArray(), mask = new JSONArray(), choices = new JSONArray();
        RogueActions.append(obs, actions, mask);
        assert actions.length() == mask.length();
        for (int i = 0; i < actions.length(); i++) {
            JSONObject action = actions.getJSONObject(i);
            if (mask.getBoolean(i) && action.getString("id").equals(id)) choices.put(action.getJSONObject("params"));
        }
        return choices;
    }

    private static boolean enabled(JSONObject obs, String id, JSONObject params) {
        for (Object choice : choices(obs, id)) if (params.similar(choice)) return true;
        return false;
    }

    private static void ranks(JSONObject obs, JSONObject config) {
        JSONObject player = obs.getJSONObject("player"), ranks = new JSONObject();
        player.put("talents", ranks).put("points", new JSONArray("[1,1,1,1]"));
        int total = 0;
        for (int tier = 1; tier <= 4; tier++) {
            JSONObject limits = config.getJSONObject("talents").getJSONObject("tier_" + tier);
            for (String name : limits.keySet()) {
                String token = name.replace("'", "").replace(' ', '_').toUpperCase(Locale.ROOT);
                int cap = limits.getInt(name);
                assert cap <= Talent.valueOf(token).maxPoints();
                JSONObject params = new JSONObject().put("tier", tier).put("talent", token);
                for (int rank = 0; rank <= cap; rank++) {
                    ranks.put(token, rank);
                    assert enabled(obs, "UPGRADE_TALENT", params) == (rank < cap) : name;
                }
                total += cap;
            }
        }
        assert total == config.getInt("total_allocated_ranks") && ranks.length() == 13;
        ranks.put("LIGHT_CLOAK", 0).put("SHADOW_STEP", 0);
        assert choices(obs, "UPGRADE_TALENT").length() == 0;
        ranks.put("HEROIC_ENERGY", 0);
        player.put("points", new JSONArray("[0,0,0,null]"));
        assert choices(obs, "UPGRADE_TALENT").length() == 0;
    }

    private static JSONObject cell(int x) {
        return new JSONObject().put("cell", new JSONArray().put(x).put(0));
    }

    private static void targeting(JSONObject obs) {
        JSONObject rogue = obs.getJSONObject("rogue"), player = obs.getJSONObject("player");
        JSONArray cells = obs.getJSONArray("cells"), entities = obs.getJSONArray("entities");
        for (int x = 0; x <= 7; x++) cells.put(cell(x).put("visible", true).put("walkable", true).put("terrain", "floor"));
        cells.getJSONObject(1).put("terrain", "trap").put("walkable", false);
        rogue.put("prepared_strike_available", true).put("blink_range", 2).put("smoke_charge", 38).put("smoke_cost", 38.5);
        entities.put(cell(3).put("kind", "enemy").put("handle", "r42_0"));
        JSONObject strike = cell(3).put("entity", "r42_0");
        assert enabled(obs, "PREPARED_STRIKE", strike);
        assert !enabled(obs, "PREPARED_STRIKE", cell(3).put("entity", "r41_0"));
        assert enabled(obs, "SMOKE_BOMB", cell(6)) && !enabled(obs, "SMOKE_BOMB", cell(7));
        assert !enabled(obs, "SMOKE_BOMB", cell(3));
        rogue.put("smoke_charge", 37);
        assert choices(obs, "SMOKE_BOMB").length() == 0;
        rogue.put("smoke_charge", 50).put("smoke_cost", 50);
        cells.getJSONObject(1).put("visible", false);
        assert !enabled(obs, "PREPARED_STRIKE", strike) && !enabled(obs, "SMOKE_BOMB", cell(2));
        cells.getJSONObject(1).put("terrain", "wall").put("visible", true);
        assert !enabled(obs, "PREPARED_STRIKE", strike);
        cells.getJSONObject(1).put("terrain", "stairs_up");
        assert enabled(obs, "PREPARED_STRIKE", strike);
        entities.put(cell(2).put("kind", "other"));
        assert !enabled(obs, "PREPARED_STRIKE", strike);
        entities.remove(1);
        player.put("rooted", true);
        assert !enabled(obs, "PREPARED_STRIKE", strike);
        assert choices(obs, "SMOKE_BOMB").length() == 1 && enabled(obs, "SMOKE_BOMB", cell(0));
        entities.getJSONObject(0).put("cell", cell(1).getJSONArray("cell"));
        assert choices(obs, "PREPARED_STRIKE").length() == 1;
        player.put("charmed", true);
        assert choices(obs, "PREPARED_STRIKE").length() == 0;
    }

    public static void main(String[] args) throws Exception {
        Gdx.files = new Lwjgl3Files();
        GameSettings.set(new Lwjgl3Preferences(Gdx.files.local("settings.xml")));
        com.watabou.noosa.Game.version = "4.0.3";
        Hero detached = new Hero();
        assert !RogueActions.validBuild(detached);
        Talent.initClassTalents(detached);
        assert RogueActions.validBuild(detached);
        JSONObject player = cell(0).put("rooted", false).put("charmed", false);
        JSONArray items = new JSONArray();
        JSONObject obs = new JSONObject().put("player", player).put("inventory", new JSONObject().put("items", items))
                .put("cells", new JSONArray()).put("entities", new JSONArray());
        RogueActions.observe(obs, detached);
        assert player.getJSONArray("points").toString().equals("[0,null,null,null]");
        assert player.isNull("subclass") && player.isNull("armor_ability");
        assert choices(obs, "UPGRADE_TALENT").length() == 0;
        JSONObject rogue = obs.getJSONObject("rogue");
        assert !rogue.has("cloak_charge") && !rogue.has("smoke_charge");
        rogue.put("cloak_charge", 1);
        assert choices(obs, "CLOAK_ON").length() == 1 && choices(obs, "CLOAK_OFF").length() == 0;
        rogue.put("cloak_charge", 0).put("cloak_active", true);
        assert choices(obs, "CLOAK_ON").length() == 0 && choices(obs, "CLOAK_OFF").length() == 1;
        rogue.put("magic_immune", true);
        assert choices(obs, "CLOAK_OFF").length() == 0;
        for (String kind : new String[]{"mask", "crown", "amulet", "torch", "potion"}) {
            items.put(new JSONObject().put("category", kind).put("handle", "i0_" + items.length())
                    .put("identified", true).put("count", 1));
        }
        items.getJSONObject(4).put("use", "divine_inspiration").put("identified", false);
        assert choices(obs, "BOOST_TALENT_TIER").length() == 0;
        items.getJSONObject(4).put("identified", true);
        assert choices(obs, "BOOST_TALENT_TIER").length() == 1;
        player.getJSONArray("bonus_points").put(0, 2);
        assert choices(obs, "BOOST_TALENT_TIER").length() == 0;
        assert choices(obs, "WEAR_MASK").length() == 1 && choices(obs, "WEAR_CROWN").length() == 0;
        player.put("subclass", "Assassin");
        assert choices(obs, "WEAR_MASK").length() == 0 && choices(obs, "WEAR_CROWN").length() == 0;
        player.put("armor", "cloth armor");
        assert choices(obs, "WEAR_CROWN").length() == 1;
        player.put("armor_ability", "Smoke Bomb");
        assert choices(obs, "WEAR_CROWN").length() == 0 && choices(obs, "LIGHT_TORCH").length() == 1;
        assert choices(obs, "END_AMULET").length() == 0;
        rogue.put("amulet_end", true);
        assert choices(obs, "END_AMULET").length() == 1;
        Path config = Path.of(args.length == 0 ? "config/rogue_build.json" : args[0]);
        ranks(obs, new JSONObject(Files.readString(config)));
        targeting(obs);
    }
}
