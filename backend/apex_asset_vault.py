# language: Python 3.14, file: backend/apex_asset_vault.py, target: Windows 11
"""VECTOR-APEX Pure Engine Utilities Vault (ZERO Pre-Made Models):
Provides ONLY verified rendering/audio/GLB-loader infrastructure (FBM Wet Asphalt shader without ring artifacts,
procedural atmospheric sky dome, seamless PBR canvas maps, EffectComposer lighting rig, dynamic GLTFLoader/Draco
helper for prompt-generated Neural 3D .glb files, and zero-asset Web Audio synthesis).
No canned cars, no canned robots, no static hero meshes.
"""
from __future__ import annotations

from pathlib import Path

APEX_SHADERS_JS = r'''// Pure FBM Procedural PBR Textures, Sky Dome & Atmospheric Wet Asphalt Shader (Zero Canned Meshes)
import * as THREE from 'three';

export function createProceduralPbrTextures(kind = 'asphalt', repeatX = 10, repeatY = 10) {
  const size = 512;
  const colCanvas = document.createElement('canvas');
  const rghCanvas = document.createElement('canvas');
  const bmpCanvas = document.createElement('canvas');
  colCanvas.width = rghCanvas.width = bmpCanvas.width = size;
  colCanvas.height = rghCanvas.height = bmpCanvas.height = size;
  const cCtx = colCanvas.getContext('2d');
  const rCtx = rghCanvas.getContext('2d');
  const bCtx = bmpCanvas.getContext('2d');

  if (kind === 'carbon') {
    cCtx.fillStyle = '#12161f';
    cCtx.fillRect(0, 0, size, size);
    rCtx.fillStyle = '#555555';
    rCtx.fillRect(0, 0, size, size);
    bCtx.fillStyle = '#808080';
    bCtx.fillRect(0, 0, size, size);
    for (let y = 0; y < size; y += 8) {
      for (let x = 0; x < size; x += 8) {
        const odd = ((x + y) / 8) % 2 === 0;
        cCtx.fillStyle = odd ? '#202836' : '#0b0e14';
        cCtx.fillRect(x, y, 7, 7);
        rCtx.fillStyle = odd ? '#383838' : '#707070';
        rCtx.fillRect(x, y, 7, 7);
        bCtx.fillStyle = odd ? '#c8c8c8' : '#404040';
        bCtx.fillRect(x, y, 7, 7);
      }
    }
  } else if (kind === 'leather') {
    cCtx.fillStyle = '#18151a';
    cCtx.fillRect(0, 0, size, size);
    rCtx.fillStyle = '#a8a8a8';
    rCtx.fillRect(0, 0, size, size);
    bCtx.fillStyle = '#787878';
    bCtx.fillRect(0, 0, size, size);
    for (let i = 0; i < 6000; i++) {
      const px = Math.random() * size;
      const py = Math.random() * size;
      const lit = i % 2 === 0;
      cCtx.fillStyle = lit ? 'rgba(255,255,255,0.045)' : 'rgba(0,0,0,0.25)';
      cCtx.fillRect(px, py, 2, 2);
      bCtx.fillStyle = lit ? '#a8a8a8' : '#585858';
      bCtx.fillRect(px, py, 2, 2);
    }
  } else {
    // Organic aggregate asphalt grain + continuous multi-scale specular roughness variation
    cCtx.fillStyle = '#141923';
    cCtx.fillRect(0, 0, size, size);
    rCtx.fillStyle = '#909090';
    rCtx.fillRect(0, 0, size, size);
    bCtx.fillStyle = '#808080';
    bCtx.fillRect(0, 0, size, size);
    for (let i = 0; i < 12000; i++) {
      const px = Math.random() * size;
      const py = Math.random() * size;
      const s = 12 + Math.floor(Math.random() * 28);
      cCtx.fillStyle = `rgb(${s},${s + 4},${s + 9})`;
      cCtx.fillRect(px, py, 2, 2);
      const bVal = 90 + Math.floor(Math.random() * 80);
      bCtx.fillStyle = `rgb(${bVal},${bVal},${bVal})`;
      bCtx.fillRect(px, py, 2, 2);
    }
    for (let p = 0; p < 14; p++) {
      const gx = Math.random() * size;
      const gy = Math.random() * size;
      const rad = 36 + Math.random() * 72;
      const rg = rCtx.createRadialGradient(gx, gy, 4, gx, gy, rad);
      rg.addColorStop(0, '#181818'); // glossy puddle patch
      rg.addColorStop(1, 'rgba(144,144,144,0)');
      rCtx.fillStyle = rg;
      rCtx.beginPath();
      rCtx.arc(gx, gy, rad, 0, Math.PI * 2);
      rCtx.fill();
    }
  }

  const wrap = (cvs, srgb = false) => {
    const t = new THREE.CanvasTexture(cvs);
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.repeat.set(repeatX, repeatY);
    if (srgb) t.colorSpace = THREE.SRGBColorSpace;
    return t;
  };
  return {
    map: wrap(colCanvas, true),
    roughnessMap: wrap(rghCanvas, false),
    bumpMap: wrap(bmpCanvas, false),
  };
}

export function createWetAsphaltShaderMaterial() {
  return new THREE.ShaderMaterial({
    uniforms: {
      uTime: { value: 0 },
      uWetness: { value: 0.68 },
      uBaseColor: { value: new THREE.Color(0x0b0f17) },
      uReflection: { value: new THREE.Color(0x1e3554) },
    },
    vertexShader: `
      varying vec2 vUv;
      varying vec3 vWorldPos;
      void main() {
        vUv = uv;
        vec4 wp = modelMatrix * vec4(position, 1.0);
        vWorldPos = wp.xyz;
        gl_Position = projectionMatrix * viewMatrix * wp;
      }
    `,
    fragmentShader: `
      uniform float uTime;
      uniform float uWetness;
      uniform vec3 uBaseColor;
      uniform vec3 uReflection;
      varying vec2 vUv;
      varying vec3 vWorldPos;

      float hash(vec2 p) {
        p = fract(p * vec2(123.34, 456.21));
        p += dot(p, p + 45.32);
        return fract(p.x * p.y);
      }
      float noise(vec2 p) {
        vec2 i = floor(p);
        vec2 f = fract(p);
        f = f * f * (3.0 - 2.0 * f);
        return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x),
                   mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
      }
      float fbm(vec2 p) {
        float v = 0.0;
        float a = 0.5;
        for (int i = 0; i < 4; i++) {
          v += a * noise(p);
          p *= 2.04;
          a *= 0.5;
        }
        return v;
      }
      void main() {
        vec2 wp = vWorldPos.xz;
        float grain = noise(wp * 14.0) * 0.055;
        float puddleMask = smoothstep(0.48, 0.72, fbm(wp * 0.14));
        float wetStreak = fbm(vec2(wp.x * 0.06, wp.y * 0.45));
        float glint = pow(fbm(wp * 0.8 + vec2(uTime * 0.02, 0.0)), 3.0) * 0.18;

        // Crisp subtle lane wear + road markings
        float edgeWear = smoothstep(0.04, 0.012, abs(abs(vUv.y - 0.5) - 0.44)) * 0.36;
        float centerDash = smoothstep(0.014, 0.004, abs(vUv.y - 0.5)) * step(0.55, fract(wp.x * 0.06)) * 0.45;

        vec3 dryCol = uBaseColor + vec3(grain);
        vec3 wetCol = mix(uBaseColor * 0.65, uReflection * (0.55 + glint), 0.55 + 0.35 * wetStreak);
        vec3 col = mix(dryCol, wetCol, puddleMask * uWetness);
        col += vec3(0.88, 0.68, 0.25) * centerDash + vec3(0.75, 0.82, 0.90) * edgeWear;
        gl_FragColor = vec4(col, 1.0);
      }
    `,
  });
}

export function createAtmosphericSkyDome(topHex = 0x040916, horizonHex = 0x162b4a, sunGlowHex = 0xf59e0b) {
  const skyGeo = new THREE.SphereGeometry(480, 32, 20);
  const skyMat = new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    uniforms: {
      uTop: { value: new THREE.Color(topHex) },
      uHorizon: { value: new THREE.Color(horizonHex) },
      uGlow: { value: new THREE.Color(sunGlowHex) },
      uSunDir: { value: new THREE.Vector3(0.7, 0.14, -0.35).normalize() },
    },
    vertexShader: `
      varying vec3 vDir;
      void main() {
        vDir = normalize(position);
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: `
      uniform vec3 uTop;
      uniform vec3 uHorizon;
      uniform vec3 uGlow;
      uniform vec3 uSunDir;
      varying vec3 vDir;
      float hash(vec3 p) { return fract(sin(dot(p, vec3(12.9898, 78.233, 37.719))) * 43758.5453); }
      void main() {
        vec3 d = normalize(vDir);
        float h = clamp(d.y * 1.4, 0.0, 1.0);
        vec3 col = mix(uHorizon, uTop, pow(h, 0.58));
        float sunAmt = max(0.0, dot(d, normalize(uSunDir)));
        col += uGlow * pow(sunAmt, 24.0) * 0.55;
        col += uHorizon * smoothstep(0.12, -0.05, d.y) * 0.35;
        float star = step(0.996, hash(floor(d * 260.0))) * smoothstep(0.12, 0.65, d.y);
        col += vec3(0.85, 0.92, 1.0) * star * 0.85;
        gl_FragColor = vec4(col, 1.0);
      }
    `,
  });
  return new THREE.Mesh(skyGeo, skyMat);
}
'''

