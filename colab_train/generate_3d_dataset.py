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

DATASET_SYSTEM_BPY_ANIM = (
    "Sen AEGIS-3D-Forge animasyon ve rigging uzmanısın. Oyun motorları için kemik hiyerarşili (Armature), "
    "vertex gruplarıyla bağlı, keyframe animasyon döngülü (Idle/Walk/Run/Attack/Action), PBR materyalli ve "
    "doğrudan `export_animations=True` ile `.glb` dışa aktaran eksiksiz Blender Python (`bpy`) kodları yazarsın."
)

DATASET_SYSTEM_WEBGL_PLAYABLE = (
    "Sen AEGIS-3D-Forge oyun kontrolcü mimarısın. Tek dosya `index.html` içinde eklemli karakter/araç grupları, "
    "gerçek zamanlı prosedürel yürüme/koşma/zıplama/saldırı animasyonları, fizik/çarpışma, takip kamerası, "
    "düşman yapay zekâsı ve akıcı klavye/fare kontrolleri içeren oynanabilir Three.js prototipleri üretirsin."
)

BPY_ANIM_SYSTEM_PROMPT = (
    "Sen AEGIS-3D-Forge rigging ve animasyon mühendisisin (GPT-6.3 Astra tarzı oyun varlığı ve hareket mimarı). "
    "Blender Python (`bpy` & `bmesh`) ile eksiksiz iskeletli (`bpy.data.armatures.new`, ebeveyn-çocuk `edit_bones` "
    "hiyerarşisi), mesh parçaları kemiklere `vertex_groups` + `ARMATURE` modifier (veya temiz bone parent) ile bağlı, "
    "gerçek `pose.bones` üzerinde `keyframe_insert` (rotation_euler / location) ile animasyonlu (`bpy.data.actions`), "
    "PBR materyalli (`Principled BSDF`) ve `bpy.ops.export_scene.gltf(..., export_format='GLB', export_animations=True)` "
    "ile dışa aktaran tek eksiksiz Python betiği yaz. Placeholder/TODO yazma, tüm kemik isimleri birebir eşleşsin."
)

WEBGL_PLAYABLE_SYSTEM_PROMPT = (
    "Sen AEGIS-3D-Forge oynanabilir WebGL oyun mimarısın (GPT-6.3 Astra tarzı tek dosya karakter & oynanış mühendisi). "
    "Three.js r160+ (CDN/ES module) ile tek bir `index.html` dosyasında tam oynanabilir oyun yaz: "
    "hiyerarşik eklemli karakter/varlık (`Group` içinde gövde, kafa, omuz-kol, kalça-bacak eklemleri), "
    "prosedürel durum makinesi animasyonları (`Idle`, `Walk/Run`, `Jump`, `Attack/Shoot`), "
    "WASD + Shift + Space + Mouse/Click kontrolleri, yerçekimi ve zemin/engel çarpışması, üçüncü şahıs veya FPS "
    "takip kamerası, canlı hedefler/düşmanlar, HUD (can/stamina/skor/durum) ve `requestAnimationFrame` döngüsü. "
    "Yalnızca tam çalışan eksiksiz ```html ... ``` bloğu ve kısa özet ver; placeholder/TODO bırakma."
)

