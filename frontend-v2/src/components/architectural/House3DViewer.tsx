import { useEffect, useRef, useState } from 'react';
import { Maximize2, Minimize2, Pause, Play, SkipBack, SkipForward, X } from 'lucide-react';
import { addFitout } from './houseFitout';
import { FloorGrid, TourPlayer, planTour, roomLabel, roomSize, standIn, type P2, type TourPlan, type TourStop } from './houseTour';
import * as THREE from 'three';
import { buildFurniture } from './houseFurniture';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { GLTFExporter } from 'three/examples/jsm/exporters/GLTFExporter.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/examples/jsm/postprocessing/RenderPass.js';
import { GTAOPass } from 'three/examples/jsm/postprocessing/GTAOPass.js';
import { OutputPass } from 'three/examples/jsm/postprocessing/OutputPass.js';
import { brickColour, clay, natural } from './materialColours';

/**
 * 3D architectural model and walkthrough viewer.
 * Built from the backend scene (generation/scene3d.py): merged slabs per level, top-outline pitched
 * roofs (Spanish/Classical) + mumty roof/tank/rail, terrace paving tiles, PBR procedural textures,
 * physical glass, ACES tone mapping, time-of-day lighting, walkthrough mini-map, guided tour, and GLB export.
 */

type Pt = [number, number];
export interface Scene3D {
  covers?: { level: number; x0: number; y0: number; x1: number; y1: number; z0: number; z: number; t: number; posts: number[][] }[];
  spiral?: { x: number; y: number; r: number; side: string; z0: number; z1: number };
  tank?: { x0: number; y0: number; x1: number; y1: number; z0: number; z1: number; stand: boolean; base: number };
  plot: { w: number; l: number };
  palette: Record<string, string>;
  heights: { plinth: number; ftf: number; slab: number; parapet: number; mumty: number };
  storeys: number;
  levels: { level: number; z0: number; wall_h: number; roof: boolean; label: string }[];
  walls: { level: number; z0: number; h: number; outer: Pt[]; holes: Pt[][]; color: string }[];
  openings: { level: number; kind: string; orient: 'h' | 'v' | 'd'; p0?: Pt; p1?: Pt; s: number; e: number; t0: number; t1: number; z0: number; sill: number; head: number; top: number }[];
  leaves: { level: number; z0: number; hinge: Pt; tip: Pt; h: number }[];
  floors: { level: number; x0: number; y0: number; x1: number; y1: number; z: number; finish: string; room: string; poly?: Pt[] }[];
  slabs: { level: number; x0: number; y0: number; x1: number; y1: number; z: number; t: number; poly?: Pt[] }[];
  stairs: { level: number; z0: number; steps: number[][]; landing?: number[]; kind?: string; finish?: string; wedges?: { poly: Pt[]; z: number }[]; centre?: Pt; hub?: number }[];
  parapets: { level: number; z0: number; h: number; kind: string; line: Pt[] }[];
  columns: { x: number; y: number; z0: number; z1: number; w: number }[];
  furniture: { level: number; z: number; type: string; x: number; y: number; w: number; l: number; rot: number }[];
  site: { kind: string; x0: number; y0: number; x1: number; y1: number; name: string; z0?: number; z1?: number }[];
  rooms: { level: number; name: string; x0: number; y0: number; x1: number; y1: number; enclosed?: boolean; category?: string; poly?: Pt[] }[];
  plinth?: Pt[][];
  porch_base?: { poly: Pt[]; h: number }[];
  boundary: { h_front: number; h: number; t: number; gate: [number, number] | null };
  front?: {
    style?: string; variation?: string;
    boxes: { kind: string; x0: number; y0: number; x1: number; y1: number; z0: number; z1: number; color: string; material?: string; jamb?: number; rise?: number }[];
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
  terrace_tile: '#BFB6A8',
};
const EYE = 5.25;
const MAX_STEP = 1.6;
const OUT_FOV = 42;
/** wide enough to take in a room; an upright phone shows less to the sides, so it looks a little wider */
const inFov = (aspect: number) => (aspect < 0.8 ? 82 : aspect < 1.2 ? 74 : 68);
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
    sunInt: 3.0,
    hemiInt: 0.35,
    exposure: 0.8,
    pos: [-85, 75, 65],
  },
  noon: {
    skyTop: '#4F86C6',
    skyMid: '#A9C8E6',
    horizon: '#E6EEF3',
    sunColor: '#FFF7E8',
    sunInt: 3.3,
    hemiInt: 0.35,
    exposure: 0.78,
    pos: [-45, 135, 55],
  },
  evening: {
    skyTop: '#3B4F78',
    skyMid: '#97879A',
    horizon: '#E89A5C',
    sunColor: '#FFB87A',
    sunInt: 2.7,
    hemiInt: 0.35,
    exposure: 0.85,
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

export const CAR_PAINTS: { name: string; hex: string; metal: number }[] = [
  { name: 'Pearl white', hex: '#F2F3F1', metal: 0.1 },
  { name: 'Silver', hex: '#AEB4B9', metal: 0.75 },
  { name: 'Graphite', hex: '#3A4046', metal: 0.7 },
  { name: 'Black', hex: '#101214', metal: 0.45 },
  { name: 'Deep red', hex: '#7E1518', metal: 0.5 },
  { name: 'Navy blue', hex: '#16305A', metal: 0.6 },
  { name: 'Racing green', hex: '#173D30', metal: 0.55 },
  { name: 'Champagne', hex: '#B9A27E', metal: 0.7 },
  { name: 'Sky blue', hex: '#5B8DB5', metal: 0.55 },
  { name: 'Burnt orange', hex: '#B1511E', metal: 0.5 },
];
/** Showroom finish: metallic base under a clear lacquer, dark glass, bright rims. */
function finishCarMaterial(m: THREE.Material, paint: { hex: string; metal: number }): THREE.Material {
  const std = m as THREE.MeshStandardMaterial;
  const make = (o: THREE.MeshPhysicalMaterialParameters) => {
    const pm = new THREE.MeshPhysicalMaterial(o);
    pm.name = m.name;
    pm.side = std.side;
    return pm;
  };
  switch (m.name) {
    case 'paint': return make({ color: paint.hex, metalness: paint.metal, roughness: 0.34, clearcoat: 1, clearcoatRoughness: 0.04, envMapIntensity: 1.5 });
    case 'glass': return make({ color: '#0E1418', metalness: 0.2, roughness: 0.04, clearcoat: 1, clearcoatRoughness: 0.02, envMapIntensity: 1.8 });
    case 'chrome': return make({ color: '#E6E9EB', metalness: 1, roughness: 0.08, envMapIntensity: 1.6 });
    case 'rim': return make({ color: '#B8BDC2', metalness: 0.95, roughness: 0.22, envMapIntensity: 1.4 });
    case 'tyre': return make({ color: '#17181A', metalness: 0, roughness: 0.92 });
    case 'trim': return make({ color: '#15171A', metalness: 0.1, roughness: 0.6 });
    case 'taillight': return make({ color: '#8E0E14', emissive: new THREE.Color('#5A0407'), emissiveIntensity: 0.7, roughness: 0.18, clearcoat: 1 });
    case 'headlight': return make({ color: '#F4F7FA', emissive: new THREE.Color('#DCE8F2'), emissiveIntensity: 0.35, roughness: 0.08, clearcoat: 1 });
    case 'grille': return make({ color: '#0B0D0F', metalness: 0.5, roughness: 0.35, envMapIntensity: 1.2 });
    case 'seat': return make({ color: '#17181A', metalness: 0, roughness: 0.75 });
    case 'engine': return make({ color: '#6F6C64', metalness: 0.85, roughness: 0.4 });
    case 'accent': return make({ color: '#A8834A', metalness: 0.9, roughness: 0.32 });
    default: return m;
  }
}
type CarKind = 'sedan' | 'suv' | 'coupe' | 'supercar' | 'bike';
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

let leafTex: THREE.CanvasTexture | null | undefined;
/** A small spray of leaves on a clear background; one texture shared by every tree and shrub. */
function makeLeafTexture(): THREE.CanvasTexture | null {
  if (leafTex !== undefined) return leafTex;
  leafTex = null;
  if (typeof document === 'undefined') return null;
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 128;
  const ctx = canvas.getContext('2d');
  if (!ctx) return null;
  const rnd = seeded(4711);
  for (let i = 0; i < 46; i++) {
    const a = rnd() * Math.PI * 2, d = Math.sqrt(rnd()) * 48;
    const lx = 64 + Math.cos(a) * d, ly = 64 + Math.sin(a) * d;
    const t = 0.72 + rnd() * 0.5;
    ctx.save();
    ctx.translate(lx, ly);
    ctx.rotate(rnd() * Math.PI * 2);
    ctx.fillStyle = `rgb(${Math.round(92 * t)},${Math.round(120 * t)},${Math.round(62 * t)})`;
    ctx.beginPath();
    ctx.ellipse(0, 0, 12, 5.2, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.strokeStyle = 'rgba(30,45,20,0.35)';
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(-11, 0);
    ctx.lineTo(11, 0);
    ctx.stroke();
    ctx.restore();
  }
  leafTex = new THREE.CanvasTexture(canvas);
  leafTex.colorSpace = THREE.SRGBColorSpace;
  return leafTex;
}

let leafMat: THREE.MeshStandardMaterial | null = null;
/** Leaf cards spread over a few round lobes, merged into one mesh. Normals point out of the lobe, so the crown is
 *  shaded as a soft round volume instead of as flat cards. */
function leafCrown(lobes: [number, number, number, number][], count: number, card: number, seed: number): THREE.Mesh {
  const rnd = seeded(Math.floor(Math.abs(seed) * 1000) + 3);
  const total = lobes.reduce((q, l) => q + l[3] * l[3], 0);
  const pos: number[] = [], nor: number[] = [], uv: number[] = [];
  const d = new THREE.Vector3(), c = new THREE.Vector3(), u = new THREE.Vector3(), v = new THREE.Vector3(), q = new THREE.Vector3();
  for (const [lx, ly, lz, lr] of lobes) {
    const n = Math.max(6, Math.round((count * lr * lr) / total));
    for (let i = 0; i < n; i++) {
      d.set(rnd() - 0.5, rnd() - 0.42, rnd() - 0.5).normalize();
      c.set(lx, ly, lz).addScaledVector(d, lr * (0.62 + rnd() * 0.4));
      u.set(rnd() - 0.5, rnd() - 0.5, rnd() - 0.5).cross(d).normalize();
      v.crossVectors(d, u).addScaledVector(d, (rnd() - 0.5) * 0.9).normalize();
      const s = card * (0.7 + rnd() * 0.6);
      const corner = (a: number, b: number) => q.copy(c).addScaledVector(u, a * s).addScaledVector(v, b * s);
      for (const [a, b] of [[-1, -1], [1, -1], [1, 1], [-1, -1], [1, 1], [-1, 1]]) {
        corner(a, b);
        pos.push(q.x, q.y, q.z);
        nor.push(d.x * 0.8, d.y * 0.8 + 0.35, d.z * 0.8);
        uv.push((a + 1) / 2, (b + 1) / 2);
      }
    }
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  geo.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
  geo.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  if (!leafMat) {
    const map = makeLeafTexture();
    leafMat = new THREE.MeshStandardMaterial({
      map, color: map ? '#ffffff' : '#5C783E', alphaTest: map ? 0.45 : 0, side: THREE.DoubleSide, roughness: 0.9, metalness: 0,
      envMapIntensity: 0.6,
    });
    // a card seen from behind keeps its outward normal (three flips it by default, which speckles the crown)
    leafMat.onBeforeCompile = (sh) => {
      sh.fragmentShader = sh.fragmentShader.replace('#include <normal_fragment_begin>', '#include <normal_fragment_begin>\n\tnormal = normalize( vNormal );');
    };
  }
  const mesh = new THREE.Mesh(geo, leafMat);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  return mesh;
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
    const lobes: [number, number, number, number][] = [[0, r * 0.75, 0, r * 0.72], [0, r * 1.15, 0, r * 0.5]];
    for (let b = 0; b < 6; b++) {
      const ang = (b / 6) * Math.PI * 2 + seed * 1.3;
      lobes.push([Math.cos(ang) * r * 0.5, r * (0.45 + 0.28 * (b % 3)), Math.sin(ang) * r * 0.5, r * (0.42 + 0.08 * (b % 2))]);
    }
    const crown = leafCrown(lobes, Math.round(150 + 45 * r), 0.95 + r * 0.12, seed);
    crown.position.y = trunkH;
    g.add(crown);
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
  canvas.width = 512;
  canvas.height = 256;
  const ctx = canvas.getContext('2d');
  if (!ctx) return undefined;
  // many soft puffs, larger in the middle and along a flat base; none reaches the edge of the picture
  const rnd = seeded(41);
  for (let i = 0; i < 90; i++) {
    const t = rnd() * 2 - 1;
    const env = Math.sqrt(1 - t * t);
    const r = 14 + 34 * env * (0.4 + 0.6 * rnd());
    const x = 256 + t * 178;
    const y = 150 - rnd() * 74 * env;
    const g = ctx.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, 'rgba(255,255,255,0.20)');
    g.addColorStop(0.5, 'rgba(255,255,255,0.09)');
    g.addColorStop(1, 'rgba(255,255,255,0)');
    ctx.fillStyle = g;
    ctx.fillRect(x - r, y - r, r * 2, r * 2);
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

// Procedural textures (no downloads). Every texture covers a fixed size in feet, and applyWorldUVs() lays it out in
// world feet, so a brick is 9 x 3 in on every wall whatever the wall's size.
type TexKind = 'plaster' | 'tile' | 'terrace' | 'wood' | 'grass' | 'asphalt' | 'roof_tile' | 'brick' | 'stone';
const TEX_FEET: Record<TexKind, number> = {
  plaster: 9, tile: 8, terrace: 8, wood: 4, grass: 26, asphalt: 18, roof_tile: 5.6, brick: 3, stone: 7.6,
};
const texCache = new Map<string, THREE.CanvasTexture>();

function seeded(seed: number) {
  let s = seed >>> 0;
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

function makeTexture(kind: TexKind, baseHex: string): THREE.CanvasTexture | undefined {
  if (typeof document === 'undefined') return undefined;
  const key = `${kind}:${baseHex}`;
  if (texCache.has(key)) return texCache.get(key)!;
  const size = 512;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  if (!ctx) return undefined;
  const rnd = seeded(kind.length * 7919 + 17);
  const shade = (a: number) => (a >= 0 ? `rgba(255,255,255,${a})` : `rgba(0,0,0,${-a})`);
  // soft blotch that wraps round the edges, so the texture repeats without a seam
  const blotch = (x: number, y: number, r: number, a: number) => {
    for (const ox of [-size, 0, size]) for (const oy of [-size, 0, size]) {
      if (x + ox + r < 0 || x + ox - r > size || y + oy + r < 0 || y + oy - r > size) continue;
      const g = ctx.createRadialGradient(x + ox, y + oy, 0, x + ox, y + oy, r);
      g.addColorStop(0, shade(a));
      g.addColorStop(1, 'rgba(128,128,128,0)');
      ctx.fillStyle = g;
      ctx.fillRect(x + ox - r, y + oy - r, r * 2, r * 2);
    }
  };
  const speckle = (n: number, dot: number, a: number) => {
    for (let i = 0; i < n; i++) {
      ctx.fillStyle = shade((rnd() - 0.5) * 2 * a);
      ctx.fillRect(rnd() * size, rnd() * size, dot, dot);
    }
  };

  ctx.fillStyle = baseHex;
  ctx.fillRect(0, 0, size, size);

  if (kind === 'grass') {
    for (let i = 0; i < 60; i++) blotch(rnd() * size, rnd() * size, 30 + rnd() * 70, (rnd() - 0.55) * 0.16);
    for (let i = 0; i < 9000; i++) {
      ctx.fillStyle = rnd() > 0.5 ? `rgba(44,60,26,${rnd() * 0.32})` : `rgba(190,196,130,${rnd() * 0.24})`;
      ctx.fillRect(rnd() * size, rnd() * size, 1.4, 2 + rnd() * 3);
    }
  } else if (kind === 'asphalt') {
    speckle(9000, 1.6, 0.12);
  } else if (kind === 'plaster') {
    for (let i = 0; i < 40; i++) blotch(rnd() * size, rnd() * size, 40 + rnd() * 90, (rnd() - 0.5) * 0.06);
    speckle(5000, 1.5, 0.035);
  } else if (kind === 'wood') {
    const plank = size / 8; // 6 in boards
    for (let k = 0; k < 8; k++) {
      ctx.fillStyle = shade((rnd() - 0.5) * 0.2);
      ctx.fillRect(0, k * plank, size, plank);
      for (let g = 0; g < 26; g++) {
        const y = k * plank + rnd() * plank;
        ctx.strokeStyle = `rgba(30,16,8,${0.05 + rnd() * 0.13})`;
        ctx.lineWidth = 0.6 + rnd();
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.bezierCurveTo(size * 0.3, y + (rnd() - 0.5) * 7, size * 0.7, y + (rnd() - 0.5) * 7, size, y);
        ctx.stroke();
      }
      ctx.fillStyle = 'rgba(18,10,4,0.5)';
      ctx.fillRect(0, k * plank, size, 3);
    }
  } else if (kind === 'brick') {
    const rows = 12, cols = 4, bh = size / rows, bw = size / cols, m = 5;
    ctx.fillStyle = '#B9AFA2'; // mortar
    ctx.fillRect(0, 0, size, size);
    for (let r = 0; r < rows; r++) for (let c = -1; c < cols; c++) {
      const x = c * bw + (r % 2) * (bw / 2);
      // the brick that crosses the right edge must match its other half on the left
      const rr = seeded(r * 131 + ((c + cols) % cols) * 977 + 5);
      ctx.fillStyle = baseHex;
      ctx.fillRect(x + m / 2, r * bh + m / 2, bw - m, bh - m);
      ctx.fillStyle = shade((rr() - 0.55) * 0.36);
      ctx.fillRect(x + m / 2, r * bh + m / 2, bw - m, bh - m);
      ctx.fillStyle = 'rgba(0,0,0,0.16)';
      ctx.fillRect(x + m / 2, (r + 1) * bh - m / 2 - 3, bw - m, 3);
    }
    speckle(5000, 1.5, 0.07);
  } else if (kind === 'stone') {
    const rows = 8, cols = 4, bh = size / rows, bw = size / cols;
    for (let r = 0; r < rows; r++) for (let c = -1; c < cols; c++) {
      const x = c * bw + ((r * 37) % 100) * 0.01 * bw * (r % 2 ? 0.5 : 0.25);
      const rr = seeded(r * 57 + ((c + cols) % cols) * 311 + 9);
      ctx.fillStyle = shade((rr() - 0.5) * 0.24);
      ctx.fillRect(x, r * bh, bw, bh);
      ctx.strokeStyle = 'rgba(0,0,0,0.34)';
      ctx.lineWidth = 3;
      ctx.strokeRect(x, r * bh, bw, bh);
      ctx.strokeStyle = 'rgba(255,255,255,0.12)';
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(x + 3, (r + 1) * bh - 4);
      ctx.lineTo(x + 3, r * bh + 4);
      ctx.lineTo(x + bw - 3, r * bh + 4);
      ctx.stroke();
    }
    for (let i = 0; i < 60; i++) blotch(rnd() * size, rnd() * size, 14 + rnd() * 36, (rnd() - 0.5) * 0.14);
  } else if (kind === 'roof_tile') {
    // Barrel clay tiles: 8 across, 6 courses
    const cols = 8, rows = 6, tw = size / cols, th = size / rows;
    for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
      const x = c * tw, y = r * th;
      ctx.fillStyle = shade((rnd() - 0.55) * 0.3);
      ctx.fillRect(x, y, tw, th);
      const g = ctx.createLinearGradient(x, y, x + tw, y);
      g.addColorStop(0, 'rgba(0,0,0,0.5)');
      g.addColorStop(0.3, 'rgba(255,235,215,0.10)');
      g.addColorStop(0.5, 'rgba(255,235,215,0.20)');
      g.addColorStop(1, 'rgba(0,0,0,0.5)');
      ctx.fillStyle = g;
      ctx.fillRect(x, y, tw, th);
      ctx.fillStyle = 'rgba(24,8,4,0.45)';
      ctx.fillRect(x, y + th - 7, tw, 7);
    }
  } else {
    const n = 4, st = size / n; // 2 ft tiles
    for (let r = 0; r < n; r++) for (let c = 0; c < n; c++) {
      ctx.fillStyle = shade((rnd() - 0.5) * 0.09);
      ctx.fillRect(c * st, r * st, st, st);
    }
    for (let i = 0; i < 30; i++) blotch(rnd() * size, rnd() * size, 20 + rnd() * 60, (rnd() - 0.5) * 0.07);
    ctx.strokeStyle = 'rgba(0,0,0,0.26)';
    ctx.lineWidth = 2.5;
    for (let i = 0; i <= n; i++) {
      ctx.beginPath();
      ctx.moveTo(i * st, 0);
      ctx.lineTo(i * st, size);
      ctx.moveTo(0, i * st);
      ctx.lineTo(size, i * st);
      ctx.stroke();
    }
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 8;
  tex.userData = { feet: TEX_FEET[kind], roof: kind === 'roof_tile' };
  texCache.set(key, tex);
  return tex;
}

/** Texture coordinates from the position in feet: patterns keep their true size and line up from wall to wall. */
function applyWorldUVs(root: THREE.Object3D) {
  root.updateMatrixWorld(true);
  const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3(), n = new THREE.Vector3();
  const e1 = new THREE.Vector3(), e2 = new THREE.Vector3();
  root.traverse((obj) => {
    const mesh = obj as THREE.Mesh;
    if (!mesh.isMesh || (mesh as any).isInstancedMesh) return;
    const mats = (Array.isArray(mesh.material) ? mesh.material : [mesh.material]) as THREE.MeshStandardMaterial[];
    const tex = mats.map((m) => m.map).find((t) => t?.userData?.feet);
    if (!tex) return;
    let g = mesh.geometry as THREE.BufferGeometry;
    if (g.index) {
      g = g.toNonIndexed();
      mesh.geometry = g;
    }
    const pos = g.getAttribute('position');
    const uv = new Float32Array(pos.count * 2);
    const feetAt = (i: number) => {
      if (mats.length < 2) return tex.userData;
      const grp = g.groups.find((q) => i >= q.start && i < q.start + q.count);
      return mats[grp?.materialIndex ?? 0]?.map?.userData ?? tex.userData;
    };
    for (let i = 0; i < pos.count; i += 3) {
      const { feet = 8, roof = false } = feetAt(i) as { feet?: number; roof?: boolean };
      a.fromBufferAttribute(pos, i).applyMatrix4(mesh.matrixWorld);
      b.fromBufferAttribute(pos, i + 1).applyMatrix4(mesh.matrixWorld);
      c.fromBufferAttribute(pos, i + 2).applyMatrix4(mesh.matrixWorld);
      n.crossVectors(e1.subVectors(b, a), e2.subVectors(c, a)).normalize();
      const flat = Math.abs(n.y) > (roof ? 0.985 : 0.7);
      const alongX = Math.abs(n.z) >= Math.abs(n.x);
      const slope = roof ? 1 / Math.max(0.3, Math.sqrt(Math.max(0, 1 - n.y * n.y))) : 1;
      [a, b, c].forEach((p, k) => {
        uv[(i + k) * 2] = (flat || alongX ? p.x : p.z) / feet;
        uv[(i + k) * 2 + 1] = (flat ? p.z : p.y * slope) / feet;
      });
    }
    g.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
  });
}

// Shared material factory per scene build
/** Pieces of the front that are not boxes: round columns, arches, gable ends and tiled lean-to roofs. */
function facadeShape(bx: { kind: string; x0: number; y0: number; x1: number; y1: number; z0: number; z1: number; jamb?: number; rise?: number }, m: THREE.Material): THREE.Object3D | null {
  const { x0, x1, y0, y1, z0, z1 } = bx;
  const slab = (shape: THREE.Shape, depth: number) => {
    const o = new THREE.Mesh(new THREE.ExtrudeGeometry(shape, { depth, bevelEnabled: false, curveSegments: 20 }), m);
    o.position.z = -y1;
    o.castShadow = o.receiveShadow = true;
    return o;
  };
  if (bx.kind === 'round_column') {
    const g = new THREE.Group(), r = (x1 - x0) / 2, h = z1 - z0;
    // base, tapered shaft with a slight swell, ring and capital as one turned profile
    const prof = [[0, 0], [r * 1.22, 0], [r * 1.22, 0.28], [r * 1.05, 0.4], [r * 1.12, 0.52], [r * 0.9, 0.66], [r * 0.92, h * 0.35], [r * 0.78, h - 1.0], [r * 0.9, h - 0.92], [r * 0.8, h - 0.82], [r * 1.12, h - 0.5], [0, h - 0.5]];
    const c = new THREE.Mesh(new THREE.LatheGeometry(prof.map(([a, b]) => new THREE.Vector2(a, b)), 26), m);
    c.position.set((x0 + x1) / 2, z0, -(y0 + y1) / 2);
    c.castShadow = c.receiveShadow = true;
    g.add(c, boxMesh(x0 - r * 0.24, y0 - r * 0.24, x1 + r * 0.24, y1 + r * 0.24, z1 - 0.5, z1, m));
    return g;
  }
  if (bx.kind === 'arcade') {
    const j = bx.jamb ?? 1, rise = bx.rise ?? 2, a = x0 + j, b = x1 - j, c = (a + b) / 2, hw = (b - a) / 2;
    const s = new THREE.Shape();
    s.moveTo(x0, z0); s.lineTo(x0, z1); s.lineTo(x1, z1); s.lineTo(x1, z0); s.lineTo(b, z0);
    for (let k = 1; k <= 24; k++) s.lineTo(c + hw * Math.cos((Math.PI * k) / 24), z0 + rise * Math.sin((Math.PI * k) / 24));
    s.lineTo(x0, z0);
    return slab(s, y1 - y0);
  }
  if (bx.kind === 'pediment') {
    const g = new THREE.Group(), c = (x0 + x1) / 2, o = Math.min(0.5, (y1 - y0) * 0.4);
    const s = new THREE.Shape(); s.moveTo(x0, z0); s.lineTo(x1, z0); s.lineTo(c, z1); s.lineTo(x0, z0);
    g.add(slab(s, y1 - y0));
    for (const [ax, az, bxx, bz] of [[x0, z0, c, z1], [c, z1, x1, z0]]) {     // raking cornice, a little proud of the gable
      const t = new THREE.Shape(); t.moveTo(ax, az); t.lineTo(bxx, bz); t.lineTo(bxx, bz + 0.3); t.lineTo(ax, az + 0.3); t.lineTo(ax, az);
      g.add(slab(t, y1 - y0 + o));
    }
    return g;
  }
  if (bx.kind === 'eave') {
    const s = new THREE.Shape(); s.moveTo(0, 0); s.lineTo(y1 - y0, z1 - z0); s.lineTo(y1 - y0, z1 - z0 - 0.35); s.lineTo(0, -0.3); s.lineTo(0, 0);
    const o = new THREE.Mesh(new THREE.ExtrudeGeometry(s, { depth: x1 - x0, bevelEnabled: false }), m);
    o.rotation.y = Math.PI / 2;
    o.position.set(x0, z0, -y0);
    o.castShadow = o.receiveShadow = true;
    return o;
  }
  return null;
}
function createMatFactory() {
  const cache = new Map<string, THREE.Material>();
  return (rawColor: string, opts: Partial<THREE.MeshStandardMaterialParameters> = {}, texKind?: TexKind, _repeat = 2) => {
    const color = texKind === 'roof_tile' ? clay(rawColor) : natural(rawColor);
    const k = `${color}:${opts.roughness ?? 0.85}:${opts.metalness ?? 0.02}:${texKind ?? ''}`;
    if (!cache.has(k)) {
      const map = texKind ? makeTexture(texKind, color) : undefined;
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

/** Outside faces get the facade finish, inside faces plain painted plaster (two materials on one wall mesh). */
/** Is the point inside this room outline (plan feet)? */
function inOutline(poly: Pt[], px: number, py: number): boolean {
  let hit = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [xi, yi] = poly[i], [xj, yj] = poly[j];
    if (yi > py !== yj > py && px < ((xj - xi) * (py - yi)) / (yj - yi) + xi) hit = !hit;
  }
  return hit;
}

function paintWalls(mesh: THREE.Mesh, outside: string, inside: string, isInside: (px: number, py: number) => boolean, facade?: TexKind) {
  let g = mesh.geometry as THREE.BufferGeometry;
  if (g.index) { g = g.toNonIndexed(); mesh.geometry = g; }
  const pos = g.getAttribute('position');
  const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3(), n = new THREE.Vector3();
  mesh.updateMatrixWorld(true);
  const outTri: number[] = [], inTri: number[] = [];
  for (let i = 0; i < pos.count; i += 3) {
    a.fromBufferAttribute(pos, i).applyMatrix4(mesh.matrixWorld);
    b.fromBufferAttribute(pos, i + 1).applyMatrix4(mesh.matrixWorld);
    c.fromBufferAttribute(pos, i + 2).applyMatrix4(mesh.matrixWorld);
    n.crossVectors(b.clone().sub(a), c.clone().sub(a)).normalize();
    let isIn = false;
    if (Math.abs(n.y) < 0.5) {
      const mx = (a.x + b.x + c.x) / 3 + n.x * 0.6, mz = (a.z + b.z + c.z) / 3 + n.z * 0.6;
      isIn = isInside(mx, -mz);
    }
    (isIn ? inTri : outTri).push(i);
  }
  const p2 = new Float32Array(pos.count * 3);
  [...outTri, ...inTri].forEach((src, t) => {
    for (let k = 0; k < 3; k++) {
      p2[(t * 3 + k) * 3] = pos.getX(src + k);
      p2[(t * 3 + k) * 3 + 1] = pos.getY(src + k);
      p2[(t * 3 + k) * 3 + 2] = pos.getZ(src + k);
    }
  });
  const g2 = new THREE.BufferGeometry();
  g2.setAttribute('position', new THREE.BufferAttribute(p2, 3));
  g2.computeVertexNormals(); // non-indexed: flat, crisp wall edges
  if (outTri.length) g2.addGroup(0, outTri.length * 3, 0);
  if (inTri.length) g2.addGroup(outTri.length * 3, inTri.length * 3, 1);
  mesh.geometry = g2;
  const wallMat = (hex: string, kind: TexKind) => {
    const key = `${hex}:${kind}`;
    if (!wallMatCache.has(key)) {
      const map = makeTexture(kind, hex);
      wallMatCache.set(key, new THREE.MeshStandardMaterial({ color: map ? '#ffffff' : hex, map: map || null, roughness: 0.92, metalness: 0 }));
    }
    return wallMatCache.get(key)!;
  };
  mesh.material = [wallMat(outside, facade || 'plaster'), wallMat(inside, 'plaster')];
}
const wallMatCache = new Map<string, THREE.MeshStandardMaterial>();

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


type QualityLevel = 'high' | 'medium' | 'low';

export function mergeStaticGroup(group: THREE.Group) {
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
  const rawPal = sc.palette || {};
  const isBrick = /brick/i.test(String(rawPal.recipe || rawPal.style || ''));
  const facadeTex: TexKind = isBrick ? 'brick' : 'plaster';
  const pal: Record<string, string> = Object.fromEntries(
    Object.entries(rawPal).map(([k, v]) => [k, typeof v === 'string' ? natural(v) : v])
  );
  const H = sc.heights;
  const roofType = String(pal.roof_type || '').toLowerCase();
  const isSpanish =
    /spanish|mediterranean|villa/i.test(String(pal.recipe || pal.style || '')) ||
    roofType.includes('sloped') ||
    roofType.includes('tile') ||
    roofType.includes('pitched');
  const isLoud = (c?: string) => /^#(b45309|f59e0b|d97706|fef9c3|f5d894)$/i.test(String(c || '').trim());
  const wallBaseHex = isBrick ? brickColour(rawPal.wall_base || '#991B1B') : isSpanish ? '#EFE6D6' : isLoud(pal.wall_base) ? '#EFECE6' : pal.wall_base || '#F1EDE4';
  const wallUpperHex = isBrick ? brickColour(rawPal.wall_upper || '#991B1B') : isSpanish ? '#F2E8D5' : isLoud(pal.wall_upper) ? '#EFECE6' : pal.wall_upper || wallBaseHex;
  const slabHex = isSpanish ? '#DFD7C8' : isLoud(pal.slab_color) ? '#E2E8F0' : pal.slab_color || '#E2E8F0';
  const colHex = isSpanish ? '#EAE0CE' : isLoud(pal.column) ? '#E2DDD3' : pal.column || '#E2E8F0';
  const parapetHex = isSpanish ? '#EDE3D1' : isLoud(pal.parapet) ? '#E2DDD3' : pal.parapet || wallUpperHex;
  const frameHex = isSpanish ? '#4A2E1F' : pal.window_frame || pal.frame_color || '#334155';

  // Ground (1500 ft disc fading to sky horizon colour at the rim), road, kerbs & neighbourhood ring
  const initHorizon = TIME_PRESETS[initTod].horizon;
  const horizonTex = makeHorizonDiscTexture('#848862', initHorizon);
  const horizonMat = new THREE.MeshBasicMaterial({
    map: horizonTex || null,
    color: horizonTex ? '#ffffff' : '#7E8862',
    fog: false,
  });
  const ground = new THREE.Mesh(new THREE.CircleGeometry(1500, 64), horizonMat);
  ground.rotation.x = -Math.PI / 2;
  ground.position.set(sc.plot.w / 2, -0.6, -sc.plot.l / 2);
  root.add(ground);
  walkable.push(ground);

  const surroundGroup = new THREE.Group();
  root.add(surroundGroup);
  // real grass near the house (it takes shadows); the far disc only carries the colour to the horizon
  const meadow = new THREE.Mesh(new THREE.PlaneGeometry(900, 900), mat('#84885F', { roughness: 1, metalness: 0 }, 'grass'));
  meadow.rotation.x = -Math.PI / 2;
  meadow.position.set(sc.plot.w / 2, -0.06, -sc.plot.l / 2);
  meadow.receiveShadow = true;
  surroundGroup.add(meadow);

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
  const roadM = mat('#5A5C5E', { roughness: 0.95 }, 'asphalt', 16);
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
    const cols = ['#DAD4C8', '#D2CCC0', '#C9BBA8', '#DDD7CB', '#CFC9BE', '#CBBFAF'];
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
      const storeys: number = 2;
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
    const fenceM = mat('#CFC8BA', { roughness: 0.92 }, 'plaster');
    for (const k of [-1, 1, -2, 2, -3, 3]) {
      if (linkRoad?.side === 'left' && k < 0) continue;
      if (linkRoad?.side === 'right' && k > 0) continue;
      const cx = W / 2 + k * stepX;
      if (Math.abs(k) === 1) {
        // the plots beside the house are shown empty (walled, not built yet), so the house can be seen from every side
        const far = k < 0 ? cx - W / 2 : cx + W / 2;
        surroundGroup.add(boxMesh(far - 0.35, 0, far + 0.35, L, 0, 4.6, fenceM));
        surroundGroup.add(boxMesh(cx - W / 2, L - 0.35, cx + W / 2, L + 0.35, 0, 4.6, fenceM));
        continue;
      }
      addPlotLot(cx, L / 2, 'front', li++);
      addPlotLot(cx, L + L / 2 + 8, 'back', li++);
    }
    // Rear row directly behind plot
    for (let k = -1; k <= 1; k++) {
      addPlotLot(W / 2 + k * stepX, L + L / 2 + 8, 'back', li++);
    }
    // Across main front road
    const acrossCy = frontRoadY0 - 6.5 - L / 2;
    for (let k = -4; k <= 4; k++) {
      if (Math.abs(k) <= 2) continue; // open green opposite the house: the street view stays clear
      addPlotLot(W / 2 + k * stepX, acrossCy, 'back', li++);
    }
    for (let k = -4; k <= 4; k++) {
      const tr = buildRealisticTree('broadleaf', W / 2 + k * 26, frontRoadY0 - 34 - ((k * k * 7) % 23), 7, 3.4, k * 1.7 + 9.1, mat);
      surroundGroup.add(tr);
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
      const bodyIM = new THREE.InstancedMesh(unitBox, mat('#F4F1EA', { roughness: 0.92 }), lots.length);
      const paraIM = new THREE.InstancedMesh(unitBox, mat('#D8D1C5', { roughness: 0.88 }), lots.length);
      const copingIM = new THREE.InstancedMesh(unitBox, mat('#C6C0B4', { roughness: 0.85 }), lots.length);
      const doorIM = new THREE.InstancedMesh(unitBox, mat('#6B3F24', { roughness: 0.65 }), lots.length);
      const lawnIM = new THREE.InstancedMesh(unitBox, mat('#7C8C5C', { roughness: 0.95 }), lots.length);
      const wallL_IM = new THREE.InstancedMesh(unitBox, mat('#DFD9CE', { roughness: 0.9 }), lots.length);
      const wallR_IM = new THREE.InstancedMesh(unitBox, mat('#DFD9CE', { roughness: 0.9 }), lots.length);
      const gateIM = new THREE.InstancedMesh(unitBox, mat('#1E293B', { metalness: 0.45, roughness: 0.45 }), lots.length);
      const tankIM = new THREE.InstancedMesh(new THREE.CylinderGeometry(1.8, 1.8, 3.2, 10), mat('#2F3337', { roughness: 0.6 }), lots.length);
      const trunkIM = new THREE.InstancedMesh(new THREE.CylinderGeometry(0.22, 0.35, 6, 7), mat('#6B4F3A', { roughness: 0.9 }), lots.length);
      const leafIM = new THREE.InstancedMesh(new THREE.DodecahedronGeometry(3.0, 1), mat('#6B7F4C', { roughness: 0.95 }), lots.length);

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
        kind === 'lawn' ? mat('#7C9656', { roughness: 0.95 }, 'grass', 4)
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
      isLawn ? mat('#7C9656', { roughness: 0.95 }, 'grass', 4) : mat('#B9B4AA', { roughness: 0.85 }, 'terrace', 3)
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
      if (bx0.kind === 'roof_tiles') continue; // the sloped eave below runs round the whole roof
      let bx = bx0;
      if (plotPoly && bx.z0 < 0.5) {
        if (bx.y0 < 1.0 && (bx.kind === 'boundary_wall' || bx.kind === 'pier' || bx.kind === 'coping')) {
          if (bx.x1 <= frontSpan[0] + 0.05 || bx.x0 >= frontSpan[1] - 0.05) continue;
          bx = { ...bx, x0: Math.max(bx.x0, frontSpan[0]), x1: Math.min(bx.x1, frontSpan[1]) };
        } else if (!inPlot((bx.x0 + bx.x1) / 2, (bx.y0 + bx.y1) / 2)) continue;
      }
      const isMetal = bx.material === 'metal' || (!bx.material && (bx.kind === 'gate' || bx.kind === 'frame' || bx.kind === 'fin'));
      const bxColor =
        bx.kind === 'boundary_wall'
          ? wallBaseHex
          : isSpanish && isLoud(bx.color) && !/shutter|tile_band|beam|eave|soffit|grille/.test(bx.kind)
            ? '#DFD7C8'
            : bx.color;
      // material of the box: named by the scene, else read from its kind and colour
      const woody = /^#(8B5A2B|B45309|92400E|78350F)$/i.test(bx.color);
      const bxTex: TexKind | undefined =
        bx.kind === 'roof_tiles' || bx.material === 'clay_tile' ? 'roof_tile'
          : bx.material === 'wood' ? 'wood' : bx.material === 'stone' ? 'stone' : bx.material === 'brick' ? 'brick'
            : bx.material === 'plaster' && bx.kind !== 'boundary_wall' ? 'plaster'
          : bx.kind === 'boundary_wall' ? facadeTex
            : bx.kind === 'cladding' ? (woody ? 'wood' : /^#9A3F25$/i.test(bx.color) ? 'brick' : 'stone')
              : woody && /soffit|fin|pergola/.test(bx.kind) ? 'wood'
                : bx.kind === 'pier' ? 'stone'
                  : isMetal ? undefined : 'plaster';
      const m = bx.kind === 'glass_slot'
        ? new THREE.MeshStandardMaterial({ color: '#2B3942', metalness: 0.55, roughness: 0.05, transparent: true, opacity: 0.8, envMapIntensity: 1.7 })
        : bx.kind === 'light'
          ? mat(bxColor, { emissive: new THREE.Color('#FFD28A'), emissiveIntensity: 0.85 })
          : mat(bxColor, isMetal && bxTex !== 'wood' ? { metalness: 0.35, roughness: 0.45 } : { roughness: 0.88 }, bxTex);
      const shaped = facadeShape(bx, bx.kind === 'eave' ? mat('#A0522D', { roughness: 0.6 }, 'roof_tile', 3) : m);
      houseFacadeGroup(bx).add(shaped || boxMesh(bx.x0, bx.y0, bx.x1, bx.y1, bx.z0, bx.z1, m));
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
  for (const s of sc.site) {
    if (plotPoly && s.kind === 'lawn') continue;
      if (!s.kind.includes('lawn')) continue;
      const span = s.x1 - s.x0;
      if (span < 4) continue;
      const count = Math.min(4, Math.max(2, Math.floor(span / 4)));
      for (let i = 0; i < count; i++) {
        const sx = s.x0 + 1.4 + ((span - 2.8) * i) / Math.max(1, count - 1);
        const sy = s.y0 + 1.1;
        const sh = leafCrown([[0, 0.55, 0, 0.8], [0.6, 0.4, 0.1, 0.55], [-0.55, 0.42, 0, 0.5]], 46, 0.34, i * 2.1 + 7);
        sh.position.set(sx, 0.05, -sy);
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
  plinthM.polygonOffset = true; // behind a wall that stands on the same line
  plinthM.polygonOffsetFactor = 2;
  plinthM.polygonOffsetUnits = 2;
  for (const p of sc.plinth || []) { const m = extrude(p, [], 0, H.plinth, plinthM); root.add(m); walkable.push(m); }
  for (const pb of sc.porch_base || []) { const m = extrude(pb.poly, [], 0, pb.h, plinthM); root.add(m); walkable.push(m); }

  // Floors: terraces/balconies get paving tiles, never grass
  for (const f of sc.floors) {
    const isTerrace = f.finish === 'terrace_tile' || f.finish === 'paving' || /terrace|balcony|porch|patio/i.test(f.room || '');
    const texKind: TexKind = isTerrace ? 'terrace' : f.finish === 'wood' ? 'wood' : 'tile';
    const col = isTerrace ? (FINISH.terrace_tile || '#C98F6B') : (FINISH[f.finish] || '#E5E1D8');
    const fm = mat(col, { roughness: isTerrace ? 0.65 : 0.45 }, texKind, 3);
    const m = f.poly ? extrude(f.poly, [], f.z - 0.1, 0.13, fm) : boxMesh(f.x0, f.y0, f.x1, f.y1, f.z - 0.1, f.z + 0.03, fm);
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
      grad.addColorStop(0, 'rgba(12, 16, 20, 0.25)');
      grad.addColorStop(0.55, 'rgba(12, 16, 20, 0.12)');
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
    const slabMesh = s.poly ? extrude(s.poly, [], s.z, s.t, slabM) : boxMesh(s.x0, s.y0, s.x1, s.y1, s.z, s.z + s.t, slabM);
    slabMesh.add(new THREE.LineSegments(new THREE.EdgesGeometry(slabMesh.geometry, 28), edgeLineMat));
    ceil(s.level).add(slabMesh);
  }

  // R3b Section C: Spanish style roof recipe — flat top terrace + 3ft sloped barrel-tile eave band + vigas,
  // 4-sided hip roof on mumty with 1.5ft overhang + ridge cap, water tank behind parapet on main terrace.
  const nonMumtyLevels = sc.levels.filter((l) => !l.roof).map((l) => l.level);
  const topMainLv = nonMumtyLevels.length > 0 ? Math.max(...nonMumtyLevels) : 0;
  const topMainSlabs = sc.slabs.filter((s) => s.level === topMainLv && !s.poly);
  if (isSpanish && sc.slabs.length > 0) {
    const roofTileM = mat('#A0522D', { roughness: 0.6 }, 'roof_tile', 3);
    const vigaM = mat('#4A2E1F', { roughness: 0.7 }, 'wood', 1);
    const ridgeM = mat('#8E4425', { roughness: 0.65 });
    const soffitM = mat(sc.palette?.wall_upper || '#EDE3D0', { roughness: 0.85, side: THREE.DoubleSide });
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
      const overSlab = (x: number, y: number) => topMainSlabs.some((q) => x > q.x0 - 0.05 && x < q.x1 + 0.05 && y > q.y0 - 0.05 && y < q.y1 + 0.05);
      const reach = run * 0.85, zIn = rz + rise * 0.85, zOut = rz - rise * 0.15;
      roofTileM.side = THREE.DoubleSide;
      /** One side of the tiled edge: from the parapet down and outward, closed underneath, cut at 45 degrees at an outer corner. */
      const addEave = (ax: number, ay: number, bx: number, by: number, nx: number, ny: number) => {
        const len = Math.hypot(bx - ax, by - ay), tx = (bx - ax) / len, ty = (by - ay) / len;
        // an outer corner: beyond this end there is no roof, neither straight on nor on the outer side
        const corner = (x: number, y: number, dir: number) =>
          !overSlab(x + tx * dir * 0.7 - nx * 0.7, y + ty * dir * 0.7 - ny * 0.7) && !overSlab(x + tx * dir * 0.7 + nx * 0.7, y + ty * dir * 0.7 + ny * 0.7);
        const ea = corner(ax, ay, -1) ? 1 : 0, eb = corner(bx, by, 1) ? 1 : 0;
        const at = (x: number, y: number, z: number): [number, number, number] => [x, z, -y];
        const inner = (x: number, y: number, e: number, dir: number, z: number) => at(x - nx * 0.25 - tx * dir * e * 0.25, y - ny * 0.25 - ty * dir * e * 0.25, z);
        const outer = (x: number, y: number, e: number, dir: number, z: number) => at(x + nx * reach + tx * dir * e * reach, y + ny * reach + ty * dir * e * reach, z);
        const t = 0.3;
        const P = [inner(ax, ay, ea, -1, zIn), inner(bx, by, eb, 1, zIn), outer(bx, by, eb, 1, zOut), outer(ax, ay, ea, -1, zOut)];
        const Q = P.map(([x, y, z]) => [x, y - t, z] as [number, number, number]);
        const tri: number[] = [];
        const quad = (q0: number[], q1: number[], q2: number[], q3: number[]) => tri.push(...q0, ...q1, ...q2, ...q0, ...q2, ...q3);
        quad(P[0], P[3], P[2], P[1]);
        quad(P[3], Q[3], Q[2], P[2]);
        quad(P[0], Q[0], Q[3], P[3]);
        quad(P[1], P[2], Q[2], Q[1]);
        const tiles = new THREE.BufferGeometry();
        tiles.setAttribute('position', new THREE.Float32BufferAttribute(tri, 3));
        tiles.computeVertexNormals();
        const top = new THREE.Mesh(tiles, roofTileM);
        top.name = 'eave-band';
        top.castShadow = true;
        top.receiveShadow = true;
        eaveGroup.add(top);
        // plastered underside, down to the wall
        const under: number[] = [];
        const wallA = at(ax - nx * 0.05, ay - ny * 0.05, rz - rise * 0.55), wallB = at(bx - nx * 0.05, by - ny * 0.05, rz - rise * 0.55);
        for (const v of [Q[3], wallA, wallB, Q[3], wallB, Q[2]]) under.push(...v);
        const ug = new THREE.BufferGeometry();
        ug.setAttribute('position', new THREE.Float32BufferAttribute(under, 3));
        ug.computeVertexNormals();
        eaveGroup.add(new THREE.Mesh(ug, soffitM));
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
      for (const s0 of topMainSlabs) {
        const others = topMainSlabs.filter((o) => o !== s0);
        // front edge (y0)
        for (const [a, b] of free(s0.x0, s0.x1, others.filter((o) => near(o.y1, s0.y0)).map((o) => [o.x0, o.x1] as [number, number]))) {
          addEave(a, s0.y0, b, s0.y0, 0, -1);
          for (let vx = a + 1.5; vx <= b - 1.5; vx += 3.0) {
            eaveGroup.add(boxMesh(vx - 0.16, s0.y0 - 1.4, vx + 0.16, s0.y0 + 0.2, rz - 0.55, rz - 0.2, vigaM));
          }
        }
        // back edge (y1)
        for (const [a, b] of free(s0.x0, s0.x1, others.filter((o) => near(o.y0, s0.y1)).map((o) => [o.x0, o.x1] as [number, number]))) {
          addEave(a, s0.y1, b, s0.y1, 0, 1);
        }
        // left edge (x0)
        for (const [a, b] of free(s0.y0, s0.y1, others.filter((o) => near(o.x1, s0.x0)).map((o) => [o.y0, o.y1] as [number, number]))) {
          addEave(s0.x0, a, s0.x0, b, -1, 0);
        }
        // right edge (x1)
        for (const [a, b] of free(s0.y0, s0.y1, others.filter((o) => near(o.x0, s0.x1)).map((o) => [o.y0, o.y1] as [number, number]))) {
          addEave(s0.x1, a, s0.x1, b, 1, 0);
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

  // Overhead tank, spiral stair to the mumty roof and roofs over the rear terraces: placed by the engine
  // (generation/roof_extras.py), the same as in the elevation and the still pictures
  const roofLv = sc.levels.find((l) => l.roof)?.level;
  const steelM = mat('#33393F', { metalness: 0.75, roughness: 0.38 });
  const inThree = (x: number, y: number, z: number) => new THREE.Vector3(x, z, -y);
  const bar = (p: THREE.Vector3, q: THREE.Vector3, r: number, m: THREE.Material) => {
    const mesh = new THREE.Mesh(new THREE.CylinderGeometry(r, r, p.distanceTo(q), 8), m);
    mesh.position.copy(p).add(q).multiplyScalar(0.5);
    mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), q.clone().sub(p).normalize());
    mesh.castShadow = true;
    return mesh;
  };
  // designs saved before the engine placed the tank: at the back of the mumty roof
  const mSlab = roofLv === undefined ? undefined : sc.slabs.find((q) => q.level === roofLv);
  const tank = sc.tank || (mSlab && !isSpanish
    ? { x0: (mSlab.x0 + mSlab.x1) / 2 - 1.7, x1: (mSlab.x0 + mSlab.x1) / 2 + 1.7, y0: mSlab.y1 - 4.2, y1: mSlab.y1 - 0.8, z0: mSlab.z + mSlab.t + 0.55, z1: mSlab.z + mSlab.t + 4.3, stand: false, base: mSlab.z + mSlab.t }
    : undefined);
  if (tank && roofLv !== undefined) {
    const t = tank, g = ceil(roofLv), r = (t.x1 - t.x0) / 2, cx = (t.x0 + t.x1) / 2, cy = (t.y0 + t.y1) / 2;
    const h = t.z1 - t.z0;
    // ribbed drum, shoulder and lid as one turned profile
    const prof: THREE.Vector2[] = [new THREE.Vector2(0, 0), new THREE.Vector2(r, 0)];
    for (let k = 0; k < 6; k++) {
      const a = (h * 0.8 * k) / 6, c = (h * 0.8 * (k + 1)) / 6;
      prof.push(new THREE.Vector2(r, a + 0.06), new THREE.Vector2(r, c - 0.12), new THREE.Vector2(r * 0.96, c - 0.07), new THREE.Vector2(r * 0.96, c - 0.01));
    }
    prof.push(new THREE.Vector2(r, h * 0.82), new THREE.Vector2(r * 0.86, h * 0.92), new THREE.Vector2(r * 0.4, h), new THREE.Vector2(r * 0.34, h), new THREE.Vector2(r * 0.34, h + 0.2), new THREE.Vector2(0, h + 0.22));
    const drum = new THREE.Mesh(new THREE.LatheGeometry(prof, 36), mat('#262B30', { roughness: 0.48, metalness: 0.02 }));
    drum.position.set(cx, t.z0, -cy);
    drum.castShadow = true; drum.receiveShadow = true;
    g.add(drum);
    if (t.stand) {
      for (const [px, py] of [[t.x0 + 0.1, t.y0 + 0.1], [t.x1 - 0.1, t.y0 + 0.1], [t.x0 + 0.1, t.y1 - 0.1], [t.x1 - 0.1, t.y1 - 0.1]]) {
        g.add(boxMesh(px - 0.12, py - 0.12, px + 0.12, py + 0.12, t.base, t.z0, steelM));
      }
      g.add(boxMesh(t.x0 - 0.1, t.y0 - 0.1, t.x1 + 0.1, t.y1 + 0.1, t.z0 - 0.2, t.z0, steelM));
      g.add(bar(inThree(t.x0 + 0.1, t.y0 + 0.1, t.base + 0.2), inThree(t.x1 - 0.1, t.y0 + 0.1, t.z0 - 0.3), 0.05, steelM));
      g.add(bar(inThree(t.x1 - 0.1, t.y0 + 0.1, t.base + 0.2), inThree(t.x0 + 0.1, t.y0 + 0.1, t.z0 - 0.3), 0.05, steelM));
    } else {
      const block = mat('#A9A59C', { roughness: 0.9 }, 'plaster');
      for (const k of [-0.62, 0.62]) g.add(boxMesh(cx + k * r - 0.35, cy - r * 0.9, cx + k * r + 0.35, cy + r * 0.9, t.z0 - 0.55, t.z0, block));
    }
  }
  if (sc.spiral && roofLv !== undefined) {
    const sp = sc.spiral, g = ceil(roofLv), n = Math.max(6, Math.round((sp.z1 - sp.z0) / 0.64));
    const end = ({ right: 180, left: 0, back: 270, front: 90 } as Record<string, number>)[sp.side] ?? 180;
    const at = (deg: number, r: number): [number, number] => [sp.x + r * Math.cos((deg * Math.PI) / 180), sp.y + r * Math.sin((deg * Math.PI) / 180)];
    g.add(bar(inThree(sp.x, sp.y, sp.z0), inThree(sp.x, sp.y, sp.z1 + 3), 0.16, steelM));
    let prev: THREE.Vector3 | null = null;
    for (let k = 0; k < n; k++) {
      const a0 = end - (n - k) * 27, a1 = a0 + 27, z = sp.z0 + ((sp.z1 - sp.z0) * (k + 1)) / n;
      const tread = extrude([at(a0, 0.14), at(a0, sp.r), at(a0 + 13.5, sp.r), at(a1, sp.r), at(a1, 0.14)] as Pt[], [], z - 0.12, 0.12, steelM);
      g.add(tread);
      const [bx, by] = at(a0 + 13.5, sp.r - 0.07);
      const topP = inThree(bx, by, z + 3);
      g.add(bar(inThree(bx, by, z), topP, 0.035, steelM));
      if (prev) g.add(bar(prev, topP, 0.06, steelM));
      prev = topP;
    }
    // guard rail round the flat mumty roof the stair leads to, open where it arrives
    const mr = !isSpanish ? sc.rooms.find((q) => q.level === roofLv && /STAIR|MUMTY/i.test(q.name)) : undefined;
    if (mr) {
      const zt = sp.z1, c: [number, number][] = [[mr.x0, mr.y0], [mr.x1, mr.y0], [mr.x1, mr.y1], [mr.x0, mr.y1]];
      const sideOf = ['front', 'right', 'back', 'left'];
      for (let i = 0; i < 4; i++) {
        const [ax, ay] = c[i], [bx, by] = c[(i + 1) % 4], len = Math.hypot(bx - ax, by - ay);
        const runs: [number, number][] = [[0, len]];
        if (sideOf[i] === sp.side) {
          const along = Math.abs(((sp.x - ax) * (bx - ax) + (sp.y - ay) * (by - ay)) / len);
          runs.splice(0, 1, [0, Math.max(0, along - 1.6)], [Math.min(len, along + 1.6), len]);
        }
        for (const [u0, u1] of runs) {
          if (u1 - u0 < 0.6) continue;
          const P = (u: number, z: number) => inThree(ax + ((bx - ax) * u) / len, ay + ((by - ay) * u) / len, z);
          for (const dz of [1.1, 2.1, 3.1]) g.add(bar(P(u0, zt + dz), P(u1, zt + dz), dz > 3 ? 0.06 : 0.035, steelM));
          const m2 = Math.max(1, Math.round((u1 - u0) / 3));
          for (let k = 0; k <= m2; k++) { const u = u0 + ((u1 - u0) * k) / m2; g.add(bar(P(u, zt), P(u, zt + 3.1), 0.05, steelM)); }
        }
      }
    }
  }
  for (const c of sc.covers || []) {
    const g = ceil(c.level);
    g.add(boxMesh(c.x0, c.y0, c.x1, c.y1, c.z, c.z + c.t, mat(slabHex, { roughness: 0.88 }, 'plaster', 2)));
    g.add(boxMesh(c.x0 - 0.06, c.y0 - 0.06, c.x1 + 0.06, c.y1 + 0.06, c.z + c.t - 0.12, c.z + c.t - 0.02, steelM));
    for (const [px, py] of c.posts) g.add(boxMesh(px - 0.22, py - 0.22, px + 0.22, py + 0.22, c.z0, c.z, steelM));
  }

  // Walls (plaster texture, roughness 0.9)
    const enclosed = (lv: number) => sc.rooms.filter((q) => q.level === lv && q.enclosed !== false);
  const insideAt = (lv: number) => {
    const rs = enclosed(lv);
    return (px: number, py: number) => rs.some((q) => (q.poly ? inOutline(q.poly, px, py) : px > q.x0 && px < q.x1 && py > q.y0 && py < q.y1));
  };
  for (const w of sc.walls) {
    const wCol = w.level >= 1 ? wallUpperHex : wallBaseHex;
    const m = extrude(w.outer, w.holes, w.z0, w.h, mat(wCol, { roughness: 0.9 }, 'plaster', 3));
    paintWalls(m, wCol, INTERIOR_WALL, insideAt(w.level), facadeTex);
    m.add(new THREE.LineSegments(new THREE.EdgesGeometry(m.geometry, 28), edgeLineMat));
    lvl(w.level).add(m);
    (wallsByLevel[w.level] = wallsByLevel[w.level] || []).push(m);
  }

  // Openings: sill, lintel, physical glass, walnut/steel frame, stucco surround & Spanish grilles
  const frameM = mat(frameHex, { metalness: isSpanish ? 0.08 : 0.4, roughness: isSpanish ? 0.6 : 0.4 }, isSpanish ? 'wood' : undefined, 1);
  const sillM = mat(isSpanish ? '#C9A88C' : '#CBD5E1', { roughness: 0.78 }, 'stone', 1);
  const surroundM = mat('#F4EDE0', { roughness: 0.88 }, 'plaster', 1);
  const grilleM = mat('#1E2328', { metalness: 0.6, roughness: 0.4 });
  // dark reflective panes (sky in the glass, rooms just visible); no transmission pass, which cost a full extra render
  const glassM = new THREE.MeshStandardMaterial({
    color: '#33424B', transparent: true, opacity: 0.62, metalness: 0.55, roughness: 0.05, envMapIntensity: 1.7,
  });
  const shapeOf = pal.opening_shape || 'rect';
  for (const op of sc.openings) {
    // an opening in a slanted wall is built like one in a straight wall, in a group turned to the wall's direction
    const tilt = op.orient === 'd' && op.p0 && op.p1 ? { x: op.p0[0], y: op.p0[1], a: Math.atan2(op.p1[1] - op.p0[1], op.p1[0] - op.p0[0]) } : null;
    const o = tilt ? { ...op, orient: 'h' as const } : op;
    let g = lvl(o.level);
    if (tilt) {
      const turned = new THREE.Group();
      turned.position.set(tilt.x, 0, -tilt.y);
      turned.rotation.y = tilt.a;
      g.add(turned);
      g = turned;
    }
    const wallC = o.level >= 1 ? wallUpperHex : wallBaseHex;
    const wallM = mat(wallC, { roughness: 0.9 }, 'plaster', 3);
    const insideRoom = insideAt(o.level);
    const inside = tilt
      ? (px: number, py: number) => insideRoom(tilt.x + Math.cos(tilt.a) * px - Math.sin(tilt.a) * py, tilt.y + Math.sin(tilt.a) * px + Math.cos(tilt.a) * py)
      : insideRoom;
    const piece = (a0: number, a1: number, z0: number, z1: number, m: THREE.Material, inset = 0) => {
      const t0 = o.t0 + inset, t1 = o.t1 - inset;
      const mesh = o.orient === 'h' ? boxMesh(a0, t0, a1, t1, z0, z1, m) : boxMesh(t0, a0, t1, a1, z0, z1, m);
      paintWalls(mesh, wallC, INTERIOR_WALL, inside, facadeTex);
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
      paintWalls(im, wallC, INTERIOR_WALL, inside, facadeTex);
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
  const extLeaves: THREE.Object3D[] = [];
  for (const lf of sc.leaves) {
    const leafGroup = new THREE.Group();
    if ((lf as { ext?: boolean }).ext) extLeaves.push(leafGroup); // closed from outside, out of the way in the walkthrough
    lvl(lf.level).add(leafGroup);
    if ((lf as { glazed?: boolean }).glazed) {
      // balcony door: glass in a slim frame, with a kick rail
      const mid = (t: number): Pt => [lf.hinge[0] + (lf.tip[0] - lf.hinge[0]) * t, lf.hinge[1] + (lf.tip[1] - lf.hinge[1]) * t];
      const gl = segMesh(lf.hinge, lf.tip, 0.05, lf.z0 + 0.1, lf.z0 + lf.h - 0.1, glassM); gl.castShadow = false; leafGroup.add(gl);
      leafGroup.add(segMesh(lf.hinge, lf.tip, 0.16, lf.z0, lf.z0 + 0.5, frameM), segMesh(lf.hinge, lf.tip, 0.16, lf.z0 + lf.h - 0.2, lf.z0 + lf.h, frameM));
      for (const [a, b] of [[0, 0.06], [0.47, 0.53], [0.94, 1]]) leafGroup.add(segMesh(mid(a), mid(b), 0.16, lf.z0, lf.z0 + lf.h, frameM));
    } else leafGroup.add(segMesh(lf.hinge, lf.tip, 0.15, lf.z0, lf.z0 + lf.h, leafM));
    const hx = lf.hinge[0] + (lf.tip[0] - lf.hinge[0]) * 0.85;
    const hy = lf.hinge[1] + (lf.tip[1] - lf.hinge[1]) * 0.85;
    leafGroup.add(boxMesh(hx - 0.08, hy - 0.14, hx + 0.08, hy + 0.14, lf.z0 + 3.1, lf.z0 + 3.35, handleM));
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
  const stairGlass = new THREE.MeshStandardMaterial({ color: '#D7E6EA', transparent: true, opacity: 0.26, roughness: 0.04, metalness: 0.3, side: THREE.DoubleSide, envMapIntensity: 1.6 });
  const newelM = mat('#EFE9DD', { roughness: 0.55 });
  for (const st of sc.stairs) {
    const g = lvl(st.level), fin = st.finish || 'glass';
    const treadM = fin === 'timber' ? mat('#8A5F3C', { roughness: 0.5 }, 'wood', 1) : fin === 'iron' ? mat('#B9703F', { roughness: 0.6 }, 'tile', 1) : stepM;
    const railM = fin === 'timber' ? mat('#6B4A30', { roughness: 0.5 }, 'wood', 1) : fin === 'baluster' ? mat('#6A4B35', { roughness: 0.45 }, 'wood', 1) : handM;
    const V = (x: number, y: number, z: number) => new THREE.Vector3(x, z, -y);
    /** a hand rail over the inner edge of the steps, with the infill of the house style under it */
    const rail = (pts: THREE.Vector3[]) => {
      for (let i = 0; i < pts.length; i++) {
        const p = pts[i], q = pts[i + 1];
        const top = p.clone().setY(p.y + 3);
        if (fin === 'iron') { g.add(rod(p, top, 0.035, grilleM)); if (i % 2) { const kn = new THREE.Mesh(new THREE.SphereGeometry(0.1, 8, 6), grilleM); kn.position.copy(p).setY(p.y + 1.5); g.add(kn); } }
        else if (fin === 'baluster') {
          const b = new THREE.Mesh(new THREE.LatheGeometry([[0.1, 0], [0.1, 0.25], [0.05, 0.4], [0.12, 1.0], [0.06, 1.7], [0.08, 2.5], [0.09, 2.9]].map(([r, h]) => new THREE.Vector2(r, h)), 10), newelM);
          b.position.copy(p); b.castShadow = true; g.add(b);
        } else if (fin === 'timber') g.add(rod(p, top, 0.05, railM));
        else if (i % 4 === 0 || !q) g.add(rod(p, top, 0.045, mat('#C9CED2', { metalness: 0.9, roughness: 0.25 })));
        if (!q) continue;
        g.add(rod(top, q.clone().setY(q.y + 3), fin === 'baluster' || fin === 'timber' ? 0.1 : 0.06, railM));
        if (fin === 'glass') {
          const pg = new THREE.BufferGeometry().setFromPoints([p.clone().setY(p.y + 0.15), q.clone().setY(q.y + 0.15), q.clone().setY(q.y + 2.85), p.clone().setY(p.y + 2.85)]);
          pg.setIndex([0, 1, 2, 0, 2, 3]); pg.computeVertexNormals();
          pg.setAttribute('uv', new THREE.Float32BufferAttribute([0, 0, 1, 0, 1, 1, 0, 1], 2));
          g.add(new THREE.Mesh(pg, stairGlass));
        }
      }
    };
    const n = st.steps.length;
    st.steps.forEach((s0) => {
      // the flight stands inside the stairwell walls: treads drawn to the wall's outer line showed on the facade
      const wide = Math.abs(s0[2] - s0[0]) >= Math.abs(s0[3] - s0[1]);
      const s = st.kind === 'winder' ? s0 : wide ? [s0[0] + 0.45, s0[1], s0[2] - 0.45, s0[3], s0[4]] : [s0[0], s0[1] + 0.45, s0[2], s0[3] - 0.45, s0[4]];
      const m = boxMesh(s[0], s[1], s[2], s[3], s[4] - 0.14, s[4], treadM);
      g.add(m, boxMesh(s[0] + 0.03, s[1] + 0.03, s[2] - 0.03, s[3] - 0.03, s[4] - 0.62, s[4] - 0.14, newelM)); walkable.push(m);
    });
    for (const w of st.wedges || []) {
      const m = extrude(w.poly, [], w.z - 0.14, 0.14, treadM);
      g.add(m, extrude(w.poly, [], w.z - 0.66, 0.52, newelM)); walkable.push(m);
    }
    if (st.landing) {
      const ld = st.landing;
      const lm = boxMesh(ld[0] + 0.45, ld[1] + 0.45, ld[2] - 0.45, ld[3] - 0.45, ld[4] - 0.5, ld[4], treadM);
      g.add(lm); walkable.push(lm);
    }
    if (st.kind === 'round' && st.wedges) {
      rail(st.wedges.map((w) => { const [a, , , , e] = w.poly; return V((a[0] + e[0]) / 2, (a[1] + e[1]) / 2, w.z); }));
    } else {
      const n1 = st.kind === 'winder' ? st.steps.findIndex((s, k) => k > 0 && s[4] - st.steps[k - 1][4] > (st.steps[1][4] - st.steps[0][4]) * 1.5) : Math.floor(n / 2);
      const cut = n1 > 0 ? n1 : Math.floor(n / 2);
      for (const [a, b2, first] of [[0, cut, true], [cut, n, false]] as [number, number, boolean][]) {
        const seg = st.steps.slice(a, b2);
        if (seg.length < 2) continue;
        const longY = Math.abs(seg[0][3] - seg[0][1]) < Math.abs(seg[0][2] - seg[0][0]);
        rail(seg.map((s) => longY ? V(first ? s[2] - 0.08 : s[0] + 0.08, (s[1] + s[3]) / 2, s[4]) : V((s[0] + s[2]) / 2, first ? s[3] - 0.08 : s[1] + 0.08, s[4])));
      }
    }
  }

  // Parapets & balcony railings with muted coping & Spanish corbels
  const parM = mat(parapetHex, { roughness: 0.9 }, 'plaster', 2);
  const copingM = mat(slabHex, { roughness: 0.78 }, 'stone', 1);
  const corbelM = mat('#4A2E1F', { roughness: 0.7 }, 'wood', 1);
  const railM = mat(pal.rail || '#1E2328', { metalness: 0.6, roughness: 0.4 });
  const railGlass = new THREE.MeshStandardMaterial({ color: '#B9D2DA', transparent: true, opacity: 0.28, metalness: 0.2, roughness: 0.05, envMapIntensity: 1.5, depthWrite: false });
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
  for (const c of sc.columns) if (isSpanish) {
    const g = lvl(0), h = c.z1 - c.z0;
    const shaft = new THREE.Mesh(new THREE.CylinderGeometry(c.w * 0.4, c.w * 0.46, h, 24), colM);
    shaft.position.set(c.x, c.z0 + h / 2, -c.y); shaft.castShadow = true; shaft.receiveShadow = true;
    g.add(shaft);
    g.add(boxMesh(c.x - 0.62, c.y - 0.62, c.x + 0.62, c.y + 0.62, c.z0, c.z0 + 0.45, colM));
  } else lvl(0).add(boxMesh(c.x - c.w / 2, c.y - c.w / 2, c.x + c.w / 2, c.y + c.w / 2, c.z0, c.z1, colM));

  // Spanish porch: one wide stucco arch between the columns, with a tiled lean-to over it
  if (isSpanish) {
    for (const q of sc.rooms.filter((r) => r.level === 0 && r.category === 'porch')) {
      const zt = H.plinth + H.ftf - H.slab, w = q.x1 - q.x0, rise = Math.max(1.2, Math.min(2.4, w * 0.16)), z0 = zt - rise - 0.7, j = 1.15;
      const sh = new THREE.Shape();
      sh.moveTo(q.x0, z0); sh.lineTo(q.x0, zt); sh.lineTo(q.x1, zt); sh.lineTo(q.x1, z0); sh.lineTo(q.x1 - j, z0);
      const mid = (q.x0 + q.x1) / 2, half = w / 2 - j;
      for (let k = 0; k <= 24; k++) sh.lineTo(mid + half * Math.cos((Math.PI * k) / 24), z0 + rise * Math.sin((Math.PI * k) / 24));
      sh.lineTo(q.x0, z0);
      const arch = new THREE.Mesh(new THREE.ExtrudeGeometry(sh, { depth: 0.95, bevelEnabled: false }), mat(wallBaseHex, { roughness: 0.9 }, 'plaster', 3));
      arch.position.set(0, 0, -(q.y0 + 0.95));
      arch.castShadow = true; arch.receiveShadow = true;
      lvl(0).add(arch);
      const eave = new THREE.Mesh(new THREE.BoxGeometry(w + 1.6, 0.26, 2.1), mat('#A0522D', { roughness: 0.6 }, 'roof_tile', 3));
      eave.position.set(mid, H.plinth + H.ftf + 0.75, -(q.y0 - 0.2));
      eave.rotation.x = (26 * Math.PI) / 180;
      eave.castShadow = true; eave.receiveShadow = true;
      ceil(0).add(eave);
    }
  }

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

  // Furniture and vehicles. Vehicles are real models; nothing boxy stands in for them while they load.
  const wantsSuper = /sports\s*car|super\s*car/i.test(brief || '');
  const houseNo = Math.round(W * 7 + L * 3);
  let carIdx = 0;
  const carPaints: { car: number; mat: THREE.MeshPhysicalMaterial }[] = [];
  const vehicles: Promise<unknown>[] = [];
  for (const f of sc.furniture) {
    const ft = (f.type || '').toLowerCase();
    const isBike = ft === 'motorbike';
    if (!isBike && !ft.startsWith('car')) {
      const piece = buildFurniture(f, mat as never, pal.wood_accent || '#8B5A2B');
      if (piece) lvl(f.level).add(piece);
      continue;
    }
    if (!useGlbCars) continue;
    const idx = isBike ? 0 : carIdx++;
    const kind: CarKind = isBike ? 'bike'
      : idx === 0 && wantsSuper ? 'supercar'
        : ft.includes('suv') ? 'suv'
          : ft.includes('compact') ? 'sedan'
            : (houseNo + idx) % 2 === 0 ? 'coupe' : 'sedan';
    const holder = new THREE.Group();
    lvl(f.level).add(holder);
    vehicles.push(loadCarGlb(kind).then((glb) => {
      if (!glb) return;
      const car = glb.clone();
      // neighbouring cars never share a colour, and different houses start from different ones
      const paint = CAR_PAINTS[(houseNo + (isBike ? 4 : idx * 3)) % CAR_PAINTS.length];
      car.traverse((obj: any) => {
        if (!obj.isMesh || !obj.material) return;
        obj.castShadow = true;
        obj.receiveShadow = true;
        const fin = (Array.isArray(obj.material) ? obj.material : [obj.material]).map((m: THREE.Material) => {
          const nm = finishCarMaterial(m, paint);
          if (m.name === 'paint' && !isBike) carPaints.push({ car: idx, mat: nm as THREE.MeshPhysicalMaterial });
          return nm;
        });
        obj.material = Array.isArray(obj.material) ? fin : fin[0];
      });
      car.scale.setScalar(3.2808);
      const swap = f.rot === 90 || f.rot === 270;
      const w = swap ? f.l : f.w, d = swap ? f.w : f.l;
      // inside its rectangle of the plan, so it never pokes through a wall or the gate
      const size = new THREE.Box3().setFromObject(car).getSize(new THREE.Vector3());
      const fit = Math.min(1, (Math.max(w, d) - (isBike ? 0.1 : 0.35)) / Math.max(0.1, size.x), (Math.min(w, d) + (isBike ? 0.1 : 0.35)) / Math.max(0.1, size.z));
      car.scale.multiplyScalar(fit);
      car.rotation.y = (d >= w ? Math.PI / 2 : Math.PI) + (f.rot * Math.PI) / 180; // nose to the street, as the plan draws it
      if (isBike) { car.rotation.x = 0; car.rotateX(-0.12); }        // on its side stand
      car.position.set(f.x + f.w / 2, f.z, -(f.y + f.l / 2));
      holder.add(car);
      onAsyncAsset?.();
    }));
  }

  applyWorldUVs(root);
  addFitout(sc, lvl, ceil, mergeStaticGroup);

  return { root, glassM, byLevel, ceilings, wallsByLevel, walkable, horizonMat, horizonTex, surroundGroup, ground, plainGround, edgeLineMat, carPaints, extLeaves, vehiclesReady: Promise.all(vehicles) };
}

export type ViewName = 'corner' | 'street' | 'left' | 'aerial' | 'rear' | 'top';
const VIEW_LABEL: Record<ViewName, string> = {
  corner: 'Corner', street: 'Street front', left: 'Left corner', aerial: 'Aerial', rear: 'Rear', top: 'Top',
};
/** Camera place for a named view, far enough back for the whole plot to fit in the frame. */
export function homeView(W: number, L: number, aspect: number, view: ViewName = 'corner') {
  const fov = (42 * Math.PI) / 180;
  const hfov = 2 * Math.atan(Math.tan(fov / 2) * Math.max(0.5, aspect));
  // [azimuth from the street, elevation] in degrees, how much of the depth shows across the frame, target height
  const [az, elv, depth, ty] = {
    corner: [38, 15, 0.52, 11], left: [-38, 15, 0.52, 11], street: [0, 5, 0, 13], aerial: [32, 38, 0.62, 5],
    rear: [150, 24, 0.6, 9], top: [0.01, 88, 0, 0],
  }[view];
  const a = (az * Math.PI) / 180, e = (elv * Math.PI) / 180;
  const across = Math.abs(Math.cos(a)) * W + Math.abs(Math.sin(a)) * L * (0.45 + depth * 0.5) + 6;
  const up = 34 * Math.cos(e) + L * Math.sin(e) + 2;
  const dist = Math.max(across / 2 / Math.tan(hfov / 2), up / 2 / Math.tan(fov / 2)) + (view === 'top' ? 10 : Math.cos(a) * L * 0.2);
  const target = new THREE.Vector3(W / 2, ty, view === 'street' ? -L * 0.25 : view === 'top' || view === 'aerial' || view === 'rear' ? -L / 2 : -L * 0.36);
  const pos = new THREE.Vector3(Math.sin(a) * Math.cos(e), Math.sin(e), Math.cos(a) * Math.cos(e)).multiplyScalar(dist).add(target);
  pos.y = Math.max(6, pos.y);
  return { pos, target };
}

export default function House3DViewer({
  sceneUrl,
  height: wantedHeight = 640,
  brief,
  active = true,
}: {
  sceneUrl: string;
  height?: number;
  brief?: string;
  /** false while another tab is in front: nothing is drawn, so the page stays light */
  active?: boolean;
}) {
  const activeRef = useRef(active);
  activeRef.current = active;
  const mountRef = useRef<HTMLDivElement | null>(null);
  // a phone gets a frame it can show whole; turning the phone re-fits it
  const fitHeight = () => (typeof window === 'undefined' || window.innerWidth >= 1024 ? wantedHeight
    : Math.round(Math.max(300, Math.min(wantedHeight, window.innerHeight * (window.innerWidth > window.innerHeight ? 0.78 : 0.56)))));
  const [height, setHeight] = useState<number>(fitHeight);
  useEffect(() => {
    let w = window.innerWidth;
    const f = () => { if (window.innerWidth !== w) { w = window.innerWidth; setHeight(fitHeight()); } };
    window.addEventListener('resize', f);
    return () => window.removeEventListener('resize', f);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [wantedHeight]);
  const [carPaint, setCarPaint] = useState<number | null>(null);
  const [scene, setScene] = useState<Scene3D | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [mode, setMode] = useState<'orbit' | 'walk'>('orbit');
  const [showUpTo, setShowUpTo] = useState<number>(99);
  const [walkLevel, setWalkLevel] = useState<number>(0);
  const [room, setRoom] = useState<string>('');
  const [timeOfDay, setTimeOfDay] = useState<TimeOfDay>('noon');
  const [guidedTour, setGuidedTour] = useState(false);
  const [walkPos, setWalkPos] = useState<{ level: number }>({ level: 0 });
  /** goes up each time the house is drawn anew (another quality): what the buttons had set is then set again */
  const [built, setBuilt] = useState(0);
  const [tour, setTour] = useState<{ stop: TourStop; index: number; count: number; playing: boolean; ended: boolean } | null>(null);
  const [tourSpeed, setTourSpeed] = useState(1);
  const [full, setFull] = useState(false);
  const [note, setNote] = useState('');
  const frameRef = useRef<HTMLDivElement | null>(null);
  const darkRef = useRef<HTMLDivElement | null>(null);
  const barRef = useRef<HTMLDivElement | null>(null);
  const dotRef = useRef<SVGGElement | null>(null);
  const [quality, setQuality] = useState<QualityLevel>(() =>
    typeof window !== 'undefined' && window.innerWidth < 768 ? 'low' : 'high'
  );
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
    renderer.setPixelRatio(quality === 'low' ? 1 : Math.min(window.devicePixelRatio, 2));
    renderer.setSize(el.clientWidth, el.clientHeight || height);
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
      const cloudMat = new THREE.SpriteMaterial({ map: cloudTex, transparent: true, opacity: 0.8, depthWrite: false, fog: false });
      for (const [cx, cy, cz, sx, sy] of [
        [-140, 118, -240, 150, 62],
        [95, 150, -270, 190, 74],
        [230, 112, -150, 140, 56],
        [-230, 118, 80, 160, 62],
        [60, 140, 240, 170, 66],
        [-60, 96, -290, 120, 42],
        [240, 100, 90, 130, 48],
        [-180, 92, 230, 130, 46],
      ] as [number, number, number, number, number][]) {
        const sp = new THREE.Sprite(cloudMat);
        sp.position.set(cx, cy, cz);
        sp.scale.set(sx, sy, 1);
        cloudsGroup.add(sp);
      }
    }

    let pmrem: THREE.PMREMGenerator | null = null;
    let envTex: THREE.Texture | null = null;
    const makeEnv = (tod: TimeOfDay) => {
      if (quality === 'low') return;
      // light and reflections come from the same sky the visitor sees (not from an indoor studio)
      const p = TIME_PRESETS[tod];
      const envScene = new THREE.Scene();
      const geo = new THREE.SphereGeometry(100, 32, 24);
      const cols: number[] = [];
      const grey = new THREE.Color('#C9CCCE');
      const top = new THREE.Color(p.skyTop).lerp(grey, 0.45), mid = new THREE.Color(p.skyMid).lerp(grey, 0.4), hor = new THREE.Color(p.horizon), gr = new THREE.Color('#6C6A5C');
      const ps = geo.getAttribute('position');
      for (let i = 0; i < ps.count; i++) {
        const h = ps.getY(i) / 100;
        const c = h < -0.02 ? gr.clone() : h < 0.25 ? hor.clone().lerp(mid, Math.max(0, h) / 0.25) : mid.clone().lerp(top, (h - 0.25) / 0.75);
        cols.push(c.r, c.g, c.b);
      }
      geo.setAttribute('color', new THREE.Float32BufferAttribute(cols, 3));
      const m = new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.BackSide });
      envScene.add(new THREE.Mesh(geo, m));
      pmrem = pmrem || new THREE.PMREMGenerator(renderer);
      const next = pmrem.fromScene(envScene, 0.02).texture;
      s3.environment = next;
      s3.environmentIntensity = 0.7;
      envTex?.dispose();
      envTex = next;
      geo.dispose();
      m.dispose();
    };
    makeEnv(timeOfDay);

    const cam = new THREE.PerspectiveCamera(OUT_FOV, el.clientWidth / (el.clientHeight || height), 0.5, 2200);
    const W = scene.plot.w, L = scene.plot.l;
    const home = homeView(W, L, el.clientWidth / height);
    cam.position.copy(home.pos);
    cam.rotation.order = 'YXZ';

    const hemi = new THREE.HemisphereLight('#FFFFFF', '#7A8A6A', preset.hemiInt + (quality === 'low' ? 0.35 : 0));
    s3.add(hemi);
    const sun = new THREE.DirectionalLight(preset.sunColor, preset.sunInt);
    sun.position.set(...getSunPosForCompass(timeOfDay, scene.site_context));
    sun.target.position.set(W / 2, 0, -L / 2);
    sun.castShadow = true;
    const smSize = quality === 'high' ? 4096 : quality === 'medium' ? 2048 : 1024;
    sun.shadow.mapSize.set(smSize, smSize);
    sun.shadow.bias = -0.0004;
    sun.shadow.normalBias = 0.06;
    sun.shadow.radius = 2.5;
    const padX = Math.hypot(W, L) / 2 + 14, padZ = padX; // tight box round the plot: sharper shadows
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
      true
    );
    s3.add(house.root);

    const orbit = new OrbitControls(cam, renderer.domElement);
    orbit.target.copy(home.target);
    orbit.enableDamping = true;
    orbit.dampingFactor = 0.06;
    orbit.minPolarAngle = 0.08;
    orbit.maxPolarAngle = Math.PI * 0.48;
    orbit.minDistance = Math.max(14, Math.min(W, L) * 0.45);
    orbit.maxDistance = Math.max(180, Math.max(W, L) * 3.2);
    orbit.update();

    const isPhone = typeof window !== 'undefined' && window.innerWidth < 768;
    let composer: EffectComposer | null = null;
    let ssaoPass: GTAOPass | null = null;
    if (quality === 'high' && !isPhone) {
      try {
        // without samples the composer draws to a plain buffer and every edge is jagged
        const pr = renderer.getPixelRatio();
        const rt = new THREE.WebGLRenderTarget(Math.max(1, el.clientWidth * pr), Math.max(1, height * pr), { type: THREE.HalfFloatType, samples: 4 });
        composer = new EffectComposer(renderer, rt);
        composer.addPass(new RenderPass(s3, cam));
        const ao = new GTAOPass(s3, cam, Math.max(1, el.clientWidth), Math.max(1, height));
        ao.updateGtaoMaterial({ radius: 3.2, distanceExponent: 1.4, thickness: 2.5, scale: 1.15, samples: 12 }); // feet
        ao.blendIntensity = 0.85;
        // leaves are cut out of square cards and glass is see-through: left in, both would throw a dark halo
        const pass = ao as any;
        const hide = pass.overrideVisibility?.bind(pass);
        if (hide) {
          pass.overrideVisibility = () => {
            hide();
            s3.traverse((o: any) => {
              const m = o.material;
              if (o.isMesh && o.visible && m && !Array.isArray(m) && (m.alphaTest > 0 || m.transparent)) {
                pass._visibilityCache.set(o, true);
                o.visible = false;
              }
            });
          };
        }
        ssaoPass = ao;
        composer.addPass(ssaoPass);
        composer.addPass(new OutputPass());
      } catch {
        composer?.dispose();
        composer = null;
        ssaoPass = null;
      }
    }

    const keys: Record<string, boolean> = {};
    const typing = (e: KeyboardEvent) => /^(INPUT|TEXTAREA|SELECT)$/.test((e.target as HTMLElement)?.tagName || '');
    const kd = (e: KeyboardEvent) => {
      if (stateRef.current.mode !== 'walk' || typing(e) || e.ctrlKey || e.metaKey || e.altKey) return;
      if (e.code.startsWith('Arrow')) e.preventDefault();       // the page must not scroll while walking
      keys[e.code] = true;
    };
    const ku = (e: KeyboardEvent) => { keys[e.code] = false; };
    const letGo = () => { for (const k of Object.keys(keys)) keys[k] = false; };
    window.addEventListener('keydown', kd);
    window.addEventListener('keyup', ku);
    window.addEventListener('blur', letGo);

    // inside the house: drag to look round, click the floor to walk there
    let drag: { x: number; y: number; moved: number } | null = null;
    const pdown = (e: PointerEvent) => {
      if (stateRef.current.mode !== 'walk') return;
      drag = { x: e.clientX, y: e.clientY, moved: 0 };
      renderer.domElement.setPointerCapture?.(e.pointerId);
    };
    const pmove = (e: PointerEvent) => {
      if (!drag) return;
      const dx = e.clientX - drag.x, dy = e.clientY - drag.y, now = stateRef.current;
      drag = { x: e.clientX, y: e.clientY, moved: drag.moved + Math.hypot(dx, dy) };
      const k = 0.0042;
      if (now.player) {
        if (now.player.playing) { now.player.playing = false; now.tell?.(); }     // looking round pauses the tour
        now.player.look(dx * k, dy * k);
      } else {
        cam.rotation.y += dx * k;
        cam.rotation.x = Math.max(-1.2, Math.min(1.2, cam.rotation.x + dy * k));
      }
    };
    const pup = (e: PointerEvent) => {
      const click = drag && drag.moved < 6;
      drag = null;
      if (click && !stateRef.current.player) stateRef.current.walkToScreen?.(e.clientX, e.clientY);
    };
    const pcancel = () => { drag = null; };
    renderer.domElement.addEventListener('pointerdown', pdown);
    renderer.domElement.addEventListener('pointermove', pmove);
    renderer.domElement.addEventListener('pointerup', pup);
    renderer.domElement.addEventListener('pointercancel', pcancel);

    const ray = new THREE.Raycaster();
    const down = new THREE.Raycaster();
    const clock = new THREE.Clock();
    let raf = 0;
    const st = stateRef.current;
    Object.assign(st, { renderer, s3, cam, orbit, house, cloudsGroup, interior, fill, sun, hemi, skyMat, skyTex, keys, W, L, fps: 60, makeEnv, way: null, lite: false });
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

    const levelAt = (feet: number) => {
      let cur = scene.levels[0]?.level ?? 0;
      for (const l of scene.levels) if (l.z0 <= feet + 0.6) cur = Math.max(cur, l.level);
      return cur;
    };
    const grid = (lv: number): FloorGrid => {
      const all: Record<number, FloorGrid> = (st.grids ||= {});
      return (all[lv] ||= (st.plan as TourPlan | undefined)?.grids.find((g) => g.level === lv) || new FloorGrid(scene, lv));
    };
    st.grid = grid;
    st.walkToScreen = (cx: number, cy: number) => {
      const box = renderer.domElement.getBoundingClientRect();
      const at = new THREE.Vector2(((cx - box.left) / box.width) * 2 - 1, -((cy - box.top) / box.height) * 2 + 1);
      const pick = new THREE.Raycaster();
      pick.setFromCamera(at, cam);
      const lv = levelAt(cam.position.y - EYE), z = scene.levels.find((l) => l.level === lv)?.z0 ?? 0;
      const seen = pick.intersectObjects([...house.walkable, ...(house.wallsByLevel[lv] || [])], false)[0];
      if (!seen || Math.abs(seen.point.y - z) > 1.2) return;                       // a wall, or another floor
      const from: P2 = [cam.position.x, -cam.position.z], to: P2 = [seen.point.x, -seen.point.z];
      st.way = grid(lv).walk(from, to)?.slice(1) || null;
    };

    const tick = (dt: number) => {
      if (st.mode === 'walk') {
        const feet = cam.position.y - EYE;
        const cur = levelAt(feet);
        st.curLevel = cur;

        if (st.player) {
          const f = (st.player as TourPlayer).step(dt);
          if (darkRef.current) darkRef.current.style.opacity = String(f.dark);
          if (barRef.current) barRef.current.style.transform = `scaleX(${st.player.progress.toFixed(4)})`;
          if (f.out) {
            const aspect = cam.aspect, k = f.out.k, soft = k * k * (3 - 2 * k);
            const a = homeView(W, L, aspect, f.out.view === 'arrive' ? 'corner' : 'street'), b = homeView(W, L, aspect, f.out.view === 'arrive' ? 'street' : 'aerial');
            // turn round the house, do not cut through it
            const mid = a.target.clone().lerp(b.target, soft), va = a.pos.clone().sub(a.target), vb = b.pos.clone().sub(b.target);
            const sa = new THREE.Spherical().setFromVector3(va), sb = new THREE.Spherical().setFromVector3(vb);
            const s = new THREE.Spherical(sa.radius + (sb.radius - sa.radius) * soft, sa.phi + (sb.phi - sa.phi) * soft, sa.theta + (sb.theta - sa.theta) * soft);
            cam.position.setFromSpherical(s).add(mid);
            cam.lookAt(mid);
          } else if (f.pose) {
            cam.position.set(f.pose.x, f.pose.z, -f.pose.y);
            cam.rotation.set(f.pose.pitch, f.pose.yaw, 0);
          }
          const wantFov = f.out ? OUT_FOV : inFov(cam.aspect);
          if (cam.fov !== wantFov) { cam.fov = wantFov; cam.near = f.out ? 0.5 : 0.2; cam.updateProjectionMatrix(); }
          st.outside = Boolean(f.out);
          const key = `${f.stop}|${st.player.playing}|${st.player.ended}`;
          if (key !== st.tourKey) { st.tourKey = key; st.tell?.(); }
        } else {
          const speed = (keys.ShiftLeft ? 16 : 8) * dt;
          cam.getWorldDirection(_fwd);
          _fwd.y = 0;
          _fwd.normalize();
          _right.crossVectors(_fwd, _up).normalize();
          _move.set(0, 0, 0);
          if (keys.ArrowLeft) cam.rotation.y += 1.7 * dt;
          if (keys.ArrowRight) cam.rotation.y -= 1.7 * dt;
          if (keys.KeyW || keys.ArrowUp) _move.add(_fwd);
          if (keys.KeyS || keys.ArrowDown) _move.sub(_fwd);
          if (keys.KeyD) _move.add(_right);
          if (keys.KeyA) _move.sub(_right);
          if (Math.abs(touchJoyRef.current.y) > 0.12) _move.addScaledVector(_fwd, -touchJoyRef.current.y);
          if (Math.abs(touchJoyRef.current.x) > 0.12) _move.addScaledVector(_right, touchJoyRef.current.x);

          if (_move.lengthSq() > 0) st.way = null;
          else if (st.way?.length) {
            const [wx, wy] = st.way[0] as P2, dx = wx - cam.position.x, dz = -wy - cam.position.z, d = Math.hypot(dx, dz);
            const go = Math.min(d, 7 * dt);
            if (d > 0.01) { cam.position.x += (dx / d) * go; cam.position.z += (dz / d) * go; }
            if (d - go < 0.05) st.way.shift();
          }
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
        const g0 = st.player ? undefined : down.intersectObjects(house.walkable, false)[0];
        if (g0) {
          const target = g0.point.y + EYE;
          cam.position.y = target > cam.position.y ? target : cam.position.y + (target - cam.position.y) * Math.min(1, dt * 10);
        }
        const px = cam.position.x, py = -cam.position.z;
        const inside = (q: Scene3D['rooms'][number]) => q.level === cur && px >= q.x0 && px <= q.x1 && py >= q.y0 && py <= q.y1;
        const r = scene.rooms.find((q) => q.enclosed !== false && inside(q)) || scene.rooms.find(inside);
        const lvName = scene.levels.find((l) => l.level === cur)?.label || '';
        const name = `${r ? roomLabel(r) : (py < 0 ? 'Street' : 'Outside')}${lvName ? ` - ${lvName.charAt(0) + lvName.slice(1).toLowerCase()}` : ''}`;
        if (name !== st.room) { st.room = name; setRoom(name); }
        if (cur !== st.shownLevel) { st.shownLevel = cur; setWalkPos({ level: cur }); }
        dotRef.current?.setAttribute('transform', `translate(${Math.max(0, Math.min(W, px)).toFixed(2)} ${Math.max(0, Math.min(L, L - py)).toFixed(2)}) rotate(${((-cam.rotation.y * 180) / Math.PI).toFixed(1)})`);
        // the light hangs in the middle of the room, it is not a torch in the visitor's hand
        const lampY = (scene.levels.find((l) => l.level === cur)?.z0 ?? 0) + 8.2, k = Math.min(1, dt * 3);
        interior.position.x += ((r ? (r.x0 + r.x1) / 2 : px) - interior.position.x) * k;
        interior.position.z += ((r ? -(r.y0 + r.y1) / 2 : cam.position.z) - interior.position.z) * k;
        interior.position.y = lampY;
        interior.intensity += ((r && !st.outside ? 5 : 0) - interior.intensity) * k;
      } else {
        orbit.update();
        if (cam.position.y < 2.2) cam.position.y = 2.2;
      }

      // Fade thin building edge outlines in at medium/far zoom so volumes read clearly
      if (house.edgeLineMat) {
        const dist = cam.position.distanceTo(orbit.target);
        const fadeStart = Math.max(W, L) * 0.9;
        house.edgeLineMat.opacity =
          st.mode === 'walk' ? 0 : Math.min(0.08, Math.max(0, (dist - fadeStart) / 60) * 0.08);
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
    st.renderNow = () => {
      if (composer && !(st.mode === 'walk' && st.lite)) composer.render();
      else renderer.render(s3, cam);
    };
    const loop = () => {
      raf = requestAnimationFrame(loop);
      if (!activeRef.current || document.hidden) { clock.getDelta(); return; }
      tick(Math.min(0.05, clock.getDelta()));
      st.renderNow();
      frames += 1;
      const nowMs = performance.now();
      if (nowMs - fpsT >= 1000) {
        const nextFps = Math.round((frames * 1000) / (nowMs - fpsT));
        st.fps = nextFps;
        lowStreak = nextFps < 15 ? lowStreak + 1 : 0;
        if (st.mode === 'walk' && lowStreak >= 2) st.lite = true;       // a slow computer walks without the soft shading
        setSlowGraphics(lowStreak >= 5);
        frames = 0;
        fpsT = nowMs;
      }
    };
    loop();
    const onResize = () => {
      const w = el.clientWidth, h = el.clientHeight;
      if (!w || !h) return;
      renderer.setSize(w, h);
      composer?.setSize(w, h);
      cam.aspect = w / h;
      cam.updateProjectionMatrix();
    };
    // the frame also changes size without the window: full screen, the menu closing, a side panel opening
    const watch = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(onResize);
    watch?.observe(el);
    window.addEventListener('resize', onResize);
    setBuilt((n) => n + 1);
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener('resize', onResize);
      window.removeEventListener('keydown', kd);
      window.removeEventListener('keyup', ku);
      window.removeEventListener('blur', letGo);
      watch?.disconnect();
      orbit.dispose();
      st.skyTex?.dispose?.();
      pmrem?.dispose();
      envTex?.dispose();
      ssaoPass?.dispose();
      composer?.dispose();
      renderer.dispose();
      if (renderer.domElement.parentNode === el) el.removeChild(renderer.domElement);
    };
  }, [scene, quality, brief]);

  function goTo(view: ViewName) {
    const st = stateRef.current;
    const el = mountRef.current;
    if (!st.cam || !st.orbit || !el) return;
    const v = homeView(st.W, st.L, el.clientWidth / Math.max(1, el.clientHeight || height), view);
    st.cam.fov = OUT_FOV;
    st.cam.near = 0.5;
    st.cam.updateProjectionMatrix();
    st.cam.position.copy(v.pos);
    st.orbit.target.copy(v.target);
    st.orbit.update();
  }

  const hasCars = Boolean(scene?.furniture.some((f) => (f.type || '').includes('car')));
  useEffect(() => {
    const st = stateRef.current;
    if (carPaint === null || !st.house) return;
    const p = CAR_PAINTS[carPaint];
    for (const cp of st.house.carPaints) if (cp.car === 0) { cp.mat.color.set(p.hex); cp.mat.metalness = p.metal; }
  }, [carPaint, built]);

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
        goTo('corner');
        st.orbit.update();
      } else if (houseOnlyInitRef.current) {
        goTo('corner');
      }
    }
    houseOnlyInitRef.current = true;
  }, [houseOnly, sceneUrl, built]);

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
      const nextDisc = makeHorizonDiscTexture('#848862', preset.horizon);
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
    st.makeEnv?.(timeOfDay);
    st.renderer.shadowMap.needsUpdate = true;
  }, [timeOfDay, built]);

  useEffect(() => {
    const st = stateRef.current;
    if (!st.house) return;
    const upto = mode === 'walk' ? 99 : showUpTo;
    for (const [k, g] of Object.entries(st.house.byLevel)) (g as THREE.Group).visible = Number(k) <= upto;
    for (const [k, g] of Object.entries(st.house.ceilings)) {
      const lv = Number(k);
      (g as THREE.Group).visible = upto >= 99 || lv < upto;
    }
  }, [showUpTo, mode, built]);

  /** Stands in a room, looking across it. */
  function goToRoom(r: Scene3D['rooms'][number]) {
    const st = stateRef.current;
    if (!st.cam || !scene) return;
    setGuidedTour(false);
    const z = scene.levels.find((l) => l.level === r.level)?.z0 ?? 0, stand = st.grid ? standIn(st.grid(r.level), r) : null;
    st.way = null;
    st.cam.position.set(stand ? stand.at[0] : (r.x0 + r.x1) / 2, z + EYE, -(stand ? stand.at[1] : (r.y0 + r.y1) / 2));
    st.cam.rotation.set(-0.08, stand ? stand.yaw : 0, 0);
  }

  const enterLevel = (lv: number) => {
    if (!scene) return;
    setWalkLevel(lv);
    const rs = scene.rooms.filter((q) => q.level === lv && q.enclosed !== false && q.category !== 'stair');
    const pick = rs.find((q) => q.category === 'lounge') || [...rs].sort((a, b) => (b.x1 - b.x0) * (b.y1 - b.y0) - (a.x1 - a.x0) * (a.y1 - a.y0))[0] || scene.rooms.find((q) => q.level === lv);
    if (pick) goToRoom(pick);
  };

  // outside, walking or on the tour: the camera is handed over here
  useEffect(() => {
    const st = stateRef.current;
    if (!st.cam || !scene) return;
    st.mode = mode;
    st.way = null;
    const indoors = mode === 'walk';
    for (const lf of st.house?.extLeaves || []) lf.visible = !indoors;
    // from inside, a window is something to look through; from the street it mirrors the sky
    const gl = st.house?.glassM as THREE.MeshStandardMaterial | undefined;
    if (gl) { gl.userData.out ??= { o: gl.opacity, e: gl.envMapIntensity }; gl.opacity = indoors ? 0.16 : gl.userData.out.o; gl.envMapIntensity = indoors ? 0.35 : gl.userData.out.e; }
    st.orbit.enabled = !indoors;
    st.fill.intensity = indoors ? 0.85 : 0;
    if (!indoors) { st.interior.intensity = 0; st.outside = false; goTo('corner'); return; }
    st.cam.fov = inFov(st.cam.aspect);
    st.cam.near = 0.2;
    st.cam.updateProjectionMatrix();
    if (guidedTour) return;
    const gate = scene.boundary.gate;
    st.cam.position.set(gate ? (gate[0] + gate[1]) / 2 : scene.plot.w / 2, EYE, 10);
    st.cam.rotation.set(0, 0, 0);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mode, built, scene]);

  // the guided tour itself
  useEffect(() => {
    const st = stateRef.current;
    if (!st.cam || !scene) return;
    if (!guidedTour || mode !== 'walk') {
      st.player = null;
      st.outside = false;
      st.tourKey = '';
      setTour(null);
      if (darkRef.current) darkRef.current.style.opacity = '0';
      if (mode === 'walk') { st.cam.fov = inFov(st.cam.aspect); st.cam.near = 0.2; st.cam.updateProjectionMatrix(); }
      return;
    }
    if (!st.plan || st.plan.of !== scene) st.plan = Object.assign(planTour(scene), { of: scene });
    st.grids = null;
    const player = new TourPlayer(st.plan);
    player.speed = tourSpeed;
    st.player = player;
    st.tell = () => setTour({ stop: st.plan.stops[player.stop], index: player.stop, count: st.plan.stops.length, playing: player.playing, ended: player.ended });
    st.tell();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [guidedTour, mode, built, scene]);

  useEffect(() => {
    if (stateRef.current.player) stateRef.current.player.speed = tourSpeed;
  }, [tourSpeed]);

  useEffect(() => {
    const f = () => setFull(document.fullscreenElement === frameRef.current && frameRef.current !== null);
    document.addEventListener('fullscreenchange', f);
    return () => document.removeEventListener('fullscreenchange', f);
  }, []);
  const toggleFull = () => {
    if (document.fullscreenElement) void document.exitFullscreen();
    else if (frameRef.current?.requestFullscreen) frameRef.current.requestFullscreen().catch(() => setFull((v) => !v));
    else setFull((v) => !v);                 // an iPhone has no full screen for a page part: the frame fills the page
  };
  const startTour = () => { setMode('walk'); setGuidedTour(true); };
  const playPause = () => {
    const p = stateRef.current.player as TourPlayer | undefined;
    if (!p) return;
    if (p.ended) p.seek(0);
    else p.playing = !p.playing;
    stateRef.current.tell?.();
  };

  const handleSaveImage = () => {
    const st = stateRef.current;
    if (!st.renderer) return;
    st.renderNow?.();
    st.renderer.domElement.toBlob((blob: Blob | null) => {
      if (!blob) return;
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'archicraft-3d-view.png';
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 10000);
      setNote('Picture saved to your downloads.');
    }, 'image/png');
  };

  const handleDownloadGlb = () => {
    const st = stateRef.current;
    if (!st.house?.root) return;
    setNote('Preparing the 3D model file...');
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
        document.body.appendChild(a);
        a.click();
        a.remove();
        window.setTimeout(() => URL.revokeObjectURL(url), 10000);
        setNote('3D model saved to your downloads.');
      },
      () => setNote('The 3D model could not be saved. Try again with Quality: Medium.'),
      { binary: true }
    );
  };

  if (error) return <div className="text-xs text-red-600 p-4">3D scene could not be loaded ({error}).</div>;
  if (!scene) return <div className="text-xs text-[#68736C] p-4">Loading 3D model...</div>;
  const levels = scene.levels;
  const btn = (on: boolean) => `px-2.5 py-1 rounded-lg text-[11px] font-semibold border cursor-pointer transition-colors ${on ? 'bg-[#C2E76B] text-[#0C1115] border-[#C2E76B]' : 'bg-[#1B2127] text-white border-white/25 hover:bg-[#262E36]'}`;
  const onRoof = levels.find((l) => l.level === walkPos.level)?.roof;
  const miniMapRooms = scene.rooms.filter((r) => r.level === walkPos.level && (onRoof || r.enclosed !== false));
  const visitable = scene.rooms.filter((r) => r.category !== 'stair' && r.category !== 'porch' && (r.enclosed !== false || r.level > 0));
  const floorName = (lv: number) => { const t = levels.find((l) => l.level === lv)?.label || ''; return t.charAt(0) + t.slice(1).toLowerCase(); };
  const round = 'grid h-11 w-11 shrink-0 place-items-center rounded-full text-white hover:bg-white/15 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C2E76B] disabled:opacity-35 disabled:cursor-default';

  return (
    <div className="flex w-full flex-col-reverse gap-2 lg:flex-col">
      <div className="flex flex-wrap items-center gap-2 rounded-xl bg-[#0C1115]/95 border border-white/15 px-3 py-2 shadow-lg">
        <button type="button" className={btn(mode === 'orbit')} onClick={() => { setGuidedTour(false); setMode('orbit'); }}>3D model</button>
        <button type="button" className={btn(mode === 'walk' && guidedTour)} onClick={startTour}>Guided tour</button>
        <button type="button" className={btn(mode === 'walk' && !guidedTour)} onClick={() => { setGuidedTour(false); setMode('walk'); }}>Walk yourself</button>
        <button type="button" className={btn(houseOnly)} onClick={() => setHouseOnly((v) => !v)}>
          House only
        </button>
        <span className="text-[11px] text-[#E2E8F0] ml-1">{mode === 'orbit' ? 'Show floors:' : 'Floor:'}</span>
        {mode === 'orbit' && <button type="button" className={btn(showUpTo >= 99)} onClick={() => setShowUpTo(99)}>All</button>}
        {levels.map((l) => (
          <button type="button" key={l.level} className={btn(mode === 'orbit' ? showUpTo === l.level : walkPos.level === l.level)}
            onClick={() => (mode === 'orbit' ? setShowUpTo(l.level) : enterLevel(l.level))}>
            {l.label.charAt(0) + l.label.slice(1).toLowerCase()}
          </button>
        ))}
        {mode === 'walk' && !guidedTour && (
          <select
            aria-label="Go to a room"
            value=""
            onChange={(e) => { const r = visitable[Number(e.target.value)]; if (e.target.value && r) goToRoom(r); }}
            className="min-h-7 rounded-lg border border-white/25 bg-[#1B2127] px-2 text-[11px] font-semibold text-white cursor-pointer"
          >
            <option value="">Go to a room</option>
            {visitable.map((r, i) => <option key={i} value={i}>{roomLabel(r)}, {floorName(r.level).toLowerCase()}</option>)}
          </select>
        )}

        <div className="ml-auto flex flex-wrap items-center gap-1.5">
          {scene.site_context?.facing && (
            <span className="px-2.5 py-1 rounded-lg text-[11px] font-semibold bg-[#1B2127] text-[#C2E76B] border border-[#C2E76B]/35">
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
          <button type="button" className={btn(false)} onClick={handleSaveImage}>
            Save image
          </button>
          <button type="button" className={btn(false)} onClick={handleDownloadGlb}>
            Download GLB
          </button>
        </div>
      </div>

      <div
        ref={frameRef}
        className={full ? 'fixed inset-0 z-[80] h-full w-full overflow-hidden bg-black' : 'relative w-full overflow-hidden rounded-xl border border-[#E2E7E1]'}
        style={full ? undefined : { height }}
      >
        <div
          ref={mountRef}
          className={`h-full w-full touch-none ${mode === 'walk' ? 'cursor-grab active:cursor-grabbing' : ''}`}
        />

        {mode === 'orbit' && hasCars && (
          <div className="absolute right-2 top-2 flex flex-col items-end gap-1.5 rounded-xl border border-white/20 bg-[#0C1115]/70 p-1.5 backdrop-blur-sm sm:right-3 sm:top-3 sm:p-2" role="group" aria-label="Car colour">
            <span className="hidden text-[11px] font-medium text-white/85 sm:block">Car colour</span>
            <div className="grid grid-cols-2 gap-1.5 sm:grid-cols-5">
              {CAR_PAINTS.map((p, i) => (
                <button
                  key={p.name}
                  type="button"
                  title={p.name}
                  aria-label={p.name}
                  aria-pressed={carPaint === i}
                  onClick={() => setCarPaint(i)}
                  className={`h-6 w-6 rounded-full border cursor-pointer transition-transform hover:scale-110 ${carPaint === i ? 'border-white ring-2 ring-[#C2E76B]' : 'border-white/35'}`}
                  style={{ background: `radial-gradient(circle at 32% 28%, #ffffffaa 0 8%, transparent 34%), ${p.hex}` }}
                />
              ))}
            </div>
          </div>
        )}

        <div ref={darkRef} aria-hidden="true" className="pointer-events-none absolute inset-0 bg-[#0C1115]" style={{ opacity: 0 }} />

        <button
          type="button"
          onClick={toggleFull}
          aria-label={full ? 'Close full screen' : 'Full screen'}
          title={full ? 'Close full screen' : 'Full screen'}
          className={`absolute z-10 grid h-10 w-10 place-items-center rounded-lg border border-white/25 bg-[#0C1115]/80 text-white backdrop-blur-sm hover:border-[#C2E76B] cursor-pointer ${mode === 'walk' ? 'left-3 top-16' : 'bottom-3 right-3'}`}
        >
          {full ? <Minimize2 className="h-4 w-4" /> : <Maximize2 className="h-4 w-4" />}
        </button>

        {/* The guided tour: where we are, and the controls of a film */}
        {guidedTour && tour && (
          <div className="absolute inset-x-2 bottom-2 rounded-2xl border border-white/15 bg-[#0C1115]/85 text-white shadow-xl backdrop-blur-md sm:inset-x-4 sm:bottom-4 md:left-1/2 md:right-auto md:w-[640px] md:-translate-x-1/2" role="group" aria-label="Guided tour">
            <div className="h-1 overflow-hidden rounded-t-2xl bg-white/15"><div ref={barRef} className="h-full origin-left bg-[#C2E76B]" style={{ transform: 'scaleX(0)' }} /></div>
            <div className="flex flex-col px-3 pb-1 pt-1.5 sm:flex-row sm:items-center sm:gap-3 sm:px-4 sm:py-3">
              <div className="flex min-w-0 flex-1 items-baseline justify-between gap-2 sm:block" aria-live="polite">
                <p className="shrink-0 whitespace-nowrap text-[15px] font-semibold sm:text-base">{tour.stop.name}</p>
                <p className="whitespace-nowrap text-xs tabular-nums text-white/75">
                  {tour.stop.size}{!tour.stop.outside && <span className="hidden sm:inline">, {floorName(tour.stop.level).toLowerCase()}</span>}
                  <span className="text-white/55"> &nbsp;{tour.index + 1} of {tour.count}</span>
                </p>
              </div>
              <div className="flex items-center justify-between">
                <button type="button" className={round} aria-label="Previous room" disabled={tour.index === 0} onClick={() => { stateRef.current.player?.seek(tour.index - 1); stateRef.current.tell?.(); }}><SkipBack className="h-5 w-5" /></button>
                <button type="button" className={`${round} !bg-[#C2E76B] !text-[#0C1115]`} aria-label={tour.playing ? 'Pause' : tour.ended ? 'Play again' : 'Play'} onClick={playPause}>{tour.playing ? <Pause className="h-5 w-5" /> : <Play className="h-5 w-5" />}</button>
                <button type="button" className={round} aria-label="Next room" disabled={tour.index >= tour.count - 1} onClick={() => { stateRef.current.player?.seek(tour.index + 1); stateRef.current.tell?.(); }}><SkipForward className="h-5 w-5" /></button>
                <button type="button" className={`${round} text-xs font-bold`} aria-label={`Speed ${tourSpeed} times`} onClick={() => setTourSpeed((v) => (v === 1 ? 1.5 : v === 1.5 ? 2 : 1))}>{tourSpeed}x</button>
                <button type="button" className={round} aria-label="End the tour" onClick={() => { setGuidedTour(false); setMode('orbit'); }}><X className="h-5 w-5" /></button>
              </div>
            </div>
          </div>
        )}
        {mode === 'walk' && !guidedTour && (
          <p className={`pointer-events-none absolute left-1/2 -translate-x-1/2 rounded-full bg-[#0C1115]/80 px-4 py-1.5 text-sm font-medium text-white ${isTouchUI ? 'top-3' : 'bottom-4'}`}>{room}</p>
        )}

        {/* Compass North Arrow (rotates with camera azimuth) */}
        {scene.site_context?.north_angle_deg != null && (
          <div
            className="pointer-events-none absolute top-3 left-3 flex flex-col items-center justify-center w-11 h-11 rounded-full bg-[#0C1115]/85 border border-white/25 backdrop-blur-sm shadow"
            title={`North (${scene.site_context.facing || 'oriented'})`}
          >
            <div ref={compassRef} className="flex flex-col items-center">
              <span className="text-[9px] font-bold leading-none text-[#C2E76B]">N</span>
              <span className="text-[11px] leading-none text-white">▲</span>
            </div>
          </div>
        )}

        {/* Ready-made camera views */}
        {mode === 'orbit' && (
          <div className="absolute bottom-3 left-3 right-16 flex flex-wrap gap-1.5" role="group" aria-label="Camera views">
            {(Object.keys(VIEW_LABEL) as ViewName[]).map((v) => (
              <button
                key={v}
                type="button"
                onClick={() => goTo(v)}
                className="min-h-8 rounded-lg border border-white/20 bg-[#0C1115]/80 px-2.5 text-[11px] font-semibold text-white backdrop-blur-sm transition-colors hover:border-[#C2E76B]/60 hover:text-[#C2E76B] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C2E76B] cursor-pointer"
              >
                {VIEW_LABEL[v]}
              </button>
            ))}
          </div>
        )}

        {/* Walkthrough Mini-map (click a room to jump there) */}
        {mode === 'walk' && !tour?.stop.outside && (
          <div className="absolute top-3 right-3 w-28 sm:w-36 rounded-lg border border-white/25 bg-[#0C1115]/80 p-2 backdrop-blur-sm">
            <p className="text-[10px] font-semibold text-white/80 mb-1">{floorName(walkPos.level)}</p>
            <svg viewBox={`0 0 ${scene.plot.w} ${scene.plot.l}`} className="w-full h-28 bg-black/30 rounded">
              {miniMapRooms.map((r, i) => (
                <rect
                  key={`${r.name}-${i}`}
                  x={r.x0}
                  y={scene.plot.l - r.y1}
                  width={Math.max(1, r.x1 - r.x0)}
                  height={Math.max(1, r.y1 - r.y0)}
                  fill="rgba(194, 231, 107,0.16)"
                  stroke="rgba(255,255,255,0.4)"
                  strokeWidth={0.6}
                  className="cursor-pointer hover:fill-[#C2E76B]/40"
                  onClick={() => goToRoom(r)}
                >
                  <title>{`${roomLabel(r)}, ${roomSize(r)}`}</title>
                </rect>
              ))}
              <g ref={dotRef}>
                <path d="M0 0 L-4 -8 A9 9 0 0 1 4 -8 Z" fill="#C2E76B" opacity="0.45" />
                <circle r={1.6} fill="#C2E76B" stroke="#0C1115" strokeWidth={0.4} />
              </g>
            </svg>
          </div>
        )}

        {mode === 'walk' && !guidedTour && isTouchUI && (
          <div className="pointer-events-none absolute inset-0 flex items-end p-4">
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
              <div className="h-9 w-9 rounded-full bg-[#C2E76B] text-[#0C1115] text-[10px] font-bold flex items-center justify-center shadow">
                MOVE
              </div>
            </div>

          </div>
        )}
      </div>
      <p className="text-xs text-[var(--muted)]">
        {mode === 'orbit'
          ? 'Drag to turn the house, scroll or pinch to come closer. Choose a floor to look inside, or start the guided tour.'
          : guidedTour
          ? 'The tour walks through every room. Drag to look around: it waits for you, press Play to go on.'
          : isTouchUI
          ? 'Tap the floor to walk there, drag to look around, or use the stick. Tap a room on the small plan to go straight to it.'
          : 'Click the floor to walk there and drag to look around, or use W A S D (Shift = faster) and the arrow keys. The stairs lead to the next floor.'}
      </p>
      {note && <p role="status" className="text-xs text-[var(--text-2)]">{note}</p>}
      {slowGraphics && (
        <p className="text-[11px] text-amber-400">
          Slow graphics: turn on hardware acceleration in Chrome settings, or use Quality: Low / House only.
        </p>
      )}
    </div>
  );
}
