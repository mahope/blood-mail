package io.github.mahope.bloodmail;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.res.Configuration;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.View;
import android.view.WindowManager;
import android.view.WindowInsetsController;
import android.widget.Toast;
import java.io.File;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.bloodlang.ui.BloodView;

/** The one window. The library draws all of it. This only carries news in, and does what only Android can do. */
public final class MailActivity extends Activity {
    private static final int PICKED = 1, PLACED = 2;
    private static final String SAVES = "saves", REFUSED = "refused", SIZE = "size";
    private static final ExecutorService files = Executors.newSingleThreadExecutor();

    private final Handler clock = new Handler(Looper.getMainLooper());
    private BloodView view;
    private boolean attached, shown, told;
    /** Files that wait for the owner to say where they are to be saved. */
    private String saves;
    /** Others came while that was asked. They are not saved, and the owner has not heard it yet. The next window can be the one that says it. */
    private static boolean refused;
    /** Says that something had stopped while nobody saw it. */
    private AlertDialog past;
    /** How large this window draws everything, in percent. */
    private int zoom;

    /** Everything the library draws follows the density. It cannot be changed in a window that is there, so another one is made. */
    @Override protected void attachBaseContext(Context base) {
        super.attachBaseContext(base);
        zoom = size(base).getInt(SIZE, 100);
        if (zoom == 100) return;
        Configuration larger = new Configuration();
        // 0 is that nothing is said about it, so the size of the text that the owner has asked Android for is still known.
        larger.fontScale = 0;
        larger.densityDpi = Math.round(base.getResources().getConfiguration().densityDpi * zoom / 100f);
        applyOverrideConfiguration(larger);
    }

    private static SharedPreferences size(Context c) { return c.getSharedPreferences(SIZE, MODE_PRIVATE); }

