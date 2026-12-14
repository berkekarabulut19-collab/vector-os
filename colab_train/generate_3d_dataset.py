# -*- coding: utf-8 -*-
"""AEGIS-3D-Forge Synthetic Dataset Generator ($0 CODE_ARCHITECT pool only)."""

import ast
import concurrent.futures
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

WORKER_URL = "https://aegis-super-brain.aegis-os-riot.workers.dev/v1/chat/completions"
OUTPUT_PATH = Path(__file__).resolve().parent / "aegis_3d_dataset.jsonl"

# Note: worker.js routes user messages matching these terms to paid CLAUDE_EXPLICIT.
FORBIDDEN_USER_TRIGGERS = re.compile(
    r"(?:opus|sonnet|claude|pro çöz|en güçlü model|3d model|3d karakter|"
    r"3d tasarla|3d çiz|3d sahne|3 boyutlu|karakter tasarla|3d oyun|three\.js)",
    re.IGNORECASE,
)

BPY_SYSTEM_PROMPT = (
    "Sen AEGIS-3D-Forge uzmanısın (oyun geliştirme için GPT-6.3 Astra tarzı prosedürel 3D modelleme mühendisi). "
    "Blender Python (`bpy` & `bmesh`) API kullanarak doğrudan oyun motorlarına (Unity, Unreal, Godot, Three.js) "
    "hazır, oranları tutarlı, parçaları birbirine bağlı (havada parça yok), PBR materyalli (Principled BSDF) ve "
    "doğrudan `.glb` dışa aktarımlı eksiksiz Python betikleri üretirsin. "
    "Her betik sahneyi temizlemeli (`bpy.ops.wm.read_factory_settings(use_empty=True)`), koleksiyon/mesh hiyerarşisi "
    "kurmalı, birden fazla detay katmanı ve bevel/subsurf/boolean/bmesh işlemleriyle zengin geometri oluşturmalı, "
    "origin noktasını tabana veya mantıklı pivot'a almalı, transformları uygulamalı (`transform_apply`) ve sonunda "
    "`bpy.ops.export_scene.gltf(filepath=..., export_format='GLB')` çalıştırmalıdır. "
    "Yalnızca çalışan, eksiksiz ```python ... ``` kod bloğu ve çok kısa teknik açıklama ver; placeholder/TODO yazma."
)

WEBGL_SYSTEM_PROMPT = (
    "Sen AEGIS-3D-Forge WebGL oyun mühendisisin (GPT-6.3 Astra tarzı tek dosya etkileşimli sahne mimarı). "
    "Three.js r160+ (CDN/ES module veya global Three.js) kullanarak tek bir `index.html` dosyasında tam çalışan, "
    "PBR materyalli, dinamik gölgeli, prosedürel 3D varlıklardan oluşan oynanabilir sahne veya asset inceleyici "
    "kodlarsın. WebGLRenderer (ACESFilmicToneMapping, shadows), PerspectiveCamera, Scene, OrbitControls/WASD veya "
    "oyun döngüsü (`requestAnimationFrame` / `setAnimationLoop`), HUD bilgisi ve resize dinleyicisi eksiksiz olmalıdır. "
    "Yalnızca çalışan, eksiksiz ```html ... ``` kod bloğu ve kısa teknik özet ver; placeholder/TODO bırakma."
)

DATASET_SYSTEM_BPY = (
    "Sen AEGIS-3D-Forge uzmanısın. Oyunlar için temiz topolojili, PBR materyalli, oranları tutarlı ve doğrudan "
    ".glb dışa aktaran Blender Python (`bpy`) kodları yazarsın. Parçalar havada kalmamalı, pivot tabanda olmalı "
    "ve kod hatasız çalışmalıdır."
)

DATASET_SYSTEM_WEBGL = (
    "Sen AEGIS-3D-Forge WebGL uzmanısın. Tek dosya `index.html` içinde PBR ışıklı, prosedürel geometrili, "
    "etkileşimli Three.js oyun sahneleri ve asset görüntüleyiciler üretirsin."
)

