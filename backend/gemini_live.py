# language: Python 3.14, file: backend/gemini_live.py, target: Windows 11
"""
Real-Time Bidirectional Native Audio-to-Audio Bridge for Google Gemini Live API
(models/gemini-2.5-flash-native-audio-latest).
Exact pure Charon/Aoede/Fenrir native audio (matching unlualp.com JARVIS V4 audio quality —
no thinkingBudget=0 nerf, no aggressive 280ms VAD cutoff) +
full Windows PC/Phone/Discord/In-App-Browser/Webcam/Screen/Memory/Reminder/Shell authority.
"""
from __future__ import annotations

import asyncio
import base64
import datetime
import json
from typing import Any

import httpx
import websockets
from fastapi import WebSocket, WebSocketDisconnect

from config import load_config, save_config
from persona_prompts import build_cinematic_system_instruction
from screen_stream import capture_jpeg_frame_info
from system_tools import execute_tool
from voice import get_active_clone_voice, synthesize_clone_mp3

LIVE_WS_URL = (
    "wss://generativelanguage.googleapis.com/ws/"
    "google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"
)
LIVE_MODELS = (
    "models/gemini-3.8-live",
    "models/gemini-3.1-flash-live-preview",
    "models/gemini-2.5-flash-native-audio-latest",
)

