// language: Java 17+, file: android_app/src/com/jarvis/os/MainActivity.java, target: Android 7-15
package com.jarvis.os;

import android.Manifest;
import android.app.Activity;
import android.bluetooth.BluetoothDevice;
import android.content.BroadcastReceiver;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.location.Location;
import android.location.LocationListener;
import android.location.LocationManager;
import android.os.SystemClock;
import android.view.KeyEvent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.graphics.Color;
import android.hardware.camera2.CameraCharacteristics;
import android.hardware.camera2.CameraManager;
import android.media.AudioAttributes;
import android.media.AudioFormat;
import android.media.AudioManager;
import android.media.AudioRecord;
import android.media.AudioTrack;
import android.media.MediaRecorder;
import android.media.PlaybackParams;
import android.media.audiofx.AcousticEchoCanceler;
import android.net.Uri;
import android.net.wifi.WifiManager;
import android.os.BatteryManager;
import android.os.Build;
import android.os.Bundle;
import android.os.VibrationEffect;
import android.os.Vibrator;
import android.provider.AlarmClock;
import android.provider.ContactsContract;
import android.provider.Settings;
import android.speech.RecognitionListener;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;
import android.speech.tts.TextToSpeech;
import android.speech.tts.Voice;
import android.telephony.SmsManager;
import android.util.Base64;
import android.view.Window;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.PermissionRequest;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.HttpURLConnection;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.InterfaceAddress;
import java.net.NetworkInterface;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.URL;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Enumeration;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public class MainActivity extends Activity {
    private static final int REQ_VOICE = 7001;
    private static final int REQ_PERMS = 7002;
    private static final int REQ_FILE_CHOOSER = 7003;
    private static final int REQ_CAMERA_CAPTURE = 7004;
    private static final int LOCAL_PORT = 18765;
    private android.webkit.ValueCallback<Uri[]> filePathCallback;
    private static final String PREFS_NAME = "jarvis_native_prefs";

    private static final Map<String, String> APP_PACKAGES = new HashMap<>();
    static {
        APP_PACKAGES.put("whatsapp", "com.whatsapp");
        APP_PACKAGES.put("instagram", "com.instagram.android");
        APP_PACKAGES.put("youtube", "com.google.android.youtube");
        APP_PACKAGES.put("spotify", "com.spotify.music");
        APP_PACKAGES.put("tiktok", "com.zhiliaoapp.musically");
        APP_PACKAGES.put("discord", "com.discord");
        APP_PACKAGES.put("telegram", "org.telegram.messenger");
        APP_PACKAGES.put("chrome", "com.android.chrome");
        APP_PACKAGES.put("twitter", "com.twitter.android");
        APP_PACKAGES.put("x", "com.twitter.android");
        APP_PACKAGES.put("netflix", "com.netflix.mediaclient");
        APP_PACKAGES.put("twitch", "tv.twitch.android.app");
        APP_PACKAGES.put("kick", "com.kick.mobile");
        APP_PACKAGES.put("haritalar", "com.google.android.apps.maps");
        APP_PACKAGES.put("maps", "com.google.android.apps.maps");
        APP_PACKAGES.put("ayarlar", "com.android.settings");
        APP_PACKAGES.put("gmail", "com.google.android.gm");
    }

    private WebView webView;
    private TextToSpeech tts;
    private volatile boolean serverRunning = false;
    private ServerSocket localServer;
    private SharedPreferences prefs;

    // Hardware 16kHz AudioRecord + 24kHz AudioTrack for zero-distortion Gemini Live over HTTP LAN & 4G!
    private volatile boolean liveAudioActive = false;
    private volatile String activeLiveChip = "jarvis";
    private AudioRecord liveRecorder;
    private AudioTrack livePlayer;
    private AudioTrack ttsPlayer;
    private android.media.MediaPlayer neuralPlayer;
    private final java.util.concurrent.atomic.AtomicInteger neuralTtsSeq = new java.util.concurrent.atomic.AtomicInteger(0);
    private AcousticEchoCanceler liveAec;
    private final Object livePlayLock = new Object();
    private final Object ttsPlayLock = new Object();
    // Lightweight stateful Cinema DSP ring buffer for V.O.I.D. titanium cavity + sub-bass warmth
    private final float[] dspDelay = new float[512];
    private int dspDelayIdx = 0;
    private float dspLpState = 0.0f;

    // Always-listening Wake-Word ("Hey Vector" / "Hey Void" / "Hey Nova") + High-Accuracy Inline Multi-Language STT
    private volatile boolean wakeWordActive = false;
    private SpeechRecognizer wakeRecognizer;
    private SpeechRecognizer inlineRecognizer;
    private volatile boolean autoReadNotifications = false;

    // V.E.C.T.O.R. AUTO — Live Car Bluetooth + GPS Speedometer + Auto Parking Pin
    private BroadcastReceiver btReceiver;
    private LocationManager locManager;
    private LocationListener locListener;
    private volatile double lastLat = 0.0;
    private volatile double lastLon = 0.0;
    private volatile float lastSpeedKmh = 0.0f;
    private volatile boolean carConnected = false;
    private volatile String carDeviceName = "";

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        prefs = getSharedPreferences(PREFS_NAME, MODE_PRIVATE);

        Window w = getWindow();
        w.addFlags(WindowManager.LayoutParams.FLAG_DRAWS_SYSTEM_BAR_BACKGROUNDS);
        w.setStatusBarColor(Color.parseColor("#030712"));
        w.setNavigationBarColor(Color.parseColor("#030712"));

        if (Build.VERSION.SDK_INT >= 23) {
            ArrayList<String> needed = new ArrayList<>();
            String[] perms = new String[]{
                    Manifest.permission.RECORD_AUDIO,
                    Manifest.permission.READ_CONTACTS,
                    Manifest.permission.SEND_SMS,
                    Manifest.permission.CALL_PHONE,
                    Manifest.permission.CAMERA,
                    Manifest.permission.ACCESS_FINE_LOCATION
            };
            for (String p : perms) {
                if (checkSelfPermission(p) != PackageManager.PERMISSION_GRANTED) needed.add(p);
            }
            if (!needed.isEmpty()) {
                requestPermissions(needed.toArray(new String[0]), REQ_PERMS);
            }
        }

        // Select highest-quality Turkish voice available on Android for offline mode
        tts = new TextToSpeech(this, status -> {
            if (status == TextToSpeech.SUCCESS) {
                Locale tr = new Locale("tr", "TR");
                tts.setLanguage(tr);
                tts.setSpeechRate(1.0f);
                tts.setPitch(0.97f);
                if (Build.VERSION.SDK_INT >= 21 && tts.getVoices() != null) {
                    Voice best = null;
                    int bestScore = -1;
                    for (Voice v : tts.getVoices()) {
                        if (v.getLocale() != null && "tr".equalsIgnoreCase(v.getLocale().getLanguage())) {
                            int score = v.getQuality();
                            if (v.isNetworkConnectionRequired()) score += 150;
                            if (score > bestScore) {
                                bestScore = score;
                                best = v;
                            }
                        }
                    }
                    if (best != null) tts.setVoice(best);
                }
            }
        });

        seedDefaultsFromAssets();
        startLocalAssetServer();

        webView = new WebView(this);
        webView.setBackgroundColor(Color.parseColor("#030712"));
        WebSettings s = webView.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setCacheMode(WebSettings.LOAD_NO_CACHE);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setAllowFileAccess(true);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_ALWAYS_ALLOW);

        webView.addJavascriptInterface(new JarvisNativeBridge(), "AndroidJarvis");
        webView.setWebViewClient(new WebViewClient() {
            @Override
            public void onReceivedError(WebView view, int errorCode, String description, String failingUrl) {
                // If live PC URL fails mid-load, immediately fall back to embedded offline Mobile AI!
                if (failingUrl != null && !failingUrl.startsWith("http://127.0.0.1:" + LOCAL_PORT)) {
                    view.loadUrl("http://127.0.0.1:" + LOCAL_PORT + "/?mode=mobile");
                }
            }
        });
        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public void onPermissionRequest(final PermissionRequest request) {
                runOnUiThread(() -> {
                    try {
                        if (Build.VERSION.SDK_INT >= 23 && checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
                            requestPermissions(new String[]{Manifest.permission.CAMERA, Manifest.permission.RECORD_AUDIO}, REQ_PERMS);
                        }
                        request.grant(request.getResources());
                    } catch (Exception ignored) {}
                });
            }

            @Override
            public boolean onShowFileChooser(WebView view, android.webkit.ValueCallback<Uri[]> callback, FileChooserParams params) {
                if (filePathCallback != null) {
                    try { filePathCallback.onReceiveValue(null); } catch (Exception ignored) {}
                }
                filePathCallback = callback;
                try {
                    Intent pick = new Intent(Intent.ACTION_GET_CONTENT);
                    pick.addCategory(Intent.CATEGORY_OPENABLE);
                    pick.setType("*/*");
                    pick.putExtra(Intent.EXTRA_MIME_TYPES, new String[]{"image/*", "application/pdf", "text/plain", "text/*"});
                    Intent chooser = Intent.createChooser(pick, "Belge veya Fotoğraf Seç");
                    startActivityForResult(chooser, REQ_FILE_CHOOSER);
                    return true;
                } catch (Exception e) {
                    filePathCallback = null;
                    return false;
                }
            }
        });
        webView.setDownloadListener((url, userAgent, contentDisposition, mimetype, contentLength) -> {
            try {
                Intent i = new Intent(Intent.ACTION_VIEW, Uri.parse(url));
                i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                startActivity(i);
            } catch (Exception ignored) {
            }
        });

        webView.setLayerType(android.view.View.LAYER_TYPE_HARDWARE, null);
        setContentView(webView);
        // Listen for incoming WhatsApp/Instagram/SMS notifications -> live announce & 0-screen inline reply!
        JarvisNotificationService.setCallback(cm -> runOnUiThread(() -> {
            try {
                if (autoReadNotifications && tts != null) {
                    tts.speak(cm.appLabel + " üzerinden " + cm.sender + " yazdı: " + cm.text,
                            TextToSpeech.QUEUE_ADD, null, "notif_" + System.currentTimeMillis());
                }
                if (webView != null) {
                    JSONObject o = new JSONObject();
                    o.put("app", cm.appLabel);
                    o.put("sender", cm.sender);
                    o.put("text", cm.text);
                    o.put("can_reply", cm.replyIntent != null && cm.remoteInput != null);
                    String js = "window.__onIncomingNotification && window.__onIncomingNotification(" + o.toString() + ");";
                    webView.evaluateJavascript(js, null);
                }
            } catch (Exception ignored) {
            }
        }));
        // Auto-discover PC on LAN/4G -> load LIVE OTA PC UI if online, else instant embedded offline Mobile AI!
        setupCarBluetoothAndGps();
        discoverAndLoadBestUi();
    }

    private void setupCarBluetoothAndGps() {
        try {
            locManager = (LocationManager) getSystemService(Context.LOCATION_SERVICE);
            if (locManager != null && (Build.VERSION.SDK_INT < 23
                    || checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED)) {
                Location last = locManager.getLastKnownLocation(LocationManager.GPS_PROVIDER);
                if (last == null) last = locManager.getLastKnownLocation(LocationManager.NETWORK_PROVIDER);
                if (last != null) {
                    lastLat = last.getLatitude();
                    lastLon = last.getLongitude();
                }
                locListener = new LocationListener() {
                    @Override
                    public void onLocationChanged(Location loc) {
                        if (loc == null) return;
                        lastLat = loc.getLatitude();
                        lastLon = loc.getLongitude();
                        lastSpeedKmh = loc.hasSpeed() ? (loc.getSpeed() * 3.6f) : 0.0f;
                    }
                    @Override public void onStatusChanged(String provider, int status, Bundle extras) {}
                    @Override public void onProviderEnabled(String provider) {}
                    @Override public void onProviderDisabled(String provider) {}
                };
                try {
                    locManager.requestLocationUpdates(LocationManager.GPS_PROVIDER, 1500L, 2.0f, locListener);
                } catch (Exception ignored) {
                }
            }
        } catch (Exception ignored) {
        }

        try {
            btReceiver = new BroadcastReceiver() {
                @Override
                public void onReceive(Context context, Intent intent) {
                    if (intent == null) return;
                    String act = intent.getAction();
                    BluetoothDevice dev = intent.getParcelableExtra(BluetoothDevice.EXTRA_DEVICE);
                    String dname = "Araç Bluetooth";
                    try {
                        if (dev != null && dev.getName() != null) dname = dev.getName();
                    } catch (SecurityException ignored) {
                    }
                    final String devLabel = dname;
                    if (BluetoothDevice.ACTION_ACL_CONNECTED.equals(act)) {
                        carConnected = true;
                        carDeviceName = devLabel;
                        autoReadNotifications = true;
                        runOnUiThread(() -> {
                            getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
                            if (tts != null) {
                                tts.speak(devLabel + " bağlantısı kuruldu. Sürüş kokpiti aktif.",
                                        TextToSpeech.QUEUE_FLUSH, null, "car_on");
                            }
                            if (webView != null) {
                                String js = "window.__onCarBluetoothEvent && window.__onCarBluetoothEvent({connected:true,device:"
                                        + JSONObject.quote(devLabel) + "});";
                                webView.evaluateJavascript(js, null);
                            }
                        });
                    } else if (BluetoothDevice.ACTION_ACL_DISCONNECTED.equals(act)) {
                        carConnected = false;
                        // Auto-save GPS Parking Pin the moment Bluetooth disconnects!
                        if (lastLat != 0.0 || lastLon != 0.0) {
                            prefs.edit()
                                    .putString("park_lat", String.valueOf(lastLat))
                                    .putString("park_lon", String.valueOf(lastLon))
                                    .putLong("park_ts", System.currentTimeMillis())
                                    .apply();
                        }
                        runOnUiThread(() -> {
                            getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
                            if (webView != null) {
                                String js = "window.__onCarBluetoothEvent && window.__onCarBluetoothEvent({connected:false,device:"
                                        + JSONObject.quote(devLabel) + ",parked:true});";
                                webView.evaluateJavascript(js, null);
                            }
                        });
                    }
                }
            };
            IntentFilter f = new IntentFilter();
            f.addAction(BluetoothDevice.ACTION_ACL_CONNECTED);
            f.addAction(BluetoothDevice.ACTION_ACL_DISCONNECTED);
            if (Build.VERSION.SDK_INT >= 33) {
                registerReceiver(btReceiver, f, Context.RECEIVER_EXPORTED);
            } else {
                registerReceiver(btReceiver, f);
            }
        } catch (Exception ignored) {
        }
    }

    private void startWakeWordLoop() {
        if (!wakeWordActive) return;
        try {
            if (wakeRecognizer != null) {
                try { wakeRecognizer.destroy(); } catch (Exception ignored) {}
            }
            wakeRecognizer = SpeechRecognizer.createSpeechRecognizer(this);
            wakeRecognizer.setRecognitionListener(new RecognitionListener() {
                @Override public void onReadyForSpeech(Bundle params) {}
                @Override public void onBeginningOfSpeech() {}
                @Override public void onRmsChanged(float rmsdB) {}
                @Override public void onBufferReceived(byte[] buffer) {}
                @Override public void onEndOfSpeech() {}
                @Override public void onPartialResults(Bundle partialResults) {}
                @Override public void onEvent(int eventType, Bundle params) {}

                @Override
                public void onError(int error) {
                    if (wakeWordActive && webView != null) {
                        webView.postDelayed(MainActivity.this::startWakeWordLoop, 1200);
                    }
                }

                @Override
                public void onResults(Bundle results) {
                    ArrayList<String> list = results.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
                    if (list != null && !list.isEmpty()) {
                        String spoken = list.get(0);
                        String low = spoken.toLowerCase(new Locale("tr", "TR"));
                        if (low.contains("aegis") || low.contains("egis") || low.contains("eycis")
                                || low.contains("vector") || low.contains("vektör") || low.contains("void")
                                || low.contains("nova") || low.contains("jarvis") || low.contains("ultron")) {
                            String cleaned = spoken.replaceAll("(?i)\\b(hey|ey|alo)?\\s*(aegis|egis|eycis|vector|vektör|void|nova|jarvis|ultron)\\b[,:\\s]*", "").trim();
                            if (webView != null) {
                                String payload = JSONObject.quote(cleaned.isEmpty() ? spoken : cleaned);
                                webView.evaluateJavascript("window.__onWakeWordCommand && window.__onWakeWordCommand(" + payload + ");", null);
                            }
                        }
                    }
                    if (wakeWordActive && webView != null) {
                        webView.postDelayed(MainActivity.this::startWakeWordLoop, 650);
                    }
                }
            });
            Intent intent = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, "tr-TR");
            intent.putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1);
            wakeRecognizer.startListening(intent);
        } catch (Exception ignored) {
        }
    }

    private void seedDefaultsFromAssets() {
        try {
            byte[] raw = readAsset("www/apk_defaults.json");
            if (raw == null) return;
            JSONObject d = new JSONObject(new String(raw, StandardCharsets.UTF_8));
            SharedPreferences.Editor ed = prefs.edit();
            if (!prefs.contains("local_url") && d.has("local_url")) ed.putString("local_url", d.getString("local_url"));
            if (!prefs.contains("api_token") && d.has("api_token")) ed.putString("api_token", d.getString("api_token"));
            if (!prefs.contains("pc_mac") && d.has("pc_mac_address")) ed.putString("pc_mac", d.getString("pc_mac_address"));
            if (!prefs.contains("broadcast_ip") && d.has("broadcast_ip")) ed.putString("broadcast_ip", d.getString("broadcast_ip"));
            if (!prefs.contains("public_url") && d.has("public_url")) ed.putString("public_url", d.getString("public_url"));
            if (d.has("cloud_beacon_topic") && !d.optString("cloud_beacon_topic").isEmpty()) {
                ed.putString("cloud_beacon_topic", d.getString("cloud_beacon_topic"));
            }
            if (d.has("gemini_api_key") && !d.optString("gemini_api_key").isEmpty()) {
                ed.putString("gemini_api_key", d.getString("gemini_api_key"));
            }
            ed.apply();
        } catch (Exception ignored) {
        }
    }

    private Set<String> getAllBroadcastAddresses(String preferredBroadcast) {
        Set<String> list = new HashSet<>();
        if (preferredBroadcast != null && !preferredBroadcast.trim().isEmpty()) {
            list.add(preferredBroadcast.trim());
        }
        list.add("255.255.255.255");
        try {
            Enumeration<NetworkInterface> ifaces = NetworkInterface.getNetworkInterfaces();
            while (ifaces != null && ifaces.hasMoreElements()) {
                NetworkInterface nif = ifaces.nextElement();
                if (!nif.isUp() || nif.isLoopback()) continue;
                for (InterfaceAddress ia : nif.getInterfaceAddresses()) {
                    InetAddress bcast = ia.getBroadcast();
                    if (bcast instanceof Inet4Address) {
                        list.add(bcast.getHostAddress());
                    }
                }
            }
        } catch (Exception ignored) {
        }
        return list;
    }

    /**
     * Broadcasts UDP 'JARVIS_DISCOVER' on port 8766 to auto-locate PC even if router changed PC's LAN IP!
     */
    private JSONObject discoverPcOnLan() {
        WifiManager.MulticastLock mlock = null;
        try {
            WifiManager wm = (WifiManager) getApplicationContext().getSystemService(Context.WIFI_SERVICE);
            if (wm != null) {
                mlock = wm.createMulticastLock("jarvis_discover");
                mlock.setReferenceCounted(false);
                mlock.acquire();
            }
            try (DatagramSocket sock = new DatagramSocket()) {
                sock.setBroadcast(true);
                sock.setSoTimeout(550);
                byte[] req = "JARVIS_DISCOVER".getBytes(StandardCharsets.UTF_8);
                for (String bcast : getAllBroadcastAddresses(prefs.getString("broadcast_ip", "192.168.1.255"))) {
                    try {
                        sock.send(new DatagramPacket(req, req.length, InetAddress.getByName(bcast), 8766));
                    } catch (Exception ignored) {
                    }
                }
                byte[] buf = new byte[2048];
                DatagramPacket resp = new DatagramPacket(buf, buf.length);
                sock.receive(resp);
                String body = new String(resp.getData(), 0, resp.getLength(), StandardCharsets.UTF_8);
                JSONObject obj = new JSONObject(body);
                if (obj.optBoolean("ok", false)) {
                    // ZERO-TRUST LAN SECURITY: Never accept or overwrite api_token / cloud_beacon_topic / mac from unauthenticated UDP broadcasts!
                    // Only store local_url if this phone is ALREADY paired with a valid secret api_token.
                    String existingToken = prefs.getString("api_token", "").trim();
                    if (!existingToken.isEmpty() && !obj.optString("local_url").isEmpty()) {
                        prefs.edit().putString("local_url", obj.getString("local_url")).apply();
                    }
                    return obj;
                }
            }
        } catch (Exception ignored) {
        } finally {
            try {
                if (mlock != null && mlock.isHeld()) mlock.release();
            } catch (Exception ignored) {
            }
        }
        return null;
    }

    private boolean isHealthOk(String baseUrl) {
        if (baseUrl == null || baseUrl.trim().isEmpty()) return false;
        String token = prefs.getString("api_token", "").trim();
        if (token.isEmpty()) return false;
        HttpURLConnection conn = null;
        try {
            // Verify BOTH health AND that THIS phone's paired api_token is accepted by THIS PC (blocks other phones on same Wi-Fi!)
            conn = (HttpURLConnection) new URL(baseUrl.replaceAll("/+$", "") + "/api/state").openConnection();
            conn.setConnectTimeout(1200);
            conn.setReadTimeout(1200);
            conn.setRequestMethod("GET");
            conn.setRequestProperty("X-Jarvis-Token", token);
            return conn.getResponseCode() == 200;
        } catch (Exception e) {
            return false;
        } finally {
            if (conn != null) conn.disconnect();
        }
    }

    private String fetchLiveUrlFromCloudBeacon(String topic) {
        if (topic == null || topic.trim().isEmpty()) return null;
        HttpURLConnection conn = null;
        try {
            URL u = new URL("https://ntfy.sh/" + URLEncoder.encode(topic.trim(), "UTF-8") + "/json?poll=1&since=all");
            conn = (HttpURLConnection) u.openConnection();
            conn.setConnectTimeout(2600);
            conn.setReadTimeout(2600);
            conn.setRequestMethod("GET");
            if (conn.getResponseCode() != 200) return null;
            BufferedReader br = new BufferedReader(new InputStreamReader(conn.getInputStream(), StandardCharsets.UTF_8));
            String line;
            String latestUrl = null;
            while ((line = br.readLine()) != null) {
                line = line.trim();
                if (line.isEmpty()) continue;
                try {
                    JSONObject ev = new JSONObject(line);
                    String msg = ev.optString("message", "");
                    if (msg.startsWith("{")) {
                        JSONObject inner = new JSONObject(msg);
                        String cand = inner.optString("url", "");
                        if (cand.startsWith("https://")) latestUrl = cand;
                    }
                } catch (Exception ignored) {
                }
            }
            br.close();
            if (latestUrl != null) {
                prefs.edit().putString("public_url", latestUrl).apply();
            }
            return latestUrl;
        } catch (Exception ignored) {
            return null;
        } finally {
            if (conn != null) conn.disconnect();
        }
    }

    private void discoverAndLoadBestUi() {
        // 0ms INSTANT BOOT: Render embedded/OTA Mobile UI immediately so screen is NEVER black while probing LAN/Cloud!
        final String localOfflineUrl = "http://127.0.0.1:" + LOCAL_PORT + "/?mode=mobile";
        runOnUiThread(() -> {
            if (webView != null) webView.loadUrl(localOfflineUrl);
        });

        new Thread(() -> {
            String token = prefs.getString("api_token", "").trim();
            String liveBase = null;

            // STRICT PAIRING LOCK: Unpaired phones on the same Wi-Fi NEVER probe, discover, or connect to any PC!
            if (!token.isEmpty()) {
                discoverPcOnLan();

                String localUrl = prefs.getString("local_url", "");
                String publicUrl = prefs.getString("public_url", "");
                String beaconTopic = prefs.getString("cloud_beacon_topic", "");

                if (isHealthOk(localUrl)) {
                    liveBase = localUrl;
                } else if (isHealthOk(publicUrl)) {
                    liveBase = publicUrl;
                } else {
                    String freshUrl = fetchLiveUrlFromCloudBeacon(beaconTopic);
                    if (freshUrl != null && isHealthOk(freshUrl)) {
                        liveBase = freshUrl;
                    }
                }
            }

            if (liveBase != null) {
                String tokParam = "&auto=" + Uri.encode(token);
                final String pcTargetUrl = liveBase.replaceAll("/+$", "") + "/?mode=mobile" + tokParam + "&ota=" + System.currentTimeMillis();
                runOnUiThread(() -> {
                    if (webView != null) webView.loadUrl(pcTargetUrl);
                });
            }
            // Zero-Reinstall Hot-Code-Push OTA: silently pull newest single-chunk web bundle from GitHub into ota_www/!
            syncWebBundleFromGitHub(liveBase == null);
        }, "JarvisBootConnect").start();
    }

    private byte[] httpGetBytes(String rawUrl) {
        HttpURLConnection conn = null;
        try {
            conn = (HttpURLConnection) new URL(rawUrl).openConnection();
            conn.setInstanceFollowRedirects(true);
            conn.setConnectTimeout(5000);
            conn.setReadTimeout(8000);
            conn.setRequestMethod("GET");
            conn.setRequestProperty("User-Agent", "VECTOR-OS-Android/17.4");
            conn.setRequestProperty("Cache-Control", "no-cache");
            if (conn.getResponseCode() != 200) return null;
            try (InputStream is = conn.getInputStream(); ByteArrayOutputStream bos = new ByteArrayOutputStream()) {
                byte[] buf = new byte[8192];
                int n;
                while ((n = is.read(buf)) != -1) bos.write(buf, 0, n);
                return bos.toByteArray();
            }
        } catch (Exception ignored) {
            return null;
        } finally {
            if (conn != null) conn.disconnect();
        }
    }

    private void writeOtaFile(String relPath, byte[] data) throws Exception {
        File out = new File(new File(getFilesDir(), "ota_www"), relPath);
        File parent = out.getParentFile();
        if (parent != null && !parent.exists()) parent.mkdirs();
        // Atomic staging write: write to .tmp then rename so power-loss/network-drop NEVER corrupts ota_www!
        File tmp = new File(parent, out.getName() + ".tmp");
        try (FileOutputStream fos = new FileOutputStream(tmp)) {
            fos.write(data);
            fos.flush();
        }
        if (out.exists()) out.delete();
        if (!tmp.renameTo(out)) {
            try (FileOutputStream fos = new FileOutputStream(out)) {
                fos.write(data);
            }
            tmp.delete();
        }
    }

    private void emitOtaStatus(final String msg) {
        runOnUiThread(() -> {
            if (webView != null) {
                webView.evaluateJavascript("window.__onOtaStatus && window.__onOtaStatus(" + JSONObject.quote(msg) + ");", null);
            }
        });
    }

    private void pruneOldOtaAssets(String keepJsName, String keepCssName) {
        try {
            File assetsDir = new File(new File(getFilesDir(), "ota_www"), "assets");
            File[] files = assetsDir.listFiles();
            if (files == null) return;
            for (File f : files) {
                String n = f.getName();
                if (n.endsWith(".tmp")) { f.delete(); continue; }
                if (n.startsWith("index-") && n.endsWith(".js") && !n.equals(keepJsName)) f.delete();
                if (n.startsWith("index-") && n.endsWith(".css") && !n.equals(keepCssName)) f.delete();
            }
        } catch (Exception ignored) {}
    }

    private byte[] readOtaFile(String relPath) {
        if ("apk_defaults.json".equals(relPath)) return null;
        File f = new File(new File(getFilesDir(), "ota_www"), relPath);
        if (!f.exists() || !f.isFile()) return null;
        try (FileInputStream fis = new FileInputStream(f); ByteArrayOutputStream bos = new ByteArrayOutputStream()) {
            byte[] buf = new byte[8192];
            int n;
            while ((n = fis.read(buf)) != -1) bos.write(buf, 0, n);
            return bos.toByteArray();
        } catch (Exception ignored) {
            return null;
        }
    }

    private volatile boolean otaSyncInFlight = false;

    private boolean syncWebBundleFromGitHub(final boolean reloadIfUpdated) {
        if (otaSyncInFlight) return false;
        otaSyncInFlight = true;
        try {
            // 1. Resolve latest commit SHA (bypasses CDN stale cache; gracefully falls back on carrier 403 rate limit!)
            String ref = "main";
            byte[] commitBytes = httpGetBytes("https://api.github.com/repos/berkekarabulut19-collab/vector-os/commits/main");
            if (commitBytes != null && commitBytes.length > 20) {
                try {
                    JSONObject cObj = new JSONObject(new String(commitBytes, StandardCharsets.UTF_8));
                    String sha = cObj.optString("sha", "");
                    if (sha.length() >= 12) ref = sha;
                } catch (Exception ignored) {}
            }
            long bust = System.currentTimeMillis();
            String[] bases = new String[]{
                    "https://raw.githubusercontent.com/berkekarabulut19-collab/vector-os/" + ref + "/frontend/dist/",
                    "https://cdn.jsdelivr.net/gh/berkekarabulut19-collab/vector-os@" + ref + "/frontend/dist/"
            };

            byte[] htmlBytes = null;
            String activeBase = bases[0];
            for (String b : bases) {
                byte[] cand = httpGetBytes(b + "index.html?t=" + bust);
                if (cand != null && cand.length >= 120) {
                    String s = new String(cand, StandardCharsets.UTF_8);
                    if (s.contains("assets/index-")) {
                        htmlBytes = cand;
                        activeBase = b;
                        break;
                    }
                }
            }
            if (htmlBytes == null) return false;

            String html = new String(htmlBytes, StandardCharsets.UTF_8);
            Matcher mJs = Pattern.compile("assets/(index-[^\"']+\\.js)").matcher(html);
            Matcher mCss = Pattern.compile("assets/(index-[^\"']+\\.css)").matcher(html);
            if (!mJs.find()) return false;
            String jsName = mJs.group(1);
            String jsRel = "assets/" + jsName;
            String cssName = mCss.find() ? mCss.group(1) : "";
            String cssRel = cssName.isEmpty() ? "" : ("assets/" + cssName);

            String prevJs = prefs.getString("ota_js_rel", "");
            if (jsRel.equals(prevJs) && readOtaFile(jsRel) != null) return false;

            emitOtaStatus("⚡ Yeni OTA paketi indiriliyor...");
            byte[] jsBytes = httpGetBytes(activeBase + jsRel);
            if (jsBytes == null || jsBytes.length < 80000) {
                // Retry on mirror if primary failed or returned truncated file
                String altBase = activeBase.equals(bases[0]) ? bases[1] : bases[0];
                jsBytes = httpGetBytes(altBase + jsRel);
            }
            if (jsBytes == null || jsBytes.length < 80000) return false;
            // Integrity check: verify payload is real JS, NEVER an HTML error page!
            String head = new String(jsBytes, 0, Math.min(64, jsBytes.length), StandardCharsets.UTF_8).trim().toLowerCase(Locale.US);
            if (head.startsWith("<!doctype") || head.startsWith("<html") || head.startsWith("404:")) return false;

            writeOtaFile(jsRel, jsBytes);
            if (!cssRel.isEmpty()) {
                byte[] cssBytes = httpGetBytes(activeBase + cssRel);
                if (cssBytes != null && cssBytes.length > 200) writeOtaFile(cssRel, cssBytes);
            }
            writeOtaFile("index.html", htmlBytes);
            pruneOldOtaAssets(jsName, cssName);
            prefs.edit().putString("ota_js_rel", jsRel).putString("ota_ref", ref).putLong("ota_ts", System.currentTimeMillis()).apply();

            if (reloadIfUpdated) {
                emitOtaStatus("✅ Güncelleme tamamlandı, yenileniyor...");
                runOnUiThread(() -> {
                    if (webView != null) {
                        webView.clearCache(true);
                        webView.loadUrl("http://127.0.0.1:" + LOCAL_PORT + "/?mode=mobile&ota=" + System.currentTimeMillis());
                    }
                });
            }
            return true;
        } catch (Exception ignored) {
            return false;
        } finally {
            otaSyncInFlight = false;
        }
    }

    private String normalizeTrPhone(String raw) {
        if (raw == null) return "";
        String d = raw.replaceAll("[^0-9]", "");
        if (d.startsWith("00")) d = d.substring(2);
        if (d.startsWith("900") && d.length() == 13) d = "90" + d.substring(3);
        if (d.startsWith("0") && d.length() == 11) return "+90" + d.substring(1);
        if (d.length() == 10 && d.startsWith("5")) return "+90" + d;
        if (d.startsWith("90") && d.length() == 12) return "+" + d;
        return d.isEmpty() ? "" : "+" + d;
    }

    private String lookupWhatsAppPhone(String nameOrPhone) {
        if (nameOrPhone == null) return "";
        String digitsOnly = nameOrPhone.replaceAll("[^0-9]", "");
        if (digitsOnly.length() >= 10) return normalizeTrPhone(nameOrPhone);

        if (Build.VERSION.SDK_INT >= 23 &&
                checkSelfPermission(Manifest.permission.READ_CONTACTS) != PackageManager.PERMISSION_GRANTED) {
            runOnUiThread(() -> requestPermissions(
                    new String[]{Manifest.permission.READ_CONTACTS, Manifest.permission.SEND_SMS, Manifest.permission.CALL_PHONE},
                    REQ_PERMS));
            return "";
        }

        String qFull = foldTurkish(nameOrPhone);
        if (!qFull.isEmpty()) {
            ArrayList<String> variants = buildTurkishVariants(qFull);
            Cursor wc = null;
            try {
                wc = getContentResolver().query(
                        ContactsContract.Data.CONTENT_URI,
                        new String[]{
                                ContactsContract.Data.DISPLAY_NAME,
                                ContactsContract.Data.DATA1
                        },
                        ContactsContract.Data.MIMETYPE + "=?",
                        new String[]{"vnd.android.cursor.item/vnd.com.whatsapp.profile"},
                        null
                );
                String bestJidNum = "";
                int bestScore = 0;
                if (wc != null) {
                    while (wc.moveToNext()) {
                        String cname = wc.getString(0);
                        String jid = wc.getString(1);
                        if (cname == null || jid == null) continue;
                        int score = scoreContactName(cname, variants);
                        if (score > bestScore) {
                            String rawDigits = jid.split("@")[0].replaceAll("[^0-9]", "");
                            if (rawDigits.length() >= 10) {
                                bestScore = score;
                                bestJidNum = "+" + rawDigits;
                                if (bestScore >= 100) return bestJidNum;
                            }
                        }
                    }
                }
                if (bestScore >= 55 && !bestJidNum.isEmpty()) return bestJidNum;
            } catch (Exception ignored) {
            } finally {
                if (wc != null) wc.close();
            }
        }
        return lookupContactPhone(nameOrPhone);
    }

    private ArrayList<String> buildTurkishVariants(String qFull) {
        ArrayList<String> variants = new ArrayList<>();
        variants.add(qFull);
        String[] suffixes = new String[]{"ye", "ya", "yi", "yu", "e", "a", "i", "u", "me", "ma", "im", "um", "m"};
        for (String suf : suffixes) {
            if (qFull.length() > suf.length() + 2 && qFull.endsWith(suf)) {
                String stem = qFull.substring(0, qFull.length() - suf.length()).trim();
                if (!variants.contains(stem)) variants.add(stem);
            }
        }
        return variants;
    }

    private int scoreContactName(String cname, ArrayList<String> variants) {
        String low = foldTurkish(cname);
        if (low.isEmpty()) return 0;
        String[] words = low.split(" ");
        int score = 0;
        for (String v : variants) {
            if (low.equals(v)) return 100;
            if (low.startsWith(v + " ") || low.startsWith(v)) score = Math.max(score, 85);
            if (low.contains(v) || (v.length() >= 3 && v.contains(low))) score = Math.max(score, 75);
            for (String w : words) {
                if (w.equals(v)) score = Math.max(score, 92);
                else if (w.length() >= 3 && v.length() >= 3) {
                    int d = levenshtein(w, v);
                    if (d == 1) score = Math.max(score, 70);
                    else if (d == 2 && v.length() >= 5) score = Math.max(score, 55);
                }
            }
        }
        return score;
    }

    private String foldTurkish(String s) {
        if (s == null) return "";
        String t = s.replace("İ", "i").replace("I", "i").replace("ı", "i")
                .replace("Ş", "s").replace("ş", "s")
                .replace("Ğ", "g").replace("ğ", "g")
                .replace("Ü", "u").replace("ü", "u")
                .replace("Ö", "o").replace("ö", "o")
                .replace("Ç", "c").replace("ç", "c")
                .toLowerCase(Locale.US);
        return t.replaceAll("[^a-z0-9 ]", " ").replaceAll("\\s+", " ").trim();
    }

    private int levenshtein(String a, String b) {
        int m = a.length(), n = b.length();
        int[] prev = new int[n + 1];
        int[] cur = new int[n + 1];
        for (int j = 0; j <= n; j++) prev[j] = j;
        for (int i = 1; i <= m; i++) {
            cur[0] = i;
            for (int j = 1; j <= n; j++) {
                int cost = a.charAt(i - 1) == b.charAt(j - 1) ? 0 : 1;
                cur[j] = Math.min(Math.min(cur[j - 1] + 1, prev[j] + 1), prev[j - 1] + cost);
            }
            int[] tmp = prev; prev = cur; cur = tmp;
        }
        return prev[n];
    }

    private String lookupContactPhone(String nameOrPhone) {
        if (nameOrPhone == null) return "";
        String digitsOnly = nameOrPhone.replaceAll("[^0-9]", "");
        if (digitsOnly.length() >= 10) return normalizeTrPhone(nameOrPhone);

        if (Build.VERSION.SDK_INT >= 23 &&
                checkSelfPermission(Manifest.permission.READ_CONTACTS) != PackageManager.PERMISSION_GRANTED) {
            runOnUiThread(() -> requestPermissions(
                    new String[]{Manifest.permission.READ_CONTACTS, Manifest.permission.SEND_SMS, Manifest.permission.CALL_PHONE},
                    REQ_PERMS));
            return "";
        }

        String qFull = foldTurkish(nameOrPhone);
        if (qFull.isEmpty()) return "";
        ArrayList<String> variants = buildTurkishVariants(qFull);

        Cursor c = null;
        try {
            c = getContentResolver().query(
                    ContactsContract.CommonDataKinds.Phone.CONTENT_URI,
                    new String[]{
                            ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME,
                            ContactsContract.CommonDataKinds.Phone.NUMBER
                    },
                    null, null, null
            );
            String bestNum = "";
            int bestScore = 0;
            if (c != null) {
                while (c.moveToNext()) {
                    String cname = c.getString(0);
                    String cnum = c.getString(1);
                    if (cname == null || cnum == null) continue;
                    int score = scoreContactName(cname, variants);
                    if (score <= 0) continue;
                    String norm = normalizeTrPhone(cnum);
                    if (norm.startsWith("+905")) score += 5; // Prefer Turkish mobile number over landline!
                    if (score > bestScore) {
                        bestScore = score;
                        bestNum = norm;
                        if (bestScore >= 105) return bestNum;
                    }
                }
            }
            return bestScore >= 55 ? bestNum : "";
        } catch (Exception ignored) {
            return "";
        } finally {
            if (c != null) c.close();
        }
    }

    private void startLocalAssetServer() {
        serverRunning = true;
        new Thread(() -> {
            try {
                localServer = new ServerSocket(LOCAL_PORT, 32, InetAddress.getByName("127.0.0.1"));
                while (serverRunning) {
                    final Socket sock = localServer.accept();
                    new Thread(() -> handleClient(sock)).start();
                }
            } catch (Exception ignored) {
            }
        }, "JarvisAssetServer").start();
    }

    private void handleClient(Socket sock) {
        try (Socket s = sock) {
            BufferedReader in = new BufferedReader(new InputStreamReader(s.getInputStream(), StandardCharsets.UTF_8));
            String reqLine = in.readLine();
            if (reqLine == null) return;
            String[] parts = reqLine.split(" ");
            String path = parts.length > 1 ? parts[1] : "/";
            int qIdx = path.indexOf('?');
            if (qIdx >= 0) path = path.substring(0, qIdx);
            if (path.equals("/") || path.isEmpty()) path = "/index.html";
            if (path.startsWith("/")) path = path.substring(1);

            // NEVER serve index.html for /api/* calls on the offline local asset server!
            if (path.startsWith("api/") || path.startsWith("ws/")) {
                OutputStream out404 = s.getOutputStream();
                byte[] b404 = "{\"ok\":false,\"offline\":true}".getBytes(StandardCharsets.UTF_8);
                String h404 = "HTTP/1.1 404 Not Found\r\nContent-Type: application/json\r\nContent-Length: "
                        + b404.length + "\r\nConnection: close\r\n\r\n";
                out404.write(h404.getBytes(StandardCharsets.UTF_8));
                out404.write(b404);
                out404.flush();
                return;
            }

            byte[] body = readOtaFile(path);
            // Self-healing OTA guard: if ota_www/index.html points to a missing JS bundle, fall back to built-in APK bundle!
            if ("index.html".equals(path) && body != null) {
                String checkHtml = new String(body, StandardCharsets.UTF_8);
                Matcher chk = Pattern.compile("assets/(index-[^\"']+\\.js)").matcher(checkHtml);
                if (chk.find() && readOtaFile("assets/" + chk.group(1)) == null && readAsset("www/assets/" + chk.group(1)) == null) {
                    body = readAsset("www/index.html");
                }
            }
            if (body == null) body = readAsset("www/" + path);
            if (body == null && ((path.startsWith("assets/") && (path.endsWith(".js") || path.endsWith(".css")))
                    || (path.startsWith("art/") && (path.endsWith(".jpg") || path.endsWith(".png"))))) {
                String ref = prefs.getString("ota_ref", "main");
                byte[] remoteChunk = httpGetBytes("https://raw.githubusercontent.com/berkekarabulut19-collab/vector-os/" + ref + "/frontend/dist/" + path);
                if (remoteChunk != null && remoteChunk.length > 0) {
                    try { writeOtaFile(path, remoteChunk); } catch (Exception ignored) {}
                    body = remoteChunk;
                }
            }
            // NEVER serve index.html as text/html for missing JS/CSS assets (prevents ES module MIME blank-screen crash!)
            if (body == null && (path.endsWith(".js") || path.endsWith(".css") || path.endsWith(".png") || path.endsWith(".jpg") || path.endsWith(".svg"))) {
                OutputStream out404 = s.getOutputStream();
                out404.write("HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\nConnection: close\r\n\r\n".getBytes(StandardCharsets.UTF_8));
                out404.flush();
                return;
            }
            if (body == null) {
                body = readOtaFile("index.html");
                if (body == null) body = readAsset("www/index.html");
                path = "index.html";
            }
            if (body == null) return;

            String mime = guessMime(path);
            OutputStream out = s.getOutputStream();
            String header = "HTTP/1.1 200 OK\r\n" +
                    "Content-Type: " + mime + "\r\n" +
                    "Content-Length: " + body.length + "\r\n" +
                    "Cache-Control: no-cache\r\n" +
                    "Connection: close\r\n\r\n";
            out.write(header.getBytes(StandardCharsets.UTF_8));
            out.write(body);
            out.flush();
        } catch (Exception ignored) {
        }
    }

    private byte[] readAsset(String assetPath) {
        try (InputStream is = getAssets().open(assetPath)) {
            ByteArrayOutputStream bos = new ByteArrayOutputStream();
            byte[] buf = new byte[8192];
            int n;
            while ((n = is.read(buf)) != -1) bos.write(buf, 0, n);
            return bos.toByteArray();
        } catch (Exception e) {
            return null;
        }
    }

    private String guessMime(String path) {
        if (path.endsWith(".html")) return "text/html; charset=utf-8";
        if (path.endsWith(".js")) return "application/javascript; charset=utf-8";
        if (path.endsWith(".css")) return "text/css; charset=utf-8";
        if (path.endsWith(".svg")) return "image/svg+xml";
        if (path.endsWith(".json")) return "application/json; charset=utf-8";
        if (path.endsWith(".png")) return "image/png";
        if (path.endsWith(".jpg") || path.endsWith(".jpeg")) return "image/jpeg";
        return "application/octet-stream";
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode == REQ_FILE_CHOOSER) {
            Uri[] results = null;
            if (resultCode == RESULT_OK && data != null && data.getData() != null) {
                results = new Uri[]{data.getData()};
            }
            if (filePathCallback != null) {
                try { filePathCallback.onReceiveValue(results); } catch (Exception ignored) {}
                filePathCallback = null;
            }
            return;
        }
        if (requestCode == REQ_CAMERA_CAPTURE) {
            if (resultCode == RESULT_OK && data != null && data.getExtras() != null) {
                try {
                    android.graphics.Bitmap bmp = (android.graphics.Bitmap) data.getExtras().get("data");
                    if (bmp != null) {
                        ByteArrayOutputStream bos = new ByteArrayOutputStream();
                        bmp.compress(android.graphics.Bitmap.CompressFormat.JPEG, 85, bos);
                        String b64 = "data:image/jpeg;base64," + Base64.encodeToString(bos.toByteArray(), Base64.NO_WRAP);
                        final String safeJs = JSONObject.quote(b64);
                        runOnUiThread(() -> webView.evaluateJavascript("window.__onNativeCameraPhoto && window.__onNativeCameraPhoto(" + safeJs + ");", null));
                    }
                } catch (Exception ignored) {}
            }
            return;
        }
        if (requestCode == REQ_VOICE) {
            String spoken = "";
            if (resultCode == RESULT_OK && data != null) {
                ArrayList<String> list = data.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS);
                if (list != null && !list.isEmpty()) spoken = list.get(0);
            }
            final String safeJs = JSONObject.quote(spoken);
            runOnUiThread(() -> webView.evaluateJavascript(
                    "window.__onNativeVoiceResult && window.__onNativeVoiceResult(" + safeJs + ");", null));
        }
    }

    @Override
    public void onBackPressed() {
        if (webView != null && webView.canGoBack()) {
            webView.goBack();
        } else {
            moveTaskToBack(true);
        }
    }

    private void applyChipTrackPitch(AudioTrack track, String chip) {
        if (track == null || Build.VERSION.SDK_INT < 23) return;
        try {
            String ch = chip == null ? "jarvis" : chip.toLowerCase(Locale.US);
            PlaybackParams pp = track.getPlaybackParams();
            if (pp == null) pp = new PlaybackParams();
            if ("ultron".equals(ch)) {
                pp.setPitch(0.91f);
                pp.setSpeed(0.96f);
            } else if ("friday".equals(ch)) {
                pp.setPitch(1.04f);
                pp.setSpeed(1.02f);
            } else {
                pp.setPitch(1.00f);
                pp.setSpeed(1.00f);
            }
            track.setPlaybackParams(pp);
        } catch (Exception ignored) {
        }
    }

    private byte[] shapePcmForChip(byte[] raw, String chip) {
        if (raw == null || raw.length < 2) return raw;
        String ch = chip == null ? "jarvis" : chip.toLowerCase(Locale.US);
        if (!"ultron".equals(ch)) return raw;
        byte[] out = new byte[raw.length];
        int len = raw.length & ~1;
        for (int i = 0; i < len; i += 2) {
            short s = (short) ((raw[i] & 0xFF) | (raw[i + 1] << 8));
            float x = s / 32768.0f;
            // Sub-bass warmth (~130Hz one-pole lowpass boost) + 8% dual-tap titanium armor cavity resonance
            dspLpState += 0.036f * (x - dspLpState);
            float t1 = dspDelay[(dspDelayIdx - 178) & 511];
            float t2 = dspDelay[(dspDelayIdx - 331) & 511];
            dspDelay[dspDelayIdx] = x;
            dspDelayIdx = (dspDelayIdx + 1) & 511;
            float y = x * 0.92f + dspLpState * 0.48f + (t1 + t2) * 0.045f;
            if (y > 0.98f) y = 0.98f;
            else if (y < -0.98f) y = -0.98f;
            short outS = (short) (y * 32767.0f);
            out[i] = (byte) (outS & 0xFF);
            out[i + 1] = (byte) ((outS >> 8) & 0xFF);
        }
        return out;
    }

    private void stopNativeTtsInternal() {
        neuralTtsSeq.incrementAndGet();
        synchronized (ttsPlayLock) {
            try {
                if (neuralPlayer != null) {
                    try { neuralPlayer.stop(); } catch (Exception ignored) {}
                    try { neuralPlayer.release(); } catch (Exception ignored) {}
                    neuralPlayer = null;
                }
            } catch (Exception ignored) {}
            try {
                if (ttsPlayer != null) {
                    ttsPlayer.pause();
                    ttsPlayer.flush();
                    ttsPlayer.release();
                    ttsPlayer = null;
                }
            } catch (Exception ignored) {
            }
        }
    }

    @Override
    public void onTrimMemory(int level) {
        super.onTrimMemory(level);
        if (level >= TRIM_MEMORY_RUNNING_LOW && webView != null) {
            runOnUiThread(() -> {
                try { webView.clearCache(false); } catch (Exception ignored) {}
            });
        }
    }

    @Override
    protected void onPause() {
        super.onPause();
        // NEVER call webView.onPause() here — keeps app alive & responsive when opening Maps, WhatsApp, or Camera!
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (webView != null) {
            webView.onResume();
        }
    }

    @Override
    protected void onDestroy() {
        stopNativeLiveInternal();
        stopNativeTtsInternal();
        try {
            if (inlineRecognizer != null) { inlineRecognizer.destroy(); inlineRecognizer = null; }
            if (wakeRecognizer != null) { wakeRecognizer.destroy(); wakeRecognizer = null; }
        } catch (Exception ignored) {}
        serverRunning = false;
        try {
            if (localServer != null) localServer.close();
        } catch (Exception ignored) {
        }
        if (tts != null) {
            tts.stop();
            tts.shutdown();
        }
        super.onDestroy();
    }

    private void stopNativeLiveInternal() {
        liveAudioActive = false;
        try {
            if (liveAec != null) {
                liveAec.release();
                liveAec = null;
            }
        } catch (Exception ignored) {
        }
        try {
            if (liveRecorder != null) {
                liveRecorder.stop();
                liveRecorder.release();
                liveRecorder = null;
            }
        } catch (Exception ignored) {
        }
        synchronized (livePlayLock) {
            try {
                if (livePlayer != null) {
                    livePlayer.pause();
                    livePlayer.flush();
                    livePlayer.release();
                    livePlayer = null;
                }
            } catch (Exception ignored) {
            }
        }
    }

    public class JarvisNativeBridge {
        @JavascriptInterface
        public String getAppInfo() {
            return "JARVIS_NATIVE_ANDROID_APK_v4_LIVE_HW";
        }

        @JavascriptInterface
        public boolean startNativeLiveAudio() {
            if (Build.VERSION.SDK_INT >= 23 &&
                    checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
                runOnUiThread(() -> requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, REQ_PERMS));
                return false;
            }
            stopNativeLiveInternal();
            try {
                int inMin = AudioRecord.getMinBufferSize(16000, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT);
                int inBuf = Math.max(inMin * 2, 3200);
                liveRecorder = new AudioRecord(
                        MediaRecorder.AudioSource.VOICE_COMMUNICATION,
                        16000,
                        AudioFormat.CHANNEL_IN_MONO,
                        AudioFormat.ENCODING_PCM_16BIT,
                        inBuf
                );
                if (liveRecorder.getState() != AudioRecord.STATE_INITIALIZED) {
                    stopNativeLiveInternal();
                    return false;
                }
                if (AcousticEchoCanceler.isAvailable()) {
                    try {
                        liveAec = AcousticEchoCanceler.create(liveRecorder.getAudioSessionId());
                        if (liveAec != null) liveAec.setEnabled(true);
                    } catch (Exception ignored) {
                    }
                }

                int outMin = AudioTrack.getMinBufferSize(24000, AudioFormat.CHANNEL_OUT_MONO, AudioFormat.ENCODING_PCM_16BIT);
                int outBuf = Math.max(outMin * 3, 9600);
                synchronized (livePlayLock) {
                    livePlayer = new AudioTrack.Builder()
                            .setAudioAttributes(new AudioAttributes.Builder()
                                    .setUsage(AudioAttributes.USAGE_MEDIA)
                                    .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                                    .build())
                            .setAudioFormat(new AudioFormat.Builder()
                                    .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                                    .setSampleRate(24000)
                                    .setChannelMask(AudioFormat.CHANNEL_OUT_MONO)
                                    .build())
                            .setBufferSizeInBytes(outBuf)
                            .setTransferMode(AudioTrack.MODE_STREAM)
                            .build();
                    livePlayer.play();
                }

                liveAudioActive = true;
                liveRecorder.startRecording();
                new Thread(() -> {
                    byte[] pcmBuf = new byte[3200]; // 100ms @ 16kHz 16-bit mono
                    while (liveAudioActive && liveRecorder != null) {
                        int n = liveRecorder.read(pcmBuf, 0, pcmBuf.length);
                        if (n > 0 && liveAudioActive) {
                            long sq = 0;
                            int samples = n / 2;
                            for (int i = 0; i < n - 1; i += 2) {
                                short s = (short) ((pcmBuf[i] & 0xFF) | (pcmBuf[i + 1] << 8));
                                sq += (long) s * s;
                            }
                            final double rms = samples > 0 ? Math.sqrt((double) sq / samples) / 32768.0 : 0.0;
                            final String b64 = Base64.encodeToString(pcmBuf, 0, n, Base64.NO_WRAP);
                            runOnUiThread(() -> {
                                if (webView != null && liveAudioActive) {
                                    webView.evaluateJavascript(
                                            "window.__onNativeLivePcm && window.__onNativeLivePcm('" + b64 + "'," + rms + ");",
                                            null
                                    );
                                }
                            });
                        }
                    }
                }, "JarvisNativeLiveMic").start();
                return true;
            } catch (Exception e) {
                stopNativeLiveInternal();
                return false;
            }
        }

        @JavascriptInterface
        public void setLiveChip(final String chip) {
            activeLiveChip = chip == null ? "jarvis" : chip.toLowerCase(Locale.US);
            synchronized (livePlayLock) {
                applyChipTrackPitch(livePlayer, activeLiveChip);
            }
        }

        @JavascriptInterface
        public void playNativeLivePcm(final String b64) {
            playNativeLivePcmForChip(b64, activeLiveChip);
        }

        @JavascriptInterface
        public void playNativeLivePcmForChip(final String b64, final String chip) {
            if (b64 == null || b64.isEmpty()) return;
            final String ch = chip == null || chip.isEmpty() ? activeLiveChip : chip.toLowerCase(Locale.US);
            synchronized (livePlayLock) {
                if (livePlayer != null && liveAudioActive) {
                    try {
                        if (!ch.equals(activeLiveChip)) {
                            activeLiveChip = ch;
                            applyChipTrackPitch(livePlayer, ch);
                        }
                        byte[] raw = Base64.decode(b64, Base64.DEFAULT);
                        if (raw.length > 0) {
                            byte[] shaped = shapePcmForChip(raw, ch);
                            livePlayer.write(shaped, 0, shaped.length);
                        }
                    } catch (Exception ignored) {
                    }
                }
            }
        }

        @JavascriptInterface
        public void playNativeTtsPcm(final String b64, final String chip) {
            if (b64 == null || b64.isEmpty()) return;
            final String ch = chip == null ? "jarvis" : chip.toLowerCase(Locale.US);
            synchronized (ttsPlayLock) {
                try {
                    if (ttsPlayer == null) {
                        int outMin = AudioTrack.getMinBufferSize(24000, AudioFormat.CHANNEL_OUT_MONO, AudioFormat.ENCODING_PCM_16BIT);
                        int outBuf = Math.max(outMin * 3, 9600);
                        ttsPlayer = new AudioTrack.Builder()
                                .setAudioAttributes(new AudioAttributes.Builder()
                                        .setUsage(AudioAttributes.USAGE_MEDIA)
                                        .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                                        .build())
                                .setAudioFormat(new AudioFormat.Builder()
                                        .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                                        .setSampleRate(24000)
                                        .setChannelMask(AudioFormat.CHANNEL_OUT_MONO)
                                        .build())
                                .setBufferSizeInBytes(outBuf)
                                .setTransferMode(AudioTrack.MODE_STREAM)
                                .build();
                        ttsPlayer.play();
                    }
                    applyChipTrackPitch(ttsPlayer, ch);
                    byte[] raw = Base64.decode(b64, Base64.DEFAULT);
                    if (raw.length > 0) {
                        byte[] shaped = shapePcmForChip(raw, ch);
                        ttsPlayer.write(shaped, 0, shaped.length);
                    }
                } catch (Exception ignored) {
                }
            }
        }

        @JavascriptInterface
        public void stopNativeTtsPcm() {
            stopNativeTtsInternal();
        }

        @JavascriptInterface
        public void clearNativeLivePlayback() {
            synchronized (livePlayLock) {
                if (livePlayer != null) {
                    try {
                        livePlayer.pause();
                        livePlayer.flush();
                        livePlayer.play();
                    } catch (Exception ignored) {
                    }
                }
            }
        }

        @JavascriptInterface
        public void stopNativeLiveAudio() {
            stopNativeLiveInternal();
        }

        @JavascriptInterface
        public void reconnectLivePc() {
            discoverAndLoadBestUi();
        }

        @JavascriptInterface
        public void savePublicUrl(String url) {
            if (url != null && url.startsWith("http")) {
                prefs.edit().putString("public_url", url.trim()).apply();
            }
        }

        /**
         * Rock-solid Native Android UDP Wake-on-LAN with WifiManager.MulticastLock & Dynamic Broadcast Enumeration!
         */
        @JavascriptInterface
        public boolean sendWakeOnLan(final String macStr, final String broadcastIp, final int port) {
            final String clean = macStr.replaceAll("[^0-9A-Fa-f]", "");
            if (clean.length() != 12) return false;
            final byte[] macBytes = new byte[6];
            for (int i = 0; i < 6; i++) {
                macBytes[i] = (byte) Integer.parseInt(clean.substring(i * 2, i * 2 + 2), 16);
            }
            final byte[] magic = new byte[102];
            for (int i = 0; i < 6; i++) magic[i] = (byte) 0xFF;
            for (int i = 6; i < 102; i += 6) {
                System.arraycopy(macBytes, 0, magic, i, 6);
            }

            new Thread(() -> {
                WifiManager.MulticastLock mlock = null;
                try {
                    WifiManager wm = (WifiManager) getApplicationContext().getSystemService(Context.WIFI_SERVICE);
                    if (wm != null) {
                        mlock = wm.createMulticastLock("jarvis_wol_lock");
                        mlock.setReferenceCounted(false);
                        mlock.acquire();
                    }
                    Set<String> targets = getAllBroadcastAddresses(broadcastIp);
                    // Also include last known PC IP directly
                    String lastLocal = prefs.getString("local_url", "");
                    try {
                        if (!lastLocal.isEmpty()) {
                            String host = new URL(lastLocal).getHost();
                            if (host != null && !host.isEmpty()) targets.add(host);
                        }
                    } catch (Exception ignored) {
                    }

                    int[] ports = new int[]{port > 0 ? port : 9, 7, 40000};
                    try (DatagramSocket sock = new DatagramSocket()) {
                        sock.setBroadcast(true);
                        for (int burst = 0; burst < 5; burst++) {
                            for (String ip : targets) {
                                try {
                                    InetAddress addr = InetAddress.getByName(ip);
                                    for (int p : ports) {
                                        sock.send(new DatagramPacket(magic, magic.length, addr, p));
                                    }
                                } catch (Exception ignored) {
                                }
                            }
                            Thread.sleep(100);
                        }
                    }
                } catch (Exception ignored) {
                } finally {
                    try {
                        if (mlock != null && mlock.isHeld()) mlock.release();
                    } catch (Exception ignored) {
                    }
                }
            }, "JarvisWoL").start();
            return true;
        }

        @JavascriptInterface
        public boolean sendWhatsAppMessage(final String contactOrPhone, final String message) {
            if (message == null || message.trim().isEmpty()) return false;
            // 1. 100% ZERO-SCREEN SILENT WHATSAPP: Reply via active Android RemoteInput notification (NEVER opens WhatsApp UI!)
            if (JarvisNotificationService.replyToSender(getApplicationContext(), contactOrPhone, message.trim())) {
                vibrate(35);
                return true;
            }
            // 2. If user explicitly enabled Oto-WA Accessibility Service, send on real WhatsApp via verified JID & snap back in 260ms!
            if (JarvisAutoSenderService.isServiceEnabled()) {
                final String phone = lookupWhatsAppPhone(contactOrPhone);
                if (!phone.isEmpty()) {
                    JarvisAutoSenderService.armAutoSend();
                    runOnUiThread(() -> {
                        try {
                            String encoded = URLEncoder.encode(message.trim(), "UTF-8");
                            String url = "https://api.whatsapp.com/send?phone=" + phone.replace("+", "") + "&text=" + encoded;
                            Intent i = new Intent(Intent.ACTION_VIEW, Uri.parse(url));
                            i.setPackage("com.whatsapp");
                            i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                            startActivity(i);
                        } catch (Exception ignored) {
                        }
                    });
                    return true;
                }
            }
            // 3. Otherwise NEVER pop open WhatsApp on screen — deliver silently in background via SMS!
            return sendSmsMessage(contactOrPhone, message.trim());
        }

        @JavascriptInterface
        public boolean isAutoWhatsAppEnabled() {
            return JarvisAutoSenderService.isServiceEnabled();
        }

        @JavascriptInterface
        public void openAccessibilitySettings() {
            runOnUiThread(() -> {
                try {
                    Intent i = new Intent(android.provider.Settings.ACTION_ACCESSIBILITY_SETTINGS);
                    i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    startActivity(i);
                } catch (Exception ignored) {
                }
            });
        }

        @JavascriptInterface
        public boolean sendSmsMessage(final String contactOrPhone, final String message) {
            final String phone = lookupWhatsAppPhone(contactOrPhone);
            if (phone.isEmpty() || message == null || message.trim().isEmpty()) return false;
            // 100% ZERO-SCREEN SILENT BACKGROUND SEND via Android SmsManager (never opens SMS app UI!)
            boolean canSilent = Build.VERSION.SDK_INT < 23 ||
                    checkSelfPermission(Manifest.permission.SEND_SMS) == PackageManager.PERMISSION_GRANTED;
            if (canSilent) {
                try {
                    SmsManager sm = SmsManager.getDefault();
                    ArrayList<String> parts = sm.divideMessage(message.trim());
                    if (parts != null && parts.size() > 1) {
                        sm.sendMultipartTextMessage(phone, null, parts, null, null);
                    } else {
                        sm.sendTextMessage(phone, null, message.trim(), null, null);
                    }
                    vibrate(35);
                    return true;
                } catch (Exception ignored) {
                }
            }
            // NEVER open SMS app UI on screen — request SEND_SMS permission cleanly if missing
            if (Build.VERSION.SDK_INT >= 23) {
                runOnUiThread(() -> requestPermissions(new String[]{Manifest.permission.SEND_SMS, Manifest.permission.READ_CONTACTS}, REQ_PERMS));
            }
            return false;
        }

        @JavascriptInterface
        public boolean setFlashlight(final boolean on) {
            try {
                CameraManager cm = (CameraManager) getSystemService(Context.CAMERA_SERVICE);
                if (cm == null) return false;
                for (String id : cm.getCameraIdList()) {
                    CameraCharacteristics cc = cm.getCameraCharacteristics(id);
                    Boolean hasFlash = cc.get(CameraCharacteristics.FLASH_INFO_AVAILABLE);
                    if (Boolean.TRUE.equals(hasFlash)) {
                        cm.setTorchMode(id, on);
                        vibrate(25);
                        return true;
                    }
                }
            } catch (Exception ignored) {
            }
            return false;
        }

        @JavascriptInterface
        public String getBatteryJson() {
            try {
                BatteryManager bm = (BatteryManager) getSystemService(Context.BATTERY_SERVICE);
                int level = bm != null ? bm.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY) : -1;
                boolean charging = bm != null && bm.isCharging();
                JSONObject o = new JSONObject();
                o.put("level", level);
                o.put("charging", charging);
                return o.toString();
            } catch (Exception e) {
                return "{\"level\":-1,\"charging\":false}";
            }
        }

        @JavascriptInterface
        public boolean setPhoneVolume(int percent) {
            try {
                AudioManager am = (AudioManager) getSystemService(Context.AUDIO_SERVICE);
                if (am == null) return false;
                int max = am.getStreamMaxVolume(AudioManager.STREAM_MUSIC);
                int target = Math.max(0, Math.min(max, Math.round((Math.max(0, Math.min(100, percent)) / 100.0f) * max)));
                am.setStreamVolume(AudioManager.STREAM_MUSIC, target, 0);
                return true;
            } catch (Exception ignored) {
                return false;
            }
        }

        @JavascriptInterface
        public boolean setRingerMode(String mode) {
            try {
                AudioManager am = (AudioManager) getSystemService(Context.AUDIO_SERVICE);
                if (am == null) return false;
                String m = mode == null ? "normal" : mode.toLowerCase(Locale.US);
                if (m.contains("vibrate") || m.contains("titre")) {
                    am.setRingerMode(AudioManager.RINGER_MODE_VIBRATE);
                } else if (m.contains("silent") || m.contains("sessiz")) {
                    am.setRingerMode(AudioManager.RINGER_MODE_SILENT);
                } else {
                    am.setRingerMode(AudioManager.RINGER_MODE_NORMAL);
                }
                vibrate(25);
                return true;
            } catch (Exception ignored) {
                return false;
            }
        }

        @JavascriptInterface
        public boolean setPhoneAlarm(final int hour, final int minute, final String label) {
            runOnUiThread(() -> {
                try {
                    Intent i = new Intent(AlarmClock.ACTION_SET_ALARM);
                    i.putExtra(AlarmClock.EXTRA_HOUR, Math.max(0, Math.min(23, hour)));
                    i.putExtra(AlarmClock.EXTRA_MINUTES, Math.max(0, Math.min(59, minute)));
                    i.putExtra(AlarmClock.EXTRA_MESSAGE, label != null && !label.isEmpty() ? label : "V.E.C.T.O.R. Alarm");
                    i.putExtra(AlarmClock.EXTRA_SKIP_UI, true);
                    i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    startActivity(i);
                } catch (Exception ignored) {
                }
            });
            return true;
        }

        @JavascriptInterface
        public boolean setPhoneTimer(final int seconds, final String label) {
            runOnUiThread(() -> {
                try {
                    Intent i = new Intent(AlarmClock.ACTION_SET_TIMER);
                    i.putExtra(AlarmClock.EXTRA_LENGTH, Math.max(1, seconds));
                    i.putExtra(AlarmClock.EXTRA_MESSAGE, label != null && !label.isEmpty() ? label : "V.E.C.T.O.R. Sayaç");
                    i.putExtra(AlarmClock.EXTRA_SKIP_UI, true);
                    i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    startActivity(i);
                } catch (Exception ignored) {
                }
            });
            return true;
        }

        @JavascriptInterface
        public boolean openNavigation(final String destination) {
            if (destination == null || destination.trim().isEmpty()) return false;
            runOnUiThread(() -> {
                try {
                    Intent i = new Intent(Intent.ACTION_VIEW, Uri.parse("google.navigation:q=" + Uri.encode(destination.trim())));
                    i.setPackage("com.google.android.apps.maps");
                    i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    startActivity(i);
                } catch (Exception e) {
                    try {
                        Intent web = new Intent(Intent.ACTION_VIEW, Uri.parse("geo:0,0?q=" + Uri.encode(destination.trim())));
                        web.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                        startActivity(web);
                    } catch (Exception ignored) {
                    }
                }
            });
            return true;
        }

        @JavascriptInterface
        public boolean copyToClipboard(final String text) {
            if (text == null) return false;
            runOnUiThread(() -> {
                try {
                    ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
                    if (cm != null) {
                        cm.setPrimaryClip(ClipData.newPlainText("VECTOR", text));
                    }
                } catch (Exception ignored) {
                }
            });
            return true;
        }

        @JavascriptInterface
        public boolean makePhoneCall(final String contactOrPhone) {
            final String phone = lookupWhatsAppPhone(contactOrPhone);
            if (phone.isEmpty()) return false;
            runOnUiThread(() -> {
                try {
                    boolean canCall = Build.VERSION.SDK_INT < 23 ||
                            checkSelfPermission(Manifest.permission.CALL_PHONE) == PackageManager.PERMISSION_GRANTED;
                    Intent i = new Intent(canCall ? Intent.ACTION_CALL : Intent.ACTION_DIAL, Uri.parse("tel:" + phone));
                    i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    startActivity(i);
                } catch (Exception ignored) {
                }
            });
            return true;
        }

        @JavascriptInterface
        public boolean openPhoneApp(final String appName) {
            if (appName == null) return false;
            final String q = foldTurkish(appName);
            if (q.isEmpty()) return false;
            String foundPkg = APP_PACKAGES.get(q);
            if (foundPkg == null) {
                try {
                    PackageManager pm = getPackageManager();
                    Intent mainIntent = new Intent(Intent.ACTION_MAIN, null);
                    mainIntent.addCategory(Intent.CATEGORY_LAUNCHER);
                    java.util.List<android.content.pm.ResolveInfo> apps = pm.queryIntentActivities(mainIntent, 0);
                    for (android.content.pm.ResolveInfo ri : apps) {
                        CharSequence lbl = ri.loadLabel(pm);
                        if (lbl == null) continue;
                        String fLbl = foldTurkish(lbl.toString());
                        if (fLbl.equals(q) || fLbl.contains(q) || q.contains(fLbl)) {
                            foundPkg = ri.activityInfo.packageName;
                            break;
                        }
                    }
                } catch (Exception ignored) {
                }
            }
            final String pkg = foundPkg;
            runOnUiThread(() -> {
                try {
                    if (pkg != null) {
                        Intent launch = getPackageManager().getLaunchIntentForPackage(pkg);
                        if (launch != null) {
                            launch.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                            startActivity(launch);
                            return;
                        }
                    }
                    if (q.contains("kamera") || q.contains("camera")) {
                        Intent cam = new Intent("android.media.action.IMAGE_CAPTURE");
                        cam.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                        startActivity(cam);
                    }
                } catch (Exception ignored) {
                }
            });
            return pkg != null || q.contains("kamera") || q.contains("camera");
        }

        @JavascriptInterface
        public boolean openSystemSettings(final String panel) {
            final String p = panel == null ? "main" : panel.toLowerCase(Locale.US).trim();
            runOnUiThread(() -> {
                try {
                    String action = Settings.ACTION_SETTINGS;
                    if (p.contains("wifi") || p.contains("internet")) action = Settings.ACTION_WIFI_SETTINGS;
                    else if (p.contains("bluetooth") || p.contains("bt")) action = Settings.ACTION_BLUETOOTH_SETTINGS;
                    else if (p.contains("display") || p.contains("ekran") || p.contains("parlak")) action = Settings.ACTION_DISPLAY_SETTINGS;
                    else if (p.contains("sound") || p.contains("ses")) action = Settings.ACTION_SOUND_SETTINGS;
                    else if (p.contains("battery") || p.contains("pil")) action = Settings.ACTION_BATTERY_SAVER_SETTINGS;
                    else if (p.contains("location") || p.contains("konum") || p.contains("gps")) action = Settings.ACTION_LOCATION_SOURCE_SETTINGS;
                    else if (p.contains("app") || p.contains("uygulama")) action = Settings.ACTION_APPLICATION_SETTINGS;
                    else if (p.contains("notif") || p.contains("bildirim")) action = Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS;
                    Intent i = new Intent(action);
                    i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    startActivity(i);
                } catch (Exception ignored) {
                }
            });
            return true;
        }

        @JavascriptInterface
        public boolean setScreenBrightness(final int percent) {
            final int pct = Math.max(5, Math.min(100, percent));
            runOnUiThread(() -> {
                try {
                    WindowManager.LayoutParams lp = getWindow().getAttributes();
                    lp.screenBrightness = pct / 100.0f;
                    getWindow().setAttributes(lp);
                    if (Build.VERSION.SDK_INT < 23 || Settings.System.canWrite(MainActivity.this)) {
                        Settings.System.putInt(getContentResolver(), Settings.System.SCREEN_BRIGHTNESS_MODE, Settings.System.SCREEN_BRIGHTNESS_MODE_MANUAL);
                        Settings.System.putInt(getContentResolver(), Settings.System.SCREEN_BRIGHTNESS, Math.round(pct * 2.55f));
                    }
                } catch (Exception ignored) {
                }
            });
            return true;
        }

        @JavascriptInterface
        public boolean mediaKeyControl(final String cmd) {
            final String c = cmd == null ? "play_pause" : cmd.toLowerCase(Locale.US).trim();
            try {
                AudioManager am = (AudioManager) getSystemService(Context.AUDIO_SERVICE);
                if (am == null) return false;
                int key = KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE;
                if (c.contains("next") || c.contains("sonraki")) key = KeyEvent.KEYCODE_MEDIA_NEXT;
                else if (c.contains("prev") || c.contains("önceki")) key = KeyEvent.KEYCODE_MEDIA_PREVIOUS;
                else if (c.contains("stop") || c.contains("dur")) key = KeyEvent.KEYCODE_MEDIA_PAUSE;
                else if (c.contains("play") || c.contains("devam")) key = KeyEvent.KEYCODE_MEDIA_PLAY;
                long now = SystemClock.uptimeMillis();
                am.dispatchMediaKeyEvent(new KeyEvent(now, now, KeyEvent.ACTION_DOWN, key, 0));
                am.dispatchMediaKeyEvent(new KeyEvent(now, now, KeyEvent.ACTION_UP, key, 0));
                return true;
            } catch (Exception e) {
                return false;
            }
        }

        @JavascriptInterface
        public boolean sendEmail(final String to, final String subject, final String body) {
            runOnUiThread(() -> {
                try {
                    Intent i = new Intent(Intent.ACTION_SENDTO);
                    i.setData(Uri.parse("mailto:" + (to == null ? "" : to.trim())));
                    if (subject != null) i.putExtra(Intent.EXTRA_SUBJECT, subject);
                    if (body != null) i.putExtra(Intent.EXTRA_TEXT, body);
                    i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    startActivity(i);
                } catch (Exception ignored) {}
            });
            return true;
        }

        @JavascriptInterface
        public boolean shareText(final String text) {
            if (text == null || text.trim().isEmpty()) return false;
            runOnUiThread(() -> {
                try {
                    Intent i = new Intent(Intent.ACTION_SEND);
                    i.setType("text/plain");
                    i.putExtra(Intent.EXTRA_TEXT, text);
                    Intent chooser = Intent.createChooser(i, "Paylaş");
                    chooser.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    startActivity(chooser);
                } catch (Exception ignored) {}
            });
            return true;
        }

        @JavascriptInterface
        public boolean addCalendarEvent(final String title, final long startMs, final String desc) {
            runOnUiThread(() -> {
                try {
                    Intent i = new Intent(Intent.ACTION_INSERT);
                    i.setData(android.provider.CalendarContract.Events.CONTENT_URI);
                    i.putExtra(android.provider.CalendarContract.Events.TITLE, title == null ? "V.E.C.T.O.R. Etkinlik" : title);
                    if (desc != null && !desc.isEmpty()) i.putExtra(android.provider.CalendarContract.Events.DESCRIPTION, desc);
                    long t = startMs > 0 ? startMs : (System.currentTimeMillis() + 3600_000L);
                    i.putExtra(android.provider.CalendarContract.EXTRA_EVENT_BEGIN_TIME, t);
                    i.putExtra(android.provider.CalendarContract.EXTRA_EVENT_END_TIME, t + 3600_000L);
                    i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    startActivity(i);
                } catch (Exception ignored) {}
            });
            return true;
        }

        @JavascriptInterface
        public boolean searchWebOrYoutube(final String query, final String engine) {
            if (query == null || query.trim().isEmpty()) return false;
            final String eng = engine == null ? "google" : engine.toLowerCase(Locale.US);
            final String q = Uri.encode(query.trim());
            runOnUiThread(() -> {
                try {
                    String url = "https://www.google.com/search?q=" + q;
                    if (eng.contains("youtube") || eng.contains("yt")) url = "https://www.youtube.com/results?search_query=" + q;
                    else if (eng.contains("map")) url = "geo:0,0?q=" + q;
                    else if (eng.contains("play") || eng.contains("store")) url = "market://search?q=" + q;
                    Intent i = new Intent(Intent.ACTION_VIEW, Uri.parse(url));
                    i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    startActivity(i);
                } catch (Exception ignored) {}
            });
            return true;
        }

        @JavascriptInterface
        public boolean vibratePattern(final String mode) {
            try {
                Vibrator v = (Vibrator) getSystemService(Context.VIBRATOR_SERVICE);
                if (v == null) return false;
                long[] pat = "sos".equalsIgnoreCase(mode)
                        ? new long[]{0, 120, 80, 120, 80, 120, 200, 300, 80, 300, 80, 300}
                        : "alert".equalsIgnoreCase(mode)
                        ? new long[]{0, 180, 100, 180, 100, 250}
                        : new long[]{0, 80};
                if (Build.VERSION.SDK_INT >= 26) {
                    v.vibrate(VibrationEffect.createWaveform(pat, -1));
                } else {
                    v.vibrate(pat, -1);
                }
                return true;
            } catch (Exception e) {
                return false;
            }
        }

        @JavascriptInterface
        public String getDeviceSpecsJson() {
            try {
                android.app.ActivityManager am = (android.app.ActivityManager) getSystemService(Context.ACTIVITY_SERVICE);
                android.app.ActivityManager.MemoryInfo mi = new android.app.ActivityManager.MemoryInfo();
                if (am != null) am.getMemoryInfo(mi);
                JSONObject o = new JSONObject();
                o.put("brand", Build.MANUFACTURER);
                o.put("model", Build.MODEL);
                o.put("android", Build.VERSION.RELEASE);
                o.put("sdk", Build.VERSION.SDK_INT);
                o.put("cores", Runtime.getRuntime().availableProcessors());
                o.put("total_ram_mb", mi.totalMem / (1024 * 1024));
                o.put("avail_ram_mb", mi.availMem / (1024 * 1024));
                return o.toString();
            } catch (Exception e) {
                return "{}";
            }
        }

        // ZERO-CORS Native Android 100+ Language Translator (bypasses WebView CORS 100%, <200ms!)
        @JavascriptInterface
        public String translateNative(final String text, final String fromLang, final String toLang) {
            if (text == null || text.trim().isEmpty()) return "";
            String sl = (fromLang == null || fromLang.trim().isEmpty()) ? "auto" : fromLang.trim();
            String tl = (toLang == null || toLang.trim().isEmpty()) ? "en" : toLang.trim();
            HttpURLConnection conn = null;
            try {
                String urlStr = "https://translate.googleapis.com/translate_a/single?client=gtx&sl="
                        + URLEncoder.encode(sl, "UTF-8")
                        + "&tl=" + URLEncoder.encode(tl, "UTF-8")
                        + "&dt=t&q=" + URLEncoder.encode(text.trim(), "UTF-8");
                conn = (HttpURLConnection) new URL(urlStr).openConnection();
                conn.setConnectTimeout(4500);
                conn.setReadTimeout(5000);
                conn.setRequestMethod("GET");
                conn.setRequestProperty("User-Agent", "Mozilla/5.0");
                if (conn.getResponseCode() == 200) {
                    try (BufferedReader br = new BufferedReader(new InputStreamReader(conn.getInputStream(), StandardCharsets.UTF_8))) {
                        StringBuilder sb = new StringBuilder();
                        String ln;
                        while ((ln = br.readLine()) != null) sb.append(ln);
                        org.json.JSONArray root = new org.json.JSONArray(sb.toString());
                        org.json.JSONArray segs = root.optJSONArray(0);
                        if (segs != null) {
                            StringBuilder out = new StringBuilder();
                            for (int i = 0; i < segs.length(); i++) {
                                org.json.JSONArray seg = segs.optJSONArray(i);
                                if (seg != null && !seg.isNull(0)) out.append(seg.optString(0, ""));
                            }
                            String res = out.toString().trim();
                            if (!res.isEmpty()) return res;
                        }
                    }
                }
            } catch (Exception ignored) {
            } finally {
                if (conn != null) conn.disconnect();
            }
            return "";
        }

        private String postOpenAiCompatible(String urlStr, String authHeader, String jsonBody, int timeoutMs) {
            HttpURLConnection conn = null;
            try {
                conn = (HttpURLConnection) new URL(urlStr).openConnection();
                conn.setConnectTimeout(Math.min(4500, timeoutMs));
                conn.setReadTimeout(timeoutMs);
                conn.setRequestMethod("POST");
                conn.setDoOutput(true);
                conn.setRequestProperty("Content-Type", "application/json; charset=UTF-8");
                conn.setRequestProperty("Accept", "application/json");
                conn.setRequestProperty("User-Agent", "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/130.0 Mobile Safari/537.36");
                if (authHeader != null && !authHeader.isEmpty()) {
                    conn.setRequestProperty("Authorization", authHeader);
                }
                byte[] outBytes = jsonBody.getBytes(StandardCharsets.UTF_8);
                try (OutputStream os = conn.getOutputStream()) {
                    os.write(outBytes);
                }
                int code = conn.getResponseCode();
                if (code < 200 || code >= 300) return "";
                try (BufferedReader br = new BufferedReader(new InputStreamReader(conn.getInputStream(), StandardCharsets.UTF_8))) {
                    StringBuilder sb = new StringBuilder();
                    String ln;
                    while ((ln = br.readLine()) != null) sb.append(ln);
                    JSONObject root = new JSONObject(sb.toString());
                    org.json.JSONArray choices = root.optJSONArray("choices");
                    if (choices != null && choices.length() > 0) {
                        JSONObject msg = choices.getJSONObject(0).optJSONObject("message");
                        if (msg != null) {
                            String txt = msg.optString("content", "").trim();
                            if (txt.length() >= 4) {
                                String tl = txt.toLowerCase(Locale.US);
                                if (!tl.contains("rate limit") && !tl.contains("502 bad gateway") && !tl.contains("503 service")
                                        && !tl.contains("too many requests") && !tl.contains("as an ai") && !tl.contains("bir yapay zeka olarak")
                                        && !tl.contains("yeteneklerim kısıtlı") && !tl.contains("i cannot fulfill")) {
                                    return txt;
                                }
                            }
                        }
                    }
                }
            } catch (Exception ignored) {
            } finally {
                if (conn != null) conn.disconnect();
            }
            return "";
        }

        @JavascriptInterface
        public String chatFreeNative(final String payloadJson) {
            if (payloadJson == null || payloadJson.trim().isEmpty()) return "";
            java.util.concurrent.ExecutorService pool = java.util.concurrent.Executors.newFixedThreadPool(5);
            try {
                JSONObject req = new JSONObject(payloadJson);
                org.json.JSONArray messages = req.optJSONArray("messages");
                if (messages == null || messages.length() == 0) return "";
                double temp = req.optDouble("temperature", 0.68);
                String superUrl = req.optString("superBrainUrl", "").trim();
                String chip = req.optString("chip", "jarvis");
                String priority = req.optString("priority", "balanced");

                final java.util.List<String[]> targets = new ArrayList<>();
                if (superUrl.startsWith("https://")) {
                    String u = superUrl.replaceAll("/+$", "") + "/v1/chat/completions";
                    targets.add(new String[]{u, "", "aegis-70b", "native-superbrain-" + chip});
                }
                if ("deep".equals(priority)) {
                    targets.add(new String[]{"https://api.llm7.io/v1/chat/completions", "Bearer unused", "gpt-4.1-mini", "native-deep-gpt41"});
                    targets.add(new String[]{"https://text.pollinations.ai/openai", "", "openai", "native-deep-pro"});
                    targets.add(new String[]{"https://api.llm7.io/v1/chat/completions", "Bearer unused", "deepseek-v3-0324", "native-deep-dsv3"});
                    targets.add(new String[]{"https://api.llm7.io/v1/chat/completions", "Bearer unused", "default", "native-deep-llm7"});
                    targets.add(new String[]{"https://text.pollinations.ai/openai", "", "openai-fast", "native-fast-fallback"});
                } else {
                    targets.add(new String[]{"https://text.pollinations.ai/openai", "", "openai-fast", "native-cloud-fast"});
                    targets.add(new String[]{"https://text.pollinations.ai/openai", "", "openai", "native-cloud-pro"});
                    targets.add(new String[]{"https://api.llm7.io/v1/chat/completions", "Bearer unused", "gpt-4.1-mini", "native-cloud-gpt41"});
                    targets.add(new String[]{"https://api.llm7.io/v1/chat/completions", "Bearer unused", "default", "native-cloud-llm7"});
                    targets.add(new String[]{"https://api.llm7.io/v1/chat/completions", "Bearer unused", "deepseek-v3-0324", "native-cloud-dsv3"});
                }

                java.util.concurrent.CompletionService<JSONObject> ecs = new java.util.concurrent.ExecutorCompletionService<>(pool);
                int submitted = Math.min(5, targets.size());
                for (int i = 0; i < submitted; i++) {
                    final String[] t = targets.get(i);
                    ecs.submit(() -> {
                        JSONObject body = new JSONObject();
                        body.put("model", t[2]);
                        body.put("messages", messages);
                        body.put("temperature", temp);
                        if (t[3].contains("superbrain")) body.put("chip", chip);
                        String ans = postOpenAiCompatible(t[0], t[1], body.toString(), 9200);
                        if (ans != null && !ans.isEmpty()) {
                            JSONObject ok = new JSONObject();
                            ok.put("ok", true);
                            ok.put("reply", ans);
                            ok.put("mode", t[3]);
                            return ok;
                        }
                        return null;
                    });
                }
                long deadline = System.currentTimeMillis() + 9800L;
                for (int i = 0; i < submitted; i++) {
                    long rem = deadline - System.currentTimeMillis();
                    if (rem <= 0) break;
                    java.util.concurrent.Future<JSONObject> f = ecs.poll(rem, java.util.concurrent.TimeUnit.MILLISECONDS);
                    if (f == null) break;
                    try {
                        JSONObject res = f.get();
                        if (res != null && res.optBoolean("ok", false)) {
                            return res.toString();
                        }
                    } catch (Exception ignored) {}
                }
            } catch (Exception ignored) {
            } finally {
                pool.shutdownNow();
            }
            return "";
        }

        @JavascriptInterface
        public void chatFreeNativeAsync(final String reqId, final String payloadJson) {
            new Thread(() -> {
                final String res = chatFreeNative(payloadJson);
                final String safeId = reqId == null ? "" : reqId.replaceAll("[^a-zA-Z0-9_-]", "");
                final String b64 = Base64.encodeToString((res == null ? "" : res).getBytes(StandardCharsets.UTF_8), Base64.NO_WRAP);
                runOnUiThread(() -> {
                    if (webView != null) {
                        webView.evaluateJavascript(
                                "window.__onNativeFreeAiResult && window.__onNativeFreeAiResult('" + safeId + "','" + b64 + "');",
                                null
                        );
                    }
                });
            }, "AegisFreeAiRace").start();
        }

        private String httpGetTextNative(String urlStr, int timeoutMs) {
            HttpURLConnection conn = null;
            try {
                conn = (HttpURLConnection) new URL(urlStr).openConnection();
                conn.setConnectTimeout(Math.min(2500, timeoutMs));
                conn.setReadTimeout(timeoutMs);
                conn.setRequestMethod("GET");
                conn.setInstanceFollowRedirects(true);
                conn.setRequestProperty("User-Agent", "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/130.0 Mobile Safari/537.36");
                conn.setRequestProperty("Accept-Language", "tr-TR,tr;q=0.9,en-US;q=0.8");
                if (conn.getResponseCode() != 200) return "";
                try (BufferedReader br = new BufferedReader(new InputStreamReader(conn.getInputStream(), StandardCharsets.UTF_8))) {
                    StringBuilder sb = new StringBuilder();
                    String ln;
                    while ((ln = br.readLine()) != null && sb.length() < 65000) sb.append(ln).append('\n');
                    return sb.toString();
                }
            } catch (Exception ignored) {
                return "";
            } finally {
                if (conn != null) conn.disconnect();
            }
        }

        private String stripHtmlEntities(String raw) {
            if (raw == null) return "";
            return raw.replaceAll("<[^>]+>", " ")
                    .replace("&amp;", "&").replace("&quot;", "\"").replace("&#39;", "'")
                    .replace("&lt;", "<").replace("&gt;", ">").replace("&nbsp;", " ")
                    .replaceAll("\\s+", " ").trim();
        }

        @JavascriptInterface
        public String webSearchNative(final String query) {
            if (query == null || query.trim().isEmpty()) return "";
            java.util.concurrent.ExecutorService pool = java.util.concurrent.Executors.newFixedThreadPool(2);
            try {
                final String qEnc = URLEncoder.encode(query.trim(), "UTF-8");
                java.util.concurrent.Future<String> ddgFuture = pool.submit(() -> {
                    String html = httpGetTextNative("https://lite.duckduckgo.com/lite/?q=" + qEnc + "&kl=tr-tr", 2800);
                    if (html.isEmpty()) return "";
                    Matcher m = Pattern.compile("class=['\"]result-snippet['\"][^>]*>([\\s\\S]*?)</td>", Pattern.CASE_INSENSITIVE).matcher(html);
                    StringBuilder out = new StringBuilder();
                    int cnt = 0;
                    while (m.find() && cnt < 4) {
                        String s = stripHtmlEntities(m.group(1));
                        if (s.length() > 24) {
                            if (out.length() > 0) out.append('\n');
                            out.append("[Web Canlı] ").append(s.length() > 280 ? s.substring(0, 280) : s);
                            cnt++;
                        }
                    }
                    return out.toString();
                });
                java.util.concurrent.Future<String> newsFuture = pool.submit(() -> {
                    String xml = httpGetTextNative("https://news.google.com/rss/search?q=" + qEnc + "&hl=tr&gl=TR&ceid=TR:tr", 2500);
                    if (xml.isEmpty()) return "";
                    Matcher m = Pattern.compile("<item>[\\s\\S]*?<title>(?:<!\\[CDATA\\[)?([\\s\\S]*?)(?:\\]\\]>)?</title>", Pattern.CASE_INSENSITIVE).matcher(xml);
                    StringBuilder out = new StringBuilder();
                    int cnt = 0;
                    while (m.find() && cnt < 4) {
                        String t = stripHtmlEntities(m.group(1)).replaceAll("\\s+-\\s+[^-]+$", "").trim();
                        if (t.length() > 10) {
                            if (out.length() > 0) out.append('\n');
                            out.append("[Son Haber] ").append(t);
                            cnt++;
                        }
                    }
                    return out.toString();
                });

                String ddgRes = "";
                String newsRes = "";
                try { ddgRes = ddgFuture.get(3100, java.util.concurrent.TimeUnit.MILLISECONDS); } catch (Exception ignored) {}
                try { newsRes = newsFuture.get(2800, java.util.concurrent.TimeUnit.MILLISECONDS); } catch (Exception ignored) {}

                StringBuilder combined = new StringBuilder();
                org.json.JSONArray srcs = new org.json.JSONArray();
                if (ddgRes != null && !ddgRes.isEmpty()) {
                    combined.append(ddgRes);
                    srcs.put("Web Canlı");
                }
                if (newsRes != null && !newsRes.isEmpty()) {
                    if (combined.length() > 0) combined.append('\n');
                    combined.append(newsRes);
                    srcs.put("Google News TR");
                }
                if (combined.length() == 0) return "";
                JSONObject res = new JSONObject();
                res.put("ok", true);
                res.put("sources", srcs);
                res.put("summary", combined.toString());
                return res.toString();
            } catch (Exception ignored) {
                return "";
            } finally {
                pool.shutdownNow();
            }
        }

        @JavascriptInterface
        public void webSearchNativeAsync(final String reqId, final String query) {
            new Thread(() -> {
                final String res = webSearchNative(query);
                final String safeId = reqId == null ? "" : reqId.replaceAll("[^a-zA-Z0-9_-]", "");
                final String b64 = Base64.encodeToString((res == null ? "" : res).getBytes(StandardCharsets.UTF_8), Base64.NO_WRAP);
                runOnUiThread(() -> {
                    if (webView != null) {
                        webView.evaluateJavascript(
                                "window.__onNativeWebSearchResult && window.__onNativeWebSearchResult('" + safeId + "','" + b64 + "');",
                                null
                        );
                    }
                });
            }, "AegisWebSearch").start();
        }

        @JavascriptInterface
        public String getClipboardText() {
            final String[] res = new String[]{""};
            final java.util.concurrent.CountDownLatch latch = new java.util.concurrent.CountDownLatch(1);
            runOnUiThread(() -> {
                try {
                    ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
                    if (cm != null && cm.hasPrimaryClip() && cm.getPrimaryClip() != null && cm.getPrimaryClip().getItemCount() > 0) {
                        CharSequence cs = cm.getPrimaryClip().getItemAt(0).coerceToText(MainActivity.this);
                        if (cs != null) res[0] = cs.toString();
                    }
                } catch (Exception ignored) {}
                latch.countDown();
            });
            try { latch.await(800, java.util.concurrent.TimeUnit.MILLISECONDS); } catch (Exception ignored) {}
            return res[0];
        }

        @JavascriptInterface
        public boolean setVolumeStep(final String dir) {
            try {
                AudioManager am = (AudioManager) getSystemService(Context.AUDIO_SERVICE);
                if (am == null) return false;
                String d = dir == null ? "up" : dir.toLowerCase(Locale.US);
                int adj = d.contains("down") || d.contains("azalt") || d.contains("kıs")
                        ? AudioManager.ADJUST_LOWER
                        : d.contains("mute") || d.contains("kapat")
                        ? AudioManager.ADJUST_MUTE
                        : AudioManager.ADJUST_RAISE;
                am.adjustStreamVolume(AudioManager.STREAM_MUSIC, adj, AudioManager.FLAG_SHOW_UI);
                return true;
            } catch (Exception e) {
                return false;
            }
        }

        @JavascriptInterface
        public boolean openDialerWithNumber(final String number) {
            if (number == null || number.trim().isEmpty()) return false;
            runOnUiThread(() -> {
                try {
                    Intent i = new Intent(Intent.ACTION_DIAL, Uri.parse("tel:" + Uri.encode(number.trim())));
                    i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    startActivity(i);
                } catch (Exception ignored) {}
            });
            return true;
        }

        @JavascriptInterface
        public boolean captureNativeCameraPhoto() {
            runOnUiThread(() -> {
                try {
                    if (Build.VERSION.SDK_INT >= 23 && checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
                        requestPermissions(new String[]{Manifest.permission.CAMERA}, REQ_PERMS);
                        return;
                    }
                    Intent cam = new Intent(android.provider.MediaStore.ACTION_IMAGE_CAPTURE);
                    startActivityForResult(cam, REQ_CAMERA_CAPTURE);
                } catch (Exception ignored) {}
            });
            return true;
        }

        @JavascriptInterface
        public String getInstalledAppsJson() {
            try {
                PackageManager pm = getPackageManager();
                Intent mainIntent = new Intent(Intent.ACTION_MAIN, null);
                mainIntent.addCategory(Intent.CATEGORY_LAUNCHER);
                java.util.List<android.content.pm.ResolveInfo> apps = pm.queryIntentActivities(mainIntent, 0);
                org.json.JSONArray arr = new org.json.JSONArray();
                for (android.content.pm.ResolveInfo ri : apps) {
                    CharSequence lbl = ri.loadLabel(pm);
                    if (lbl != null) arr.put(lbl.toString());
                    if (arr.length() >= 80) break;
                }
                return arr.toString();
            } catch (Exception e) {
                return "[]";
            }
        }

        @JavascriptInterface
        public void startNativeVoice() {
            startNativeVoiceLang("tr-TR", "V.E.C.T.O.R. seni dinliyor...");
        }

        @JavascriptInterface
        public void startNativeVoiceLang(String bcp47Lang, String promptText) {
            final String lang = (bcp47Lang == null || bcp47Lang.trim().isEmpty()) ? "tr-TR" : bcp47Lang.trim();
            final String prompt = (promptText == null || promptText.trim().isEmpty()) ? "V.E.C.T.O.R. dinliyor..." : promptText.trim();
            runOnUiThread(() -> {
                try {
                    Intent intent = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
                    intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
                    intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, lang);
                    intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_PREFERENCE, lang);
                    intent.putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true);
                    intent.putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 3);
                    intent.putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_COMPLETE_SILENCE_LENGTH_MILLIS, 1900L);
                    intent.putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_POSSIBLY_COMPLETE_SILENCE_LENGTH_MILLIS, 1500L);
                    intent.putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_MINIMUM_LENGTH_MILLIS, 2200L);
                    intent.putExtra(RecognizerIntent.EXTRA_PROMPT, prompt);
                    startActivityForResult(intent, REQ_VOICE);
                } catch (Exception e) {
                    webView.evaluateJavascript("window.__onNativeVoiceResult && window.__onNativeVoiceResult('');", null);
                }
            });
        }

        @JavascriptInterface
        public void startInlineSpeech(String bcp47Lang) {
            final String lang = (bcp47Lang == null || bcp47Lang.trim().isEmpty()) ? "tr-TR" : bcp47Lang.trim();
            runOnUiThread(() -> {
                try {
                    if (Build.VERSION.SDK_INT >= 23 &&
                            checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
                        requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, REQ_PERMS);
                        if (webView != null) webView.evaluateJavascript("window.__onNativeVoiceResult && window.__onNativeVoiceResult('');", null);
                        return;
                    }
                    if (!SpeechRecognizer.isRecognitionAvailable(MainActivity.this)) {
                        startNativeVoiceLang(lang, "Dinleniyor (" + lang + ")...");
                        return;
                    }
                    if (inlineRecognizer != null) {
                        try { inlineRecognizer.destroy(); } catch (Exception ignored) {}
                        inlineRecognizer = null;
                    }
                    inlineRecognizer = SpeechRecognizer.createSpeechRecognizer(MainActivity.this);
                    inlineRecognizer.setRecognitionListener(new RecognitionListener() {
                        @Override public void onReadyForSpeech(Bundle params) {
                            if (webView != null) webView.evaluateJavascript("window.__onInlineSpeechState && window.__onInlineSpeechState('listening');", null);
                        }
                        @Override public void onBeginningOfSpeech() {}
                        @Override public void onRmsChanged(float rmsdB) {
                            float norm = Math.max(0f, Math.min(1f, (rmsdB + 2f) / 12f));
                            if (webView != null) webView.evaluateJavascript("window.__onInlineSpeechRms && window.__onInlineSpeechRms(" + norm + ");", null);
                        }
                        @Override public void onBufferReceived(byte[] buffer) {}
                        @Override public void onEndOfSpeech() {}
                        @Override public void onEvent(int eventType, Bundle params) {}
                        @Override public void onPartialResults(Bundle partialResults) {
                            ArrayList<String> list = partialResults != null ? partialResults.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION) : null;
                            if (list != null && !list.isEmpty() && webView != null) {
                                webView.evaluateJavascript("window.__onInlineSpeechPartial && window.__onInlineSpeechPartial(" + JSONObject.quote(list.get(0)) + ");", null);
                            }
                        }
                        @Override public void onResults(Bundle results) {
                            ArrayList<String> list = results != null ? results.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION) : null;
                            String best = (list != null && !list.isEmpty()) ? list.get(0) : "";
                            if (webView != null) {
                                webView.evaluateJavascript("window.__onNativeVoiceResult && window.__onNativeVoiceResult(" + JSONObject.quote(best) + ");", null);
                            }
                        }
                        @Override public void onError(int error) {
                            if (error == SpeechRecognizer.ERROR_CLIENT || error == SpeechRecognizer.ERROR_SERVER || error == SpeechRecognizer.ERROR_RECOGNIZER_BUSY) {
                                startNativeVoiceLang(lang, "Dinleniyor (" + lang + ")...");
                                return;
                            }
                            if (webView != null) {
                                webView.evaluateJavascript("window.__onNativeVoiceResult && window.__onNativeVoiceResult('');", null);
                            }
                        }
                    });
                    Intent intent = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
                    intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
                    intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, lang);
                    intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_PREFERENCE, lang);
                    intent.putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true);
                    intent.putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 3);
                    intent.putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_COMPLETE_SILENCE_LENGTH_MILLIS, 2000L);
                    intent.putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_POSSIBLY_COMPLETE_SILENCE_LENGTH_MILLIS, 1500L);
                    inlineRecognizer.startListening(intent);
                } catch (Exception e) {
                    startNativeVoiceLang(lang, "Dinleniyor (" + lang + ")...");
                }
            });
        }

        @JavascriptInterface
        public void stopInlineSpeech() {
            runOnUiThread(() -> {
                try {
                    if (inlineRecognizer != null) {
                        inlineRecognizer.stopListening();
                    }
                } catch (Exception ignored) {}
            });
        }

        @JavascriptInterface
        public void speakTextInLang(String text, String bcp47Lang) {
            if (tts == null || text == null || text.trim().isEmpty()) return;
            try {
                Locale target = Locale.forLanguageTag(bcp47Lang == null ? "tr-TR" : bcp47Lang);
                tts.setLanguage(target);
                tts.setPitch(1.0f);
                tts.setSpeechRate(0.98f);
                if (Build.VERSION.SDK_INT >= 21 && tts.getVoices() != null) {
                    Voice best = null;
                    int bestScore = -1;
                    for (Voice v : tts.getVoices()) {
                        if (v.getLocale() != null && target.getLanguage().equalsIgnoreCase(v.getLocale().getLanguage())) {
                            int sc = v.getQuality() + (v.isNetworkConnectionRequired() ? 120 : 0);
                            if (sc > bestScore) { bestScore = sc; best = v; }
                        }
                    }
                    if (best != null) tts.setVoice(best);
                }
                tts.speak(text, TextToSpeech.QUEUE_FLUSH, null, "tr_" + System.currentTimeMillis());
            } catch (Exception ignored) {
            }
        }

        @JavascriptInterface
        public boolean speakNeuralNative(final String rawText, final String chip) {
            if (rawText == null || rawText.trim().isEmpty()) return false;
            stopNativeTtsInternal();
            if (tts != null) tts.stop();
            final int mySeq = neuralTtsSeq.incrementAndGet();
            final String ch = chip == null ? "jarvis" : chip.toLowerCase(Locale.US);

            new Thread(() -> {
                // Split into natural sentences so sentence #1 plays immediately (~600ms) while sentence #2 synthesizes!
                String cleaned = rawText.replaceAll("[*#_`~]", " ").replaceAll("\\s+", " ").trim();
                String[] rawSents = cleaned.split("(?<=[.!?])\\s+");
                ArrayList<String> chunks = new ArrayList<>();
                StringBuilder cur = new StringBuilder();
                for (String s : rawSents) {
                    if (s.trim().isEmpty()) continue;
                    if (cur.length() > 0 && cur.length() + s.length() > 220) {
                        chunks.add(cur.toString().trim());
                        cur.setLength(0);
                    }
                    if (cur.length() > 0) cur.append(" ");
                    cur.append(s.trim());
                }
                if (cur.length() > 0) chunks.add(cur.toString().trim());
                if (chunks.isEmpty()) chunks.add(cleaned);

                // 0ms Gapless Parallel Prefetch Pipeline: chunks 1, 2, 3 synthesize in parallel while chunk 0 speaks!
                java.util.concurrent.ExecutorService synthPool = java.util.concurrent.Executors.newFixedThreadPool(Math.min(3, chunks.size()));
                ArrayList<java.util.concurrent.Future<byte[]>> prefetched = new ArrayList<>(chunks.size());
                for (int i = 0; i < chunks.size(); i++) {
                    final String chunkTxt = chunks.get(i);
                    prefetched.add(synthPool.submit(() -> {
                        if (neuralTtsSeq.get() != mySeq) return null;
                        return EdgeNeuralTts.synthesizeMp3(chunkTxt, ch);
                    }));
                }

                boolean anyPlayed = false;
                try {
                    for (int i = 0; i < chunks.size(); i++) {
                        if (neuralTtsSeq.get() != mySeq) break;
                        byte[] mp3 = null;
                        try {
                            mp3 = prefetched.get(i).get(12, java.util.concurrent.TimeUnit.SECONDS);
                        } catch (Exception ignored) {}
                        if (neuralTtsSeq.get() != mySeq) break;
                        if (mp3 == null || mp3.length < 400) {
                            if (!anyPlayed) {
                                speakNativeForChip(cleaned, ch);
                            }
                            break;
                        }
                        File tmpMp3 = null;
                        try {
                            tmpMp3 = File.createTempFile("aegis_tts_", ".mp3", getCacheDir());
                            try (FileOutputStream fos = new FileOutputStream(tmpMp3)) {
                                fos.write(mp3);
                            }
                            final java.util.concurrent.CountDownLatch done = new java.util.concurrent.CountDownLatch(1);
                            android.media.MediaPlayer mp = new android.media.MediaPlayer();
                            mp.setAudioAttributes(new AudioAttributes.Builder()
                                    .setUsage(AudioAttributes.USAGE_MEDIA)
                                    .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                                    .build());
                            mp.setDataSource(tmpMp3.getAbsolutePath());
                            mp.prepare();
                            if (Build.VERSION.SDK_INT >= 23) {
                                try {
                                    PlaybackParams pp = mp.getPlaybackParams();
                                    if ("ultron".equals(ch)) { pp.setPitch(0.92f); pp.setSpeed(0.97f); }
                                    else if ("friday".equals(ch)) { pp.setPitch(1.03f); pp.setSpeed(1.02f); }
                                    else { pp.setPitch(0.98f); pp.setSpeed(1.01f); }
                                    mp.setPlaybackParams(pp);
                                } catch (Exception ignored) {}
                            }
                            synchronized (ttsPlayLock) {
                                if (neuralTtsSeq.get() != mySeq) {
                                    mp.release();
                                    break;
                                }
                                if (neuralPlayer != null) {
                                    try { neuralPlayer.stop(); neuralPlayer.release(); } catch (Exception ignored) {}
                                }
                                neuralPlayer = mp;
                            }
                            mp.setOnCompletionListener(m -> done.countDown());
                            mp.setOnErrorListener((m, what, extra) -> { done.countDown(); return true; });
                            if (!anyPlayed) {
                                anyPlayed = true;
                                runOnUiThread(() -> {
                                    if (webView != null) webView.evaluateJavascript("window.__onNativeNeuralTtsStart && window.__onNativeNeuralTtsStart();", null);
                                });
                            }
                            mp.start();
                            done.await(35, java.util.concurrent.TimeUnit.SECONDS);
                        } catch (Exception ignored) {
                        } finally {
                            if (tmpMp3 != null) { try { tmpMp3.delete(); } catch (Exception ignored) {} }
                        }
                    }
                } finally {
                    synthPool.shutdownNow();
                }
                if (neuralTtsSeq.get() == mySeq) {
                    runOnUiThread(() -> {
                        if (webView != null) webView.evaluateJavascript("window.__onNativeNeuralTtsEnd && window.__onNativeNeuralTtsEnd();", null);
                    });
                }
            }, "AegisNeuralTts").start();
            return true;
        }

        @JavascriptInterface
        public void speakNative(String text) {
            speakNativeForChip(text, activeLiveChip);
        }

        @JavascriptInterface
        public void speakNativeForChip(String text, String chip) {
            if (tts != null && text != null) {
                String ch = chip == null ? "jarvis" : chip.toLowerCase(Locale.US);
                try {
                    tts.setLanguage(new Locale("tr", "TR"));
                    if ("ultron".equals(ch)) {
                        tts.setPitch(0.66f);
                        tts.setSpeechRate(0.90f);
                    } else if ("friday".equals(ch)) {
                        tts.setPitch(1.18f);
                        tts.setSpeechRate(1.06f);
                    } else {
                        tts.setPitch(0.92f);
                        tts.setSpeechRate(1.00f);
                    }
                } catch (Exception ignored) {
                }
                tts.speak(text, TextToSpeech.QUEUE_FLUSH, null, "jarvis_" + System.currentTimeMillis());
            }
        }

        @JavascriptInterface
        public void stopSpeaking() {
            stopNativeTtsInternal();
            if (tts != null) tts.stop();
        }

        @JavascriptInterface
        public String getGeminiKey() {
            return prefs.getString("gemini_api_key", "");
        }

        @JavascriptInterface
        public void saveGeminiKey(String key) {
            if (key != null) {
                prefs.edit().putString("gemini_api_key", key.trim()).apply();
            }
        }

        @JavascriptInterface
        public void forceOtaSync() {
            new Thread(() -> {
                boolean updated = syncWebBundleFromGitHub(true);
                if (!updated) {
                    runOnUiThread(() -> {
                        if (webView != null) {
                            webView.evaluateJavascript("window.__onOtaStatus && window.__onOtaStatus('Güncel sürümdesin!');", null);
                        }
                    });
                }
            }, "ForceOtaSync").start();
        }

        @JavascriptInterface
        public boolean isNotificationAccessEnabled() {
            return JarvisNotificationService.isConnected();
        }

        @JavascriptInterface
        public void openNotificationSettings() {
            runOnUiThread(() -> {
                try {
                    Intent i = new Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS);
                    i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    startActivity(i);
                } catch (Exception ignored) {
                }
            });
        }

        @JavascriptInterface
        public void setAutoReadNotifications(boolean enabled) {
            autoReadNotifications = enabled;
        }

        @JavascriptInterface
        public String getRecentNotificationsJson() {
            return JarvisNotificationService.getRecentJson();
        }

        @JavascriptInterface
        public boolean replyToNotification(String sender, String replyText) {
            boolean ok = JarvisNotificationService.replyToSender(getApplicationContext(), sender, replyText);
            if (ok) vibrate(35);
            return ok;
        }

        @JavascriptInterface
        public boolean toggleFloatingOrb(final boolean enable) {
            if (enable && Build.VERSION.SDK_INT >= 23 && !Settings.canDrawOverlays(MainActivity.this)) {
                runOnUiThread(() -> {
                    try {
                        Intent i = new Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION,
                                Uri.parse("package:" + getPackageName()));
                        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                        startActivity(i);
                    } catch (Exception ignored) {
                    }
                });
                return false;
            }
            runOnUiThread(() -> {
                try {
                    Intent svc = new Intent(MainActivity.this, FloatingOrbService.class);
                    if (enable) startService(svc);
                    else stopService(svc);
                } catch (Exception ignored) {
                }
            });
            return true;
        }

        @JavascriptInterface
        public boolean isFloatingOrbRunning() {
            return FloatingOrbService.isRunning();
        }

        @JavascriptInterface
        public boolean setWakeWordEnabled(final boolean enable) {
            wakeWordActive = enable;
            runOnUiThread(() -> {
                if (!enable) {
                    if (wakeRecognizer != null) {
                        try { wakeRecognizer.destroy(); } catch (Exception ignored) {}
                        wakeRecognizer = null;
                    }
                } else {
                    startWakeWordLoop();
                }
            });
            return enable;
        }

        @JavascriptInterface
        public String getGpsStatusJson() {
            try {
                JSONObject o = new JSONObject();
                o.put("lat", lastLat);
                o.put("lon", lastLon);
                o.put("speed_kmh", Math.round(lastSpeedKmh));
                o.put("car_connected", carConnected);
                o.put("car_device", carDeviceName);
                return o.toString();
            } catch (Exception e) {
                return "{\"lat\":0,\"lon\":0,\"speed_kmh\":0,\"car_connected\":false}";
            }
        }

        @JavascriptInterface
        public boolean saveParkingSpotNow() {
            if (lastLat == 0.0 && lastLon == 0.0) return false;
            prefs.edit()
                    .putString("park_lat", String.valueOf(lastLat))
                    .putString("park_lon", String.valueOf(lastLon))
                    .putLong("park_ts", System.currentTimeMillis())
                    .apply();
            vibrate(30);
            return true;
        }

        @JavascriptInterface
        public String getParkingSpotJson() {
            try {
                JSONObject o = new JSONObject();
                o.put("lat", Double.parseDouble(prefs.getString("park_lat", "0")));
                o.put("lon", Double.parseDouble(prefs.getString("park_lon", "0")));
                o.put("ts", prefs.getLong("park_ts", 0L));
                return o.toString();
            } catch (Exception e) {
                return "{\"lat\":0,\"lon\":0,\"ts\":0}";
            }
        }

        @JavascriptInterface
        public boolean navigateToParkedCar() {
            String la = prefs.getString("park_lat", "0");
            String lo = prefs.getString("park_lon", "0");
            if ("0".equals(la) && "0".equals(lo)) return false;
            return openNavigation(la + "," + lo);
        }

        @JavascriptInterface
        public boolean playMusicQuery(final String query, final String appHint) {
            if (query == null || query.trim().isEmpty()) return false;
            runOnUiThread(() -> {
                try {
                    String q = query.trim();
                    String hint = appHint == null ? "" : appHint.toLowerCase(Locale.US);
                    Intent i = new Intent(android.provider.MediaStore.INTENT_ACTION_MEDIA_PLAY_FROM_SEARCH);
                    i.putExtra(android.app.SearchManager.QUERY, q);
                    i.putExtra(android.provider.MediaStore.EXTRA_MEDIA_FOCUS, "vnd.android.cursor.item/*");
                    if (hint.contains("youtube")) {
                        i.setPackage("com.google.android.youtube");
                    } else if (hint.contains("spotify") || hint.isEmpty()) {
                        i.setPackage("com.spotify.music");
                    }
                    i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    try {
                        startActivity(i);
                    } catch (Exception noPkg) {
                        i.setPackage(null);
                        startActivity(i);
                    }
                } catch (Exception ignored) {
                }
            });
            return true;
        }

        @JavascriptInterface
        public boolean sendPhoneMediaKey(String action) {
            try {
                AudioManager am = (AudioManager) getSystemService(Context.AUDIO_SERVICE);
                if (am == null) return false;
                int code = KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE;
                if ("next".equalsIgnoreCase(action)) code = KeyEvent.KEYCODE_MEDIA_NEXT;
                else if ("prev".equalsIgnoreCase(action)) code = KeyEvent.KEYCODE_MEDIA_PREVIOUS;
                long now = SystemClock.uptimeMillis();
                am.dispatchMediaKeyEvent(new KeyEvent(now, now, KeyEvent.ACTION_DOWN, code, 0));
                am.dispatchMediaKeyEvent(new KeyEvent(now, now, KeyEvent.ACTION_UP, code, 0));
                return true;
            } catch (Exception e) {
                return false;
            }
        }

        @JavascriptInterface
        public void setKeepScreenOn(final boolean keep) {
            runOnUiThread(() -> {
                if (keep) getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
                else getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            });
        }

        @JavascriptInterface
        public void openExternalUrl(final String rawUrl) {
            if (rawUrl == null || rawUrl.trim().isEmpty()) return;
            runOnUiThread(() -> {
                try {
                    Intent i = new Intent(Intent.ACTION_VIEW, Uri.parse(rawUrl.trim()));
                    i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    startActivity(i);
                } catch (Exception ignored) {
                }
            });
        }

        @JavascriptInterface
        public String readRecentSmsJson(int limit) {
            int max = Math.max(1, Math.min(10, limit));
            if (Build.VERSION.SDK_INT >= 23 && checkSelfPermission(Manifest.permission.READ_SMS) != PackageManager.PERMISSION_GRANTED) {
                runOnUiThread(() -> {
                    try { requestPermissions(new String[]{Manifest.permission.READ_SMS}, REQ_PERMS); } catch (Exception ignored) {}
                });
                return "{\"ok\":false,\"error\":\"READ_SMS izni gerekli\"}";
            }
            try {
                org.json.JSONArray arr = new org.json.JSONArray();
                try (Cursor c = getContentResolver().query(Uri.parse("content://sms/inbox"),
                        new String[]{"address", "body", "date"}, null, null, "date DESC")) {
                    int cnt = 0;
                    while (c != null && c.moveToNext() && cnt < max) {
                        JSONObject o = new JSONObject();
                        o.put("sender", c.getString(0));
                        o.put("body", c.getString(1));
                        o.put("date", c.getLong(2));
                        arr.put(o);
                        cnt++;
                    }
                }
                JSONObject res = new JSONObject();
                res.put("ok", true);
                res.put("messages", arr);
                return res.toString();
            } catch (Exception e) {
                return "{\"ok\":false,\"error\":\"" + e.getMessage() + "\"}";
            }
        }

        @JavascriptInterface
        public String getStorageJson() {
            try {
                android.os.StatFs stat = new android.os.StatFs(android.os.Environment.getDataDirectory().getPath());
                long availBytes = stat.getAvailableBytes();
                long totalBytes = stat.getTotalBytes();
                JSONObject o = new JSONObject();
                o.put("ok", true);
                o.put("avail_gb", Math.round((availBytes / (1024.0 * 1024.0 * 1024.0)) * 10.0) / 10.0);
                o.put("total_gb", Math.round((totalBytes / (1024.0 * 1024.0 * 1024.0)) * 10.0) / 10.0);
                o.put("used_pct", totalBytes > 0 ? Math.round(((totalBytes - availBytes) * 100.0) / totalBytes) : 0);
                return o.toString();
            } catch (Exception e) {
                return "{\"ok\":false}";
            }
        }

        @JavascriptInterface
        public String getNetworkStatusJson() {
            try {
                android.net.ConnectivityManager cm = (android.net.ConnectivityManager) getSystemService(Context.CONNECTIVITY_SERVICE);
                android.net.NetworkInfo ni = cm != null ? cm.getActiveNetworkInfo() : null;
                boolean connected = ni != null && ni.isConnected();
                String type = !connected ? "OFFLINE" : (ni.getType() == android.net.ConnectivityManager.TYPE_WIFI ? "Wi-Fi" : "Mobil Veri");
                boolean airplane = Settings.Global.getInt(getContentResolver(), Settings.Global.AIRPLANE_MODE_ON, 0) != 0;
                JSONObject o = new JSONObject();
                o.put("ok", true);
                o.put("connected", connected);
                o.put("type", type);
                o.put("airplane", airplane);
                return o.toString();
            } catch (Exception e) {
                return "{\"ok\":false}";
            }
        }

        @JavascriptInterface
        public boolean createContact(final String name, final String phone, final String email) {
            runOnUiThread(() -> {
                try {
                    Intent i = new Intent(ContactsContract.Intents.Insert.ACTION);
                    i.setType(ContactsContract.RawContacts.CONTENT_TYPE);
                    if (name != null && !name.trim().isEmpty()) i.putExtra(ContactsContract.Intents.Insert.NAME, name.trim());
                    if (phone != null && !phone.trim().isEmpty()) i.putExtra(ContactsContract.Intents.Insert.PHONE, phone.trim());
                    if (email != null && !email.trim().isEmpty()) i.putExtra(ContactsContract.Intents.Insert.EMAIL, email.trim());
                    i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    startActivity(i);
                } catch (Exception ignored) {}
            });
            return true;
        }

        @JavascriptInterface
        public boolean openCameraMode(final String mode) {
            final String m = mode == null ? "photo" : mode.toLowerCase(Locale.US);
            runOnUiThread(() -> {
                try {
                    Intent i;
                    if (m.contains("video")) {
                        i = new Intent(android.provider.MediaStore.INTENT_ACTION_VIDEO_CAMERA);
                    } else if (m.contains("galeri") || m.contains("gallery")) {
                        i = new Intent(Intent.ACTION_VIEW, android.provider.MediaStore.Images.Media.EXTERNAL_CONTENT_URI);
                    } else {
                        i = new Intent(android.provider.MediaStore.INTENT_ACTION_STILL_IMAGE_CAMERA);
                    }
                    i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    startActivity(i);
                } catch (Exception ignored) {}
            });
            return true;
        }

        @JavascriptInterface
        public boolean deepAppSearch(final String platform, final String query) {
            if (query == null || query.trim().isEmpty()) return false;
            final String p = platform == null ? "google" : platform.toLowerCase(Locale.US).trim();
            final String q = Uri.encode(query.trim());
            runOnUiThread(() -> {
                try {
                    String url = "https://www.google.com/search?q=" + q;
                    if (p.contains("youtube") || p.contains("yt")) url = "https://www.youtube.com/results?search_query=" + q;
                    else if (p.contains("spotify")) url = "https://open.spotify.com/search/" + q;
                    else if (p.contains("instagram") || p.contains("insta")) url = "https://www.instagram.com/explore/tags/" + q + "/";
                    else if (p.contains("tiktok")) url = "https://www.tiktok.com/search?q=" + q;
                    else if (p.contains("twitter") || p.equals("x")) url = "https://x.com/search?q=" + q;
                    else if (p.contains("trendyol")) url = "https://www.trendyol.com/sr?q=" + q;
                    else if (p.contains("amazon")) url = "https://www.amazon.com.tr/s?k=" + q;
                    else if (p.contains("github")) url = "https://github.com/search?q=" + q;
                    else if (p.contains("wiki")) url = "https://tr.wikipedia.org/wiki/Special:Search?search=" + q;
                    else if (p.contains("map") || p.contains("harita")) url = "geo:0,0?q=" + q;
                    else if (p.contains("play") || p.contains("store")) url = "market://search?q=" + q;
                    Intent i = new Intent(Intent.ACTION_VIEW, Uri.parse(url));
                    i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    startActivity(i);
                } catch (Exception ignored) {}
            });
            return true;
        }

        @JavascriptInterface
        public boolean scheduleLocalReminder(final int seconds, final String title, final String body) {
            final int delayMs = Math.max(2000, Math.min(86400 * 1000, seconds * 1000));
            final String t = (title == null || title.trim().isEmpty()) ? "A.E.G.I.S. Hatırlatıcı" : title.trim();
            final String b = (body == null || body.trim().isEmpty()) ? t : body.trim();
            new android.os.Handler(android.os.Looper.getMainLooper()).postDelayed(() -> {
                try {
                    android.app.NotificationManager nm = (android.app.NotificationManager) getSystemService(Context.NOTIFICATION_SERVICE);
                    if (nm == null) return;
                    String chId = "aegis_reminders";
                    if (Build.VERSION.SDK_INT >= 26) {
                        android.app.NotificationChannel ch = new android.app.NotificationChannel(
                                chId, "A.E.G.I.S. Hatırlatıcılar", android.app.NotificationManager.IMPORTANCE_HIGH);
                        nm.createNotificationChannel(ch);
                    }
                    android.app.Notification.Builder nb = Build.VERSION.SDK_INT >= 26
                            ? new android.app.Notification.Builder(MainActivity.this, chId)
                            : new android.app.Notification.Builder(MainActivity.this);
                    nb.setSmallIcon(android.R.drawable.ic_dialog_info)
                            .setContentTitle(t)
                            .setContentText(b)
                            .setAutoCancel(true);
                    nm.notify((int) (System.currentTimeMillis() & 0x7fffffff), nb.build());
                    vibrate(250);
                } catch (Exception ignored) {}
            }, delayMs);
            return true;
        }

        @JavascriptInterface
        public boolean openDownloadsOrFiles() {
            runOnUiThread(() -> {
                try {
                    Intent i = new Intent(android.app.DownloadManager.ACTION_VIEW_DOWNLOADS);
                    i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                    startActivity(i);
                } catch (Exception ignored) {}
            });
            return true;
        }

        @JavascriptInterface
        public boolean setStreamVolume(final String stream, final int percent) {
            try {
                AudioManager am = (AudioManager) getSystemService(Context.AUDIO_SERVICE);
                if (am == null) return false;
                String s = stream == null ? "media" : stream.toLowerCase(Locale.US);
                int st = AudioManager.STREAM_MUSIC;
                if (s.contains("ring") || s.contains("zil")) st = AudioManager.STREAM_RING;
                else if (s.contains("alarm")) st = AudioManager.STREAM_ALARM;
                else if (s.contains("call") || s.contains("arama")) st = AudioManager.STREAM_VOICE_CALL;
                int max = am.getStreamMaxVolume(st);
                int target = Math.max(0, Math.min(max, Math.round((Math.max(0, Math.min(100, percent)) / 100.0f) * max)));
                am.setStreamVolume(st, target, AudioManager.FLAG_SHOW_UI);
                return true;
            } catch (Exception e) {
                return false;
            }
        }

        @JavascriptInterface
        public String diagnosePhoneGameLagJson() {
            try {
                // 1. Real Battery Temperature (Thermal Throttling Detection!)
                Intent bat = registerReceiver(null, new IntentFilter(Intent.ACTION_BATTERY_CHANGED));
                double tempC = 32.0;
                int batLevel = -1;
                boolean charging = false;
                if (bat != null) {
                    int tRaw = bat.getIntExtra(BatteryManager.EXTRA_TEMPERATURE, 320);
                    tempC = Math.round((tRaw / 10.0) * 10.0) / 10.0;
                    int lvl = bat.getIntExtra(BatteryManager.EXTRA_LEVEL, -1);
                    int scale = bat.getIntExtra(BatteryManager.EXTRA_SCALE, 100);
                    if (lvl >= 0 && scale > 0) batLevel = Math.round((lvl * 100f) / scale);
                    int st = bat.getIntExtra(BatteryManager.EXTRA_STATUS, -1);
                    charging = (st == BatteryManager.BATTERY_STATUS_CHARGING || st == BatteryManager.BATTERY_STATUS_FULL);
                }

                // 2. Real RAM & Storage
                android.app.ActivityManager am = (android.app.ActivityManager) getSystemService(Context.ACTIVITY_SERVICE);
                android.app.ActivityManager.MemoryInfo mi = new android.app.ActivityManager.MemoryInfo();
                long availMb = 0, totalMb = 0;
                int ramPct = 0;
                if (am != null) {
                    am.getMemoryInfo(mi);
                    availMb = mi.availMem / (1024 * 1024);
                    totalMb = mi.totalMem / (1024 * 1024);
                    if (totalMb > 0) ramPct = (int) Math.round(((totalMb - availMb) * 100.0) / totalMb);
                }
                android.os.StatFs stat = new android.os.StatFs(android.os.Environment.getDataDirectory().getPath());
                double freeGb = Math.round((stat.getAvailableBytes() / (1024.0 * 1024.0 * 1024.0)) * 10.0) / 10.0;

                // 3. Real TCP Ping Latency (1.1.1.1:443)
                int pingMs = -1;
                try {
                    long t0 = System.currentTimeMillis();
                    try (Socket s = new Socket()) {
                        s.connect(new java.net.InetSocketAddress("1.1.1.1", 443), 1800);
                        pingMs = (int) (System.currentTimeMillis() - t0);
                    }
                } catch (Exception ignored) {}

                org.json.JSONArray issues = new org.json.JSONArray();
                if (tempC >= 40.0) issues.put("Termal ısınma (" + tempC + "°C) — işlemci/GPU frekans kısıyor (FPS drop sebebi)");
                if (charging && tempC >= 37.0) issues.put("Şarjda oyun oynanıyor — ekstra ısı üretip kasmayı tetikliyor");
                if (ramPct >= 82 || availMb < 900) issues.put("RAM %" + ramPct + " dolu (sadece " + availMb + " MB boş) — arka plan uygulamaları takılma yapıyor");
                if (freeGb < 4.0) issues.put("Depolama kritik (" + freeGb + " GB boş) — oyun önbelleği yavaşlıyor");
                if (pingMs < 0) issues.put("İnternet bağlantısı yanıt vermiyor");
                else if (pingMs >= 85) issues.put("Ağ gecikmesi yüksek (" + pingMs + " ms) — ping/lag kaynaklı takılma");

                JSONObject res = new JSONObject();
                res.put("ok", true);
                res.put("platform", "TELEFON");
                res.put("temp_c", tempC);
                res.put("battery_pct", batLevel);
                res.put("charging", charging);
                res.put("ram_pct", ramPct);
                res.put("ram_free_mb", availMb);
                res.put("ram_total_mb", totalMb);
                res.put("disk_free_gb", freeGb);
                res.put("ping_ms", pingMs);
                res.put("issues", issues);
                return res.toString();
            } catch (Exception e) {
                return "{\"ok\":false,\"error\":\"" + e.getMessage() + "\"}";
            }
        }

        @JavascriptInterface
        public String boostPhoneGamePerformanceJson() {
            try {
                org.json.JSONArray actions = new org.json.JSONArray();
                android.app.ActivityManager am = (android.app.ActivityManager) getSystemService(Context.ACTIVITY_SERVICE);
                android.app.ActivityManager.MemoryInfo before = new android.app.ActivityManager.MemoryInfo();
                long beforeMb = 0;
                if (am != null) {
                    am.getMemoryInfo(before);
                    beforeMb = before.availMem / (1024 * 1024);
                    try {
                        PackageManager pm = getPackageManager();
                        Intent mainIntent = new Intent(Intent.ACTION_MAIN, null);
                        mainIntent.addCategory(Intent.CATEGORY_LAUNCHER);
                        java.util.List<android.content.pm.ResolveInfo> apps = pm.queryIntentActivities(mainIntent, 0);
                        String selfPkg = getPackageName();
                        int cleared = 0;
                        for (android.content.pm.ResolveInfo ri : apps) {
                            String pkg = ri.activityInfo.packageName;
                            if (pkg != null && !pkg.equals(selfPkg) && !pkg.startsWith("com.android.systemui")) {
                                try { am.killBackgroundProcesses(pkg); cleared++; } catch (Exception ignored) {}
                            }
                        }
                        actions.put(cleared + " arka plan uygulama önbelleği temizlendi");
                    } catch (Exception ignored) {}
                }
                setRingerMode("vibrate");
                actions.put("Bildirimler titreşim/oyun moduna alındı");

                // Thermal-aware brightness optimization
                JSONObject diag = new JSONObject(diagnosePhoneGameLagJson());
                double tempC = diag.optDouble("temp_c", 34.0);
                if (tempC >= 39.5) {
                    setScreenBrightness(62);
                    actions.put("Isınma (" + tempC + "°C) tespit edildi — termal koruma için parlaklık %62'ye düşürüldü");
                }
                long afterMb = diag.optLong("ram_free_mb", beforeMb);
                long freedMb = Math.max(0, afterMb - beforeMb);
                if (freedMb > 0) actions.put("+" + freedMb + " MB RAM serbest bırakıldı");
                diag.put("actions", actions);
                return diag.toString();
            } catch (Exception e) {
                return "{\"ok\":false}";
            }
        }

        @JavascriptInterface
        public void vibrate(int ms) {
            try {
                Vibrator v = (Vibrator) getSystemService(VIBRATOR_SERVICE);
                if (v == null) return;
                if (Build.VERSION.SDK_INT >= 26) {
                    v.vibrate(VibrationEffect.createOneShot(ms, VibrationEffect.DEFAULT_AMPLITUDE));
                } else {
                    v.vibrate(ms);
                }
            } catch (Exception ignored) {
            }
        }
    }
}
