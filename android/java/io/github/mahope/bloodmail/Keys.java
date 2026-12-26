package io.github.mahope.bloodmail;

import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Log;
import java.security.Key;
import java.security.KeyStore;
import java.security.KeyStoreException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.UUID;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.spec.GCMParameterSpec;

/**
 * Closes a few bytes with a key that never leaves Android's key store, and opens them again. Only this app on this phone can. It
 * asks the owner for nothing, because mail is fetched while the phone is in a pocket.
 */
final class Keys {
    private static final String STORE = "AndroidKeyStore", NAME = "passwords", TRIAL = "trial";
    /** How many bytes Android puts in front, and how many bits say that nothing was changed. */
    private static final int START = 12, SEAL = 128;
    /** How many keys there can be. The second one is only made when the first one stops working. */
    private static final int MOST = 20;

    private Keys() {}

    /**
     * Called by the library, on any thread: 0 closes, 1 opens, and 2 and 3 do the same with a key that is only for asking whether
     * the store works. Nothing when it did not, and never why: that is for the library to find out.
     */
    @SuppressWarnings("unused")
    static synchronized byte[] through(int what, byte[] in) {
        try {
            KeyStore store = KeyStore.getInstance(STORE);
            store.load(null);
            if (what == 2) return closeTrial(store, in);
            if (what == 3) return open(store.getKey(TRIAL, null), in);
            return what == 1 ? openWithAny(store, in) : closeWithOne(store, in);
        } catch (Exception e) {
            say(e);
            return null;
        } finally {
            // Bytes to close are a key.
            if ((what & 1) == 0) Arrays.fill(in, (byte) 0);
        }
    }

    /** Only what kind of thing it is. */
    private static void say(Exception e) { Log.w("mail", "the key store: " + e.getClass().getSimpleName()); }

    /** Nothing is kept with this key, so another one can always take its place. */
    private static byte[] closeTrial(KeyStore store, byte[] in) throws Exception {
        try {
            Key key = store.getKey(TRIAL, null);
            if (key != null) return close(key, in);
        } catch (Exception e) { say(e); }
        return close(made(TRIAL), in);
    }

    /** What was closed says itself whether it was with this key. */
    private static byte[] openWithAny(KeyStore store, byte[] in) throws Exception {
        for (String name : names(store)) {
            try {
                return open(store.getKey(name, null), in);
            } catch (Exception e) { say(e); }
        }
        return null;
    }

    /**
     * With the first key that closes and opens, or with a new one when the store has just shown that it works. A new one always gets a
     * name that was never used. Android can answer that there is no key of some name when it only failed to look, and making
     * one with that name would take the place of the old one, and of everything that was closed with it.
     */
    private static byte[] closeWithOne(KeyStore store, byte[] in) throws Exception {
        List<String> names = names(store);
        for (String name : names) {
            try {
                byte[] closed = closeAndOpen(store.getKey(name, null), in);
                if (closed != null) return closed;
            } catch (Exception e) { say(e); }
        }
        if (names.size() >= MOST || !works()) return null;
        return closeAndOpen(made(NAME + "-" + UUID.randomUUID()), in);
    }

    private static byte[] closeAndOpen(Key key, byte[] in) throws Exception {
        byte[] closed = close(key, in), again = open(key, closed);
        boolean same = Arrays.equals(in, again);
        Arrays.fill(again, (byte) 0);
        return same ? closed : null;
    }

    /** The keys that there are, as far as the store says. */
    private static List<String> names(KeyStore store) throws Exception {
        List<String> names = new ArrayList<>();
        for (String name : Collections.list(store.aliases())) if (name.startsWith(NAME)) names.add(name);
        Collections.sort(names);
        return names;
    }

    private static boolean works() {
        byte[] some = {1, 2, 3, 4}, closed = through(2, some.clone());
        return closed != null && Arrays.equals(some, through(3, closed));
    }

    private static byte[] close(Key key, byte[] in) throws Exception {
        Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
        // Without a key this is an exception, as below.
        c.init(Cipher.ENCRYPT_MODE, key);
        byte[] closed = c.doFinal(in), start = c.getIV();
        if (start == null || start.length != START) throw new KeyStoreException();
        byte[] out = Arrays.copyOf(start, START + closed.length);
        System.arraycopy(closed, 0, out, START, closed.length);
        return out;
    }

    private static byte[] open(Key key, byte[] in) throws Exception {
        if (key == null || in.length <= START) throw new KeyStoreException();
        Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
        c.init(Cipher.DECRYPT_MODE, key, new GCMParameterSpec(SEAL, in, 0, START));
        return c.doFinal(in, START, in.length - START);
    }

    private static Key made(String name) throws Exception {
        KeyGenerator g = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, STORE);
        g.init(new KeyGenParameterSpec.Builder(name, KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
            .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
            .setKeySize(256)
            .build());
        return g.generateKey();
    }
}
