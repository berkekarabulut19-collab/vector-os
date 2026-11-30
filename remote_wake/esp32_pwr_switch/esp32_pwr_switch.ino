// language: C++ (Arduino/ESP32), file: remote_wake/esp32_pwr_switch/esp32_pwr_switch.ino, target: ESP32
// Fiziksel anakart PWR_SW pinini röle / PC817 optokuplör ile dış ağdan (4G/5G) Telegram Bot veya HTTP ile tetikler.
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <WebServer.h>
#include <ArduinoJson.h>

// ── YAPILANDIRMA ─────────────────────────────────────────────────────────────
const char* WIFI_SSID       = "EV_WIFI_ADIN";
const char* WIFI_PASS       = "EV_WIFI_SIFREN";
const char* BOT_TOKEN       = "TELEGRAM_BOT_TOKENIN";
const char* ALLOWED_CHAT_ID = "SENIN_TELEGRAM_CHAT_ID";
const char* WEBHOOK_SECRET  = "JARVIS_WAKE_SECRET_2026";

const int PIN_PWR_RELAY     = 26;   // Optokuplör (PC817) veya 5V röle IN pini -> Anakart PWR_SW paralel
const int PIN_PWR_SENSE     = 27;   // Opsiyonel: Anakart 3.3V / PWR_LED+ okuma pini
const bool RELAY_ACTIVE_LOW = false; // Optokuplör için false, aktif-LOW röle modülü için true

WebServer server(80);
long lastUpdateId = 0;
unsigned long lastPollMs = 0;

void setRelay(bool on) {
  digitalWrite(PIN_PWR_RELAY, (RELAY_ACTIVE_LOW ? !on : on) ? HIGH : LOW);
}

void pulsePowerButton(int durationMs) {
  setRelay(true);
  delay(durationMs);
  setRelay(false);
}

void sendTelegram(const String& chatId, const String& text) {
  WiFiClientSecure client;
  client.setInsecure();
  HTTPClient http;
  String url = String("https://api.telegram.org/bot") + BOT_TOKEN + "/sendMessage";
  if (http.begin(client, url)) {
    http.addHeader("Content-Type", "application/json");
    StaticJsonDocument<256> doc;
    doc["chat_id"] = chatId;
    doc["text"] = text;
    String body;
    serializeJson(doc, body);
    http.POST(body);
    http.end();
  }
}

void pollTelegram() {
  if (WiFi.status() != WL_CONNECTED) return;
  WiFiClientSecure client;
  client.setInsecure();
  HTTPClient http;
  String url = String("https://api.telegram.org/bot") + BOT_TOKEN +
               "/getUpdates?timeout=0&limit=3&offset=" + String(lastUpdateId + 1);
  if (!http.begin(client, url)) return;

  int code = http.GET();
  if (code == 200) {
    String payload = http.getString();
    DynamicJsonDocument doc(4096);
    if (!deserializeJson(doc, payload) && doc["ok"].as<bool>()) {
      for (JsonObject upd : doc["result"].as<JsonArray>()) {
        long uid = upd["update_id"].as<long>();
        if (uid > lastUpdateId) lastUpdateId = uid;

        String chatId = String(upd["message"]["chat"]["id"].as<long long>());
        String cmd = upd["message"]["text"].as<String>();
        cmd.trim();
        cmd.toLowerCase();

        if (chatId != String(ALLOWED_CHAT_ID)) continue;

        if (cmd == "/pcac" || cmd == "/wake" || cmd == "pc aç") {
          pulsePowerButton(380);
          sendTelegram(chatId, "J.A.R.V.I.S. Güç Rölesi: PC güç tuşuna basıldı (380ms). Sistem açılıyor.");
        } else if (cmd == "/forceoff") {
          pulsePowerButton(5200);
          sendTelegram(chatId, "J.A.R.V.I.S. Güç Rölesi: Zorla kapatma (5.2s basılı tutuldu).");
        } else if (cmd == "/durum" || cmd == "/status") {
          bool isOn = digitalRead(PIN_PWR_SENSE) == HIGH;
          sendTelegram(chatId, String("ESP32 Çevrimiçi | IP: ") + WiFi.localIP().toString() +
                               " | PC LED: " + (isOn ? "AÇIK" : "KAPALI/BAĞLI DEĞİL"));
        }
      }
    }
  }
  http.end();
}

bool checkWebhookAuth() {
  String auth = server.header("Authorization");
  return auth == (String("Bearer ") + WEBHOOK_SECRET);
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_PWR_RELAY, OUTPUT);
  pinMode(PIN_PWR_SENSE, INPUT_PULLDOWN);
  setRelay(false);

  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  while (WiFi.status() != WL_CONNECTED) {
    delay(400);
    Serial.print(".");
  }
  Serial.println("\nESP32 Connected: " + WiFi.localIP().toString());

  server.collectHeaders("Authorization");
  server.on("/wake", HTTP_POST, []() {
    if (!checkWebhookAuth()) {
      server.send(401, "application/json", "{\"ok\":false,\"error\":\"unauthorized\"}");
      return;
    }
    pulsePowerButton(380);
    server.send(200, "application/json", "{\"ok\":true,\"action\":\"power_pulse_380ms\"}");
  });

  server.on("/status", HTTP_GET, []() {
    server.send(200, "application/json", "{\"ok\":true,\"device\":\"jarvis_esp32\"}");
  });

  server.begin();
}

void loop() {
  server.handleClient();
  if (millis() - lastPollMs > 2500) {
    lastPollMs = millis();
    pollTelegram();
  }
}
