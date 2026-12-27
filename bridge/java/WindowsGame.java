package spdai;

import com.badlogic.gdx.Files.FileType;
import com.badlogic.gdx.Gdx;
import com.badlogic.gdx.Input;
import com.badlogic.gdx.backends.lwjgl3.Lwjgl3Application;
import com.badlogic.gdx.backends.lwjgl3.Lwjgl3ApplicationConfiguration;
import com.badlogic.gdx.backends.lwjgl3.Lwjgl3FileHandle;
import com.badlogic.gdx.backends.lwjgl3.Lwjgl3Preferences;
import com.shatteredpixel.shatteredpixeldungeon.*;
import com.shatteredpixel.shatteredpixeldungeon.actors.Actor;
import com.shatteredpixel.shatteredpixeldungeon.actors.hero.Hero;
import com.shatteredpixel.shatteredpixeldungeon.actors.hero.HeroClass;
import com.shatteredpixel.shatteredpixeldungeon.desktop.DesktopLauncher;
import com.shatteredpixel.shatteredpixeldungeon.desktop.DesktopPlatformSupport;
import com.shatteredpixel.shatteredpixeldungeon.journal.Journal;
import com.shatteredpixel.shatteredpixeldungeon.scenes.GameScene;
import com.shatteredpixel.shatteredpixeldungeon.scenes.InterlevelScene;
import com.shatteredpixel.shatteredpixeldungeon.ui.ActionIndicator;
import com.watabou.input.KeyEvent;
import com.watabou.noosa.Game;
import com.watabou.noosa.Scene;
import com.watabou.utils.FileUtils;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

/** Hosts the release game's LWJGL3 lifecycle inside one disposable Windows directory. */
abstract class WindowsGame extends ShatteredPixelDungeon {
    static final boolean HEADLESS = Boolean.getBoolean("spdai.headless");
    private Path profile;
    private Thread actorThread;

    WindowsGame() {
        super(HEADLESS ? new DesktopPlatformSupport() {
            @Override public void updateSystemUI() {} // No window or monitor.
        } : new DesktopPlatformSupport());
        sceneClass = Scene.class; // Idle until Python requests a new run.
    }

    final void launch() throws IOException {
        String os = System.getProperty("os.name");
        if (!os.startsWith("Windows") && !(HEADLESS && os.equals("Linux"))) {
            throw new IllegalStateException("Windows desktop required");
        }
        Package release = DesktopLauncher.class.getPackage();
        Game.version = release.getSpecificationVersion();
        Game.versionCode = Integer.parseInt(release.getImplementationVersion());
        if (!"4.0.3".equals(Game.version) || Game.versionCode != 932) {
            throw new IllegalStateException("Expected Windows release 4.0.3 (932)");
        }
        Path root = Path.of("").toRealPath();
        if (!root.getFileName().toString().startsWith("spd-ai-")
                || !root.equals(Path.of(System.getProperty("user.home")).toRealPath())) {
            throw new IllegalStateException("Expected dedicated worker directory");
        }
        profile = Files.createDirectory(root.resolve("profile"));
        for (String file : new String[]{Badges.BADGES_FILE, Journal.JOURNAL_FILE}) {
            if (Files.exists(root.resolve(file))) Files.copy(root.resolve(file), profile.resolve(file));
        }

        String base = profile.toString() + "/";
        FileUtils.setDefaultFileProperties(FileType.Absolute, base);
        SPDSettings.set(new Lwjgl3Preferences(new Lwjgl3FileHandle(
                base + SPDSettings.DEFAULT_PREFS_FILE, FileType.Absolute)));
        if (HEADLESS) {
            new Headless().run(this);
            return;
        }
        Lwjgl3ApplicationConfiguration config = new Lwjgl3ApplicationConfiguration();
        config.setPreferencesConfig(base, FileType.Absolute);
        config.setTitle("SPD-AI | Windows 4.0.3");
        config.setWindowedMode(960, 600);
        config.setResizable(false);
        config.setInitialVisible(Boolean.getBoolean("spdai.show"));
        config.setPauseWhenLostFocus(false);
        config.setForegroundFPS(60);
        config.setIdleFPS(60);
        config.disableAudio(true);
        new Lwjgl3Application(this, config);
    }

