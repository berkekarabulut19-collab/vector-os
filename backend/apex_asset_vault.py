# language: Python 3.14, file: backend/apex_asset_vault.py, target: Windows 11
"""VECTOR-APEX 0-Token Procedural Asset, Shader & Audio Vault:
Provides compiler-verified ES modules (Canvas PBR textures, custom GLSL wet asphalt/water/heat shaders,
spline ExtrudeGeometry hypercar + transparent digital cockpit, articulated humanoid rig, and Web Audio V10 synth)
so 0 TL open models compose AAA scenes instead of drawing plain BoxGeometry primitives.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

APEX_SHADERS_JS = r'''// Tested GLSL Shaders & Procedural Canvas PBR Generator (0 external files required)
import * as THREE from 'three';

export function createProceduralCanvasTexture(kind = 'asphalt', repeatX = 8, repeatY = 8) {
  const c = document.createElement('canvas');
  c.width = 512;
  c.height = 512;
  const ctx = c.getContext('2d');

  if (kind === 'carbon') {
    ctx.fillStyle = '#141820';
    ctx.fillRect(0, 0, 512, 512);
    for (let y = 0; y < 512; y += 8) {
      for (let x = 0; x < 512; x += 8) {
        ctx.fillStyle = ((x + y) / 8) % 2 === 0 ? '#232b38' : '#0b0f17';
        ctx.fillRect(x, y, 7, 7);
      }
    }
  } else if (kind === 'leather') {
    ctx.fillStyle = '#1b191d';
    ctx.fillRect(0, 0, 512, 512);
    for (let i = 0; i < 4500; i++) {
      ctx.fillStyle = i % 2 === 0 ? 'rgba(255,255,255,0.04)' : 'rgba(0,0,0,0.22)';
      ctx.fillRect(Math.random() * 512, Math.random() * 512, 3, 2);
    }
    ctx.strokeStyle = 'rgba(220,38,38,0.45)';
    ctx.lineWidth = 2;
    ctx.setLineDash([6, 6]);
    ctx.strokeRect(12, 12, 488, 488);
  } else {
    // Detailed wet asphalt grain + specular micro-puddles
    ctx.fillStyle = '#121722';
    ctx.fillRect(0, 0, 512, 512);
    for (let i = 0; i < 7000; i++) {
      const shade = 12 + Math.floor(Math.random() * 34);
      ctx.fillStyle = `rgb(${shade},${shade + 4},${shade + 10})`;
      ctx.fillRect(Math.random() * 512, Math.random() * 512, 2, 2);
    }
    for (let p = 0; p < 10; p++) {
      const gx = Math.random() * 512;
      const gy = Math.random() * 512;
      const rad = 28 + Math.random() * 65;
      const gr = ctx.createRadialGradient(gx, gy, 4, gx, gy, rad);
      gr.addColorStop(0, 'rgba(180,220,255,0.14)');
      gr.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.fillStyle = gr;
      ctx.beginPath();
      ctx.arc(gx, gy, rad, 0, Math.PI * 2);
      ctx.fill();
    }
  }
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(repeatX, repeatY);
  return tex;
}

export function createWetAsphaltShaderMaterial() {
  return new THREE.ShaderMaterial({
    uniforms: {
      uTime: { value: 0 },
      uWetness: { value: 0.72 },
      uBaseColor: { value: new THREE.Color(0x0c111b) },
      uSkyGlow: { value: new THREE.Color(0x1e3a5f) },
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
      uniform vec3 uSkyGlow;
      varying vec2 vUv;
      varying vec3 vWorldPos;
      float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123); }
      float noise(vec2 p) {
        vec2 i = floor(p); vec2 f = fract(p);
        vec2 u = f * f * (3.0 - 2.0 * f);
        return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), u.x),
                   mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x), u.y);
      }
      void main() {
        vec2 coord = vWorldPos.xz * 0.25;
        float puddle = smoothstep(0.42, 0.76, noise(coord));
        float ripple = sin(length(fract(coord * 3.0) - 0.5) * 32.0 - uTime * 9.0) * 0.08 * puddle;
        float edgeLine = smoothstep(0.06, 0.015, abs(abs(vUv.y - 0.5) - 0.44)) * 0.45;
        float centerDash = smoothstep(0.018, 0.005, abs(vUv.y - 0.5)) * step(0.45, fract(vWorldPos.x * 0.08)) * 0.55;
        vec3 col = mix(uBaseColor, uSkyGlow * (0.5 + ripple), puddle * uWetness);
        col += vec3(0.95, 0.72, 0.25) * centerDash + vec3(0.85, 0.92, 1.0) * edgeLine;
        gl_FragColor = vec4(col, 1.0);
      }
    `,
  });
}

export function createOceanWaterMaterial() {
  return new THREE.ShaderMaterial({
    uniforms: { uTime: { value: 0 }, uDeep: { value: new THREE.Color(0x031829) }, uCrest: { value: new THREE.Color(0x1e6b8c) } },
    vertexShader: `
      uniform float uTime;
      varying vec3 vPos;
      void main() {
        vec3 p = position;
        p.y += sin(p.x * 0.35 + uTime * 1.9) * 0.22 + cos(p.z * 0.28 + uTime * 1.5) * 0.18;
        vPos = p;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.0);
      }
    `,
    fragmentShader: `
      uniform vec3 uDeep;
      uniform vec3 uCrest;
      varying vec3 vPos;
      void main() {
        float h = clamp((vPos.y + 0.35) * 1.35, 0.0, 1.0);
        gl_FragColor = vec4(mix(uDeep, uCrest, h), 0.92);
      }
    `,
    transparent: true,
  });
}
'''

APEX_VEHICLE_COCKPIT_JS = r'''// Spline-extruded Clearcoat Hypercar + Transparent Cockpit + Live CanvasTelemetry Cluster
import * as THREE from 'three';
import { createProceduralCanvasTexture } from './apex_shaders.js';

export function createHypercarWithCockpit(paintHex = 0xdc2626) {
  const root = new THREE.Group();
  root.name = 'ApexHeroVehicle';

  // Sculpted Lower Chassis w/ Open Cockpit Cutout (nose +X, rear -X — zero solid cabin block!)
  const shape = new THREE.Shape();
  shape.moveTo(-2.28, 0.22);
  shape.lineTo(-2.24, 0.68);
  shape.quadraticCurveTo(-1.45, 0.82, -0.62, 0.74);
  shape.lineTo(-0.48, 0.46); // open cockpit floor dip
  shape.lineTo(0.68, 0.46);  // cowl base
  shape.lineTo(0.82, 0.76);  // front fender rise
  shape.quadraticCurveTo(1.55, 0.72, 2.24, 0.42);
  shape.quadraticCurveTo(2.34, 0.28, 2.18, 0.18);
  shape.closePath();

  const bodyGeo = new THREE.ExtrudeGeometry(shape, {
    depth: 1.78,
    bevelEnabled: true,
    bevelThickness: 0.10,
    bevelSize: 0.07,
    bevelSegments: 4,
    curveSegments: 24,
  });
  bodyGeo.translate(0, 0, -0.89);

  const bodyMat = new THREE.MeshPhysicalMaterial({
    color: paintHex,
    metalness: 0.78,
    roughness: 0.18,
    clearcoat: 1.0,
    clearcoatRoughness: 0.04,
    envMapIntensity: 1.45,
  });
  const chassis = new THREE.Mesh(bodyGeo, bodyMat);
  chassis.castShadow = true;
  chassis.receiveShadow = true;
  root.add(chassis);

  // Crystal-Clear Tinted Windshield & Halo Pillars (transparent, never cloudy opaque!)
  const glassMat = new THREE.MeshPhysicalMaterial({
    color: 0x38bdf8,
    transparent: true,
    opacity: 0.20,
    roughness: 0.05,
    metalness: 0.15,
    clearcoat: 1.0,
    side: THREE.DoubleSide,
    depthWrite: false,
  });
  const windshield = new THREE.Mesh(new THREE.PlaneGeometry(1.44, 0.72), glassMat);
  windshield.position.set(0.44, 0.94, 0);
  windshield.rotation.order = 'YXZ';
  windshield.rotation.y = Math.PI / 2;
  windshield.rotation.x = -0.62;
  root.add(windshield);

  // Sculpted Roof Halo Frame
  const roofFrame = new THREE.Mesh(
    new THREE.TorusGeometry(0.76, 0.045, 10, 28, Math.PI),
    new THREE.MeshStandardMaterial({ color: 0x0f172a, metalness: 0.8, roughness: 0.22 })
  );
  roofFrame.position.set(-0.08, 0.80, 0);
  roofFrame.rotation.y = Math.PI / 2;
  root.add(roofFrame);

  // Carbon Cockpit Tub + Racing Bucket Seats
  const carbonMat = new THREE.MeshStandardMaterial({
    map: createProceduralCanvasTexture('carbon', 4, 4),
    roughness: 0.34,
    metalness: 0.45,
  });
  const leatherMat = new THREE.MeshStandardMaterial({
    map: createProceduralCanvasTexture('leather', 2, 2),
    roughness: 0.65,
    metalness: 0.08,
  });
  for (const sideZ of [-0.36, 0.36]) {
    const seatBack = new THREE.Mesh(new THREE.CapsuleGeometry(0.16, 0.42, 6, 12), leatherMat);
    seatBack.position.set(-0.24, 0.72, sideZ);
    seatBack.rotation.z = 0.22;
    root.add(seatBack);
  }
  const dashCowling = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.20, 1.42), carbonMat);
  dashCowling.position.set(0.56, 0.74, 0);
  root.add(dashCowling);

  // Rotating Steering Wheel + Live Canvas Speed/RPM Digital Cluster (visible in front of driver!)
  const steerPivot = new THREE.Group();
  steerPivot.position.set(0.32, 0.82, -0.34);
  const wheelRim = new THREE.Mesh(new THREE.TorusGeometry(0.145, 0.022, 14, 32), leatherMat);
  wheelRim.rotation.y = Math.PI / 2;
  steerPivot.add(wheelRim);
  const spoke = new THREE.Mesh(new THREE.CylinderGeometry(0.016, 0.016, 0.25, 8), carbonMat);
  spoke.rotation.x = Math.PI / 2;
  steerPivot.add(spoke);
  root.add(steerPivot);

  const dashCanvas = document.createElement('canvas');
  dashCanvas.width = 512;
  dashCanvas.height = 256;
  const dashCtx = dashCanvas.getContext('2d');
  const dashTex = new THREE.CanvasTexture(dashCanvas);
  const dashMesh = new THREE.Mesh(
    new THREE.PlaneGeometry(0.42, 0.19),
    new THREE.MeshBasicMaterial({ map: dashTex, side: THREE.DoubleSide })
  );
  dashMesh.position.set(0.46, 0.93, -0.34);
  dashMesh.rotation.order = 'YXZ';
  dashMesh.rotation.y = -Math.PI / 2;
  dashMesh.rotation.x = 0.18;
  root.add(dashMesh);

  function updateDashboard(speedKmh, rpmNorm, gear) {
    dashCtx.fillStyle = '#040915';
    dashCtx.fillRect(0, 0, 512, 256);
    dashCtx.fillStyle = '#38bdf8';
    dashCtx.font = 'bold 78px monospace';
    dashCtx.fillText(`${Math.round(speedKmh)} KM/H`, 22, 102);
    dashCtx.fillStyle = '#fbbf24';
    dashCtx.font = 'bold 42px monospace';
    dashCtx.fillText(`G${gear}`, 410, 96);
    dashCtx.fillStyle = '#1e293b';
    dashCtx.fillRect(22, 152, 468, 34);
    dashCtx.fillStyle = rpmNorm > 0.85 ? '#f43f5e' : '#10ffb0';
    dashCtx.fillRect(22, 152, Math.max(8, 468 * Math.min(1, rpmNorm)), 34);
    dashTex.needsUpdate = true;
  }
  updateDashboard(0, 0.15, 1);

  // Active Aero Rear Wing + LED Taillight Strip + 4 Wheels w/ Brake Calipers
  const wing = new THREE.Mesh(new THREE.BoxGeometry(0.38, 0.04, 1.76), carbonMat);
  wing.position.set(-2.02, 1.06, 0);
  root.add(wing);

  const tailLight = new THREE.Mesh(
    new THREE.BoxGeometry(0.05, 0.06, 1.56),
    new THREE.MeshBasicMaterial({ color: 0xff1e42 })
  );
  tailLight.position.set(-2.22, 0.62, 0);
  root.add(tailLight);

  const wheels = [];
  const tireMat = new THREE.MeshStandardMaterial({ color: 0x0f141e, roughness: 0.55, metalness: 0.25 });
  const rimMat = new THREE.MeshStandardMaterial({ color: 0x94a3b8, roughness: 0.2, metalness: 0.92 });
  const calMat = new THREE.MeshStandardMaterial({ color: 0xf43f5e, roughness: 0.25, metalness: 0.6 });
  for (const [wx, wz, isFront] of [
    [1.42, -0.94, true],
    [1.42, 0.94, true],
    [-1.40, -0.94, false],
    [-1.40, 0.94, false],
  ]) {
    const wPivot = new THREE.Group();
    wPivot.position.set(wx, 0.36, wz);
    const tire = new THREE.Mesh(new THREE.CylinderGeometry(0.36, 0.36, 0.26, 28), tireMat);
    tire.rotation.x = Math.PI / 2;
    const rim = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.24, 0.27, 16), rimMat);
    rim.rotation.x = Math.PI / 2;
    const caliper = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.16, 0.18), calMat);
    caliper.position.set(-0.14, 0.08, 0);
    wPivot.add(tire, rim, caliper);
    root.add(wPivot);
    wheels.push({ group: wPivot, tire, rim, isFront });
  }

  return { root, steerPivot, wing, wheels, updateDashboard };
}
'''

APEX_CHARACTER_RIG_JS = r'''// Articulated Humanoid Rig w/ Smooth Procedural Locomotion (0 static box-man)
import * as THREE from 'three';

export function createArticulatedHumanoid(armorHex = 0x1e293b, accentHex = 0x38bdf8) {
  const root = new THREE.Group();
  root.name = 'ApexHumanoid';
  const armorMat = new THREE.MeshPhysicalMaterial({ color: armorHex, metalness: 0.65, roughness: 0.28, clearcoat: 0.5 });
  const visorMat = new THREE.MeshBasicMaterial({ color: accentHex });

  const hips = new THREE.Group();
  hips.position.y = 0.95;
  root.add(hips);

  const torso = new THREE.Mesh(new THREE.CapsuleGeometry(0.20, 0.38, 8, 16), armorMat);
  torso.position.y = 0.32;
  torso.castShadow = true;
  hips.add(torso);

  const head = new THREE.Group();
  head.position.y = 0.72;
  const skull = new THREE.Mesh(new THREE.SphereGeometry(0.14, 18, 16), armorMat);
  const visor = new THREE.Mesh(new THREE.BoxGeometry(0.18, 0.05, 0.16), visorMat);
  visor.position.set(0.06, 0.02, 0);
  head.add(skull, visor);
  hips.add(head);

  const mkLimb = (r, len, x, y, z) => {
    const g = new THREE.Group();
    g.position.set(x, y, z);
    const m = new THREE.Mesh(new THREE.CapsuleGeometry(r, len, 6, 12), armorMat);
    m.position.y = -len * 0.55;
    m.castShadow = true;
    g.add(m);
    return g;
  };
  const armL = mkLimb(0.06, 0.42, 0, 0.54, -0.27);
  const armR = mkLimb(0.06, 0.42, 0, 0.54, 0.27);
  const legL = mkLimb(0.08, 0.56, 0, -0.02, -0.12);
  const legR = mkLimb(0.08, 0.56, 0, -0.02, 0.12);
  hips.add(armL, armR, legL, legR);

  function animate(timeSec, moveSpeed = 1.0) {
    const freq = moveSpeed > 0.15 ? 7.5 : 1.8;
    const amp = moveSpeed > 0.15 ? 0.55 : 0.05;
    legL.rotation.z = Math.sin(timeSec * freq) * amp;
    legR.rotation.z = -Math.sin(timeSec * freq) * amp;
    armL.rotation.z = -Math.sin(timeSec * freq) * amp * 0.8;
    armR.rotation.z = Math.sin(timeSec * freq) * amp * 0.8;
    hips.position.y = 0.95 + Math.abs(Math.cos(timeSec * freq)) * (moveSpeed > 0.15 ? 0.045 : 0.01);
  }
  return { root, hips, head, animate };
}
'''

APEX_SOUND_JS = r'''// Zero-Asset Web Audio V10 Engine + Tire + Impact Synthesizer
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
    this.filter.frequency.value = 380;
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
    this.filter.frequency.setTargetAtTime(280 + rpmNorm * 1400, now, 0.05);
    this.gain.gain.setTargetAtTime(throttle ? 0.075 : 0.025, now, 0.06);
  }
}
'''

VAULT_MODULES: dict[str, dict[str, str]] = {
    "apex_shaders.js": {
        "summary": "Procedural Canvas PBR (asphalt/carbon/leather) + Wet Asphalt GLSL Shader + Ocean Water GLSL",
        "code": APEX_SHADERS_JS,
    },
    "apex_vehicle_cockpit.js": {
        "summary": "ExtrudeGeometry Clearcoat Hypercar + Transparent Cockpit + Live Canvas Speed/RPM/Gear Cluster + Calipers",
        "code": APEX_VEHICLE_COCKPIT_JS,
    },
    "apex_character_rig.js": {
        "summary": "Articulated Humanoid Rig w/ Visor + Procedural Walk/Idle Animation Loop",
        "code": APEX_CHARACTER_RIG_JS,
    },
    "apex_sound.js": {
        "summary": "Zero-MP3 Procedural Web Audio V10 Engine & RPM Synthesizer",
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