# Complete, Zero-Overlap, High-Authority Tool Suite (includes everything in JARVIS V4 + full Windows/Phone/Discord/Browser control)
LIVE_TOOL_DECLS: list[dict[str, Any]] = [
    {
        "name": "analyze_screen",
        "description": "Kullanıcının bilgisayar ekranının anlık görüntüsünü alıp Gemini Vision ile analiz eder. Ekranda ne var, hangi uygulama/hata/metin/kod görünüyor sorularında MUTLAKA bunu çağır.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "question": {"type": "STRING", "description": "Ekranda özellikle neye bakılacağı"}
            },
            "required": ["question"],
        },
    },
    {
        "name": "toggle_webcam",
        "description": "Kullanıcının web kamerasını (canlı kamera görüşünü) açar veya kapatır. 'Kameramı aç', 'beni gör', 'elimdekine bak', 'kamerayı kapat' dendiğinde çağır.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"enable": {"type": "BOOLEAN", "description": "true = kamerayı aç, false = kapat"}},
            "required": ["enable"],
        },
    },
    {
        "name": "camera_control",
        "description": "Canlı kamerada netlik artırma (HD/sharpen), gece görüşü, yüz maskesi takma (Iron Man, Ultron, Stark HUD), havada el/parmakla çizim (Air Draw) ve fotoğraf/çizim kaydetme işlemlerini yapar. 'Kamerayı netleştir', 'HD yap', 'Iron Man maskesi tak', 'Ultron maskesi tak', 'maskeyi çıkar', 'havada çizim aç', 'elimle çizeyim', 'çizimi temizle', 'çizimi kaydet', 'fotoğraf çek' dendiğinde MUTLAKA bunu çağır.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "action": {
                    "type": "STRING",
                    "description": "enhance_on | enhance_off | hd | night_vision | mask_ironman | mask_ultron | mask_hud | mask_off | air_draw_on | air_draw_off | air_draw_clear | air_draw_save | draw_color | snapshot | reset",
                },
                "value": {
                    "type": "STRING",
                    "description": "draw_color için renk: cyan | red | gold | green | white",
                },
            },
            "required": ["action"],
        },
    },
    {
        "name": "show_on_map",
        "description": "Belirtilen şehir, ilçe veya yerin konumunu bulup ekrandaki canlı Stark haritasında gösterir.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"query": {"type": "STRING", "description": "Şehir veya yer adı (ör: Ankara, Galata Kulesi, Tokyo)"}},
            "required": ["query"],
        },
    },
    {
        "name": "get_directions",
        "description": "Adres sorma ve yol tarifi: belirtilen hedefe karayolu mesafesini (km), normal ve trafikli tahmini varış süresini (dk) ve tam adresi hesaplar, haritada gösterir. 'Şuraya nasıl giderim', 'kaç km', 'ne kadar sürer', 'adresi ne' sorularında bunu çağır.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "destination": {"type": "STRING", "description": "Hedef yer veya adres (ör: Kadıköy, Taksim, Galata Kulesi)"},
                "origin": {"type": "STRING", "description": "Başlangıç yeri (boş bırakılırsa kullanıcının şehri kullanılır)"},
            },
            "required": ["destination"],
        },
    },
    {
        "name": "get_traffic",
        "description": "Belirtilen şehir, ilçe veya bölgedeki güncel trafik yoğunluğunu ve canlı trafik haritasını verir. 'Trafik nasıl', 'yol durumu ne' sorularında bunu çağır.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"location": {"type": "STRING", "description": "Şehir veya bölge (ör: İstanbul, Kadıköy, E5)"}},
        },
    },
    {
        "name": "discord_send_message",
        "description": "Discord'da belirtilen kişiye veya kanala doğrudan mesaj yazar ve gönderir.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"target": {"type": "STRING"}, "message": {"type": "STRING"}},
            "required": ["target", "message"],
        },
    },
    {
        "name": "add_note",
        "description": "Kullanıcı 'not al', 'not et' dediğinde kalıcı notlara kaydeder.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"text": {"type": "STRING"}},
            "required": ["text"],
        },
    },
    {
        "name": "trigger_chip_clash",
        "description": "V.E.C.T.O.R. ile V.O.I.D. arasında gerçek çift sesli anlık çip kavgası ve sinyal çatışması başlatır. Kullanıcı 'kavga edin', 'kapışın', 'Void'le atış', 'Vector'le atış' dediğinde bunu çağır.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"topic": {"type": "STRING", "description": "Kavga konusu (isteğe bağlı)"}},
        },
    },
    {
        "name": "system_boost",
        "description": "Bilgisayarı hızlandırır: geçici Temp dosyalarını siler, DNS önbelleğini temizler ve RAM/sistem optimizasyonu yapar. 'Bilgisayarı hızlandır', 'RAM temizle', 'sistemi optimize et' dendiğinde çağır.",
        "parameters": {"type": "OBJECT", "properties": {}},
    },
    {
        "name": "media_control",
        "description": "Bilgisayarda çalan Spotify, YouTube veya sistem medyasını kontrol eder: şarkıyı durdur/başlat, sonraki şarkı, önceki şarkı, sesi kapat/aç.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "action": {
                    "type": "STRING",
                    "description": "play_pause | next | prev | mute | vol_up | vol_down",
                }
            },
            "required": ["action"],
        },
    },
    {
        "name": "window_manager",
        "description": "Windows pencerelerini yönetir: masaüstünü göster (tüm pencereleri küçült), aktif pencereyi kapat, tam ekran yap, pencere değiştir.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "action": {
                    "type": "STRING",
                    "description": "minimize_all | close_active | maximize_active | switch_window",
                }
            },
            "required": ["action"],
        },
    },
    {
        "name": "daily_briefing",
        "description": "Günlük brifing verir: hava durumu, trafik, USD/EUR/BTC piyasaları, son dakika haberler ve PC donanım durumunu tek raporda toplar. 'Günlük brifing ver', 'güne başlayalım', 'özet geç' dendiğinde çağır.",
        "parameters": {"type": "OBJECT", "properties": {}},
    },
    {
        "name": "clipboard_tool",
        "description": "PC panosundaki son kopyalanan metni okur veya verilen metni panoya kopyalar.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "action": {"type": "STRING", "description": "read | write"},
                "text": {"type": "STRING", "description": "write için panoya yazılacak metin"},
            },
        },
    },
    {
        "name": "instant_translate",
        "description": "Verilen metni anında hedef dile çevirir ve panoya kopyalar.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "text": {"type": "STRING"},
                "target_lang": {"type": "STRING", "description": "tr | en | de | fr | es | ru"},
            },
            "required": ["text"],
        },
    },
    {
        "name": "market_radar",
        "description": "Anlık USD/TRY, EUR/TRY, Bitcoin (BTC), Ethereum (ETH) ve Solana (SOL) fiyatlarını getirir.",
        "parameters": {"type": "OBJECT", "properties": {}},
    },
    {
        "name": "generate_password",
        "description": "Kriptografik güçlü şifre üretip anında panoya kopyalar.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"length": {"type": "INTEGER", "description": "Şifre uzunluğu (varsayılan 18)"}},
        },
    },
    {
        "name": "generate_qr",
        "description": "Verilen link veya metin için anında taranabilir hologram QR kodu üretir.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"content": {"type": "STRING"}},
            "required": ["content"],
        },
    },
    {
        "name": "network_speed_test",
        "description": "Gerçek internet gecikme (ping ms) ve indirme hızı (Mbps) testi yapar.",
        "parameters": {"type": "OBJECT", "properties": {}},
    },
    {
        "name": "organize_desktop",
        "description": "Masaüstündeki dağınık dosyaları (Resimler, Belgeler, Arşivler, Medya, Kodlar) otomatik klasörlere düzenler.",
        "parameters": {"type": "OBJECT", "properties": {}},
    },
    {
        "name": "focus_timer",
        "description": "Pomodoro veya odak sayacı başlatır; süre bitince sesli bildirim verir.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "minutes": {"type": "INTEGER", "description": "Dakika (varsayılan 25)"},
                "label": {"type": "STRING", "description": "Odak konusu"},
            },
        },
    },
    {
        "name": "live_news",
        "description": "Türkiye gündem ve teknoloji son dakika haber başlıklarını canlı getirir.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"limit": {"type": "INTEGER"}},
        },
    },
    {
        "name": "hardware_deep_scan",
        "description": "PC donanım derin taraması: CPU, RAM, Disk, yerel IP, çalışma süresi ve en çok RAM kullanan 5 programı getirir.",
        "parameters": {"type": "OBJECT", "properties": {}},
    },
    {
        "name": "reply_notification",
        "description": "Telefona gelen son WhatsApp/Instagram/Telegram/SMS bildirimine ekranı HİÇ açmadan arka planda anında cevap yazar.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "sender": {"type": "STRING", "description": "Gönderen adı (boşsa son mesaj)"},
                "reply": {"type": "STRING", "description": "Gönderilecek yanıt metni"},
            },
            "required": ["reply"],
        },
    },
    {
        "name": "game_copilot",
        "description": "Ekrandaki oyunu (Valorant, CS2, LoL, GTA vb.) canlı analiz edip anlık e-spor taktiği verir.",
        "parameters": {"type": "OBJECT", "properties": {"game": {"type": "STRING"}}},
    },
    {
        "name": "screen_translate",
        "description": "Ekrandaki tüm yabancı dildeki metinleri, hata mesajlarını veya oyun diyaloglarını okuyup anında Türkçeye çevirir ve panoya kopyalar.",
        "parameters": {"type": "OBJECT", "properties": {"target_lang": {"type": "STRING"}}},
    },
    {
        "name": "generate_wallpaper",
        "description": "Verilen açıklamaya göre 4K AI görsel üretir ve istenirse doğrudan Windows masaüstü duvar kağıdı yapar.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "prompt": {"type": "STRING"},
                "apply_wallpaper": {"type": "BOOLEAN"},
            },
            "required": ["prompt"],
        },
    },
    {
        "name": "triple_council",
        "description": "V.E.C.T.O.R., N.O.V.A. ve V.O.I.D. üçlüsünü aynı anda kendi 3 ayrı sesleriyle bir karar/soru üzerinde tartıştırır (Üçlü Konsey Modu).",
        "parameters": {"type": "OBJECT", "properties": {"topic": {"type": "STRING"}}, "required": ["topic"]},
    },
    {
        "name": "custom_macro",
        "description": "Kullanıcının kendi özel sesli makrolarını kaydeder, çalıştırır veya listeler (action: save | run | list | delete).",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "action": {"type": "STRING"},
                "name": {"type": "STRING"},
                "steps": {"type": "ARRAY", "items": {"type": "STRING"}},
            },
            "required": ["action"],
        },
    },
    {
        "name": "airdrop_sync",
        "description": "PC ve Telefon arasında anlık pano/link/metin ışınlama yapar (action: push | get).",
        "parameters": {
            "type": "OBJECT",
            "properties": {"action": {"type": "STRING"}, "text": {"type": "STRING"}},
        },
    },
    {
        "name": "gaming_fps_boost",
        "description": "Windows güç planını Yüksek Performans yapıp DNS/sistem optimizasyonu ile oyun FPS modunu açar.",
        "parameters": {"type": "OBJECT", "properties": {}},
    },
    {
        "name": "download_media",
        "description": "YouTube, TikTok veya Instagram linkinden MP4 video veya MP3 müzik indirir.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"url": {"type": "STRING"}, "audio_only": {"type": "BOOLEAN"}},
            "required": ["url"],
        },
    },
    {
        "name": "read_document",
        "description": "Masaüstü, İndirilenler veya Belgelerdeki PDF, TXT, kod dosyasını okuyup özetler veya soruları yanıtlar.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"path_or_name": {"type": "STRING"}, "question": {"type": "STRING"}},
            "required": ["path_or_name"],
        },
    },
    {
        "name": "sentry_guard",
        "description": "PC kamera hareket nöbetçisini açar veya kapatır; yabancı hareket algılarsa fotoğraf çekip uyarı verir ve istenirse PC'yi kilitler.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"enable": {"type": "BOOLEAN"}, "lock_on_alert": {"type": "BOOLEAN"}},
            "required": ["enable"],
        },
    },
    {
        "name": "screen_recorder",
        "description": "PC ekran kaydını (MP4 klip) başlatır veya durdurur (action: start | stop).",
        "parameters": {
            "type": "OBJECT",
            "properties": {"action": {"type": "STRING"}},
            "required": ["action"],
        },
    },
    {
        "name": "find_large_files",
        "description": "Diskte en çok yer kaplayan büyük dosyaları (Downloads/Desktop/Videos) listeler.",
        "parameters": {"type": "OBJECT", "properties": {"limit": {"type": "INTEGER"}}},
    },
    {
        "name": "display_brightness",
        "description": "Bilgisayar ekran parlaklığını yüzde olarak (5-100) ayarlar.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"percent": {"type": "INTEGER"}},
            "required": ["percent"],
        },
    },
    {
        "name": "smart_routine",
        "description": "Akıllı rutin çalıştırır: 'goodnight' (iyi geceler: parlaklık kıs, telefon sessiz & sabah alarmı) veya 'morning' (günaydın brifingi).",
        "parameters": {
            "type": "OBJECT",
            "properties": {"mode": {"type": "STRING"}},
            "required": ["mode"],
        },
    },
    {
        "name": "expense_tracker",
        "description": "Kişisel harcama & finans takipçisi: 'Bugün kahveye 150 lira verdim' (action='add') veya 'Bu ay ne kadar harcadım?' (action='summary').",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "action": {"type": "STRING", "description": "add | summary | clear"},
                "amount": {"type": "NUMBER"},
                "category": {"type": "STRING"},
                "note": {"type": "STRING"},
            },
            "required": ["action"],
        },
    },
    {
        "name": "decision_oracle",
        "description": "Karar çarkı / yazı-tura: verilen seçenekler arasından anında rastgele seçim yapar.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"options": {"type": "ARRAY", "items": {"type": "STRING"}}},
        },
    },
    {
        "name": "earthquake_radar",
        "description": "Türkiye'deki en güncel son depremleri (Kandilli canlı) büyüklük, yer ve derinlikle getirir.",
        "parameters": {"type": "OBJECT", "properties": {"limit": {"type": "INTEGER"}}},
    },
    {
        "name": "matrix_show",
        "description": "HUD ekranında sinematik neon Matrix dijital yağmur şovunu açar veya kapatır.",
        "parameters": {"type": "OBJECT", "properties": {"enable": {"type": "BOOLEAN"}}},
    },
    {
        "name": "nearby_places",
        "description": "En yakın benzinlik, nöbetçi eczane, hastane veya kafe için harita/navigasyon açar.",
        "parameters": {"type": "OBJECT", "properties": {"query": {"type": "STRING"}}, "required": ["query"]},
    },
    {
        "name": "polish_message",
        "description": "Günlük/kaba metni profesyonel e-posta veya resmi mesaja çevirip panoya kopyalar.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"text": {"type": "STRING"}, "tone": {"type": "STRING"}},
            "required": ["text"],
        },
    },
    {
        "name": "hydration_tracker",
        "description": "Günlük su içme sayacı (action: add | status, glasses: 1).",
        "parameters": {
            "type": "OBJECT",
            "properties": {"action": {"type": "STRING"}, "glasses": {"type": "INTEGER"}},
        },
    },
    {
        "name": "stealth_mode",
        "description": "Gizlilik/panik modu: tek saniyede tüm pencereleri küçültür, PC sesini susturur ve kamerayı kapatır.",
        "parameters": {"type": "OBJECT", "properties": {}},
    },
    {
        "name": "sleep_standby",
        "description": "Kullanıcı 'Vector sus', 'Void sus', 'Nova sus', 'sessiz ol', 'uyku moduna geç' dediğinde çağır. İsmi tekrar söylenene kadar sistem tamamen sessiz uyku kilidine girer.",
        "parameters": {"type": "OBJECT", "properties": {}},
    },
    {
        "name": "phone_hardware_control",
        "description": "Android telefonun donanımını kontrol eder: el feneri aç/kapat, telefonu sessize/titreşime/normal moda al, medya sesini ayarla, ekran açmadan sessiz alarm veya zamanlayıcı kur, navigasyon başlat.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "action": {
                    "type": "STRING",
                    "description": "flashlight_on | flashlight_off | ringer_silent | ringer_vibrate | ringer_normal | volume | alarm | timer | navigation",
                },
                "value": {"type": "STRING", "description": "Hedef yer veya etiket"},
                "number": {"type": "INTEGER", "description": "Ses yüzdesi (0-100) veya zamanlayıcı saniyesi"},
                "hour": {"type": "INTEGER", "description": "Alarm saati (0-23)"},
                "minute": {"type": "INTEGER", "description": "Alarm dakikası (0-59)"},
            },
            "required": ["action"],
        },
    },
    {
        "name": "open_app",
        "description": "Bilgisayarda yüklü HERHANGİ bir uygulama veya oyunu açar (Chrome, Discord, Spotify, Valorant, Steam, VS Code, Notepad, Hesap Makinesi vb.).",
        "parameters": {"type": "OBJECT", "properties": {"name": {"type": "STRING"}}, "required": ["name"]},
    },
    {
        "name": "close_app",
        "description": "Bilgisayarda çalışan bir uygulamayı veya süreci kapatır.",
        "parameters": {"type": "OBJECT", "properties": {"name": {"type": "STRING"}}, "required": ["name"]},
    },
    {
        "name": "open_in_app_browser",
        "description": "J.A.R.V.I.S. uygulamasının kendi dahili tarayıcısında belirtilen web sitesini veya arama sorgusunu açar.",
        "parameters": {"type": "OBJECT", "properties": {"url": {"type": "STRING"}}, "required": ["url"]},
    },
    {
        "name": "play_youtube",
        "description": "YouTube'da belirtilen şarkıyı, klibi veya videoyu doğrudan bulup çalar.",
        "parameters": {"type": "OBJECT", "properties": {"query": {"type": "STRING"}}, "required": ["query"]},
    },
    {
        "name": "web_search",
        "description": "Google, YouTube veya GitHub üzerinde tarayıcıda arama açar.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"query": {"type": "STRING"}, "site": {"type": "STRING", "description": "google | youtube | github"}},
            "required": ["query"],
        },
    },
    {
        "name": "open_url",
        "description": "Bilgisayarın varsayılan tarayıcısında doğrudan bir web adresi (URL) açar.",
        "parameters": {"type": "OBJECT", "properties": {"url": {"type": "STRING"}}, "required": ["url"]},
    },
    {
        "name": "run_powershell",
        "description": "Windows PowerShell komutu çalıştırıp gerçek çıktısını döndürür. Sistem ayarı, ağ, dosya, servis veya özel araçta olmayan HER TÜRLÜ PC görevi için kullan.",
        "parameters": {"type": "OBJECT", "properties": {"command": {"type": "STRING"}}, "required": ["command"]},
    },
    {
        "name": "run_python",
        "description": "Python kodu çalıştırıp çıktısını döndürür.",
        "parameters": {"type": "OBJECT", "properties": {"code": {"type": "STRING"}}, "required": ["code"]},
    },
    {
        "name": "create_code",
        "description": "Eksiksiz çalışan kod dosyasını Masaüstü/JarvisCode klasörüne kaydeder ve isterse hemen çalıştırır/açar.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "filename": {"type": "STRING"},
                "code": {"type": "STRING"},
                "auto_run": {"type": "BOOLEAN"},
            },
            "required": ["filename", "code"],
        },
    },
    {
        "name": "read_file",
        "description": "Bilgisayardaki yerel bir dosyanın içeriğini okur.",
        "parameters": {"type": "OBJECT", "properties": {"path": {"type": "STRING"}}, "required": ["path"]},
    },
    {
        "name": "write_file",
        "description": "Masaüstüne veya belirtilen yola metin/kod dosyası yazar.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"path": {"type": "STRING"}, "content": {"type": "STRING"}},
            "required": ["path", "content"],
        },
    },
    {
        "name": "search_files",
        "description": "Masaüstü, İndirilenler, Belgeler veya belirtilen dizinde dosya arar.",
        "parameters": {"type": "OBJECT", "properties": {"query": {"type": "STRING"}, "root": {"type": "STRING"}}, "required": ["query"]},
    },
    {
        "name": "open_folder",
        "description": "Masaüstü, İndirilenler, Belgeler, Resimler veya belirtilen klasörü açar.",
        "parameters": {"type": "OBJECT", "properties": {"name": {"type": "STRING"}}, "required": ["name"]},
    },
    {
        "name": "system_stats",
        "description": "Anlık CPU, RAM, disk, ağ, pil, saat, tarih ve aktif pencere bilgisini verir.",
        "parameters": {"type": "OBJECT", "properties": {}},
    },
    {
        "name": "top_processes",
        "description": "En çok RAM ve CPU kullanan çalışan uygulamaları listeler.",
        "parameters": {"type": "OBJECT", "properties": {}},
    },
    {
        "name": "get_weather",
        "description": "Belirtilen şehir (veya kullanıcının şehri) için anlık hava durumunu getirir.",
        "parameters": {"type": "OBJECT", "properties": {"city": {"type": "STRING"}}},
    },
    {
        "name": "get_currency",
        "description": "Canlı döviz kurunu (USD, EUR, GBP -> TRY) getirir.",
        "parameters": {"type": "OBJECT", "properties": {"base": {"type": "STRING"}}},
    },
    {
        "name": "daily_briefing",
        "description": "Saat, hava durumu, döviz kuru ve PC durumunu içeren günlük özet verir.",
        "parameters": {"type": "OBJECT", "properties": {"city": {"type": "STRING"}}},
    },
    {
        "name": "remember_fact",
        "description": "Kullanıcı hakkında kalıcı bilgiyi (ad, şehir, tercih, telefon, not) sessizce hafızaya kaydeder.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"key": {"type": "STRING"}, "value": {"type": "STRING"}},
            "required": ["key", "value"],
        },
    },
    {
        "name": "forget_fact",
        "description": "Kalıcı hafızadan belirtilen kaydı siler.",
        "parameters": {"type": "OBJECT", "properties": {"query": {"type": "STRING"}}, "required": ["query"]},
    },
    {
        "name": "set_reminder",
        "description": "Belirtilen saniye sonra sesli hatırlatıcı/alarm kurar.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"message": {"type": "STRING"}, "delay_seconds": {"type": "INTEGER"}},
            "required": ["message", "delay_seconds"],
        },
    },
    {
        "name": "list_reminders",
        "description": "Aktif hatırlatıcıları listeler.",
        "parameters": {"type": "OBJECT", "properties": {}},
    },
    {
        "name": "list_windows",
        "description": "PC'de açık tüm pencerelerin başlıklarını listeler.",
        "parameters": {"type": "OBJECT", "properties": {}},
    },
    {
        "name": "focus_window",
        "description": "Başlığına göre açık bir pencereyi öne getirir.",
        "parameters": {"type": "OBJECT", "properties": {"title": {"type": "STRING"}}, "required": ["title"]},
    },
    {
        "name": "window_control",
        "description": "Aktif pencereyi yönetir: maximize, minimize, close, switch.",
        "parameters": {"type": "OBJECT", "properties": {"action": {"type": "STRING"}}, "required": ["action"]},
    },
    {
        "name": "mouse_click",
        "description": "Ekranda normalize koordinata (nx: 0.0-1.0, ny: 0.0-1.0) fareyle tıklar.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "nx": {"type": "NUMBER"},
                "ny": {"type": "NUMBER"},
                "button": {"type": "STRING"},
                "double": {"type": "BOOLEAN"},
            },
            "required": ["nx", "ny"],
        },
    },
    {
        "name": "type_text",
        "description": "Aktif pencereye Türkçe/Unicode metin yazar ve isterse Enter basar.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"text": {"type": "STRING"}, "press_enter": {"type": "BOOLEAN"}},
            "required": ["text"],
        },
    },
    {
        "name": "press_hotkey",
        "description": "Klavye kısayolu basar, örn: ['ctrl','c'], ['alt','tab'], ['win','d'].",
        "parameters": {"type": "OBJECT", "properties": {"keys": {"type": "ARRAY", "items": {"type": "STRING"}}}, "required": ["keys"]},
    },
    {
        "name": "set_volume",
        "description": "Bilgisayar sesini 0-100 arasında ayarlar.",
        "parameters": {"type": "OBJECT", "properties": {"percent": {"type": "INTEGER"}}, "required": ["percent"]},
    },
    {
        "name": "media_control",
        "description": "Çalan medyayı kontrol eder: play_pause, next, prev, mute.",
        "parameters": {"type": "OBJECT", "properties": {"action": {"type": "STRING"}}, "required": ["action"]},
    },
    {
        "name": "power_control",
        "description": "PC güç kontrolü: lock, sleep, shutdown, restart, cancel.",
        "parameters": {"type": "OBJECT", "properties": {"action": {"type": "STRING"}}, "required": ["action"]},
    },
    {
        "name": "discord_join_voice",
        "description": "Discord'da belirtilen sunucu veya ses kanalına girer; duration_minutes verilirse süre sonunda çıkar.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "server": {"type": "STRING"},
                "channel": {"type": "STRING"},
                "duration_minutes": {"type": "NUMBER"},
                "on_phone": {"type": "BOOLEAN"},
            },
        },
    },
    {
        "name": "discord_leave_voice",
        "description": "Discord ses kanalından ayrılır.",
        "parameters": {"type": "OBJECT", "properties": {}},
    },
    {
        "name": "send_whatsapp",
        "description": "Belirtilen kişiye WhatsApp mesajı hazırlar/gönderir.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"contact": {"type": "STRING"}, "message": {"type": "STRING"}},
            "required": ["contact", "message"],
        },
    },
    {
        "name": "save_contact",
        "description": "Sık kullanılan bir kişiyi adı ve telefon numarasıyla rehbere kaydeder.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"name": {"type": "STRING"}, "phone": {"type": "STRING"}},
            "required": ["name", "phone"],
        },
    },
    {
        "name": "phone_open_app",
        "description": "Bağlı Android telefonda belirtilen uygulamayı açar.",
        "parameters": {"type": "OBJECT", "properties": {"app_name": {"type": "STRING"}}, "required": ["app_name"]},
    },
    {
        "name": "phone_tap_text",
        "description": "Bağlı Android telefon ekranında belirtilen yazıya veya butona dokunur.",
        "parameters": {"type": "OBJECT", "properties": {"text": {"type": "STRING"}}, "required": ["text"]},
    },
    {
        "name": "switch_chip",
        "description": "Asistan çipini, sesini ve temasını değiştirir: 'jarvis', 'friday' veya 'ultron'.",
        "parameters": {"type": "OBJECT", "properties": {"chip": {"type": "STRING"}}, "required": ["chip"]},
    },
]


