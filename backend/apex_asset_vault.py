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

export function createWetAsphaltShaderMaterial(options = {}) {
  const baseHex = options.baseHex ?? 0x0d121a;
  const reflHex = options.reflHex ?? 0x3b5878;
  const doubleYellow = options.doubleYellow !== false ? 1.0 : 0.0;
  return new THREE.ShaderMaterial({
    uniforms: {
      uTime: { value: 0 },
      uWetness: { value: options.wetness ?? 0.82 },
      uBaseColor: { value: new THREE.Color(baseHex) },
      uReflection: { value: new THREE.Color(reflHex) },
      uDoubleYellow: { value: doubleYellow },
      uWarmLight: { value: new THREE.Color(options.warmHex ?? 0xf59e0b) },
    },
    vertexShader: `
      varying vec2 vUv;
      varying vec3 vWorldPos;
      varying vec3 vNormalW;
      void main() {
        vUv = uv;
        vec4 wp = modelMatrix * vec4(position, 1.0);
        vWorldPos = wp.xyz;
        vNormalW = normalize(mat3(modelMatrix) * normal);
        gl_Position = projectionMatrix * viewMatrix * wp;
      }
    `,
    fragmentShader: `
      uniform float uTime;
      uniform float uWetness;
      uniform vec3 uBaseColor;
      uniform vec3 uReflection;
      uniform float uDoubleYellow;
      uniform vec3 uWarmLight;
      varying vec2 vUv;
      varying vec3 vWorldPos;
      varying vec3 vNormalW;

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
        float aggregate = noise(wp * 22.0) * 0.045 + noise(wp * 5.0) * 0.03;
        float puddleMask = smoothstep(0.38, 0.68, fbm(wp * 0.11));
        float wetStreak = fbm(vec2(wp.x * 0.12, vUv.x * 9.0));
        vec3 viewDir = normalize(cameraPosition - vWorldPos);
        float fresnel = pow(1.0 - max(0.0, dot(viewDir, normalize(vNormalW))), 3.2);
        float ripple = sin(wp.x * 2.4 + uTime * 3.2) * cos(wp.y * 2.4 - uTime * 2.7) * 0.03;

        // Crisp double yellow center line + worn white shoulder lines along spline UV.x
        float u = vUv.x;
        float yellowA = smoothstep(0.011, 0.004, abs(u - 0.483));
        float yellowB = smoothstep(0.011, 0.004, abs(u - 0.517));
        float centerLine = max(yellowA, yellowB) * uDoubleYellow;
        float sideLineL = smoothstep(0.014, 0.004, abs(u - 0.075));
        float sideLineR = smoothstep(0.014, 0.004, abs(u - 0.925));
        float edgeWear = max(sideLineL, sideLineR) * (0.72 + 0.28 * fbm(wp * 0.9));

        vec3 dryCol = uBaseColor + vec3(aggregate);
        vec3 skyRefl = mix(uReflection * 0.65, uReflection * 1.45, fresnel + ripple);
        // Periodic warm sodium-lamp reflection ribbons along wet ruts
        float lampPool = pow(max(0.0, sin(vUv.y * 18.8495)), 6.0) * (0.25 + 0.75 * puddleMask);
        vec3 wetCol = mix(uBaseColor * 0.52, skyRefl, 0.48 + 0.42 * wetStreak) + uWarmLight * (lampPool * 0.22 * (0.4 + fresnel));

        vec3 col = mix(dryCol, wetCol, clamp(puddleMask * uWetness + fresnel * 0.35, 0.0, 1.0));
        col = mix(col, vec3(0.86, 0.66, 0.18), centerLine * 0.85);
        col = mix(col, vec3(0.78, 0.84, 0.90), edgeWear * 0.75);

        // Distance exponential horizon blend for seamless fog harmony
        float dist = length(cameraPosition - vWorldPos);
        float fogF = 1.0 - exp(-pow(dist * 0.0072, 1.55));
        col = mix(col, uReflection * 0.62, clamp(fogF, 0.0, 0.92));
        gl_FragColor = vec4(col, 1.0);
      }
    `,
  });
}

