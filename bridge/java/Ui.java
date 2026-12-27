package spdai;

import com.shatteredpixel.shatteredpixeldungeon.Dungeon;
import com.shatteredpixel.shatteredpixeldungeon.scenes.CellSelector;
import com.shatteredpixel.shatteredpixeldungeon.scenes.GameScene;
import com.shatteredpixel.shatteredpixeldungeon.ui.Button;
import com.shatteredpixel.shatteredpixeldungeon.ui.StyledButton;
import com.shatteredpixel.shatteredpixeldungeon.ui.Window;
import com.watabou.noosa.Game;
import com.watabou.noosa.Gizmo;
import com.watabou.noosa.Group;
import java.util.ArrayList;
import java.util.List;

/** The release has no public child iterator or button click method. Reflect only these two UI hooks. */
final class Ui {
    private static List<?> members(Group parent) {
        try {
            var field = Group.class.getDeclaredField("members");
            field.setAccessible(true);
            if (field.get(parent) instanceof List<?> list) return list;
        } catch (ReflectiveOperationException e) {
            throw new IllegalStateException();
        }
        throw new IllegalStateException();
    }

    static <T extends Gizmo> List<T> children(Group parent, Class<T> type) {
        var children = new ArrayList<T>();
        for (Object value : members(parent)) {
            if (!type.isInstance(value)) continue;
            T child = type.cast(value);
            if (child.exists && child.alive && child.isVisible() && child.isActive()) children.add(child);
        }
        return children;
    }

    private static Window front() {
        Window front = null;
        for (Object value : members(Game.scene())) {
            if (value instanceof Window window) front = window;
        }
        return front;
    }

    static <W extends Window> W top(Class<W> type) {
        Window front = front();
        if (!type.isInstance(front) || !front.exists || !front.alive || !front.isVisible() || !front.isActive())
            throw new IllegalStateException();
        return type.cast(front);
    }

    static void click(Group parent, String label) {
        StyledButton match = null;
        for (StyledButton button : children(parent, StyledButton.class)) {
            if (!label.equals(button.text())) continue;
            if (match != null) throw new IllegalStateException();
            match = button;
        }
        if (match == null) throw new IllegalStateException();
        click(match);
    }

    static void click(Button button) {
        Window modal = front();
        boolean inFront = modal == null;
        Gizmo owner = button;
        while (owner != Game.scene()) {
            if (owner == null || !owner.exists || !owner.alive || !owner.isVisible() || !owner.isActive())
                throw new IllegalStateException();
            if (owner == modal) inFront = true;
            owner = owner.parent;
        }
        if (!inFront) throw new IllegalStateException();
        try {
            var click = Button.class.getDeclaredMethod("onClick");
            click.setAccessible(true);
            click.invoke(button);
        } catch (ReflectiveOperationException e) {
            throw new IllegalStateException();
        }
    }

    static String cellPrompt() {
        if (!(Game.scene() instanceof GameScene) || GameScene.interfaceBlockingHero()
                || !Dungeon.hero.ready)
            throw new IllegalStateException();
        // The pointer area itself is transparent. Its displayed prompt identifies the active selector.
        for (Object value : members(Game.scene())) {
            if (value instanceof CellSelector selector && selector.exists && selector.isActive()
                    && selector.enabled && selector.listener != null) return selector.listener.prompt();
        }
        throw new IllegalStateException();
    }

    static void target(String expectedPrompt, int cell) {
        if (expectedPrompt == null || expectedPrompt.isBlank() || !expectedPrompt.equals(cellPrompt()))
            throw new IllegalStateException();
        GameScene.handleCell(cell);
    }
}
