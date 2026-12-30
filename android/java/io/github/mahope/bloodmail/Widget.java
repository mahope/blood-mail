package io.github.mahope.bloodmail;

import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Typeface;
import android.net.Uri;
import android.os.Bundle;
import android.text.SpannableString;
import android.text.Spanned;
import android.text.style.StyleSpan;
import android.util.Log;
import android.view.View;
import android.widget.RemoteViews;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * The inbox on the home screen. There is none until the owner puts it there and chooses what others can read on it. The library says what stands there,
 * and leaves out what was not chosen, so it is never here. A press is about one message, by its number and by a seal of what was shown.
 *
 * <p>No other app can send anything to this, and what the home screen is given to press on cannot be changed by it. Nothing that the owner writes goes
 * through here, and nothing here waits for a window or ends the program.
 */
public final class Widget extends AppWidgetProvider {
    /** What it shows. The numbers are the same in `app/widget.blood`. */
    static final int COUNT = 0, WHO = 1, ALL = 2;
    static final String MESSAGE = "message", SEAL = "seal";
    private static final String ARCHIVE = "io.github.mahope.bloodmail.ARCHIVE", SHOWS = "shows ", UNDO = "undo";
    /** As high as they are in the layouts, in dp. */
    private static final int HEAD = 48, ROW = 56, MOST = 8;
    /** So many are offered to be undone, the last ones. */
    private static final int KEPT = 20;
    /** What the owner did right before leaving is in the store by then. */
    private static final long SOON_MS = 1500;

    /** One at a time, so what was asked for last is what stands there. The library can go deep, and has the same room as elsewhere. */
    private static final ExecutorService asking = Executors.newSingleThreadExecutor(r -> new Thread(null, r, "widget", 8L << 20));

    @Override public void onReceive(Context c, Intent i) {
        if (ARCHIVE.equals(i.getAction())) archive(c.getApplicationContext(), i.getLongExtra(MESSAGE, 0), i.getLongExtra(SEAL, 0));
        else super.onReceive(c, i);
    }

    @Override public void onUpdate(Context c, AppWidgetManager to, int[] ids) { draw(c); }

    @Override public void onAppWidgetOptionsChanged(Context c, AppWidgetManager to, int id, Bundle size) { draw(c); }

    @Override public void onDeleted(Context c, int[] ids) {
        SharedPreferences.Editor e = kept(c).edit();
        for (int id : ids) e.remove(SHOWS + id);
        e.apply();
    }

    private void draw(Context c) {
        PendingResult wait = goAsync();
        refresh(c, wait::finish);
    }

    private void archive(Context c, long message, long seal) {
        PendingResult wait = goAsync();
        Bridge.start(c);
        asking.execute(() -> {
            try {
                long undo = Bridge.archive(c, message, seal);
                if (undo > 0) keep(c, undo);
            } catch (RuntimeException e) {
                Log.w("mail", "widget: " + e.getClass().getSimpleName());
            } finally {
                // Also when nothing was done, because then something else is there now.
                refresh(c, wait::finish);
            }
        });
    }

    private static SharedPreferences kept(Context c) { return c.getSharedPreferences("widget", Context.MODE_PRIVATE); }

    static void choose(Context c, int id, int shows) { kept(c).edit().putInt(SHOWS + id, shows).apply(); }

    static int shows(Context c, int id) { return kept(c).getInt(SHOWS + id, COUNT); }

    static boolean isOurs(Context c, int id) {
        for (int one : all(c)) if (one == id) return true;
        return false;
    }

    private static int[] all(Context c) {
        AppWidgetManager to = c.getSystemService(AppWidgetManager.class);
        return to == null ? new int[0] : to.getAppWidgetIds(new ComponentName(c, Widget.class));
    }

    /** What the app offers to undo the next time it is open. It is on the disk at once, because the program can end right after. */
    private static void keep(Context c, long undo) {
        String[] before = kept(c).getString(UNDO, "").split(" ");
        StringBuilder now = new StringBuilder();
        for (int i = Math.max(0, before.length - KEPT + 1); i < before.length; i++) if (!before[i].isEmpty()) now.append(before[i]).append(' ');
        kept(c).edit().putString(UNDO, now.append(undo).toString()).commit();
    }