APEX_POSTFX_JS = r'''// Cinema IBL Reflections + Soft Shadow + Subtle ACESFilmic PostFX
import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { RGBELoader } from 'three/addons/loaders/RGBELoader.js';

export function setupStudioLightingAndPostFX(scene, renderer, camera, hdriUrl = '') {
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;

  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environmentIntensity = 0.85;

  if (hdriUrl) {
    new RGBELoader().load(
      hdriUrl,
      (hdr) => {
        hdr.mapping = THREE.EquirectangularReflectionMapping;
        const envTex = pmrem.fromEquirectangular(hdr).texture;
        scene.environment = envTex;
        scene.environmentIntensity = 1.05;
        hdr.dispose();
      },
      undefined,
      () => {}
    );
  }

  const hemi = new THREE.HemisphereLight(0x93c5fd, 0x0f172a, 0.65);
  scene.add(hemi);

  const keyLight = new THREE.DirectionalLight(0xfff4e0, 1.65);
  keyLight.position.set(16, 26, -18);
  keyLight.castShadow = true;
  keyLight.shadow.mapSize.set(2048, 2048);
  keyLight.shadow.bias = -0.0005;
  scene.add(keyLight);

  const rimLight = new THREE.DirectionalLight(0x38bdf8, 0.75);
  rimLight.position.set(-14, 12, 16);
  scene.add(rimLight);

  const composer = new EffectComposer(renderer);
  composer.addPass(new RenderPass(scene, camera));
  composer.addPass(new UnrealBloomPass(new THREE.Vector2(innerWidth, innerHeight), 0.20, 0.35, 0.94));
  composer.addPass(new OutputPass());
  return { composer, keyLight, rimLight };
}
'''

