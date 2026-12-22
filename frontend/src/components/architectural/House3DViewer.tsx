import { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { PointerLockControls } from 'three/examples/jsm/controls/PointerLockControls.js';

/**
 * 3D model and walkthrough of the checked design.
 * Built from the backend scene (generation/scene3d.py): the same walls, doors, windows and furniture as the
 * 2D plans, coloured with the front elevation's style.  Plan (x, y, z) in feet -> three.js (x, z, -y).
 *   Orbit:  drag to turn, right-drag to pan, wheel to zoom; "Show floors" cuts the house to look inside.
 *   Walk:   click the view, then W A S D to walk, mouse to look, Esc to stop. You walk on the floors and the
 *           stair steps (up and down the stairs to the next floor); floor buttons jump to a floor.
 * Walls: the style colour outside, a light interior colour on every face that looks into a room.
 * Openings: arched / cusped heads in 3D when the style uses them (same rule as the front elevation).
 */

type Pt = [number, number];
interface Scene3D {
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
  site: { kind: string; x0: number; y0: number; x1: number; y1: number; name: string }[];
  rooms: { level: number; name: string; x0: number; y0: number; x1: number; y1: number; enclosed?: boolean; category?: string }[];
  plinth?: Pt[][];
  boundary: { h_front: number; h: number; t: number; gate: [number, number] | null };
  // the chosen street front (generation/front_compose.py): the same gates, pillars, planting and facade elements
  // as the front elevation, as boxes in plan feet
  front?: {
    style?: string; variation?: string;
    boxes: { kind: string; x0: number; y0: number; x1: number; y1: number; z0: number; z1: number; color: string }[];
    trees: { x: number; y: number; r: number; trunk_h: number }[];
  };
  wells?: { level: number; x0: number; y0: number; x1: number; y1: number }[];
}

const FINISH: Record<string, string> = {
  wood: '#B98A5E', marble: '#ECE7DE', tile: '#D9D4CA', bath_tile: '#C9D6DF', stone: '#BDB6AA',
  paving: '#B8B3AA', terrace_tile: '#C98F6B',
};
const EYE = 5.25;
const MAX_STEP = 1.6;            // highest rise you can step up while walking (plinth entrance, stair steps)
const INTERIOR_WALL = '#F4F1EA';   // light interior emulsion

// paint each triangle of a mesh: faces looking into an enclosed room get the interior colour
function paintWalls(mesh: THREE.Mesh, outside: string, inside: string, isInside: (px: number, py: number) => boolean) {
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
  mesh.material = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.85, metalness: 0.02 });
}

// arch head of an opening, from the right jamb over the top to the left jamb (u along the wall, v up)
function archCurve(shape: string, s: number, e: number, spring: number): [number, number][] {
  const w = e - s, cx = (s + e) / 2, r = w / 2;
  const pts: [number, number][] = [];
  if (shape === 'cusped') {
    const rs = w * 0.22, rc = w * 0.30;
    const left: [number, number][] = [];
    for (let t = 0; t <= 180; t += 15) { const an = ((180 - t) * Math.PI) / 180; left.push([s + rs + rs * Math.cos(an), spring + rs * Math.sin(an)]); }
    for (let t = 0; t <= 90; t += 15) { const an = ((180 - t) * Math.PI) / 180; left.push([cx + rc * Math.cos(an), spring + rs * 0.6 + rc * Math.sin(an)]); }
    left.push([cx, spring + rs * 0.6 + rc + r * 0.25]);
    // from the right jamb up to the point (mirror of the left half), then down to the left jamb
    return [...left.map(([u, v]) => [2 * cx - u, v] as [number, number]), ...left.slice(0, -1).reverse()];
  }
  for (let t = 0; t <= 180; t += 10) { const an = (t * Math.PI) / 180; pts.push([cx + r * Math.cos(an), spring + r * Math.sin(an)]); }
  return pts;
}
function archApex(shape: string, w: number) { return shape === 'cusped' ? w * 0.22 * 0.6 + w * 0.30 + w * 0.125 : w / 2; }

function mat(color: string, opts: Partial<THREE.MeshStandardMaterialParameters> = {}) {
  return new THREE.MeshStandardMaterial({ color: new THREE.Color(color), roughness: 0.85, metalness: 0.02, ...opts });
}

