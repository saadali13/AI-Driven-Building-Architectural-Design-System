import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';

/**
 * Furniture of the 3D house. Every piece stands exactly on its rectangle from the floor plan; its back is at +y
 * (the wall), its front at y = 0. Feet. Shapes are built from a few soft boxes, tubes and turned profiles, so a whole
 * house stays light enough for a phone.
 */

export interface FurnitureItem { type: string; x: number; y: number; w: number; l: number; z: number; rot: number }
type Mat = (hex: string, o?: THREE.MeshStandardMaterialParameters, tex?: never, rep?: number) => THREE.Material;

const FABRICS = ['#8E9A94', '#B7A992', '#7C8794', '#A98F7C', '#6F7F76'];
const DUVETS = ['#E9E5DC', '#D9DDDB', '#E6DCCB', '#CFD6DA'];
const THROWS = ['#4F6B62', '#A5653F', '#46586B', '#8A6A4C'];

const geoCache = new Map<string, THREE.BufferGeometry>();
function soft(w: number, h: number, d: number, r: number): THREE.BufferGeometry {
  const rr = Math.min(r, w / 2.05, h / 2.05, d / 2.05);
  const k = `${w.toFixed(2)}|${h.toFixed(2)}|${d.toFixed(2)}|${rr.toFixed(3)}`;
  let g = geoCache.get(k);
  if (!g) { g = new RoundedBoxGeometry(w, h, d, 3, rr); geoCache.set(k, g); }
  return g;
}