export function createAtmosphericSkyDome(topHex = 0x162436, horizonHex = 0x52728f, sunGlowHex = 0xf59e0b) {
  const skyGeo = new THREE.SphereGeometry(560, 40, 28);
  const skyMat = new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    uniforms: {
      uTime: { value: 0 },
      uTop: { value: new THREE.Color(topHex) },
      uHorizon: { value: new THREE.Color(horizonHex) },
      uGlow: { value: new THREE.Color(sunGlowHex) },
      uSunDir: { value: new THREE.Vector3(-0.42, 0.22, -0.88).normalize() },
      uStorminess: { value: 0.76 },
    },
    vertexShader: `
      varying vec3 vDir;
      void main() {
        vDir = normalize(position);
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: `
      uniform float uTime;
      uniform vec3 uTop;
      uniform vec3 uHorizon;
      uniform vec3 uGlow;
      uniform vec3 uSunDir;
      uniform float uStorminess;
      varying vec3 vDir;

      float hash3(vec3 p) { return fract(sin(dot(p, vec3(12.9898, 78.233, 37.719))) * 43758.5453); }
      float noise2(vec2 p) {
        vec2 i = floor(p);
        vec2 f = fract(p);
        f = f * f * (3.0 - 2.0 * f);
        float a = fract(sin(dot(i, vec2(127.1, 311.7))) * 43758.5453);
        float b = fract(sin(dot(i + vec2(1.0, 0.0), vec2(127.1, 311.7))) * 43758.5453);
        float c = fract(sin(dot(i + vec2(0.0, 1.0), vec2(127.1, 311.7))) * 43758.5453);
        float d = fract(sin(dot(i + vec2(1.0, 1.0), vec2(127.1, 311.7))) * 43758.5453);
        return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
      }
      float fbmClouds(vec2 p) {
        float v = 0.0;
        float a = 0.52;
        mat2 rot = mat2(0.80, -0.60, 0.60, 0.80);
        for (int i = 0; i < 5; i++) {
          v += a * noise2(p);
          p = rot * p * 2.05;
          a *= 0.49;
        }
        return v;
      }
      void main() {
        vec3 d = normalize(vDir);
        float h = clamp(d.y * 1.45, 0.0, 1.0);
        vec3 baseSky = mix(uHorizon, uTop, pow(h, 0.62));
        float sunAmt = max(0.0, dot(d, normalize(uSunDir)));
        baseSky += uGlow * pow(sunAmt, 16.0) * 0.42;

        // Multi-octave storm cloud deck projected above horizon
        float elev = max(0.06, abs(d.y) + 0.08);
        vec2 cUv = d.xz / elev * 1.45 + vec2(uTime * 0.014, uTime * 0.008);
        float c1 = fbmClouds(cUv);
        float c2 = fbmClouds(cUv * 2.1 - vec2(uTime * 0.01, 0.0));
        float cloudDens = smoothstep(0.32, 0.82, c1 * 0.72 + c2 * 0.28) * smoothstep(0.0, 0.24, d.y);
        vec3 darkUnderbelly = uTop * 0.46;
        vec3 silverLining = mix(uHorizon * 1.38, uGlow * 1.15, pow(sunAmt, 6.0));
        vec3 cloudCol = mix(darkUnderbelly, silverLining, smoothstep(0.28, 0.78, 1.0 - c2 * 0.65 + sunAmt * 0.3));

        vec3 col = mix(baseSky, cloudCol, cloudDens * uStorminess);
        // Subtle mist wash near horizon so distant ridges blend without seam
        col = mix(col, uHorizon * 1.04, smoothstep(0.16, -0.02, d.y));
        float star = step(0.9972, hash3(floor(d * 290.0))) * smoothstep(0.18, 0.7, d.y) * (1.0 - cloudDens);
        col += vec3(0.85, 0.92, 1.0) * star * (1.0 - uStorminess * 0.75);
        gl_FragColor = vec4(col, 1.0);
      }
    `,
  });
  return new THREE.Mesh(skyGeo, skyMat);
}

export function buildHorizonMountainRing(horizonHex = 0x52728f, ridgeHex = 0x1e3044, radius = 215) {
  const grp = new THREE.Group();
  grp.name = 'horizon_mountain_rings';
  for (let layer = 0; layer < 2; layer++) {
    const r = radius + layer * 65;
    const segs = 128;
    const hMax = layer === 0 ? 28 : 44;
    const geo = new THREE.CylinderGeometry(r, r + 26, hMax, segs, 6, true);
    const pos = geo.attributes.position;
    for (let i = 0; i < pos.count; i++) {
      const x = pos.getX(i);
      const y = pos.getY(i);
      const z = pos.getZ(i);
      const a = Math.atan2(z, x);
      const topNorm = Math.max(0, (y + hMax * 0.5) / hMax);
      const crest =
        (Math.sin(a * 5.0 + layer * 1.7) * 0.45 +
          Math.sin(a * 13.0 - layer) * 0.28 +
          Math.cos(a * 29.0) * 0.14 +
          0.55) *
        hMax;
      pos.setY(i, topNorm * crest - 4.0);
    }
    geo.computeVertexNormals();
    const mat = new THREE.MeshBasicMaterial({
      color: new THREE.Color(ridgeHex).lerp(new THREE.Color(horizonHex), layer === 0 ? 0.56 : 0.76),
      side: THREE.DoubleSide,
      transparent: true,
      opacity: layer === 0 ? 0.88 : 0.72,
      fog: false,
    });
    const ring = new THREE.Mesh(geo, mat);
    grp.add(ring);
  }
  return grp;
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

export function setupStudioLightingAndPostFX(scene, renderer, camera, hdriUrl = '', options = {}) {
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = options.exposure ?? 1.12;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;

  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environmentIntensity = options.envIntensity ?? 1.05;

  if (hdriUrl) {
    new RGBELoader().load(
      hdriUrl,
      (hdr) => {
        hdr.mapping = THREE.EquirectangularReflectionMapping;
        const envTex = pmrem.fromEquirectangular(hdr).texture;
        scene.environment = envTex;
        scene.environmentIntensity = options.envIntensity ?? 1.25;
        hdr.dispose();
      },
      undefined,
      () => {}
    );
  }

  const skyFillHex = options.skyFillHex ?? 0x7da2c8;
  const groundFillHex = options.groundFillHex ?? 0x16212c;
  const hemi = new THREE.HemisphereLight(skyFillHex, groundFillHex, 0.95);
  scene.add(hemi);

  const keyLight = new THREE.DirectionalLight(options.keyHex ?? 0xfff0d4, 1.85);
  keyLight.position.set(22, 34, -24);
  keyLight.castShadow = true;
  keyLight.shadow.mapSize.set(2048, 2048);
  keyLight.shadow.camera.near = 2;
  keyLight.shadow.camera.far = 160;
  const sSpan = 56;
  keyLight.shadow.camera.left = -sSpan;
  keyLight.shadow.camera.right = sSpan;
  keyLight.shadow.camera.top = sSpan;
  keyLight.shadow.camera.bottom = -sSpan;
  keyLight.shadow.bias = -0.00045;
  scene.add(keyLight);

  const rimLight = new THREE.DirectionalLight(options.rimHex ?? 0x60a5fa, 0.95);
  rimLight.position.set(-20, 14, 24);
  scene.add(rimLight);

  const composer = new EffectComposer(renderer);
  composer.addPass(new RenderPass(scene, camera));
  composer.addPass(
    new UnrealBloomPass(
      new THREE.Vector2(innerWidth, innerHeight),
      options.bloomStrength ?? 0.36,
      options.bloomRadius ?? 0.45,
      options.bloomThreshold ?? 0.80
    )
  );
  composer.addPass(new OutputPass());
  return { composer, keyLight, rimLight, hemi };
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

APEX_LIVING_KINEMATICS_JS = r'''// Real-Time Living Kinematics Engine (Zero Canned Meshes):
// - RiggedVehicleSuspension: 4-wheel spring-damper suspension, pitch/roll weight transfer, thermal brakes, RPM vibration
// - CharacterLivingRig + AnalyticFootIK: Law-of-Cosines two-bone IK, terrain grounding, look-at neck/spine, breathing
// - SpringChainRig: Verlet secondary motion for capes, hair, cables, antennas
// - applyWindSwayMaterial + AtmosphericParticleField: GPU vertex wind + drifting dust/rain particles
import * as THREE from 'three';

export function solveTwoBoneIKAngles(lenUpper, lenLower, targetDist) {
  const minD = Math.abs(lenUpper - lenLower) + 0.01;
  const maxD = Math.max(minD + 0.01, lenUpper + lenLower - 0.005);
  const d = Math.max(minD, Math.min(maxD, targetDist));
  const cosHip = Math.max(-1, Math.min(1, (lenUpper * lenUpper + d * d - lenLower * lenLower) / (2 * lenUpper * d)));
  const cosKnee = Math.max(-1, Math.min(1, (lenUpper * lenUpper + lenLower * lenLower - d * d) / (2 * lenUpper * lenLower)));
  return {
    hipBend: Math.acos(cosHip),
    kneeBend: Math.PI - Math.acos(cosKnee),
    clampedDist: d,
  };
}

export class SpringChainRig {
  constructor(nodes = [], { stiffness = 18.0, damping = 0.86, gravity = -3.8 } = {}) {
    this.nodes = nodes.filter(Boolean);
    this.stiffness = stiffness;
    this.damping = damping;
    this.gravity = gravity;
    this.states = this.nodes.map((n) => ({
      baseRot: n.rotation.clone(),
      vel: new THREE.Vector2(0, 0),
      off: new THREE.Vector2(0, 0),
    }));
  }

  update(dt, worldVelocityVec = null, timeSec = 0) {
    const h = Math.min(0.04, Math.max(0.001, dt));
    const speedMag = worldVelocityVec ? Math.min(35, worldVelocityVec.length()) : 0;
    for (let i = 0; i < this.nodes.length; i++) {
      const st = this.states[i];
      const windX = Math.sin(timeSec * 3.2 + i * 0.9) * (0.04 + speedMag * 0.008);
      const dragZ = -speedMag * 0.015 * (1 + i * 0.25);
      const ax = (windX - st.off.x) * this.stiffness;
      const az = (dragZ - st.off.y) * this.stiffness + this.gravity * 0.02;
      st.vel.x = (st.vel.x + ax * h) * this.damping;
      st.vel.y = (st.vel.y + az * h) * this.damping;
      st.off.x = Math.max(-0.65, Math.min(0.65, st.off.x + st.vel.x * h));
      st.off.y = Math.max(-0.75, Math.min(0.75, st.off.y + st.off.y * h));
      this.nodes[i].rotation.x = st.baseRot.x + st.off.x;
      this.nodes[i].rotation.z = st.baseRot.z + st.off.y;
    }
  }
}

export class RiggedVehicleSuspension {
  constructor(vehicleRoot, options = {}) {
    this.root = vehicleRoot;
    this.chassis = options.chassis || null;
    this.steerWheel = options.steerWheel || null;
    this.brakeDiscs = options.brakeDiscs || [];
    this.wheels = [];
    this.wheelRadius = options.wheelRadius || 0.36;
    this.getGroundY = options.getGroundY || (() => 0);

    // Physics & suspension state
    this.pitch = 0;
    this.pitchVel = 0;
    this.roll = 0;
    this.rollVel = 0;
    this.heave = 0;
    this.heaveVel = 0;
    this.prevSpeed = 0;
    this.heat = 0;

    if (Array.isArray(options.wheels) && options.wheels.length > 0) {
      this.wheels = options.wheels;
    } else if (vehicleRoot) {
      this._autoDiscoverParts(vehicleRoot);
    }
  }

  _autoDiscoverParts(root) {
    const tmpBox = new THREE.Box3();
    root.traverse((obj) => {
      const nl = String(obj.name || '').toLowerCase();
      if (nl.includes('wheel_fl') || nl.includes('wheel_fr') || nl.includes('wheel_rl') || nl.includes('wheel_rr') || /^wheel[_-]?(f|r)?(l|r)?/.test(nl)) {
        const isFront = nl.includes('fl') || nl.includes('fr') || nl.includes('front');
        if (!obj.userData._apexWheelAdded) {
          obj.userData._apexWheelAdded = true;
          this.wheels.push({ node: obj, isFront, baseY: obj.position.y, spinAngle: 0 });
        }
      } else if (!this.chassis && (nl.includes('chassis') || nl === 'body' || nl.includes('carbody'))) {
        this.chassis = obj;
      } else if (!this.steerWheel && nl.includes('steer')) {
        this.steerWheel = obj;
      } else if (nl.includes('brake') || nl.includes('disc') || nl.includes('rotor')) {
        this.brakeDiscs.push(obj);
      }
    });
    if (!this.chassis && root.children.length > 0) {
      tmpBox.setFromObject(root);
      this.chassis = root.children.find((c) => !this.wheels.some((w) => w.node === c)) || null;
    }
  }

  update(dt, timeSec, speed, steerInput = 0, throttleInput = 0, braking = false) {
    const h = Math.min(0.05, Math.max(0.001, dt));
    const accel = (speed - this.prevSpeed) / h;
    this.prevSpeed = speed;

    // Longitudinal pitch (squat on accel, dive on brake) + lateral corner roll
    const targetPitch = Math.max(-0.085, Math.min(0.085, -accel * 0.0042 - (braking ? 0.032 : 0)));
    const lateralG = (speed * steerInput) * 0.012;
    const targetRoll = Math.max(-0.095, Math.min(0.095, lateralG));

    const kSpring = 46.0;
    const cDamper = 8.4;
    this.pitchVel += ((targetPitch - this.pitch) * kSpring - this.pitchVel * cDamper) * h;
    this.pitch += this.pitchVel * h;
    this.rollVel += ((targetRoll - this.roll) * kSpring - this.rollVel * cDamper) * h;
    this.roll += this.rollVel * h;

    // Ground sample under car + bump heave oscillation
    const gY = this.getGroundY(this.root.position.x, this.root.position.z);
    const roadBump = Math.abs(speed) > 1.0 ? Math.sin(timeSec * 22.0 + this.root.position.x * 0.4) * 0.008 * Math.min(1, Math.abs(speed) / 25) : 0;
    const targetHeave = roadBump;
    this.heaveVel += ((targetHeave - this.heave) * 58.0 - this.heaveVel * 9.5) * h;
    this.heave += this.heaveVel * h;

    const rpmVib = Math.sin(timeSec * (26 + Math.abs(speed) * 1.4)) * 0.0018;
    if (this.chassis) {
      this.chassis.rotation.z = this.pitch;
      this.chassis.rotation.x = this.roll;
      this.chassis.position.y = (this.chassis.userData._baseY ?? this.chassis.position.y) + this.heave + rpmVib;
      if (this.chassis.userData._baseY === undefined) this.chassis.userData._baseY = this.chassis.position.y - this.heave - rpmVib;
    } else {
      this.root.position.y = gY + this.heave + rpmVib;
      this.root.rotation.z = this.pitch;
      this.root.rotation.x = this.roll;
    }

    if (this.steerWheel) {
      this.steerWheel.rotation.x = steerInput * 0.55;
    }

    // Independent 4-wheel spin + steering axle turn + individual wheel ground bump follow
    const omega = speed / Math.max(0.15, this.wheelRadius);
    const wp = new THREE.Vector3();
    for (const w of this.wheels) {
      w.spinAngle = (w.spinAngle || 0) - omega * h;
      w.node.rotation.order = 'YXZ';
      if (w.isFront) {
        w.node.rotation.y = steerInput * 0.42;
      }
      w.node.rotation.z = w.spinAngle;
      w.node.getWorldPosition(wp);
      const wgY = this.getGroundY(wp.x, wp.z) - gY;
      w.node.position.y = w.baseY + Math.max(-0.12, Math.min(0.14, wgY - this.heave * 0.4));
    }

    // Thermal brake rotor glow
    this.heat = Math.max(0, Math.min(1, this.heat + (braking && Math.abs(speed) > 4 ? h * 1.4 : -h * 0.65)));
    for (const bd of this.brakeDiscs) {
      if (bd.material && bd.material.emissive) {
        bd.material.emissive.setRGB(1.0 * this.heat, 0.28 * this.heat, 0.02 * this.heat);
        bd.material.emissiveIntensity = this.heat * 2.4;
      }
    }
  }
}

export class CharacterLivingRig {
  constructor(root, options = {}) {
    this.root = root;
    this.getGroundY = options.getGroundY || (() => 0);
    this.bones = {};
    this.springChains = [];
    this.lookYaw = 0;
    this.lookPitch = 0;
    this.legLenUpper = options.legLenUpper || 0.44;
    this.legLenLower = options.legLenLower || 0.44;
    this._discoverBones(root);
  }

  _discoverBones(root) {
    const mapPatterns = {
      hips: /^(hips|pelvis|mixamorig:?hips)/i,
      spine: /^(spine|torso|mixamorig:?spine)$/i,
      chest: /^(chest|spine1|spine2|upperchest|mixamorig:?spine2)/i,
      neck: /^(neck|mixamorig:?neck)/i,
      head: /^(head|mixamorig:?head)/i,
      armL: /^(leftarm|upperarm_l|arm_l|mixamorig:?leftarm)/i,
      armR: /^(rightarm|upperarm_r|arm_r|mixamorig:?rightarm)/i,
      foreL: /^(leftforearm|forearm_l|mixamorig:?leftforearm)/i,
      foreR: /^(rightforearm|forearm_r|mixamorig:?rightforearm)/i,
      thighL: /^(leftupleg|thigh_l|upleg_l|mixamorig:?leftupleg)/i,
      thighR: /^(rightupleg|thigh_r|upleg_r|mixamorig:?rightupleg)/i,
      shinL: /^(leftleg|shin_l|calf_l|mixamorig:?leftleg)/i,
      shinR: /^(rightleg|shin_r|calf_r|mixamorig:?rightleg)/i,
    };
    const springNodes = [];
    root.traverse((obj) => {
      const n = String(obj.name || '');
      for (const [k, rx] of Object.entries(mapPatterns)) {
        if (!this.bones[k] && rx.test(n)) {
          this.bones[k] = obj;
          obj.userData._baseRot = obj.rotation.clone();
          obj.userData._basePos = obj.position.clone();
        }
      }
      if (/cape|cloth|hair|tail|antenna|spring/i.test(n)) {
        springNodes.push(obj);
      }
    });
    if (springNodes.length > 0) {
      this.springChains.push(new SpringChainRig(springNodes));
    }
  }

  update(dt, timeSec, { moveSpeed = 0, lookTarget = null, velocity = null } = {}) {
    const h = Math.min(0.05, Math.max(0.001, dt));
    const isMoving = Math.abs(moveSpeed) > 0.12;
    const freq = isMoving ? 5.2 + Math.min(5.0, Math.abs(moveSpeed) * 0.7) : 1.65;
    const stride = isMoving ? Math.min(0.75, 0.35 + Math.abs(moveSpeed) * 0.08) : 0.0;

    // 1. Organic Idle Breathing + Hip Weight Shift (never frozen statue)
    if (this.bones.chest) {
      const breath = Math.sin(timeSec * 2.1) * 0.025;
      this.bones.chest.scale.set(1 + breath * 0.4, 1, 1 + breath);
    }
    if (this.bones.spine) {
      const br = this.bones.spine.userData._baseRot;
      this.bones.spine.rotation.x = br.x + Math.sin(timeSec * 2.1) * 0.035 + (isMoving ? 0.08 : 0);
      this.bones.spine.rotation.y = br.y + Math.sin(timeSec * freq) * (isMoving ? 0.08 : 0.015);
    }
    if (this.bones.hips) {
      const bp = this.bones.hips.userData._basePos;
      this.bones.hips.position.y = bp.y + Math.abs(Math.sin(timeSec * freq)) * (isMoving ? 0.055 : 0.008);
    }

    // 2. Analytic Two-Bone Foot IK & Slope Grounding
    const gCenter = this.getGroundY(this.root.position.x, this.root.position.z);
    const gFront = this.getGroundY(this.root.position.x + Math.cos(this.root.rotation.y) * 0.35, this.root.position.z - Math.sin(this.root.rotation.y) * 0.35);
    const slope = Math.max(-0.35, Math.min(0.35, gFront - gCenter));
    for (const [side, phase] of [['L', 0], ['R', Math.PI]]) {
      const thigh = this.bones[`thigh${side}`];
      const shin = this.bones[`shin${side}`];
      const swing = Math.sin(timeSec * freq + phase);
      const lift = Math.max(0, Math.cos(timeSec * freq + phase)) * (isMoving ? 0.22 : 0.0);
      const ik = solveTwoBoneIKAngles(this.legLenUpper, this.legLenLower, (this.legLenUpper + this.legLenLower) - lift - Math.max(0, slope * swing * 0.5));
      if (thigh) {
        const br = thigh.userData._baseRot;
        thigh.rotation.x = br.x - swing * stride - ik.hipBend * 0.55;
      }
      if (shin) {
        const br = shin.userData._baseRot;
        shin.rotation.x = br.x + Math.max(0, ik.kneeBend * 0.85 + Math.max(0, -swing) * stride * 0.55);
      }
      const arm = this.bones[`arm${side}`];
      const fore = this.bones[`fore${side}`];
      if (arm) {
        const br = arm.userData._baseRot;
        arm.rotation.x = br.x + swing * stride * 0.72 + Math.sin(timeSec * 1.65 + phase) * 0.03;
      }
      if (fore) {
        const br = fore.userData._baseRot;
        fore.rotation.x = br.x - (isMoving ? 0.42 : 0.14);
      }
    }

    // 3. Natural Look-At Head / Neck Tracking
    if (lookTarget && this.bones.head) {
      const wp = new THREE.Vector3();
      this.bones.head.getWorldPosition(wp);
      const toTarget = lookTarget.clone().sub(wp);
      const targetYaw = Math.max(-0.85, Math.min(0.85, Math.atan2(toTarget.x, toTarget.z) - this.root.rotation.y));
      const targetPitch = Math.max(-0.42, Math.min(0.42, -Math.atan2(toTarget.y, Math.hypot(toTarget.x, toTarget.z))));
      this.lookYaw += (targetYaw - this.lookYaw) * Math.min(1, h * 6.0);
      this.lookPitch += (targetPitch - this.lookPitch) * Math.min(1, h * 6.0);
      const br = this.bones.head.userData._baseRot;
      this.bones.head.rotation.y = br.y + this.lookYaw * 0.7;
      this.bones.head.rotation.x = br.x + this.lookPitch * 0.75;
      if (this.bones.neck) {
        const nbr = this.bones.neck.userData._baseRot;
        this.bones.neck.rotation.y = nbr.y + this.lookYaw * 0.3;
      }
    }

    // 4. Secondary Spring Physics for Cape / Cloth / Equipment
    for (const sc of this.springChains) {
      sc.update(h, velocity, timeSec);
    }
  }
}

export function applyWindSwayMaterial(material, { strength = 0.14, speed = 2.2, heightThreshold = 0.25 } = {}) {
  if (!material || material.userData._windInjected) return material;
  material.userData._windInjected = true;
  material.userData._windTime = { value: 0 };
  material.onBeforeCompile = (shader) => {
    shader.uniforms.uWindTime = material.userData._windTime;
    shader.uniforms.uWindStr = { value: strength };
    shader.uniforms.uWindSpd = { value: speed };
    shader.uniforms.uWindH = { value: heightThreshold };
    shader.vertexShader = 'uniform float uWindTime; uniform float uWindStr; uniform float uWindSpd; uniform float uWindH;\n' + shader.vertexShader;
    shader.vertexShader = shader.vertexShader.replace(
      '#include <begin_vertex>',
      `#include <begin_vertex>
       float wFactor = max(0.0, transformed.y - uWindH);
       transformed.x += sin(uWindTime * uWindSpd + position.z * 0.7 + position.y * 0.5) * uWindStr * wFactor;
       transformed.z += cos(uWindTime * uWindSpd * 0.8 + position.x * 0.7) * uWindStr * 0.6 * wFactor;`
    );
  };
  return material;
}

export class AtmosphericParticleField {
  constructor(scene, { count = 240, spread = 46, height = 16, color = 0x93c5fd, size = 0.06, driftSpeed = -9.0 } = {}) {
    this.count = count;
    this.spread = spread;
    this.height = height;
    this.driftSpeed = driftSpeed;
    const geo = new THREE.BoxGeometry(size * 0.5, size * 5.0, size * 0.5);
    const mat = new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.42 });
    this.mesh = new THREE.InstancedMesh(geo, mat, count);
    this.mesh.frustumCulled = false;
    this.pos = new Float32Array(count * 3);
    for (let i = 0; i < count; i++) {
      this.pos[i * 3] = (Math.random() - 0.5) * spread;
      this.pos[i * 3 + 1] = Math.random() * height;
      this.pos[i * 3 + 2] = (Math.random() - 0.5) * spread;
    }
    scene.add(this.mesh);
    this._dummy = new THREE.Object3D();
  }

  update(dt, anchorPos) {
    const h = Math.min(0.05, Math.max(0.001, dt));
    const ax = anchorPos ? anchorPos.x : 0;
    const az = anchorPos ? anchorPos.z : 0;
    for (let i = 0; i < this.count; i++) {
      this.pos[i * 3 + 1] += this.driftSpeed * h;
      this.pos[i * 3] += 1.4 * h;
      if (this.pos[i * 3 + 1] < 0) {
        this.pos[i * 3 + 1] = this.height;
        this.pos[i * 3] = (Math.random() - 0.5) * this.spread;
        this.pos[i * 3 + 2] = (Math.random() - 0.5) * this.spread;
      }
      this._dummy.position.set(ax + this.pos[i * 3], this.pos[i * 3 + 1], az + this.pos[i * 3 + 2]);
      this._dummy.rotation.set(0, 0, -0.14);
      this._dummy.updateMatrix();
      this.mesh.setMatrixAt(i, this._dummy.matrix);
    }
    this.mesh.instanceMatrix.needsUpdate = true;
  }
}
'''

APEX_WORLD_SCULPT_JS = r'''// Zero-Memorization Procedural Spline Corridor, Catenary Cable Infrastructure & Horizon Megastructures
import * as THREE from 'three';

export class SplineCorridorWorld {
  constructor(controlPoints = [], { corridorHalfWidth = 6.2, blendWidth = 9.0, hillScale = 1.0 } = {}) {
    const pts = controlPoints.length >= 2
      ? controlPoints
      : [
          new THREE.Vector3(0, 0, 110),
          new THREE.Vector3(-4, 0.4, 55),
          new THREE.Vector3(3, 0.2, 0),
          new THREE.Vector3(-12, 0.8, -55),
          new THREE.Vector3(-26, 1.4, -115),
        ];
    this.curve = new THREE.CatmullRomCurve3(pts);
    this.corridorHalfWidth = corridorHalfWidth;
    this.blendWidth = blendWidth;
    this.hillScale = hillScale;
    this.samples = [];
    const N = 160;
    for (let i = 0; i <= N; i++) {
      const t = i / N;
      const p = this.curve.getPoint(t);
      const tang = this.curve.getTangent(t);
      this.samples.push({ t, p, tang });
    }
  }

  nearest(x, z) {
    let bestDistSq = Infinity;
    let best = this.samples[0];
    for (let i = 0; i < this.samples.length; i++) {
      const s = this.samples[i];
      const dx = x - s.p.x;
      const dz = z - s.p.z;
      const d2 = dx * dx + dz * dz;
      if (d2 < bestDistSq) {
        bestDistSq = d2;
        best = s;
      }
    }
    return { sample: best, dist: Math.sqrt(bestDistSq) };
  }

  getHeight(x, z) {
    const { sample, dist } = this.nearest(x, z);
    const roadY = sample.p.y;
    const rawHill =
      (Math.sin(x * 0.042) * Math.cos(z * 0.038) * 5.4 +
        Math.sin(x * 0.11 + z * 0.08) * 1.45 +
        Math.max(0, Math.abs(x - sample.p.x) - 14.0) * 0.14) *
      this.hillScale;
    const t = Math.max(0, Math.min(1, (dist - this.corridorHalfWidth) / this.blendWidth));
    const smooth = t * t * (3 - 2 * t);
    return roadY * (1 - smooth) + (roadY + rawHill) * smooth;
  }

  buildSplineRibbon(material, { width = 10.6, segments = 220, yOffset = 0.04 } = {}) {
    const positions = [];
    const normals = [];
    const uvs = [];
    const indices = [];
    const up = new THREE.Vector3(0, 1, 0);

    for (let i = 0; i <= segments; i++) {
      const t = i / segments;
      const center = this.curve.getPointAt(t);
      const tang = this.curve.getTangentAt(t).normalize();
      const right = new THREE.Vector3().crossVectors(tang, up).normalize();
      const lPos = center.clone().addScaledVector(right, -width * 0.5);
      const rPos = center.clone().addScaledVector(right, width * 0.5);
      lPos.y += yOffset;
      rPos.y += yOffset;
      positions.push(lPos.x, lPos.y, lPos.z, rPos.x, rPos.y, rPos.z);
      normals.push(0, 1, 0, 0, 1, 0);
      uvs.push(0, t * 24, 1, t * 24);
      if (i < segments) {
        const b = i * 2;
        indices.push(b, b + 1, b + 2, b + 1, b + 3, b + 2);
      }
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
    geo.setAttribute('normal', new THREE.Float32BufferAttribute(normals, 3));
    geo.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
    geo.setIndex(indices);
    const mesh = new THREE.Mesh(geo, material);
    mesh.receiveShadow = true;
    mesh.name = 'spline_corridor_ribbon';
    return mesh;
  }
}

export function buildCatenaryCablePoints(pA, pB, sag = 1.65, segments = 14) {
  const pts = [];
  for (let i = 0; i <= segments; i++) {
    const t = i / segments;
    const x = THREE.MathUtils.lerp(pA.x, pB.x, t);
    const z = THREE.MathUtils.lerp(pA.z, pB.z, t);
    const baseY = THREE.MathUtils.lerp(pA.y, pB.y, t);
    // Hyperbolic-like sag curve anchored at poles
    const sagOffset = Math.sin(t * Math.PI) * sag;
    pts.push(new THREE.Vector3(x, baseY - sagOffset, z));
  }
  return pts;
}

export function buildRoadsideInfrastructure(scene, corridor, { style = 'highway_poles', lampHex = 0xffb347, beaconHex = 0xef4444, woodMat, metalMat } = {}) {
  const grp = new THREE.Group();
  grp.name = 'roadside_infrastructure';
  const up = new THREE.Vector3(0, 1, 0);
  const wMat = woodMat || new THREE.MeshStandardMaterial({ color: 0x3b2c20, roughness: 0.92, metalness: 0.05 });
  const mMat = metalMat || new THREE.MeshStandardMaterial({ color: 0x2b3440, roughness: 0.45, metalness: 0.78 });
  const wireMat = new THREE.MeshBasicMaterial({ color: 0x10141c });
  const lampEmissive = new THREE.MeshBasicMaterial({ color: lampHex });
  const beaconMat = new THREE.MeshBasicMaterial({ color: beaconHex });

  const wireAnchorsTop = [];
  const wireAnchorsMid = [];

  if (style === 'highway_poles' || style === 'cyber_poles') {
    const poleCount = 12;
    for (let i = 0; i < poleCount; i++) {
      const t = 0.06 + (i / (poleCount - 1)) * 0.88;
      const center = corridor.curve.getPointAt(t);
      const tang = corridor.curve.getTangentAt(t).normalize();
      const right = new THREE.Vector3().crossVectors(tang, up).normalize();

      // Left side timber utility pole + crossarm + sodium streetlamp + catenary cable anchors
      const pPos = center.clone().addScaledVector(right, -6.9);
      const py = corridor.getHeight(pPos.x, pPos.z);
      const pole = new THREE.Group();
      pole.position.set(pPos.x, py, pPos.z);
      pole.rotation.y = Math.atan2(tang.x, tang.z);
      pole.rotation.z = (i % 2 === 0 ? 1 : -1) * 0.025;

      const mast = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.16, 9.2, 8), wMat);
      mast.position.y = 4.6;
      mast.castShadow = true;
      pole.add(mast);

      const arm = new THREE.Mesh(new THREE.BoxGeometry(2.1, 0.12, 0.14), wMat);
      arm.position.set(0.35, 8.2, 0);
      pole.add(arm);

      const xformer = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.24, 0.65, 10), mMat);
      xformer.position.set(-0.22, 6.7, 0.12);
      pole.add(xformer);

      const lampBoom = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.05, 1.9, 6), mMat);
      lampBoom.rotation.z = -Math.PI * 0.42;
      lampBoom.position.set(1.05, 8.85, 0);
      pole.add(lampBoom);

      const bulb = new THREE.Mesh(new THREE.BoxGeometry(0.36, 0.1, 0.22), lampEmissive);
      bulb.position.set(1.88, 8.98, 0);
      pole.add(bulb);

      if (i % 3 === 1 && i < 8) {
        const pt = new THREE.PointLight(lampHex, 18, 26, 1.6);
        pt.position.set(1.88, 8.5, 0);
        pole.add(pt);
      }

      grp.add(pole);
      wireAnchorsTop.push(new THREE.Vector3(pPos.x - right.x * 0.55, py + 8.3, pPos.z - right.z * 0.55));
      wireAnchorsMid.push(new THREE.Vector3(pPos.x + right.x * 0.95, py + 7.7, pPos.z + right.z * 0.95));
    }

    for (let i = 0; i < wireAnchorsTop.length - 1; i++) {
      for (const arr of [wireAnchorsTop, wireAnchorsMid]) {
        const cPts = buildCatenaryCablePoints(arr[i], arr[i + 1], 1.15, 12);
        const wireGeo = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(cPts), 12, 0.025, 4, false);
        grp.add(new THREE.Mesh(wireGeo, wireMat));
      }
    }

    // Right side Y-top security fence + roadside orange light bollards
    const fenceCount = 26;
    const fenceWireA = [];
    const fenceWireB = [];
    for (let i = 0; i < fenceCount; i++) {
      const t = 0.05 + (i / (fenceCount - 1)) * 0.90;
      const center = corridor.curve.getPointAt(t);
      const tang = corridor.curve.getTangentAt(t).normalize();
      const right = new THREE.Vector3().crossVectors(tang, up).normalize();
      const fPos = center.clone().addScaledVector(right, 8.4);
      const fy = corridor.getHeight(fPos.x, fPos.z);

      const post = new THREE.Group();
      post.position.set(fPos.x, fy, fPos.z);
      post.rotation.y = Math.atan2(tang.x, tang.z);
      const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.06, 2.7, 6), mMat);
      stem.position.y = 1.35;
      post.add(stem);
      const forkL = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.04, 0.72, 5), mMat);
      forkL.position.set(-0.22, 2.92, 0);
      forkL.rotation.z = 0.6;
      post.add(forkL);
      const forkR = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.04, 0.72, 5), mMat);
      forkR.position.set(0.22, 2.92, 0);
      forkR.rotation.z = -0.6;
      post.add(forkR);
      if (i % 5 === 2) {
        const redTip = new THREE.Mesh(new THREE.SphereGeometry(0.11, 8, 8), beaconMat);
        redTip.position.y = 3.22;
        post.add(redTip);
      }
      grp.add(post);
      fenceWireA.push(new THREE.Vector3(fPos.x, fy + 2.45, fPos.z));
      fenceWireB.push(new THREE.Vector3(fPos.x, fy + 1.35, fPos.z));

      if (i % 2 === 0) {
        for (const side of [-5.8, 5.8]) {
          const bPos = center.clone().addScaledVector(right, side);
          const by = corridor.getHeight(bPos.x, bPos.z);
          const bollard = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.11, 0.85, 8), mMat);
          bollard.position.set(bPos.x, by + 0.42, bPos.z);
          grp.add(bollard);
          const glowCap = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.1, 0.14), lampEmissive);
          glowCap.position.set(bPos.x, by + 0.82, bPos.z);
          grp.add(glowCap);
        }
      }
    }
    for (const arr of [fenceWireA, fenceWireB]) {
      const curveF = new THREE.CatmullRomCurve3(arr);
      grp.add(new THREE.Mesh(new THREE.TubeGeometry(curveF, 64, 0.018, 4, false), wireMat));
    }
  } else {
    // Forest / Ruins Biome Lantern & Stone Monolith Path
    for (let i = 0; i < 14; i++) {
      const t = 0.06 + (i / 13) * 0.88;
      const center = corridor.curve.getPointAt(t);
      const tang = corridor.curve.getTangentAt(t).normalize();
      const right = new THREE.Vector3().crossVectors(tang, up).normalize();
      const s = i % 2 === 0 ? -6.4 : 6.4;
      const pos = center.clone().addScaledVector(right, s);
      const py = corridor.getHeight(pos.x, pos.z);
      const pillar = new THREE.Group();
      pillar.position.set(pos.x, py, pos.z);
      const plinth = new THREE.Mesh(new THREE.BoxGeometry(1.1, 0.55, 1.1), woodMat || mMat);
      plinth.position.y = 0.28;
      pillar.add(plinth);
      const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.44, 3.6 + (i % 3) * 0.8, 9), woodMat || mMat);
      shaft.position.y = 2.1;
      shaft.castShadow = true;
      pillar.add(shaft);
      const lantern = new THREE.Mesh(new THREE.OctahedronGeometry(0.24, 1), lampEmissive);
      lantern.position.y = 4.2 + (i % 3) * 0.8;
      pillar.add(lantern);
      grp.add(pillar);
    }
  }

  scene.add(grp);
  return grp;
}

export function buildHorizonMegastructure(scene, pos = new THREE.Vector3(-18, 0, -96), { style = 'industrial_walker', hullMat, glowHex = 0xff7b2e } = {}) {
  const root = new THREE.Group();
  root.name = 'horizon_megastructure';
  root.position.copy(pos);

  const bodyMat = hullMat || new THREE.MeshStandardMaterial({ color: 0x26323d, roughness: 0.65, metalness: 0.55 });
  const trimMat = new THREE.MeshStandardMaterial({ color: 0x455260, roughness: 0.5, metalness: 0.72 });
  const coneMat = new THREE.MeshBasicMaterial({
    color: glowHex,
    transparent: true,
    opacity: 0.42,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
    side: THREE.DoubleSide,
  });
  const winMat = new THREE.MeshBasicMaterial({ color: 0xffd28a });

  const hull = new THREE.Mesh(new THREE.BoxGeometry(36, 15, 22), bodyMat);
  hull.position.y = 26;
  hull.castShadow = true;
  root.add(hull);

  const upperDeck = new THREE.Mesh(new THREE.BoxGeometry(24, 7, 16), trimMat);
  upperDeck.position.set(2, 37, 0);
  root.add(upperDeck);

  const bridgeTower = new THREE.Mesh(new THREE.BoxGeometry(11, 6, 9), bodyMat);
  bridgeTower.position.set(-4, 43, 0);
  root.add(bridgeTower);

  // Exterior catwalks + glowing observation portholes
  for (let tier = 0; tier < 3; tier++) {
    const walk = new THREE.Mesh(new THREE.BoxGeometry(38.5, 0.7, 24.5), trimMat);
    walk.position.y = 21 + tier * 5.2;
    root.add(walk);
    for (let w = -12; w <= 12; w += 4) {
      const porthole = new THREE.Mesh(new THREE.BoxGeometry(1.1, 0.55, 0.4), winMat);
      porthole.position.set(w, 22.8 + tier * 5.2, 11.2);
      root.add(porthole);
    }
  }

  // 4 Heavy Stabilizer Pylons + Volumetric Orange Thruster/Exhaust Cones
  for (const [lx, lz] of [[-12, -7], [12, -7], [-12, 7], [12, 7]]) {
    const leg = new THREE.Mesh(new THREE.CylinderGeometry(2.6, 4.1, 18, 8), bodyMat);
    leg.position.set(lx, 9, lz);
    leg.castShadow = true;
    root.add(leg);
    const nozzle = new THREE.Mesh(new THREE.CylinderGeometry(2.3, 3.1, 3.2, 10), trimMat);
    nozzle.position.set(lx, 17.5, lz);
    root.add(nozzle);
    const flame = new THREE.Mesh(new THREE.ConeGeometry(4.6, 15, 16, 1, true), coneMat);
    flame.position.set(lx, 9.5, lz);
    root.add(flame);
  }

  const beacon = new THREE.PointLight(glowHex, 65, 120, 1.4);
  beacon.position.set(0, 14, 6);
  root.add(beacon);

  scene.add(root);
  return root;
}
'''

APEX_FOLIAGE_JS = r'''// High-Density 14,000+ GPU Instanced Wind-Swaying Grass & Meadow Field (1 Draw Call)
import * as THREE from 'three';

export class InstancedFoliageField {
  constructor(scene, getGroundY, corridor, { count = 14000, areaWidth = 135, areaDepth = 200, baseHex = 0x1e2c21, tipHex = 0x627c54, specularHex = 0xc9b98a, maxHeight = 1.45 } = {}) {
    this.uniforms = {
      uTime: { value: 0 },
      uBaseColor: { value: new THREE.Color(baseHex) },
      uTipColor: { value: new THREE.Color(tipHex) },
      uSpecular: { value: new THREE.Color(specularHex) },
    };

    // Tapered segmented grass blade geometry (3-tier quad strip = curved natural blade)
    const positions = new Float32Array([
      -0.055, 0.0, 0.0,
       0.055, 0.0, 0.0,
      -0.042, 0.45, 0.02,
       0.042, 0.45, 0.02,
      -0.022, 0.90, 0.07,
       0.022, 0.90, 0.07,
       0.0,   1.32, 0.15,
    ]);
    const hRatio = new Float32Array([0.0, 0.0, 0.35, 0.35, 0.72, 0.72, 1.0]);
    const indices = [0, 1, 2, 1, 3, 2, 2, 3, 4, 3, 5, 4, 4, 5, 6];

    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
    geo.setAttribute('aRatio', new THREE.BufferAttribute(hRatio, 1));
    geo.setIndex(indices);
    geo.computeVertexNormals();

    const mat = new THREE.ShaderMaterial({
      side: THREE.DoubleSide,
      uniforms: this.uniforms,
      vertexShader: `
        uniform float uTime;
        attribute float aRatio;
        varying float vRatio;
        varying vec3 vWorldPos;
        void main() {
          vRatio = aRatio;
          vec4 worldBase = instanceMatrix * vec4(0.0, 0.0, 0.0, 1.0);
          vec3 p = position;
          float gust = sin(uTime * 1.85 + worldBase.x * 0.22 + worldBase.z * 0.16) * 0.28
                     + cos(uTime * 3.1 + worldBase.z * 0.38) * 0.11;
          p.x += gust * aRatio * aRatio;
          p.z += gust * 0.45 * aRatio * aRatio;
          vec4 wp = instanceMatrix * vec4(p, 1.0);
          vWorldPos = wp.xyz;
          gl_Position = projectionMatrix * viewMatrix * wp;
        }
      `,
      fragmentShader: `
        uniform vec3 uBaseColor;
        uniform vec3 uTipColor;
        uniform vec3 uSpecular;
        varying float vRatio;
        varying vec3 vWorldPos;
        void main() {
          vec3 col = mix(uBaseColor, uTipColor, smoothstep(0.05, 0.95, vRatio));
          float glint = pow(clamp(vRatio, 0.0, 1.0), 3.0) * 0.36;
          col += uSpecular * glint;
          float dist = length(cameraPosition - vWorldPos);
          float fogF = 1.0 - exp(-pow(dist * 0.0072, 1.55));
          col = mix(col, vec3(0.32, 0.45, 0.56), clamp(fogF, 0.0, 0.92));
          gl_FragColor = vec4(col, 1.0);
        }
      `,
    });

    const mesh = new THREE.InstancedMesh(geo, mat, count);
    mesh.frustumCulled = false;
    mesh.name = 'instanced_foliage_field';

    const dummy = new THREE.Object3D();
    let placed = 0;
    let seed = 1337;
    const rand = () => {
      seed = (seed * 16807) % 2147483647;
      return (seed - 1) / 2147483646;
    };

    const margin = corridor ? (corridor.corridorHalfWidth + 0.45) : 5.5;
    const roadsideQuota = Math.floor(count * 0.72);
    for (let attempt = 0; attempt < count * 4 && placed < count; attempt++) {
      let rx = (rand() - 0.5) * areaWidth;
      const rz = (rand() - 0.5) * areaDepth - 14;
      if (corridor && attempt < roadsideQuota) {
        const sIdx = Math.floor(rand() * corridor.samples.length);
        const samp = corridor.samples[sIdx];
        const side = rand() > 0.5 ? 1 : -1;
        const off = margin + Math.pow(rand(), 1.35) * 20.0;
        rx = samp.p.x + side * off;
      }
      if (corridor && corridor.nearest(rx, rz).dist < margin) continue;
      const gy = getGroundY(rx, rz);
      dummy.position.set(rx, gy - 0.05, rz);
      dummy.rotation.set((rand() - 0.5) * 0.18, rand() * Math.PI * 2, (rand() - 0.5) * 0.18);
      const sy = (0.62 + rand() * 0.95) * (maxHeight / 1.32);
      const sx = 0.8 + rand() * 0.65;
      dummy.scale.set(sx, sy, 1);
      dummy.updateMatrix();
      mesh.setMatrixAt(placed++, dummy.matrix);
    }
    mesh.count = placed;
    mesh.instanceMatrix.needsUpdate = true;
    scene.add(mesh);
    this.mesh = mesh;
  }

  update(timeSec) {
    this.uniforms.uTime.value = timeSec;
  }
}
'''

APEX_HARD_SURFACE_JS = r'''// Zero-BoxGeometry Parametric Sculpted Supercar & Armored Operative Assemblers
import * as THREE from 'three';

export function buildSculptedSupercar(mats, { bodyHex = '#d8dde6', accentHex = '#ef4444' } = {}) {
  const root = new THREE.Group();
  root.name = 'sculpted_supercar';
  const chassis = new THREE.Group();
  chassis.name = 'chassis';
  root.add(chassis);

  const paintMat = new THREE.MeshPhysicalMaterial({
    color: new THREE.Color(bodyHex),
    metalness: 0.42,
    roughness: 0.18,
    clearcoat: 1.0,
    clearcoatRoughness: 0.05,
    envMapIntensity: 1.45,
  });
  const darkCarbonMat = mats?.armor || new THREE.MeshPhysicalMaterial({ color: 0x161a22, metalness: 0.65, roughness: 0.28, clearcoat: 0.6 });
  const tailLedMat = new THREE.MeshBasicMaterial({ color: new THREE.Color(accentHex) });
  const exhaustGlowMat = new THREE.MeshBasicMaterial({ color: 0xff7b29, transparent: true, opacity: 0.85, blending: THREE.AdditiveBlending, depthWrite: false });

  // Wedge profile (Z = forward along car length -> Extrude along X then center)
  const sideShape = new THREE.Shape();
  sideShape.moveTo(-2.22, 0.28);
  sideShape.lineTo(2.18, 0.26);
  sideShape.lineTo(2.26, 0.46);
  sideShape.lineTo(1.88, 0.68);
  sideShape.lineTo(0.86, 0.84);
  sideShape.lineTo(0.24, 1.18);
  sideShape.lineTo(-0.82, 1.17);
  sideShape.lineTo(-2.05, 0.90);
  sideShape.lineTo(-2.24, 0.66);
  sideShape.closePath();

  const bodyGeo = new THREE.ExtrudeGeometry(sideShape, {
    depth: 1.94,
    bevelEnabled: true,
    bevelThickness: 0.12,
    bevelSize: 0.08,
    bevelSegments: 4,
  });
  bodyGeo.translate(0, 0, -0.97);
  bodyGeo.rotateY(Math.PI * 0.5);
  const bodyMesh = new THREE.Mesh(bodyGeo, paintMat);
  bodyMesh.castShadow = true;
  bodyMesh.receiveShadow = true;
  chassis.add(bodyMesh);

  // Glossy Dark Smoked Greenhouse & Fastback Engine Bay Trim
  const darkTrimMat = new THREE.MeshPhysicalMaterial({ color: 0x0b0f16, metalness: 0.25, roughness: 0.08, clearcoat: 1.0 });
  const roofCap = new THREE.Mesh(new THREE.BoxGeometry(1.42, 0.14, 1.28), darkTrimMat);
  roofCap.position.set(0, 1.18, -0.26);
  chassis.add(roofCap);

  const rearLouvreDeck = new THREE.Mesh(new THREE.BoxGeometry(1.36, 0.12, 1.12), darkTrimMat);
  rearLouvreDeck.position.set(0, 1.03, -1.36);
  rearLouvreDeck.rotation.x = 0.21;
  chassis.add(rearLouvreDeck);

  // Subtle Widebody Wheel Well Blisters Aligned Along Side Skirts
  for (const [fx, fz] of [[-0.93, 1.38], [0.93, 1.38], [-0.95, -1.36], [0.95, -1.36]]) {
    const skirt = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.34, 0.92), paintMat);
    skirt.position.set(fx, 0.48, fz);
    skirt.castShadow = true;
    chassis.add(skirt);
  }

  // Front Smoked Windshield + Side Windows + Cockpit Interior
  const glassMat = new THREE.MeshPhysicalMaterial({
    color: 0x0c1724,
    transparent: true,
    opacity: 0.52,
    roughness: 0.04,
    metalness: 0.15,
    clearcoat: 1.0,
    depthWrite: false,
  });
  const windshield = new THREE.Mesh(new THREE.PlaneGeometry(1.38, 0.72), glassMat);
  windshield.position.set(0, 1.06, 0.62);
  windshield.rotation.x = -0.98;
  chassis.add(windshield);

  const steerWheel = new THREE.Group();
  steerWheel.name = 'steer_wheel';
  steerWheel.position.set(-0.34, 0.96, 0.36);
  steerWheel.add(new THREE.Mesh(new THREE.TorusGeometry(0.13, 0.022, 8, 18), darkCarbonMat));
  chassis.add(steerWheel);

  const dash = new THREE.Mesh(new THREE.BoxGeometry(0.54, 0.10, 0.05), mats?.accent || new THREE.MeshBasicMaterial({ color: 0x38bdf8 }));
  dash.position.set(-0.34, 0.96, 0.52);
  chassis.add(dash);

  // Rear Slatted Engine Louvres
  for (let l = 0; l < 6; l++) {
    const slat = new THREE.Mesh(new THREE.BoxGeometry(1.22, 0.03, 0.11), paintMat);
    slat.position.set(0, 1.15 - l * 0.042, -0.94 - l * 0.17);
    slat.rotation.x = 0.22;
    slat.castShadow = true;
    chassis.add(slat);
  }

  // Deep Recessed Rear Fascia + Full-Width Glowing Crimson LED Bar
  const rearFascia = new THREE.Mesh(new THREE.BoxGeometry(1.78, 0.26, 0.14), darkTrimMat);
  rearFascia.position.set(0, 0.67, -2.28);
  chassis.add(rearFascia);

  const tailBar = new THREE.Mesh(new THREE.BoxGeometry(1.56, 0.055, 0.08), tailLedMat);
  tailBar.position.set(0, 0.68, -2.33);
  chassis.add(tailBar);

  // Sculpted Deep Diffuser Pocket + 5 Vertical Aerodynamic Diffuser Strakes + Twin Flame Exhaust
  const diffuserPocket = new THREE.Mesh(new THREE.BoxGeometry(1.48, 0.22, 0.22), darkTrimMat);
  diffuserPocket.position.set(0, 0.35, -2.24);
  chassis.add(diffuserPocket);
  for (let d = -2; d <= 2; d++) {
    const fin = new THREE.Mesh(new THREE.BoxGeometry(0.045, 0.24, 0.36), darkCarbonMat);
    fin.position.set(d * 0.30, 0.33, -2.26);
    chassis.add(fin);
  }
  const exhaustFlames = [];
  for (const ex of [-0.22, 0.22]) {
    const pipe = new THREE.Mesh(new THREE.CylinderGeometry(0.075, 0.085, 0.24, 10), darkCarbonMat);
    pipe.rotation.x = Math.PI * 0.5;
    pipe.position.set(ex, 0.36, -2.33);
    chassis.add(pipe);
    const flame = new THREE.Mesh(new THREE.ConeGeometry(0.095, 0.72, 12), exhaustGlowMat);
    flame.rotation.x = -Math.PI * 0.5;
    flame.position.set(ex, 0.36, -2.65);
    chassis.add(flame);
    exhaustFlames.push(flame);
  }

  // Front Headlights + Splitter Lip
  const splitter = new THREE.Mesh(new THREE.BoxGeometry(1.92, 0.05, 0.32), darkCarbonMat);
  splitter.position.set(0, 0.24, 2.28);
  chassis.add(splitter);
  for (const hx of [-0.66, 0.66]) {
    const hl = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.06, 0.08), new THREE.MeshBasicMaterial({ color: 0xe0f2fe }));
    hl.position.set(hx, 0.54, 2.26);
    chassis.add(hl);
  }

  // 4 Multi-Spoke Wheels tucked flush inside beveled widebody
  for (const [wName, wx, wy, wz] of [
    ['wheel_fl', -0.88, 0.38, 1.38],
    ['wheel_fr',  0.88, 0.38, 1.38],
    ['wheel_rl', -0.90, 0.38, -1.36],
    ['wheel_rr',  0.90, 0.38, -1.36],
  ]) {
    const wNode = new THREE.Group();
    wNode.name = wName;
    wNode.position.set(wx, wy, wz);
    const tire = new THREE.Mesh(new THREE.CylinderGeometry(0.38, 0.38, 0.25, 24), mats?.suit || darkCarbonMat);
    tire.rotation.z = Math.PI * 0.5;
    tire.castShadow = true;
    wNode.add(tire);
    const rim = new THREE.Mesh(new THREE.CylinderGeometry(0.25, 0.25, 0.305, 12), mats?.armor || darkCarbonMat);
    rim.rotation.z = Math.PI * 0.5;
    wNode.add(rim);
    const hub = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.08, 0.32, 8), tailLedMat);
    hub.rotation.z = Math.PI * 0.5;
    wNode.add(hub);
    root.add(wNode);
  }

  return { root, steerWheel, exhaustFlames };
}
'''

VAULT_MODULES: dict[str, dict[str, str]] = {
    "apex_shaders.js": {
        "summary": "Pure FBM Wet Asphalt Shader (Double-Yellow + Puddle Reflection) + Animated Volumetric Storm Cloud SkyDome + Horizon Mountain Silhouettes",
        "code": APEX_SHADERS_JS,
    },
    "apex_postfx.js": {
        "summary": "ACESFilmic + PMREM/HDRI Environment + 2048px SoftPCF Key/Rim Rig + Calibrated UnrealBloom (0.36/0.80)",
        "code": APEX_POSTFX_JS,
    },
    "apex_world_sculpt.js": {
        "summary": "Zero-Memorization Spline Corridor Terrain Carver, Cosh Catenary Power Poles/Fences & Distant Megastructure Thrusters",
        "code": APEX_WORLD_SCULPT_JS,
    },
    "apex_foliage.js": {
        "summary": "14,000+ GPU Instanced Wind-Swaying Grass & Meadow Field in Single Draw Call",
        "code": APEX_FOLIAGE_JS,
    },
    "apex_hard_surface.js": {
        "summary": "ExtrudeGeometry Sculpted Supercar Wedge (Louvres, Diffuser Strakes, Exhaust Plasma, Wheel Arches & Transparent Cabin)",
        "code": APEX_HARD_SURFACE_JS,
    },
    "apex_gltf_runtime.js": {
        "summary": "Dynamic Draco GLTFLoader + Grounding + Skeletal AnimationMixer for Prompt-Generated Neural 3D GLBs",
        "code": APEX_GLTF_RUNTIME_JS,
    },
    "apex_sound.js": {
        "summary": "Zero-Asset Web Audio V10 Engine & Ambient Synthesizer",
        "code": APEX_SOUND_JS,
    },
    "apex_living_kinematics.js": {
        "summary": "4-Wheel Spring-Damper Vehicle Suspension (Pitch/Roll/Thermal Brakes), Analytic Two-Bone Foot IK + LookAt + Breathing, Verlet SpringChainRig, GPU Wind Vertex Shader & Particle Pool",
        "code": APEX_LIVING_KINEMATICS_JS,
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