    @Override public void create() {
        for (String file : new String[]{SPDSettings.DEFAULT_PREFS_FILE, Badges.BADGES_FILE,
                Journal.JOURNAL_FILE, Rankings.RANKINGS_FILE, GamesInProgress.gameFile(1)}) {
            Path actual = FileUtils.getFileHandle(file).file().toPath().toAbsolutePath().normalize();
            if (!actual.equals(profile.resolve(file))) throw new IllegalStateException("Unsafe profile");
        }
        SPDSettings.intro(false);
        SPDSettings.interfaceSize(1); // Use the official bag dialog for targeted scrolls.
        SPDSettings.music(false);
        SPDSettings.soundFx(false);
        super.create();
        Gdx.input.setInputProcessor(null); // Spectator window, no mouse or keyboard actions.
        Badges.loadGlobal();
        Journal.loadGlobal();
    }

    /** Mirror HeroSelectScene's start button after checking the release class gate. */
    final void startRogue(String seed) {
        if (!HeroClass.ROGUE.isUnlocked() || GamesInProgress.gameExists(1)) {
            throw new IllegalStateException("Unavailable class or occupied slot");
        }
        GamesInProgress.selectedClass = HeroClass.ROGUE;
        GamesInProgress.curSlot = 1;
        Dungeon.daily = Dungeon.dailyReplay = false;
        // The victory check belongs to HeroSelectScene's UI. Keep seed conversion in Dungeon.
        SPDSettings.customSeed(seed);
        Dungeon.initSeed();
        ActionIndicator.clearAction();
        InterlevelScene.mode = InterlevelScene.Mode.DESCEND;
        Game.switchScene(InterlevelScene.class);
    }

    @Override protected void switchScene() {
        super.switchScene();
        // Do not interleave the loading scene's visual updates with seeded generation.
        if (scene instanceof InterlevelScene) Headless.finishLoading();
    }

    @Override public final void render() {
        if (HEADLESS) step();
        else super.render();
        if (stopping()) {
            finish();
            return;
        }
        if (Game.switchingScene()) return;
        if (scene instanceof InterlevelScene) {
            // The story's Continue listener accepts a key release only when enabled.
            KeyEvent.addKeyEvent(new KeyEvent(Input.Keys.ENTER, false));
            KeyEvent.processKeyEvents();
            return;
        }
        if (Statistics.gameWon) { idleFrame(); return; }
        if (!(scene instanceof GameScene)) {
            idleFrame();
            return;
        }
        // Actor.process parks on its thread monitor while the hero owns the turn.
        // Actor.processing() remains true at that boundary.
        if (actorThread == null || !actorThread.isAlive()) {
            actorThread = null;
            Thread[] threads = new Thread[Thread.activeCount() + 8];
            Thread.enumerate(threads);
            for (Thread thread : threads) {
                if (thread != null && "SHPD Actor Thread".equals(thread.getName())) actorThread = thread;
            }
        }
        if (actorThread == null) return;
        synchronized (actorThread) {
            if (actorThread.getState() != Thread.State.WAITING) return;
            Hero hero = Dungeon.hero;
            if (!hero.isAlive() || GameScene.interfaceBlockingHero()) {
                blockedFrame(hero);
            } else if (Actor.processing() && hero.ready && hero.curAction == null
                    && !hero.resting && hero.paralysed == 0 && !hero.sprite.isMoving) {
                readyFrame(hero);
            }
        }
    }

    abstract void awaitInput();
    abstract boolean stopping();
    abstract void idleFrame();
    abstract void readyFrame(Hero hero);
    abstract void blockedFrame(Hero hero);
}
