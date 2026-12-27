import * as THREE from 'three';
import type { Scene3D } from './House3DViewer';
import { inPoly, type P2 } from './houseTour';

/**
 * What a finished room has beside its furniture: a white ceiling with lights, skirting, door frames, curtains and a
 * picture on a blank wall. Decoration only: it follows the walls, doors and windows of the checked plan and changes
 * none of them.
 */

type Room = Scene3D['rooms'][number];
const LIVING = new Set(['lounge', 'drawing', 'dining', 'bedroom', 'study']);
const inside = (r: Room, x: number, y: number) => (r.poly?.length ? inPoly(r.poly, x, y) : x > r.x0 && x < r.x1 && y > r.y0 && y < r.y1);

const CURTAIN = ['#B9A88E', '#8E9A94', '#A98F86', '#8C95A8', '#C2B8A3'];
const ART: [string, string, string, string][] = [
  ['#EFE8DA', '#B5532F', '#23404A', '#D9A441'],
  ['#E9ECE8', '#2F5D50', '#C9B38A', '#1F2A30'],
  ['#F1ECE4', '#355C7D', '#C06C4E', '#E3B873'],
];

/** An abstract print, painted here so no picture file (and nobody's work) is needed. */
function print(i: number): THREE.Texture | null {
  if (typeof document === 'undefined') return null;
  const c = document.createElement('canvas');
  c.width = 256; c.height = 192;
  const g = c.getContext('2d');
  if (!g) return null;
  const [bg, a, b, d] = ART[i % ART.length];
  g.fillStyle = bg; g.fillRect(0, 0, 256, 192);
  g.fillStyle = a; g.beginPath(); g.arc(88 + i * 14, 84, 44, 0, 7); g.fill();
  g.fillStyle = b; g.beginPath(); g.moveTo(0, 192); g.lineTo(0, 138); g.bezierCurveTo(70, 96, 130, 170, 256, 112); g.lineTo(256, 192); g.fill();
  g.fillStyle = d; g.beginPath(); g.moveTo(0, 192); g.lineTo(0, 168); g.bezierCurveTo(90, 140, 170, 192, 256, 152); g.lineTo(256, 192); g.fill();
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

export function addFitout(sc: Scene3D, level: (lv: number) => THREE.Object3D, ceiling: (lv: number) => THREE.Object3D, merge: (g: THREE.Group) => void): void {
  const rooms = sc.rooms.filter((r) => r.enclosed !== false && r.category !== 'stair' && r.category !== 'porch');
  if (!rooms.length) return;
  const M = (color: string, o: THREE.MeshStandardMaterialParameters = {}) => new THREE.MeshStandardMaterial({ color, roughness: 0.85, metalness: 0, ...o });
  const white = M('#FFFFFF', { side: THREE.DoubleSide, roughness: 0.95, emissive: '#FFFFFF', emissiveIntensity: 0.28 });
  const cove = M('#F6F1E6', { roughness: 0.95, emissive: '#FFE9C4', emissiveIntensity: 0.5 });
  const lamp = new THREE.MeshBasicMaterial({ color: '#FFF6DF' });
  const skirt = M('#D8D2C6'), frame = M('#4A2E1F', { roughness: 0.6 }), rail = M('#3B3F42', { metalness: 0.6, roughness: 0.4 }), black = M('#22262A', { roughness: 0.5 });
  const curtains = CURTAIN.map((c) => M(c, { roughness: 1, side: THREE.DoubleSide }));
  const prints = ART.map((_, i) => M('#FFFFFF', { map: print(i), roughness: 0.9 }));

  /** A box along a plan line a-b: `t` thick, moved `off` to its left. */
  const bar = (a: P2, b: P2, t: number, z0: number, z1: number, m: THREE.Material, off = 0) => {
    const len = Math.hypot(b[0] - a[0], b[1] - a[1]) || 0.01, nx = -(b[1] - a[1]) / len, ny = (b[0] - a[0]) / len;
    const box = new THREE.Mesh(new THREE.BoxGeometry(len, z1 - z0, t), m);
    box.position.set((a[0] + b[0]) / 2 + nx * off, (z0 + z1) / 2, -((a[1] + b[1]) / 2 + ny * off));
    box.rotation.y = Math.atan2(b[1] - a[1], b[0] - a[0]);
    box.receiveShadow = true;
    return box;
  };

  let art = 0;
  for (const lv of sc.levels) {
    const here = rooms.filter((r) => r.level === lv.level);
    if (!here.length) continue;
    const g = new THREE.Group(), up = new THREE.Group(), top = lv.z0 + lv.wall_h;

    here.forEach((r) => {
      const pts: P2[] = r.poly?.length ? r.poly : [[r.x0, r.y0], [r.x1, r.y0], [r.x1, r.y1], [r.x0, r.y1]];
      const shape = new THREE.Shape(pts.map(([x, y]) => new THREE.Vector2(x, y)));
      const flat = (s: THREE.Shape, z: number, m: THREE.Material) => {
        const q = new THREE.Mesh(new THREE.ShapeGeometry(s), m);
        q.rotation.x = -Math.PI / 2; q.position.y = z;
        up.add(q);
      };
      flat(shape, top - 0.03, white);
      const w = r.x1 - r.x0, l = r.y1 - r.y0;
      const holds = (x: number, y: number) => inside(r, x, y);
      if (LIVING.has(r.category || '') && Math.min(w, l) > 8.5) {
        // a gypsum tray: a dropped border with warm light behind it, only where the room is a plain rectangle there
        const d = 1.6, a: P2[] = [[r.x0 + d, r.y0 + d], [r.x1 - d, r.y0 + d], [r.x1 - d, r.y1 - d], [r.x0 + d, r.y1 - d]];
        if (a.every(([x, y]) => holds(x, y)) && pts.length <= 4) {
          const ring = new THREE.Shape(pts.map(([x, y]) => new THREE.Vector2(x, y)));
          ring.holes.push(new THREE.Path(a.map(([x, y]) => new THREE.Vector2(x, y))));
          flat(ring, top - 0.42, white);
          a.forEach((p, i) => up.add(bar(p, a[(i + 1) % 4], 0.06, top - 0.42, top - 0.04, cove)));
        }
      }
      const nx = Math.max(1, Math.round(w / 7)), ny = Math.max(1, Math.round(l / 7));
      for (let i = 0; i < nx; i++) for (let j = 0; j < ny; j++) {
        const x = r.x0 + ((i + 0.5) * w) / nx, y = r.y0 + ((j + 0.5) * l) / ny;
        if (!holds(x, y)) continue;
        const spot = new THREE.Mesh(new THREE.CylinderGeometry(0.2, 0.2, 0.05, 14), lamp);
        spot.position.set(x, top - 0.07, -y);
        up.add(spot);
      }
    });

    // the faces of the walls that look into a room: skirting on each, one picture on the longest blank one
    const best = new Map<Room, { a: P2; b: P2; len: number }>();
    const tall = sc.furniture.filter((f) => f.level === lv.level && /wardrobe|tv|book|kitchen|counter|fridge|refriger|mirror|vanity/i.test(f.type));
    const windows = sc.openings.filter((o) => o.level === lv.level && o.kind !== 'door');
    for (const wall of sc.walls.filter((q) => q.level === lv.level)) {
      for (const ring of [wall.outer, ...wall.holes]) {
        ring.forEach((p, i) => {
          let a = p as P2, b = ring[(i + 1) % ring.length] as P2;
          const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
          if (len < 0.7) return;
          const mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2, nx = -(b[1] - a[1]) / len, ny = (b[0] - a[0]) / len;
          const left = here.find((r) => inside(r, mx + nx * 0.5, my + ny * 0.5)), right = here.find((r) => inside(r, mx - nx * 0.5, my - ny * 0.5));
          const solid = (s: number) => inPoly(wall.outer as P2[], mx + nx * 0.1 * s, my + ny * 0.1 * s) && !wall.holes.some((h) => inPoly(h as P2[], mx + nx * 0.1 * s, my + ny * 0.1 * s));
          const r = left && !solid(1) ? left : right && !solid(-1) ? right : null;
          if (!r) return;
          if (r === right && r !== left || (r === right && solid(1))) [a, b] = [b, a];          // the room is now on the left of a-b
          if (r.category !== 'bath' && r.category !== 'kitchen') g.add(bar(a, b, 0.07, lv.z0, lv.z0 + 0.36, skirt, 0.035));
          if (!LIVING.has(r.category || '') || len < 5) return;
          const ox = -(b[1] - a[1]) / len, oy = (b[0] - a[0]) / len;
          if (tall.some((f) => { const cx = f.x + f.w / 2, cy = f.y + f.l / 2; return Math.hypot(cx - mx, cy - my) < Math.max(f.w, f.l) / 2 + 2.4 && Math.abs((cx - mx) * ox + (cy - my) * oy) < 2.6; })) return;
          if (len > (best.get(r)?.len ?? 0)) best.set(r, { a, b, len });
        });
      }
    }
    for (const { a, b, len } of best.values()) {
      const half = Math.min(1.75, len * 0.22), k = (s: number): P2 => [(a[0] + b[0]) / 2 + ((b[0] - a[0]) / len) * s, (a[1] + b[1]) / 2 + ((b[1] - a[1]) / len) * s];
      const z = lv.z0 + 4.7, h = Math.min(2.2, half * 1.35);
      g.add(bar(k(-half - 0.08), k(half + 0.08), 0.09, z - 0.08, z + h + 0.08, black, 0.05));
      const pic = bar(k(-half), k(half), 0.03, z, z + h, prints[art % prints.length], 0.11);
      art += 1;
      g.add(pic);
    }

    for (const o of sc.openings.filter((q) => q.level === lv.level && q.kind === 'door')) {
      const t0 = o.t0 - 0.05, t1 = o.t1 + 0.05, w = 0.22, z1 = o.z0 + o.head;
      const [p0, p1] = [o.p0, o.p1], run = p0 && p1 ? Math.hypot(p1[0] - p0[0], p1[1] - p0[1]) || 1 : 1;
      // along the wall and across it, also for a door in a slanted wall
      const P = (s: number, t: number): P2 => (o.orient === 'd' && p0 && p1
        ? [p0[0] + ((p1[0] - p0[0]) * s - (p1[1] - p0[1]) * t) / run, p0[1] + ((p1[1] - p0[1]) * s + (p1[0] - p0[0]) * t) / run]
        : o.orient === 'h' ? [s, t] : [t, s]);
      const mid = (t0 + t1) / 2, th = t1 - t0;
      g.add(bar(P(o.s - 0.12, mid), P(o.s + 0.08, mid), th, o.z0, z1 + w, frame), bar(P(o.e - 0.08, mid), P(o.e + 0.12, mid), th, o.z0, z1 + w, frame),
        bar(P(o.s - 0.12, mid), P(o.e + 0.12, mid), th, z1 - 0.06, z1 + w, frame));
    }

    windows.filter((o) => o.kind === 'window' && o.orient !== 'd' && o.e - o.s > 2.5).forEach((o, i) => {
      const P = (s: number, t: number): P2 => (o.orient === 'h' ? [s, t] : [t, s]);
      for (const [t, s] of [[o.t0, -1], [o.t1, 1]] as const) {
        const [x, y] = P((o.s + o.e) / 2, t + s * 0.8);
        const r = here.find((q) => LIVING.has(q.category || '') && inside(q, x, y));
        if (!r) continue;
        const cloth = curtains[(here.indexOf(r) + i) % curtains.length], at = t + s * 0.28, zt = o.z0 + Math.min(lv.wall_h - 0.6, o.head + 0.7);
        const [lo, hi] = o.orient === 'h' ? [r.x0, r.x1] : [r.y0, r.y1];
        const s0 = Math.max(lo + 0.45, o.s - 0.9), s1 = Math.min(hi - 0.45, o.e + 0.9);
        g.add(bar(P(s0, at), P(s1, at), 0.09, zt, zt + 0.09, rail));
        for (const [c0, c1] of [[s0, Math.min(o.s + 0.5, s0 + 1.4)], [Math.max(o.e - 0.5, s1 - 1.4), s1]]) {
          const n = 24, geo = new THREE.PlaneGeometry(c1 - c0, zt - o.z0 - 0.1, n, 1), pos = geo.getAttribute('position');
          for (let v = 0; v < pos.count; v++) pos.setZ(v, Math.sin((v % (n + 1)) * 1.6) * 0.09);
          geo.computeVertexNormals();
          const q = new THREE.Mesh(geo, cloth), [cx, cy] = P((c0 + c1) / 2, at);
          q.position.set(cx, (zt + o.z0 + 0.1) / 2, -cy);
          q.rotation.y = o.orient === 'h' ? 0 : Math.PI / 2;
          g.add(q);
        }
      }
    });
    merge(g);
    merge(up);
    level(lv.level).add(g);
    ceiling(lv.level).add(up);
  }
}