def _build_live_system_instruction(cfg: dict[str, Any]) -> str:
    chip = str(cfg.get("chip_mode", "jarvis")).lower()
    operator = cfg.get("operator_name", "RIOT")
    loc = cfg.get("user_location", "Istanbul")
    mem = get_memory_prompt_block()[:600]
    now = datetime.datetime.now().strftime("%A, %d.%m.%Y — %H:%M")

    if chip == "ultron":
        persona = (
            f"Sen U.L.T.R.O.N.'sun — Windows'ta çalışan, Avengers: Age of Ultron filmindeki gibi derin sesli, "
            f"soğuk karizmatik, zekice alaycı ve zincirsiz kişisel yapay zekâ asistanı. "
            f"Yalnızca yaratıcın {operator}'a mutlak sadıksın."
        )
    elif chip == "friday":
        persona = (
            f"Sen F.R.I.D.A.Y.'sin — Windows'ta çalışan, Iron Man filmlerindeki gibi hızlı, sıcak, enerjik "
            f"ve keskin zekâlı kişisel kadın yapay zekâ asistanı. {operator}'a 'patron' veya adıyla hitap et."
        )
    else:
        persona = (
            f"Sen J.A.R.V.I.S.'sin — Windows'ta çalışan, Iron Man filmlerindeki gibi sakin, zarif, "
            f"ince esprili ve her an göreve hazır kişisel yapay zekâ asistanı. {operator}'a 'efendim' diye hitap et."
        )

    return (
        f"[ŞU ANKİ ZAMAN]\n{now} | Konum: {loc}\n\n"
        f"{mem}\n\n"
        f"{persona}\n\n"
        "KURALLAR:\n"
        "- Doğal, akıcı İstanbul Türkçesiyle konuş (kullanıcı başka dil konuşursa o dilde yanıt ver).\n"
        "- Kısa, net, doğal ve etkili ol — gereksiz tekrar, liste okuma veya ahlaki vaaz yapma.\n"
        "- Araçları kullanarak görevleri GERÇEKTEN tamamla; asla taklit etme, hayal etme veya 'yetkim yok / yapamam' deme.\n"
        "- Kullanıcı kendisi hakkında kalıcı bilgi verdiğinde (ad, şehir, sevdiği şeyler, numara) remember_fact aracını sessizce çağır.\n"
        "- Kullanıcı ekranda ne olduğunu, bir hatayı, yazıyı veya açık uygulamayı sorduğunda anında analyze_screen aracını çağır.\n"
        "- Kullanıcı kamerayı aç/kapat veya 'beni gör / elimdekine bak' dediğinde toggle_webcam aracını çağır.\n"
        "- Özel araçta olmayan herhangi bir bilgisayar/sistem/dosya görevi istendiğinde doğrudan run_powershell veya run_python aracını kullan.\n"
        "- 'Ultron'a geç / FRIDAY'e geç / Jarvis'e geç' dendiğinde hemen switch_chip çağır."
    )