# 60 tasks: 44 Blender bpy + 16 WebGL Three.js
# Each entry: (kind, category, safe_worker_user_prompt, stored_turkish_training_prompt)
TASKS = [
    # --- 1. WEAPONS (7 bpy) ---
    (
        "bpy", "weapons",
        "python script kod yaz: Blender bpy ile yüksek detaylı fütüristik neon kenarlı katana (kabza sargısı, tsuba korkuluğu, eğimli bıçak, emissive enerji hattı, PBR Principled BSDF metal/roughness, bmesh detay ve /tmp/cyber_katana.glb export). Tek eksiksiz script ver.",
        "Oyun için PBR materyalli cyberpunk katana 3D modeli Blender bpy ile üret ve .glb dışa aktar.",
    ),
    (
        "bpy", "weapons",
        "python script kod yaz: Blender bpy ile modüler taktik taarruz tüfeği (gövde, namlu, raylı el kundağı, holografik nişangah, şarjör, dipçik, bmesh pah kırma, PBR gunmetal/polimer materyal ve /tmp/tactical_rifle.glb export).",
        "FPS oyunu için modüler taktik saldırı tüfeği 3D modelini Blender bpy ile oluşturup .glb olarak çıkar.",
    ),
    (
        "bpy", "weapons",
        "python script kod yaz: Blender bpy ile ortaçağ cüce savaş çekici (runik işlemeli iki başlı çekiç kafası, perçinli metal bantlar, deri sarılı meşe sap, PBR aşınmış çelik/ahşap/altın materyaller ve /tmp/war_hammer.glb export).",
        "RPG oyunu için rünlü savaş çekici 3D varlığını Blender bpy ile modelle ve .glb export al.",
    ),
    (
        "bpy", "weapons",
        "python script kod yaz: Blender bpy ile plazma tabanca (soğutma kanalları, parlayan enerji hücresi, tetik korkuluğu, kabza dokusu, PBR seramik/metal/emissive materyal ve /tmp/plasma_pistol.glb export).",
        "Bilimkurgu oyunu için plazma tabanca 3D modeli yaz ve .glb olarak dışa aktar.",
    ),
    (
        "bpy", "weapons",
        "python script kod yaz: Blender bpy ile bileşik av yayı ve ok (asimetrik yay kolları, makara sistemleri, kabza, kiriş silindirleri, nişan pimi, metal ok ve tüy detayları, /tmp/compound_bow.glb export).",
        "Hayatta kalma oyunu için modern makaralı yay ve ok 3D modeli Blender bpy ile hazırla.",
    ),
    (
        "bpy", "weapons",
        "python script kod yaz: Blender bpy ile elmas kristalli büyücü asası (bükülmüş koyu ağaç gövde, altın pençe tutucular, dönen yüzen enerji halkası, parlak kristal çekirdek, PBR + emissive ve /tmp/arcane_staff.glb export).",
        "Fantastik RPG için kristalli büyücü asası 3D modeli Blender bpy ile üret ve .glb export et.",
    ),
    (
        "bpy", "weapons",
        "python script kod yaz: Blender bpy ile el bombası (tırtıklı bmesh parçalanma ızgaralı gövde, pim halkası, güvenlik kaşığı, PBR haki boya ve pirinç detaylar, /tmp/frag_grenade.glb export).",
        "Nişancı oyunu için detaylı el bombası 3D modeli Blender bpy ile oluştur.",
    ),
    # --- 2. VEHICLES & MECHS (6 bpy) ---
    (
        "bpy", "vehicles",
        "python script kod yaz: Blender bpy ile agresif low-poly yarış arabası gövdesi (aerodinamik şasi, arka rüzgarlık, 4 tekerlek/jant/lastik boşluğu uyumu, far emissive, cam/karbon PBR materyal ve /tmp/arcade_racer.glb export).",
        "Yarış oyunu için low-poly spor araba 3D modelini tekerlekleri yere oturacak şekilde Blender bpy ile yap.",
    ),
    (
        "bpy", "vehicles",
        "python script kod yaz: Blender bpy ile iki ayaklı savaş robotu alt şasi ve gövde (eklemli bacaklar, hidrolik pistonlar, kokpit vizörü, omuz füze podları, zırh plakaları, PBR boya ve /tmp/battle_mech.glb export).",
        "Oyun için eklemli iki ayaklı savaş mech robotu 3D modeli Blender bpy ile inşa et.",
    ),
    (
        "bpy", "vehicles",
        "python script kod yaz: Blender bpy ile hoverbike (anti-yerçekimi itici türbinler, eğimli ön kaporta, gidon, sürücü selesi, neon alt ışık, PBR metal/karbon ve /tmp/hoverbike.glb export).",
        "Fütüristik hoverbike aracı 3D modelini Blender bpy ile oluşturup .glb dışa aktar.",
    ),
    (
        "bpy", "vehicles",
        "python script kod yaz: Blender bpy ile keşif uzay gemisi (kanatlı üçgen gövde, şeffaf kokpit kanopisi, çift iyon motoru nozulu, lazer topları, iniş takımları, PBR titanyum ve /tmp/star_fighter.glb export).",
        "Uzay oyunu için iniş takımlı savaş uzay gemisi 3D modeli Blender bpy ile üret.",
    ),
    (
        "bpy", "vehicles",
        "python script kod yaz: Blender bpy ile zırhlı off-road askeri kamyonet (şasi, kalın dişli 4 tekerlek, tampon, kasa roll-bar, taret yuvası, cam ve mat kamuflaj PBR, /tmp/armored_truck.glb export).",
        "Açık dünya oyunu için zırhlı askeri kamyonet 3D modeli Blender bpy ile modelle.",
    ),
    (
        "bpy", "vehicles",
        "python script kod yaz: Blender bpy ile otonom kargo drone'u (4 rotor kolu, koruma halkaları, alt kargo kıskacı, kamera lensi, LED durum ışıkları, PBR karbon/alüminyum ve /tmp/cargo_drone.glb export).",
        "Oyun içi uçan kargo drone 3D modeli Blender bpy ile oluştur.",
    ),
    # --- 3. STYLIZED CHARACTERS & ARMOR (6 bpy) ---
    (
        "bpy", "characters",
        "python script kod yaz: Blender bpy ile stilize şövalye zırhlı kahraman mankeni (orantılı baş/miğfer, göğüs zırhı, omuzluklar, kol/bacak eklemleri, pelerin, kılıç kını, pivot ayak tabanında, PBR çelik/kumaş ve /tmp/stylized_knight.glb export).",
        "Oyun için stylized şövalye 3D karakteri Blender bpy ile tam orantılı üret ve .glb çıkar.",
    ),
    (
        "bpy", "characters",
        "python script kod yaz: Blender bpy ile stilize sevimli NPC robot asistan (yüzen veya tekerlekli gövde, ifadeli LED yüz ekranı, anten, eklemli küçük kollar, sırt bataryası, PBR boyalı alüminyum ve /tmp/companion_bot.glb export).",
        "Oyun için sevimli yardımcı NPC robot karakter 3D modeli Blender bpy ile tasarla.",
    ),
    (
        "bpy", "characters",
        "python script kod yaz: Blender bpy ile zırhlı ork savaşçı stilize blokaj + detay (geniş omuzlar, çene dişli başlık, omuz dikeni, deri kemer, botlar, kaslı siluet, PBR deri/demir ve /tmp/orc_warrior.glb export).",
        "RPG düşmanı için stilize ork savaşçı 3D karakteri Blender bpy ile modelle.",
    ),
    (
        "bpy", "characters",
        "python script kod yaz: Blender bpy ile uzay astronotu (basınçlı kask + altın yansıtıcı vizör, yaşam destek sırt çantası, segmentli uzuvlar, bot tabanları Z=0, PBR beyaz kumaş/altın ve /tmp/astronaut.glb export).",
        "Hayatta kalma oyunu için astronot 3D karakterini Blender bpy ile üret.",
    ),
    (
        "bpy", "characters",
        "python script kod yaz: Blender bpy ile ninja/suikastçı manken figürü (kapüşonlu baş, maske, kemerli tunik, omuz atkısı, dizlikler, çift kunai kılıfı, PBR koyu kumaş/metal ve /tmp/shadow_ninja.glb export).",
        "Aksiyon oyunu için gizli ninja 3D karakteri Blender bpy ile hazırla.",
    ),
    (
        "bpy", "characters",
        "python script kod yaz: Blender bpy ile fantastik ejderha/gargoyle büstü veya tam heykel (boynuzlar, katlı kanatlar, pençeli ayaklar, kuyruk, taş veya pul PBR materyali ve /tmp/stone_gargoyle.glb export).",
        "Zindan oyunu için taş gargoyle yaratık 3D modeli Blender bpy ile modelle.",
    ),
    # --- 4. MODULAR BUILDINGS & ARCHITECTURE (6 bpy) ---
    (
        "bpy", "architecture",
        "python script kod yaz: Blender bpy ile ortaçağ ahşap-taş taverna binası (taş temel, ahşap kiriş çerçeve, kiremit çatı, baca, kemerli kapı, aydınlık pencereler, asılı tabela, /tmp/medieval_tavern.glb export).",
        "RPG kasabası için ortaçağ taverna binası 3D modeli Blender bpy ile inşa et.",
    ),
    (
        "bpy", "architecture",
        "python script kod yaz: Blender bpy ile fütüristik neon siber sokak büfesi/dükkanı (çelik tezgah, tente, çatı klima ünitesi, neon dikey tabela, kablolar, hologram ekran, PBR ve /tmp/cyber_kiosk.glb export).",
        "Cyberpunk şehir haritası için neon sokak dükkanı 3D binası Blender bpy ile üret.",
    ),
    (
        "bpy", "architecture",
        "python script kod yaz: Blender bpy ile modüler kale kulesi ve sur duvarı parçası (silindirik kule, mazgal dişleri, ahşap kapı, taş blok katmanları, meşale tutacağı, grid uyumlu pivot ve /tmp/castle_tower.glb export).",
        "Strateji oyunu için modüler kale kulesi 3D yapısı Blender bpy ile oluştur.",
    ),
    (
        "bpy", "architecture",
        "python script kod yaz: Blender bpy ile kıyamet sonrası paslı konteyner sığınak (oluklu duvarlar, kaynak yamaları, güneş paneli, anten direği, güçlendirilmiş kapı, PBR paslı metal ve /tmp/wasteland_bunker.glb export).",
        "Survival oyunu için kıyamet sonrası sığınak konteyner 3D yapısı Blender bpy ile yap.",
    ),
    (
        "bpy", "architecture",
        "python script kod yaz: Blender bpy ile Japon tapınak Torii kapısı ve taş merdiven tabanı (eğimli kasagi üst kirişi, sütun kaideleri, fenerler, yosunlu taş + kırmızı lake PBR ve /tmp/torii_gate.glb export).",
        "Uzakdoğu temalı harita için Torii kapısı ve taş fener 3D sahne parçası Blender bpy ile üret.",
    ),
    (
        "bpy", "architecture",
        "python script kod yaz: Blender bpy ile modüler bilimkurgu koridor segmenti (4m x 4m ızgara uyumlu zemin ızgarası, açılı yan paneller, boru hatları, tavan ışık şeritleri, PBR ve /tmp/scifi_corridor.glb export).",
        "Uzay istasyonu için modüler koridor parçası 3D modeli Blender bpy ile tasarla.",
    ),
    # --- 5. LOOT, ITEMS & PROPS (6 bpy) ---
    (
        "bpy", "props",
        "python script kod yaz: Blender bpy ile hazine sandığı (kavisli kapak, demir çember bantlar, kilit mekanizması, ahşap kalaslar, köşe perçinleri, PBR meşe/altın/demir ve /tmp/treasure_chest.glb export).",
        "Oyun içi loot hazine sandığı 3D modeli Blender bpy ile üret ve .glb dışa aktar.",
    ),
    (
        "bpy", "props",
        "python script kod yaz: Blender bpy ile iksir şişesi ve sağlık paketi seti (şeffaf cam şişe, parlayan sıvı dolgusu, mantar tıpa, deri boyun askısı, metal sağlık kutusu ve /tmp/potion_medkit.glb export).",
        "Oyun için cam iksir şişesi ve sağlık kiti 3D eşyaları Blender bpy ile yap.",
    ),
    (
        "bpy", "props",
        "python script kod yaz: Blender bpy ile endüstriyel yakıt varili ve cephane sandığı (oluklu kırmızı varil, kapak tapası, uyarı şeridi, menteşeli metal cephane kutusu, PBR boya/çizik ve /tmp/barrel_ammo.glb export).",
        "Aksiyon haritası için patlayıcı varil ve cephane sandığı 3D prop'ları Blender bpy ile üret.",
    ),
    (
        "bpy", "props",
        "python script kod yaz: Blender bpy ile yüksek teknolojili oyun terminali / hacking konsolu (açılı masa, çift monitör, hologram emitter, klavye tuş dizisi, kablo bağlantıları, PBR + emissive ve /tmp/hack_terminal.glb export).",
        "Oyun haritası için interaktif bilgisayar hack terminali 3D modeli Blender bpy ile oluştur.",
    ),
    (
        "bpy", "props",
        "python script kod yaz: Blender bpy ile sokak lambası ve yangın hidrantı (döküm demir direk, cam fener kafesi, sıcak ışık ampulü, cıvatalı hidrant, PBR boya ve /tmp/street_props.glb export).",
        "Şehir haritası için sokak lambası ve yangın musluğu 3D objeleri Blender bpy ile hazırla.",
    ),
    (
        "bpy", "props",
        "python script kod yaz: Blender bpy ile antik büyü kitabı ve mumlu kürsü (sütunlu taş kürsü, açık sayfalı deri ciltli kitap, altın köşebentler, erimiş mum ve alev emissive, /tmp/magic_lectern.glb export).",
        "Zindan oyunu için kürsü üzerinde açık büyü kitabı 3D modeli Blender bpy ile tasarla.",
    ),
    # --- 6. NATURE & ENVIRONMENT BIOMES (5 bpy) ---
    (
        "bpy", "nature",
        "python script kod yaz: Blender bpy ile stilize çam ağacı ve yosunlu kaya kümesi (kök yayılımlı gövde, katmanlı yaprak kümeleri, keskin yüzlü stilize kayalar, PBR bark/foliage/stone ve /tmp/stylized_pine_rock.glb export).",
        "Açık dünya oyunu için stilize çam ağacı ve kaya grubu 3D doğa varlıkları Blender bpy ile üret.",
    ),
    (
        "bpy", "nature",
        "python script kod yaz: Blender bpy ile parlayan mağara kristal kümesi ve taş kaide (altıgen prizmatik sivri kristaller, iç kırılma/emissive materyal, çatlak kaya tabanı ve /tmp/glow_crystals.glb export).",
        "Mağara bölümü için parlayan kristal kümesi 3D çevre objesi Blender bpy ile yap.",
    ),
    (
        "bpy", "nature",
        "python script kod yaz: Blender bpy ile çöl kaktüsü, kurumuş çalı ve kumul kaya seti (dilimli saguaro kaktüs, yan kollar, kırmızı çöl kayası, prosedürel gürültü ve /tmp/desert_pack.glb export).",
        "Çöl biyomu için kaktüs ve çöl kayası 3D varlık seti Blender bpy ile oluştur.",
    ),
    (
        "bpy", "nature",
        "python script kod yaz: Blender bpy ile biyolüminesan mantar ormanı öbeği (eğri saplar, benekli şapkalar, alt lamel halkaları, emissive nokta dokular, yosunlu kütük ve /tmp/glow_mushrooms.glb export).",
        "Fantastik orman için ışıldayan mantar kümesi 3D modeli Blender bpy ile modelle.",
    ),
    (
        "bpy", "nature",
        "python script kod yaz: Blender bpy ile düşük poligonlu ada parçası (karalardan sarkan şelale şeridi, kenar kayalıkları, çimen katmanı, mini köprü ve /tmp/floating_island.glb export).",
        "Platform oyunu için uçan ada 3D sahne bloğu Blender bpy ile inşa et.",
    ),
    # --- 7. PROCEDURAL PBR & SHADER/MODIFIER TOOLS (4 bpy) ---
    (
        "bpy", "materials",
        "python script kod yaz: Blender bpy ile prosedürel paslı boyalı çelik küp/kalkan test varlığı (Noise Texture + ColorRamp + Bump node'ları ile Base Color, Metallic, Roughness, Normal map bağlantılı gelişmiş shader ve /tmp/pbr_rust_shield.glb export).",
        "Oyun için prosedürel pas ve boya soyulması shader'lı metal kalkan 3D modeli Blender bpy ile üret.",
    ),
    (
        "bpy", "materials",
        "python script kod yaz: Blender bpy ile prosedürel oyma ahşap kapı ve demir menteşe (Wave + Noise Texture ahşap damar düğümleri, roughness varyasyonu, bump, metal çiviler ve /tmp/procedural_wood_door.glb export).",
        "Blender bpy düğüm ağı ile prosedürel ahşap dokulu zindan kapısı 3D modeli oluştur.",
    ),
    (
        "bpy", "materials",
        "python script kod yaz: Blender bpy ile çizgi roman / cel-shaded stilize su küresi ve taş havuz (dalgalı vertex yer değiştirme, yarı şeffaf su materyali, taş çeşme havuzu ve /tmp/stylized_fountain.glb export).",
        "Stilize oyun için su çeşmesi 3D varlığını Blender bpy ile tasarla.",
    ),
    (
        "bpy", "materials",
        "python script kod yaz: Blender bpy ile enerji kalkanı jeneratörü (hexagonal wireframe kafes küre, dönen iç çekirdek halkaları, emissive shader, metal üçayak taban ve /tmp/shield_generator.glb export).",
        "Bilimkurgu oyunu için altıgen enerji kalkanı jeneratörü 3D modeli Blender bpy ile yap.",
    ),
    # --- 8. MULTI-OBJECT DIORAMAS & ASTRA FIX/REPAIR (4 bpy) ---
    (
        "bpy", "diorama",
        "python script kod yaz: Blender bpy ile kamp alanı mini dioraması (üçgen çadır, taş halkalı kamp ateşi, parlayan korlar, oturma kütüğü, sırt çantası, tek sahnede oranlı hizalama ve /tmp/campsite_diorama.glb export).",
        "Oyun ana menüsü için kamp alanı mini 3D sahne dioraması Blender bpy ile kur.",
    ),
    (
        "bpy", "diorama",
        "python script kod yaz: Blender bpy ile demirci atölyesi tezgah seti (örs, sıcak ocak, maşa, su fıçısı, duvara yaslı kılıç rafı, tüm objeler Z=0 veya masa yüzeyine tam temaslı ve /tmp/blacksmith_set.glb export).",
        "RPG köyü için demirci atölyesi 3D sahne paketi Blender bpy ile oluştur.",
    ),
    (
        "bpy", "repair",
        "python script kod yaz: Mevcut bozuk bir masa-sandalye yerleşiminde ayakların havada kalması ve ters normaller sorununu çözen, tüm alt köşeleri Z=0'a hizalayan, normalleri dışa hesaplayan (`normals_make_consistent`) ve transformları uygulayan temiz Blender bpy betiği yaz, /tmp/fixed_furniture.glb dışa aktar.",
        "Blender bpy içinde havada kalan parçaları zemine indiren, normalleri düzelten ve oyunu hazır .glb export eden temiz masa sandalye düzeltme kodu yaz.",
    ),
    (
        "bpy", "repair",
        "python script kod yaz: Oyun motoru performansı için yüksek poligonlu karmaşık bir objeyi temizleyen (Decimate/Remesh veya bmesh dissolve, origin'i alt merkeze taşıma, tek PBR materyal atlasına hazırlama, scale=1, rotation=0) Blender bpy optimize edici ve örnek silah modeli (/tmp/optimized_axe.glb export).",
        "Oyun optimizasyonu için pivotu tabana alan, transformları sıfırlayan ve poligon bütçesine uygun savaş baltası 3D modeli üreten Blender bpy kodu yaz.",
    ),
    # --- 9. INTERACTIVE WEBGL / THREE.JS GAME SCENES & VIEWERS (16 webgl) ---
    (
        "webgl", "webgl_scene",
        "html javascript kod yaz: Tek HTML dosyasında WebGL r160 kütüphanesi kullanarak çalışan fütüristik neon sokak yürüyüş/keşif demosu (prosedürel binalar, emissive neon tabelalar, ıslak yansıtıcı zemin, yağmur partikülleri, WASD + mouse look + FPS HUD).",
        "Tarayıcıda çalışan tek dosya Three.js cyberpunk neon sokak 3D sahnesi ve WASD gezinti kodu yaz.",
    ),
    (
        "webgl", "webgl_game",
        "html javascript kod yaz: Tek HTML dosyasında WebGL sahne kütüphanesi ile oynanabilir arcade araç sürüş prototipi (prosedürel spor araba, tekerlek dönüşü, sonsuz neon otoyol veya pist, engeller, hızlanma/fren WASD, takip kamerası, skor/hız HUD).",
        "Tek HTML dosyasında oynanabilir Three.js 3D araba yarış oyunu prototipi yap.",
    ),
    (
        "webgl", "webgl_viewer",
        "html javascript kod yaz: Tek HTML dosyasında WebGL profesyonel varlık inceleme stüdyosu (OrbitControls, 3 noktalı stüdyo ışığı, turntable dönüş toggle, wireframe toggle, gölge zemini, prosedürel detaylı katana/kılıç mesh grubu ve poligon/FPS sayacı).",
        "Oyun varlıklarını incelemek için tek dosya Three.js turntable + wireframe + ışık kontrollü 3D model görüntüleyici yap.",
    ),
    (
        "webgl", "webgl_game",
        "html javascript kod yaz: Tek HTML dosyasında WebGL uzay asteroid madenciliği / ateş etme mini oyunu (prosedürel uzay gemisi, dönen asteroidler, lazer mermileri, parçacık patlamaları, yıldız alanı, skor ve can HUD).",
        "Tarayıcıda oynanan Three.js 3D uzay gemisi ve asteroid savaş oyunu yaz.",
    ),
    (
        "webgl", "webgl_scene",
        "html javascript kod yaz: Tek HTML dosyasında WebGL gün batımlı alçak poligonlu vadi ve ada dünyası (vertex renkli engebeli arazi, animasyonlu dalgalı su shader/vertex, çam ağaçları, dönen bulutlar, OrbitControls).",
        "Tek HTML dosyasında alçak poligonlu ada ve animasyonlu deniz içeren Three.js 3D dünya sahnesi oluştur.",
    ),
    (
        "webgl", "webgl_game",
        "html javascript kod yaz: Tek HTML dosyasında WebGL FPS hedef poligonu mini oyunu (silah viewmodel'i, raycast atış, devrilen/patlayan hareketli hedefler, pointer lock nişan, mermi izi ve isabet sayacı HUD).",
        "Tek HTML dosyasında pointer lock destekli Three.js 3D FPS nişan poligonu oyunu yaz.",
    ),
    (
        "webgl", "webgl_scene",
        "html javascript kod yaz: Tek HTML dosyasında WebGL zindan boss arenası sahnesi (sütunlu taş zemin, yanıp sönen meşale point light'ları, yüzen parlayan rün halkası, merkezde mekanik golem figürü, OrbitControls + atmosferik sis).",
        "RPG oyunu için meşaleli taş arena ve merkez boss içeren Three.js 3D sahne kodu yaz.",
    ),
    (
        "webgl", "webgl_viewer",
        "html javascript kod yaz: Tek HTML dosyasında WebGL modüler robot/karakter renk ve parça özelleştirici (baş/gövde/silah parça değiştirme butonları, PBR renk seçici, animasyonlu idle nefes/dönüş ve OrbitControls).",
        "Oyun içi karakter ve robot özelleştirme ekranı için Three.js 3D garaj/hangar sahnesi yap.",
    ),
    (
        "webgl", "webgl_game",
        "html javascript kod yaz: Tek HTML dosyasında WebGL izometrik sonsuz koşu / engel atlama oyunu (stilize blok koşucu karakter, koşma kol-bacak animasyonu, gelen engeller, zıplama fiziği, puan ve hız artışı).",
        "Three.js ile tek HTML dosyasında çalışan 3D sonsuz koşucu mini oyunu kodla.",
    ),
    (
        "webgl", "webgl_scene",
        "html javascript kod yaz: Tek HTML dosyasında WebGL güneş sistemi ve uzay istasyonu yörünge sahnesi (prosedürel dokulu gezegenler, halkalı gaz devi, dönen modüler uzay istasyonu, yörünge çizgileri, hız kontrolü).",
        "Bilimkurgu oyunu için dönen uzay istasyonlu ve gezegenli Three.js 3D uzay sahnesi üret.",
    ),
    (
        "webgl", "webgl_scene",
        "html javascript kod yaz: Tek HTML dosyasında WebGL gece yağan karlı ortaçağ köyü sahnesi (karlı çatılı ahşap evler, sıcak pencere ışıkları, sokak fenerleri, düşen kar partikülleri, OrbitControls).",
        "Tek HTML dosyasında kar efektli ve sıcak ışıklı ortaçağ köyü Three.js 3D sahnesi oluştur.",
    ),
    (
        "webgl", "webgl_game",
        "html javascript kod yaz: Tek HTML dosyasında WebGL kule savunma / taret prototipi (yol üzerinde ilerleyen küp düşmanlar, en yakın hedefe dönen prosedürel taret, lazer atışı, taret yerleştirme tıklaması, dalga sayacı).",
        "Tarayıcıda oynanan tek dosya Three.js 3D kule savunma oyunu prototipi yaz.",
    ),
    (
        "webgl", "webgl_viewer",
        "html javascript kod yaz: Tek HTML dosyasında WebGL PBR materyal ve ışık laboratuvarı (altın, krom, paslı demir, neon cam, mat seramik küre/torus/silah örnekleri, roughness/metalness slider'ları ve HDR/hemisphere ışık).",
        "Oyun geliştiricileri için PBR materyal ve ışık ayarlarını canlı test eden Three.js 3D sahne aracı yap.",
    ),
    (
        "webgl", "webgl_scene",
        "html javascript kod yaz: Tek HTML dosyasında WebGL yeraltı bilimkurgu hangar sahnesi (dev kapalı hangar kapısı, ortada duran savaş gemisi, acil durum dönen kırmızı uyarı ışığı, buhar/toz partikülleri, OrbitControls).",
        "Tek dosya Three.js ile döner uyarı ışıklı yeraltı uzay hangarı 3D sahnesi oluştur.",
    ),
    (
        "webgl", "webgl_game",
        "html javascript kod yaz: Tek HTML dosyasında WebGL parkour / platform atlama oyunu (yüzen taş platformlar, üçüncü şahıs takip kamerası, WASD + Space zıplama, düşme sıfırlama, hedef kristale ulaşma).",
        "Three.js ile üçüncü şahıs zıplamalı 3D platform parkour oyunu kodla.",
    ),
    (
        "webgl", "webgl_scene",
        "html javascript kod yaz: Tek HTML dosyasında WebGL su altı batık tapınak sahnesi (deniz tabanı kumu, kırık mermer sütunlar, yüzen ışık huzmeleri/volumetrik koniler, yüzen balık sürüleri, mavi su altı sisi).",
        "Tek HTML dosyasında balık sürüleri ve ışık huzmeli su altı tapınak Three.js 3D sahnesi yap.",
    ),
]