APEX_GLTF_RUNTIME_JS = r'''// Dynamic GLB + Draco + Skeletal Animation Loader for Prompt-Generated Neural 3D Assets
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';

export function loadGeneratedAsset(url, { targetSize = 4.4, yZero = true, envIntensity = 1.15 } = {}) {
  return new Promise((resolve, reject) => {
    const loader = new GLTFLoader();
    const draco = new DRACOLoader();
    draco.setDecoderPath('https://cdn.jsdelivr.net/npm/three@0.170.0/examples/jsm/libs/draco/gltf/');
    loader.setDRACOLoader(draco);

    loader.load(
      url,
      (gltf) => {
        const root = gltf.scene || gltf.scenes[0];
        if (!root) return reject(new Error('Empty GLTF scene'));

        root.traverse((obj) => {
          if (obj.isMesh) {
            obj.castShadow = true;
            obj.receiveShadow = true;
            if (obj.material) {
              obj.material.envMapIntensity = envIntensity;
            }
          }
        });

        const box = new THREE.Box3().setFromObject(root);
        const size = box.getSize(new THREE.Vector3());
        const maxDim = Math.max(size.x, size.y, size.z, 0.001);
        const scale = targetSize / maxDim;
        root.scale.multiplyScalar(scale);
        root.updateMatrixWorld(true);

        const nBox = new THREE.Box3().setFromObject(root);
        const center = nBox.getCenter(new THREE.Vector3());
        root.position.x -= center.x;
        root.position.z -= center.z;
        if (yZero) root.position.y -= nBox.min.y;

        let mixer = null;
        const clips = gltf.animations || [];
        if (clips.length > 0) {
          mixer = new THREE.AnimationMixer(root);
          mixer.clipAction(clips[0]).play();
        }
        resolve({ root, mixer, clips, bounds: nBox });
      },
      undefined,
      (err) => reject(err)
    );
  });
}
'''

