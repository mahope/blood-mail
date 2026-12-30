package io.github.mahope.bloodmail;

import android.Manifest;
import android.app.Activity;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.job.JobInfo;
import android.app.job.JobParameters;
import android.app.job.JobScheduler;
import android.app.job.JobService;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.os.Build;
import android.service.notification.StatusBarNotification;
import android.util.Log;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * Android starts this about every fifteen minutes while there is a network, also when the app is closed. The library asks the servers and
 * says what there is to tell. Here it is only shown, and the mark for the next time is kept.
 */
public final class News extends JobService {
    private static final int JOB = 1, SHOWN = 1;
    private static final long EVERY_MS = 15 * 60 * 1000;
    private static final String CHANNEL = "mail", MARK = "mark", ACCOUNTS = "accounts", ASKED = "asked", STOPPED = "stopped";
    /** Asking can take a minute, and an owner who leaves meanwhile does not wait for it. */
    private static final ExecutorService asking = own("tidings"), leaving = own("seen");
    /** Goes up each time the owner comes or goes. What was found out before that is old, and is not kept. Only the main thread uses it. */
    private static int visits;
    /** The app is on the screen. */
    private static boolean here;
    /** How many visits are not written down yet. Until then the mark is older than what the owner has seen. */
    private static int seeing;

    private static ExecutorService own(String name) { return Executors.newSingleThreadExecutor(r -> new Thread(null, r, name, 8L << 20)); }

    @Override public boolean onStartJob(JobParameters job) {
        Context c = getApplicationContext();
        if (seeing > 0) {
            // Android tries again in a while.
            jobFinished(job, true);
            return true;
        }
        Bridge.start(c);
        int how = stands(c.getSystemService(NotificationManager.class)) ? Bridge.STANDS : Bridge.NONE_STANDS;
        // The home screen has what was just fetched, before Android lets the phone sleep again.
        ask(c, how, asking, lines -> tell(c, lines), () -> Widget.refresh(c, () -> Bridge.main.post(() -> {
            jobFinished(job, false);
            // The part that has the store is gone, and nobody has written anything here that could be lost. Android starts it again.
            if (Bridge.stopped && visits == 0) Runtime.getRuntime().exit(0);
        })));
        return true;
    }

    private interface Told { void take(String[] lines); }

    /** Asks the library on a thread of its own, and goes on with the lines on the main one, unless the owner has the app open or came or went meanwhile. */
    private static void ask(Context c, int how, ExecutorService on, Told then, Runnable last) {
        int before = visits;
        String mark = kept(c).getString(MARK, "");
        on.execute(() -> {
            String said = "";
            try {
                said = Bridge.tidings(c, mark, how);
            } catch (RuntimeException e) {
                Log.w("mail", "news: " + e.getClass().getSimpleName());
            }
            String[] lines = said.split("\n", -1);
            Bridge.main.post(() -> {
                try {
                    if (visits == before && !here && lines.length > 1) {
                        kept(c).edit().putString(MARK, lines[1]).putInt(ACCOUNTS, Integer.parseInt(lines[0].split(" ")[0])).apply();
                        then.take(lines);
                    }
                } finally {
                    last.run();
                }
            });
        });
    }

    /** What is on its way goes on for as long as Android lets the program run. The next time begins anew. */
    @Override public boolean onStopJob(JobParameters job) { return false; }

    /** An app that may not use the network has no news to wait for. */
    private static boolean may(Context c) { return c.checkSelfPermission(Manifest.permission.INTERNET) == PackageManager.PERMISSION_GRANTED; }

    private static SharedPreferences kept(Context c) { return c.getSharedPreferences("news", Context.MODE_PRIVATE); }

    /**
     * Something ended that should not have. The next window says so, also in a program that was started since. It is on the disk at
     * once, because this program can end right after.
     */
    static void stopped(Context c) { kept(c).edit().putBoolean(STOPPED, true).commit(); }

