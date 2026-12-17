package spdai;

import com.shatteredpixel.shatteredpixeldungeon.actors.buffs.*;
import com.shatteredpixel.shatteredpixeldungeon.actors.hero.Hero;
import com.shatteredpixel.shatteredpixeldungeon.items.Torch;
import com.shatteredpixel.shatteredpixeldungeon.items.trinkets.EyeOfNewt;
import com.shatteredpixel.shatteredpixeldungeon.levels.Level;
import com.shatteredpixel.shatteredpixeldungeon.levels.Terrain;
import com.shatteredpixel.shatteredpixeldungeon.mechanics.ShadowCaster;
import org.json.JSONObject;

/** Local sight and displayed timers for the fixed Rogue. Never use distance alone as visibility. */
record Vision(int distance, int sense, JSONObject effects, int torches) {
    static Vision read(Hero hero) {
        JSONObject effects = new JSONObject();
        int sense = 1;
        for (Buff buff : hero.buffs()) {
            String name;
            if (buff instanceof Light) name = "light";
            else if (buff instanceof MagicalSight) {
                name = "magical_sight";
                sense = Math.max(sense, MagicalSight.DISTANCE);
            } else if (buff instanceof MindVision mind) {
                name = "mind_vision";
                sense = Math.max(sense, mind.distance);
            } else if (buff instanceof Blindness) name = "blindness";
            else if (buff instanceof Shadows) name = "shadows";
            else continue;
            // Shadows overrides the timed description and maintains a private counter.
            effects.put(name, buff instanceof Shadows ? JSONObject.NULL : Integer.valueOf(buff.iconTextDisplay()));
        }
        // Level.updateFieldOfView. The fixed Rogue has no Farsight multiplier.
        int distance = effects.has("blindness") || effects.has("shadows") ? 0
                : Math.round(hero.viewDistance * EyeOfNewt.visionRangeMultiplier());
        int count = hero.belongings.getAllItems(Torch.class).stream().mapToInt(Torch::quantity).sum();
        return new Vision(Math.min(distance, ShadowCaster.MAX_DISTANCE), sense, effects, count);
    }

    JSONObject json() {
        return new JSONObject().put("view_distance", distance).put("sense_distance", sense)
                .put("effects", effects).put("torch_count", torches);
    }

    // heroFOV also includes remote patches from mind vision, awareness and allies.
    // Restrict it to local sight using only terrain already lit in the UI.
    boolean[] local(Level level, int pos) {
        int w = level.width(), x = pos % w, y = pos / w;
        boolean[] local = new boolean[level.length()];
        if (distance > 0) {
            boolean[] opaque = new boolean[level.length()];
            for (int i = 0; i < opaque.length; i++) {
                opaque[i] = !level.heroFOV[i] || !level.discoverable[i]
                        || (Terrain.flags[level.map[i]] & Terrain.LOS_BLOCKING) != 0;
            }
            ShadowCaster.castShadow(x, y, w, local, opaque, distance);
        }
        for (int i = 0; i < local.length; i++) {
            int dx = Math.abs(i % w - x), dy = Math.abs(i / w - y);
            int far = Math.max(dx, dy);
            boolean sensed = (distance == 0 || sense > 1) && far <= sense
                    && Math.min(dx, dy) <= ShadowCaster.rounding[sense][far];
            local[i] = (local[i] || sensed) && level.heroFOV[i] && level.discoverable[i];
        }
        return local;
    }
}