    @Override protected void onCreate(Bundle kept) {
        super.onCreate(kept);
        if (kept != null) {
            saves = kept.getString(SAVES);
            refused |= kept.getBoolean(REFUSED);
        }
        // The view calls the library from its own thread as soon as it is attached.
        Bridge.start(getApplicationContext());
        if (Build.VERSION.SDK_INT >= 30) getWindow().setDecorFitsSystemWindows(false);
        view = new BloodView(this, BloodView.Blending.SRGB);
        view.setId(R.id.blood);
        if (Build.VERSION.SDK_INT < 30) {
            view.setSystemUiVisibility(View.SYSTEM_UI_FLAG_LAYOUT_STABLE | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN);
        }
        view.addOnAttachStateChangeListener(new View.OnAttachStateChangeListener() {
            @Override public void onViewAttachedToWindow(View v) { attached = true; begin(); }
            @Override public void onViewDetachedFromWindow(View v) { attached = false; }
        });
        // Mail is not for the helper that fills in forms.
        getWindow().getDecorView().setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS);
        setContentView(view);
    }

    @Override protected void onResume() {
        super.onResume();
        shown = true;
        begin();
        refuse();
        News.opened(this);
    }

    @Override protected void onPause() {
        shown = told = false;
        clock.removeCallbacksAndMessages(null);
        // After this Android can end the process without asking.
        if (attached) say(Bridge.SAYS_LEAVES, "");
        News.left(getApplicationContext());
        Widget.soon(getApplicationContext());
        super.onPause();
    }

    @Override protected void onDestroy() {
        if (Bridge.window == this) {
            Bridge.window = null;
            Bridge.main.post(Bridge::news);
        }
        super.onDestroy();
    }

    @Override protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        if (saves != null) out.putString(SAVES, saves);
        out.putBoolean(REFUSED, refused);
    }

    @Override public void onConfigurationChanged(Configuration now) {
        super.onConfigurationChanged(now);
        if (attached) say(Bridge.SAYS_LOOK, dark() ? "1" : "0");
    }

    private boolean dark() { return (getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK) == Configuration.UI_MODE_NIGHT_YES; }

    private void begin() {
        if (!attached) return;
        Bridge.window = this;
        say(Bridge.SAYS_LOOK, dark() ? "1" : "0");
        Bridge.hand();
        if (!shown) return;
        if (Bridge.stopped) stopped();
        else if (past == null && News.hasStopped(this)) past();
        String undo = Widget.toUndo(this);
        if (!undo.isEmpty()) say(Bridge.SAYS_PRESSED, undo);
        clock.removeCallbacksAndMessages(null);
        clock.post(new Runnable() {
            @Override public void run() {
                say(Bridge.SAYS_CLOCK, "");
                clock.postDelayed(this, 1000);
            }
        });
    }

    boolean isShown() { return shown; }

    void say(int what, String data) { view.postEvent(what, data.getBytes(java.nio.charset.StandardCharsets.UTF_8)); }

    void order(int what, String data) {
        switch (what) {
            case Bridge.WAKE:
                view.postDelayed(() -> say(Bridge.SAYS_NEWS, ""), Math.max(0, Long.parseLong(data)));
                break;
            case Bridge.COPY:
                getSystemService(ClipboardManager.class).setPrimaryClip(ClipData.newPlainText(getString(R.string.name), data));
                break;
            case Bridge.BROWSE:
                browse(Uri.parse(data));
                break;
            case Bridge.PICK:
                pick();
                break;
            case Bridge.OPEN:
                open(new File(data));
                break;
            case Bridge.SAVE:
                save(data);
                break;
            case Bridge.TELL:
                view.announceForAccessibility(data);
                break;
            case Bridge.LOOK:
                bars(data.equals("1"));
                break;
            case Bridge.VEIL:
                if (data.equals("1")) getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
                else getWindow().clearFlags(WindowManager.LayoutParams.FLAG_SECURE);
                break;
            case Bridge.SIZE:
                resize(Integer.parseInt(data));
                break;
            default:
        }
    }

    /** The library decides it and keeps it with the store. It is kept here too, because a window needs it before the library is asked. */
    private void resize(int percent) {
        if (percent == zoom || isFinishing() || isDestroyed()) return;
        size(this).edit().putInt(SIZE, percent).apply();
        recreate();
    }

    /** The bars of the system have to be read on what the app draws, which can be dark when the system is not. */
    private void bars(boolean dark) {
        view.setDarkStatusBarIcons(!dark);
        if (Build.VERSION.SDK_INT >= 30) {
            WindowInsetsController c = getWindow().getInsetsController();
            int mask = WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;
            if (c != null) c.setSystemBarsAppearance(dark ? 0 : mask, mask);
        }
        getWindow().getDecorView().setBackgroundColor(dark ? 0xFF1B1E24 : 0xFFFDFDFE);
    }

    /** The app has shown the whole address and the owner has said yes. Only a page on the web is opened, never another app's own door. */
    private void browse(Uri to) {
        String scheme = to.getScheme() == null ? "" : to.getScheme().toLowerCase(java.util.Locale.ROOT);
        if (!scheme.equals("https") && !scheme.equals("http")) return;
        go(new Intent(Intent.ACTION_VIEW, to).addCategory(Intent.CATEGORY_BROWSABLE));
    }

    private void open(File f) {
        Uri at = FilesProvider.uri(this, f);
        if (at == null) return;
        Intent i = new Intent(Intent.ACTION_VIEW).setDataAndType(at, FilesProvider.type(f.getName())).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        go(Intent.createChooser(i, f.getName()));
    }

    private void go(Intent i) {
        try {
            startActivity(i);
        } catch (ActivityNotFoundException | SecurityException e) {
            Toast.makeText(this, R.string.no_app, Toast.LENGTH_LONG).show();
        }
    }

    private void pick() {
        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*").putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true);
        try {
            startActivityForResult(i, PICKED);
        } catch (ActivityNotFoundException e) {
            Toast.makeText(this, R.string.no_app, Toast.LENGTH_LONG).show();
        }
    }

    /** The owner chooses a place for one file, or a folder for several. The app sees nothing else there. */
    private void save(String paths) {
        // Android asks one question at a time, and the answer to it is about the files that were first.
        if (saves != null) {
            refused = true;
            refuse();
            return;
        }
        String[] all = paths.split("\n");
        String name = new File(all[0]).getName();
        Intent i = all.length > 1 ? new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE)
            : new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType(FilesProvider.type(name)).putExtra(Intent.EXTRA_TITLE, name);
        try {
            startActivityForResult(i, PLACED);
            saves = paths;
        } catch (ActivityNotFoundException e) {
            Toast.makeText(this, R.string.no_app, Toast.LENGTH_LONG).show();
        }
    }

    /** Told when this window is in front, because Android can leave out what an app says from behind another one. */
    private void refuse() {
        if (!shown || !refused) return;
        refused = false;
        Toast.makeText(this, R.string.not_asked, Toast.LENGTH_LONG).show();
    }

    private void placed(int result, Intent i) {
        String paths = saves;
        saves = null;
        if (paths == null || result != RESULT_OK || i == null || i.getData() == null) return;
        Context c = getApplicationContext();
        files.execute(() -> {
            boolean ok = Placed.copy(c, paths.split("\n"), i.getData());
            Bridge.main.post(() -> Toast.makeText(c, ok ? R.string.saved : R.string.not_saved, Toast.LENGTH_LONG).show());
        });
    }

    /** The part that has the store has ended. Said in a window of the system, because the app can be what does not answer. */
    void stopped() {
        say(Bridge.SAYS_STOPPED, "");
        if (!shown || told) return;
        told = true;
        // Now the owner hears it, so it is not told once more after the next start.
        News.stopIsTold(this);
        new AlertDialog.Builder(this).setTitle(R.string.stopped).setMessage(R.string.stopped_why).setCancelable(false)
            .setPositiveButton(R.string.again, (d, n) -> {
                startActivity(new Intent(this, MailActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TASK));
                Runtime.getRuntime().exit(0);
            }).setNegativeButton(R.string.not_now, null).show();
    }

    /** Something stopped while there was no window. In a new program it has begun again, in the same one maybe not. It is told until the owner has pressed. */
    private void past() {
        past = new AlertDialog.Builder(this).setTitle(R.string.had_stopped).setMessage(R.string.had_stopped_why).setCancelable(false)
            .setPositiveButton(android.R.string.ok, (d, n) -> {
                News.stopIsTold(this);
                past = null;
            }).show();
    }

    @Override public void onRequestPermissionsResult(int code, String[] what, int[] answers) {
        super.onRequestPermissionsResult(code, what, answers);
        News.answered(this, answers);
    }

    @Override protected void onActivityResult(int code, int result, Intent i) {
        super.onActivityResult(code, result, i);
        if (code == PLACED) placed(result, i);
        if (code != PICKED || result != RESULT_OK || i == null) return;
        List<Uri> all = new ArrayList<>();
        ClipData many = i.getClipData();
        if (many != null) for (int n = 0; n < many.getItemCount(); n++) all.add(many.getItemAt(n).getUri());
        else if (i.getData() != null) all.add(i.getData());
        Context c = getApplicationContext();
        files.execute(() -> {
            StringBuilder paths = new StringBuilder();
            boolean lost = false;
            for (Uri u : all) {
                File f = Picked.copy(c, u);
                if (f == null) lost = true;
                else paths.append(paths.length() > 0 ? "\n" : "").append(f.getPath());
            }
            boolean some = lost;
            Bridge.main.post(() -> {
                if (some) Toast.makeText(c, R.string.not_read, Toast.LENGTH_LONG).show();
                if (paths.length() > 0) Bridge.picked(paths.toString());
            });
        });
    }
}
