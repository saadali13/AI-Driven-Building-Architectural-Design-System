import { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { PointerLockControls } from 'three/examples/jsm/controls/PointerLockControls.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { GLTFExporter } from 'three/examples/jsm/exporters/GLTFExporter.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/examples/jsm/postprocessing/RenderPass.js';
import { SSAOPass } from 'three/examples/jsm/postprocessing/SSAOPass.js';
import { OutputPass } from 'three/examples/jsm/postprocessing/OutputPass.js';

/**
 * 3D architectural model and walkthrough viewer.
 * Built from the backend scene (generation/scene3d.py): merged slabs per level, top-outline pitched
 * roofs (Spanish/Classical) + mumty roof/tank/rail, terrace paving tiles, PBR procedural textures,
 * physical glass, ACES tone mapping, time-of-day lighting, walkthrough mini-map, guided tour, and GLB export.
 */

type Pt = [number, number];
export interface Scene3D {
  plot: { w: number; l: number };
  palette: Record<string, string>;
  heights: { plinth: number; ftf: number; slab: number; parapet: number; mumty: number };
  storeys: number;
  levels: { level: number; z0: number; wall_h: number; roof: boolean; label: string }[];
  walls: { level: number; z0: number; h: number; outer: Pt[]; holes: Pt[][]; color: string }[];
  openings: { level: number; kind: string; orient: 'h' | 'v'; s: number; e: number; t0: number; t1: number; z0: number; sill: number; head: number; top: number }[];
  leaves: { level: number; z0: number; hinge: Pt; tip: Pt; h: number }[];
  floors: { level: number; x0: number; y0: number; x1: number; y1: number; z: number; finish: string; room: string }[];
  slabs: { level: number; x0: number; y0: number; x1: number; y1: number; z: number; t: number }[];
  stairs: { level: number; z0: number; steps: number[][]; landing: number[] }[];
  parapets: { level: number; z0: number; h: number; kind: string; line: Pt[] }[];
  columns: { x: number; y: number; z0: number; z1: number; w: number }[];
  furniture: { level: number; z: number; type: string; x: number; y: number; w: number; l: number; rot: number }[];
  site: { kind: string; x0: number; y0: number; x1: number; y1: number; name: string; z0?: number; z1?: number }[];
  rooms: { level: number; name: string; x0: number; y0: number; x1: number; y1: number; enclosed?: boolean; category?: string }[];
  plinth?: Pt[][];
  porch_base?: { poly: Pt[]; h: number }[];
  boundary: { h_front: number; h: number; t: number; gate: [number, number] | null };
  front?: {
    style?: string; variation?: string;
    boxes: { kind: string; x0: number; y0: number; x1: number; y1: number; z0: number; z1: number; color: string }[];
    trees: { x: number; y: number; r: number; trunk_h: number }[];
  };
  wells?: { level: number; x0: number; y0: number; x1: number; y1: number }[];
  site_context?: {
    facing?: string | null;
    compass?: Record<string, string>;
    north_angle_deg?: number | null;
    corner?: boolean;
    roads?: { side: 'front' | 'left' | 'right'; kind: 'main' | 'link'; width_ft: number }[];
    plot_polygon?: Pt[] | null;
  };
}

const FINISH: Record<string, string> = {
  wood: '#B98A5E',
  marble: '#ECE7DE',
  tile: '#D9D4CA',
  bath_tile: '#C9D6DF',
  stone: '#BDB6AA',
  paving: '#B8B3AA',
  terrace_tile: '#C98F6B',
};
const EYE = 5.25;
const MAX_STEP = 1.6;
const INTERIOR_WALL = '#F4F1EA';

type TimeOfDay = 'morning' | 'noon' | 'evening';
const TIME_PRESETS: Record<
  TimeOfDay,
  {
    skyTop: string;
    skyMid: string;
    horizon: string;
    sunColor: string;
    sunInt: number;
    hemiInt: number;
    exposure: number;
    pos: [number, number, number];
  }
> = {
  morning: {
    skyTop: '#5B88B8',
    skyMid: '#B8D0E4',
    horizon: '#F3D9B8',
    sunColor: '#FFE8C8',
    sunInt: 1.55,
    hemiInt: 0.45,
    exposure: 0.95,
    pos: [-85, 75, 65],
  },
  noon: {
    skyTop: '#4F86C6',
    skyMid: '#A9C8E6',
    horizon: '#E6EEF3',
    sunColor: '#FFF7E8',
    sunInt: 1.85,
    hemiInt: 0.45,
    exposure: 0.85,
    pos: [-45, 135, 55],
  },
  evening: {
    skyTop: '#2E3A5C',
    skyMid: '#7A6378',
    horizon: '#E89A5C',
    sunColor: '#FFB87A',
    sunInt: 1.35,
    hemiInt: 0.42,
    exposure: 0.95,
    pos: [90, 52, 70],
  },
};

function makeHorizonDiscTexture(innerHex: string, horizonHex: string): THREE.CanvasTexture | undefined {
  if (typeof document === 'undefined') return undefined;
  const size = 256;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  if (!ctx) return undefined;
  const grad = ctx.createRadialGradient(size / 2, size / 2, size * 0.08, size / 2, size / 2, size * 0.5);
  grad.addColorStop(0, innerHex);
  grad.addColorStop(0.32, innerHex);
  grad.addColorStop(0.82, horizonHex);
  grad.addColorStop(1, horizonHex);
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, size, size);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

const CAR_PAINTS = ['#F8FAFC', '#CBD5E1', '#334155', '#7F1D1D', '#1E3A5F'];
type CarKind = 'sedan' | 'suv' | 'supercar';
const carGlbCache = new Map<CarKind, Promise<THREE.Group | null>>();
function loadCarGlb(kind: CarKind): Promise<THREE.Group | null> {
  const existing = carGlbCache.get(kind);
  if (existing) return existing;
  const p = new GLTFLoader()
    .loadAsync(`/models/cars/${kind}.glb`)
    .then((gltf) => gltf.scene)
    .catch(() => null);
  carGlbCache.set(kind, p);
  return p;
}

function getSunPosForCompass(
  tod: TimeOfDay,
  siteCtx?: Scene3D['site_context']
): [number, number, number] {
  const base = TIME_PRESETS[tod].pos;
  if (!siteCtx?.facing || siteCtx.north_angle_deg == null) return base;
  const theta = (siteCtx.north_angle_deg * Math.PI) / 180;
  // North in plan (x, y) is (-sin θ, cos θ); East is 90 deg CW = (cos θ, sin θ).
  // In Three.js (x, -y): East = (cos θ, -sin θ), West = (-cos θ, sin θ).
  const ex = Math.cos(theta);
  const ez = -Math.sin(theta);
  if (tod === 'morning') return [ex * 96, 44, ez * 96];
  if (tod === 'evening') return [-ex * 96, 32, -ez * 96];
  const nx = -Math.sin(theta);
  const nz = -Math.cos(theta);
  return [-nx * 35, 118, -nz * 35];
}

function makePalmFrondTexture(): THREE.CanvasTexture | undefined {
  if (typeof document === 'undefined') return undefined;
  const canvas = document.createElement('canvas');
  canvas.width = 64;
  canvas.height = 128;
  const ctx = canvas.getContext('2d');
  if (!ctx) return undefined;
  ctx.clearRect(0, 0, 64, 128);
  ctx.strokeStyle = '#3E6B2E';
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.moveTo(32, 0);
  ctx.lineTo(32, 128);
  ctx.stroke();
  for (let y = 8; y < 124; y += 7) {
    const span = Math.sin((y / 128) * Math.PI) * 28;
    ctx.strokeStyle = y % 14 === 0 ? '#4E7F3E' : '#3E6B2E';
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    ctx.moveTo(32, y);
    ctx.lineTo(32 - span, y + 6);
    ctx.moveTo(32, y);
    ctx.lineTo(32 + span, y + 6);
    ctx.stroke();
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function noisyBlobGeo(radius: number, seed: number): THREE.BufferGeometry {
  const geo = new THREE.IcosahedronGeometry(radius, 2);
  const pos = geo.getAttribute('position');
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i), y = pos.getY(i), z = pos.getZ(i);
    const n = 1 + 0.16 * Math.sin(x * 2.1 + seed) * Math.cos(y * 2.3 - seed) * Math.sin(z * 1.9 + seed * 0.7);
    pos.setXYZ(i, x * n, y * n, z * n);
  }
  geo.computeVertexNormals();
  return geo;
}

function buildRealisticTree(
  kind: 'broadleaf' | 'palm' | 'olive',
  x: number,
  y: number,
  trunkH: number,
  r: number,
  seed: number,
  mat: (c: string, o?: Partial<THREE.MeshStandardMaterialParameters>, tk?: TexKind, rep?: number) => THREE.Material
): THREE.Group {
  const g = new THREE.Group();
  const trunkM = mat('#5C4030', { roughness: 0.92 }, 'wood', 1);

  if (kind === 'palm') {
    const segs = 6;
    const segH = (trunkH * 1.35) / segs;
    let cx = 0, cz = 0;
    for (let i = 0; i < segs; i++) {
      const rBot = 0.42 - i * 0.035;
      const rTop = 0.38 - i * 0.035;
      const seg = new THREE.Mesh(new THREE.CylinderGeometry(rTop, rBot, segH + 0.08, 8), trunkM);
      cx += Math.sin(seed + i * 0.3) * 0.22;
      cz += Math.cos(seed + i * 0.25) * 0.14;
      seg.position.set(cx, i * segH + segH / 2, cz);
      seg.rotation.z = -Math.sin(seed + i * 0.3) * 0.06;
      seg.castShadow = true;
      g.add(seg);
    }
    const topY = segs * segH;
    const cocoM = mat('#4A2E1F', { roughness: 0.85 });
    for (let c = 0; c < 4; c++) {
      const ca = (c * Math.PI) / 2 + seed;
      const coco = new THREE.Mesh(new THREE.SphereGeometry(0.32, 8, 6), cocoM);
      coco.position.set(cx + Math.cos(ca) * 0.38, topY - 0.15, cz + Math.sin(ca) * 0.38);
      g.add(coco);
    }
    const frondTex = makePalmFrondTexture();
    const frondMat = new THREE.MeshStandardMaterial({
      map: frondTex || null,
      color: frondTex ? '#ffffff' : '#4E7F3E',
      alphaTest: 0.4,
      side: THREE.DoubleSide,
      roughness: 0.8,
    });
    const frondCount = 12;
    for (let f = 0; f < frondCount; f++) {
      const ang = (f / frondCount) * Math.PI * 2 + seed * 0.5;
      const len = Math.max(4.0, r * 1.45);
      const fg = new THREE.PlaneGeometry(1.5, len, 1, 5);
      const fp = fg.getAttribute('position');
      for (let vi = 0; vi < fp.count; vi++) {
        const py = fp.getY(vi) + len / 2;
        const frac = py / len;
        fp.setZ(vi, -frac * frac * 1.8);
      }
      fg.computeVertexNormals();
      const frond = new THREE.Mesh(fg, frondMat);
      frond.position.set(cx, topY, cz);
      frond.rotation.order = 'YXZ';
      frond.rotation.y = ang;
      frond.rotation.x = -Math.PI / 2 + 0.25 + (f % 2) * 0.2;
      frond.castShadow = true;
      g.add(frond);
    }
  } else if (kind === 'olive') {
    const h = Math.max(3.2, trunkH * 0.72);
    const t1 = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.34, h * 0.65, 7), trunkM);
    t1.position.set(0, h * 0.32, 0);
    t1.rotation.z = 0.12;
    t1.castShadow = true;
    g.add(t1);
    const t2 = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.22, h * 0.5, 7), trunkM);
    t2.position.set(-0.22, h * 0.75, 0.1);
    t2.rotation.z = -0.22;
    t2.castShadow = true;
    g.add(t2);
    const oliveM = mat('#7E8F6A', { roughness: 0.9, flatShading: false });
    for (let b = 0; b < 7; b++) {
      const ang = (b / 7) * Math.PI * 2 + seed;
      const rad = r * (0.4 + (b % 3) * 0.12);
      const blob = new THREE.Mesh(noisyBlobGeo(rad, seed + b), oliveM);
      blob.position.set(Math.cos(ang) * r * 0.38, h + (b % 2) * 0.6, Math.sin(ang) * r * 0.38);
      blob.castShadow = true;
      blob.receiveShadow = true;
      g.add(blob);
    }
  } else {
    // Broadleaf (neem/ficus look): tapered trunk + 3-4 branches + 10 clustered noisy blobs in two greens
    const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.36, trunkH, 8), trunkM);
    trunk.position.set(0, trunkH / 2, 0);
    trunk.castShadow = true;
    g.add(trunk);
    for (let br = 0; br < 4; br++) {
      const ang = (br / 4) * Math.PI * 2 + seed;
      const bLen = trunkH * 0.48;
      const branch = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.14, bLen, 6), trunkM);
      branch.position.set(Math.cos(ang) * bLen * 0.28, trunkH * 0.85, Math.sin(ang) * bLen * 0.28);
      branch.rotation.order = 'YXZ';
      branch.rotation.y = -ang;
      branch.rotation.z = -0.55;
      branch.castShadow = true;
      g.add(branch);
    }
    const greenA = mat('#3E6B2E', { roughness: 0.88, flatShading: false });
    const greenB = mat('#5C8A3A', { roughness: 0.88, flatShading: false });
    for (let b = 0; b < 10; b++) {
      const ang = (b / 9) * Math.PI * 2 + seed * 1.3;
      const ring = b === 0 ? 0 : r * (0.35 + (b % 3) * 0.14);
      const lift = b === 0 ? r * 0.85 : (b % 3) * r * 0.28;
      const rad = r * (b === 0 ? 0.62 : 0.44 + (b % 2) * 0.1);
      const blob = new THREE.Mesh(noisyBlobGeo(rad, seed + b * 1.7), b % 2 === 0 ? greenA : greenB);
      blob.position.set(Math.cos(ang) * ring, trunkH + lift, Math.sin(ang) * ring);
      blob.castShadow = true;
      blob.receiveShadow = true;
      g.add(blob);
    }
  }

  g.position.set(x, 0, -y);
  g.rotation.y = (seed % 6.28);
  const scaleVar = 0.92 + ((Math.abs(Math.sin(seed)) * 100) % 18) / 100;
  g.scale.setScalar(scaleVar);
  return g;
}

function makeSkyTexture(tod: TimeOfDay): THREE.CanvasTexture | undefined {
  if (typeof document === 'undefined') return undefined;
  const preset = TIME_PRESETS[tod];
  const canvas = document.createElement('canvas');
  canvas.width = 32;
  canvas.height = 256;
  const ctx = canvas.getContext('2d');
  if (!ctx) return undefined;
  const grad = ctx.createLinearGradient(0, 0, 0, 256);
  grad.addColorStop(0, preset.skyTop);
  grad.addColorStop(0.45, preset.skyMid);
  grad.addColorStop(0.55, preset.horizon);
  grad.addColorStop(1, preset.horizon);
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 32, 256);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function makeCloudTexture(): THREE.CanvasTexture | undefined {
  if (typeof document === 'undefined') return undefined;
  const canvas = document.createElement('canvas');
  canvas.width = 128;
  canvas.height = 64;
  const ctx = canvas.getContext('2d');
  if (!ctx) return undefined;
  const grad = ctx.createRadialGradient(64, 32, 6, 64, 32, 56);
  grad.addColorStop(0, 'rgba(255,255,255,0.75)');
  grad.addColorStop(0.55, 'rgba(255,255,255,0.35)');
  grad.addColorStop(1, 'rgba(255,255,255,0)');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 128, 64);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

// Procedural PBR CanvasTexture cache (zero external downloads)
type TexKind = 'plaster' | 'tile' | 'terrace' | 'wood' | 'grass' | 'asphalt' | 'roof_tile' | 'brick' | 'stone';
const texCache = new Map<string, THREE.CanvasTexture>();

