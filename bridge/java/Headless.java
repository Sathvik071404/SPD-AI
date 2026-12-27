package spdai;

import com.badlogic.gdx.*;
import com.badlogic.gdx.backends.lwjgl3.Lwjgl3Files;
import com.badlogic.gdx.backends.lwjgl3.audio.mock.MockAudio;
import com.badlogic.gdx.graphics.GL20;
import com.badlogic.gdx.utils.GdxNativesLoader;

import java.lang.reflect.Proxy;
import java.util.concurrent.ConcurrentLinkedQueue;

/** A display-free LibGDX host. Game.step still runs the official scenes, actors and callbacks. */
final class Headless {
    // An unpaced frame can press Continue between enable(true) and the loader's phase assignment.
    static void finishLoading() {
        try {
            var field = com.shatteredpixel.shatteredpixeldungeon.scenes.InterlevelScene.class.getDeclaredField("thread");
            field.setAccessible(true);
            Thread loader = (Thread) field.get(null);
            if (loader != null) {
                loader.join(10000);
                if (loader.isAlive()) throw new IllegalStateException("Loader timeout");
            }
        } catch (ReflectiveOperationException | InterruptedException e) {
            throw new IllegalStateException("Loader unavailable", e);
        }
    }

    private final ConcurrentLinkedQueue<Runnable> posted = new ConcurrentLinkedQueue<>();
    private boolean exit;

    private <T> T service(Class<T> type) {
        return type.cast(Proxy.newProxyInstance(type.getClassLoader(), new Class[]{type}, (proxy, method, args) -> {
            switch (method.getName()) {
                case "getType": return Application.ApplicationType.HeadlessDesktop;
                case "getWidth", "getBackBufferWidth": return 960;
                case "getHeight", "getBackBufferHeight": return 600;
                case "getPpiX", "getPpiY": return 96f;
                case "getDensity": return Float.POSITIVE_INFINITY;
                case "getDeltaTime", "getRawDeltaTime": return 0.1f;
                case "getFramesPerSecond": return 60;
                case "getGL20": return Gdx.gl20;
                case "getGraphics": return Gdx.graphics;
                case "getInput": return Gdx.input;
                case "getFiles": return Gdx.files;
                case "getAudio": return Gdx.audio;
                case "glGetString": return "";
                case "postRunnable": posted.add((Runnable)args[0]); return null;
                case "exit": exit = true; return null;
                case "hashCode": return System.identityHashCode(proxy);
                case "equals": return proxy == args[0];
            }
            Class<?> result = method.getReturnType();
            if (result == boolean.class) return false;
            if (result == int.class) return 0;
            if (result == long.class) return 0L;
            if (result == float.class) return 0f;
            return null;
        }));
    }

    void run(WindowsGame game) {
        GdxNativesLoader.load();
        Gdx.files = new Lwjgl3Files();
        Gdx.audio = new MockAudio();
        Gdx.input = service(Input.class);
        Gdx.gl = Gdx.gl20 = service(GL20.class);
        Gdx.graphics = service(Graphics.class);
        Gdx.app = service(Application.class);
        game.create();
        game.resize(960, 600);
        while (!exit && !game.stopping()) {
            game.awaitInput();
            if (game.stopping()) break;
            for (Runnable task; (task = posted.poll()) != null;) task.run();
            game.render();
        }
        com.shatteredpixel.shatteredpixeldungeon.scenes.GameScene.endActorThread();
    }
}
