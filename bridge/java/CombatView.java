package spdai;

import com.shatteredpixel.shatteredpixeldungeon.actors.Char;
import com.shatteredpixel.shatteredpixeldungeon.actors.buffs.Buff;
import com.shatteredpixel.shatteredpixeldungeon.actors.buffs.Charm;
import com.shatteredpixel.shatteredpixeldungeon.actors.hero.Hero;
import com.shatteredpixel.shatteredpixeldungeon.actors.mobs.Mob;
import com.shatteredpixel.shatteredpixeldungeon.actors.mobs.Rat;
import com.shatteredpixel.shatteredpixeldungeon.actors.mobs.Snake;
import com.shatteredpixel.shatteredpixeldungeon.messages.Messages;
import com.shatteredpixel.shatteredpixeldungeon.ui.BuffIndicator;
import org.json.JSONArray;
import org.json.JSONObject;

import java.util.ArrayList;

/** Displayed information only. No combat probes, internal actor IDs or AI state. */
final class CombatView {
    private static JSONArray effects(Char subject) {
        var labels = new ArrayList<String>();
        for (Buff buff : subject.buffs()) {
            if (buff.icon() != BuffIndicator.NONE) labels.add(buff.name());
        }
        labels.sort(String::compareTo);
        return new JSONArray(labels);
    }

    static void player(JSONObject player, Hero hero) {
        var armor = hero.belongings.armor();
        var weapon = hero.belongings.weapon();
        player.put("armor", armor == null ? JSONObject.NULL : armor.title())
                .put("weapon", weapon == null ? JSONObject.NULL : weapon.title())
                .put("strength", hero.STR()).put("xp", hero.exp).put("next_level_xp", hero.maxExp())
                .put("effects", effects(hero)).put("charmed", hero.buff(Charm.class) != null);
    }

    static JSONObject entity(Mob mob, JSONArray position, JSONObject obs, int index) {
        String label = mob.name();
        JSONObject record = new JSONObject().put("cell", position).put("label", label)
                .put("kind", mob.alignment == Char.Alignment.ENEMY ? "enemy" : "other");
        if (mob.alignment != Char.Alignment.ENEMY) return record;
        JSONArray here = obs.getJSONObject("player").getJSONArray("cell");
        int distance = Math.max(Math.abs(position.getInt(0) - here.getInt(0)),
                Math.abs(position.getInt(1) - here.getInt(1)));
        String type = label.equals(Messages.get(Rat.class, "name")) ? "rat"
                : label.equals(Messages.get(Snake.class, "name")) ? "snake" : "other";
        record.put("type", type).put("distance", distance).put("adjacent", distance == 1)
                .put("handle", "r" + obs.getInt("revision") + "_" + index)
                .put("observed_at", obs.get("elapsed_ticks"));
        if (!Char.hasProp(mob, Char.Property.OBJECT)) {
            // HealthBar.level(Char) scales the HP fill against the larger of max and shielded HP.
            float max = Math.max(mob.HT, mob.HP + mob.shielding());
            record.put("health_bar", (int)Math.ceil(4f * mob.HP / max)).put("effects", effects(mob));
        }
        return record;
    }
}