export function buildFurniture(f: FurnitureItem, mat: Mat, woodHex: string): THREE.Group | null {
  const t = (f.type || '').toLowerCase();
  if (t.startsWith('car') || t === 'motorbike' || t.includes('tree')) return null;
  const g = new THREE.Group();
  const swap = f.rot === 90 || f.rot === 270;
  const W = swap ? f.l : f.w, D = swap ? f.w : f.l;
  const pick = <T,>(a: T[], k = 0) => a[Math.abs(Math.round(f.x * 3 + f.y * 5) + k) % a.length];
  const tx = mat as unknown as (hex: string, o?: THREE.MeshStandardMaterialParameters, tex?: string, rep?: number) => THREE.Material;
  const wood = tx(woodHex, { roughness: 0.55 }, 'wood', 1);
  const oak = tx('#C6A27A', { roughness: 0.55 }, 'wood', 1);
  const walnut = tx('#5E4230', { roughness: 0.5 }, 'wood', 1);
  const white = tx('#F4F3EF', { roughness: 0.42 });
  const ceramic = tx('#FBFBF8', { roughness: 0.12, metalness: 0.02 });
  const black = tx('#1C1F22', { roughness: 0.4 });
  const steel = tx('#C3C8CC', { metalness: 0.85, roughness: 0.28 });
  const chrome = tx('#E3E7EA', { metalness: 1, roughness: 0.12 });
  const brass = tx('#B08D57', { metalness: 0.9, roughness: 0.3 });
  const stone = tx('#3B3E42', { roughness: 0.22, metalness: 0.05 });
  const marble = tx('#EFEBE4', { roughness: 0.18 });
  const fabric = tx(pick(FABRICS), { roughness: 0.95 });
  const fabric2 = tx(pick(FABRICS, 2), { roughness: 0.95 });
  const throwM = tx(pick(THROWS), { roughness: 0.95 });
  const duvet = tx(pick(DUVETS), { roughness: 0.95 });
  const linen = tx('#F7F5F0', { roughness: 0.95 });
  const glow = tx('#FFF0D2', { emissive: new THREE.Color('#FFDFA6'), emissiveIntensity: 0.7, roughness: 0.6 });
  const mirror = tx('#DCE6EC', { metalness: 0.95, roughness: 0.04 });
  const leaf = tx('#4C7044', { roughness: 0.9 });
  const glass = new THREE.MeshStandardMaterial({ color: '#CFE2E8', transparent: true, opacity: 0.28, roughness: 0.05, metalness: 0.3, envMapIntensity: 1.5 });

  const put = (geo: THREE.BufferGeometry, x: number, y: number, z: number, m: THREE.Material) => {
    const o = new THREE.Mesh(geo, m);
    o.position.set(x - W / 2, z, -(y - D / 2));
    o.castShadow = true;
    o.receiveShadow = true;
    g.add(o);
    return o;
  };
  /** box from corner to corner; r > 0 rounds its edges */
  const box = (x0: number, y0: number, x1: number, y1: number, z0: number, z1: number, m: THREE.Material, r = 0) => {
    const w = Math.max(0.01, x1 - x0), d = Math.max(0.01, y1 - y0), h = Math.max(0.01, z1 - z0);
    return put(r > 0 ? soft(w, h, d, r) : new THREE.BoxGeometry(w, h, d), (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2, m);
  };
  const tube = (x: number, y: number, z0: number, z1: number, r0: number, r1: number, m: THREE.Material, seg = 14) =>
    put(new THREE.CylinderGeometry(r1, r0, z1 - z0, seg), x, y, (z0 + z1) / 2, m);
  const legs = (x0: number, y0: number, x1: number, y1: number, h: number, m: THREE.Material, r = 0.07) => {
    for (const [x, y] of [[x0, y0], [x1, y0], [x0, y1], [x1, y1]]) tube(x, y, 0, h, r * 0.7, r, m, 8);
  };
  const handle = (x: number, y: number, z: number, len: number, vertical = true) =>
    vertical ? box(x - 0.03, y - 0.09, x + 0.03, y, z - len / 2, z + len / 2, brass) : box(x - len / 2, y - 0.09, x + len / 2, y, z - 0.03, z + 0.03, brass);
  const lamp = (x: number, y: number, z: number, s = 1) => {
    tube(x, y, z, z + 0.08 * s, 0.24 * s, 0.24 * s, brass);
    tube(x, y, z + 0.06, z + 0.85 * s, 0.06 * s, 0.05 * s, brass, 8);
    tube(x, y, z + 0.75 * s, z + 1.4 * s, 0.42 * s, 0.28 * s, glow, 20);
  };
  const vase = (x: number, y: number, z: number, s = 1) => {
    put(new THREE.LatheGeometry([[0, 0], [0.16, 0], [0.24, 0.2], [0.18, 0.42], [0.1, 0.5], [0.13, 0.56]].map(([r, h]) => new THREE.Vector2(r * s, h * s)), 18), x, y, z, tx('#D8CDBB', { roughness: 0.35 }));
    for (let k = 0; k < 6; k++) {
      const a = (k * Math.PI * 2) / 6;
      const lf = put(new THREE.SphereGeometry(0.16 * s, 8, 6), x + Math.cos(a) * 0.16 * s, y + Math.sin(a) * 0.16 * s, z + (0.8 + (k % 3) * 0.14) * s, leaf);
      lf.scale.set(0.55, 1.5, 0.35);
      lf.rotation.y = a;
    }
  };
  const chair = (x: number, y: number, face: number) => {
    // a small upholstered dining chair; face = the direction it looks, degrees from +x
    const c = new THREE.Group();
    const add = (geo: THREE.BufferGeometry, px: number, py: number, pz: number, m: THREE.Material) => {
      const o = new THREE.Mesh(geo, m); o.position.set(px, pz, -py); o.castShadow = true; c.add(o); return o;
    };
    add(soft(1.45, 0.3, 1.4, 0.12), 0, 0, 1.52, fabric2);
    const back = add(soft(0.24, 1.55, 1.4, 0.12), -0.66, 0, 2.35, fabric2);
    back.rotation.z = 0.12;
    for (const [a, b] of [[-0.56, -0.54], [0.56, -0.54], [-0.56, 0.54], [0.56, 0.54]]) add(new THREE.CylinderGeometry(0.065, 0.04, 1.4, 8), a, b, 0.7, walnut);
    c.rotation.y = (face * Math.PI) / 180;
    c.position.set(x - W / 2, 0, -(y - D / 2));
    g.add(c);
  };

  if (t.startsWith('bed')) {
    const hb = 0.42;
    box(0.06, 0.06, W - 0.06, D - hb, 0.38, 1.0, wood, 0.08);
    legs(0.3, 0.3, W - 0.3, D - 0.7, 0.4, walnut, 0.1);
    box(0.14, 0.12, W - 0.14, D - hb, 1.0, 1.72, linen, 0.22);                       // mattress
    box(0.02, 0.0, W - 0.02, D * 0.66, 1.28, 1.92, duvet, 0.24);                     // duvet, hanging over the sides
    box(0.02, D * 0.6, W - 0.02, D * 0.7, 1.4, 2.02, linen, 0.14);                   // folded edge
    box(0.0, D * 0.1, W, D * 0.3, 1.3, 1.97, throwM, 0.12);                          // throw across the foot
    const n = Math.max(3, Math.round(W / 1.1));                                      // upholstered headboard
    for (let k = 0; k < n; k++) box((k * W) / n + 0.02, D - hb, ((k + 1) * W) / n - 0.02, D, 0.3, 4.1, fabric, 0.14);
    const np = W > 4.2 ? 2 : 1, pw = Math.min(2.3, (W - 0.5) / np);
    for (let k = 0; k < np; k++) {
      const cx = np === 1 ? W / 2 : W / 2 + (k ? 1 : -1) * (pw / 2 + 0.08);
      const p1 = box(cx - pw / 2, D - hb - 1.05, cx + pw / 2, D - hb - 0.1, 1.72, 2.3, linen, 0.26); p1.rotation.x = -0.45;
      const p2 = box(cx - pw / 2 + 0.15, D - hb - 1.6, cx + pw / 2 - 0.15, D - hb - 0.7, 1.74, 2.24, duvet, 0.24); p2.rotation.x = -0.35;
    }
    if (np === 2) { const c = box(W / 2 - 0.62, D - hb - 1.9, W / 2 + 0.62, D - hb - 1.35, 1.78, 2.5, throwM, 0.2); c.rotation.x = -0.4; }
  } else if (t.startsWith('sofa') || t === 'armchair') {
    const arm = Math.min(0.62, W * 0.2), nc = Math.max(1, Math.round((W - 2 * arm) / 2.2)), cw = (W - 2 * arm) / nc;
    legs(0.28, 0.3, W - 0.28, D - 0.28, 0.42, walnut, 0.08);
    box(0.05, 0.12, W - 0.05, D - 0.05, 0.4, 1.02, fabric, 0.14);
    box(0.04, D - 0.78, W - 0.04, D, 0.62, 2.7, fabric, 0.24);
    box(0, 0.06, arm, D - 0.1, 0.55, 2.0, fabric, 0.24);
    box(W - arm, 0.06, W, D - 0.1, 0.55, 2.0, fabric, 0.24);
    for (let k = 0; k < nc; k++) {
      const a = arm + k * cw + 0.02, b = arm + (k + 1) * cw - 0.02;
      box(a, 0.02, b, D - 0.72, 1.0, 1.58, fabric, 0.17);
      const bk = box(a + 0.03, D - 1.25, b - 0.03, D - 0.68, 1.5, 2.85, fabric, 0.22); bk.rotation.x = -0.14;
    }
    const pillow = (cx: number, m: THREE.Material, r: number) => { const p = box(cx - 0.6, D - 1.62, cx + 0.6, D - 1.24, 1.56, 2.66, m, 0.18); p.rotation.set(-0.24, 0, r); };
    if (t !== 'armchair') { pillow(arm + 0.62, throwM, 0.12); pillow(W - arm - 0.62, fabric2, -0.1); } else pillow(W / 2, throwM, 0.05);
  } else if (t.includes('wardrobe') || t.includes('cupboard') || t.includes('almirah')) {
    const h = 7.6, n = Math.max(1, Math.round(W / 1.7));
    box(0.04, 0.12, W - 0.04, D, 0.0, 0.3, black);
    box(0, 0.06, W, D, 0.3, h, oak);
    for (let k = 0; k < n; k++) {
      const a = (k * W) / n + 0.02, b = ((k + 1) * W) / n - 0.02, mir = n >= 3 && k === Math.floor(n / 2);
      box(a, 0, b, 0.08, 0.36, h - 0.06, mir ? mirror : k % 2 ? oak : white);
      handle(k % 2 ? a + 0.16 : b - 0.16, 0, 3.6, 1.3);
    }
  } else if (t.includes('nightstand') || t.includes('side_table')) {
    legs(0.18, 0.18, W - 0.18, D - 0.18, 0.5, walnut, 0.06);
    box(0.04, 0.06, W - 0.04, D, 0.5, 1.85, oak, 0.05);
    for (const [a, b] of [[0.58, 1.14], [1.2, 1.76]]) { box(0.1, 0.0, W - 0.1, 0.08, a, b, white, 0.02); handle(W / 2, 0, (a + b) / 2, 0.42, false); }
    box(0, 0.02, W, D, 1.85, 1.95, marble, 0.03);
    lamp(W / 2, D * 0.6, 1.95, Math.min(1, W / 1.6));
  } else if (t.includes('coffee')) {
    // a rug under the table, wider than the table and flat on the floor
    const rug = box(-1.5, -1.3, W + 1.5, D + 1.3, 0.005, 0.045, tx(pick(['#CBBFAE', '#B9BDB6', '#A8927B']), { roughness: 1 }));
    rug.castShadow = false;
    box(-1.25, -1.05, W + 1.25, D + 1.05, 0.045, 0.055, tx('#E4DCCF', { roughness: 1 })).castShadow = false;
    box(0, 0, W, D, 1.22, 1.38, marble, 0.07);
    box(0.2, 0.2, W - 0.2, D - 0.2, 0.42, 0.5, oak, 0.03);
    for (const [x, y] of [[0.14, 0.14], [W - 0.14, 0.14], [0.14, D - 0.14], [W - 0.14, D - 0.14]]) tube(x, y, 0, 1.22, 0.05, 0.05, brass, 8);
    vase(W * 0.68, D * 0.5, 1.38, 0.9);
    box(W * 0.18, D * 0.28, W * 0.44, D * 0.72, 1.38, 1.46, throwM); box(W * 0.2, D * 0.32, W * 0.42, D * 0.68, 1.46, 1.53, white);
  } else if (t.includes('dining')) {
    const long = Math.max(W, D), alongX = W >= D, short = Math.min(W, D);
    const tw = Math.max(1.6, short - 2.5), tl = Math.max(2.4, long - 2.2), cx = W / 2, cy = D / 2;
    const hx = alongX ? tl / 2 : tw / 2, hy = alongX ? tw / 2 : tl / 2;
    box(cx - hx, cy - hy, cx + hx, cy + hy, 2.36, 2.52, walnut, 0.07);
    for (const s of [-1, 1]) {
      const px = cx + (alongX ? s * (tl / 2 - 0.8) : 0), py = cy + (alongX ? 0 : s * (tl / 2 - 0.8));
      box(px - (alongX ? 0.12 : 0.6), py - (alongX ? 0.6 : 0.12), px + (alongX ? 0.12 : 0.6), py + (alongX ? 0.6 : 0.12), 0.1, 2.36, walnut, 0.04);
    }
    const seats = Number((t.match(/(\d+)/) || [])[1]) || 6, per = Math.max(1, Math.floor((seats - (seats >= 6 ? 2 : 0)) / 2));
    for (let k = 0; k < per; k++) {
      const u = -tl / 2 + ((k + 0.5) * tl) / per;
      if (alongX) { chair(cx + u, cy - hy - 0.35, 90); chair(cx + u, cy + hy + 0.35, 270); } else { chair(cx - hx - 0.35, cy + u, 0); chair(cx + hx + 0.35, cy + u, 180); }
    }
    if (seats >= 6) { if (alongX) { chair(cx - hx - 0.35, cy, 0); chair(cx + hx + 0.35, cy, 180); } else { chair(cx, cy - hy - 0.35, 90); chair(cx, cy + hy + 0.35, 270); } }
    vase(cx, cy, 2.52, 1.1);
  } else if (t.includes('desk')) {
    box(0, 0, W, D, 2.38, 2.5, oak, 0.03);
    for (const x of [0.1, W - 0.1]) { box(x - 0.05, 0.12, x + 0.05, 0.24, 0, 2.38, black); box(x - 0.05, D - 0.24, x + 0.05, D - 0.12, 0, 2.38, black); }
    box(W - 1.35, 0.25, W - 0.18, D - 0.1, 1.2, 2.36, white, 0.03); handle(W - 0.76, 0.25, 1.95, 0.4, false);
    box(W * 0.24, D - 0.42, W * 0.66, D - 0.36, 2.86, 3.98, black, 0.02); tube(W * 0.45, D - 0.38, 2.5, 2.9, 0.05, 0.05, steel, 8); box(W * 0.35, D - 0.6, W * 0.55, D - 0.22, 2.5, 2.54, steel);
    box(W * 0.28, 0.3, W * 0.6, 0.72, 2.5, 2.55, black, 0.01); lamp(W * 0.86, D - 0.45, 2.5, 0.8);
    chair(W * 0.42, -0.35, 90);
  } else if (t.includes('tv')) {
    box(0, 0.05, W, D, 0.45, 1.65, walnut, 0.04);
    const n = Math.max(2, Math.round(W / 1.8));
    for (let k = 0; k < n; k++) box((k * W) / n + 0.05, 0.0, ((k + 1) * W) / n - 0.05, 0.06, 0.52, 1.58, k % 2 ? white : oak);
    box(W * 0.02, D - 0.1, W * 0.98, D, 1.9, 6.4, tx('#6D5441', { roughness: 0.6 }, 'wood', 1));           // wall panel
    for (let x = W * 0.06; x < W * 0.96; x += 0.36) box(x, D - 0.16, x + 0.12, D - 0.1, 1.9, 6.4, walnut);
    const sw = Math.min(4.6, W * 0.86);
    box(W / 2 - sw / 2, D - 0.34, W / 2 + sw / 2, D - 0.2, 2.7, 2.7 + sw * 0.56, tx('#07090B', { roughness: 0.12, metalness: 0.3 }), 0.03);
    vase(W * 0.1, D * 0.5, 1.65, 0.8); box(W * 0.82, D * 0.3, W * 0.94, D * 0.7, 1.65, 2.25, black, 0.04);
  } else if (t.includes('refrigerator') || t.includes('fridge')) {
    box(0.05, 0.12, W - 0.05, D, 0.1, 6.0, steel, 0.06);
    box(0.05, 0.0, W - 0.05, 0.12, 0.14, 2.0, steel, 0.05); box(0.05, 0.0, W / 2 - 0.02, 0.12, 2.06, 5.96, steel, 0.05); box(W / 2 + 0.02, 0.0, W - 0.05, 0.12, 2.06, 5.96, steel, 0.05);
    for (const x of [W / 2 - 0.16, W / 2 + 0.16]) box(x - 0.03, -0.1, x + 0.03, 0, 2.6, 5.2, chrome);
    box(W * 0.3, -0.09, W * 0.7, -0.03, 1.72, 1.78, chrome);
  } else if (t.includes('hob')) {
    box(0.02, 0.06, W - 0.02, D, 2.98, 3.03, black, 0.02);
    for (const [u, v] of [[0.28, 0.3], [0.28, 0.72], [0.72, 0.3], [0.72, 0.72]]) { tube(W * u, D * v, 3.03, 3.08, 0.3, 0.3, black, 20); tube(W * u, D * v, 3.08, 3.12, 0.12, 0.12, steel, 14); for (const a of [0, 1]) box(W * u - (a ? 0.34 : 0.02), D * v - (a ? 0.02 : 0.34), W * u + (a ? 0.34 : 0.02), D * v + (a ? 0.02 : 0.34), 3.12, 3.16, black); }
    // chimney hood on the wall over it
    box(0.05, D - 1.45, W - 0.05, D, 5.4, 5.62, steel, 0.02); box(W / 2 - 0.45, D - 0.85, W / 2 + 0.45, D, 5.62, 7.9, steel, 0.02);
  } else if (t.includes('sink') && !t.includes('basin')) {
    box(W * 0.06, D * 0.2, W * 0.94, D * 0.82, 2.97, 3.03, steel, 0.02);
    for (const [a, b] of [[0.1, 0.48], [0.52, 0.9]]) box(W * a, D * 0.27, W * b, D * 0.75, 3.031, 3.036, tx('#6F757A', { metalness: 0.7, roughness: 0.35 }));
    tube(W / 2, D * 0.88, 3.0, 4.0, 0.05, 0.05, chrome, 10); box(W / 2 - 0.04, D * 0.5, W / 2 + 0.04, D * 0.9, 3.94, 4.02, chrome); tube(W / 2, D * 0.51, 3.74, 3.96, 0.05, 0.05, chrome, 10);
  } else if (t.includes('counter') || t.includes('kitchen')) {
    box(0, 0.28, W, D, 0, 0.33, black);
    box(0, 0.1, W, D, 0.33, 2.86, white);
    const n = Math.max(1, Math.round(W / 1.7));
    const front = tx(pick(['#50625B', '#E9E4DA', '#6B5442', '#46515B']), { roughness: 0.45 });
    for (let k = 0; k < n; k++) {
      const a = (k * W) / n + 0.03, b = ((k + 1) * W) / n - 0.03;
      if (k % 3 === 1) for (const [z0, z1] of [[0.38, 1.18], [1.22, 2.02], [2.06, 2.8]]) { box(a, 0.0, b, 0.1, z0, z1, front); handle((a + b) / 2, 0, z1 - 0.16, 0.6, false); }
      else { box(a, 0.0, b, 0.1, 0.38, 2.8, front); handle(k % 2 ? a + 0.14 : b - 0.14, 0, 2.3, 0.6); }
    }
    box(0, -0.06, W, D, 2.86, 3.0, stone, 0.03);
    box(0, D - 0.04, W, D, 3.0, 4.75, marble);
    if (W > 3.2 && D > 1.5) {
      box(0, D - 1.1, W, D, 4.95, 7.3, white);
      for (let k = 0; k < n; k++) { const a = (k * W) / n + 0.03, b = ((k + 1) * W) / n - 0.03; box(a, D - 1.19, b, D - 1.1, 4.98, 7.27, k % 4 === 3 ? glass : front); handle(k % 2 ? a + 0.14 : b - 0.14, D - 1.19, 5.35, 0.45); }
      box(0.1, D - 0.95, W - 0.1, D - 0.85, 4.9, 4.94, glow).castShadow = false;
    }
  } else if (t.includes('water_closet') || t.includes('wc') || t.includes('toilet')) {
    const bowl = put(new THREE.LatheGeometry([[0, 0], [0.42, 0], [0.4, 0.3], [0.52, 0.85], [0.66, 1.2], [0.66, 1.32], [0.52, 1.34], [0.42, 1.0], [0, 0.8]].map(([r, h]) => new THREE.Vector2(r, h)), 26), W / 2, D * 0.42, 0, ceramic);
    bowl.scale.set(Math.min(1, W / 1.45), 1, Math.min(1.35, (D * 0.8) / 1.35));
    const lid = tube(W / 2, D * 0.42, 1.34, 1.42, 0.67, 0.67, white, 26); lid.scale.set(Math.min(1, W / 1.45), 1, Math.min(1.35, (D * 0.8) / 1.35));
    box(W * 0.08, D - 0.55, W * 0.92, D, 1.25, 2.75, ceramic, 0.1); box(W * 0.05, D - 0.58, W * 0.95, D, 2.75, 2.86, ceramic, 0.04); tube(W / 2, D - 0.3, 2.86, 2.9, 0.12, 0.12, chrome, 16);
  } else if (t.includes('basin') || t.includes('vanity')) {
    box(0.03, 0.1, W - 0.03, D, 1.0, 2.55, oak, 0.03);
    box(0.08, 0.03, W / 2 - 0.02, 0.1, 1.05, 2.5, white); box(W / 2 + 0.02, 0.03, W - 0.08, 0.1, 1.05, 2.5, white);
    box(0, 0, W, D, 2.55, 2.68, marble, 0.03);
    const b = put(new THREE.LatheGeometry([[0, 0.03], [0.28, 0.04], [0.52, 0.18], [0.6, 0.38], [0.56, 0.4], [0.48, 0.22], [0, 0.1]].map(([r, h]) => new THREE.Vector2(r, h)), 26), W / 2, D * 0.46, 2.68, ceramic);
    b.scale.set(Math.min(1.2, W / 1.7), 1, Math.min(1, D / 1.4));
    tube(W / 2, D - 0.22, 2.68, 3.5, 0.045, 0.045, chrome, 10); box(W / 2 - 0.035, D * 0.5, W / 2 + 0.035, D - 0.2, 3.44, 3.5, chrome);
    box(W * 0.06, D - 0.06, W * 0.94, D, 3.7, 6.5, mirror); box(W * 0.03, D - 0.05, W * 0.97, D + 0.0, 3.66, 6.54, black); box(W * 0.1, D - 0.12, W * 0.9, D - 0.04, 6.62, 6.74, glow);
  } else if (t.includes('shower')) {
    box(0, 0, W, D, 0, 0.12, ceramic, 0.04);
    const gl = box(0, 0, W * 0.62, 0.05, 0.12, 6.5, glass); gl.castShadow = false;
    box(0, -0.02, W * 0.62, 0.07, 6.5, 6.58, black); box(W * 0.62 - 0.05, -0.02, W * 0.62, 0.07, 0.12, 6.5, black);
    tube(W * 0.5, D - 0.12, 3.2, 6.9, 0.04, 0.04, chrome, 8); box(W * 0.5 - 0.03, D - 1.1, W * 0.5 + 0.03, D - 0.1, 6.86, 6.92, chrome); tube(W * 0.5, D - 1.1, 6.74, 6.84, 0.42, 0.42, chrome, 24);
    box(W * 0.5 - 0.3, D - 0.18, W * 0.5 + 0.3, D - 0.06, 3.5, 3.66, chrome, 0.03); tube(W * 0.5, D * 0.45, 0.12, 0.14, 0.16, 0.16, steel, 16);
  } else if (t.includes('prayer')) {
    box(0, 0, W, D, 0.01, 0.05, tx('#6B2F33', { roughness: 1 })); box(0.18, 0.18, W - 0.18, D - 0.18, 0.05, 0.06, tx('#C9A56B', { roughness: 1 })); box(0.3, 0.3, W - 0.3, D - 0.3, 0.06, 0.07, tx('#7A373A', { roughness: 1 }));
  } else if (t.includes('treadmill')) {
    const alongX = W > D, L2 = Math.max(W, D), S2 = Math.min(W, D);
    const bx = (a: number, b: number, c: number, d: number, z0: number, z1: number, m: THREE.Material) => alongX ? box(a, b, c, d, z0, z1, m, 0.04) : box(b, a, d, c, z0, z1, m, 0.04);
    bx(0, 0.15, L2 - 0.3, S2 - 0.15, 0.2, 0.5, black); bx(0.2, 0.45, L2 - 1.1, S2 - 0.45, 0.5, 0.53, tx('#3A3D40', { roughness: 0.9 }));
    for (const s of [0.2, S2 - 0.35]) bx(L2 - 0.9, s, L2 - 0.7, s + 0.15, 0.3, 4.2, steel);
    bx(L2 - 1.0, 0.2, L2 - 0.6, S2 - 0.2, 4.0, 4.6, black);
  } else if (t.includes('bench')) {
    const alongX = W > D; const m = tx('#26292C', { roughness: 0.7 });
    if (alongX) box(0.2, D / 2 - 0.45, W - 0.2, D / 2 + 0.45, 1.25, 1.55, m, 0.1); else box(W / 2 - 0.45, 0.2, W / 2 + 0.45, D - 0.2, 1.25, 1.55, m, 0.1);
    legs(0.4, 0.4, W - 0.4, D - 0.4, 1.25, steel, 0.09);
  } else if (t.includes('dumbbell')) {
    for (const z of [0.9, 2.0]) { box(0, 0.1, W, D, z, z + 0.1, steel); for (let x = 0.4; x < W - 0.2; x += 0.75) for (const s of [0.3, D - 0.3]) tube(x, s, z + 0.1, z + 0.42, 0.18, 0.18, black, 12); }
    box(0, 0.1, 0.12, D, 0, 2.6, black); box(W - 0.12, 0.1, W, D, 0, 2.6, black);
  } else if (t.includes('shelving') || t.includes('shelf') || t.includes('book')) {
    const h = t.includes('low') ? 2.6 : 6.6, n = Math.max(2, Math.round(h / 1.35));
    for (const x of [0, W - 0.1]) box(x, 0, x + 0.1, D, 0, h, oak);
    box(0, D - 0.05, W, D, 0, h, oak);
    for (let k = 0; k <= n; k++) box(0, 0, W, D, (k * (h - 0.08)) / n, (k * (h - 0.08)) / n + 0.08, oak);
    for (let k = 0; k < n; k++) for (let x = 0.2, i = k; x < W - 0.7; x += 0.62, i++) box(x, 0.2, x + (i % 3 === 0 ? 0.5 : 0.34), D - 0.2, (k * (h - 0.08)) / n + 0.08, (k * (h - 0.08)) / n + 0.55 + ((i * 7) % 4) * 0.12, i % 3 === 0 ? tx('#B69A74', { roughness: 0.9 }) : i % 3 === 1 ? throwM : white);
  } else if (t.includes('wash') || t.includes('dryer')) {
    box(0.04, 0.08, W - 0.04, D, 0, 2.9, white, 0.06); const dr = tube(W / 2, 0.06, 0, 0.14, 0.62, 0.62, black, 28); dr.rotation.x = Math.PI / 2; dr.position.y = 1.45; box(0.12, 0.02, W - 0.12, 0.1, 2.45, 2.78, steel);
  } else if (t.includes('chair')) {
    chair(W / 2, D / 2, 270);
  } else if (t.includes('table')) {
    box(0, 0, W, D, 2.36, 2.5, oak, 0.05); legs(0.2, 0.2, W - 0.2, D - 0.2, 2.36, walnut, 0.08);
  } else {
    box(0, 0, W, D, 0, 1.5, oak, 0.05);
  }
  g.rotation.y = (f.rot * Math.PI) / 180;
  g.position.set(f.x + f.w / 2, f.z, -(f.y + f.l / 2));
  return g;
}