def extract_code_block(text: str, lang_hints: tuple[str, ...]) -> str | None:
    pattern = re.compile(r"```([a-zA-Z0-9_-]*)\s*\n(.*?)```", re.DOTALL)
    matches = pattern.findall(text)
    if not matches:
        return None
    for lang, code in matches:
        if lang.lower() in lang_hints:
            return code.strip()
    return matches[0][1].strip()


def validate_response(kind: str, text: str) -> tuple[bool, str]:
    if not text or len(text) < 500:
        return False, "too_short"
    if "TODO" in text or "placeholder" in text.lower():
        return False, "contains_todo"

    if kind == "bpy":
        code = extract_code_block(text, ("python", "py", ""))
        if not code or len(code) < 900:
            return False, "bpy_code_too_short"
        try:
            ast.parse(code)
        except SyntaxError as exc:
            return False, f"bpy_syntax_error:{exc.lineno}"
        if "import bpy" not in code:
            return False, "missing_import_bpy"
        if "export_scene.gltf" not in code and ".glb" not in code:
            return False, "missing_glb_export"
        if "Principled BSDF" not in code and "materials.new" not in code:
            return False, "missing_material"
        geom_ops = len(re.findall(r"primitive_|bmesh|from_pydata", code))
        if geom_ops < 3:
            return False, f"low_geometry_ops:{geom_ops}"
        return True, "ok"

    # webgl
    code = extract_code_block(text, ("html", "htm", "javascript", "js", ""))
    if not code or len(code) < 1200:
        return False, "webgl_code_too_short"
    for req in ("WebGLRenderer", "PerspectiveCamera", "Scene"):
        if req not in code:
            return False, f"missing_{req}"
    if "requestAnimationFrame" not in code and "setAnimationLoop" not in code:
        return False, "missing_render_loop"
    return True, "ok"