    /** What was archived here since the app was open, for the library, or nothing. It is told once. */
    static String toUndo(Context c) {
        String all = kept(c).getString(UNDO, "");
        if (!all.isEmpty()) kept(c).edit().remove(UNDO).apply();
        return all.isEmpty() ? "" : "undo " + all;
    }

    /** The owner has left the app. */
    static void soon(Context c) { Bridge.main.postDelayed(() -> refresh(c, () -> {}), SOON_MS); }

    /** Draws all of them again. `last` is run in any case, on any thread. Without one on the home screen nothing is asked for. */
    static void refresh(Context c, Runnable last) {
        int[] ids = all(c);
        if (ids.length == 0) {
            last.run();
            return;
        }
        Bridge.start(c);
        asking.execute(() -> {
            try {
                AppWidgetManager to = c.getSystemService(AppWidgetManager.class);
                String[] said = new String[ALL + 1];
                for (int id : all(c)) {
                    int shows = Math.max(COUNT, Math.min(ALL, shows(c, id)));
                    if (said[shows] == null) said[shows] = Bridge.widget(c, shows);
                    // What could not be asked now is not gone. What cannot be asked any more must not look as if it could.
                    if (!said[shows].isEmpty()) to.updateAppWidget(id, made(c, said[shows].split("\n", -1), room(to, id)));
                    else if (Bridge.stopped) to.updateAppWidget(id, head(c, c.getString(R.string.widget_open)));
                }
            } catch (RuntimeException e) {
                Log.w("mail", "widget: " + e.getClass().getSimpleName());
            } finally {
                last.run();
            }
        });
    }

    /** How many lines there is room for. */
    private static int room(AppWidgetManager to, int id) {
        int high = to.getAppWidgetOptions(id).getInt(AppWidgetManager.OPTION_APPWIDGET_MIN_HEIGHT, HEAD + 3 * ROW);
        return Math.max(0, Math.min(MOST, (high - HEAD) / ROW));
    }

    private static RemoteViews head(Context c, String text) {
        RemoteViews v = new RemoteViews(c.getPackageName(), R.layout.widget);
        v.setTextViewText(R.id.count, text);
        v.setOnClickPendingIntent(R.id.head, PendingIntent.getActivity(c, 0, new Intent(c, MailActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK), PendingIntent.FLAG_IMMUTABLE));
        v.removeAllViews(R.id.rows);
        return v;
    }

    /** `lines` are as `widget_text` in `app/widget.blood` writes them. */
    private static RemoteViews made(Context c, String[] lines, int room) {
        RemoteViews v = head(c, lines[0].equals("0") ? c.getString(R.string.none_unread) : c.getString(R.string.unread, lines[0]));
        for (int i = 1, n = 0; i + 2 < lines.length && n < room; i += 3, n++) {
            String[] about = lines[i].split(" ");
            v.addView(R.id.rows, row(c, Long.parseLong(about[0]), Long.parseLong(about[1]), about[2].equals("1"), about[3].equals("1"), lines[i + 1], lines[i + 2]));
        }
        return v;
    }

    private static RemoteViews row(Context c, long message, long seal, boolean unread, boolean code, String who, String what) {
        RemoteViews v = new RemoteViews(c.getPackageName(), R.layout.widget_row);
        SpannableString name = new SpannableString(who);
        if (unread) name.setSpan(new StyleSpan(Typeface.BOLD), 0, name.length(), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        v.setTextViewText(R.id.who, name);
        String about = code ? c.getString(R.string.has_code) : what;
        v.setTextViewText(R.id.what, about);
        v.setViewVisibility(R.id.what, about.isEmpty() ? View.GONE : View.VISIBLE);
        v.setContentDescription(R.id.archive, c.getString(R.string.archive_from, who));
        // Each has an address of its own, because Android takes two that differ only in what they carry for the same one.
        Uri its = Uri.parse("message:" + message + "/" + seal);
        Intent open = new Intent(c, Opens.class).setData(its).putExtra(MESSAGE, message).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        v.setOnClickPendingIntent(R.id.row, PendingIntent.getActivity(c, 0, open, PendingIntent.FLAG_IMMUTABLE));
        Intent away = new Intent(c, Widget.class).setAction(ARCHIVE).setData(its).putExtra(MESSAGE, message).putExtra(SEAL, seal);
        v.setOnClickPendingIntent(R.id.archive, PendingIntent.getBroadcast(c, 0, away, PendingIntent.FLAG_IMMUTABLE));
        return v;
    }
}