function makeTexture(kind: TexKind, baseHex: string, repeat = 2): THREE.CanvasTexture | undefined {
  if (typeof document === 'undefined') return undefined;
  const key = `${kind}:${baseHex}:${repeat}`;
  if (texCache.has(key)) return texCache.get(key)!;
  const size = 128;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  if (!ctx) return undefined;

  ctx.fillStyle = baseHex;
  ctx.fillRect(0, 0, size, size);

  if (kind === 'grass') {
    let s = 1234567;
    for (let i = 0; i < 950; i++) {
      s = (s * 1664525 + 1013904223) >>> 0;
      const x = s % size;
      s = (s * 1664525 + 1013904223) >>> 0;
      const y = s % size;
      ctx.fillStyle = i % 3 === 0 ? 'rgba(42,68,28,0.2)' : i % 2 === 0 ? 'rgba(65,100,40,0.14)' : 'rgba(145,180,95,0.12)';
      ctx.fillRect(x, y, 3, 3);
    }
  } else if (kind === 'asphalt') {
    for (let i = 0; i < 650; i++) {
      const x = (i * 37) % size;
      const y = (i * 73) % size;
      ctx.fillStyle = i % 2 === 0 ? 'rgba(0,0,0,0.16)' : 'rgba(255,255,255,0.08)';
      ctx.fillRect(x, y, 2, 2);
    }
  } else if (kind === 'plaster') {
    for (let i = 0; i < 700; i++) {
      const x = (i * 41) % size;
      const y = (i * 79) % size;
      ctx.fillStyle = i % 2 === 0 ? 'rgba(0,0,0,0.04)' : 'rgba(255,255,255,0.05)';
      ctx.fillRect(x, y, 2, 2);
    }
    ctx.strokeStyle = 'rgba(120,100,80,0.05)';
    ctx.lineWidth = 2;
    for (let i = 0; i < 10; i++) {
      ctx.beginPath();
      ctx.arc((i * 37) % size, (i * 59) % size, 14, 0.2, 1.8);
      ctx.stroke();
    }
  } else if (kind === 'wood') {
    ctx.strokeStyle = 'rgba(35,18,6,0.22)';
    ctx.lineWidth = 1.6;
    for (let y = 5; y < size; y += 9) {
      ctx.beginPath();
      ctx.moveTo(0, y);
      ctx.bezierCurveTo(size * 0.33, y + 2, size * 0.66, y - 2, size, y);
      ctx.stroke();
    }
  } else if (kind === 'brick' || kind === 'stone') {
    const rowH = kind === 'brick' ? 16 : 24;
    const colW = kind === 'brick' ? 32 : 42;
    ctx.strokeStyle = 'rgba(0,0,0,0.2)';
    ctx.lineWidth = 1.5;
    for (let r = 0; r * rowH < size; r++) {
      const y = r * rowH;
      const offset = (r % 2) * (colW / 2);
      ctx.beginPath();
      ctx.moveTo(0, y);
      ctx.lineTo(size, y);
      ctx.stroke();
      for (let x = offset; x < size + colW; x += colW) {
        ctx.beginPath();
        ctx.moveTo(x % size, y);
        ctx.lineTo(x % size, y + rowH);
        ctx.stroke();
      }
    }
  } else if (kind === 'roof_tile') {
    // Barrel clay tiles: rows of half-cylinders with light top, dark bottom edge, slight tile variation
    const tilePalette = ['#A0522D', '#B5653A', '#8E4425'];
    const cols = 8;
    const rows = 4;
    const tw = size / cols;
    const th = size / rows;
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        const x = c * tw;
        const y = r * th;
        ctx.fillStyle = tilePalette[(r * 3 + c * 5) % tilePalette.length];
        ctx.fillRect(x, y, tw, th);
        const g = ctx.createLinearGradient(x, y, x + tw, y);
        g.addColorStop(0, 'rgba(0,0,0,0.22)');
        g.addColorStop(0.45, 'rgba(255,225,200,0.22)');
        g.addColorStop(1, 'rgba(0,0,0,0.28)');
        ctx.fillStyle = g;
        ctx.fillRect(x, y, tw, th);
        ctx.fillStyle = 'rgba(30,10,5,0.38)';
        ctx.fillRect(x, y + th - 3, tw, 3);
      }
    }
  } else if (kind === 'tile' || kind === 'terrace') {
    const step = 32;
    ctx.strokeStyle = 'rgba(0,0,0,0.16)';
    ctx.lineWidth = 1.5;
    for (let i = 0; i <= size; i += step) {
      ctx.beginPath();
      ctx.moveTo(i, 0);
      ctx.lineTo(i, size);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(0, i);
      ctx.lineTo(size, i);
      ctx.stroke();
    }
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(repeat, repeat);
  tex.colorSpace = THREE.SRGBColorSpace;
  texCache.set(key, tex);
  return tex;
}

// Shared material factory per scene build
function createMatFactory() {
  const cache = new Map<string, THREE.Material>();
  return (color: string, opts: Partial<THREE.MeshStandardMaterialParameters> = {}, texKind?: TexKind, repeat = 2) => {
    const k = `${color}:${opts.roughness ?? 0.85}:${opts.metalness ?? 0.02}:${texKind ?? ''}:${repeat}`;
    if (!cache.has(k)) {
      const map = texKind ? makeTexture(texKind, color, repeat) : undefined;
      cache.set(
        k,
        new THREE.MeshStandardMaterial({
          color: map ? new THREE.Color('#ffffff') : new THREE.Color(color),
          map: map || null,
          roughness: 0.85,
          metalness: 0.02,
          ...opts,
        })
      );
    }
    return cache.get(k)!;
  };
}

function paintWalls(mesh: THREE.Mesh, outside: string, inside: string, isInside: (px: number, py: number) => boolean, tex?: THREE.CanvasTexture) {
  let g = mesh.geometry as THREE.BufferGeometry;
  if (g.index) { g = g.toNonIndexed(); mesh.geometry = g; }
  const pos = g.getAttribute('position');
  const cols = new Float32Array(pos.count * 3);
  const co = new THREE.Color(outside), ci = new THREE.Color(inside);
  const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3(), n = new THREE.Vector3();
  mesh.updateMatrixWorld(true);
  for (let i = 0; i < pos.count; i += 3) {
    a.fromBufferAttribute(pos, i).applyMatrix4(mesh.matrixWorld);
    b.fromBufferAttribute(pos, i + 1).applyMatrix4(mesh.matrixWorld);
    c.fromBufferAttribute(pos, i + 2).applyMatrix4(mesh.matrixWorld);
    n.crossVectors(b.clone().sub(a), c.clone().sub(a)).normalize();
    let col = co;
    if (Math.abs(n.y) < 0.5) {
      const mx = (a.x + b.x + c.x) / 3 + n.x * 0.6, mz = (a.z + b.z + c.z) / 3 + n.z * 0.6;
      if (isInside(mx, -mz)) col = ci;
    }
    for (let k = 0; k < 3; k++) { cols[(i + k) * 3] = col.r; cols[(i + k) * 3 + 1] = col.g; cols[(i + k) * 3 + 2] = col.b; }
  }
  g.setAttribute('color', new THREE.BufferAttribute(cols, 3));
  mesh.material = new THREE.MeshStandardMaterial({ vertexColors: true, map: tex || null, roughness: 0.9, metalness: 0.02 });
}

function archCurve(shape: string, s: number, e: number, spring: number): [number, number][] {
  const w = e - s, cx = (s + e) / 2, r = w / 2;
  const pts: [number, number][] = [];
  if (shape === 'cusped') {
    const rs = w * 0.22, rc = w * 0.30;
    const left: [number, number][] = [];
    for (let t = 0; t <= 180; t += 15) { const an = ((180 - t) * Math.PI) / 180; left.push([s + rs + rs * Math.cos(an), spring + rs * Math.sin(an)]); }
    for (let t = 0; t <= 90; t += 15) { const an = ((180 - t) * Math.PI) / 180; left.push([cx + rc * Math.cos(an), spring + rs * 0.6 + rc * Math.sin(an)]); }
    left.push([cx, spring + rs * 0.6 + rc + r * 0.25]);
    return [...left.map(([u, v]) => [2 * cx - u, v] as [number, number]), ...left.slice(0, -1).reverse()];
  }
  for (let t = 0; t <= 180; t += 10) { const an = (t * Math.PI) / 180; pts.push([cx + r * Math.cos(an), spring + r * Math.sin(an)]); }
  return pts;
}
function archApex(shape: string, w: number) { return shape === 'cusped' ? w * 0.22 * 0.6 + w * 0.30 + w * 0.125 : w / 2; }

function boxMesh(x0: number, y0: number, x1: number, y1: number, z0: number, z1: number, m: THREE.Material) {
  const w = Math.max(0.01, Math.abs(x1 - x0)), d = Math.max(0.01, Math.abs(y1 - y0)), h = Math.max(0.01, z1 - z0);
  const g = new THREE.BoxGeometry(w, h, d);
  const mesh = new THREE.Mesh(g, m);
  mesh.position.set((x0 + x1) / 2, z0 + h / 2, -(y0 + y1) / 2);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  return mesh;
}

function segMesh(a: Pt, b: Pt, t: number, z0: number, z1: number, m: THREE.Material) {
  const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
  const g = new THREE.BoxGeometry(Math.max(0.01, len), Math.max(0.01, z1 - z0), t);
  const mesh = new THREE.Mesh(g, m);
  mesh.position.set((a[0] + b[0]) / 2, (z0 + z1) / 2, -(a[1] + b[1]) / 2);
  mesh.rotation.y = Math.atan2(b[1] - a[1], b[0] - a[0]);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  return mesh;
}

function extrude(outer: Pt[], holes: Pt[][], z0: number, h: number, m: THREE.Material) {
  const shape = new THREE.Shape(outer.map(([x, y]) => new THREE.Vector2(x, y)));
  for (const hole of holes || []) shape.holes.push(new THREE.Path(hole.map(([x, y]) => new THREE.Vector2(x, y))));
  const g = new THREE.ExtrudeGeometry(shape, { depth: h, bevelEnabled: false });
  g.rotateX(-Math.PI / 2);
  const mesh = new THREE.Mesh(g, m);
  mesh.position.y = z0;
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  return mesh;
}

function pitchedRoofCap(x0: number, y0: number, x1: number, y1: number, z0: number, rise: number, m: THREE.Material, overhang = 1.5) {
  const w = Math.max(0.5, x1 - x0), d = Math.max(0.5, y1 - y0);
  const cx = (x0 + x1) / 2, cz = -(y0 + y1) / 2;
  const hw = w / 2 + overhang, hd = d / 2 + overhang;
  const ridgeHalf = Math.max(0, (Math.max(hw, hd) - Math.min(hw, hd)) * 0.85);
  const alongX = w >= d;
  const rx = alongX ? ridgeHalf : 0;
  const rz = alongX ? 0 : ridgeHalf;

  const verts = new Float32Array([
    // Front slope
    -hw, 0, hd,   hw, 0, hd,   rx, rise, rz,
    -hw, 0, hd,   rx, rise, rz, -rx, rise, -rz,
    // Back slope
    hw, 0, -hd,  -hw, 0, -hd, -rx, rise, -rz,
    hw, 0, -hd,  -rx, rise, -rz, rx, rise, rz,
    // Left hip
    -hw, 0, -hd, -hw, 0, hd,  -rx, rise, -rz,
    -hw, 0, hd,   rx, rise, rz, -rx, rise, -rz,
    // Right hip
    hw, 0, hd,    hw, 0, -hd,  rx, rise, rz,
    hw, 0, -hd,  -rx, rise, -rz, rx, rise, rz,
  ]);
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(verts, 3));
  geo.computeVertexNormals();
  const uvs = new Float32Array((verts.length / 3) * 2);
  for (let i = 0; i < verts.length / 3; i++) {
    uvs[i * 2] = (verts[i * 3] + hw) / Math.max(1, w);
    uvs[i * 2 + 1] = (verts[i * 3 + 2] + hd) / Math.max(1, d);
  }
  geo.setAttribute('uv', new THREE.BufferAttribute(uvs, 2));
  const mesh = new THREE.Mesh(geo, m);
  mesh.position.set(cx, z0, cz);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  return mesh;
}

function furniture(
  f: Scene3D['furniture'][number],
  pal: Record<string, string>,
  mat: ReturnType<typeof createMatFactory>
) {
  const g = new THREE.Group();
  const swap = f.rot === 90 || f.rot === 270;
  const W = swap ? f.l : f.w;
  const D = swap ? f.w : f.l;
  const t = f.type || '';
  const fabric = mat('#8C9AA8', { roughness: 0.9 });
  const wood = mat(pal.wood_accent || '#8B5A2B', { roughness: 0.65 }, 'wood', 1);
  const white = mat('#F5F5F2', { roughness: 0.5 });
  const dark = mat('#2B2F36', { roughness: 0.45 });
  const steel = mat('#B8BEC6', { metalness: 0.55, roughness: 0.35 });
  const linen = mat('#E9E4DA', { roughness: 0.92 });
  const add = (x0: number, y0: number, x1: number, y1: number, z0: number, z1: number, m: THREE.Material) =>
    g.add(boxMesh(x0 - W / 2, y0 - D / 2, x1 - W / 2, y1 - D / 2, z0, z1, m));

  if (t.startsWith('bed')) {
    add(0, 0, W, D, 0, 1.2, wood);
    add(0.15, 0.1, W - 0.15, D - 0.4, 1.2, 1.9, linen);
    add(0, D - 0.4, W, D, 0, 3.6, wood);
    const pw = Math.min(2.2, (W - 0.6) / 2);
    add(0.3, D - 2.0, 0.3 + pw, D - 0.6, 1.9, 2.3, white);
    if (W > 4) add(W - 0.3 - pw, D - 2.0, W - 0.3, D - 0.6, 1.9, 2.3, white);
    add(0.15, 0.1, W - 0.15, D * 0.45, 1.9, 2.0, mat('#7A8FA6'));
  } else if (t.startsWith('sofa') || t === 'armchair') {
    const cush = mat('#A9B5C0', { roughness: 0.9 });
    add(0.1, 0.1, W - 0.1, D, 0.25, 1.1, fabric);
    for (const [x, y] of [[0.15, 0.15], [W - 0.35, 0.15], [0.15, D - 0.35], [W - 0.35, D - 0.35]]) add(x, y, x + 0.2, y + 0.2, 0, 0.25, dark);
    add(0, D - 0.75, W, D, 1.1, 3.0, fabric);
    add(0, 0, 0.55, D, 1.1, 2.3, fabric);
    add(W - 0.55, 0, W, D, 1.1, 2.3, fabric);
    const nc = Math.max(1, Math.round((W - 1.1) / 2.2));
    const cw = (W - 1.1) / nc;
    for (let k = 0; k < nc; k++) {
      add(0.55 + k * cw + 0.04, 0.1, 0.55 + (k + 1) * cw - 0.04, D - 0.75, 1.1, 1.6, cush);
      add(0.55 + k * cw + 0.06, D - 1.15, 0.55 + (k + 1) * cw - 0.06, D - 0.75, 1.6, 2.8, cush);
    }
  } else if (t.includes('wardrobe') || t.includes('cupboard') || t.includes('almirah')) {
    add(0, 0, W, D, 0, 7.0, wood);
    for (let k = 1; k < Math.max(2, Math.round(W / 1.5)); k++) add(k * W / Math.max(2, Math.round(W / 1.5)) - 0.02, -0.02, k * W / Math.max(2, Math.round(W / 1.5)) + 0.02, 0.02, 0.3, 6.8, dark);
  } else if (t.includes('nightstand') || t.includes('side_table')) {
    add(0, 0, W, D, 0, 2.0, wood);
  } else if (t.includes('coffee_table') || t.includes('dining_table') || t.includes('desk') || t.includes('table')) {
    const h = t.includes('coffee') ? 1.4 : 2.5;
    add(0, 0, W, D, h - 0.15, h, wood);
    for (const [x, y] of [[0.1, 0.1], [W - 0.3, 0.1], [0.1, D - 0.3], [W - 0.3, D - 0.3]]) add(x, y, x + 0.2, y + 0.2, 0, h - 0.15, wood);
  } else if (t.includes('chair')) {
    add(0, 0, W, D, 1.4, 1.6, wood); add(0, D - 0.2, W, D, 1.6, 3.0, wood);
    for (const [x, y] of [[0, 0], [W - 0.15, 0], [0, D - 0.15], [W - 0.15, D - 0.15]]) add(x, y, x + 0.15, y + 0.15, 0, 1.4, wood);
  } else if (t.includes('tv')) {
    add(0, 0, W, D, 0, 1.6, wood);
    add(W * 0.15, D - 0.25, W * 0.85, D - 0.1, 2.6, 5.0, dark);
  } else if (t.includes('counter') || t.includes('sink') || t.includes('hob') || t.includes('kitchen')) {
    add(0, 0, W, D, 0, 2.8, white);
    add(0, 0, W, D, 2.8, 3.0, mat('#5A5F66', { roughness: 0.4 }));
    if (t.includes('sink')) add(W * 0.25, D * 0.2, W * 0.75, D * 0.8, 2.95, 3.0, steel);
    if (t.includes('hob')) for (const [x, y] of [[0.3, 0.3], [0.3, 0.6], [0.6, 0.3], [0.6, 0.6]]) add(W * x - 0.3, D * y - 0.3, W * x + 0.3, D * y + 0.3, 3.0, 3.05, dark);
    if (D > 1.5) add(0, D - 1.1, W, D, 5.0, 7.0, white);
  } else if (t.includes('fridge') || t.includes('refrigerator')) {
    add(0, 0, W, D, 0, 6.0, steel);
  } else if (t.includes('water_closet') || t.includes('wc') || t.includes('toilet')) {
    add(W * 0.2, D * 0.25, W * 0.8, D, 0, 1.3, white); add(W * 0.15, D - 0.6, W * 0.85, D, 1.3, 2.6, white);
  } else if (t.includes('basin') || t.includes('vanity')) {
    add(0, 0, W, D, 0, 2.7, wood); add(W * 0.2, D * 0.2, W * 0.8, D * 0.8, 2.7, 2.85, white);
    add(0, D - 0.1, W, D, 3.5, 5.5, mat('#DDE7EE', { metalness: 0.65, roughness: 0.08 }));
  } else if (t.includes('shower')) {
    add(0, 0, W, D, 0, 0.2, white);
    add(0, 0, W, 0.05, 0.2, 6.5, new THREE.MeshPhysicalMaterial({ color: '#CFE6F2', transparent: true, opacity: 0.4, roughness: 0.08, transmission: 0.65 }));
  } else if (t.startsWith('car')) {
    const suv = t.includes('suv');
    const body = mat(suv ? '#6E7F91' : '#D5DAE0', { metalness: 0.45, roughness: 0.3 });
    const carGlass = new THREE.MeshPhysicalMaterial({ color: '#2E3B48', metalness: 0.2, roughness: 0.08, clearcoat: 1.0 });
    const alongY = D >= W;
    const Lc = alongY ? D : W, Wc = (alongY ? W : D) - 0.3;
    const hb = suv ? 3.1 : 2.6, hr = suv ? 5.4 : 4.5;
    const prof = (pts: number[][]) => new THREE.Shape(pts.map(([u, v]) => new THREE.Vector2(u * Lc, v)));
    const lower = prof([[0, 0.75], [0, hb - 0.5], [0.04, hb - 0.1], [0.24, hb], [0.82, hb + 0.05], [0.97, hb - 0.2], [1, hb - 0.6], [1, 0.75]]);
    const cabin = prof([[0.27, hb - 0.02], [0.37, hr - 0.15], [0.42, hr], [0.72, hr], [0.8, hr - 0.3], [0.86, hb + 0.03]]);
    const place = (shape: THREE.Shape, width: number, m: THREE.Material) => {
      const geo = new THREE.ExtrudeGeometry(shape, { depth: width, bevelEnabled: true, bevelSize: 0.08, bevelThickness: 0.08, bevelSegments: 2 });
      geo.translate(0, 0, -width / 2);
      const mesh = new THREE.Mesh(geo, m);
      mesh.castShadow = true;
      if (alongY) { mesh.rotation.y = Math.PI / 2; mesh.position.set(0, 0, D / 2); }
      else mesh.position.set(-W / 2, 0, 0);
      g.add(mesh);
    };
    place(lower, Wc, body);
    place(cabin, Wc - 0.35, carGlass);
    const lamp = (u0: number, u1: number, side: number, m: THREE.Material) => {
      const a0 = u0 * Lc, a1 = u1 * Lc, w0 = side * (Wc / 2 - 0.9), w1 = side * (Wc / 2 - 0.15);
      if (alongY) g.add(boxMesh(Math.min(w0, w1), a0 - D / 2, Math.max(w0, w1), a1 - D / 2, hb - 0.9, hb - 0.5, m));
      else g.add(boxMesh(a0 - W / 2, Math.min(w0, w1), a1 - W / 2, Math.max(w0, w1), hb - 0.9, hb - 0.5, m));
    };
    const head = mat('#FFF6D8', { emissive: new THREE.Color('#FFF1C0'), emissiveIntensity: 0.35 }), tail = mat('#B3261E');
    for (const sd of [-1, 1]) { lamp(-0.01, 0.02, sd, head); lamp(0.98, 1.01, sd, tail); }
    const rimM = mat('#C9CED4', { metalness: 0.75, roughness: 0.25 });
    for (const u of [0.18, 0.8]) for (const sd of [-1, 1]) {
      const tyre = new THREE.Mesh(new THREE.CylinderGeometry(1.05, 1.05, 0.6, 24), dark);
      const rim = new THREE.Mesh(new THREE.CylinderGeometry(0.6, 0.6, 0.64, 16), rimM);
      for (const m of [tyre, rim]) {
        const off = sd * (Wc / 2 - 0.25);
        if (alongY) { m.rotation.z = Math.PI / 2; m.position.set(off, 1.05, -(u * Lc - D / 2)); }
        else { m.rotation.x = Math.PI / 2; m.position.set(u * Lc - W / 2, 1.05, -off); }
        g.add(m);
      }
    }
  } else {
    add(0, 0, W, D, 0, 1.5, wood);
  }
  g.rotation.y = (f.rot * Math.PI) / 180;
  g.position.set(f.x + f.w / 2, f.z, -(f.y + f.l / 2));
  return g;
}

