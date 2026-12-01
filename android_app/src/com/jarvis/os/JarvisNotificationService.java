// language: Java 11+, file: android_app/src/com/jarvis/os/JarvisNotificationService.java, target: Android 7-15
package com.jarvis.os;

import android.app.Notification;
import android.app.PendingIntent;
import android.app.RemoteInput;
import android.content.Intent;
import android.os.Bundle;
import android.service.notification.NotificationListenerService;
import android.service.notification.StatusBarNotification;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/**
 * Real Android NotificationListenerService:
 * - Captures incoming WhatsApp, Instagram, Telegram, SMS notifications in real time.
 * - Stores Android RemoteInput reply action so V.E.C.T.O.R. can reply WITHOUT opening WhatsApp at all (0ms screen change!).
 */
public class JarvisNotificationService extends NotificationListenerService {
    private static final Set<String> WATCHED_PKGS = new HashSet<>(Arrays.asList(
            "com.whatsapp",
            "com.whatsapp.w4b",
            "com.instagram.android",
            "org.telegram.messenger",
            "com.google.android.apps.messaging",
            "com.samsung.android.messaging",
            "com.android.mms"
    ));

    public static class CapturedMessage {
        public String pkg;
        public String appLabel;
        public String sender;
        public String text;
        public long timestamp;
        public PendingIntent replyIntent;
        public RemoteInput remoteInput;
    }

    private static final List<CapturedMessage> RECENT = new ArrayList<>();
    private static volatile boolean connected = false;
    private static volatile NotificationCallback listenerCb = null;

    public interface NotificationCallback {
        void onIncomingMessage(CapturedMessage msg);
    }

    public static void setCallback(NotificationCallback cb) {
        listenerCb = cb;
    }

    public static boolean isConnected() {
        return connected;
    }

    @Override
    public void onListenerConnected() {
        super.onListenerConnected();
        connected = true;
        try {
            StatusBarNotification[] active = getActiveNotifications();
            if (active != null) {
                for (StatusBarNotification sbn : active) {
                    onNotificationPosted(sbn);
                }
            }
        } catch (Exception ignored) {
        }
    }

    @Override
    public void onListenerDisconnected() {
        super.onListenerDisconnected();
        connected = false;
    }

    @Override
    public void onNotificationPosted(StatusBarNotification sbn) {
        if (sbn == null) return;
        String pkg = sbn.getPackageName();
        if (!WATCHED_PKGS.contains(pkg)) return;

        Notification n = sbn.getNotification();
        if (n == null || n.extras == null) return;
        CharSequence titleCs = n.extras.getCharSequence(Notification.EXTRA_TITLE);
        CharSequence textCs = n.extras.getCharSequence(Notification.EXTRA_TEXT);
        if (titleCs == null || textCs == null) return;

        String sender = titleCs.toString().trim();
        String body = textCs.toString().trim();
        if (sender.isEmpty() || body.isEmpty() || body.toLowerCase().contains("yeni mesaj")) return;

        PendingIntent replyPi = null;
        RemoteInput replyRi = null;
        if (n.actions != null) {
            for (Notification.Action act : n.actions) {
                if (act != null && act.getRemoteInputs() != null && act.getRemoteInputs().length > 0) {
                    replyPi = act.actionIntent;
                    replyRi = act.getRemoteInputs()[0];
                    break;
                }
            }
        }

        CapturedMessage cm = new CapturedMessage();
        cm.pkg = pkg;
        cm.appLabel = pkg.contains("whatsapp") ? "WhatsApp"
                : pkg.contains("instagram") ? "Instagram"
                : pkg.contains("telegram") ? "Telegram" : "SMS";
        cm.sender = sender;
        cm.text = body;
        cm.timestamp = System.currentTimeMillis();
        cm.replyIntent = replyPi;
        cm.remoteInput = replyRi;

        synchronized (RECENT) {
            RECENT.add(0, cm);
            if (RECENT.size() > 15) RECENT.remove(RECENT.size() - 1);
        }
        NotificationCallback cb = listenerCb;
        if (cb != null) cb.onIncomingMessage(cm);
    }

    private static String foldTr(String s) {
        if (s == null) return "";
        return s.replace("İ", "i").replace("I", "i").replace("ı", "i")
                .replace("Ş", "s").replace("ş", "s")
                .replace("Ğ", "g").replace("ğ", "g")
                .replace("Ü", "u").replace("ü", "u")
                .replace("Ö", "o").replace("ö", "o")
                .replace("Ç", "c").replace("ç", "c")
                .toLowerCase(java.util.Locale.US)
                .replaceAll("[^a-z0-9 ]", " ").replaceAll("\\s+", " ").trim();
    }

    public static boolean replyToSender(android.content.Context ctx, String senderQuery, String replyText) {
        if (replyText == null || replyText.trim().isEmpty()) return false;
        CapturedMessage target = null;
        String qFull = foldTr(senderQuery);
        List<String> variants = new ArrayList<>();
        if (!qFull.isEmpty()) {
            variants.add(qFull);
            String[] suffixes = new String[]{"ye", "ya", "yi", "yu", "e", "a", "i", "u", "me", "ma", "im", "um", "m"};
            for (String suf : suffixes) {
                if (qFull.length() > suf.length() + 2 && qFull.endsWith(suf)) {
                    variants.add(qFull.substring(0, qFull.length() - suf.length()).trim());
                }
            }
        }
        synchronized (RECENT) {
            for (CapturedMessage m : RECENT) {
                if (m.replyIntent == null || m.remoteInput == null) continue;
                if (variants.isEmpty()) {
                    target = m;
                    break;
                }
                String sFold = foldTr(m.sender);
                for (String v : variants) {
                    if (!v.isEmpty() && (sFold.contains(v) || v.contains(sFold))) {
                        target = m;
                        break;
                    }
                }
                if (target != null) break;
            }
        }
        if (target == null) return false;
        try {
            Intent fill = new Intent();
            Bundle b = new Bundle();
            b.putCharSequence(target.remoteInput.getResultKey(), replyText.trim());
            RemoteInput.addResultsToIntent(new RemoteInput[]{target.remoteInput}, fill, b);
            target.replyIntent.send(ctx, 0, fill);
            return true;
        } catch (Exception e) {
            return false;
        }
    }

    public static String getRecentJson() {
        JSONArray arr = new JSONArray();
        synchronized (RECENT) {
            for (CapturedMessage m : RECENT) {
                try {
                    JSONObject o = new JSONObject();
                    o.put("app", m.appLabel);
                    o.put("sender", m.sender);
                    o.put("text", m.text);
                    o.put("can_reply", m.replyIntent != null && m.remoteInput != null);
                    o.put("ts", m.timestamp);
                    arr.put(o);
                } catch (Exception ignored) {
                }
            }
        }
        return arr.toString();
    }
}
