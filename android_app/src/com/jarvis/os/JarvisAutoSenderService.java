// language: Java 11+, file: android_app/src/com/jarvis/os/JarvisAutoSenderService.java, target: Android 7-15
package com.jarvis.os;

import android.accessibilityservice.AccessibilityService;
import android.content.Intent;
import android.os.Handler;
import android.os.Looper;
import android.view.accessibility.AccessibilityEvent;
import android.view.accessibility.AccessibilityNodeInfo;

import java.util.List;

/**
 * One-shot armed AccessibilityService for hands-free WhatsApp message dispatch:
 * Only activates for 12 seconds after MainActivity.sendWhatsAppMessage() explicitly arms it.
 * Clicks WhatsApp's native Send button automatically and immediately returns to V.E.C.T.O.R. HUD!
 */
public class JarvisAutoSenderService extends AccessibilityService {
    private static volatile long armedUntilMs = 0L;
    private static volatile boolean serviceConnected = false;

    public static void armAutoSend() {
        armedUntilMs = System.currentTimeMillis() + 12000L;
    }

    public static boolean isServiceEnabled() {
        return serviceConnected;
    }

    @Override
    protected void onServiceConnected() {
        super.onServiceConnected();
        serviceConnected = true;
    }

    @Override
    public boolean onUnbind(Intent intent) {
        serviceConnected = false;
        return super.onUnbind(intent);
    }

    @Override
    public void onAccessibilityEvent(AccessibilityEvent event) {
        if (System.currentTimeMillis() > armedUntilMs) return;
        AccessibilityNodeInfo root = getRootInActiveWindow();
        if (root == null) return;

        AccessibilityNodeInfo sendBtn = findSendButton(root);
        if (sendBtn != null) {
            armedUntilMs = 0L;
            try {
                sendBtn.performAction(AccessibilityNodeInfo.ACTION_CLICK);
            } catch (Exception ignored) {
            }
            // Immediately return to V.E.C.T.O.R. HUD so user barely notices WhatsApp!
            new Handler(Looper.getMainLooper()).postDelayed(() -> {
                try {
                    Intent back = new Intent(getApplicationContext(), MainActivity.class);
                    back.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_REORDER_TO_FRONT | Intent.FLAG_ACTIVITY_SINGLE_TOP);
                    startActivity(back);
                } catch (Exception ignored) {
                }
            }, 260L);
        }
    }

    private AccessibilityNodeInfo findSendButton(AccessibilityNodeInfo root) {
        String[] ids = new String[]{
                "com.whatsapp:id/send",
                "com.whatsapp:id/send_button",
                "com.whatsapp.w4b:id/send",
                "com.whatsapp.w4b:id/send_button"
        };
        for (String id : ids) {
            List<AccessibilityNodeInfo> nodes = root.findAccessibilityNodeInfosByViewId(id);
            if (nodes != null) {
                for (AccessibilityNodeInfo n : nodes) {
                    if (n != null && n.isClickable() && n.isEnabled()) return n;
                }
            }
        }
        String[] labels = new String[]{"Gönder", "Send"};
        for (String lbl : labels) {
            List<AccessibilityNodeInfo> nodes = root.findAccessibilityNodeInfosByText(lbl);
            if (nodes != null) {
                for (AccessibilityNodeInfo n : nodes) {
                    if (n != null && n.isClickable() && n.isEnabled()) return n;
                }
            }
        }
        return findByContentDesc(root);
    }

    private AccessibilityNodeInfo findByContentDesc(AccessibilityNodeInfo node) {
        if (node == null) return null;
        CharSequence cd = node.getContentDescription();
        if (cd != null && node.isClickable() && node.isEnabled()) {
            String low = cd.toString().toLowerCase();
            if (low.equals("gönder") || low.equals("send") || low.contains("gönder")) {
                return node;
            }
        }
        int count = node.getChildCount();
        for (int i = 0; i < count; i++) {
            AccessibilityNodeInfo found = findByContentDesc(node.getChild(i));
            if (found != null) return found;
        }
        return null;
    }

    @Override
    public void onInterrupt() {
    }
}