type QualityLevel = 'high' | 'medium' | 'low';

function mergeStaticGroup(group: THREE.Group) {
  const buckets = new Map<string, { mat: THREE.Material; geos: THREE.BufferGeometry[]; castShadow: boolean; receiveShadow: boolean }>();
  const toRemove: THREE.Mesh[] = [];
  group.traverse((obj) => {
    if (obj instanceof THREE.Mesh && !(obj instanceof THREE.InstancedMesh) && !Array.isArray(obj.material) && obj.geometry) {
      obj.updateMatrixWorld(true);
      let g = obj.geometry.clone();
      g.applyMatrix4(obj.matrixWorld);
      if (g.index) g = g.toNonIndexed();
      const key = `${obj.material.uuid}_${obj.castShadow ? 1 : 0}_${obj.receiveShadow ? 1 : 0}`;
      let b = buckets.get(key);
      if (!b) {
        b = { mat: obj.material, geos: [], castShadow: obj.castShadow, receiveShadow: obj.receiveShadow };
        buckets.set(key, b);
      }
      b.geos.push(g);
      toRemove.push(obj);
    }
  });
  for (const m of toRemove) m.parent?.remove(m);
  for (const b of buckets.values()) {
    if (b.geos.length === 0) continue;
    const merged = b.geos.length === 1 ? b.geos[0] : mergeGeometries(b.geos, false);
    if (merged) {
      const mesh = new THREE.Mesh(merged, b.mat);
      mesh.castShadow = b.castShadow;
      mesh.receiveShadow = b.receiveShadow;
      group.add(mesh);
    }
    b.geos.forEach((g) => g.dispose());
  }
}