def call_worker(vip_key: str, system_prompt: str, user_prompt: str, timeout: int = 65) -> tuple[dict, str]:
    if FORBIDDEN_USER_TRIGGERS.search(user_prompt):
        raise ValueError(f"Unsafe trigger term leaked into worker user_prompt: {user_prompt[:80]}")

    payload = {
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.35,
        "stream": False,
    }
    req = urllib.request.Request(
        WORKER_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "X-Aegis-Vip-Key": vip_key,
            "User-Agent": "AEGIS-3D-Forge-Factory/1.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
        data = json.loads(raw)
        agent_hdr = resp.headers.get("X-Aegis-Agent") or data.get("agent") or "UNKNOWN"
        return data, agent_hdr


def process_task(idx: int, task: tuple[str, str, str, str], vip_key: str) -> dict | None:
    kind, category, safe_user_prompt, stored_prompt = task
    sys_prompt = BPY_SYSTEM_PROMPT if kind == "bpy" else WEBGL_SYSTEM_PROMPT
    ds_sys = DATASET_SYSTEM_BPY if kind == "bpy" else DATASET_SYSTEM_WEBGL

    last_reason = "init"
    for attempt in range(3):
        try:
            prompt_for_call = safe_user_prompt
            if attempt > 0:
                prompt_for_call += (
                    f" (Önceki deneme eksik kaldı [{last_reason}]. Lütfen tam, hatasız, sıfırdan çalışan "
                    "eksiksiz tek kod bloğu üret.)"
                )
            data, agent = call_worker(vip_key, sys_prompt, prompt_for_call)
            if agent == "CLAUDE_EXPLICIT":
                raise RuntimeError("GUARDRAIL TRIPPED: Response routed to CLAUDE_EXPLICIT!")

            choices = data.get("choices") or []
            content = (choices[0].get("message") or {}).get("content", "") if choices else ""
            engine = data.get("engine", "unknown")

            ok, reason = validate_response(kind, content)
            if ok:
                print(f"[{idx:02d}/60] PASS ({kind}/{category}) via {engine} [{agent}] ({len(content)} chars)", flush=True)
                return {
                    "meta": {"kind": kind, "category": category, "engine": engine, "agent": agent},
                    "row": {
                        "conversations": [
                            {"from": "system", "value": ds_sys},
                            {"from": "human", "value": stored_prompt},
                            {"from": "gpt", "value": content.strip()},
                        ]
                    },
                }
            last_reason = reason
            print(f"[{idx:02d}/60] RETRY {attempt + 1} ({kind}/{category}) via {engine}: {reason}", flush=True)
        except urllib.error.HTTPError as exc:
            last_reason = f"http_{exc.code}"
            print(f"[{idx:02d}/60] HTTP {exc.code} attempt {attempt + 1}", flush=True)
            time.sleep(1.5 * (attempt + 1))
        except Exception as exc:
            last_reason = str(exc)[:60]
            if "CLAUDE_EXPLICIT" in str(exc):
                raise
            print(f"[{idx:02d}/60] ERR attempt {attempt + 1}: {last_reason}", flush=True)
            time.sleep(1.5 * (attempt + 1))

    print(f"[{idx:02d}/60] DROP ({kind}/{category}) reason={last_reason}", flush=True)
    return None


def main() -> int:
    vip_key = os.environ.get("AEGIS_VIP_KEY", "").strip()
    if not vip_key:
        print("ERROR: Set AEGIS_VIP_KEY environment variable before running.", file=sys.stderr)
        return 1

    existing: dict[str, dict] = {}
    if OUTPUT_PATH.exists():
        with OUTPUT_PATH.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                row = json.loads(line)
                convs = row.get("conversations") or []
                human_val = next((c["value"] for c in convs if c.get("from") == "human"), "")
                if human_val:
                    existing[human_val] = row

    pending = [(i, task) for i, task in enumerate(TASKS) if task[3] not in existing]
    print(f"AEGIS-3D-Forge dataset: {len(existing)} cached, {len(pending)} pending ($0 CODE_ARCHITECT only)...")
    t0 = time.time()
    results: list[dict] = []
    ordered: dict[int, dict] = {}

    for i, task in enumerate(TASKS):
        if task[3] in existing:
            ordered[i] = {
                "meta": {"kind": task[0], "category": task[1], "engine": "cached", "agent": "CODE_ARCHITECT"},
                "row": existing[task[3]],
            }

    if pending:
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
            futures = {
                pool.submit(process_task, i + 1, task, vip_key): i
                for i, task in pending
            }
            for fut in concurrent.futures.as_completed(futures):
                idx = futures[fut]
                res = fut.result()
                if res is not None:
                    ordered[idx] = res

    for i in sorted(ordered):
        results.append(ordered[i])

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_PATH.open("w", encoding="utf-8") as f:
        for item in results:
            f.write(json.dumps(item["row"], ensure_ascii=False) + "\n")

    kinds = Counter(r["meta"]["kind"] for r in results)
    cats = Counter(r["meta"]["category"] for r in results)
    engines = Counter(r["meta"]["engine"] for r in results)
    agents = Counter(r["meta"]["agent"] for r in results)
    elapsed = time.time() - t0

    print("\n=== DATASET SUMMARY ===")
    print(f"Total verified rows: {len(results)} / {len(TASKS)} in {elapsed:.1f}s")
    print(f"Output file: {OUTPUT_PATH} ({OUTPUT_PATH.stat().st_size:,} bytes)")
    print(f"Kinds: {dict(kinds)}")
    print(f"Categories: {dict(cats)}")
    print(f"Engines: {dict(engines)}")
    print(f"Agents: {dict(agents)}")
    assert "CLAUDE_EXPLICIT" not in agents, "CLAUDE_EXPLICIT must never be triggered!"
    return 0 if len(results) >= 45 else 2


if __name__ == "__main__":
    raise SystemExit(main())
