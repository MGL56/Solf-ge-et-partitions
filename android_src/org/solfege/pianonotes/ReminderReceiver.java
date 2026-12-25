package org.solfege.pianonotes;

import android.app.AlarmManager;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.Build;

import java.util.Calendar;

/**
 * Rappels de séance, indépendants du processus Python.
 *
 * Python appelle configure() pour enregistrer le planning dans les
 * SharedPreferences ; ce receiver programme alors la prochaine alarme,
 * affiche la notification à l'heure dite (sauf si l'objectif du jour est
 * déjà atteint), puis se reprogramme. Il est aussi réveillé au démarrage
 * du téléphone et après une mise à jour de l'application.
 *
 * Deux rappels indépendants, désignés par un numéro (slot) : 0 pour le solfège, 1 pour les
 * morceaux. Sans numéro, les méthodes concernent le solfège.
 */
public class ReminderReceiver extends BroadcastReceiver {
    private static final String PREFS = "piano_reminders";
    private static final String CHANNEL = "practice_reminders";
    private static final String ACTION_FIRE = "org.solfege.pianonotes.REMINDER";
    private static final String EXTRA_FOLLOW_UP = "follow_up";
    private static final String EXTRA_SLOT = "slot";
    private static final int SLOTS = 2;
    private static final int FLAG_IMMUTABLE = 67108864; // PendingIntent.FLAG_IMMUTABLE (API 23)

    private static SharedPreferences prefs(Context ctx, int slot) {
        return ctx.getSharedPreferences(slot == 0 ? PREFS : PREFS + "_" + slot, Context.MODE_PRIVATE);
    }

    public static void configure(Context ctx, boolean enabled, int daysMask, int hour, int minute,
                                 int followUpMinutes, String title, String text,
                                 String followTitle, String followText) {
        configure(ctx, 0, enabled, daysMask, hour, minute, followUpMinutes, title, text,
                followTitle, followText);
    }

    public static void configure(Context ctx, int slot, boolean enabled, int daysMask, int hour,
                                 int minute, int followUpMinutes, String title, String text,
                                 String followTitle, String followText) {
        prefs(ctx, slot).edit()
                .putBoolean("enabled", enabled)
                .putInt("days", daysMask)
                .putInt("hour", hour)
                .putInt("minute", minute)
                .putInt("follow_up", followUpMinutes)
                .putString("title", title)
                .putString("text", text)
                .putString("follow_title", followTitle)
                .putString("follow_text", followText)
                .apply();
        scheduleNext(ctx, slot);
    }

    public static void markGoalReached(Context ctx, int yyyymmdd) {
        markGoalReached(ctx, 0, yyyymmdd);
    }

    public static void markGoalReached(Context ctx, int slot, int yyyymmdd) {
        prefs(ctx, slot).edit().putInt("goal_day", yyyymmdd).apply();
    }

    @Override
    public void onReceive(Context ctx, Intent intent) {
        String action = intent.getAction();
        if (ACTION_FIRE.equals(action)) {
            int slot = intent.getIntExtra(EXTRA_SLOT, 0);
            SharedPreferences p = prefs(ctx, slot);
            if (p.getBoolean("enabled", false) && p.getInt("goal_day", 0) != today()) {
                boolean followUp = intent.getBooleanExtra(EXTRA_FOLLOW_UP, false);
                notify(ctx, slot,
                        p.getString(followUp ? "follow_title" : "title", "Solfège"),
                        p.getString(followUp ? "follow_text" : "text", ""));
            }
        }
        for (int slot = 0; slot < SLOTS; slot++) scheduleNext(ctx, slot);
    }

    private static int today() {
        Calendar c = Calendar.getInstance();
        return c.get(Calendar.YEAR) * 10000 + (c.get(Calendar.MONTH) + 1) * 100
                + c.get(Calendar.DAY_OF_MONTH);
    }

    /** Programme la prochaine alarme (rappel ou relance) d'après le planning. */
    private static void scheduleNext(Context ctx, int slot) {
        SharedPreferences p = prefs(ctx, slot);
        AlarmManager am = (AlarmManager) ctx.getSystemService(Context.ALARM_SERVICE);
        Intent base = new Intent(ctx, ReminderReceiver.class).setAction(ACTION_FIRE);
        int flags = PendingIntent.FLAG_UPDATE_CURRENT | FLAG_IMMUTABLE;

        int days = p.getInt("days", 0);
        if (!p.getBoolean("enabled", false) || days == 0) {
            am.cancel(PendingIntent.getBroadcast(ctx, slot, base, flags));
            return;
        }
        int hour = p.getInt("hour", 18);
        int minute = p.getInt("minute", 30);
        int followUp = p.getInt("follow_up", 0);

        long now = System.currentTimeMillis();
        long best = Long.MAX_VALUE;
        boolean bestIsFollowUp = false;
        for (int offset = 0; offset < 8; offset++) {
            Calendar c = Calendar.getInstance();
            c.add(Calendar.DAY_OF_YEAR, offset);
            int weekday = (c.get(Calendar.DAY_OF_WEEK) + 5) % 7; // lundi = 0
            if ((days & (1 << weekday)) == 0) continue;
            c.set(Calendar.HOUR_OF_DAY, hour);
            c.set(Calendar.MINUTE, minute);
            c.set(Calendar.SECOND, 0);
            c.set(Calendar.MILLISECOND, 0);
            long main = c.getTimeInMillis();
            if (main > now && main < best) { best = main; bestIsFollowUp = false; }
            if (followUp > 0) {
                long later = main + followUp * 60000L;
                if (later > now && later < best) { best = later; bestIsFollowUp = true; }
            }
            if (best != Long.MAX_VALUE) break;
        }
        if (best == Long.MAX_VALUE) return;

        Intent intent = new Intent(base).putExtra(EXTRA_FOLLOW_UP, bestIsFollowUp)
                .putExtra(EXTRA_SLOT, slot);
        PendingIntent pi = PendingIntent.getBroadcast(ctx, slot, intent, flags);
        // Alarme non exacte (pas de permission SCHEDULE_EXACT_ALARM nécessaire),
        // mais délivrée même en mode Doze.
        if (Build.VERSION.SDK_INT >= 23) {
            am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, best, pi);
        } else {
            am.set(AlarmManager.RTC_WAKEUP, best, pi);
        }
    }

    private static void notify(Context ctx, int slot, String title, String text) {
        NotificationManager nm = (NotificationManager) ctx.getSystemService(Context.NOTIFICATION_SERVICE);
        Notification.Builder b;
        if (Build.VERSION.SDK_INT >= 26) {
            NotificationChannel ch = new NotificationChannel(
                    CHANNEL, "Rappels de séance", NotificationManager.IMPORTANCE_DEFAULT);
            nm.createNotificationChannel(ch);
            b = new Notification.Builder(ctx, CHANNEL);
        } else {
            b = new Notification.Builder(ctx);
        }
        Intent launch = ctx.getPackageManager().getLaunchIntentForPackage(ctx.getPackageName());
        PendingIntent content = PendingIntent.getActivity(
                ctx, 1, launch, PendingIntent.FLAG_UPDATE_CURRENT | FLAG_IMMUTABLE);
        b.setSmallIcon(ctx.getApplicationInfo().icon)
                .setContentTitle(title)
                .setContentText(text)
                .setContentIntent(content)
                .setAutoCancel(true);
        nm.notify(1001 + slot, b.build());
    }
}