    static boolean hasStopped(Context c) { return kept(c).getBoolean(STOPPED, false); }

    static void stopIsTold(Context c) { if (hasStopped(c)) kept(c).edit().remove(STOPPED).commit(); }

    /** The app is on the screen. The owner sees for themselves what there is, and is asked once whether to be told when it is closed. */
    static void opened(Activity a) {
        if (!may(a)) return;
        visits++;
        here = true;
        a.getSystemService(NotificationManager.class).cancel(SHOWN);
        JobScheduler jobs = a.getSystemService(JobScheduler.class);
        if (jobs.getPendingJob(JOB) == null) {
            jobs.schedule(new JobInfo.Builder(JOB, new ComponentName(a, News.class)).setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)
                .setPeriodic(EVERY_MS).setPersisted(true).build());
        }
        // Not before there is an account, because nobody knows yet what it is about.
        if (Build.VERSION.SDK_INT < 33 || kept(a).getInt(ACCOUNTS, 0) == 0 || kept(a).getBoolean(ASKED, false)) return;
        if (a.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED) return;
        a.requestPermissions(new String[] {Manifest.permission.POST_NOTIFICATIONS}, 0);
    }

    /** Whoever left the question without an answer is asked again the next time. */
    static void answered(Context c, int[] answers) {
        if (answers.length > 0) kept(c).edit().putBoolean(ASKED, true).apply();
    }

    /** The owner has left, and has seen what is in the list now. */
    static void left(Context c) {
        if (!may(c)) return;
        visits++;
        here = false;
        seeing++;
        ask(c, Bridge.SEEN, leaving, lines -> {}, () -> seeing--);
    }

    private static void tell(Context c, String[] lines) {
        NotificationManager to = c.getSystemService(NotificationManager.class);
        String[] many = lines[0].split(" ");
        int fresh = Integer.parseInt(many[1]), all = Integer.parseInt(many[2]);
        if (all == 0) to.cancel(SHOWN);
        else if (fresh > 0 || stands(to)) to.notify(SHOWN, made(c, lines, all, fresh > 0));
    }

    private static boolean stands(NotificationManager to) {
        for (StatusBarNotification n : to.getActiveNotifications()) if (n.getId() == SHOWN) return true;
        return false;
    }

    private static Notification made(Context c, String[] lines, int all, boolean loud) {
        c.getSystemService(NotificationManager.class).createNotificationChannel(new NotificationChannel(CHANNEL, c.getString(R.string.new_mail), NotificationManager.IMPORTANCE_DEFAULT));
        String title = c.getResources().getQuantityString(R.plurals.new_messages, all, all);
        PendingIntent open = PendingIntent.getActivity(c, 0, new Intent(c, MailActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK), PendingIntent.FLAG_IMMUTABLE);
        Notification.Builder n = plain(c, title, open);
        Notification closed = plain(c, title, open).build();
        if (all == 1 && lines.length > 3) {
            n.setContentTitle(lines[2]).setContentText(lines[3]);
        } else {
            Notification.InboxStyle list = new Notification.InboxStyle();
            int named = 0;
            for (int i = 2; i + 1 < lines.length; i += 2, named++) list.addLine(lines[i] + "  " + lines[i + 1]);
            if (all > named) list.setSummaryText(c.getString(R.string.more, all - named));
            if (named > 0) n.setContentText(lines[2] + "  " + lines[3]);
            n.setStyle(list);
        }
        // On a locked screen that hides what is private, only how many there are.
        return n.setVisibility(Notification.VISIBILITY_PRIVATE).setPublicVersion(closed).setOnlyAlertOnce(!loud).build();
    }

    private static Notification.Builder plain(Context c, String title, PendingIntent open) {
        return new Notification.Builder(c, CHANNEL).setSmallIcon(R.drawable.small).setColor(0xFFC8102E).setContentTitle(title).setContentIntent(open)
            .setAutoCancel(true).setCategory(Notification.CATEGORY_EMAIL);
    }
}