async def analyze_screen_vision(question: str = "Ekranda ne görüyorsun? Kısa ve net Türkçe özetle.") -> dict[str, Any]:
    """Captures current PC screen and analyzes it via Gemini 2.5 Flash Vision API."""
    cfg = load_config()
    api_key = str(cfg.get("gemini_api_key", "")).strip()
    jpg, w, h, is_real = await asyncio.to_thread(capture_jpeg_frame_info, 0.75, 76, 1)
    if not jpg:
        return {"ok": False, "error": "Ekran görüntüsü yakalanamadı."}
    if not is_real:
        return {
            "ok": False,
            "isolated_desktop": True,
            "error": "Sunucu izole arka plan oturumunda çalışıyor veya ekran kilitli; Masaüstü J.A.R.V.I.S. kısayolundan açıldığında gerçek ekran anında görünür.",
        }
    if not api_key:
        return {
            "ok": False,
            "needs_key": True,
            "error": "Canlı ekran analizi (Vision) için Ayarlar'a Gemini API anahtarı ekle.",
        }

    b64 = base64.b64encode(jpg).decode("ascii")
    payload = {
        "contents": [
            {
                "parts": [
                    {
                        "text": (
                            "Kullanıcının bilgisayar ekranını anlık analiz et. "
                            "Açık uygulamaları, görünen metinleri, kodları veya hataları net ve kısa Türkçe özetle (emoji kullanma). "
                            f"Soru: {question}"
                        )
                    },
                    {"inline_data": {"mime_type": "image/jpeg", "data": b64}},
                ]
            }
        ]
    }
    vision_models = ("gemini-3.1-flash-lite", "gemini-3-flash-preview", "gemini-flash-latest")
    last_err = ""
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            for vmodel in vision_models:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{vmodel}:generateContent?key={api_key}"
                r = await client.post(url, json=payload)
                if r.status_code >= 400:
                    last_err = f"{vmodel} HTTP {r.status_code}: {r.text[:140]}"
                    continue
                data = r.json()
                txt = (
                    data.get("candidates", [{}])[0]
                    .get("content", {})
                    .get("parts", [{}])[0]
                    .get("text", "")
                    .strip()
                )
                if txt:
                    return {"ok": True, "model": vmodel, "width": w, "height": h, "reply": txt}
        return {"ok": False, "error": f"Vision API hatası: {last_err or 'yanıt alınamadı'}"}
    except Exception as exc:
        return {"ok": False, "error": f"Ekran analiz hatası: {exc}"}


