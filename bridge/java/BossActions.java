package spdai;

import com.shatteredpixel.shatteredpixeldungeon.actors.blobs.*;
import com.shatteredpixel.shatteredpixeldungeon.actors.mobs.*;
import com.shatteredpixel.shatteredpixeldungeon.effects.TargetedCell;
import com.shatteredpixel.shatteredpixeldungeon.levels.*;
import com.shatteredpixel.shatteredpixeldungeon.messages.Messages;
import java.util.Map;
import static java.util.Map.entry;
import org.json.JSONObject;

/** Public cues for ordinary ATTACK, MOVE and UNLOCK inputs. Never query boss intent or invulnerability. */
final class BossActions {
    private static final Map<String, String> LABELS = Map.ofEntries(
            entry(Messages.get(Goo.class, "name"), "goo"),
            entry(Messages.get(Tengu.class, "name"), "tengu"),
            entry(Messages.get(DM300.class, "name"), "dm_300"),
            entry(Messages.get(Pylon.class, "name"), "pylon"),
            entry(Messages.get(DwarfKing.class, "name"), "dwarf_king"),
            entry(Messages.get(YogDzewa.class, "name"), "yog_dzewa"),
            entry(Messages.get(YogFist.BurningFist.class, "name"), "burning_fist"),
            entry(Messages.get(YogFist.SoiledFist.class, "name"), "soiled_fist"),
            entry(Messages.get(YogFist.RottingFist.class, "name"), "rotting_fist"),
            entry(Messages.get(YogFist.RustedFist.class, "name"), "rusted_fist"),
            entry(Messages.get(YogFist.BrightFist.class, "name"), "bright_fist"),
            entry(Messages.get(YogFist.DarkFist.class, "name"), "dark_fist"));

    // FloorView calls this only for a visible, undisguised occupant. Match WndInfoMob inspection.
    static JSONObject entity(JSONObject shown, Mob mob) {
        String type = LABELS.get(shown.getString("label"));
        if (type == null) return shown;
        shown.put("type", type);
        if (type.equals("goo") && mob.sprite instanceof com.shatteredpixel.shatteredpixeldungeon.sprites.GooSprite sprite
                && sprite.visible) {
            // Compare only the displayed animation, never Goo's internal attack counter.
            try {
                var current = com.watabou.noosa.MovieClip.class.getDeclaredField("curAnim");
                var pump = sprite.getClass().getDeclaredField("pump");
                current.setAccessible(true);
                pump.setAccessible(true);
                shown.put("pump_warning", pump.get(sprite) != null && current.get(sprite) == pump.get(sprite));
            } catch (ReflectiveOperationException e) {
                throw new IllegalStateException("Goo animation unavailable", e);
            }
        }
        if (type.equals("pylon"))
            shown.put("active", mob.description().equals(Messages.get(Pylon.class, "desc_active")));
        if (type.equals("dm_300"))
            shown.put("supercharged", mob.description().endsWith(Messages.get(DM300.class, "desc_supercharged")));
        if (shown.has("health_bar")) shown.put("shielded", mob.shielding() > 0);
        return shown;
    }

    static void cell(JSONObject tile, Level level, int pos) {
        if (!tile.optBoolean("visible") || !level.heroFOV[pos]) return;
        if (level instanceof PrisonBossLevel && level.customTiles != null) {
            for (var overlay : level.customTiles) {
                if (!(overlay instanceof PrisonBossLevel.FadingTraps)) continue;
                int x = pos % level.width() - overlay.tileX, y = pos / level.width() - overlay.tileY;
                // The short-lived drawn image is public. The underlying trap remains secret.
                if (x >= 0 && y >= 0 && x < overlay.tileW && y < overlay.tileH && overlay.image(x, y) != null)
                    tile.append("hazards", "dart_warning");
            }
        }
        hazard(tile, level, pos, Fire.class, "fire");
        hazard(tile, level, pos, CavesBossLevel.PylonEnergy.class, "pylon_energy");
        JSONObject loot = tile.optJSONObject("loot");
        if (loot != null && Messages.get(Tengu.ShockerAbility.ShockerItem.class, "name").equals(loot.optString("label")))
            tile.append("hazards", "shocker");
        var mark = TargetedCell.cells.get(pos);
        if (mark != null && mark.parent != null && mark.exists && mark.alive && mark.visible && mark.am > 0)
            tile.append("hazards", "targeted");
        if (loot != null && Messages.get(Tengu.BombAbility.BombItem.class, "name").equals(loot.optString("label")))
            tile.append("hazards", "tengu_bomb");
        hazard(tile, level, pos, Tengu.FireAbility.FireBlob.class, "tengu_fire");
        hazard(tile, level, pos, Tengu.ShockerAbility.ShockerBlob.class, "tengu_shock");
        hazard(tile, level, pos, ToxicGas.class, "toxic_gas");
    }

    // WndInfoCell shows the effect description but no private intensity, source or timer.
    private static void hazard(JSONObject tile, Level level, int pos, Class<? extends Blob> type, String label) {
        Blob blob = level.blobs == null ? null : level.blobs.get(type);
        if (blob != null && blob.volume > 0 && blob.cur[pos] > 0 && blob.tileDesc() != null)
            tile.append("hazards", label);
    }
}