// box between plan corners (x0,y0)-(x1,y1), height z0..z1
function boxMesh(x0: number, y0: number, x1: number, y1: number, z0: number, z1: number, m: THREE.Material) {
  const w = Math.max(0.01, Math.abs(x1 - x0)), d = Math.max(0.01, Math.abs(y1 - y0)), h = Math.max(0.01, z1 - z0);
  const g = new THREE.BoxGeometry(w, h, d);
  const mesh = new THREE.Mesh(g, m);
  mesh.position.set((x0 + x1) / 2, z0 + h / 2, -(y0 + y1) / 2);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  return mesh;
}

// thin box along a plan segment
function segMesh(a: Pt, b: Pt, t: number, z0: number, z1: number, m: THREE.Material) {
  const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
  const g = new THREE.BoxGeometry(len, z1 - z0, t);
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
  g.rotateX(-Math.PI / 2);         // (x, y_plan, up) -> (x, up, -y_plan)
  const mesh = new THREE.Mesh(g, m);
  mesh.position.y = z0;
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  return mesh;
}

// ---- furniture, built in a local frame: width along x, depth along plan y (back edge at +y), then rotated ----
function furniture(f: Scene3D['furniture'][number], pal: Record<string, string>) {
  const g = new THREE.Group();
  const swap = f.rot === 90 || f.rot === 270;
  const W = swap ? f.l : f.w;      // along the back edge
  const D = swap ? f.w : f.l;      // depth
  const t = f.type || '';
  const fabric = mat('#8C9AA8'), wood = mat(pal.wood_accent || '#8B5A2B'), white = mat('#F5F5F2'),
    dark = mat('#2B2F36'), steel = mat('#B8BEC6', { metalness: 0.5, roughness: 0.4 }), linen = mat('#E9E4DA');
  const add = (x0: number, y0: number, x1: number, y1: number, z0: number, z1: number, m: THREE.Material) =>
    g.add(boxMesh(x0 - W / 2, y0 - D / 2, x1 - W / 2, y1 - D / 2, z0, z1, m));
  if (t.startsWith('bed')) {
    add(0, 0, W, D, 0, 1.2, wood);
    add(0.15, 0.1, W - 0.15, D - 0.4, 1.2, 1.9, linen);
    add(0, D - 0.4, W, D, 0, 3.6, wood);                                  // headboard at the back
    const pw = Math.min(2.2, (W - 0.6) / 2);
    add(0.3, D - 2.0, 0.3 + pw, D - 0.6, 1.9, 2.3, white);
    if (W > 4) add(W - 0.3 - pw, D - 2.0, W - 0.3, D - 0.6, 1.9, 2.3, white);
    add(0.15, 0.1, W - 0.15, D * 0.45, 1.9, 2.0, mat('#7A8FA6'));          // folded blanket
  } else if (t.startsWith('sofa') || t === 'armchair') {
    const cush = mat('#A9B5C0');
    add(0.1, 0.1, W - 0.1, D, 0.25, 1.1, fabric);                                     // base on short legs
    for (const [x, y] of [[0.15, 0.15], [W - 0.35, 0.15], [0.15, D - 0.35], [W - 0.35, D - 0.35]]) add(x, y, x + 0.2, y + 0.2, 0, 0.25, dark);
    add(0, D - 0.75, W, D, 1.1, 3.0, fabric);                                          // back
    add(0, 0, 0.55, D, 1.1, 2.3, fabric);                                              // arms
    add(W - 0.55, 0, W, D, 1.1, 2.3, fabric);
    const nc = Math.max(1, Math.round((W - 1.1) / 2.2));
    const cw = (W - 1.1) / nc;
    for (let k = 0; k < nc; k++) {
      add(0.55 + k * cw + 0.04, 0.1, 0.55 + (k + 1) * cw - 0.04, D - 0.75, 1.1, 1.6, cush);      // seat cushions
      add(0.55 + k * cw + 0.06, D - 1.15, 0.55 + (k + 1) * cw - 0.06, D - 0.75, 1.6, 2.8, cush); // back cushions
    }
  } else if (t.includes('wardrobe') || t.includes('cupboard') || t.includes('almirah')) {
    add(0, 0, W, D, 0, 7.0, wood);
    for (let k = 1; k < Math.max(2, Math.round(W / 1.5)); k++) add(k * W / Math.max(2, Math.round(W / 1.5)) - 0.02, -0.02, k * W / Math.max(2, Math.round(W / 1.5)) + 0.02, 0.02, 0.3, 6.8, dark);
  } else if (t.includes('nightstand') || t.includes('side_table')) {
    add(0, 0, W, D, 0, 2.0, wood);
    g.add(new THREE.PointLight('#FFE2B0', 0.0));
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
    add(0, 0, W, D, 2.8, 3.0, mat('#5A5F66'));
    if (t.includes('sink')) add(W * 0.25, D * 0.2, W * 0.75, D * 0.8, 2.95, 3.0, steel);
    if (t.includes('hob')) for (const [x, y] of [[0.3, 0.3], [0.3, 0.6], [0.6, 0.3], [0.6, 0.6]]) add(W * x - 0.3, D * y - 0.3, W * x + 0.3, D * y + 0.3, 3.0, 3.05, dark);
    if (D > 1.5) add(0, D - 1.1, W, D, 5.0, 7.0, white);                   // wall cabinets
  } else if (t.includes('fridge') || t.includes('refrigerator')) {
    add(0, 0, W, D, 0, 6.0, steel);
  } else if (t.includes('water_closet') || t.includes('wc') || t.includes('toilet')) {
    add(W * 0.2, D * 0.25, W * 0.8, D, 0, 1.3, white); add(W * 0.15, D - 0.6, W * 0.85, D, 1.3, 2.6, white);
  } else if (t.includes('basin') || t.includes('vanity')) {
    add(0, 0, W, D, 0, 2.7, wood); add(W * 0.2, D * 0.2, W * 0.8, D * 0.8, 2.7, 2.85, white);
    add(0, D - 0.1, W, D, 3.5, 5.5, mat('#DDE7EE', { metalness: 0.6, roughness: 0.1 }));
  } else if (t.includes('shower')) {
    add(0, 0, W, D, 0, 0.2, white);
    add(0, 0, W, 0.05, 0.2, 6.5, new THREE.MeshStandardMaterial({ color: '#CFE6F2', transparent: true, opacity: 0.35 }));
  } else if (t.startsWith('car')) {
    // side profile extruded across the width; nose towards local y = 0 / x = 0
    const suv = t.includes('suv');
    const body = mat(suv ? '#6E7F91' : '#D5DAE0', { metalness: 0.35, roughness: 0.35 });
    const glass = new THREE.MeshStandardMaterial({ color: '#2E3B48', metalness: 0.4, roughness: 0.1 });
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
      if (alongY) { mesh.rotation.y = Math.PI / 2; mesh.position.set(0, 0, D / 2); }   // u -> plan y (three -z)
      else mesh.position.set(-W / 2, 0, 0);
      g.add(mesh);
    };
    place(lower, Wc, body);
    place(cabin, Wc - 0.35, glass);
    const lamp = (u0: number, u1: number, side: number, m: THREE.Material) => {
      const a0 = u0 * Lc, a1 = u1 * Lc, w0 = side * (Wc / 2 - 0.9), w1 = side * (Wc / 2 - 0.15);
      if (alongY) g.add(boxMesh(Math.min(w0, w1), a0 - D / 2, Math.max(w0, w1), a1 - D / 2, hb - 0.9, hb - 0.5, m));
      else g.add(boxMesh(a0 - W / 2, Math.min(w0, w1), a1 - W / 2, Math.max(w0, w1), hb - 0.9, hb - 0.5, m));
    };
    const head = mat('#FFF6D8', { emissive: new THREE.Color('#FFF1C0'), emissiveIntensity: 0.3 }), tail = mat('#B3261E');
    for (const sd of [-1, 1]) { lamp(-0.01, 0.02, sd, head); lamp(0.98, 1.01, sd, tail); }
    const rimM = mat('#C9CED4', { metalness: 0.7, roughness: 0.3 });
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
  } else if (t.includes('desk') || t.includes('study')) {
    add(0, 0, W, D, 2.35, 2.5, wood); add(0, 0, 0.15, D, 0, 2.35, wood); add(W - 0.15, 0, W, D, 0, 2.35, wood);
  } else {
    add(0, 0, W, D, 0, 1.5, wood);
  }
  g.rotation.y = (f.rot * Math.PI) / 180;
  g.position.set(f.x + f.w / 2, f.z, -(f.y + f.l / 2));
  return g;
}

