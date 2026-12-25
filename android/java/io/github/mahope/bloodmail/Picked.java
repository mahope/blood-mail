package io.github.mahope.bloodmail;

import android.content.Context;
import android.database.Cursor;
import android.net.Uri;
import android.provider.OpenableColumns;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.UUID;

/** A file the owner picked to send. Another app has it, so the library gets a copy, and the store takes its own from that. */
final class Picked {
    /** More than any server takes in one message. */
    private static final long MOST = 100L << 20;
    private static final long DAY_MS = 24L * 60 * 60 * 1000;

    private Picked() {}

    static File copy(Context c, Uri from) {
        File all = new File(c.getCacheDir(), "picked");
        forget(all);
        File own = new File(all, UUID.randomUUID().toString());
        File to = new File(own, name(c, from));
        // Only what another app hands out is read, never a path of our own.
        if (!"content".equals(from.getScheme()) || !own.mkdirs()) return null;
        try (InputStream in = c.getContentResolver().openInputStream(from); OutputStream out = new FileOutputStream(to)) {
            if (in == null) return null;
            byte[] part = new byte[64 << 10];
            long size = 0;
            for (int n; (n = in.read(part)) > 0; ) {
                size += n;
                if (size > MOST) throw new IOException("too large");
                out.write(part, 0, n);
            }
            return to;
        } catch (IOException | RuntimeException e) {
            to.delete();
            own.delete();
            return null;
        }
    }

    /** The name is what another app says it is, so it can have anything in it. */
    static String name(Context c, Uri from) {
        String said = null;
        try (Cursor r = c.getContentResolver().query(from, new String[] {OpenableColumns.DISPLAY_NAME}, null, null, null)) {
            if (r != null && r.moveToFirst()) said = r.getString(0);
        } catch (RuntimeException e) {
            said = null;
        }
        return clean(said);
    }

    static String clean(String said) {
        if (said == null) return "file";
        String s = said.replaceAll("[\\p{Cntrl}\\p{Cf}/\\\\]", "_").trim();
        while (s.startsWith(".")) s = s.substring(1);
        while (s.getBytes(java.nio.charset.StandardCharsets.UTF_8).length > 180) s = s.substring(s.offsetByCodePoints(0, 1));
        return s.isEmpty() ? "file" : s;
    }

    /** Each file has a folder of its own, and is not needed after a day. */
    static void forget(File all) {
        File[] old = all.listFiles();
        if (old == null) return;
        for (File d : old) {
            if (System.currentTimeMillis() - d.lastModified() < DAY_MS) continue;
            File[] in = d.listFiles();
            if (in != null) for (File f : in) f.delete();
            d.delete();
        }
    }
}
