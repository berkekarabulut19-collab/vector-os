// language: Java 11+, file: android_app/src/com/jarvis/os/FloatingOrbService.java, target: Android 7-15
package com.jarvis.os;

import android.app.Service;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.PixelFormat;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.os.IBinder;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.WindowManager;
import android.widget.TextView;

/**
 * Draggable System-Wide Floating V.E.C.T.O.R. Hologram Orb (SYSTEM_ALERT_WINDOW).
 * Floats cleanly over games, Instagram, YouTube, or any app; tap to summon V.E.C.T.O.R. immediately!
 */
public class FloatingOrbService extends Service {
    private WindowManager wm;
    private View orbView;
    private static volatile boolean running = false;

    public static boolean isRunning() {
        return running;
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }

    @Override
    public void onCreate() {
        super.onCreate();
        wm = (WindowManager) getSystemService(WINDOW_SERVICE);
        if (wm == null) {
            stopSelf();
            return;
        }

        int sizePx = Math.round(58 * getResources().getDisplayMetrics().density);
        TextView tv = new TextView(this);
        tv.setText("V");
        tv.setTextColor(Color.WHITE);
        tv.setTextSize(20);
        tv.setGravity(Gravity.CENTER);

        GradientDrawable bg = new GradientDrawable();
        bg.setShape(GradientDrawable.OVAL);
        bg.setColor(Color.parseColor("#CC03141E"));
        bg.setStroke(Math.round(2.5f * getResources().getDisplayMetrics().density), Color.parseColor("#00E5FF"));
        tv.setBackground(bg);
        tv.setElevation(12f);

        int typeFlag = Build.VERSION.SDK_INT >= Build.VERSION_CODES.O
                ? WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
                : WindowManager.LayoutParams.TYPE_PHONE;

        final WindowManager.LayoutParams params = new WindowManager.LayoutParams(
                sizePx,
                sizePx,
                typeFlag,
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE,
                PixelFormat.TRANSLUCENT
        );
        params.gravity = Gravity.TOP | Gravity.START;
        params.x = 24;
        params.y = 280;

        tv.setOnTouchListener(new View.OnTouchListener() {
            private int initX, initY;
            private float touchX, touchY;
            private long downTs;

            @Override
            public boolean onTouch(View v, MotionEvent e) {
                switch (e.getAction()) {
                    case MotionEvent.ACTION_DOWN:
                        initX = params.x;
                        initY = params.y;
                        touchX = e.getRawX();
                        touchY = e.getRawY();
                        downTs = System.currentTimeMillis();
                        return true;
                    case MotionEvent.ACTION_MOVE:
                        params.x = initX + (int) (e.getRawX() - touchX);
                        params.y = initY + (int) (e.getRawY() - touchY);
                        try {
                            wm.updateViewLayout(tv, params);
                        } catch (Exception ignored) {
                        }
                        return true;
                    case MotionEvent.ACTION_UP:
                        float dx = Math.abs(e.getRawX() - touchX);
                        float dy = Math.abs(e.getRawY() - touchY);
                        long dt = System.currentTimeMillis() - downTs;
                        if (dx < 14 && dy < 14) {
                            if (dt > 850) {
                                stopSelf();
                            } else {
                                Intent i = new Intent(getApplicationContext(), MainActivity.class);
                                i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_REORDER_TO_FRONT | Intent.FLAG_ACTIVITY_SINGLE_TOP);
                                startActivity(i);
                            }
                        }
                        return true;
                }
                return false;
            }
        });

        orbView = tv;
        try {
            wm.addView(orbView, params);
            running = true;
        } catch (Exception e) {
            running = false;
            stopSelf();
        }
    }

    @Override
    public void onDestroy() {
        super.onDestroy();
        running = false;
        if (wm != null && orbView != null) {
            try {
                wm.removeView(orbView);
            } catch (Exception ignored) {
            }
        }
    }
}
