# J.A.R.V.I.S. OS — Dış Ağdan (4G/5G) PC Açma Rehberi

PC tamamen kapalıyken dış ağdan (farklı Wi-Fi veya mobil veri) açabilmek için 3 yöntem desteklenir. İhtiyacına göre birini seç:

---

## Yöntem 1: Akıllı Priz + BIOS (0 Kodlama, En Hızlı)
1. PC'yi bir Wi-Fi akıllı prize (Tapo P100 / Tuya vb.) tak.
2. Anakart BIOS'una gir -> **Power Management / APM Configuration**:
   - `Restore on AC Power Loss` -> **Power On**
3. Dışarıdayken akıllı priz uygulamasından prizi Kapat -> 5 sn bekle -> Aç.
4. PC otomatik açılır, Windows açılınca `scripts/enable_autostart.ps1` sayesinde **J.A.R.V.I.S. + Cloudflare Tüneli** otomatik başlar ve telefondan bağlanırsın.

---

## Yöntem 2: ESP32 + PC817 Optokuplör / Röle (En Temiz Donanım)
`remote_wake/esp32_pwr_switch/esp32_pwr_switch.ino` dosyasını ESP32'ye yükle:
- **Bağlantı:** ESP32 `GPIO 26` -> 220Ω direnç -> PC817 Pin 1 (Anot), PC817 Pin 2 -> ESP32 `GND`. PC817 Pin 4 & Pin 3 -> Anakart `PWR_SW` (+ / -) pinlerine paralel Y-kablo.
- **Kullanım:** Telegram botuna dışarıdan `/pcac` yaz -> ESP32 fiziksel güç tuşuna 380ms basıp bırakır.

---

## Yöntem 3: Sıfır Maliyet — Eski Android Telefon / Raspberry Pi + Wake-on-LAN
Intel I219-V Ethernet kartın (`F4-B5-20-49-F7-40`) donanımsal Wake-on-LAN destekliyor:
1. PC'de yönetici olarak `scripts\enable_wol_windows.ps1` çalıştır.
2. BIOS'ta:
   - **ErP / EuP Ready** -> `Disabled`
   - **Wake on PCI-E / PME / LAN** -> `Enabled`
3. Evde şarjda duran eski bir telefona Termux kurup `remote_wake/wol_bridge_bot.py` betiğini başlat.
4. Dışarıdayken Telegram'dan `/pcac` yaz -> PC uyanır ve Jarvis otomatik başlar.
