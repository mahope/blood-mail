package io.github.mahope.bloodmail;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.database.MatrixCursor;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.provider.OpenableColumns;
import android.webkit.MimeTypeMap;
import java.io.File;
import java.io.FileNotFoundException;
import java.io.IOException;
import java.util.Locale;

/**
 * Lets another app read one file that the owner opened, and nothing else. It is not exported, so an app needs a permission for the
 * one address, which the window gives. Only what the library has taken out of a message is in the folder.
 */
public final class FilesProvider extends ContentProvider {
    private static File folder(Context c) { return new File(c.getFilesDir(), "files"); }

    static Uri uri(Context c, File f) {
        try {
            String at = f.getCanonicalPath(), top = folder(c).getCanonicalPath() + "/";
            if (!at.startsWith(top)) return null;
            return new Uri.Builder().scheme("content").authority(c.getPackageName() + ".files").path(at.substring(top.length())).build();
        } catch (IOException e) {
            return null;
        }
    }

    private File file(Uri u) throws FileNotFoundException {
        try {
            File top = folder(getContext()).getCanonicalFile();
            File f = new File(top, String.valueOf(u.getPath())).getCanonicalFile();
            if (f.getPath().startsWith(top.getPath() + "/") && f.isFile()) return f;
        } catch (IOException e) {
            // Told below.
        }
        throw new FileNotFoundException("not a file of a message");
    }

    /** From the end of the name, not from what the sender said it was. An app to be installed is only a file here. */
    static String type(String name) {
        int dot = name.lastIndexOf('.');
        String end = dot < 0 ? "" : name.substring(dot + 1).toLowerCase(Locale.ROOT);
        String t = end.startsWith("apk") ? null : MimeTypeMap.getSingleton().getMimeTypeFromExtension(end);
        return t == null ? "application/octet-stream" : t;
    }

    @Override public boolean onCreate() { return true; }

    @Override public String getType(Uri u) { return type(String.valueOf(u.getLastPathSegment())); }

    @Override public ParcelFileDescriptor openFile(Uri u, String mode) throws FileNotFoundException {
        if (!"r".equals(mode)) throw new FileNotFoundException("only to read");
        return ParcelFileDescriptor.open(file(u), ParcelFileDescriptor.MODE_READ_ONLY);
    }

    @Override public Cursor query(Uri u, String[] columns, String where, String[] values, String order) {
        File f;
        try { f = file(u); } catch (FileNotFoundException e) { return null; }
        MatrixCursor c = new MatrixCursor(new String[] {OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE}, 1);
        c.addRow(new Object[] {f.getName(), f.length()});
        return c;
    }

    @Override public Uri insert(Uri u, ContentValues v) { throw new UnsupportedOperationException(); }
    @Override public int update(Uri u, ContentValues v, String where, String[] values) { throw new UnsupportedOperationException(); }
    @Override public int delete(Uri u, String where, String[] values) { throw new UnsupportedOperationException(); }
}
