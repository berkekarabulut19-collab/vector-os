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
