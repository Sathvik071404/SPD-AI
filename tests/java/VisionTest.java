package spdai;

import com.badlogic.gdx.Gdx;
import com.badlogic.gdx.backends.lwjgl3.Lwjgl3Files;
import com.badlogic.gdx.backends.lwjgl3.Lwjgl3Preferences;
import com.shatteredpixel.shatteredpixeldungeon.Dungeon;
import com.shatteredpixel.shatteredpixeldungeon.GamesInProgress;
import com.shatteredpixel.shatteredpixeldungeon.Challenges;
import com.shatteredpixel.shatteredpixeldungeon.actors.buffs.*;
import com.shatteredpixel.shatteredpixeldungeon.actors.hero.Hero;
import com.shatteredpixel.shatteredpixeldungeon.actors.hero.HeroClass;
import com.shatteredpixel.shatteredpixeldungeon.items.Torch;
import com.shatteredpixel.shatteredpixeldungeon.levels.*;
import com.watabou.utils.SparseArray;
import java.util.*;
import org.json.JSONObject;

/** Standalone release-class fixtures. No game slot, progression or worker is loaded. */
public final class VisionTest {
    static class FinalFloor extends LastLevel {
        boolean generate() {
            transitions = new ArrayList<>();
            customTiles = new ArrayList<>();
            customWalls = new ArrayList<>();
            return super.build();
        }
    }

    public static void main(String[] args) {
        Gdx.files = new Lwjgl3Files();
        com.watabou.utils.GameSettings.set(new Lwjgl3Preferences(Gdx.files.local("settings.xml")));
        com.watabou.noosa.Game.version = "4.0.3";
        Hero hero = Dungeon.hero = new Hero();
        hero.heroClass = HeroClass.ROGUE;
        for (int depth = 21; depth <= 24; depth++) {
            Dungeon.depth = depth;
            Level level = new HallsLevel();
            assert level.viewDistance == 26 - depth;
            checkSight(level, hero);
        }
        Dungeon.depth = 25;
        Level boss = new HallsBossLevel();
        assert boss.viewDistance == 4;
        checkSight(boss, hero);
        Dungeon.challenges = Challenges.DARKNESS;
        assert new HallsBossLevel().viewDistance == 2;
        Dungeon.depth = 26;
        FinalFloor last = new FinalFloor();
        assert last.viewDistance == 2;
        assert last.generate() && last.viewDistance == 4;
        generatedLevels();
    }

    // Exercise the release generator and observation code without loading or saving a run.
    private static int[] layout(String seed) {
        com.shatteredpixel.shatteredpixeldungeon.SPDSettings.customSeed(seed);
        Dungeon.initSeed();
        Dungeon.init();
        return Dungeon.newLevel().map.clone();
    }

    private static void generatedLevels() {
        com.badlogic.gdx.utils.GdxNativesLoader.load();
        com.watabou.utils.FileUtils.setDefaultFileProperties(com.badlogic.gdx.Files.FileType.Absolute,
                System.getProperty("user.home") + "/");
        GamesInProgress.selectedClass = HeroClass.ROGUE;
        com.shatteredpixel.shatteredpixeldungeon.journal.Journal.loadGlobal();
        com.shatteredpixel.shatteredpixeldungeon.SPDSettings.intro(false);
        int[] baseline = layout("ABC-DEF-GHI");
        assert Arrays.equals(baseline, layout("ABC-DEF-GHI"));
        assert !Arrays.equals(baseline, layout("XYZ-ABC-DEF"));
        Dungeon.init();
        InventoryTest.check();
        for (int depth = 21; depth <= 26; depth++) {
            Dungeon.depth = depth;
            Level level = Dungeon.level = Dungeon.newLevel();
            Hero hero = Dungeon.hero;
            hero.pos = level.entrance();
            hero.viewDistance = level.viewDistance;
            Dungeon.observe();
            Vision vision = Vision.read(hero);
            boolean[] visible = vision.local(level, hero.pos);
            assert visible[hero.pos];
            for (int i = 0; i < visible.length; i++) {
                assert visible[i] == (level.heroFOV[i] && level.discoverable[i]) : depth;
            }
            JSONObject obs = new JSONObject().put("branch", Dungeon.branch).put("elapsed_ticks", 0)
                    .put("vision", vision.json()).put("player", new JSONObject().put("floor", depth)
                    .put("rooted", hero.rooted).put("charmed", false)
                    .put("cell", FloorView.cell(hero.pos, hero.pos, level.width())));
            new FloorView(hero.pos).append(obs, level, visible, hero.mindVisionEnemies);
            JSONObject snapshot = StepActions.append(new JSONObject().put("phase", "ready").put("observation", obs));
            System.out.println(snapshot);
        }
    }