APEX_SOUND_JS = r'''// Zero-Asset Web Audio V10 Engine & Ambient Synthesizer
export class ApexSoundEngine {
  constructor() {
    this.ctx = null;
    this.started = false;
  }
  init() {
    if (this.started) return;
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    this.ctx = new AC();
    this.osc1 = this.ctx.createOscillator();
    this.osc2 = this.ctx.createOscillator();
    this.gain = this.ctx.createGain();
    this.filter = this.ctx.createBiquadFilter();
    this.osc1.type = 'sawtooth';
    this.osc2.type = 'triangle';
    this.filter.type = 'lowpass';
    this.filter.frequency.value = 340;
    this.gain.gain.value = 0.001;
    this.osc1.connect(this.filter);
    this.osc2.connect(this.filter);
    this.filter.connect(this.gain);
    this.gain.connect(this.ctx.destination);
    this.osc1.start();
    this.osc2.start();
    this.started = true;
  }
  updateRpm(rpmNorm = 0.15, throttle = false) {
    if (!this.started || !this.ctx) return;
    const now = this.ctx.currentTime;
    const baseHz = 52 + Math.min(1, Math.max(0, rpmNorm)) * 210;
    this.osc1.frequency.setTargetAtTime(baseHz, now, 0.04);
    this.osc2.frequency.setTargetAtTime(baseHz * 1.5, now, 0.04);
    this.filter.frequency.setTargetAtTime(260 + rpmNorm * 1350, now, 0.05);
    this.gain.gain.setTargetAtTime(throttle ? 0.07 : 0.02, now, 0.06);
  }
}
'''

VAULT_MODULES: dict[str, dict[str, str]] = {
    "apex_shaders.js": {
        "summary": "Pure FBM Wet Asphalt Shader + Canvas PBR Map Generator (Albedo/Roughness/Bump) + Atmospheric Star/Sun SkyDome (0 pre-made meshes)",
        "code": APEX_SHADERS_JS,
    },
    "apex_postfx.js": {
        "summary": "ACESFilmic + PMREM/HDRI Environment + Subtle 0.20 Bloom + 2048px SoftPCF Shadows",
        "code": APEX_POSTFX_JS,
    },
    "apex_gltf_runtime.js": {
        "summary": "Dynamic Draco GLTFLoader + Grounding + Skeletal AnimationMixer for Prompt-Generated Neural 3D GLBs",
        "code": APEX_GLTF_RUNTIME_JS,
    },
    "apex_sound.js": {
        "summary": "Zero-Asset Web Audio V10 Engine & Ambient Synthesizer",
        "code": APEX_SOUND_JS,
    },
}


def list_vault_modules() -> list[dict[str, str]]:
    return [{"file": k, "summary": v["summary"], "chars": len(v["code"])} for k, v in VAULT_MODULES.items()]


def export_vault_to_project(target_dir: Path) -> list[str]:
    vault_dir = Path(target_dir) / "src" / "vault"
    vault_dir.mkdir(parents=True, exist_ok=True)
    written: list[str] = []
    for fname, item in VAULT_MODULES.items():
        fp = vault_dir / fname
        fp.write_text(item["code"], encoding="utf-8")
        written.append(f"src/vault/{fname}")
    return written
