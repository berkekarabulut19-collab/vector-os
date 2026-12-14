# A.E.G.I.S. 3D Studio — İç Detay & Mekanik Animasyon Altın Paketi

## İçerik
1. **[coastline_cockpit_demo.html](file:///C:/Users/Berke/.gemini/antigravity/scratch/jarvis-os/aegis_3d_studio/coastline_cockpit_demo.html)** — Tarayıcıda tek tıkla açılan tek dosya Three.js oynanabilir demo & garaj konfigüratörü:
   - **14 parçalı eklemli süper-araba:** Açılabilir kelebek kapılar (`[O]`), aktif arka kanat + fren yapınca hava freni açısı + kızaran karbon-seramik fren diskleri, sabit kaliper + dönen jant/diskler, ön tekerle senkron dönen kokpit direksiyonu, canlı dijital RPM/hız ekranı, egzoz patlama alevi ve viraj/fren süspansiyon eğilmesi.
   - **3 Kamera (`[C]`):** Takip Kamerası, **Sürücü Kokpit İçi Kamera** ve Garaj Orbit.
   - **Web Audio V10 Motor Sentezleyici:** Garajda `HOLD TO REV` ve yarışta devire göre vites/motor sesi.
   - **Blue Hour Pist & 5 AI Rakip:** Islak asfalt yansıması, körfez, asma köprü, dönme dolap, minimap ve yarış HUD'ı.
2. **[supercar_cockpit_rig.py](file:///C:/Users/Berke/.gemini/antigravity/scratch/jarvis-os/aegis_3d_studio/supercar_cockpit_rig.py)** — Blender 4.x headless komutuyla doğrudan rigli + animasyonlu `.glb` üreten altın referans script:
   ```bash
   blender --background --python supercar_cockpit_rig.py
   ```
   Çıktı: `/tmp/aegis_hypercar_cockpit.glb` (`Body`, `SteeringWheel`, `Door_L/R`, `ActiveWing`, `Susp_*`, `Steer_*`, `Wheel_*` kemikleri + keyframe animasyonları).
3. **Eğitim Uzman Paketi ([aegis_master_interior_pack.jsonl](file:///C:/Users/Berke/.gemini/antigravity/scratch/jarvis-os/colab_train/aegis_master_interior_pack.jsonl)):** `AEGIS_Qwen3_14B_Titan3D.ipynb` Hücre 2 ve Hücre 8'e doğrudan entegre.