    private static void checkSight(Level level, Hero hero) {
        Dungeon.level = level;
        level.setSize(35, 31);
        level.discoverable = new boolean[level.length()];
        Arrays.fill(level.discoverable, true);
        Arrays.fill(level.map, Terrain.EMPTY);
        level.mobs = new HashSet<>();
        level.heaps = new SparseArray<>();
        level.traps = new SparseArray<>();
        level.plants = new SparseArray<>();
        hero.pos = 15 * level.width() + 17;
        hero.viewDistance = level.viewDistance;
        Dungeon.observe();
        Vision normal = Vision.read(hero);
        assert normal.distance() == level.viewDistance;
        assert Arrays.equals(normal.local(level, hero.pos), level.heroFOV);
        assert level.heroFOV[hero.pos + normal.distance()];
        assert !level.heroFOV[hero.pos + normal.distance() + 1];

        // A remote patch from secondary senses must not expose a disconnected location.
        level.heroFOV[hero.pos + 10] = true;
        assert !normal.local(level, hero.pos)[hero.pos + 10];
        level.heroFOV[hero.pos + 10] = false;
        // Even inside the numeric range, a remote patch behind a wall stays hidden.
        level.map[hero.pos + 1] = Terrain.WALL;
        assert !normal.local(level, hero.pos)[hero.pos + 2];
        level.map[hero.pos + 1] = Terrain.SECRET_DOOR;
        assert !normal.local(level, hero.pos)[hero.pos + 2];
        level.map[hero.pos + 1] = Terrain.EMPTY;
        boolean[] narrowed = normal.local(level, hero.pos);
        narrowed[hero.pos + 1] = false;
        JSONObject obs = new JSONObject().put("player", new JSONObject()
                .put("cell", FloorView.cell(hero.pos, hero.pos, level.width())).put("rooted", false));
        new FloorView(hero.pos).append(obs, level, narrowed, List.of());
        assert !StepActions.append(new JSONObject().put("observation", obs)).getJSONArray("mask").getBoolean(5);

        Torch torch = new Torch();
        hero.belongings.backpack.items.add(torch);
        assert Vision.read(hero).torches() == 1;
        hero.belongings.backpack.items.remove(torch);
        Light light = Buff.affect(hero, Light.class, Light.DURATION);
        Vision lit = Vision.read(hero);
        assert lit.torches() == 0 && lit.distance() == 6 && level.heroFOV[hero.pos + 6];
        int turns = lit.effects().getInt("light");
        light.weaken(50);
        assert Vision.read(hero).effects().getInt("light") == turns - 50;
        light.act();
        assert !Vision.read(hero).effects().has("light") && hero.viewDistance == normal.distance();
        assert !level.heroFOV[hero.pos + 6];

        MagicalSight sight = Buff.affect(hero, MagicalSight.class, MagicalSight.DURATION);
        Dungeon.observe();
        Vision magic = Vision.read(hero);
        assert magic.sense() == 12 && magic.distance() == normal.distance();
        assert Arrays.equals(magic.local(level, hero.pos), level.heroFOV);
        sight.act();
        Blindness blind = Buff.affect(hero, Blindness.class, Blindness.DURATION);
        Dungeon.observe();
        assert Vision.read(hero).distance() == 0;
        assert Arrays.equals(Vision.read(hero).local(level, hero.pos), level.heroFOV);
        blind.act();
    }
}
