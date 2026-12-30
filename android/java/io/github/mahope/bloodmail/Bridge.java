package io.github.mahope.bloodmail;

import android.content.Context;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import java.io.File;
import java.nio.charset.StandardCharsets;

/** The way to the library. The store and the network have a thread for as long as the process lives, also without a window. */
final class Bridge {
    /** What the library asks for, and what it is told. The numbers are the same in `app/phone.blood`. */
    static final int WAKE = 1, COPY = 2, BROWSE = 3, PICK = 4, OPEN = 5, TELL = 6, LOOK = 7, SAVE = 8, STOPPED = 9, SIZE = 10, VEIL = 12;
    static final int SAYS_LOOK = 1, SAYS_CLOCK = 2, SAYS_NEWS = 3, SAYS_FILES = 4, SAYS_LEAVES = 5, SAYS_STOPPED = 6;

    /** What was pressed on the home screen. The number is the same in `app/widget.blood`. */
    static final int SAYS_PRESSED = 8;

    /** What stands in the notification, for `tidings`. The numbers are the same in `main.blood`. */
    static final int NONE_STANDS = 0, STANDS = 1, SEEN = 2;

    static final Handler main = new Handler(Looper.getMainLooper());
    /** After so many times in a row it is more than a hiccup. */
    private static final int DEAF = 5;
    private static boolean started;
    private static Context app;
    /** The window on the screen, if there is one. Only the main thread uses it. */
    static MailActivity window;
    /** Files the owner picked, while no window can take them. Only the main thread uses it. */
    private static final StringBuilder picked = new StringBuilder();
    /** What was pressed on the home screen last, while no window can take it. Only the main thread uses it. */
    private static String pressed = "";
    /** The thread that has the store is gone, or the one that draws cannot go on. Nothing is saved any more. */
    static volatile boolean stopped;

    private Bridge() {}

    private static native boolean begin();
    private static native void work(byte[] folder);
    private static native boolean waitForNews();
    private static native void carry();
    private static native byte[] tidings(byte[] folder, byte[] kept, int how);
    private static native byte[] widget(byte[] folder, int shows);
    private static native long archive(byte[] folder, long message, long seal);

    static synchronized void start(Context c) {
        if (started) return;
        System.loadLibrary("bloodmail");
        if (!begin()) throw new IllegalStateException("the library did not begin");
        started = true;
        app = c.getApplicationContext();
        Picked.forget(new File(c.getFilesDir(), "files"));
        byte[] folder = folder(c);
        thread("mail", () -> {
            try { work(folder); } finally { main.post(Bridge::stop); }
        });
        thread("news", () -> {
            int failed = 0;
            while (true) {
                failed = waitForNews() ? 0 : failed + 1;
                // Also when it could not wait, because something can have come all the same.
                main.post(Bridge::news);
                // It waits an hour for nothing. When it cannot wait at all, this keeps it from running in circles.
                if (failed > 0) pause();
                if (failed == DEAF) main.post(Bridge::deaf);
            }
        });
    }

    private static void pause() {
        try { Thread.sleep(1000); } catch (InterruptedException e) { Log.w("mail", "woken"); }
    }

    private static void thread(String name, Runnable r) {
        // The parser goes as deep as a hostile mail lets it, up to its own limit, so it has the same room as elsewhere.
        Thread t = new Thread(null, r, name, 8L << 20);
        t.setDaemon(true);
        t.start();
    }

    /** What there is to tell, or nothing when that is not known. It can take a minute, so never on the main thread. */
    static String tidings(Context c, String kept, int how) {
        if (stopped) return "";
        byte[] said = tidings(folder(c), kept.getBytes(StandardCharsets.UTF_8), how);
        return said == null ? "" : new String(said, StandardCharsets.UTF_8);
    }

    /** What the home screen shows, or nothing when that is not known. It can take some seconds, so never on the main thread. */
    static String widget(Context c, int shows) {
        if (stopped) return "";
        byte[] said = widget(folder(c), shows);
        return said == null ? "" : new String(said, StandardCharsets.UTF_8);
    }

    /** Archives what was shown there. Gives the number that undoes it, or 0 when nothing was done. Never on the main thread. */
    static long archive(Context c, long message, long seal) { return stopped ? 0 : archive(folder(c), message, seal); }

    private static byte[] folder(Context c) { return c.getFilesDir().getPath().getBytes(StandardCharsets.UTF_8); }

    static void news() {
        if (window != null) window.say(SAYS_NEWS, "");
        // The owner has left, and the last words can still be on their way to the store.
        else if (!stopped) carry();
    }

    /** It cannot wait for news any more, and goes on trying. A window on the screen asks every second by itself, so then nothing is late. */
    private static void deaf() {
        Log.w("mail", "cannot wait for news");
        if (window == null || !window.isShown()) News.stopped(app);
    }

    /** There is no way back but to begin again, and the owner decides when. The next window says it when there is none now. */
    private static void stop() {
        if (stopped) return;
        stopped = true;
        // Android can end this program before a window has said it.
        News.stopped(app);
        if (window != null) window.stopped();
    }

    /** The window can be gone when the files are here, and then the next one gets them. */
    static void picked(String paths) {
        picked.append(picked.length() > 0 ? "\n" : "").append(paths);
        hand();
    }

    static void pressed(String text) {
        pressed = text;
        hand();
    }

    static void hand() {
        if (window != null && !pressed.isEmpty()) {
            window.say(SAYS_PRESSED, pressed);
            pressed = "";
        }
        if (window == null || picked.length() == 0) return;
        window.say(SAYS_FILES, picked.toString());
        picked.setLength(0);
    }

    /** Called by the library, on the thread that draws. */
    @SuppressWarnings("unused")
    private static void order(int what, byte[] data) {
        if (what == STOPPED) {
            main.post(Bridge::stop);
            return;
        }
        String text = new String(data, StandardCharsets.UTF_8);
        main.post(() -> { if (window != null) window.order(what, text); });
    }
}
