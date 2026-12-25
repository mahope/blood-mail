package io.github.mahope.bloodmail;

import android.content.ContentResolver;
import android.content.Context;
import android.net.Uri;
import android.provider.DocumentsContract;
import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

/** Files out of a message, saved where the owner said. */
final class Placed {
    private Placed() {}

    /** False when not all of them are there. */
    static boolean copy(Context c, String[] paths, Uri to) {
        ContentResolver r = c.getContentResolver();
        boolean ok = true;
        for (String path : paths) {
            File f = new File(path);
            Uri at = null;
            try {
                if (paths.length > 1) {
                    Uri folder = DocumentsContract.buildDocumentUriUsingTree(to, DocumentsContract.getTreeDocumentId(to));
                    at = DocumentsContract.createDocument(r, folder, FilesProvider.type(f.getName()), f.getName());
                } else at = to;
                if (at == null) throw new IOException("no place");
                try (InputStream in = new FileInputStream(f); OutputStream out = r.openOutputStream(at, "wt")) {
                    if (out == null) throw new IOException("no place");
                    byte[] part = new byte[64 << 10];
                    for (int n; (n = in.read(part)) > 0; ) out.write(part, 0, n);
                }
            } catch (IOException | RuntimeException e) {
                ok = false;
                remove(r, at);
            }
        }
        return ok;
    }

    /** Half a file is worse than none. */
    private static void remove(ContentResolver r, Uri at) {
        if (at == null) return;
        try {
            DocumentsContract.deleteDocument(r, at);
        } catch (IOException | RuntimeException e) {
            // The owner is told that it was not saved.
        }
    }
}