function buildHouse(sc: Scene3D) {
  const root = new THREE.Group();
  const walkable: THREE.Object3D[] = [];
  const byLevel: Record<number, THREE.Group> = {};
  const ceilings: Record<number, THREE.Group> = {};
  const wallsByLevel: Record<number, THREE.Object3D[]> = {};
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
  // ground, site
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(sc.plot.w + 160, sc.plot.l + 160), mat('#9DBB86'));
  ground.rotation.x = -Math.PI / 2;
  ground.position.set(sc.plot.w / 2, -0.02, -sc.plot.l / 2);
  ground.receiveShadow = true;
  root.add(ground);
  walkable.push(ground);
  const road = boxMesh(-80, -40, sc.plot.w + 80, -6, -0.05, 0.0, mat('#55595F'));
  root.add(road);
  for (const s of sc.site) {
    const m = boxMesh(s.x0, s.y0, s.x1, s.y1, 0, s.kind === 'lawn' ? 0.05 : 0.12, mat(s.kind === 'lawn' ? '#7FAE5F' : '#B9B4AA'));
    root.add(m); walkable.push(m);
  }
  // boundary wall with the gate gap
  const bw = mat(pal.wall_base || '#E8E3D8'), b = sc.boundary;
  const W = sc.plot.w, L = sc.plot.l;
  const gate = b.gate;
  if (sc.front) {
    // street front of the chosen style: boundary + coping, pillars, car and wicket gates, hedges, facade elements
    const mats = new Map<string, THREE.Material>();
    const fmat = (kind: string, color: string) => {
      const key = kind + color;
      if (!mats.has(key)) {
        const metal = kind === 'gate' || kind === 'frame' || kind === 'fin';
        mats.set(key, kind === 'glass_slot'
          ? mat(color, { metalness: 0.6, roughness: 0.15 })
          : kind === 'light'
            ? mat(color, { emissive: new THREE.Color(color), emissiveIntensity: 0.8 })
            : mat(color, metal ? { metalness: 0.45, roughness: 0.45 } : {}));
      }
      return mats.get(key)!;
    };
    for (const bx of sc.front.boxes) root.add(boxMesh(bx.x0, bx.y0, bx.x1, bx.y1, bx.z0, bx.z1, fmat(bx.kind, bx.color)));
    const trunkM = mat('#6B4F3A'), leafA = mat('#4E7F3E'), leafB = mat('#5B8F48');
    for (const t of sc.front.trees) {
      const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.25, 0.35, t.trunk_h, 10), trunkM);
      trunk.position.set(t.x, t.trunk_h / 2, -t.y); trunk.castShadow = true; root.add(trunk);
      for (const [dx, dz, k, m] of [[0, 0.9, 1.0, leafA], [-0.45, 0.6, 0.7, leafB], [0.5, 0.55, 0.65, leafB]] as [number, number, number, THREE.Material][]) {
        const ball = new THREE.Mesh(new THREE.SphereGeometry(t.r * k, 16, 12), m);
        ball.position.set(t.x + dx * t.r, t.trunk_h + dz * t.r, -t.y); ball.castShadow = true; root.add(ball);
      }
    }
  } else if (gate) {
    if (gate[0] > 0.2) root.add(boxMesh(0, 0, gate[0], b.t, 0, b.h_front, bw));
    if (W - gate[1] > 0.2) root.add(boxMesh(gate[1], 0, W, b.t, 0, b.h_front, bw));
    const gm = mat(pal.gate_color || '#1E293B', { metalness: 0.5, roughness: 0.4 });
    for (let x = gate[0] + 0.5; x < gate[1] - 0.3; x += 0.6) root.add(boxMesh(x, 0.2, x + 0.12, 0.32, 0.3, b.h_front - 0.2, gm));
    root.add(boxMesh(gate[0], 0.15, gate[1], 0.4, b.h_front - 0.4, b.h_front - 0.2, gm));
  } else root.add(boxMesh(0, 0, W, b.t, 0, b.h_front, bw));
  root.add(boxMesh(0, 0, b.t, L, 0, b.h, bw));
  root.add(boxMesh(W - b.t, 0, W, L, 0, b.h, bw));
  root.add(boxMesh(0, L - b.t, W, L, 0, b.h, bw));
  // plinth
  for (const p of sc.plinth || []) { const m = extrude(p, [], 0, H.plinth, mat(pal.plinth_color || '#9CA3AF')); root.add(m); walkable.push(m); }
  // floors and ceilings / slabs
  for (const f of sc.floors) {
    const m = boxMesh(f.x0, f.y0, f.x1, f.y1, f.z - 0.1, f.z + 0.03, mat(FINISH[f.finish] || '#E5E1D8'));
    lvl(f.level).add(m); walkable.push(m);
  }
  const slabM = mat(pal.slab_color || '#E2E8F0');
  for (const s of sc.slabs) ceil(s.level).add(boxMesh(s.x0, s.y0, s.x1, s.y1, s.z, s.z + s.t, slabM));
  // walls: style colour outside, light colour on faces that look into a room
  const enclosed = (lv: number) => sc.rooms.filter((q) => q.level === lv && q.enclosed !== false);
  const insideAt = (lv: number) => {
    const rs = enclosed(lv);
    return (px: number, py: number) => rs.some((q) => px > q.x0 && px < q.x1 && py > q.y0 && py < q.y1);
  };
  for (const w of sc.walls) {
    const m = extrude(w.outer, w.holes, w.z0, w.h, mat(w.color || '#F1EDE4'));
    paintWalls(m, w.color || '#F1EDE4', INTERIOR_WALL, insideAt(w.level));
    lvl(w.level).add(m);
    (wallsByLevel[w.level] = wallsByLevel[w.level] || []).push(m);
  }
  // openings: sill, lintel, glass, frame
  const frameM = mat(pal.window_frame || pal.frame_color || '#334155');
  const glassM = new THREE.MeshStandardMaterial({ color: pal.glass_color || '#BAE6FD', transparent: true, opacity: 0.38, metalness: 0.1, roughness: 0.05 });
  const shapeOf = pal.opening_shape || 'rect';
  for (const o of sc.openings) {
    const g = lvl(o.level);
    const wallC = o.level >= 1 ? (pal.wall_upper || pal.wall_base || '#F1EDE4') : (pal.wall_base || '#F1EDE4');
    const wallM = mat(wallC);
    const inside = insideAt(o.level);
    const piece = (a0: number, a1: number, z0: number, z1: number, m: THREE.Material, inset = 0) => {
      const t0 = o.t0 + inset, t1 = o.t1 - inset;
      const mesh = o.orient === 'h' ? boxMesh(a0, t0, a1, t1, z0, z1, m) : boxMesh(t0, a0, t1, a1, z0, z1, m);
      paintWalls(mesh, wallC, INTERIOR_WALL, inside);
      g.add(mesh);
      (wallsByLevel[o.level] = wallsByLevel[o.level] || []).push(mesh);
      return mesh;
    };
    // arched / cusped head (windows and the main door), same rule as the front elevation:
    // spring line 0.6 x half-width below the head
    const arched = (shapeOf === 'arched' || shapeOf === 'cusped') && (o.kind === 'window' || o.kind.startsWith('main'));
    let spring = o.head;
    if (arched) {
      const w = o.e - o.s;
      spring = o.head - 0.6 * (w / 2);
      const over = spring + archApex(shapeOf, w) - (o.top - 0.25);
      if (over > 0) spring -= over;
      spring = Math.max(o.sill + 1.0, spring);
    }
    // wall-plane frame: u along the wall, v up from the level, w across the wall (t0 -> t1)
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
      const grp = inPlane(im);
      g.add(grp);
      paintWalls(im, wallC, INTERIOR_WALL, inside);
      (wallsByLevel[o.level] = wallsByLevel[o.level] || []).push(im);
      if (o.kind === 'window') {
        const head = new THREE.Shape();
        head.moveTo(o.e, spring);
        for (const [u, v] of curve) head.lineTo(u, v);
        const hg = new THREE.Mesh(new THREE.ExtrudeGeometry(head, { depth: 0.06, bevelEnabled: false }), glassM);
        hg.position.z = T / 2 - 0.03;
        g.add(inPlane(hg));
        for (let i = 0; i < curve.length - 1; i++) {          // frame along the arch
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
      const glass = o.orient === 'h' ? boxMesh(o.s, mid - 0.03, o.e, mid + 0.03, o.z0 + o.sill, o.z0 + top, glassM)
        : boxMesh(mid - 0.03, o.s, mid + 0.03, o.e, o.z0 + o.sill, o.z0 + top, glassM);
      glass.castShadow = false;
      g.add(glass);
      const fr = 0.18;
      const fb = (a0: number, a1: number, z0: number, z1: number) => g.add(o.orient === 'h'
        ? boxMesh(a0, mid - 0.1, a1, mid + 0.1, z0, z1, frameM) : boxMesh(mid - 0.1, a0, mid + 0.1, a1, z0, z1, frameM));
      fb(o.s, o.e, o.z0 + o.sill, o.z0 + o.sill + fr); fb(o.s, o.e, o.z0 + top - fr, o.z0 + top);
      fb(o.s, o.s + fr, o.z0 + o.sill, o.z0 + top); fb(o.e - fr, o.e, o.z0 + o.sill, o.z0 + top);
      if (o.e - o.s > 3) fb((o.s + o.e) / 2 - fr / 2, (o.s + o.e) / 2 + fr / 2, o.z0 + o.sill, o.z0 + top);
    }
  }
  // door leaves, open as in the plan
  const leafM = mat(pal.wood_accent || '#8B5A2B');
  for (const lf of sc.leaves) lvl(lf.level).add(segMesh(lf.hinge, lf.tip, 0.15, lf.z0, lf.z0 + lf.h, leafM));
  // stairs (walkable) with a handrail along the inner edge of each flight
  const stepM = mat('#CFC8BC');
  const handM = mat(pal.rail || '#1E293B', { metalness: 0.4, roughness: 0.4 });
  const rod = (p: THREE.Vector3, q: THREE.Vector3, r: number, m: THREE.Material) => {
    const len = p.distanceTo(q);
    const mesh = new THREE.Mesh(new THREE.CylinderGeometry(r, r, len, 8), m);
    mesh.position.copy(p).add(q).multiplyScalar(0.5);
    mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), q.clone().sub(p).normalize());
    return mesh;
  };
  for (const st of sc.stairs) {
    const n = st.steps.length, n1 = Math.floor(n / 2);
    st.steps.forEach((s, k) => {
      const m = boxMesh(s[0], s[1], s[2], s[3], s[4] - 0.55, s[4], stepM);
      lvl(st.level).add(m); walkable.push(m);
    });
    const ld = st.landing;
    const lm = boxMesh(ld[0], ld[1], ld[2], ld[3], ld[4] - 0.5, ld[4], stepM);
    lvl(st.level).add(lm); walkable.push(lm);
    for (const [a, b2] of [[0, n1 - 1], [n1, n - 1]]) {
      const sa = st.steps[a], sb = st.steps[b2];
      if (!sa || !sb) continue;
      // inner edge: the side shared by the two flights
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
  // parapets / railings
  const parM = mat(pal.parapet || pal.wall_upper || '#E2E8F0');
  const railM = mat(pal.rail || '#1E293B', { metalness: 0.4, roughness: 0.4 });
  const railGlass = new THREE.MeshStandardMaterial({ color: '#BFE3F5', transparent: true, opacity: 0.35 });
  for (const p of sc.parapets) {
    const g = lvl(p.level);
    for (let i = 0; i < p.line.length - 1; i++) {
      const a = p.line[i], b2 = p.line[i + 1];
      if (p.kind === 'parapet') {
        const m = segMesh(a, b2, 0.5, p.z0, p.z0 + p.h, parM);
        g.add(m); (wallsByLevel[p.level] = wallsByLevel[p.level] || []).push(m);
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
            g.add(boxMesh(x - 0.05, y - 0.05, x + 0.05, y + 0.05, p.z0 + 0.9, p.z0 + p.h - 0.15, railM));
          }
        }
      }
    }
  }
  // porch columns
  const colM = mat(pal.column || '#E2E8F0');
  for (const c of sc.columns) lvl(0).add(boxMesh(c.x - c.w / 2, c.y - c.w / 2, c.x + c.w / 2, c.y + c.w / 2, c.z0, c.z1, colM));
  // furniture
  for (const f of sc.furniture) lvl(f.level).add(furniture(f, pal));
  return { root, byLevel, ceilings, wallsByLevel, walkable };
}