export function buildHouse(
  sc: Scene3D,
  initTod: TimeOfDay = 'noon',
  onAsyncAsset?: () => void,
  brief?: string,
  useGlbCars = true
) {
  const root = new THREE.Group();
  const walkable: THREE.Object3D[] = [];
  const byLevel: Record<number, THREE.Group> = {};
  const ceilings: Record<number, THREE.Group> = {};
  const wallsByLevel: Record<number, THREE.Object3D[]> = {};
  const mat = createMatFactory();

  const lvl = (lv: number) => {
    if (!byLevel[lv]) { byLevel[lv] = new THREE.Group(); byLevel[lv].userData.level = lv; root.add(byLevel[lv]); }
    return byLevel[lv];
  };
  const ceil = (lv: number) => {
    if (!ceilings[lv]) { ceilings[lv] = new THREE.Group(); ceilings[lv].userData.ceilingOf = lv; root.add(ceilings[lv]); }
    return ceilings[lv];
  };
  const pal = sc.palette || {};
  const H = sc.heights;
  const roofType = String(pal.roof_type || '').toLowerCase();
  const isSpanish =
    /spanish|mediterranean|villa/i.test(String(pal.recipe || pal.style || '')) ||
    roofType.includes('sloped') ||
    roofType.includes('tile') ||
    roofType.includes('pitched');
  const isLoud = (c?: string) => /^#(b45309|f59e0b|d97706|fef9c3|f5d894)$/i.test(String(c || '').trim());
  const wallBaseHex = isSpanish ? '#EFE6D6' : isLoud(pal.wall_base) ? '#EFECE6' : pal.wall_base || '#F1EDE4';
  const wallUpperHex = isSpanish ? '#F2E8D5' : isLoud(pal.wall_upper) ? '#EFECE6' : pal.wall_upper || wallBaseHex;
  const slabHex = isSpanish ? '#DFD7C8' : isLoud(pal.slab_color) ? '#E2E8F0' : pal.slab_color || '#E2E8F0';
  const colHex = isSpanish ? '#EAE0CE' : isLoud(pal.column) ? '#E2DDD3' : pal.column || '#E2E8F0';
  const parapetHex = isSpanish ? '#EDE3D1' : isLoud(pal.parapet) ? '#E2DDD3' : pal.parapet || wallUpperHex;
  const frameHex = isSpanish ? '#4A2E1F' : pal.window_frame || pal.frame_color || '#334155';

  // Ground (1500 ft disc fading to sky horizon colour at the rim), road, kerbs & neighbourhood ring
  const initHorizon = TIME_PRESETS[initTod].horizon;
  const horizonTex = makeHorizonDiscTexture('#6F8F4E', initHorizon);
  const horizonMat = new THREE.MeshBasicMaterial({
    map: horizonTex || null,
    color: horizonTex ? '#ffffff' : '#6F8F4E',
    fog: false,
  });
  const ground = new THREE.Mesh(new THREE.CircleGeometry(1500, 64), horizonMat);
  ground.rotation.x = -Math.PI / 2;
  ground.position.set(sc.plot.w / 2, -0.025, -sc.plot.l / 2);
  root.add(ground);
  walkable.push(ground);

  const surroundGroup = new THREE.Group();
  root.add(surroundGroup);

  const plainGround = new THREE.Mesh(
    new THREE.PlaneGeometry(sc.plot.w + 80, sc.plot.l + 80),
    mat('#D5D9DF', { roughness: 0.96 })
  );
  plainGround.rotation.x = -Math.PI / 2;
  plainGround.position.set(sc.plot.w / 2, -0.022, -sc.plot.l / 2);
  plainGround.receiveShadow = true;
  plainGround.visible = false;
  root.add(plainGround);
  walkable.push(plainGround);

  const scCtx = sc.site_context;
  const W = sc.plot.w, L = sc.plot.l;
  const roads = scCtx?.roads?.length
    ? scCtx.roads
    : [{ side: 'front' as const, kind: 'main' as const, width_ft: 28 }];
  const mainRoad = roads.find((r) => r.kind === 'main' || r.side === 'front') || roads[0];
  const mainW = Math.max(18, mainRoad.width_ft || 28);
  const linkRoad = scCtx?.corner
    ? roads.find((r) => r.kind === 'link' || r.side === 'left' || r.side === 'right')
    : undefined;
  const linkW = linkRoad ? Math.max(14, linkRoad.width_ft || 20) : 0;

  const kerbM = mat('#CBD5E1', { roughness: 0.85 }, 'plaster', 2);
  const pathM = mat('#B8B3A8', { roughness: 0.88 }, 'terrace', 8);
  const roadM = mat('#3E434A', { roughness: 0.92 }, 'asphalt', 16);
  const dashM = mat('#E5E7EB', { roughness: 0.7 });

  // Main front road (y < 0)
  const frontRoadY0 = -6.5 - mainW;
  const frontSpanX0 = linkRoad?.side === 'left' ? -240 - linkW : -220;
  const frontSpanX1 = linkRoad?.side === 'right' ? W + 240 + linkW : W + 220;
  surroundGroup.add(boxMesh(frontSpanX0, frontRoadY0, frontSpanX1, -6.5, -0.05, 0.0, roadM));
  surroundGroup.add(boxMesh(frontSpanX0, -6.5, frontSpanX1, -6.0, -0.02, 0.22, kerbM));
  surroundGroup.add(boxMesh(frontSpanX0, -6.0, frontSpanX1, -0.5, -0.02, 0.1, pathM));
  surroundGroup.add(boxMesh(frontSpanX0, frontRoadY0 - 0.5, frontSpanX1, frontRoadY0, -0.02, 0.22, kerbM));

  // Instanced dashed centre line on main road
  const dashGeo = new THREE.BoxGeometry(8, 0.03, 0.45);
  const dashXs: number[] = [];
  for (let dx = frontSpanX0 + 10; dx < frontSpanX1 - 10; dx += 18) dashXs.push(dx);
  if (dashXs.length) {
    const dashes = new THREE.InstancedMesh(dashGeo, dashM, dashXs.length);
    const dm = new THREE.Matrix4();
    const midY = (frontRoadY0 - 6.5) / 2;
    dashXs.forEach((dx, i) => {
      dm.makeTranslation(dx, 0.015, -midY);
      dashes.setMatrixAt(i, dm);
    });
    dashes.instanceMatrix.needsUpdate = true;
    surroundGroup.add(dashes);
  }

  // Corner link road along left (x < 0) or right (x > W), meeting main road at front corner
  if (linkRoad) {
    const isLeft = linkRoad.side === 'left';
    const sx0 = isLeft ? -6.5 - linkW : W + 6.5;
    const sx1 = isLeft ? -6.5 : W + 6.5 + linkW;
    const kx0 = isLeft ? -6.5 : W + 6.0;
    const kx1 = isLeft ? -6.0 : W + 6.5;
    const px0 = isLeft ? -6.0 : W + 0.5;
    const px1 = isLeft ? -0.5 : W + 6.0;
    const fkx0 = isLeft ? sx0 - 0.5 : sx1;
    const fkx1 = isLeft ? sx0 : sx1 + 0.5;
    const endY = L + 220;
    surroundGroup.add(boxMesh(sx0, frontRoadY0, sx1, endY, -0.045, 0.002, roadM));
    surroundGroup.add(boxMesh(kx0, -6.5, kx1, endY, -0.02, 0.22, kerbM));
    surroundGroup.add(boxMesh(px0, -6.0, px1, endY, -0.02, 0.1, pathM));
    surroundGroup.add(boxMesh(fkx0, -6.5, fkx1, endY, -0.02, 0.22, kerbM));
    const sideYs: number[] = [];
    for (let sy = 4; sy < endY - 10; sy += 18) sideYs.push(sy);
    if (sideYs.length) {
      const sDashes = new THREE.InstancedMesh(new THREE.BoxGeometry(0.45, 0.03, 8), dashM, sideYs.length);
      const dm = new THREE.Matrix4();
      const midX = (sx0 + sx1) / 2;
      sideYs.forEach((sy, i) => {
        dm.makeTranslation(midX, 0.016, -sy);
        sDashes.setMatrixAt(i, dm);
      });
      sDashes.instanceMatrix.needsUpdate = true;
      surroundGroup.add(sDashes);
    }
  }

  // Neighbour houses (plot-sized on same street grid, 2-3 storeys, windows+frames on front & sides, door, coping, wall+gate, lawn, 1-in-3 balcony/car)
  {
    const minWallY = sc.walls.length
      ? Math.min(...sc.walls.flatMap((w) => w.outer.map((p) => p[1])))
      : 12;
    const frontSetback = Math.max(8, Math.min(22, Math.round(minWallY)));
    const overlapsRoad = (x0: number, y0: number, x1: number, y1: number) => {
      if (y1 > frontRoadY0 - 1 && y0 < -0.5) return true;
      if (linkRoad?.side === 'left' && x1 > -6.5 - linkW - 1 && x0 < -0.5) return true;
      if (linkRoad?.side === 'right' && x1 > W + 0.5 && x0 < W + 6.5 + linkW + 1) return true;
      if (x1 > -2 && x0 < W + 2 && y1 > -2 && y0 < L + 2) return true;
      return false;
    };
    type NLot = {
      lotCx: number;
      lotCy: number;
      lotW: number;
      lotL: number;
      hw: number;
      hl: number;
      hcX: number;
      hcY: number;
      storeys: number;
      h: number;
      face: 'front' | 'back' | 'left' | 'right';
      col: string;
      balc: boolean;
      car: boolean;
    };
    const lots: NLot[] = [];
    const cols = ['#E5DFD3', '#DCD6CA', '#C8A98E', '#EAE4D8', '#D8D2C7', '#C9B29B'];
    const addPlotLot = (lotCx: number, lotCy: number, face: NLot['face'], idx: number) => {
      if (overlapsRoad(lotCx - W / 2 + 2, lotCy - L / 2 + 2, lotCx + W / 2 - 2, lotCy + L / 2 - 2)) return;
      const hw = Math.max(18, W - Math.max(8, W * 0.22));
      const hl = Math.max(26, L * 0.56);
      const offsetFromCenter = L / 2 - frontSetback - hl / 2;
      let hcX = lotCx;
      let hcY = lotCy;
      if (face === 'front') hcY = lotCy - offsetFromCenter;
      else if (face === 'back') hcY = lotCy + offsetFromCenter;
      else if (face === 'left') hcX = lotCx - (W / 2 - frontSetback - hw / 2);
      else if (face === 'right') hcX = lotCx + (W / 2 - frontSetback - hw / 2);
      const storeys = idx % 3 === 0 ? 3 : 2;
      lots.push({
        lotCx,
        lotCy,
        lotW: W,
        lotL: L,
        hw,
        hl,
        hcX,
        hcY,
        storeys,
        h: storeys === 3 ? 29 : 21,
        face,
        col: cols[idx % cols.length],
        balc: idx % 3 === 0,
        car: idx % 3 === 1,
      });
    };

    let li = 0;
    const stepX = W;
    // Same-side street rows (left & right of plot, skipping link-road side)
    for (const k of [-1, 1, -2, 2]) {
      if (linkRoad?.side === 'left' && k < 0) continue;
      if (linkRoad?.side === 'right' && k > 0) continue;
      const cx = W / 2 + k * stepX;
      addPlotLot(cx, L / 2, 'front', li++);
      addPlotLot(cx, L + L / 2 + 8, 'back', li++);
    }
    // Rear row directly behind plot
    for (let k = -1; k <= 1; k++) {
      addPlotLot(W / 2 + k * stepX, L + L / 2 + 8, 'back', li++);
    }
    // Across main front road
    const acrossCy = frontRoadY0 - 6.5 - L / 2;
    for (let k = -2; k <= 2; k++) {
      addPlotLot(W / 2 + k * stepX, acrossCy, 'back', li++);
    }
    // Across link road on corner plot
    if (linkRoad) {
      const isLeft = linkRoad.side === 'left';
      const ax = isLeft ? -6.5 - linkW - 6.5 - W / 2 : W + 6.5 + linkW + 6.5 + W / 2;
      for (let m = 0; m <= 1; m++) {
        addPlotLot(ax, L / 2 + m * (L + 8), isLeft ? 'right' : 'left', li++);
      }
    }

    if (lots.length > 0) {
      const unitBox = new THREE.BoxGeometry(1, 1, 1);
      const bodyIM = new THREE.InstancedMesh(unitBox, mat('#FFFFFF', { roughness: 0.9 }, 'plaster', 2), lots.length);
      const paraIM = new THREE.InstancedMesh(unitBox, mat('#D8D1C5', { roughness: 0.88 }), lots.length);
      const copingIM = new THREE.InstancedMesh(unitBox, mat('#64748B', { roughness: 0.7 }), lots.length);
      const doorIM = new THREE.InstancedMesh(unitBox, mat('#6B3F24', { roughness: 0.65 }), lots.length);
      const lawnIM = new THREE.InstancedMesh(unitBox, mat('#5E8444', { roughness: 0.95 }, 'grass', 2), lots.length);
      const wallL_IM = new THREE.InstancedMesh(unitBox, mat('#DFD9CE', { roughness: 0.9 }), lots.length);
      const wallR_IM = new THREE.InstancedMesh(unitBox, mat('#DFD9CE', { roughness: 0.9 }), lots.length);
      const gateIM = new THREE.InstancedMesh(unitBox, mat('#1E293B', { metalness: 0.45, roughness: 0.45 }), lots.length);
      const tankIM = new THREE.InstancedMesh(new THREE.CylinderGeometry(1.8, 1.8, 3.2, 10), mat('#E2E8F0', { roughness: 0.5 }), lots.length);
      const trunkIM = new THREE.InstancedMesh(new THREE.CylinderGeometry(0.22, 0.35, 6, 7), mat('#6B4F3A', { roughness: 0.9 }), lots.length);
      const leafIM = new THREE.InstancedMesh(new THREE.DodecahedronGeometry(3.0, 1), mat('#4A7836', { roughness: 0.9 }), lots.length);

      // Windows with frames on street-facing + both side walls (2 per wall per storey)
      const totalWins = lots.reduce((acc, lt) => acc + lt.storeys * 6, 0);
      const winFrameIM = new THREE.InstancedMesh(unitBox, mat('#334155', { roughness: 0.5 }), totalWins);
      const winGlassIM = new THREE.InstancedMesh(unitBox, mat('#0F172A', { roughness: 0.15, metalness: 0.35 }), totalWins);

      const balcLots = lots.filter((l) => l.balc);
      const balcIM = balcLots.length ? new THREE.InstancedMesh(unitBox, mat('#CBD5E1', { roughness: 0.8 }), balcLots.length) : null;
      const carLots = lots.filter((l) => l.car);
      const carBodyIM = carLots.length ? new THREE.InstancedMesh(unitBox, mat('#94A3B8', { metalness: 0.4, roughness: 0.35 }), carLots.length) : null;
      const carCabIM = carLots.length ? new THREE.InstancedMesh(unitBox, mat('#1E293B', { roughness: 0.25 }), carLots.length) : null;

      const mtx = new THREE.Matrix4();
      const clr = new THREE.Color();
      let wi = 0;
      let bi = 0;
      let ci = 0;

      lots.forEach((lt, i) => {
        const horiz = lt.face === 'left' || lt.face === 'right';
        // Main volume
        mtx.makeScale(lt.hw, lt.h, lt.hl);
        mtx.setPosition(lt.hcX, lt.h / 2, -lt.hcY);
        bodyIM.setMatrixAt(i, mtx);
        bodyIM.setColorAt(i, clr.set(lt.col));

        // Parapet + coping band
        mtx.makeScale(lt.hw + 0.4, 2.2, lt.hl + 0.4);
        mtx.setPosition(lt.hcX, lt.h + 1.1, -lt.hcY);
        paraIM.setMatrixAt(i, mtx);
        mtx.makeScale(lt.hw + 0.9, 0.45, lt.hl + 0.9);
        mtx.setPosition(lt.hcX, lt.h + 2.35, -lt.hcY);
        copingIM.setMatrixAt(i, mtx);

        // Roof water tank
        mtx.makeScale(1, 1, 1);
        mtx.setPosition(lt.hcX - lt.hw * 0.22, lt.h + 1.6, -lt.hcY + lt.hl * 0.18);
        tankIM.setMatrixAt(i, mtx);

        // Street-facing wall coordinate
        const fZ = lt.face === 'back' ? -(lt.hcY + lt.hl / 2 + 0.08) : -(lt.hcY - lt.hl / 2 - 0.08);
        const fX = lt.face === 'left' ? lt.hcX - lt.hw / 2 - 0.08 : lt.face === 'right' ? lt.hcX + lt.hw / 2 + 0.08 : lt.hcX;

        // Main door
        if (horiz) {
          mtx.makeScale(0.35, 7.2, 4.0);
          mtx.setPosition(fX, 3.6, -lt.hcY - lt.hl * 0.18);
        } else {
          mtx.makeScale(4.0, 7.2, 0.35);
          mtx.setPosition(lt.hcX - lt.hw * 0.18, 3.6, fZ);
        }
        doorIM.setMatrixAt(i, mtx);

        // Windows + frames on street-facing wall & both side walls
        for (let st = 0; st < lt.storeys; st++) {
          const wy = 5.5 + st * 9.5;
          // 2 windows on street-facing wall
          for (const off of [-0.26, 0.26]) {
            if (horiz) {
              mtx.makeScale(0.35, 4.4, 4.8);
              mtx.setPosition(fX, wy, -lt.hcY + lt.hl * off);
              winFrameIM.setMatrixAt(wi, mtx);
              mtx.makeScale(0.42, 3.7, 4.1);
              mtx.setPosition(fX, wy, -lt.hcY + lt.hl * off);
              winGlassIM.setMatrixAt(wi++, mtx);
            } else {
              mtx.makeScale(4.8, 4.4, 0.35);
              mtx.setPosition(lt.hcX + lt.hw * off, wy, fZ);
              winFrameIM.setMatrixAt(wi, mtx);
              mtx.makeScale(4.1, 3.7, 0.42);
              mtx.setPosition(lt.hcX + lt.hw * off, wy, fZ);
              winGlassIM.setMatrixAt(wi++, mtx);
            }
          }
          // 2 windows on each of the two side walls
          for (const sideSign of [-1, 1]) {
            for (const off of [-0.24, 0.24]) {
              if (horiz) {
                const sz = -(lt.hcY + sideSign * (lt.hl / 2 + 0.08));
                mtx.makeScale(4.2, 4.0, 0.32);
                mtx.setPosition(lt.hcX + lt.hw * off, wy, sz);
                winFrameIM.setMatrixAt(wi, mtx);
                mtx.makeScale(3.5, 3.3, 0.4);
                mtx.setPosition(lt.hcX + lt.hw * off, wy, sz);
                winGlassIM.setMatrixAt(wi++, mtx);
              } else {
                const sx = lt.hcX + sideSign * (lt.hw / 2 + 0.08);
                mtx.makeScale(0.32, 4.0, 4.2);
                mtx.setPosition(sx, wy, -(lt.hcY + lt.hl * off));
                winFrameIM.setMatrixAt(wi, mtx);
                mtx.makeScale(0.4, 3.3, 3.5);
                mtx.setPosition(sx, wy, -(lt.hcY + lt.hl * off));
                winGlassIM.setMatrixAt(wi++, mtx);
              }
            }
          }
        }

        // Front lawn pad + boundary wall with gate on road-facing edge
        const bY = lt.face === 'back' ? lt.lotCy + lt.lotL / 2 - 0.4 : lt.lotCy - lt.lotL / 2 + 0.4;
        const bX = lt.face === 'left' ? lt.lotCx - lt.lotW / 2 + 0.4 : lt.face === 'right' ? lt.lotCx + lt.lotW / 2 - 0.4 : lt.lotCx;
        if (horiz) {
          const lawnX = lt.face === 'left' ? lt.lotCx - lt.lotW / 2 + frontSetback / 2 : lt.lotCx + lt.lotW / 2 - frontSetback / 2;
          mtx.makeScale(Math.max(4, frontSetback - 2), 0.12, lt.lotL * 0.42);
          mtx.setPosition(lawnX, 0.06, -(lt.lotCy - lt.lotL * 0.22));
          lawnIM.setMatrixAt(i, mtx);

          const wallSeg = Math.max(4, (lt.lotL - 12) / 2);
          mtx.makeScale(0.7, 5.2, wallSeg);
          mtx.setPosition(bX, 2.6, -(lt.lotCy - lt.lotL / 2 + wallSeg / 2));
          wallL_IM.setMatrixAt(i, mtx);
          mtx.setPosition(bX, 2.6, -(lt.lotCy + lt.lotL / 2 - wallSeg / 2));
          wallR_IM.setMatrixAt(i, mtx);
          mtx.makeScale(0.6, 4.8, 12);
          mtx.setPosition(bX, 2.4, -lt.lotCy);
          gateIM.setMatrixAt(i, mtx);
        } else {
          const lawnY = lt.face === 'back' ? lt.lotCy + lt.lotL / 2 - frontSetback / 2 : lt.lotCy - lt.lotL / 2 + frontSetback / 2;
          mtx.makeScale(lt.lotW * 0.42, 0.12, Math.max(4, frontSetback - 2));
          mtx.setPosition(lt.lotCx - lt.lotW * 0.22, 0.06, -lawnY);
          lawnIM.setMatrixAt(i, mtx);

          const wallSeg = Math.max(4, (lt.lotW - 12) / 2);
          mtx.makeScale(wallSeg, 5.2, 0.7);
          mtx.setPosition(lt.lotCx - lt.lotW / 2 + wallSeg / 2, 2.6, -bY);
          wallL_IM.setMatrixAt(i, mtx);
          mtx.setPosition(lt.lotCx + lt.lotW / 2 - wallSeg / 2, 2.6, -bY);
          wallR_IM.setMatrixAt(i, mtx);
          mtx.makeScale(12, 4.8, 0.6);
          mtx.setPosition(lt.lotCx + 2, 2.4, -bY);
          gateIM.setMatrixAt(i, mtx);
        }

        // 1-in-3 upper balcony
        if (lt.balc && balcIM) {
          if (horiz) {
            mtx.makeScale(3.5, 0.6, lt.hl * 0.55);
            mtx.setPosition(lt.face === 'left' ? fX - 1.7 : fX + 1.7, 11.0, -lt.hcY);
          } else {
            mtx.makeScale(lt.hw * 0.55, 0.6, 3.5);
            mtx.setPosition(lt.hcX, 11.0, lt.face === 'back' ? fZ - 1.7 : fZ + 1.7);
          }
          balcIM.setMatrixAt(bi++, mtx);
        }

        // 1-in-3 procedural car in front porch
        if (lt.car && carBodyIM && carCabIM) {
          const py = lt.face === 'back' ? lt.lotCy + lt.lotL / 2 - frontSetback * 0.55 : lt.lotCy - lt.lotL / 2 + frontSetback * 0.55;
          const px = lt.face === 'left' ? lt.lotCx - lt.lotW / 2 + frontSetback * 0.55 : lt.face === 'right' ? lt.lotCx + lt.lotW / 2 - frontSetback * 0.55 : lt.hcX + lt.hw * 0.2;
          if (horiz) {
            mtx.makeScale(12.5, 2.2, 5.6);
            mtx.setPosition(px, 1.4, -lt.hcY + lt.hl * 0.18);
            carBodyIM.setMatrixAt(ci, mtx);
            mtx.makeScale(6.2, 1.6, 4.8);
            mtx.setPosition(px, 3.1, -lt.hcY + lt.hl * 0.18);
            carCabIM.setMatrixAt(ci++, mtx);
          } else {
            mtx.makeScale(5.6, 2.2, 12.5);
            mtx.setPosition(px, 1.4, -py);
            carBodyIM.setMatrixAt(ci, mtx);
            mtx.makeScale(4.8, 1.6, 6.2);
            mtx.setPosition(px, 3.1, -py);
            carCabIM.setMatrixAt(ci++, mtx);
          }
        }

        // Yard tree
        const tx = lt.lotCx - lt.lotW * 0.3;
        const tz = lt.face === 'back' ? -(lt.lotCy + lt.lotL / 2 - 4) : -(lt.lotCy - lt.lotL / 2 + 4);
        mtx.makeScale(1, 1, 1);
        mtx.setPosition(tx, 3.0, tz);
        trunkIM.setMatrixAt(i, mtx);
        mtx.setPosition(tx, 7.6, tz);
        leafIM.setMatrixAt(i, mtx);
      });

      [
        bodyIM,
        paraIM,
        copingIM,
        doorIM,
        lawnIM,
        wallL_IM,
        wallR_IM,
        gateIM,
        tankIM,
        winFrameIM,
        winGlassIM,
        trunkIM,
        leafIM,
      ].forEach((im) => {
        im.instanceMatrix.needsUpdate = true;
        if (im.instanceColor) im.instanceColor.needsUpdate = true;
        im.castShadow = false;
        im.receiveShadow = true;
        surroundGroup.add(im);
      });
      if (balcIM) {
        balcIM.instanceMatrix.needsUpdate = true;
        balcIM.castShadow = false;
        surroundGroup.add(balcIM);
      }
      if (carBodyIM && carCabIM) {
        carBodyIM.instanceMatrix.needsUpdate = true;
        carCabIM.instanceMatrix.needsUpdate = true;
        carBodyIM.castShadow = false;
        carCabIM.castShadow = false;
        surroundGroup.add(carBodyIM, carCabIM);
      }
    }
    mergeStaticGroup(surroundGroup);
  }

  const plotPoly = scCtx?.plot_polygon && scCtx.plot_polygon.length >= 3 ? scCtx.plot_polygon : null;
  // irregular plot: things laid out on the rectangle around the plot but standing outside it are left out
  const inPlot = (x: number, y: number) => {
    if (!plotPoly) return true;
    let inside = false;
    for (let i = 0, j = plotPoly.length - 1; i < plotPoly.length; j = i++) {
      const [xi, yi] = plotPoly[i], [xj, yj] = plotPoly[j];
      if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi + 1e-9) + xi) inside = !inside;
    }
    return inside;
  };
  const frontXs = plotPoly ? plotPoly.filter((pt) => Math.abs(pt[1]) < 0.6).map((pt) => pt[0]) : [];
  const frontSpan: [number, number] = frontXs.length >= 2 ? [Math.min(...frontXs), Math.max(...frontXs)] : [0, W];
  // a site rectangle cut to the plot outline (Sutherland-Hodgman; plot outlines are convex: triangle, tapered, drawn)
  const clipToPlot = (x0: number, y0: number, x1: number, y1: number): Pt[] | null => {
    let out: Pt[] = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]];
    if (!plotPoly) return out;
    let area2 = 0;
    for (let i = 0; i < plotPoly.length; i++) {
      const [ax, ay] = plotPoly[i], [bx, by] = plotPoly[(i + 1) % plotPoly.length];
      area2 += ax * by - bx * ay;
    }
    const ccw = area2 > 0;
    for (let i = 0; i < plotPoly.length && out.length; i++) {
      const [ax, ay] = plotPoly[i], [bx, by] = plotPoly[(i + 1) % plotPoly.length];
      const side = (p: Pt) => ((bx - ax) * (p[1] - ay) - (by - ay) * (p[0] - ax)) * (ccw ? 1 : -1);
      const inp = out;
      out = [];
      for (let k = 0; k < inp.length; k++) {
        const P = inp[k], Q = inp[(k + 1) % inp.length];
        const sp = side(P), sq = side(Q);
        if (sp >= 0) out.push(P);
        if ((sp >= 0) !== (sq >= 0)) {
          const t = sp / (sp - sq);
          out.push([P[0] + (Q[0] - P[0]) * t, P[1] + (Q[1] - P[1]) * t]);
        }
      }
    }
    return out.length >= 3 ? out : null;
  };
  if (plotPoly) {
    // the plot first (plain ground), then the lawns / paving / pool inside it
    const plotGround = extrude(plotPoly, [], 0, 0.02, mat('#CFC9BE', { roughness: 0.95 }, 'terrace', 4));
    root.add(plotGround);
    walkable.push(plotGround);
  }
  const waterM = new THREE.MeshPhysicalMaterial({ color: '#4FA3D1', roughness: 0.08, metalness: 0.05, transmission: 0.25, transparent: true, opacity: 0.88 });
  for (const s of sc.site) {
    if (plotPoly && s.kind !== 'ramp') {
      const poly = clipToPlot(s.x0, s.y0, s.x1, s.y1);
      if (!poly) continue;
      const kind = String(s.kind);
      const m = extrude(poly, [], 0, kind === 'lawn' ? 0.05 : kind === 'pool' ? 0.06 : 0.12,
        kind === 'lawn' ? mat('#76A656', { roughness: 0.95 }, 'grass', 4)
          : kind === 'pool' ? waterM : mat('#B9B4AA', { roughness: 0.85 }, 'terrace', 3));
      root.add(m);
      if (kind !== 'pool') walkable.push(m);
      continue;
    }
    if (String(s.kind) === 'pool') {
      // water a little below the deck, with a stone coping
      root.add(boxMesh(s.x0, s.y0, s.x1, s.y1, 0, 0.06, waterM));
      const cop = mat('#E7E1D6', { roughness: 0.8 }, 'stone', 1);
      root.add(boxMesh(s.x0 - 0.5, s.y0 - 0.5, s.x1 + 0.5, s.y0, 0, 0.2, cop));
      root.add(boxMesh(s.x0 - 0.5, s.y1, s.x1 + 0.5, s.y1 + 0.5, 0, 0.2, cop));
      root.add(boxMesh(s.x0 - 0.5, s.y0, s.x0, s.y1, 0, 0.2, cop));
      root.add(boxMesh(s.x1, s.y0, s.x1 + 0.5, s.y1, 0, 0.2, cop));
      continue;
    }
    if (plotPoly && !inPlot((s.x0 + s.x1) / 2, (s.y0 + s.y1) / 2)) continue;
    if (s.kind === 'ramp') {
      const z0 = s.z0 ?? 0.12, z1 = s.z1 ?? z0, len = Math.abs(s.y1 - s.y0), rise = z1 - z0, t = 0.3;
      const slope = new THREE.Mesh(new THREE.BoxGeometry(Math.abs(s.x1 - s.x0), t, Math.hypot(len, rise)), mat('#B9B4AA', { roughness: 0.85 }, 'terrace', 3));
      slope.rotation.x = Math.atan2(rise, len);
      slope.position.set((s.x0 + s.x1) / 2, (z0 + z1) / 2 - t / 2, -(s.y0 + s.y1) / 2);
      slope.castShadow = true; slope.receiveShadow = true;
      root.add(slope); walkable.push(slope);
      continue;
    }
    const isLawn = s.kind === 'lawn';
    const m = boxMesh(
      s.x0, s.y0, s.x1, s.y1, 0, isLawn ? 0.05 : 0.12,
      isLawn ? mat('#76A656', { roughness: 0.95 }, 'grass', 4) : mat('#B9B4AA', { roughness: 0.85 }, 'terrace', 3)
    );
    root.add(m); walkable.push(m);
  }

  // Boundary wall / street front matching front elevation (with muted coping & Spanish details)
  const bw = mat(wallBaseHex, { roughness: 0.9 }, 'plaster', 3);
  const b = sc.boundary;
  const gate = b.gate;
  if (sc.front) {
    // a box on the house goes with its floor (or with that floor's roof edge), so "show up to floor N"
    // and the cut-away views hide the bands / frames of the floors above; site boxes stay with the site
    const lvSorted = [...sc.levels].sort((a, b) => a.z0 - b.z0);
    const houseFacadeGroup = (bx: { kind: string; z0: number; z1: number }): THREE.Object3D => {
      if (bx.kind === 'boundary_wall' || bx.kind === 'gate' || lvSorted.length === 0) return root;
      if (bx.z0 < (lvSorted[0].z0 ?? 0) + 0.5 && bx.z1 < (lvSorted[1]?.z0 ?? 1e9) - 1.0) return root;
      let li = 0;
      for (let i = 0; i < lvSorted.length; i++) if (lvSorted[i].z0 <= bx.z0 + 0.01) li = i;
      const L = lvSorted[li];
      const next = lvSorted[li + 1];
      const topOfFloor = next ? next.z0 : L.z0 + L.wall_h;
      // a band at (or just under) the slab over this floor is part of that roof edge
      if (topOfFloor - bx.z0 <= 2.0 || bx.z0 >= L.z0 + L.wall_h - 0.5) return ceil(L.level);
      return lvl(L.level);
    };
    for (const bx0 of sc.front.boxes) {
      let bx = bx0;
      if (plotPoly && bx.z0 < 0.5) {
        if (bx.y0 < 1.0 && (bx.kind === 'boundary_wall' || bx.kind === 'pier' || bx.kind === 'coping')) {
          if (bx.x1 <= frontSpan[0] + 0.05 || bx.x0 >= frontSpan[1] - 0.05) continue;
          bx = { ...bx, x0: Math.max(bx.x0, frontSpan[0]), x1: Math.min(bx.x1, frontSpan[1]) };
        } else if (!inPlot((bx.x0 + bx.x1) / 2, (bx.y0 + bx.y1) / 2)) continue;
      }
      const isMetal = bx.kind === 'gate' || bx.kind === 'frame' || bx.kind === 'fin';
      const bxColor =
        bx.kind === 'boundary_wall'
          ? wallBaseHex
          : isSpanish && isLoud(bx.color)
            ? '#DFD7C8'
            : bx.color;
      const m = bx.kind === 'glass_slot'
        ? new THREE.MeshPhysicalMaterial({ color: bxColor, metalness: 0.1, roughness: 0.08, transmission: 0.7, transparent: true, opacity: 0.45 })
        : bx.kind === 'light'
          ? mat(bxColor, { emissive: new THREE.Color('#FFD28A'), emissiveIntensity: 0.85 })
          : mat(bxColor, isMetal ? { metalness: 0.6, roughness: 0.38 } : { roughness: 0.88 }, isMetal ? undefined : 'plaster', 2);
      houseFacadeGroup(bx).add(boxMesh(bx.x0, bx.y0, bx.x1, bx.y1, bx.z0, bx.z1, m));
    }
    if (isSpanish) {
      // Spanish tile coping along boundary wall & magenta bougainvillea clusters
      const tileCopingM = mat('#A0522D', { roughness: 0.6 }, 'roof_tile', 2);
      const bougM = mat('#C2185B', { roughness: 0.85 });
      const leafM2 = mat('#3E6B2E', { roughness: 0.9 });
      const gx0 = gate ? gate[0] : W * 0.35;
      const gx1 = gate ? gate[1] : W * 0.75;
      if (gx0 > 1) root.add(boxMesh(-0.15, -0.1, gx0, b.t + 0.1, b.h_front, b.h_front + 0.35, tileCopingM));
      if (W - gx1 > 1) root.add(boxMesh(gx1, -0.1, W + 0.15, b.t + 0.1, b.h_front, b.h_front + 0.35, tileCopingM));
      for (const bxPos of [1.6, 3.2, W - 2.0]) {
        if (bxPos < gx0 - 0.5 || bxPos > gx1 + 0.5) {
          const cl = new THREE.Mesh(new THREE.IcosahedronGeometry(0.9, 1), bougM);
          cl.position.set(bxPos, b.h_front + 0.45, -b.t / 2);
          cl.castShadow = true;
          root.add(cl);
          const gl = new THREE.Mesh(new THREE.IcosahedronGeometry(0.75, 1), leafM2);
          gl.position.set(bxPos + 0.6, b.h_front + 0.3, -b.t / 2);
          root.add(gl);
        }
      }
    }
    sc.front.trees.forEach((t, idx) => {
      if (plotPoly && t.y >= 0 && !inPlot(t.x, t.y)) return;
      const kind = isSpanish ? (idx % 2 === 0 ? 'palm' : 'olive') : 'broadleaf';
      root.add(buildRealisticTree(kind, t.x, t.y, t.trunk_h, t.r, idx + 1.37, mat));
    });
    // Low shrubs along front lawn edge
    const shrubM1 = mat('#4A7836', { roughness: 0.9 });
    const shrubM2 = mat('#3E6B2E', { roughness: 0.9 });
  for (const s of sc.site) {
    if (plotPoly && s.kind === 'lawn') continue;
      if (!s.kind.includes('lawn')) continue;
      const span = s.x1 - s.x0;
      if (span < 4) continue;
      const count = Math.min(4, Math.max(2, Math.floor(span / 4)));
      for (let i = 0; i < count; i++) {
        const sx = s.x0 + 1.4 + ((span - 2.8) * i) / Math.max(1, count - 1);
        const sy = s.y0 + 1.1;
        const sh = new THREE.Mesh(noisyBlobGeo(0.75 + (i % 2) * 0.2, i * 2.1 + 7), i % 2 === 0 ? shrubM1 : shrubM2);
        sh.position.set(sx, 0.55, -sy);
        sh.scale.set(1.15, 0.72, 1.0);
        sh.castShadow = true;
        sh.receiveShadow = true;
        root.add(sh);
      }
    }
  } else if (gate) {
    if (gate[0] > 0.2) root.add(boxMesh(0, 0, gate[0], b.t, 0, b.h_front, bw));
    if (W - gate[1] > 0.2) root.add(boxMesh(gate[1], 0, W, b.t, 0, b.h_front, bw));
    const gm = mat(pal.gate_color || '#1E293B', { metalness: 0.55, roughness: 0.35 });
    for (let x = gate[0] + 0.5; x < gate[1] - 0.3; x += 0.6) root.add(boxMesh(x, 0.2, x + 0.12, 0.32, 0.3, b.h_front - 0.2, gm));
    root.add(boxMesh(gate[0], 0.15, gate[1], 0.4, b.h_front - 0.4, b.h_front - 0.2, gm));
  } else root.add(boxMesh(0, 0, W, b.t, 0, b.h_front, bw));

  if (plotPoly) {
    const gm = mat(pal.gate_color || '#1E293B', { metalness: 0.55, roughness: 0.35 });
    const addWallSeg = (ax: number, ay: number, bx: number, by: number, h: number) => {
      const len = Math.hypot(bx - ax, by - ay);
      if (len < 0.2) return;
      const mesh = new THREE.Mesh(new THREE.BoxGeometry(len, h, b.t), bw);
      mesh.position.set((ax + bx) / 2, h / 2, -((ay + by) / 2));
      mesh.rotation.y = Math.atan2(by - ay, bx - ax);
      mesh.castShadow = true;
      mesh.receiveShadow = true;
      root.add(mesh);
    };
    for (let i = 0; i < plotPoly.length; i++) {
      const [ax, ay] = plotPoly[i];
      const [bx, by] = plotPoly[(i + 1) % plotPoly.length];
      const isFrontEdge = Math.abs(ay) < 0.6 && Math.abs(by) < 0.6;
      if (isFrontEdge && gate) {
        const minX = Math.min(ax, bx), maxX = Math.max(ax, bx);
        if (gate[0] > minX + 0.2) addWallSeg(minX, 0, gate[0], 0, b.h_front);
        if (maxX > gate[1] + 0.2) addWallSeg(gate[1], 0, maxX, 0, b.h_front);
        for (let x = gate[0] + 0.5; x < gate[1] - 0.3; x += 0.6) {
          root.add(boxMesh(x, 0.2, x + 0.12, 0.32, 0.3, b.h_front - 0.2, gm));
        }
        root.add(boxMesh(gate[0], 0.15, gate[1], 0.4, b.h_front - 0.4, b.h_front - 0.2, gm));
      } else {
        addWallSeg(ax, ay, bx, by, isFrontEdge ? b.h_front : b.h);
      }
    }
  } else {
    root.add(boxMesh(0, 0, b.t, L, 0, b.h, bw));
    root.add(boxMesh(W - b.t, 0, W, L, 0, b.h, bw));
    root.add(boxMesh(0, L - b.t, W, L, 0, b.h, bw));
  }

  // Plinth & car porch base (2 ft stone/terracotta band on Spanish)
  const plinthM = mat(isSpanish ? '#A97C5E' : (pal.plinth_color || '#9CA3AF'), { roughness: 0.88 }, isSpanish ? 'stone' : 'plaster', 2);
  for (const p of sc.plinth || []) { const m = extrude(p, [], 0, H.plinth, plinthM); root.add(m); walkable.push(m); }
  for (const pb of sc.porch_base || []) { const m = extrude(pb.poly, [], 0, pb.h, plinthM); root.add(m); walkable.push(m); }

  // Floors: terraces/balconies get paving tiles, never grass
  for (const f of sc.floors) {
    const isTerrace = f.finish === 'terrace_tile' || f.finish === 'paving' || /terrace|balcony|porch|patio/i.test(f.room || '');
    const texKind: TexKind = isTerrace ? 'terrace' : f.finish === 'wood' ? 'wood' : 'tile';
    const col = isTerrace ? (FINISH.terrace_tile || '#C98F6B') : (FINISH[f.finish] || '#E5E1D8');
    const m = boxMesh(f.x0, f.y0, f.x1, f.y1, f.z - 0.1, f.z + 0.03, mat(col, { roughness: isTerrace ? 0.65 : 0.45 }, texKind, 3));
    lvl(f.level).add(m); walkable.push(m);
  }

  // Merged slabs: muted stone/wall colour, never saturated orange
  const slabM = mat(slabHex, { roughness: 0.88 }, 'plaster', 2);
  const edgeLineMat = new THREE.LineBasicMaterial({
    color: '#1E293B',
    transparent: true,
    opacity: 0,
    depthWrite: false,
  });

  // Soft contact shadow under main building footprint
  if (sc.slabs.length > 0 || sc.walls.length > 0) {
    const xs = sc.slabs.length
      ? sc.slabs.flatMap((s) => [s.x0, s.x1])
      : sc.walls.flatMap((w) => w.outer.map((p) => p[0]));
    const ys = sc.slabs.length
      ? sc.slabs.flatMap((s) => [s.y0, s.y1])
      : sc.walls.flatMap((w) => w.outer.map((p) => p[1]));
    const bx0 = Math.min(...xs) - 3;
    const bx1 = Math.max(...xs) + 3;
    const by0 = Math.min(...ys) - 3;
    const by1 = Math.max(...ys) + 3;
    const c = document.createElement('canvas');
    c.width = 256;
    c.height = 256;
    const ctx2 = c.getContext('2d');
    if (ctx2) {
      const grad = ctx2.createRadialGradient(128, 128, 18, 128, 128, 124);
      grad.addColorStop(0, 'rgba(12, 16, 20, 0.42)');
      grad.addColorStop(0.55, 'rgba(12, 16, 20, 0.20)');
      grad.addColorStop(1, 'rgba(12, 16, 20, 0)');
      ctx2.fillStyle = grad;
      ctx2.fillRect(0, 0, 256, 256);
    }
    const contactTex = new THREE.CanvasTexture(c);
    const contactPlane = new THREE.Mesh(
      new THREE.PlaneGeometry(bx1 - bx0, by1 - by0),
      new THREE.MeshBasicMaterial({ map: contactTex, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -1 })
    );
    contactPlane.rotation.x = -Math.PI / 2;
    contactPlane.position.set((bx0 + bx1) / 2, 0.03, -(by0 + by1) / 2);
    root.add(contactPlane);
  }

  for (const s of sc.slabs) {
    const slabMesh = boxMesh(s.x0, s.y0, s.x1, s.y1, s.z, s.z + s.t, slabM);
    slabMesh.add(new THREE.LineSegments(new THREE.EdgesGeometry(slabMesh.geometry, 28), edgeLineMat));
    ceil(s.level).add(slabMesh);
  }

  // R3b Section C: Spanish style roof recipe — flat top terrace + 3ft sloped barrel-tile eave band + vigas,
  // 4-sided hip roof on mumty with 1.5ft overhang + ridge cap, water tank behind parapet on main terrace.
  const nonMumtyLevels = sc.levels.filter((l) => !l.roof).map((l) => l.level);
  const topMainLv = nonMumtyLevels.length > 0 ? Math.max(...nonMumtyLevels) : 0;
  const topMainSlabs = sc.slabs.filter((s) => s.level === topMainLv);
  if (isSpanish && sc.slabs.length > 0) {
    const roofTileM = mat('#A0522D', { roughness: 0.6 }, 'roof_tile', 3);
    const vigaM = mat('#4A2E1F', { roughness: 0.7 }, 'wood', 1);
    const ridgeM = mat('#8E4425', { roughness: 0.65 });
    if (topMainSlabs.length > 0) {
      const rx0 = Math.min(...topMainSlabs.map((s) => s.x0));
      const ry0 = Math.min(...topMainSlabs.map((s) => s.y0));
      const rx1 = Math.max(...topMainSlabs.map((s) => s.x1));
      const ry1 = Math.max(...topMainSlabs.map((s) => s.y1));
      const rz = Math.max(...topMainSlabs.map((s) => s.z + s.t));
      const eaveGroup = new THREE.Group();
      const depth = 3.0;
      const slopeRad = (25 * Math.PI) / 180;
      const rise = Math.sin(slopeRad) * depth;
      const run = Math.cos(slopeRad) * depth;
      const makeBand = (w: number, cx: number, cy: number, cz: number, rotY: number) => {
        const g = new THREE.Group();
        const tile = new THREE.Mesh(new THREE.BoxGeometry(w, 0.28, depth), roofTileM);
        tile.rotation.x = slopeRad;
        tile.castShadow = true;
        tile.receiveShadow = true;
        g.add(tile);
        const fascia = new THREE.Mesh(new THREE.BoxGeometry(w, 0.32, 0.25), slabM);
        fascia.position.set(0, -rise * 0.45, run * 0.48);
        g.add(fascia);
        g.position.set(cx, cy + rise * 0.35, cz);
        g.rotation.y = rotY;
        return g;
      };
      // sloped eave band only along the outer edges of the roof (an L-shaped or stepped roof no longer gets a
      // band floating across the open terrace): each slab edge minus the parts shared with a neighbour slab
      const free = (a0: number, a1: number, cuts: [number, number][]) => {
        let segs: [number, number][] = [[a0, a1]];
        for (const [c0, c1] of cuts) {
          const nxt: [number, number][] = [];
          for (const [s0, s1] of segs) {
            if (c1 <= s0 + 0.05 || c0 >= s1 - 0.05) { nxt.push([s0, s1]); continue; }
            if (c0 > s0 + 0.05) nxt.push([s0, c0]);
            if (c1 < s1 - 0.05) nxt.push([c1, s1]);
          }
          segs = nxt;
        }
        return segs.filter(([s0, s1]) => s1 - s0 >= 1.0);
      };
      const near = (a: number, b: number) => Math.abs(a - b) < 0.6;
      const ext = run * 0.7;
      for (const s0 of topMainSlabs) {
        const others = topMainSlabs.filter((o) => o !== s0);
        // front edge (y0)
        for (const [a, b] of free(s0.x0, s0.x1, others.filter((o) => near(o.y1, s0.y0)).map((o) => [o.x0, o.x1] as [number, number]))) {
          eaveGroup.add(makeBand(b - a + ext * 2, (a + b) / 2, rz, -s0.y0 + run * 0.35, 0));
          for (let vx = a + 1.5; vx <= b - 1.5; vx += 3.0) {
            eaveGroup.add(boxMesh(vx - 0.16, s0.y0 - 1.4, vx + 0.16, s0.y0 + 0.2, rz - 0.55, rz - 0.2, vigaM));
          }
        }
        // back edge (y1)
        for (const [a, b] of free(s0.x0, s0.x1, others.filter((o) => near(o.y0, s0.y1)).map((o) => [o.x0, o.x1] as [number, number]))) {
          eaveGroup.add(makeBand(b - a + ext * 2, (a + b) / 2, rz, -s0.y1 - run * 0.35, Math.PI));
        }
        // left edge (x0)
        for (const [a, b] of free(s0.y0, s0.y1, others.filter((o) => near(o.x1, s0.x0)).map((o) => [o.y0, o.y1] as [number, number]))) {
          eaveGroup.add(makeBand(b - a + ext * 2, s0.x0 - run * 0.35, rz, -(a + b) / 2, -Math.PI / 2));
        }
        // right edge (x1)
        for (const [a, b] of free(s0.y0, s0.y1, others.filter((o) => near(o.x0, s0.x1)).map((o) => [o.y0, o.y1] as [number, number]))) {
          eaveGroup.add(makeBand(b - a + ext * 2, s0.x1 + run * 0.35, rz, -(a + b) / 2, Math.PI / 2));
        }
      }
      ceil(topMainLv).add(eaveGroup);
    }

    const mumtyLevels = sc.levels.filter((l) => l.roof).map((l) => l.level);
    for (const mlv of mumtyLevels) {
      const mSlabs = sc.slabs.filter((s) => s.level === mlv);
      // group slabs that touch (a mumty can be stair + landing slabs)
      const groups: (typeof mSlabs)[] = [];
      const touch = (a: (typeof mSlabs)[number], b: (typeof mSlabs)[number]) =>
        a.x0 <= b.x1 + 0.3 && b.x0 <= a.x1 + 0.3 && a.y0 <= b.y1 + 0.3 && b.y0 <= a.y1 + 0.3;
      for (const sl of mSlabs) {
        const hit = groups.filter((g) => g.some((o) => touch(o, sl)));
        const merged = [sl, ...hit.flat()];
        for (const h of hit) groups.splice(groups.indexOf(h), 1);
        groups.push(merged);
      }
      for (const g of groups) {
        const area = g.reduce((acc, o) => acc + (o.x1 - o.x0) * (o.y1 - o.y0), 0);
        const gx0 = Math.min(...g.map((o) => o.x0)), gy0 = Math.min(...g.map((o) => o.y0));
        const gx1 = Math.max(...g.map((o) => o.x1)), gy1 = Math.max(...g.map((o) => o.y1));
        // an L-shaped group gets one roof per slab; a rectangular one gets one roof
        const parts = area >= 0.85 * (gx1 - gx0) * (gy1 - gy0) ? [{ x0: gx0, y0: gy0, x1: gx1, y1: gy1, z: Math.max(...g.map((o) => o.z + o.t)) }]
          : g.map((o) => ({ x0: o.x0, y0: o.y0, x1: o.x1, y1: o.y1, z: o.z + o.t }));
        for (const r of parts) {
          const mw = r.x1 - r.x0, md = r.y1 - r.y0;
          const rise = Math.min(2.4, Math.max(1.4, Math.min(mw, md) * 0.28));
          const hipGroup = new THREE.Group();
          hipGroup.add(pitchedRoofCap(r.x0, r.y0, r.x1, r.y1, r.z, rise, roofTileM, 0.9));
          const ridgeLen = Math.max(0.6, Math.abs(mw - md) * 0.85);
          const cx = (r.x0 + r.x1) / 2, cy = (r.y0 + r.y1) / 2;
          hipGroup.add(
            mw >= md
              ? boxMesh(cx - ridgeLen / 2, cy - 0.25, cx + ridgeLen / 2, cy + 0.25, r.z + rise - 0.05, r.z + rise + 0.2, ridgeM)
              : boxMesh(cx - 0.25, cy - ridgeLen / 2, cx + 0.25, cy + ridgeLen / 2, r.z + rise - 0.05, r.z + rise + 0.2, ridgeM)
          );
          ceil(mlv).add(hipGroup);
        }
      }
    }
  }

  // Overhead water tank: for Spanish, sit behind parapet on main terrace; otherwise on mumty
  const mumtyLvObj = sc.levels.find((l) => l.roof);
  if (mumtyLvObj) {
    const mSlabs = sc.slabs.filter((s) => s.level === mumtyLvObj.level);
    if (mSlabs.length > 0) {
      const ms = mSlabs[0];
      const standM = mat('#64748B', { roughness: 0.55, metalness: 0.4 });
      const tankM = mat('#E2E8F0', { roughness: 0.35, metalness: 0.1 });
      if (isSpanish && topMainSlabs.length > 0) {
        const ts = topMainSlabs[0];
        const tz = ts.z + ts.t;
        const tx = ts.x1 - 4.2, ty = ts.y1 - 4.2;
        const tg = ceil(topMainLv);
        tg.add(boxMesh(tx - 1.8, ty - 1.4, tx + 1.8, ty + 1.4, tz, tz + 0.5, standM));
        const cyl = new THREE.Mesh(new THREE.CylinderGeometry(1.2, 1.2, 2.8, 20), tankM);
        cyl.position.set(tx, tz + 1.9, -ty);
        cyl.castShadow = true;
        tg.add(cyl);
      } else {
        const mz = ms.z + ms.t;
        const cx = (ms.x0 + ms.x1) / 2, cy = (ms.y0 + ms.y1) / 2;
        const tankGroup = ceil(mumtyLvObj.level);
        tankGroup.add(boxMesh(cx - 2.2, cy - 1.6, cx + 2.2, cy + 1.6, mz, mz + 0.5, standM));
        const cyl = new THREE.Mesh(new THREE.CylinderGeometry(1.4, 1.4, 3.2, 20), tankM);
        cyl.position.set(cx, mz + 2.1, -cy);
        cyl.castShadow = true;
        tankGroup.add(cyl);
        const mumtyRailM = mat(pal.rail || '#1E293B', { metalness: 0.6, roughness: 0.4 });
        const corners: Pt[] = [[ms.x0, ms.y0], [ms.x1, ms.y0], [ms.x1, ms.y1], [ms.x0, ms.y1], [ms.x0, ms.y0]];
        for (let i = 0; i < 4; i++) {
          tankGroup.add(segMesh(corners[i], corners[i + 1], 0.12, mz + 1.4, mz + 1.55, mumtyRailM));
        }
      }
    }
  }

  // Walls (plaster texture, roughness 0.9)
  const plasterTex = makeTexture('plaster', '#FFFFFF', 3);
  const enclosed = (lv: number) => sc.rooms.filter((q) => q.level === lv && q.enclosed !== false);
  const insideAt = (lv: number) => {
    const rs = enclosed(lv);
    return (px: number, py: number) => rs.some((q) => px > q.x0 && px < q.x1 && py > q.y0 && py < q.y1);
  };
  for (const w of sc.walls) {
    const wCol = w.level >= 1 ? wallUpperHex : wallBaseHex;
    const m = extrude(w.outer, w.holes, w.z0, w.h, mat(wCol, { roughness: 0.9 }, 'plaster', 3));
    paintWalls(m, wCol, INTERIOR_WALL, insideAt(w.level), plasterTex);
    m.add(new THREE.LineSegments(new THREE.EdgesGeometry(m.geometry, 28), edgeLineMat));
    lvl(w.level).add(m);
    (wallsByLevel[w.level] = wallsByLevel[w.level] || []).push(m);
  }

  // Openings: sill, lintel, physical glass, walnut/steel frame, stucco surround & Spanish grilles
  const frameM = mat(frameHex, { metalness: isSpanish ? 0.08 : 0.4, roughness: isSpanish ? 0.6 : 0.4 }, isSpanish ? 'wood' : undefined, 1);
  const sillM = mat(isSpanish ? '#C9A88C' : '#CBD5E1', { roughness: 0.78 }, 'stone', 1);
  const surroundM = mat('#F4EDE0', { roughness: 0.88 }, 'plaster', 1);
  const grilleM = mat('#1E2328', { metalness: 0.6, roughness: 0.4 });
  const glassM = new THREE.MeshPhysicalMaterial({
    color: pal.glass_color || '#93C5FD',
    transparent: true,
    opacity: 0.55,
    metalness: 0.15,
    roughness: 0.06,
    transmission: 0.65,
    ior: 1.5,
    thickness: 0.15,
  });
  const shapeOf = pal.opening_shape || 'rect';
  for (const o of sc.openings) {
    const g = lvl(o.level);
    const wallC = o.level >= 1 ? wallUpperHex : wallBaseHex;
    const wallM = mat(wallC, { roughness: 0.9 }, 'plaster', 3);
    const inside = insideAt(o.level);
    const piece = (a0: number, a1: number, z0: number, z1: number, m: THREE.Material, inset = 0) => {
      const t0 = o.t0 + inset, t1 = o.t1 - inset;
      const mesh = o.orient === 'h' ? boxMesh(a0, t0, a1, t1, z0, z1, m) : boxMesh(t0, a0, t1, a1, z0, z1, m);
      paintWalls(mesh, wallC, INTERIOR_WALL, inside, plasterTex);
      g.add(mesh);
      (wallsByLevel[o.level] = wallsByLevel[o.level] || []).push(mesh);
      return mesh;
    };
    const arched = (shapeOf === 'arched' || shapeOf === 'cusped') && (o.kind === 'window' || o.kind.startsWith('main'));
    let spring = o.head;
    if (arched) {
      const w = o.e - o.s;
      spring = o.head - 0.6 * (w / 2);
      const over = spring + archApex(shapeOf, w) - (o.top - 0.25);
      if (over > 0) spring -= over;
      spring = Math.max(o.sill + 1.0, spring);
    }
    const inPlane = (obj: THREE.Object3D) => {
      const grp = new THREE.Group();
      grp.add(obj);
      if (o.orient === 'h') grp.position.set(0, o.z0, -o.t1);
      else { grp.rotation.y = Math.PI / 2; grp.position.set(o.t0, o.z0, 0); }
      return grp;
    };
    if (o.sill > 0) piece(o.s, o.e, o.z0, o.z0 + o.sill, wallM);
    if (arched) {
      const T = o.t1 - o.t0;
      const curve = archCurve(shapeOf, o.s, o.e, spring);
      const infill = new THREE.Shape();
      infill.moveTo(o.s, spring); infill.lineTo(o.s, o.top); infill.lineTo(o.e, o.top); infill.lineTo(o.e, spring);
      for (const [u, v] of curve) infill.lineTo(u, v);
      const im = new THREE.Mesh(new THREE.ExtrudeGeometry(infill, { depth: T, bevelEnabled: false }), wallM);
      im.castShadow = true; im.receiveShadow = true;
      g.add(inPlane(im));
      paintWalls(im, wallC, INTERIOR_WALL, inside);
      (wallsByLevel[o.level] = wallsByLevel[o.level] || []).push(im);
      if (o.kind === 'window') {
        const head = new THREE.Shape();
        head.moveTo(o.e, spring);
        for (const [u, v] of curve) head.lineTo(u, v);
        const hg = new THREE.Mesh(new THREE.ExtrudeGeometry(head, { depth: 0.06, bevelEnabled: false }), glassM);
        hg.position.z = T / 2 - 0.03;
        g.add(inPlane(hg));
        for (let i = 0; i < curve.length - 1; i++) {
          const [u0, v0] = curve[i], [u1, v1] = curve[i + 1];
          const seg = new THREE.Mesh(new THREE.BoxGeometry(Math.hypot(u1 - u0, v1 - v0) + 0.05, 0.18, 0.2), frameM);
          seg.position.set((u0 + u1) / 2, (v0 + v1) / 2, T / 2);
          seg.rotation.z = Math.atan2(v1 - v0, u1 - u0);
          g.add(inPlane(seg));
        }
      }
    } else if (o.top > o.head) piece(o.s, o.e, o.z0 + o.head, o.z0 + o.top, wallM);
    if (o.kind === 'window' || o.kind === 'ventilator') {
      const top = arched && o.kind === 'window' ? spring : o.head;
      const mid = (o.t0 + o.t1) / 2;
      // Projecting 3D window sill ledge on windows
      if (o.kind === 'window' && o.sill > 0) {
        const sillZ0 = o.z0 + o.sill - 0.18;
        const sillZ1 = o.z0 + o.sill + 0.02;
        const sillMesh = o.orient === 'h'
          ? boxMesh(o.s - 0.15, o.t0 - 0.22, o.e + 0.15, o.t1 + 0.22, sillZ0, sillZ1, sillM)
          : boxMesh(o.t0 - 0.22, o.s - 0.15, o.t1 + 0.22, o.e + 0.15, sillZ0, sillZ1, sillM);
        g.add(sillMesh);
      }
      const glass = o.orient === 'h' ? boxMesh(o.s, mid - 0.03, o.e, mid + 0.03, o.z0 + o.sill, o.z0 + top, glassM)
        : boxMesh(mid - 0.03, o.s, mid + 0.03, o.e, o.z0 + o.sill, o.z0 + top, glassM);
      glass.castShadow = false;
      g.add(glass);
      const fr = 0.18;
      const fb = (a0: number, a1: number, z0: number, z1: number) => g.add(o.orient === 'h'
        ? boxMesh(a0, mid - 0.11, a1, mid + 0.11, z0, z1, frameM) : boxMesh(mid - 0.11, a0, mid + 0.11, a1, z0, z1, frameM));
      fb(o.s, o.e, o.z0 + o.sill, o.z0 + o.sill + fr); fb(o.s, o.e, o.z0 + top - fr, o.z0 + top);
      fb(o.s, o.s + fr, o.z0 + o.sill, o.z0 + top); fb(o.e - fr, o.e, o.z0 + o.sill, o.z0 + top);
      if (o.e - o.s > 3) fb((o.s + o.e) / 2 - fr / 2, (o.s + o.e) / 2 + fr / 2, o.z0 + o.sill, o.z0 + top);
      if (isSpanish && o.kind === 'window') {
        // 6-inch stucco surround around window sides + wrought-iron grille on ground floor
        const trim = 0.45;
        g.add(o.orient === 'h'
          ? boxMesh(o.s - trim, o.t0 - 0.08, o.s, o.t1 + 0.08, o.z0 + o.sill, o.z0 + top, surroundM)
          : boxMesh(o.t0 - 0.08, o.s - trim, o.t1 + 0.08, o.s, o.z0 + o.sill, o.z0 + top, surroundM));
        g.add(o.orient === 'h'
          ? boxMesh(o.e, o.t0 - 0.08, o.e + trim, o.t1 + 0.08, o.z0 + o.sill, o.z0 + top, surroundM)
          : boxMesh(o.t0 - 0.08, o.e, o.t1 + 0.08, o.e + trim, o.z0 + o.sill, o.z0 + top, surroundM));
        if (o.level === 0) {
          for (let gx = o.s + 0.6; gx < o.e - 0.3; gx += 0.6) {
            g.add(o.orient === 'h'
              ? boxMesh(gx - 0.03, o.t0 - 0.04, gx + 0.03, o.t0 + 0.04, o.z0 + o.sill, o.z0 + top, grilleM)
              : boxMesh(o.t0 - 0.04, gx - 0.03, o.t0 + 0.04, gx + 0.03, o.z0 + o.sill, o.z0 + top, grilleM));
          }
        }
      }
    }
  }

  // Door leaves with metallic handles
  const leafM = mat(pal.wood_accent || '#8B5A2B', { roughness: 0.6 }, 'wood', 1);
  const handleM = mat('#D4D8DF', { metalness: 0.85, roughness: 0.2 });
  for (const lf of sc.leaves) {
    lvl(lf.level).add(segMesh(lf.hinge, lf.tip, 0.15, lf.z0, lf.z0 + lf.h, leafM));
    const hx = lf.hinge[0] + (lf.tip[0] - lf.hinge[0]) * 0.85;
    const hy = lf.hinge[1] + (lf.tip[1] - lf.hinge[1]) * 0.85;
    lvl(lf.level).add(boxMesh(hx - 0.08, hy - 0.14, hx + 0.08, hy + 0.14, lf.z0 + 3.1, lf.z0 + 3.35, handleM));
  }

  // Stairs with handrail
  const stepM = mat('#CFC8BC', { roughness: 0.65 }, 'tile', 1);
  const handM = mat(pal.rail || '#1E293B', { metalness: 0.5, roughness: 0.35 });
  const rod = (p: THREE.Vector3, q: THREE.Vector3, r: number, m: THREE.Material) => {
    const len = p.distanceTo(q);
    const mesh = new THREE.Mesh(new THREE.CylinderGeometry(r, r, len, 8), m);
    mesh.position.copy(p).add(q).multiplyScalar(0.5);
    mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), q.clone().sub(p).normalize());
    return mesh;
  };
  for (const st of sc.stairs) {
    const n = st.steps.length, n1 = Math.floor(n / 2);
    st.steps.forEach((s) => {
      const m = boxMesh(s[0], s[1], s[2], s[3], s[4] - 0.55, s[4], stepM);
      lvl(st.level).add(m); walkable.push(m);
    });
    const ld = st.landing;
    const lm = boxMesh(ld[0], ld[1], ld[2], ld[3], ld[4] - 0.5, ld[4], stepM);
    lvl(st.level).add(lm); walkable.push(lm);
    for (const [a, b2] of [[0, n1 - 1], [n1, n - 1]]) {
      const sa = st.steps[a], sb = st.steps[b2];
      if (!sa || !sb) continue;
      const longY = Math.abs(sa[3] - sa[1]) < Math.abs(sa[2] - sa[0]);
      const inner = (s: number[], first: boolean) => {
        if (longY) { const x = first ? s[2] : s[0]; return new THREE.Vector3(x, s[4] + 3.0, -(s[1] + s[3]) / 2); }
        const y = first ? s[3] : s[1]; return new THREE.Vector3((s[0] + s[2]) / 2, s[4] + 3.0, -y);
      };
      const p = inner(sa, a === 0), q = inner(sb, a === 0);
      lvl(st.level).add(rod(p, q, 0.08, handM));
      for (const s of [sa, sb, st.steps[Math.floor((a + b2) / 2)]]) {
        const top = inner(s, a === 0);
        lvl(st.level).add(rod(new THREE.Vector3(top.x, s[4], top.z), top, 0.05, handM));
      }
    }
  }

  // Parapets & balcony railings with muted coping & Spanish corbels
  const parM = mat(parapetHex, { roughness: 0.9 }, 'plaster', 2);
  const copingM = mat(slabHex, { roughness: 0.78 }, 'stone', 1);
  const corbelM = mat('#4A2E1F', { roughness: 0.7 }, 'wood', 1);
  const railM = mat(pal.rail || '#1E2328', { metalness: 0.6, roughness: 0.4 });
  const railGlass = new THREE.MeshPhysicalMaterial({ color: '#BFE3F5', transparent: true, opacity: 0.4, roughness: 0.08, transmission: 0.65 });
  for (const p of sc.parapets) {
    const g = lvl(p.level);
    for (let i = 0; i < p.line.length - 1; i++) {
      const a = p.line[i], b2 = p.line[i + 1];
      if (p.kind === 'parapet') {
        const m = segMesh(a, b2, 0.5, p.z0, p.z0 + p.h, parM);
        g.add(m); (wallsByLevel[p.level] = wallsByLevel[p.level] || []).push(m);
        g.add(segMesh(a, b2, 0.64, p.z0 + p.h, p.z0 + p.h + 0.16, copingM));
      } else {
        const m = segMesh(a, b2, 0.45, p.z0, p.z0 + 0.9, parM);
        g.add(m); (wallsByLevel[p.level] = wallsByLevel[p.level] || []).push(m);
        g.add(segMesh(a, b2, 0.18, p.z0 + p.h - 0.15, p.z0 + p.h, railM));
        if (pal.rail_type === 'glass') g.add(segMesh(a, b2, 0.06, p.z0 + 0.9, p.z0 + p.h - 0.15, railGlass));
        else {
          const len = Math.hypot(b2[0] - a[0], b2[1] - a[1]);
          const n = Math.max(1, Math.floor(len / 0.5));
          for (let k = 0; k <= n; k++) {
            const x = a[0] + ((b2[0] - a[0]) * k) / n, y = a[1] + ((b2[1] - a[1]) * k) / n;
            g.add(boxMesh(x - 0.04, y - 0.04, x + 0.04, y + 0.04, p.z0 + 0.9, p.z0 + p.h - 0.15, railM));
          }
          if (isSpanish && len >= 4) {
            for (const frac of [0.25, 0.5, 0.75]) {
              const cx = a[0] + (b2[0] - a[0]) * frac, cy = a[1] + (b2[1] - a[1]) * frac;
              g.add(boxMesh(cx - 0.22, cy - 0.35, cx + 0.22, cy + 0.35, p.z0 - 0.9, p.z0 - 0.1, corbelM));
            }
          }
        }
      }
    }
  }

  // Porch columns (muted wall/stone colour, never yellow)
  const colM = mat(colHex, { roughness: 0.85 }, 'plaster', 1);
  for (const c of sc.columns) lvl(0).add(boxMesh(c.x - c.w / 2, c.y - c.w / 2, c.x + c.w / 2, c.y + c.w / 2, c.z0, c.z1, colM));

  // Terracotta pots with plants on Spanish terrace/porch
  if (isSpanish && topMainSlabs.length > 0) {
    const potM = mat('#B5653A', { roughness: 0.78 });
    const plantM = mat('#3E6B2E', { roughness: 0.9 });
    const ts = topMainSlabs[0];
    for (const [px, py, pz] of [
      [ts.x0 + 2, ts.y0 + 2, ts.z + ts.t],
      [ts.x1 - 2, ts.y0 + 2, ts.z + ts.t],
      [W * 0.25, 4.0, H.plinth],
    ] as [number, number, number][]) {
      const pot = new THREE.Mesh(new THREE.CylinderGeometry(0.55, 0.38, 0.9, 10), potM);
      pot.position.set(px, pz + 0.45, -py);
      pot.castShadow = true;
      lvl(pz > H.plinth + 1 ? topMainLv : 0).add(pot);
      const bush = new THREE.Mesh(new THREE.IcosahedronGeometry(0.65, 1), plantM);
      bush.position.set(px, pz + 1.15, -py);
      bush.castShadow = true;
      lvl(pz > H.plinth + 1 ? topMainLv : 0).add(bush);
    }
  }

  // Furniture (real GLB cars for sedan/suv/supercar with fallback + porch bounds fit)
  const totalCars = sc.furniture.filter((f) => (f.type || '').includes('car')).length;
  const wantsSuper = /sports\s*car|super\s*car/i.test(brief || '');
  let carIdx = 0;
  for (const f of sc.furniture) {
    if ((f.type || '').includes('car')) {
      const idx = carIdx++;
      const ft = (f.type || '').toLowerCase();
      const carKind: CarKind =
        idx === 0 && wantsSuper
          ? 'supercar'
          : ft === 'car_suv' || ft.includes('suv')
            ? 'suv'
            : totalCars >= 2
              ? idx % 2 === 0
                ? 'sedan'
                : 'suv'
              : 'sedan';
      const holder = new THREE.Group();
      const cx = f.x + f.w / 2;
      const cy = f.y + f.l / 2;
      const fallback = furniture(f, pal, mat);
      holder.add(fallback);
      lvl(f.level).add(holder);
      if (!useGlbCars) continue;
      loadCarGlb(carKind).then((glb) => {
        if (!glb) return;
        const car = glb.clone();
        const paintHex = CAR_PAINTS[idx % CAR_PAINTS.length];
        car.traverse((obj: any) => {
          if (obj.isMesh) {
            obj.castShadow = true;
            obj.receiveShadow = true;
            if (obj.material) {
              const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
              const cloned = mats.map((m: THREE.Material) => {
                if (m.name === 'paint' && 'color' in m) {
                  const cm = m.clone() as THREE.MeshStandardMaterial;
                  cm.color.set(paintHex);
                  return cm;
                }
                return m;
              });
              obj.material = Array.isArray(obj.material) ? cloned : cloned[0];
            }
          }
        });
        car.scale.setScalar(3.2808);
        const swap = f.rot === 90 || f.rot === 270;
        const w = swap ? f.l : f.w;
        const d = swap ? f.w : f.l;
        // Clamp within furniture/porch rectangle so car never pokes through walls or gate
        const box = new THREE.Box3().setFromObject(car);
        const size = new THREE.Vector3();
        box.getSize(size);
        const fitLen = Math.max(w, d) - 0.35;
        const fitWid = Math.min(w, d) - 0.25;
        const fitFactor = Math.min(1, fitLen / Math.max(0.1, size.x), fitWid / Math.max(0.1, size.z));
        if (fitFactor < 1) car.scale.multiplyScalar(fitFactor);
        car.rotation.y = (d >= w ? -Math.PI / 2 : 0) + (f.rot * Math.PI) / 180;
        car.position.set(cx, f.z, -cy);
        holder.remove(fallback);
        holder.add(car);
        onAsyncAsset?.();
      });
    } else {
      lvl(f.level).add(furniture(f, pal, mat));
    }
  }

  return { root, byLevel, ceilings, wallsByLevel, walkable, horizonMat, horizonTex, surroundGroup, ground, plainGround, edgeLineMat };
}