# 100 tasks: 44 static bpy + 16 WebGL scenes + 24 rigged/animated bpy_anim + 16 playable webgl_playable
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
    # --- 10. RIGGED & ANIMATED GAME CHARACTERS / CREATURES / MECHANISMS (24 bpy_anim) ---
    (
        "bpy_anim", "rigged_characters",
        "python script kod yaz: Blender bpy + Armature ile tam iskeletli stilize şövalye figürü (Root->Pelvis->Spine->Chest->Head, UpperArm/LowerArm.L/R, Thigh/Shin/Foot.L/R kemikleri, vertex_groups + ARMATURE modifier bağlı zırh parçaları, 1-24 kare Idle nefes alma ve Walk döngüsü keyframe_insert, PBR çelik materyal, /tmp/anim_knight.glb export_animations=True).",
        "Oyun için rigli ve yürüyüş animasyonlu şövalye 3D karakteri Blender bpy ile üret ve .glb dışa aktar.",
    ),
    (
        "bpy_anim", "rigged_characters",
        "python script kod yaz: Blender bpy + Armature ile koşu ve zıplama döngülü siber ninja figürü (tam humanoid iskelet, pelerin/eşarp kuyruk kemiği dahil, pose.bones keyframe_insert ile 24 karelik hızlı Sprint döngüsü + 18 karelik Jump pozu, vertex_groups + ARMATURE modifier, PBR koyu zırh ve neon gözler, /tmp/anim_ninja.glb export).",
        "Aksiyon oyunu için koşma ve zıplama animasyonlu rigli siber ninja 3D karakteri Blender bpy ile yap.",
    ),
    (
        "bpy_anim", "rigged_characters",
        "python script kod yaz: Blender bpy + Armature ile kılıç savurma kombo animasyonlu savaşçı figürü (iskelet + elde tutulan kılıç kemiği Weapon.R, 1-30 kare arası yatay ve dikey slash keyframe_insert hareketi, vertex_groups + ARMATURE bağlı uzuvlar, PBR deri/demir, /tmp/anim_warrior_slash.glb export).",
        "RPG oyunu için kılıç saldırı animasyonlu rigli savaşçı 3D karakteri Blender bpy ile modelle.",
    ),
    (
        "bpy_anim", "rigged_characters",
        "python script kod yaz: Blender bpy + Armature ile sevimli stilize yardımcı bot (Root, Body, Head, Arm.L, Arm.R, HoverThruster kemikleri, vertex_groups + ARMATURE modifier, 1-40 kare arası yukarı-aşağı süzülme + el sallama keyframe_insert animasyonu, LED yüz ekranı, /tmp/anim_companion_bot.glb export).",
        "Oyun için süzülme ve el sallama animasyonlu rigli yardımcı NPC robot 3D karakteri üret.",
    ),
    (
        "bpy_anim", "rigged_characters",
        "python script kod yaz: Blender bpy + Armature ile ağır zırhlı boss golem figürü (dev omuz kemikleri, Spine, Head, Fist.L/R, Leg.L/R, vertex_groups + ARMATURE modifier, 1-48 kare yere yumruk indirme slam animasyonu + Idle sarsıntısı, çatlak taş ve parlayan çekirdek PBR, /tmp/anim_boss_golem.glb export).",
        "Boss savaşı için yere vurma animasyonlu rigli taş golem 3D karakteri Blender bpy ile tasarla.",
    ),
    (
        "bpy_anim", "rigged_characters",
        "python script kod yaz: Blender bpy + Armature ile uzay askeri nişancı figürü (tam humanoid kemik zinciri + RifleMount kemiği, nişan alma aim idle ve geri tepme atış keyframe_insert animasyonu, vizör PBR materyal, vertex_groups + ARMATURE, /tmp/anim_space_marine.glb export).",
        "Nişancı oyunu için nişan alma ve ateş animasyonlu rigli uzay askeri 3D karakteri Blender bpy ile hazırla.",
    ),
    (
        "bpy_anim", "rigged_mechs",
        "python script kod yaz: Blender bpy + Armature ile iki ayaklı ağır savaş yürüyücüsü mech (Pelvis, TorsoYaw, CockPit, Hip/Knee/Ankle.L/R, CannonRecoil.L/R kemikleri, vertex_groups + ARMATURE modifier, 1-32 kare mekanik yürüme + namlu geri tepme keyframe_insert, PBR titanyum/turuncu boya, /tmp/anim_mech_walker.glb export).",
        "Mech oyunu için eklemli yürüme ve top geri tepme animasyonlu savaş robotu 3D modeli Blender bpy ile yap.",
    ),
    (
        "bpy_anim", "rigged_mechs",
        "python script kod yaz: Blender bpy + Armature ile döner pervaneli otonom keşif drone'u (MainBody, Rotor.FL/FR/BL/BR, GimbalCamera kemikleri, 4 pervaneye 360 derece sürekli dönme + gövde yatış keyframe_insert animasyonu, vertex_groups + ARMATURE, /tmp/anim_quad_drone.glb export).",
        "Oyun içi uçan ve pervaneleri dönen rigli keşif drone 3D modeli Blender bpy ile üret.",
    ),
    (
        "bpy_anim", "rigged_mechs",
        "python script kod yaz: Blender bpy + Armature ile savunma lazer tareti (Base, TurretYaw, BarrelPitch, RecoilTip kemikleri, 1-60 kare tarama dönüşü + hedefe kilitlenip geri tepme keyframe_insert animasyonu, vertex_groups + ARMATURE, PBR metal/emissive, /tmp/anim_defense_turret.glb export).",
        "Kule savunma oyunu için dönen ve ateş eden rigli taret 3D modeli Blender bpy ile oluştur.",
    ),
    (
        "bpy_anim", "rigged_mechs",
        "python script kod yaz: Blender bpy + Armature ile hidrolik siber kapı ve yük asansörü mekanizması (Frame, DoorLeft, DoorRight, LockBar kemikleri, açılma/kapanma 1-36 kare kayma ve kilit dönüş keyframe_insert animasyonu, PBR endüstriyel sarı/gri, /tmp/anim_scifi_door.glb export).",
        "Bilimkurgu haritası için açılıp kapanan rigli hidrolik kapı 3D mekanizması Blender bpy ile yap.",
    ),
    (
        "bpy_anim", "rigged_creatures",
        "python script kod yaz: Blender bpy + Armature ile kanat çırpan stilize ejderha yaratığı (Spine01-04, Neck, Jaw, Tail01-03, WingInner/Outer.L/R kemikleri, vertex_groups + ARMATURE modifier, 1-30 kare kanat çırpma ve çene kükreme keyframe_insert animasyonu, PBR pul materyal, /tmp/anim_dragon.glb export).",
        "Fantastik oyun için kanat çırpma ve kükreme animasyonlu rigli ejderha 3D yaratığı Blender bpy ile tasarla.",
    ),
    (
        "bpy_anim", "rigged_creatures",
        "python script kod yaz: Blender bpy + Armature ile dört ayaklı kurt/panter binek yaratığı (Root, Spine01-03, Neck, Head, FrontLeg/BackLeg üst-alt.L/R, Tail01-02 kemikleri, 1-24 kare dörtnala koşma keyframe_insert animasyonu, vertex_groups + ARMATURE, /tmp/anim_wolf_mount.glb export).",
        "RPG oyunu için koşma animasyonlu rigli dört ayaklı kurt 3D yaratığı Blender bpy ile üret.",
    ),
    (
        "bpy_anim", "rigged_creatures",
        "python script kod yaz: Blender bpy + Armature ile 6 bacaklı siber örümcek botu (BodyCore, her bacak için Coxa/Femur/Tibia kemikleri, senkronize tripodal yürüme keyframe_insert döngüsü, vertex_groups + ARMATURE, parlayan kırmızı göz PBR, /tmp/anim_spider_bot.glb export).",
        "Oyun düşmanı için yürüme animasyonlu rigli 6 bacaklı örümcek robot 3D modeli Blender bpy ile yap.",
    ),
    (
        "bpy_anim", "rigged_creatures",
        "python script kod yaz: Blender bpy + Armature ile yüzen deniz canlısı / köpekbalığı (Head, Body01-03, TailFin, Pectoral.L/R kemikleri, vertex_groups + ARMATURE modifier, S-dalgası yüzme keyframe_insert animasyonu, PBR ıslak deri, /tmp/anim_shark.glb export).",
        "Su altı oyunu için yüzme animasyonlu rigli köpekbalığı 3D modeli Blender bpy ile oluştur.",
    ),
    (
        "bpy_anim", "rigged_fps_props",
        "python script kod yaz: Blender bpy + Armature ile birinci şahıs kolları + saldırı tüfeği görünüm rigi (Arm.L/R, Forearm.L/R, WeaponRoot, BoltSlide, Magazine kemikleri, ateş etme geri tepme + sürgü hareketi keyframe_insert animasyonu, /tmp/anim_fps_rifle_rig.glb export).",
        "FPS oyunu için ateş ve şarjör hareketli rigli birinci şahıs silah + kol 3D modeli Blender bpy ile yaz.",
    ),
    (
        "bpy_anim", "rigged_fps_props",
        "python script kod yaz: Blender bpy + Armature ile açılan büyülü hazine sandığı (Base, LidHinge, LockLatch, GlowCrystal kemikleri, 1-40 kare kapağın yaylanarak açılması ve iç kristalin yükselip dönmesi keyframe_insert animasyonu, PBR ahşap/altın, /tmp/anim_loot_chest.glb export).",
        "Oyun içi açılma animasyonlu rigli hazine sandığı 3D varlığı Blender bpy ile üret.",
    ),
    (
        "bpy_anim", "rigged_fps_props",
        "python script kod yaz: Blender bpy + Armature ile süspansiyonlu ve dönen tekerlekli yarış aracı (Chassis, SuspensionSpring, Wheel.FL/FR/BL/BR, Spoiler kemikleri, tekerlek dönme + viraj yatışı keyframe_insert animasyonu, PBR karbon/boya, /tmp/anim_racer_rig.glb export).",
        "Yarış oyunu için tekerlek dönüşü ve süspansiyon animasyonlu rigli spor araba 3D modeli Blender bpy ile yap.",
    ),
    (
        "bpy_anim", "rigged_fps_props",
        "python script kod yaz: Blender bpy + Armature ile dönen rüzgar türbini ve enerji kristali kulesi (TowerBase, RotorHub, CrystalFloat, EnergyRing kemikleri, sürekli dönme ve salınım keyframe_insert animasyonu, PBR + emissive, /tmp/anim_energy_pylon.glb export).",
        "Harita içi dönen enerji kulesi rigli ve animasyonlu 3D varlığı Blender bpy ile oluştur.",
    ),
    (
        "bpy_anim", "rigged_characters",
        "python script kod yaz: Blender bpy + Armature ile hasar alma ve yere düşme/ölüm animasyonlu iskelet savaşçı (tam humanoid kemik zinciri, vertex_groups + ARMATURE, 1-16 kare darbe sendelemesi + 20-45 kare yere yıkılma keyframe_insert animasyonu, PBR kemik/kalkan, /tmp/anim_skeleton_hit.glb export).",
        "Oyun düşmanı için darbe alma ve düşme animasyonlu rigli iskelet savaşçı 3D karakteri Blender bpy ile yap.",
    ),
    (
        "bpy_anim", "rigged_characters",
        "python script kod yaz: Blender bpy + Armature ile büyü yapma animasyonlu cübbeli büyücü figürü (tam kemik hiyerarşisi + StaffBone.R, iki eli yukarı kaldırıp asa parlatma ve ileri fırlatma keyframe_insert animasyonu, vertex_groups + ARMATURE, /tmp/anim_mage_cast.glb export).",
        "RPG oyunu için büyü atma animasyonlu rigli büyücü 3D karakteri Blender bpy ile modelle.",
    ),
    (
        "bpy_anim", "rigged_characters",
        "python script kod yaz: Blender bpy + Armature ile kaçınma taklası (dodge roll) animasyonlu avcı figürü (Root->Pelvis->Spine->Head, kollar ve bacaklar tam ARMATURE bağlı, 1-24 kare öne eğilip takla atma keyframe_insert hareketi, /tmp/anim_hunter_dodge.glb export).",
        "Aksiyon oyunu için dodge takla animasyonlu rigli avcı 3D karakteri Blender bpy ile üret.",
    ),
    (
        "bpy_anim", "rigged_mechs",
        "python script kod yaz: Blender bpy + Armature ile açılıp kapanan katlanır iniş takımlı uzay mekiği (Hull, Wing.L/R, LandingGear.F/L/R, ThrusterFlap kemikleri, 1-45 kare kanat açılıp iniş takımının kapanma keyframe_insert animasyonu, /tmp/anim_shuttle_rig.glb export).",
        "Uzay oyunu için kanat ve iniş takımı hareketli rigli uzay gemisi 3D modeli Blender bpy ile yap.",
    ),
    (
        "bpy_anim", "rigged_props",
        "python script kod yaz: Blender bpy + Armature ile sallanan ortaçağ sancağı ve dönen su değirmeni paketi (FlagPole + WindBone01-03 dalgalanma, WaterWheel.Axle sürekli dönüş keyframe_insert animasyonları, PBR kumaş/ahşap, /tmp/anim_env_motion.glb export).",
        "Oyun haritası için rüzgarda sallanan bayrak ve dönen su çarkı rigli 3D çevre seti Blender bpy ile oluştur.",
    ),
    (
        "bpy_anim", "rigged_characters",
        "python script kod yaz: Blender bpy + Armature ile çift bıçaklı suikastçı figürü (Spine, Shoulder.L/R, Elbow.L/R, Dagger.L/R, Leg.L/R kemikleri, çapraz X saldırı ve gizli çömelme crouch idle keyframe_insert döngüsü, vertex_groups + ARMATURE, /tmp/anim_assassin.glb export).",
        "Gizlilik oyunu için çömelme ve çift bıçak saldırı animasyonlu rigli suikastçı 3D karakteri üret.",
    ),
    # --- 11. PLAYABLE WEBGL CHARACTER CONTROLLERS & ACTION PROTOTYPES (16 webgl_playable) ---
    (
        "webgl_playable", "playable_action",
        "html javascript kod yaz: Tek HTML dosyasında WebGL r160 kütüphanesi ile tam oynanabilir üçüncü şahıs şövalye aksiyon prototipi (eklemli Group karakter: baş, gövde, omuz/kol/kılıç, kalça/bacak; Idle nefes, WASD yürüme/koşma kol-bacak salınımı, Space zıplama fiziği, Sol tık kılıç savurma animasyonu ve düşman küp/golemlere vurma, takip kamerası, can/stamina/skor HUD).",
        "Three.js ile tam eklemli şövalye, yürüme-koşma-zıplama-kılıç saldırısı ve düşman AI içeren oynanabilir 3D aksiyon oyunu yaz.",
    ),
    (
        "webgl_playable", "playable_action",
        "html javascript kod yaz: Tek HTML dosyasında WebGL ile üçüncü şahıs siber ninja parkour ve dash oyunu (eklemli karakter, Shift ile hızlı dash + arkada iz, Space ile çift zıplama, hareketli/yüksek neon platformlar üstünde zemin çarpışması, kılıç/shuriken atışı, akıcı takip kamerası, skor HUD).",
        "Three.js ile çift zıplama, dash ve platform fiziği olan oynanabilir 3D siber ninja parkour oyunu kodla.",
    ),
    (
        "webgl_playable", "playable_shooter",
        "html javascript kod yaz: Tek HTML dosyasında WebGL ile omuz üstü üçüncü şahıs siber asker nişancı prototipi (eklemli karakter + elde lazer tüfeği, mouse yönüyle nişan + yürüme bacak animasyonu, sol tık lazer mermisi + namlu flaşı + geri tepme, yaklaşan dalga düşman botları, can/cephane/dalga HUD).",
        "Three.js ile karakter hareket animasyonlu omuz üstü üçüncü şahıs 3D shooter oyunu yaz.",
    ),
    (
        "webgl_playable", "playable_mech",
        "html javascript kod yaz: Tek HTML dosyasında WebGL ile oynanabilir ağır savaş mech yürüyüş ve ateş oyunu (eklemli üst gövde mouse ile bağımsız döner, alt bacaklar WASD yönünde ağır adım animasyonu ve kamera sarsıntısı yapar, sol tık çift omuz roketi/lazeri, yıkılan binalar/hedefler HUD).",
        "Three.js ile bağımsız dönen üst gövdeli ve adım animasyonlu oynanabilir 3D savaş mech oyunu yap.",
    ),
    (
        "webgl_playable", "playable_racing",
        "html javascript kod yaz: Tek HTML dosyasında WebGL ile drift fizik ve nitro destekli arcade araba oyunu (eklemli spor araba: ön tekerlekler sağa-sola döner, tüm tekerlekler hızla döner, virajda gövde roll eğilmesi, Shift nitro alevi + FOV artışı, pist duvar çarpışması ve tur zamanı HUD).",
        "Three.js ile direksiyon teker dönüşlü, gövde eğilmeli ve nitrolu oynanabilir 3D drift yarış oyunu yaz.",
    ),
    (
        "webgl_playable", "playable_rpg",
        "html javascript kod yaz: Tek HTML dosyasında WebGL ile büyücü karakter arena hayatta kalma oyunu (eklemli büyücü + parlayan asa, WASD hareket + asa sallama büyü atışı animasyonu, alan etkili ateş topu + parçacık patlaması, kaçınma taklası Space, takip eden goblin küpleri, mana/XP/level HUD).",
        "Three.js ile büyü atma ve kaçınma animasyonlu oynanabilir 3D büyücü arena oyunu oluştur.",
    ),
    (
        "webgl_playable", "playable_creature",
        "html javascript kod yaz: Tek HTML dosyasında WebGL ile uçan ejderha kontrol oyunu (eklemli kanatları sürekli çırpan, kuyruğu dalgalanan, ağzından ateş topu üfleyen ejderha, W/S dalış-tırmanış, A/D yatış roll dönüşü, Space hızlanma, uçan halkalardan geçme ve hedef kule yakma HUD).",
        "Three.js ile kanat çırpan ve ateş üfleyen oynanabilir 3D ejderha uçuş oyunu yaz.",
    ),
    (
        "webgl_playable", "playable_stealth",
        "html javascript kod yaz: Tek HTML dosyasında WebGL ile gizlilik ve devriye kaçınma oyunu (eklemli ajan karakter: ayakta koşma ve C ile çömelerek sessiz yürüme animasyonu, görüş konisi ışık huzmeli devriye robotları, siper duvarları arkasında saklanma, hedef veri terminalini hackleme HUD).",
        "Three.js ile çömelme animasyonlu ve devriye görüş konili oynanabilir 3D gizlilik oyunu yap.",
    ),
    (
        "webgl_playable", "playable_fps",
        "html javascript kod yaz: Tek HTML dosyasında WebGL ile birinci şahıs el ve silah animasyonlu FPS arena (view-model yürüme bobbing, sol tık gerçek geri tepme + sürgü animasyonu, R şarjör değiştirme aşağı-yukarı animasyonu, pointer lock mouse bakışı, düşman dronları vurma, nişangah + HUD).",
        "Three.js ile yürüme, geri tepme ve şarjör değiştirme animasyonlu birinci şahıs 3D FPS oyunu yaz.",
    ),
    (
        "webgl_playable", "playable_openworld",
        "html javascript kod yaz: Tek HTML dosyasında WebGL ile mini açık dünya yürüyüş ve araç binme/inme prototipi (eklemli yürüyen karakter + yanında park edilmiş tekerlekli araç, F tuşuyla araca binip sürme veya tekrar inip yürüme, ağaçlı/binalı küçük şehir haritası, mod göstergesi HUD).",
        "Three.js ile karakter yürütme ve F tuşuyla araca binip sürme mekanikli mini açık dünya 3D oyunu yaz.",
    ),
    (
        "webgl_playable", "playable_boss",
        "html javascript kod yaz: Tek HTML dosyasında WebGL ile tek boss savaş arenası (oyuncu eklemli savaşçı Space dodge i-frame + kılıç saldırısı; merkezde dev eklemli boss AI: telgraflı kol kaldırma sonra yere şok dalgası vurma animasyonu, boss HP barı + oyuncu can/stamina HUD).",
        "Three.js ile telgraflı saldırı animasyonlu dev boss ve dodge mekanikli 3D boss fight oyunu yap.",
    ),
    (
        "webgl_playable", "playable_survival",
        "html javascript kod yaz: Tek HTML dosyasında WebGL ile kaynak toplama ve gece zombi savunma oyunu (eklemli hayatta kalan karakter baltayla ağaç/kaya kesme kol animasyonu, toplanan odun/taş ile bariyer/taret kurma, gece-gündüz ışık döngüsü ve gelen düşmanlar HUD).",
        "Three.js ile ağaç kesme animasyonlu ve gündüz-gece döngülü oynanabilir 3D survival oyunu yaz.",
    ),
    (
        "webgl_playable", "playable_sports",
        "html javascript kod yaz: Tek HTML dosyasında WebGL ile 1v1 eklemli robot futbol / roket top oyunu (WASD + Space zıplayan tekerlekli/eklemli oyuncu botu, top fiziği ve zıplama, rakip yapay zekâ kaleci/forvet botu, iki kale sensörü, gol patlaması ve skor/süre HUD).",
        "Three.js ile AI rakibe karşı oynanan eklemli robot 3D futbol mini oyunu kodla.",
    ),
    (
        "webgl_playable", "playable_animation_lab",
        "html javascript kod yaz: Tek HTML dosyasında WebGL ile canlı karakter iskelet ve animasyon stüdyosu (eklemli humanoid karakter üzerinde Idle, Walk, Run, Jump, Slash, Wave butonları arasında yumuşak lerp geçişi, kemik iskelet çizgisi göster/gizle, oynatma hızı slider'ı ve OrbitControls).",
        "Three.js ile Idle/Walk/Run/Jump/Slash animasyon geçişlerini ve iskeleti gösteren etkileşimli 3D karakter stüdyosu yap.",
    ),
    (
        "webgl_playable", "playable_drone",
        "html javascript kod yaz: Tek HTML dosyasında WebGL ile FPV quadcopter drone engelli parkur oyunu (dönen 4 pervaneli ve yönüne göre tilt/roll yapan eklemli drone, momentumlu 3D uçuş fiziği WASD+Q/E+Space/Shift, neon halkalardan geçme zaman yarışı, hız/irtifa/tur HUD).",
        "Three.js ile pervane dönüşlü ve yatış fizikli oynanabilir 3D FPV drone yarış oyunu yaz.",
    ),
    (
        "webgl_playable", "playable_dungeon",
        "html javascript kod yaz: Tek HTML dosyasında WebGL ile izometrik zindan gezgini (eklemli kahraman okçu: yay çekme/bırakma animasyonu ve oklu atış, açılan kapılı koridor odaları, kırılan variller, takip eden iskelet düşmanlar, anahtar/can/altın HUD).",
        "Three.js ile ok atma animasyonlu ve odalı oynanabilir 3D izometrik zindan oyunu kodla.",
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

    if kind in ("bpy", "bpy_anim"):
        code = extract_code_block(text, ("python", "py", ""))
        min_len = 1100 if kind == "bpy_anim" else 900
        if not code or len(code) < min_len:
            return False, f"{kind}_code_too_short"
        try:
            ast.parse(code)
        except SyntaxError as exc:
            return False, f"{kind}_syntax_error:{exc.lineno}"
        if "import bpy" not in code:
            return False, "missing_import_bpy"
        if "export_scene.gltf" not in code and ".glb" not in code:
            return False, "missing_glb_export"
        if "Principled BSDF" not in code and "materials.new" not in code:
            return False, "missing_material"
        geom_ops = len(re.findall(r"primitive_|bmesh|from_pydata", code))
        if geom_ops < 3:
            return False, f"low_geometry_ops:{geom_ops}"
        if kind == "bpy_anim":
            if "armatures" not in code and "ARMATURE" not in code:
                return False, "missing_armature"
            if "keyframe_insert" not in code:
                return False, "missing_keyframe_insert"
        return True, "ok"

    # webgl / webgl_playable
    code = extract_code_block(text, ("html", "htm", "javascript", "js", ""))
    min_len = 1500 if kind == "webgl_playable" else 1200
    if not code or len(code) < min_len:
        return False, f"{kind}_code_too_short"
    for req in ("WebGLRenderer", "PerspectiveCamera", "Scene"):
        if req not in code:
            return False, f"missing_{req}"
    if "requestAnimationFrame" not in code and "setAnimationLoop" not in code:
        return False, "missing_render_loop"
    if kind == "webgl_playable":
        if "keydown" not in code:
            return False, "missing_keydown_controller"
        if not re.search(r"Math\.sin|lerp|rotation\.", code):
            return False, "missing_procedural_animation"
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
    total = len(TASKS)
    if kind == "bpy":
        sys_prompt, ds_sys = BPY_SYSTEM_PROMPT, DATASET_SYSTEM_BPY
    elif kind == "bpy_anim":
        sys_prompt, ds_sys = BPY_ANIM_SYSTEM_PROMPT, DATASET_SYSTEM_BPY_ANIM
    elif kind == "webgl_playable":
        sys_prompt, ds_sys = WEBGL_PLAYABLE_SYSTEM_PROMPT, DATASET_SYSTEM_WEBGL_PLAYABLE
    else:
        sys_prompt, ds_sys = WEBGL_SYSTEM_PROMPT, DATASET_SYSTEM_WEBGL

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
                print(f"[{idx:03d}/{total}] PASS ({kind}/{category}) via {engine} [{agent}] ({len(content)} chars)", flush=True)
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
            print(f"[{idx:03d}/{total}] RETRY {attempt + 1} ({kind}/{category}) via {engine}: {reason}", flush=True)
        except urllib.error.HTTPError as exc:
            last_reason = f"http_{exc.code}"
            print(f"[{idx:03d}/{total}] HTTP {exc.code} attempt {attempt + 1}", flush=True)
            time.sleep(1.5 * (attempt + 1))
        except Exception as exc:
            last_reason = str(exc)[:60]
            if "CLAUDE_EXPLICIT" in str(exc):
                raise
            print(f"[{idx:03d}/{total}] ERR attempt {attempt + 1}: {last_reason}", flush=True)
            time.sleep(1.5 * (attempt + 1))

    print(f"[{idx:03d}/{total}] DROP ({kind}/{category}) reason={last_reason}", flush=True)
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
    return 0 if len(results) >= 85 else 2


if __name__ == "__main__":
    raise SystemExit(main())