export default function House3DViewer({ sceneUrl, height = 560 }: { sceneUrl: string; height?: number }) {
  const mountRef = useRef<HTMLDivElement | null>(null);
  const [scene, setScene] = useState<Scene3D | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [mode, setMode] = useState<'orbit' | 'walk'>('orbit');
  const [showUpTo, setShowUpTo] = useState<number>(99);
  const [walkLevel, setWalkLevel] = useState<number>(0);
  const [room, setRoom] = useState<string>('');
  const stateRef = useRef<any>({});

  useEffect(() => {
    let alive = true;
    setError(null);
    fetch(sceneUrl).then((r) => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); })
      .then((j) => { if (alive) setScene(j); })
      .catch((e) => { if (alive) setError(String(e)); });
    return () => { alive = false; };
  }, [sceneUrl]);

  // build the renderer and the house once per scene
  useEffect(() => {
    if (!scene || !mountRef.current) return;
    const el = mountRef.current;
    const renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setSize(el.clientWidth, height);
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    el.appendChild(renderer.domElement);
    const s3 = new THREE.Scene();
    s3.background = new THREE.Color('#DCEAF5');
    s3.fog = new THREE.Fog('#DCEAF5', 220, 520);
    const cam = new THREE.PerspectiveCamera(50, el.clientWidth / height, 0.3, 2000);
    const W = scene.plot.w, L = scene.plot.l;
    cam.position.set(W * 1.25, 55, 40);
    s3.add(new THREE.HemisphereLight('#FFFFFF', '#7A8A6A', 0.9));
    const sun = new THREE.DirectionalLight('#FFF4E0', 1.6);
    sun.position.set(-60, 120, 70);
    sun.target.position.set(W / 2, 0, -L / 2);
    sun.castShadow = true;
    sun.shadow.mapSize.set(2048, 2048);
    Object.assign(sun.shadow.camera, { left: -90, right: 90, top: 90, bottom: -90, near: 1, far: 400 });
    s3.add(sun, sun.target);
    const interior = new THREE.PointLight('#FFF1D6', 0.0, 40, 1);     // lamp that follows you indoors
    const fill = new THREE.AmbientLight('#FFF6E8', 0.0);              // soft room light while walking
    s3.add(interior, fill);
    const house = buildHouse(scene);
    s3.add(house.root);
    const orbit = new OrbitControls(cam, renderer.domElement);
    orbit.target.set(W / 2, 8, -L / 2);
    orbit.enableDamping = true;
    orbit.maxPolarAngle = Math.PI * 0.49;
    orbit.update();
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
    Object.assign(st, { renderer, s3, cam, orbit, walk, house, interior, fill, keys, W, L });
    (el as any).__house3d = st;      // lets the UI tests drive the walkthrough
    const tick = (dt: number) => {
      if (st.mode === 'walk') {
        const speed = (keys.ShiftLeft ? 16 : 8) * dt;
        const fwd = new THREE.Vector3();
        cam.getWorldDirection(fwd);
        fwd.y = 0; fwd.normalize();
        const right = new THREE.Vector3().crossVectors(fwd, new THREE.Vector3(0, 1, 0)).normalize();
        const move = new THREE.Vector3();
        if (keys.KeyW || keys.ArrowUp) move.add(fwd);
        if (keys.KeyS || keys.ArrowDown) move.sub(fwd);
        if (keys.KeyD || keys.ArrowRight) move.add(right);
        if (keys.KeyA || keys.ArrowLeft) move.sub(right);
        // the level you are on: the highest floor at or below your feet
        const feet = cam.position.y - EYE;
        let cur = scene.levels[0]?.level ?? 0;
        for (const l of scene.levels) if (l.z0 <= feet + 0.6) cur = Math.max(cur, l.level);
        st.curLevel = cur;
        if (move.lengthSq() > 0) {
          move.normalize();
          const walls = [...(house.wallsByLevel[cur] || []), ...(cur > 0 ? house.wallsByLevel[cur - 1] || [] : [])];
          ray.set(new THREE.Vector3(cam.position.x, feet + 2.75, cam.position.z), move);
          ray.far = 1.2 + speed;
          if (ray.intersectObjects(walls, false).length === 0) {
            // only step where the ground is no more than one step up
            const nx = cam.position.x + move.x * speed, nz = cam.position.z + move.z * speed;
            down.set(new THREE.Vector3(nx, feet + MAX_STEP, nz), new THREE.Vector3(0, -1, 0));
            down.far = 60;
            const hit = down.intersectObjects(house.walkable, false)[0];
            if (hit) cam.position.set(nx, cam.position.y, nz);
          }
        }
        // follow the ground: up a step at once, down smoothly
        down.set(new THREE.Vector3(cam.position.x, feet + MAX_STEP, cam.position.z), new THREE.Vector3(0, -1, 0));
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
        interior.position.set(cam.position.x, cam.position.y + 2, cam.position.z);
      } else orbit.update();
    };
    st.tick = tick;
    const loop = () => {
      raf = requestAnimationFrame(loop);
      tick(Math.min(0.05, clock.getDelta()));
      renderer.render(s3, cam);
    };
    loop();
    const onResize = () => { renderer.setSize(el.clientWidth, height); cam.aspect = el.clientWidth / height; cam.updateProjectionMatrix(); };
    window.addEventListener('resize', onResize);
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener('resize', onResize);
      window.removeEventListener('keydown', kd);
      window.removeEventListener('keyup', ku);
      orbit.dispose();
      walk.unlock?.();
      renderer.dispose();
      el.removeChild(renderer.domElement);
    };
  }, [scene, height]);

  // floor cut (orbit) / current floor (walk): levels above are hidden; in orbit the chosen floor's own
  // ceiling is hidden too so you look into its rooms; in the walkthrough you have your ceiling over you
  useEffect(() => {
    const st = stateRef.current;
    if (!st.house) return;
    const upto = mode === 'walk' ? 99 : showUpTo;            // walking: the whole house is there around you
    for (const [k, g] of Object.entries(st.house.byLevel)) (g as THREE.Group).visible = Number(k) <= upto;
    for (const [k, g] of Object.entries(st.house.ceilings)) {
      const lv = Number(k);
      (g as THREE.Group).visible = upto >= 99 || lv < upto;
    }
  }, [showUpTo, mode, walkLevel, scene]);

  // mode switching
  useEffect(() => {
    const st = stateRef.current;
    if (!st.cam || !scene) return;
    st.mode = mode;
    st.walkLevel = walkLevel;
    if (mode === 'walk') {
      st.orbit.enabled = false;
      st.interior.intensity = 6.0;
      st.fill.intensity = 0.9;
      const lv = scene.levels.find((l) => l.level === walkLevel) || scene.levels[0];
      if (walkLevel > 0) {
        // start in the floor's lounge (or its largest room), looking towards the street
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
        st.cam.position.set(gx, EYE, -3);
        st.cam.lookAt(gx, EYE, -30);
      }
    } else {
      st.orbit.enabled = true;
      st.interior.intensity = 0.0;
      st.fill.intensity = 0.0;
      st.walk.unlock?.();
      st.cam.position.set(st.W * 1.25, 55, 40);
      st.orbit.target.set(st.W / 2, 8, -st.L / 2);
    }
  }, [mode, walkLevel, scene]);

  if (error) return <div className="text-xs text-red-600 p-4">3D scene could not be loaded ({error}).</div>;
  if (!scene) return <div className="text-xs text-[#68736C] p-4">Loading 3D model...</div>;
  const levels = scene.levels;
  const btn = (on: boolean) => `px-2.5 py-1 rounded-lg text-[11px] font-semibold border ${on ? 'bg-[#23483D] text-white border-[#23483D]' : 'bg-white text-[#23483D] border-[#DCE7DE] hover:bg-[#EEF4F0]'}`;
  return (
    <div className="w-full space-y-2">
      <div className="flex flex-wrap items-center gap-2">
        <button className={btn(mode === 'orbit')} onClick={() => setMode('orbit')}>3D model</button>
        <button className={btn(mode === 'walk')} onClick={() => { setMode('walk'); }}>Walkthrough</button>
        <span className="text-[11px] text-[#68736C] ml-2">{mode === 'orbit' ? 'Show floors:' : 'Floor:'}</span>
        {mode === 'orbit' && <button className={btn(showUpTo >= 99)} onClick={() => setShowUpTo(99)}>All</button>}
        {levels.map((l) => (
          <button key={l.level} className={btn(mode === 'orbit' ? showUpTo === l.level : walkLevel === l.level)}
            onClick={() => (mode === 'orbit' ? setShowUpTo(l.level) : setWalkLevel(l.level))}>
            {l.label.charAt(0) + l.label.slice(1).toLowerCase()}
          </button>
        ))}
        {mode === 'walk' && <span className="ml-auto text-[11px] font-semibold text-[#23483D]">{room}</span>}
      </div>
      <div ref={mountRef} className="w-full rounded-xl overflow-hidden border border-[#E2E7E1]" style={{ height }}
        onClick={() => { const st = stateRef.current; if (mode === 'walk' && st.walk) st.walk.lock(); }} />
      <p className="text-[10px] text-[#8C9890]">
        {mode === 'orbit'
          ? 'Drag to turn, right-drag to move, scroll to zoom. Choose a floor to see inside.'
          : 'Click the view, then W A S D (Shift = faster) to walk and the mouse to look. Esc to stop. Walk up the stairs to go to the next floor; walls block you, doors are open.'}
        {' '}Built from the same checked plan and furniture as the 2D drawings.
      </p>
    </div>
  );
}
