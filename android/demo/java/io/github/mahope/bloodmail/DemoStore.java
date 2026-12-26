package io.github.mahope.bloodmail;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.net.Uri;
import android.system.ErrnoException;
import android.system.Os;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;

/**
 * Only in the demo: puts the store with invented mail where the app keeps its own, once. It gives nothing to anybody. It is a provider because
 * Android starts those before the window, so the app itself has no part in this and does not know of it.
 */
public final class DemoStore extends ContentProvider {
    @Override public boolean onCreate() {
        Context c = getContext();
        File own = new File(c.getFilesDir(), "own"), store = new File(own, "mail.db"), part = new File(own, "mail.db.part");
        if (store.exists()) return true;
        try {
            if (!own.isDirectory()) Os.mkdir(own.getPath(), 0700);
            try (InputStream in = c.getAssets().open("demo.db"); FileOutputStream out = new FileOutputStream(part)) {
                Os.chmod(part.getPath(), 0600);
                byte[] some = new byte[65536];
                for (int n; (n = in.read(some)) > 0; ) out.write(some, 0, n);
                out.getFD().sync();
            }
            Os.rename(part.getPath(), store.getPath());
        } catch (IOException | ErrnoException e) {
            throw new IllegalStateException("the invented mail could not be put in place", e);
        }
        return true;
    }

    @Override public Cursor query(Uri u, String[] a, String b, String[] c, String d) { return null; }
    @Override public String getType(Uri u) { return null; }
    @Override public Uri insert(Uri u, ContentValues v) { return null; }
    @Override public int delete(Uri u, String a, String[] b) { return 0; }
    @Override public int update(Uri u, ContentValues v, String a, String[] b) { return 0; }
}