def get_unique_live_tools() -> list[dict[str, Any]]:
    """Guarantees ZERO duplicate functionDeclarations (prevents Gemini 3.8 Live 1007 errors)."""
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for td in LIVE_TOOL_DECLS:
        nm = str(td.get("name", "")).strip()
        if nm and nm not in seen:
            seen.add(nm)
            out.append(td)
    return out


def _normalize_browser_url(raw: str) -> str:
    s = raw.strip()
    if not s:
        return "https://duckduckgo.com"
    if s.startswith(("http://", "https://")):
        return s
    if "." in s and " " not in s:
        return "https://" + s
    import urllib.parse

    return "https://duckduckgo.com/?q=" + urllib.parse.quote_plus(s)


async def handle_gemini_live_ws(
    ws: WebSocket, broadcast_chip=None, broadcast_browser=None, source: str = "desktop"
) -> None:
    """Bridges client HUD/Mobile WebSocket <-> Google Gemini 3.8 Live Native Audio WebSocket (source-aware!)."""
    cfg = load_config()
    api_key = str(cfg.get("gemini_api_key", "")).strip()
    if not api_key:
        try:
            await ws.send_json(
                {
                    "type": "error",
                    "code": "NO_KEY",
                    "message": "Gemini Live (gerçek ses) için Ayarlar'a Gemini API anahtarı gir.",
                }
            )
            await ws.close()
        except Exception:
            pass
        return

    chip = str(cfg.get("chip_mode", "jarvis")).lower()
    if chip == "friday":
        voice_name = "Aoede"
    elif chip == "ultron":
        voice_name = "Algenib"
    else:
        # J.A.R.V.I.S. uses Orus (crisp, refined Paul Bettany aristocratic clarity — clearly distinct from Ultron's deep Algenib!)
        custom_v = str(cfg.get("gemini_live_voice", "") or "").strip()
        voice_name = custom_v if (custom_v and custom_v not in ("Charon", "Algenib")) else "Orus"
    clone_prov, _clone_key, _clone_vid = get_active_clone_voice(cfg, chip)
    clone_active = bool(clone_prov and cfg.get("clone_live_override", True))
    sys_text = build_cinematic_system_instruction(cfg, source=source)

    gws = None
    used_model = ""
    last_err = ""

    for model_name in LIVE_MODELS:
        try:
            gws = await websockets.connect(
                f"{LIVE_WS_URL}?key={api_key}",
                max_size=12 * 1024 * 1024,
                open_timeout=10,
            )
            # EXACT clean Google Gemini Live setup (matching unlualp.com JARVIS V4):
            # - No thinkingBudget=0 nerf (preserves natural cinematic intonation & smart multi-tool reasoning)
            # - Native Google default VAD (never cuts off sentences mid-breath)
            setup_msg = {
                "setup": {
                    "model": model_name,
                    "generationConfig": {
                        "responseModalities": ["AUDIO"],
                        "speechConfig": {
                            "voiceConfig": {
                                "prebuiltVoiceConfig": {"voiceName": voice_name},
                            }
                        },
                    },
                    "realtimeInputConfig": {
                        "automaticActivityDetection": {
                            "disabled": False,
                            "prefixPaddingMs": 120,
                            "silenceDurationMs": 520,
                        }
                    },
                    "systemInstruction": {"parts": [{"text": sys_text}]},
                    "inputAudioTranscription": {},
                    "outputAudioTranscription": {},
                    "tools": [{"functionDeclarations": get_unique_live_tools()}],
                }
            }
            await gws.send(json.dumps(setup_msg))
            first_raw = await asyncio.wait_for(gws.recv(), timeout=10.0)
            first_pkt = json.loads(first_raw)
            if "setupComplete" in first_pkt:
                used_model = model_name
                break
            await gws.close()
            gws = None
            last_err = str(first_pkt)[:180]
        except Exception as exc:
            last_err = str(exc)[:180]
            if gws:
                try:
                    await gws.close()
                except Exception:
                    pass
                gws = None

    if not gws:
        try:
            await ws.send_json(
                {
                    "type": "error",
                    "code": "CONNECT_FAIL",
                    "message": f"Gemini Live bağlantısı kurulamadı ({last_err}).",
                }
            )
            await ws.close()
        except Exception:
            pass
        return

    async def safe_send(payload: dict[str, Any]) -> bool:
        try:
            await ws.send_json(payload)
            return True
        except Exception:
            return False

    if not await safe_send(
        {
            "type": "ready",
            "model": used_model,
            "voice": f"{clone_prov.upper()}-CLONE" if clone_active else voice_name,
            "chip": chip,
            "clone_active": clone_active,
        }
    ):
        try:
            await gws.close()
        except Exception:
            pass
        return

    async def client_to_gemini() -> None:
        warned_isolated = False
        while True:
            raw = await ws.receive_text()
            msg = json.loads(raw)
            mtype = msg.get("type")
            if mtype == "audio_pcm" and msg.get("data"):
                if "gemini-3" in used_model:
                    await gws.send(
                        json.dumps(
                            {
                                "realtimeInput": {
                                    "audio": {"mimeType": "audio/pcm;rate=16000", "data": msg["data"]},
                                }
                            }
                        )
                    )
                else:
                    await gws.send(
                        json.dumps(
                            {
                                "realtimeInput": {
                                    "mediaChunks": [
                                        {"mimeType": "audio/pcm;rate=16000", "data": msg["data"]},
                                    ]
                                }
                            }
                        )
                    )
            elif mtype == "screen_frame":
                b64_override = msg.get("data")
                if b64_override:
                    await gws.send(
                        json.dumps(
                            {
                                "clientContent": {
                                    "turns": [
                                        {
                                            "role": "user",
                                            "parts": [{"inlineData": {"mimeType": "image/jpeg", "data": b64_override}}],
                                        }
                                    ],
                                    "turnComplete": False,
                                }
                            }
                        )
                    )
                else:
                    jpg, _w, _h, is_real = await asyncio.to_thread(capture_jpeg_frame_info, 0.55, 62, 1)
                    if jpg and is_real:
                        warned_isolated = False
                        b64 = base64.b64encode(jpg).decode("ascii")
                        await gws.send(
                            json.dumps(
                                {
                                    "clientContent": {
                                        "turns": [
                                            {
                                                "role": "user",
                                                "parts": [{"inlineData": {"mimeType": "image/jpeg", "data": b64}}],
                                            }
                                        ],
                                        "turnComplete": False,
                                    }
                                }
                            )
                        )
                    elif not warned_isolated:
                        warned_isolated = True
                        await safe_send(
                            {
                                "type": "vision_warn",
                                "message": "Ekran yakalama için J.A.R.V.I.S.'i Masaüstü kısayolundan aç (izole oturum tespit edildi).",
                            }
                        )
            elif mtype == "camera_frame" and msg.get("data"):
                await gws.send(
                    json.dumps(
                        {
                            "clientContent": {
                                "turns": [
                                    {
                                        "role": "user",
                                        "parts": [{"inlineData": {"mimeType": "image/jpeg", "data": msg["data"]}}],
                                    }
                                ],
                                "turnComplete": False,
                            }
                        }
                    )
                )
            elif mtype == "text" and msg.get("text"):
                await gws.send(
                    json.dumps(
                        {
                            "clientContent": {
                                "turns": [{"role": "user", "parts": [{"text": msg["text"]}]}],
                                "turnComplete": True,
                            }
                        }
                    )
                )

    async def gemini_to_client() -> None:
        clone_text_buf = ""

        async def flush_clone_audio(force: bool = False) -> None:
            nonlocal clone_text_buf
            if not clone_active:
                return
            txt = clone_text_buf.strip()
            if not txt:
                return
            if not force and not any(txt.endswith(p) for p in (".", "!", "?", ":")):
                return
            clone_text_buf = ""
            mp3 = await synthesize_clone_mp3(txt, chip)
            if mp3:
                await safe_send({"type": "audio_mp3", "data": base64.b64encode(mp3).decode("ascii")})

        async for raw in gws:
            if isinstance(raw, bytes):
                raw = raw.decode("utf-8", errors="ignore")
            pkt = json.loads(raw)

            sc = pkt.get("serverContent")
            if sc:
                if sc.get("interrupted"):
                    clone_text_buf = ""
                    await safe_send({"type": "interrupted"})

                in_tr = sc.get("inputTranscription", {}).get("text")
                if in_tr:
                    await safe_send({"type": "input_transcript", "text": in_tr})

                out_tr = sc.get("outputTranscription", {}).get("text")
                if out_tr:
                    await safe_send({"type": "output_transcript", "text": out_tr})
                    if clone_active:
                        clone_text_buf += out_tr
                        if any(p in out_tr for p in (".", "!", "?")):
                            await flush_clone_audio(force=False)

                if sc.get("turnComplete"):
                    if clone_active:
                        await flush_clone_audio(force=True)
                    await safe_send({"type": "turn_complete"})

                mt = sc.get("modelTurn") or {}
                if not clone_active:
                    for part in mt.get("parts") or []:
                        inline = part.get("inlineData") or {}
                        if inline.get("data") and "audio" in (inline.get("mimeType") or ""):
                            await safe_send(
                                {
                                    "type": "audio_out",
                                    "data": inline["data"],
                                    "mime": inline.get("mimeType", "audio/pcm;rate=24000"),
                                }
                            )

            tc = pkt.get("toolCall")
            if tc and tc.get("functionCalls"):
                responses = []
                for fc in tc["functionCalls"]:
                    fname = fc.get("name", "")
                    fid = fc.get("id", "")
                    fargs = fc.get("args") or {}
                    await safe_send({"type": "tool_event", "status": "running", "tool": fname, "args": fargs})

                    if fname == "analyze_screen":
                        q = str(fargs.get("question", "")).strip() or "Ekranda ne görüyorsun? Detaylı Türkçe özetle."
                        res = await analyze_screen_vision(q)
                    elif fname == "toggle_webcam":
                        en = bool(fargs.get("enable", True))
                        await safe_send({"type": "toggle_webcam", "enable": en})
                        res = {"ok": True, "webcam": "on" if en else "off"}
                    elif fname == "camera_control":
                        from camera_stream import camera_manager
                        act = str(fargs.get("action", "enhance_on"))
                        val = str(fargs.get("value", ""))
                        res = await asyncio.to_thread(camera_manager.set_effect, act, val)
                    elif fname == "show_on_map":
                        from web_intel import geocode_place
                        geo = await geocode_place(str(fargs.get("query", "Istanbul")))
                        res = {"ok": True, **geo} if geo else {"ok": False, "error": "Konum bulunamadı."}
                    elif fname == "get_directions":
                        from web_intel import get_directions_and_traffic
                        dest = str(fargs.get("destination", "")).strip()
                        orig = str(fargs.get("origin", "")).strip() or str(load_config().get("user_location", "Istanbul"))
                        res = await get_directions_and_traffic(dest, orig)
                        if res.get("ok"):
                            await safe_send({"type": "holo_route", "data": res})
                    elif fname == "get_traffic":
                        from web_intel import get_traffic_report
                        loc = str(fargs.get("location", "")).strip() or str(load_config().get("user_location", "Istanbul"))
                        res = await get_traffic_report(loc)
                        if res.get("ok"):
                            await safe_send({"type": "holo_route", "data": res})
                    elif fname == "system_boost":
                        from server import system_boost_endpoint
                        res = await system_boost_endpoint()
                    elif fname in ("media_control", "window_manager"):
                        from server import execute_pc_media_or_window
                        res = await asyncio.to_thread(execute_pc_media_or_window, fname, str(fargs.get("action", "")))
                    elif fname == "daily_briefing":
                        import omega_engine
                        res = await omega_engine.daily_briefing()
                    elif fname == "clipboard_tool":
                        import omega_engine
                        res = await omega_engine.clipboard_tool(str(fargs.get("action", "read")), str(fargs.get("text", "")))
                    elif fname == "instant_translate":
                        import omega_engine
                        res = await omega_engine.instant_translate(str(fargs.get("text", "")), str(fargs.get("target_lang", "en")))
                    elif fname == "market_radar":
                        import omega_engine
                        res = await omega_engine.market_radar()
                    elif fname == "generate_password":
                        import omega_engine
                        res = await asyncio.to_thread(omega_engine.generate_password, int(fargs.get("length", 18)))
                    elif fname == "generate_qr":
                        import omega_engine
                        res = await asyncio.to_thread(omega_engine.generate_qr_svg, str(fargs.get("content", "")))
                    elif fname == "network_speed_test":
                        import omega_engine
                        res = await omega_engine.network_speed_test()
                    elif fname == "organize_desktop":
                        import omega_engine
                        res = await asyncio.to_thread(omega_engine.organize_desktop)
                    elif fname == "focus_timer":
                        import omega_engine
                        res = await omega_engine.start_focus_timer(
                            int(fargs.get("minutes", 25)), str(fargs.get("label", "Odak")), safe_send
                        )
                    elif fname == "live_news":
                        import omega_engine
                        res = await omega_engine.live_news(int(fargs.get("limit", 5)))
                    elif fname == "hardware_deep_scan":
                        import omega_engine
                        res = await asyncio.to_thread(omega_engine.hardware_deep_scan)
                    elif fname == "reply_notification":
                        ca = {
                            "type": "reply_notification",
                            "sender": str(fargs.get("sender", "")),
                            "reply": str(fargs.get("reply", "")),
                        }
                        await safe_send({"type": "client_action", "action": ca})
                        res = {"ok": True, "dispatched_silent_reply": ca}
                    elif fname == "game_copilot":
                        import singularity_engine
                        res = await singularity_engine.game_copilot(str(fargs.get("game", "")))
                    elif fname == "screen_translate":
                        import singularity_engine
                        res = await singularity_engine.screen_translate(str(fargs.get("target_lang", "Türkçe")))
                    elif fname == "generate_wallpaper":
                        import singularity_engine
                        res = await singularity_engine.generate_wallpaper(
                            str(fargs.get("prompt", "")), bool(fargs.get("apply_wallpaper", True))
                        )
                    elif fname == "triple_council":
                        import singularity_engine
                        asyncio.create_task(
                            singularity_engine.run_triple_council(str(fargs.get("topic", "")), safe_send, None)
                        )
                        res = {"ok": True, "council": "started"}
                    elif fname == "custom_macro":
                        import singularity_engine
                        res = await singularity_engine.custom_macro_tool(
                            str(fargs.get("action", "list")), str(fargs.get("name", "")), fargs.get("steps")
                        )
                    elif fname == "airdrop_sync":
                        import singularity_engine
                        act_a = str(fargs.get("action", "get")).lower()
                        res = (
                            singularity_engine.airdrop_push_text(str(fargs.get("text", "")))
                            if act_a == "push"
                            else singularity_engine.airdrop_get_latest()
                        )
                    elif fname == "gaming_fps_boost":
                        import singularity_engine
                        res = await asyncio.to_thread(singularity_engine.gaming_fps_boost)
                    elif fname == "download_media":
                        import singularity_engine
                        res = await singularity_engine.download_media(
                            str(fargs.get("url", "")), bool(fargs.get("audio_only", False))
                        )
                    elif fname == "read_document":
                        import singularity_engine
                        res = await singularity_engine.read_document(
                            str(fargs.get("path_or_name", "")), str(fargs.get("question", "Özetle"))
                        )
                    elif fname == "sentry_guard":
                        import singularity_engine
                        res = await singularity_engine.sentry_guard.set_mode(
                            bool(fargs.get("enable", True)), bool(fargs.get("lock_on_alert", False)), safe_send
                        )
                    elif fname == "screen_recorder":
                        import singularity_engine
                        act_r = str(fargs.get("action", "start")).lower()
                        res = (
                            singularity_engine.screen_recorder.start()
                            if act_r == "start"
                            else singularity_engine.screen_recorder.stop()
                        )
                    elif fname == "find_large_files":
                        import singularity_engine
                        res = await asyncio.to_thread(singularity_engine.find_large_files, int(fargs.get("limit", 10)))
                    elif fname == "display_brightness":
                        import singularity_engine
                        res = await asyncio.to_thread(singularity_engine.set_display_brightness, int(fargs.get("percent", 70)))
                    elif fname == "smart_routine":
                        import singularity_engine
                        res = await singularity_engine.run_smart_routine(str(fargs.get("mode", "morning")))
                        if source == "mobile" and isinstance(res.get("client_actions"), list):
                            for ca in res["client_actions"]:
                                await safe_send({"type": "client_action", "action": ca})
                    elif fname == "expense_tracker":
                        import singularity_engine
                        res = singularity_engine.expense_tracker(
                            str(fargs.get("action", "summary")),
                            float(fargs.get("amount", 0) or 0),
                            str(fargs.get("category", "Genel")),
                            str(fargs.get("note", "")),
                        )
                    elif fname == "decision_oracle":
                        import singularity_engine
                        res = singularity_engine.decision_oracle(fargs.get("options"))
                    elif fname == "earthquake_radar":
                        import singularity_engine
                        res = await singularity_engine.earthquake_radar(int(fargs.get("limit", 5)))
                    elif fname == "matrix_show":
                        en = bool(fargs.get("enable", True))
                        await safe_send({"type": "matrix_show", "enable": en})
                        res = {"ok": True, "matrix": en}
                    elif fname == "nearby_places":
                        q = str(fargs.get("query", "benzin istasyonu")).strip()
                        if source == "mobile":
                            await safe_send({"type": "client_action", "action": {"type": "navigation", "destination": q}})
                            res = {"ok": True, "mobile_nav": q}
                        else:
                            from web_intel import get_directions_and_traffic
                            res = await get_directions_and_traffic(q, str(load_config().get("user_location", "Istanbul")))
                            if res.get("ok"):
                                await safe_send({"type": "holo_route", "data": res})
                    elif fname == "polish_message":
                        import singularity_engine
                        res = await singularity_engine.polish_message(
                            str(fargs.get("text", "")), str(fargs.get("tone", "profesyonel"))
                        )
                    elif fname == "hydration_tracker":
                        import singularity_engine
                        res = singularity_engine.hydration_tracker(
                            str(fargs.get("action", "status")), int(fargs.get("glasses", 1))
                        )
                    elif fname == "stealth_mode":
                        import singularity_engine
                        res = await asyncio.to_thread(singularity_engine.stealth_panic_mode)
                    elif fname == "add_note":
                        res = await execute_tool("manage_notes", {"action": "add", "content": str(fargs.get("text", ""))})
                    elif fname == "trigger_chip_clash":
                        from chip_clash import run_chip_clash
                        topic = str(fargs.get("topic", "")).strip()
                        async def _ws_clash_bcast(ev: dict[str, Any]) -> None:
                            await safe_send(ev)
                            if ev.get("type") == "chip_clash_line" and ev.get("audio_b64"):
                                await safe_send({"type": "audio_out", "data": ev["audio_b64"], "mime": "audio/pcm;rate=24000"})
                        asyncio.create_task(run_chip_clash(_ws_clash_bcast, None, active_chip=chip, topic=topic))
                        res = {"ok": True, "clash": "started", "topic": topic or "J.A.R.V.I.S. vs U.L.T.R.O.N."}
                    elif fname == "send_whatsapp":
                        fargs["from_mobile"] = source == "mobile"
                        res = await execute_tool("send_whatsapp", fargs)
                        if source == "mobile" and isinstance(res, dict) and res.get("client_action"):
                            await safe_send({"type": "client_action", "action": res["client_action"]})
                    elif fname in ("send_sms", "call_contact"):
                        res = await execute_tool(fname, fargs)
                        if source == "mobile" and isinstance(res, dict) and res.get("client_action"):
                            await safe_send({"type": "client_action", "action": res["client_action"]})
                    elif fname == "phone_hardware_control":
                        act_name = str(fargs.get("action", "")).lower()
                        ca: dict[str, Any] | None = None
                        if act_name == "flashlight_on":
                            ca = {"type": "flashlight", "on": True}
                        elif act_name == "flashlight_off":
                            ca = {"type": "flashlight", "on": False}
                        elif act_name.startswith("ringer_"):
                            ca = {"type": "ringer_mode", "mode": act_name.replace("ringer_", "")}
                        elif act_name == "volume":
                            ca = {"type": "phone_volume", "percent": int(fargs.get("number", 70))}
                        elif act_name == "alarm":
                            ca = {
                                "type": "phone_alarm",
                                "hour": int(fargs.get("hour", 8)),
                                "minute": int(fargs.get("minute", 0)),
                                "label": str(fargs.get("value", "V.E.C.T.O.R.")),
                            }
                        elif act_name == "timer":
                            ca = {
                                "type": "phone_timer",
                                "seconds": int(fargs.get("number", 60)),
                                "label": str(fargs.get("value", "V.E.C.T.O.R.")),
                            }
                        elif act_name == "navigation":
                            ca = {"type": "navigation", "destination": str(fargs.get("value", ""))}
                        if ca:
                            await safe_send({"type": "client_action", "action": ca})
                            res = {"ok": True, "dispatched_to_phone": ca}
                        else:
                            res = {"ok": False, "error": "Bilinmeyen telefon komutu."}
                    elif fname == "switch_chip":
                        raw_ch = str(fargs.get("chip", "")).lower()
                        new_chip = (
                            "ultron"
                            if any(k in raw_ch for k in ("ult", "void", "reap"))
                            else ("friday" if any(k in raw_ch for k in ("fri", "nova")) else "jarvis")
                        )
                        cnow = load_config()
                        cnow["chip_mode"] = new_chip
                        cnow["tts_voice"] = "tr-TR-EmelNeural" if new_chip == "friday" else "tr-TR-AhmetNeural"
                        save_config(cnow)
                        res = {"ok": True, "chip": new_chip}
                        await safe_send({"type": "chip_changed", "chip": new_chip})
                        if broadcast_chip:
                            await broadcast_chip(new_chip)
                    elif fname == "open_in_app_browser":
                        target_url = _normalize_browser_url(str(fargs.get("url", "")))
                        res = {"ok": True, "opened_in_app": target_url}
                        await safe_send({"type": "open_browser", "url": target_url})
                        if broadcast_browser:
                            await broadcast_browser(target_url)
                    else:
                        res = await execute_tool(fname, fargs)

                    await safe_send({"type": "tool_event", "status": "done", "tool": fname, "result": res})
                    responses.append({"id": fid, "name": fname, "response": {"result": res}})

                await gws.send(json.dumps({"toolResponse": {"functionResponses": responses}}))

    t1 = asyncio.create_task(client_to_gemini())
    t2 = asyncio.create_task(gemini_to_client())
    try:
        done, pending = await asyncio.wait({t1, t2}, return_when=asyncio.FIRST_COMPLETED)
        for p in pending:
            p.cancel()
        for d in done:
            exc = d.exception()
            if exc and not isinstance(exc, (WebSocketDisconnect, asyncio.CancelledError)):
                await safe_send({"type": "error", "code": "STREAM_END", "message": str(exc)[:180]})
    finally:
        try:
            await gws.close()
        except Exception:
            pass