export default function House3DViewer({
  sceneUrl,
  height = 560,
  brief,
}: {
  sceneUrl: string;
  height?: number;
  brief?: string;
}) {
  const mountRef = useRef<HTMLDivElement | null>(null);
  const [scene, setScene] = useState<Scene3D | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [mode, setMode] = useState<'orbit' | 'walk'>('orbit');
  const [showUpTo, setShowUpTo] = useState<number>(99);
  const [walkLevel, setWalkLevel] = useState<number>(0);
  const [room, setRoom] = useState<string>('');
  const [timeOfDay, setTimeOfDay] = useState<TimeOfDay>('noon');
  const [guidedTour, setGuidedTour] = useState(false);
  const [walkPos, setWalkPos] = useState<{ x: number; y: number; level: number }>({ x: 0, y: 0, level: 0 });
  const [quality, setQuality] = useState<QualityLevel>(() =>
    typeof window !== 'undefined' && window.innerWidth < 768 ? 'low' : 'high'
  );
  const [fpsDisplay, setFpsDisplay] = useState<number>(0);
  const [slowGraphics, setSlowGraphics] = useState<boolean>(false);
  const [houseOnly, setHouseOnly] = useState<boolean>(() => {
    try {
      return localStorage.getItem(`archicraft_house_only_${sceneUrl}`) === '1';
    } catch {
      return false;
    }
  });
  const houseOnlyInitRef = useRef<boolean>(false);
  const compassRef = useRef<HTMLDivElement | null>(null);
  const [isTouchUI, setIsTouchUI] = useState<boolean>(() =>
    typeof window !== 'undefined'
      ? window.matchMedia('(pointer: coarse)').matches || window.innerWidth < 1024
      : false
  );
  const touchJoyRef = useRef<{ x: number; y: number }>({ x: 0, y: 0 });
  const joyOriginRef = useRef<{ x: number; y: number } | null>(null);
  const lookLastRef = useRef<{ x: number; y: number } | null>(null);
  const stateRef = useRef<any>({});

  useEffect(() => {
    const check = () =>
      setIsTouchUI(window.matchMedia('(pointer: coarse)').matches || window.innerWidth < 1024);
    window.addEventListener('resize', check);
    return () => window.removeEventListener('resize', check);
  }, []);

  useEffect(() => {
    let alive = true;
    fetch(sceneUrl).then((r) => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); })
      .then((j) => { if (alive) { setError(null); setScene(j); } })
      .catch((e) => { if (alive) setError(String(e)); });
    return () => { alive = false; };
  }, [sceneUrl]);

  // Build renderer, environment, lights, and house once per scene
  useEffect(() => {
    if (!scene || !mountRef.current) return;
    const el = mountRef.current;
    const renderer = new THREE.WebGLRenderer({ antialias: quality !== 'low' });
    renderer.setPixelRatio(quality === 'low' ? 1 : Math.min(window.devicePixelRatio, 1.5));
    renderer.setSize(el.clientWidth, height);
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = quality === 'low' ? THREE.BasicShadowMap : THREE.PCFSoftShadowMap;
    renderer.shadowMap.autoUpdate = false;
    renderer.shadowMap.needsUpdate = true;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    const preset = TIME_PRESETS[timeOfDay];
    renderer.toneMappingExposure = preset.exposure;
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    el.appendChild(renderer.domElement);

    const s3 = new THREE.Scene();
    s3.background = new THREE.Color(preset.horizon);

    // Gradient sky dome (BackSide sphere, encloses 1500 ft ground disc) + soft clouds
    const skyTex = makeSkyTexture(timeOfDay);
    const skyMat = new THREE.MeshBasicMaterial({ map: skyTex || null, color: skyTex ? '#ffffff' : preset.horizon, side: THREE.BackSide, depthWrite: false, fog: false });
    const skyDome = new THREE.Mesh(new THREE.SphereGeometry(1800, 24, 16), skyMat);
    s3.add(skyDome);
    const cloudsGroup = new THREE.Group();
    s3.add(cloudsGroup);
    const cloudTex = makeCloudTexture();
    if (cloudTex) {
      const cloudMat = new THREE.SpriteMaterial({ map: cloudTex, transparent: true, opacity: 0.45, depthWrite: false, fog: false });
      for (const [cx, cy, cz, sx, sy] of [
        [-140, 140, -220, 140, 48],
        [95, 165, -260, 180, 56],
        [210, 125, -140, 130, 44],
        [-210, 130, 80, 150, 50],
        [60, 155, 220, 160, 52],
      ] as [number, number, number, number, number][]) {
        const sp = new THREE.Sprite(cloudMat);
        sp.position.set(cx, cy, cz);
        sp.scale.set(sx, sy, 1);
        cloudsGroup.add(sp);
      }
    }

    let pmrem: THREE.PMREMGenerator | null = null;
    let envTex: THREE.Texture | null = null;
    if (quality !== 'low') {
      pmrem = new THREE.PMREMGenerator(renderer);
      envTex = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
      s3.environment = envTex;
    }

    const cam = new THREE.PerspectiveCamera(42, el.clientWidth / height, 0.5, 2200);
    const W = scene.plot.w, L = scene.plot.l;
    cam.position.set(W * 1.25, 55, 40);

    const hemi = new THREE.HemisphereLight('#FFFFFF', '#7A8A6A', preset.hemiInt + (quality === 'low' ? 0.35 : 0));
    s3.add(hemi);
    const sun = new THREE.DirectionalLight(preset.sunColor, preset.sunInt);
    sun.position.set(...getSunPosForCompass(timeOfDay, scene.site_context));
    sun.target.position.set(W / 2, 0, -L / 2);
    sun.castShadow = true;
    const smSize = quality === 'high' ? 2048 : 1024;
    sun.shadow.mapSize.set(smSize, smSize);
    sun.shadow.bias = -0.0004;
    sun.shadow.normalBias = 0.04;
    const padX = Math.max(45, W * 0.85), padZ = Math.max(45, L * 0.85);
    Object.assign(sun.shadow.camera, { left: -padX, right: padX, top: padZ, bottom: -padZ, near: 5, far: 360 });
    s3.add(sun, sun.target);

    const interior = new THREE.PointLight('#FFF1D6', 0.0, 40, 1);
    const fill = new THREE.AmbientLight('#FFF6E8', 0.0);
    s3.add(interior, fill);

    const house = buildHouse(
      scene,
      timeOfDay,
      () => {
        renderer.shadowMap.needsUpdate = true;
      },
      brief,
      quality === 'high'
    );
    s3.add(house.root);

    const orbit = new OrbitControls(cam, renderer.domElement);
    orbit.target.set(W / 2, 8, -L / 2);
    orbit.enableDamping = true;
    orbit.dampingFactor = 0.06;
    orbit.minPolarAngle = 0.08;
    orbit.maxPolarAngle = Math.PI * 0.48;
    orbit.minDistance = Math.max(14, Math.min(W, L) * 0.45);
    orbit.maxDistance = Math.max(180, Math.max(W, L) * 3.2);
    orbit.update();

    const isPhone = typeof window !== 'undefined' && window.innerWidth < 768;
    let composer: EffectComposer | null = null;
    let ssaoPass: SSAOPass | null = null;
    if (quality === 'high' && !isPhone) {
      try {
        composer = new EffectComposer(renderer);
        composer.addPass(new RenderPass(s3, cam));
        ssaoPass = new SSAOPass(s3, cam, Math.max(1, el.clientWidth), Math.max(1, height));
        ssaoPass.kernelRadius = 6;
        ssaoPass.minDistance = 0.002;
        ssaoPass.maxDistance = 0.08;
        composer.addPass(ssaoPass);
        composer.addPass(new OutputPass());
      } catch {
        composer?.dispose();
        composer = null;
        ssaoPass = null;
      }
    }

    const walk = new PointerLockControls(cam, renderer.domElement);
    const keys: Record<string, boolean> = {};
    const kd = (e: KeyboardEvent) => { keys[e.code] = true; };
    const ku = (e: KeyboardEvent) => { keys[e.code] = false; };
    window.addEventListener('keydown', kd);
    window.addEventListener('keyup', ku);

    const ray = new THREE.Raycaster();
    const down = new THREE.Raycaster();
    const clock = new THREE.Clock();
    let raf = 0;
    const st = stateRef.current;
    Object.assign(st, { renderer, s3, cam, orbit, walk, house, cloudsGroup, interior, fill, sun, hemi, skyMat, skyTex, keys, W, L, tourIdx: 0, fps: 60 });
    (el as any).__house3d = st;

    // Pre-allocated scratch vectors for zero-GC tick()
    const _fwd = new THREE.Vector3();
    const _up = new THREE.Vector3(0, 1, 0);
    const _right = new THREE.Vector3();
    const _move = new THREE.Vector3();
    const _rayOrigin = new THREE.Vector3();
    const _downOrigin = new THREE.Vector3();
    const _downDir = new THREE.Vector3(0, -1, 0);
    const _compassDir = new THREE.Vector3();

    const tick = (dt: number) => {
      if (st.mode === 'walk') {
        const feet = cam.position.y - EYE;
        let cur = scene.levels[0]?.level ?? 0;
        for (const l of scene.levels) if (l.z0 <= feet + 0.6) cur = Math.max(cur, l.level);
        st.curLevel = cur;

        if (st.guidedTour) {
          const tourRooms = scene.rooms.filter((r) => r.level === 0 && r.enclosed !== false && r.category !== 'stair');
          if (tourRooms.length > 0) {
            const targetRoom = tourRooms[st.tourIdx % tourRooms.length];
            const tx = (targetRoom.x0 + targetRoom.x1) / 2;
            const tz = -((targetRoom.y0 + targetRoom.y1) / 2);
            const dx = tx - cam.position.x, dz = tz - cam.position.z;
            const dist = Math.hypot(dx, dz);
            if (dist < 1.5) st.tourIdx = (st.tourIdx + 1) % tourRooms.length;
            else {
              cam.position.x += (dx / dist) * Math.min(dist, 6 * dt);
              cam.position.z += (dz / dist) * Math.min(dist, 6 * dt);
              cam.lookAt(tx, cam.position.y, tz);
            }
          }
        } else {
          const speed = (keys.ShiftLeft ? 16 : 8) * dt;
          cam.getWorldDirection(_fwd);
          _fwd.y = 0;
          _fwd.normalize();
          _right.crossVectors(_fwd, _up).normalize();
          _move.set(0, 0, 0);
          if (keys.KeyW || keys.ArrowUp) _move.add(_fwd);
          if (keys.KeyS || keys.ArrowDown) _move.sub(_fwd);
          if (keys.KeyD || keys.ArrowRight) _move.add(_right);
          if (keys.KeyA || keys.ArrowLeft) _move.sub(_right);
          if (Math.abs(touchJoyRef.current.y) > 0.12) _move.addScaledVector(_fwd, -touchJoyRef.current.y);
          if (Math.abs(touchJoyRef.current.x) > 0.12) _move.addScaledVector(_right, touchJoyRef.current.x);

          if (_move.lengthSq() > 0) {
            _move.normalize();
            const walls = cur > 0
              ? (house.wallsByLevel[cur] || []).concat(house.wallsByLevel[cur - 1] || [])
              : house.wallsByLevel[cur] || [];
            _rayOrigin.set(cam.position.x, feet + 2.75, cam.position.z);
            ray.set(_rayOrigin, _move);
            ray.far = 1.2 + speed;
            if (ray.intersectObjects(walls, false).length === 0) {
              const nx = cam.position.x + _move.x * speed, nz = cam.position.z + _move.z * speed;
              _downOrigin.set(nx, feet + MAX_STEP, nz);
              down.set(_downOrigin, _downDir);
              down.far = 60;
              const hit = down.intersectObjects(house.walkable, false)[0];
              if (hit) cam.position.set(nx, cam.position.y, nz);
            }
          }
        }

        _downOrigin.set(cam.position.x, feet + MAX_STEP, cam.position.z);
        down.set(_downOrigin, _downDir);
        down.far = 60;
        const g0 = down.intersectObjects(house.walkable, false)[0];
        if (g0) {
          const target = g0.point.y + EYE;
          cam.position.y = target > cam.position.y ? target : cam.position.y + (target - cam.position.y) * Math.min(1, dt * 10);
        }
        const px = cam.position.x, py = -cam.position.z;
        const inside = (q: Scene3D['rooms'][number]) => q.level === cur && px >= q.x0 && px <= q.x1 && py >= q.y0 && py <= q.y1;
        const r = scene.rooms.find((q) => q.enclosed !== false && inside(q)) || scene.rooms.find(inside);
        const lvName = scene.levels.find((l) => l.level === cur)?.label || '';
        const name = `${r ? r.name : (py < 0 ? 'Street' : 'Outside')}${lvName ? ` - ${lvName.charAt(0) + lvName.slice(1).toLowerCase()}` : ''}`;
        if (name !== st.room) { st.room = name; setRoom(name); }
        setWalkPos({ x: px, y: py, level: cur });
        interior.position.set(cam.position.x, cam.position.y + 2, cam.position.z);
      } else {
        orbit.update();
        if (cam.position.y < 2.2) cam.position.y = 2.2;
      }

      // Fade thin building edge outlines in at medium/far zoom so volumes read clearly
      if (house.edgeLineMat) {
        const dist = cam.position.distanceTo(orbit.target);
        const fadeStart = Math.max(W, L) * 0.9;
        house.edgeLineMat.opacity =
          st.mode === 'walk' ? 0 : Math.min(0.24, Math.max(0, (dist - fadeStart) / 60) * 0.24);
      }

      // Rotate compass N arrow with camera azimuth (north_angle_deg minus camera azimuth)
      if (compassRef.current && scene.site_context?.north_angle_deg != null) {
        cam.getWorldDirection(_compassDir);
        const theta = (scene.site_context.north_angle_deg * Math.PI) / 180;
        const nx = -Math.sin(theta);
        const nz = -Math.cos(theta);
        const fwdDot = nx * _compassDir.x + nz * _compassDir.z;
        const rightDot = nx * -_compassDir.z + nz * _compassDir.x;
        const deg = (Math.atan2(rightDot, fwdDot) * 180) / Math.PI;
        compassRef.current.style.transform = `rotate(${deg.toFixed(1)}deg)`;
      }
    };
    st.tick = tick;
    let frames = 0;
    let fpsT = performance.now();
    let lowStreak = 0;
    const loop = () => {
      raf = requestAnimationFrame(loop);
      tick(Math.min(0.05, clock.getDelta()));
      if (composer && st.mode !== 'walk') {
        composer.render();
      } else {
        renderer.render(s3, cam);
      }
      frames += 1;
      const nowMs = performance.now();
      if (nowMs - fpsT >= 1000) {
        const nextFps = Math.round((frames * 1000) / (nowMs - fpsT));
        st.fps = nextFps;
        setFpsDisplay(nextFps);
        lowStreak = nextFps < 15 ? lowStreak + 1 : 0;
        setSlowGraphics(lowStreak >= 5);
        frames = 0;
        fpsT = nowMs;
      }
    };
    loop();
    const onResize = () => {
      renderer.setSize(el.clientWidth, height);
      composer?.setSize(el.clientWidth, height);
      cam.aspect = el.clientWidth / height;
      cam.updateProjectionMatrix();
    };
    window.addEventListener('resize', onResize);
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener('resize', onResize);
      window.removeEventListener('keydown', kd);
      window.removeEventListener('keyup', ku);
      orbit.dispose();
      walk.unlock?.();
      st.skyTex?.dispose?.();
      pmrem?.dispose();
      envTex?.dispose();
      ssaoPass?.dispose();
      composer?.dispose();
      renderer.dispose();
      if (renderer.domElement.parentNode === el) el.removeChild(renderer.domElement);
    };
  }, [scene, height, quality, brief]);

  // Toggle "House only" view without rebuilding geometry, and persist per design
  useEffect(() => {
    try {
      localStorage.setItem(`archicraft_house_only_${sceneUrl}`, houseOnly ? '1' : '0');
    } catch {
      // ignore storage errors
    }
    const st = stateRef.current;
    if (!st.house) return;
    st.house.surroundGroup.visible = !houseOnly;
    st.house.ground.visible = !houseOnly;
    st.house.plainGround.visible = houseOnly;
    if (st.cloudsGroup) st.cloudsGroup.visible = !houseOnly;
    if (st.cam && st.orbit && st.mode !== 'walk') {
      if (houseOnly) {
        st.cam.position.set(st.W * 1.05, 42, 32);
        st.orbit.target.set(st.W / 2, 8, -st.L / 2);
        st.orbit.update();
      } else if (houseOnlyInitRef.current) {
        st.cam.position.set(st.W * 1.25, 55, 40);
        st.orbit.target.set(st.W / 2, 8, -st.L / 2);
        st.orbit.update();
      }
    }
    houseOnlyInitRef.current = true;
  }, [houseOnly, sceneUrl, scene, quality, height]);

  // Update time-of-day lighting & sky dome without rebuilding geometry
  useEffect(() => {
    const st = stateRef.current;
    if (!st.s3 || !st.sun || !st.hemi || !st.renderer) return;
    const preset = TIME_PRESETS[timeOfDay];
    st.s3.background = new THREE.Color(preset.horizon);
    st.s3.fog = null;
    st.renderer.toneMappingExposure = preset.exposure;
    if (st.skyMat) {
      const nextSky = makeSkyTexture(timeOfDay);
      if (nextSky) {
        st.skyTex?.dispose?.();
        st.skyTex = nextSky;
        st.skyMat.map = nextSky;
        st.skyMat.needsUpdate = true;
      }
    }
    if (st.house?.horizonMat) {
      const nextDisc = makeHorizonDiscTexture('#6F8F4E', preset.horizon);
      if (nextDisc) {
        st.house.horizonTex?.dispose?.();
        st.house.horizonTex = nextDisc;
        st.house.horizonMat.map = nextDisc;
        st.house.horizonMat.needsUpdate = true;
      }
    }
    st.sun.color.set(preset.sunColor);
    st.sun.intensity = preset.sunInt;
    st.sun.position.set(...getSunPosForCompass(timeOfDay, scene?.site_context));
    st.hemi.intensity = preset.hemiInt;
    st.renderer.shadowMap.needsUpdate = true;
  }, [timeOfDay]);

  useEffect(() => {
    const st = stateRef.current;
    if (!st.house) return;
    const upto = mode === 'walk' ? 99 : showUpTo;
    for (const [k, g] of Object.entries(st.house.byLevel)) (g as THREE.Group).visible = Number(k) <= upto;
    for (const [k, g] of Object.entries(st.house.ceilings)) {
      const lv = Number(k);
      (g as THREE.Group).visible = upto >= 99 || lv < upto;
    }
  }, [showUpTo, mode, walkLevel, scene]);

  useEffect(() => {
    const st = stateRef.current;
    if (!st.cam || !scene) return;
    st.mode = mode;
    st.walkLevel = walkLevel;
    st.guidedTour = guidedTour;
    if (mode === 'walk') {
      st.orbit.enabled = false;
      st.interior.intensity = 6.0;
      st.fill.intensity = 0.9;
      const lv = scene.levels.find((l) => l.level === walkLevel) || scene.levels[0];
      if (walkLevel > 0) {
        const rs = scene.rooms.filter((q) => q.level === walkLevel && q.enclosed !== false && q.category !== 'stair');
        const pick = rs.find((q) => /LOUNGE|LIVING/i.test(q.name)) ||
          rs.sort((a, b) => (b.x1 - b.x0) * (b.y1 - b.y0) - (a.x1 - a.x0) * (a.y1 - a.y0))[0];
        if (pick) {
          const cx = (pick.x0 + pick.x1) / 2, cy = pick.y0 + (pick.y1 - pick.y0) * 0.7;
          st.cam.position.set(cx, lv.z0 + EYE, -cy);
          st.cam.lookAt(cx, lv.z0 + EYE, -(pick.y0 - 10));
        }
      } else if (walkLevel === 0) {
        const gate = scene.boundary.gate;
        const gx = gate ? (gate[0] + gate[1]) / 2 : scene.plot.w / 2;
        st.cam.position.set(gx, EYE, 10);
        st.cam.lookAt(gx, EYE, -(scene.plot.l * 0.45));
      }
    } else {
      st.orbit.enabled = true;
      st.interior.intensity = 0.0;
      st.fill.intensity = 0.0;
      st.walk.unlock?.();
      st.cam.position.set(st.W * 1.25, 55, 40);
      st.orbit.target.set(st.W / 2, 8, -st.L / 2);
    }
  }, [mode, walkLevel, guidedTour, scene]);

  const handleDownloadGlb = () => {
    const st = stateRef.current;
    if (!st.house?.root) return;
    const exporter = new GLTFExporter();
    exporter.parse(
      st.house.root,
      (result) => {
        const blob =
          result instanceof ArrayBuffer
            ? new Blob([result], { type: 'model/gltf-binary' })
            : new Blob([JSON.stringify(result)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = 'archicraft-house.glb';
        a.click();
        URL.revokeObjectURL(url);
      },
      () => {},
      { binary: true }
    );
  };

  if (error) return <div className="text-xs text-red-600 p-4">3D scene could not be loaded ({error}).</div>;
  if (!scene) return <div className="text-xs text-[#68736C] p-4">Loading 3D model...</div>;
  const levels = scene.levels;
  const btn = (on: boolean) => `px-2.5 py-1 rounded-lg text-[11px] font-semibold border cursor-pointer transition-colors ${on ? 'bg-[#C6F35E] text-[#0E1113] border-[#C6F35E]' : 'bg-[#1B2127] text-white border-white/25 hover:bg-[#262E36]'}`;
  const miniMapRooms = scene.rooms.filter((r) => r.level === walkPos.level && r.enclosed !== false);

  return (
    <div className="w-full space-y-2">
      <div className="flex flex-wrap items-center gap-2 rounded-xl bg-[#0E1113]/95 border border-white/15 px-3 py-2 shadow-lg">
        <button type="button" className={btn(mode === 'orbit')} onClick={() => { setGuidedTour(false); setMode('orbit'); }}>3D model</button>
        <button type="button" className={btn(mode === 'walk')} onClick={() => setMode('walk')}>Walkthrough</button>
        <button type="button" className={btn(houseOnly)} onClick={() => setHouseOnly((v) => !v)}>
          House only
        </button>
        <span className="text-[11px] text-[#E2E8F0] ml-1">{mode === 'orbit' ? 'Show floors:' : 'Floor:'}</span>
        {mode === 'orbit' && <button type="button" className={btn(showUpTo >= 99)} onClick={() => setShowUpTo(99)}>All</button>}
        {levels.map((l) => (
          <button type="button" key={l.level} className={btn(mode === 'orbit' ? showUpTo === l.level : walkLevel === l.level)}
            onClick={() => (mode === 'orbit' ? setShowUpTo(l.level) : setWalkLevel(l.level))}>
            {l.label.charAt(0) + l.label.slice(1).toLowerCase()}
          </button>
        ))}
        {mode === 'walk' && (
          <button type="button" className={btn(guidedTour)} onClick={() => setGuidedTour((g) => !g)}>
            {guidedTour ? 'Stop Tour' : 'Guided Tour'}
          </button>
        )}
        {mode === 'walk' && <span className="text-[11px] font-semibold text-[#E2E8F0]">{room}</span>}

        <div className="ml-auto flex flex-wrap items-center gap-1.5">
          {scene.site_context?.facing && (
            <span className="px-2.5 py-1 rounded-lg text-[11px] font-semibold bg-[#1B2127] text-[#C6F35E] border border-[#C6F35E]/35">
              {scene.site_context.facing.charAt(0).toUpperCase() + scene.site_context.facing.slice(1)}-facing
            </span>
          )}
          {(['morning', 'noon', 'evening'] as TimeOfDay[]).map((tod) => (
            <button key={tod} type="button" className={btn(timeOfDay === tod)} onClick={() => setTimeOfDay(tod)}>
              {tod.charAt(0).toUpperCase() + tod.slice(1)}
            </button>
          ))}
          <button
            type="button"
            className={btn(quality === 'high')}
            onClick={() => setQuality((q) => (q === 'high' ? 'medium' : q === 'medium' ? 'low' : 'high'))}
            title="Cycle shadow resolution and GLB/procedural car quality"
          >
            Quality: {quality.charAt(0).toUpperCase() + quality.slice(1)}
          </button>
          <button type="button" className={btn(false)} onClick={handleDownloadGlb}>
            Download GLB
          </button>
        </div>
      </div>

      <div className="relative w-full rounded-xl overflow-hidden border border-[#E2E7E1]" style={{ height }}>
        <div
          ref={mountRef}
          className="w-full h-full touch-none"
          onClick={() => {
            const st = stateRef.current;
            if (!isTouchUI && mode === 'walk' && !guidedTour && st.walk) st.walk.lock();
          }}
        />

        {/* Compass North Arrow (rotates with camera azimuth) */}
        {scene.site_context?.north_angle_deg != null && (
          <div
            className="pointer-events-none absolute top-3 left-3 flex flex-col items-center justify-center w-11 h-11 rounded-full bg-[#0E1113]/85 border border-white/25 backdrop-blur-sm shadow"
            title={`North (${scene.site_context.facing || 'oriented'})`}
          >
            <div ref={compassRef} className="flex flex-col items-center">
              <span className="text-[9px] font-bold leading-none text-[#C6F35E]">N</span>
              <span className="text-[11px] leading-none text-white">▲</span>
            </div>
          </div>
        )}

        {/* Live FPS & Quality overlay */}
        <div className="pointer-events-none absolute bottom-3 left-3 rounded-lg bg-[#0E1113]/85 border border-white/20 px-2.5 py-1 text-[11px] font-mono text-[#E2E8F0] backdrop-blur-sm">
          {fpsDisplay > 0 ? `${fpsDisplay} fps` : '… fps'} · Quality: {quality.charAt(0).toUpperCase() + quality.slice(1)}
        </div>

        {/* Walkthrough Mini-map (click a room to jump there) */}
        {mode === 'walk' && (
          <div className="absolute top-3 right-3 w-36 rounded-lg border border-white/25 bg-[#0E1113]/80 p-2 backdrop-blur-sm">
            <p className="text-[10px] font-semibold text-white/80 mb-1">Mini-map (click room)</p>
            <svg viewBox={`0 0 ${scene.plot.w} ${scene.plot.l}`} className="w-full h-28 bg-black/30 rounded">
              {miniMapRooms.map((r, i) => (
                <rect
                  key={`${r.name}-${i}`}
                  x={r.x0}
                  y={scene.plot.l - r.y1}
                  width={Math.max(1, r.x1 - r.x0)}
                  height={Math.max(1, r.y1 - r.y0)}
                  fill="rgba(198,243,94,0.16)"
                  stroke="rgba(255,255,255,0.4)"
                  strokeWidth={0.6}
                  className="cursor-pointer hover:fill-[#C6F35E]/40"
                  onClick={() => {
                    const st = stateRef.current;
                    const lvObj = scene.levels.find((l) => l.level === r.level) || scene.levels[0];
                    if (st.cam) {
                      setGuidedTour(false);
                      st.cam.position.set((r.x0 + r.x1) / 2, lvObj.z0 + EYE, -((r.y0 + r.y1) / 2));
                    }
                  }}
                >
                  <title>{r.name}</title>
                </rect>
              ))}
              <circle
                cx={Math.max(0, Math.min(scene.plot.w, walkPos.x))}
                cy={Math.max(0, Math.min(scene.plot.l, scene.plot.l - walkPos.y))}
                r={1.6}
                fill="#C6F35E"
              />
            </svg>
          </div>
        )}

        {mode === 'walk' && isTouchUI && (
          <div className="pointer-events-none absolute inset-0 flex items-end justify-between p-4">
            <div
              role="application"
              aria-label="Walk movement joystick"
              className="pointer-events-auto h-24 w-24 rounded-full bg-black/40 border border-white/25 backdrop-blur-sm flex items-center justify-center touch-none select-none"
              onTouchStart={(e) => {
                const t = e.touches[0];
                if (t) joyOriginRef.current = { x: t.clientX, y: t.clientY };
              }}
              onTouchMove={(e) => {
                const t = e.touches[0];
                const o = joyOriginRef.current;
                if (!t || !o) return;
                const dx = Math.max(-1, Math.min(1, (t.clientX - o.x) / 36));
                const dy = Math.max(-1, Math.min(1, (t.clientY - o.y) / 36));
                touchJoyRef.current = { x: dx, y: dy };
              }}
              onTouchEnd={() => {
                joyOriginRef.current = null;
                touchJoyRef.current = { x: 0, y: 0 };
              }}
            >
              <div className="h-9 w-9 rounded-full bg-[#C6F35E] text-[#0E1113] text-[10px] font-bold flex items-center justify-center shadow">
                MOVE
              </div>
            </div>

            <div
              role="application"
              aria-label="Drag to look around"
              className="pointer-events-auto h-24 w-32 rounded-xl bg-black/30 border border-white/20 backdrop-blur-sm flex items-center justify-center text-[11px] font-medium text-white/85 touch-none select-none"
              onTouchStart={(e) => {
                const t = e.touches[0];
                if (t) lookLastRef.current = { x: t.clientX, y: t.clientY };
              }}
              onTouchMove={(e) => {
                const t = e.touches[0];
                const last = lookLastRef.current;
                const st = stateRef.current;
                if (!t || !last || !st.cam) return;
                const dx = t.clientX - last.x;
                const dy = t.clientY - last.y;
                lookLastRef.current = { x: t.clientX, y: t.clientY };
                st.cam.rotation.order = 'YXZ';
                st.cam.rotation.y -= dx * 0.005;
                st.cam.rotation.x = Math.max(-1.2, Math.min(1.2, st.cam.rotation.x - dy * 0.004));
              }}
              onTouchEnd={() => {
                lookLastRef.current = null;
              }}
            >
              Drag to look
            </div>
          </div>
        )}
      </div>
      <p className="text-[10px] text-[#8C9890]">
        {mode === 'orbit'
          ? 'Drag (or 1-finger swipe) to turn, 2-finger pinch/drag to zoom & pan. Choose a floor to see inside.'
          : isTouchUI
          ? 'Use the left joystick to walk and drag the right pad to look around. Walk up stairs to reach the next floor.'
          : 'Click the view, then W A S D (Shift = faster) to walk and the mouse to look. Esc to stop. Walk up the stairs to go to the next floor; walls block you, doors are open.'}
        {' '}Built from the same checked plan and furniture as the 2D drawings.
      </p>
      {slowGraphics && (
        <p className="text-[11px] text-amber-400">
          Slow graphics: turn on hardware acceleration in Chrome settings, or use Quality: Low / House only.
        </p>
      )}
    </div>
  );
}
