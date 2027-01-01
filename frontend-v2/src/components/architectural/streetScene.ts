import * as THREE from 'three';

/**
 * The street around the house for the "Street view": the homes next door, a planted verge, street lights, kerb and
 * road markings. Everything here is scenery and is the same for every design; it is never part of the client's house
 * and is shown only from the street. Plan feet: x to the right, y into the plot, z up.
 */
type Mat = (c: string, o?: Partial<THREE.MeshStandardMaterialParameters>, tk?: 'grass' | 'terrace' | 'plaster' | 'stone' | 'wood', rep?: number) => THREE.Material;
type Box = (x0: number, y0: number, x1: number, y1: number, z0: number, z1: number, m: THREE.Material) => THREE.Object3D;

export interface StreetOptions {
  W: number;
  L: number;
  roadY0: number; // far edge of the road (negative)
  link?: { side: 'left' | 'right'; width: number };
  gate: [number, number];
  mat: Mat;
  box: Box;
  tree: (x: number, y: number, trunk: number, r: number, seed: number) => THREE.Object3D;
}

const WALLS = [
  ['#E4DED2', '#B9AE9C'],
  ['#D9DAD8', '#8E9294'],
  ['#E9E3D8', '#A58B6F'],
  ['#CFC9BD', '#77716A'],
  ['#E6E6E2', '#9C9F9E'],
];

/** A quiet two storey home: two volumes, a porch, real window bands, parapet, tank, boundary wall with piers and gate. */
function home(o: StreetOptions, x0: number, w: number, depth: number, pick: number, flip: boolean): THREE.Group {
  const g = new THREE.Group();
  const { mat, box } = o;
  const [wall, accent] = WALLS[pick % WALLS.length];
  const wm = mat(wall, { roughness: 0.9 }, 'plaster', 3), am = mat(accent, { roughness: 0.85 }, 'stone', 2), cap = mat('#F1EFEA', { roughness: 0.8 });
  const glass = mat('#6E8088', { roughness: 0.25, metalness: 0.15 }), frame = mat('#2B2F33', { roughness: 0.5 }), wood = mat('#6B4A33', { roughness: 0.7 }, 'wood', 1), steel = mat('#33383D', { roughness: 0.5, metalness: 0.4 });
  const X = (a: number) => (flip ? x0 + w - a : x0 + a);
  const b = (xa: number, ya: number, xb: number, yb: number, za: number, zb: number, m: THREE.Material) => g.add(box(Math.min(X(xa), X(xb)), ya, Math.max(X(xa), X(xb)), yb, za, zb, m));
  const front = 11, h1 = 11, h2 = 21.5, split = w * 0.56, back = Math.min(depth - 4, front + 34);
  b(2, front, split, back, 0, h2, wm);
  b(split, front + 5, w - 2, back, 0, h2, wm);
  // slab lines, parapet and its coping
  b(1.4, front - 2.2, split + 0.4, front, h1 - 0.1, h1 + 0.75, cap);
  b(1.7, front - 0.3, split + 0.3, back, h2, h2 + 2.6, wm);
  b(1.4, front - 0.6, split + 0.6, front + 0.9, h2 + 2.6, h2 + 3, cap);
  b(split, front + 4.7, w - 1.7, back, h2, h2 + 2.6, wm);
  b(split, front + 4.4, w - 1.4, front + 5.9, h2 + 2.6, h2 + 3, cap);
  // stone fin between the two volumes
  b(split - 1.4, front - 0.9, split + 0.6, front + 0.2, 0, h2 + 4.2, am);
  const win = (a: number, c: number, y: number, z0: number, z1: number) => {
    b(a - 0.3, y - 0.18, c + 0.3, y + 0.1, z0 - 0.3, z1 + 0.3, frame);
    b(a, y - 0.26, c, y - 0.1, z0, z1, glass);
    const n = Math.max(2, Math.round((c - a) / 3.2));
    for (let i = 1; i < n; i++) b(a + ((c - a) * i) / n - 0.08, y - 0.34, a + ((c - a) * i) / n + 0.08, y - 0.1, z0, z1, frame);
    b(a - 0.6, y - 0.9, c + 0.6, y + 0.05, z1 + 0.35, z1 + 0.7, cap);
  };
  const room = split - 7, ww = Math.min(7, room * 0.36);
  for (const z of [3, h1 + 2.6]) { win(4.6, 4.6 + ww, front, z, z + 4.8); win(split - 3.4 - ww, split - 3.4, front, z, z + 4.8); }
  // balcony over the porch: slab, glass rail, door
  b(split + 0.6, front - 1.5, w - 2, front + 5, h1 - 0.1, h1 + 0.75, cap);
  b(split + 0.9, front - 1.4, w - 2.2, front - 1.25, h1 + 0.9, h1 + 3.6, mat('#9FB4BD', { roughness: 0.1, metalness: 0.2, transparent: true, opacity: 0.45 }));
  b(split + 0.9, front - 1.5, w - 2.2, front - 1.15, h1 + 3.6, h1 + 3.8, steel);
  win(split + 3, Math.min(w - 5, split + 11), front + 5, h1 + 1.1, h1 + 7.6);
  b(w - 3.4, front - 1.3, w - 2.2, front - 0.1, 0, h1, am);
  b(split + 2.4, front + 4.8, split + 6, front + 5.1, 0.5, 8, wood);
  // roof: stair room and water tank
  b(w * 0.34, front + 16, w * 0.34 + 11, front + 27, h2, h2 + 9, wm);
  b(w * 0.34 - 0.4, front + 15.6, w * 0.34 + 11.4, front + 27.4, h2 + 9, h2 + 9.5, cap);
  // boundary wall with piers, a two leaf gate, hedge behind the wall
  const g0 = split + 1, g1 = Math.min(w - 2, split + 13);
  for (const [a, c] of [[0, g0], [g1, w]]) {
    b(a, 0, c, 0.75, 0, 5.2, wm);
    b(a - 0.1, -0.15, c + 0.1, 0.9, 5.2, 5.6, cap);
  }
  for (const a of [0.6, g0 - 0.6, g1 + 0.6, w - 0.6]) { b(a - 0.75, -0.3, a + 0.75, 1, 0, 6.6, am); b(a - 0.95, -0.5, a + 0.95, 1.2, 6.6, 7, cap); }
  for (let a = g0 + 0.7; a < g1 - 0.2; a += 0.62) b(a, 0.25, a + 0.16, 0.45, 0.4, 5.6, steel);
  for (const z of [0.5, 2.9, 5.5]) b(g0, 0.2, g1, 0.5, z, z + 0.25, steel);
  b(1.4, 1.1, g0 - 1.6, 2.5, 0, 6.1, mat('#5D7A3E', { roughness: 1 }, 'grass', 2));
  for (const s of [0, w - 0.7]) b(s, 0.7, s + 0.7, depth, 0, 5.4, wm);
  b(g0, 0.7, g1, front + 5, 0, 0.1, mat('#B5B1A7', { roughness: 0.9 }, 'terrace', 4));
  b(0.7, 0.9, g0, front, 0, 0.06, mat('#7C9656', { roughness: 0.95 }, 'grass', 4));
  return g;
}

function lamp(o: StreetOptions, x: number, y: number): THREE.Group {
  const g = new THREE.Group(), steel = o.mat('#3A4046', { roughness: 0.45, metalness: 0.5 });
  const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.3, 21, 10), steel);
  pole.position.set(x, 10.5, -y); pole.castShadow = true; g.add(pole);
  const foot = new THREE.Mesh(new THREE.CylinderGeometry(0.55, 0.62, 1.5, 10), steel); foot.position.set(x, 0.75, -y); g.add(foot);
  const arm = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.14, 6.4, 8), steel); arm.rotation.x = Math.PI / 2 - 0.16; arm.position.set(x, 21.3, -y + 3); g.add(arm);
  g.add(o.box(x - 0.55, y - 7.6, x + 0.55, y - 5, 21.5, 21.9, steel), o.box(x - 0.42, y - 7.4, x + 0.42, y - 5.2, 21.38, 21.5, o.mat('#FFF6DC', { roughness: 0.3, emissive: new THREE.Color('#FFEFC2'), emissiveIntensity: 0.5 })));
  return g;
}

export function buildStreet(o: StreetOptions): THREE.Group {
  const { W, L, roadY0, link, mat, box } = o;
  const g = new THREE.Group();
  g.name = 'street';
  const home_w = [Math.max(38, Math.min(56, W)), 46, 52, 42];
  const edges = { left: 0, right: W };
  if (link) {
    const gap = 6.5 + link.width + 6.5;
    edges[link.side] = link.side === 'left' ? -gap : W + gap;
  }
  let xl = edges.left - 0.6, xr = edges.right + 0.6;
  for (let i = 0; i < 4; i++) {
    const w = home_w[i];
    g.add(home(o, xl - w, w, Math.min(L, 90), i * 2 + 1, i % 2 === 0), home(o, xr, home_w[(i + 1) % 4], Math.min(L, 90), i * 2, i % 2 === 1));
    xl -= w + 0.8; xr += home_w[(i + 1) % 4] + 0.8;
  }
  // the roofs of the next street behind, and the trees between
  const plain = mat('#D5D0C6', { roughness: 0.95 }), plain2 = mat('#C6C7C4', { roughness: 0.95 }), cap = mat('#EDEBE6', { roughness: 0.9 }), pane = mat('#7C8A90', { roughness: 0.4 });
  for (let i = -6, x = W / 2 - 330; i < 7; i++, x += 51) {
    if (link && Math.abs(x + 22 - (link.side === 'left' ? -6.5 - link.width / 2 : W + 6.5 + link.width / 2)) < 22 + link.width / 2) continue;
    const h = [20, 24, 21, 27][(i + 8) % 4], y = L + 46;
    g.add(box(x, y, x + 43, y + 30, 0, h, i % 2 ? plain : plain2), box(x - 0.4, y - 0.4, x + 43.4, y + 1, h, h + 0.6, cap), box(x + 14, y + 8, x + 25, y + 19, h, h + 8.5, i % 2 ? plain2 : plain));
    for (let k = 0; k < 3; k++) for (const z of [4, 14]) g.add(box(x + 5 + k * 12.5, y - 0.3, x + 11.5 + k * 12.5, y, z, z + 5, pane));
    if (i % 2) g.add(o.tree(x - 4, L + 32, 11, 6.4, i * 1.7 + 20));
  }
  // kerb painted in turns, edge lines, far side of the road
  const pale = mat('#F2F0EA', { roughness: 0.8 }), dark = mat('#3E4144', { roughness: 0.85 }), line = mat('#EDEDE8', { roughness: 0.7 });
  const span = (fn: (x: number) => void, a: number, b: number, step: number) => { for (let x = a; x < b; x += step) fn(x); };
  const onLink = (x: number) => Boolean(link) && (link!.side === 'left' ? x < 0 && x > -13 - link!.width : x > W && x < W + 13 + link!.width);
  let n = 0;
  span((x) => { n += 1; if (!onLink(x + 2)) g.add(box(x, -6.56, x + 4, -5.97, 0, 0.27, n % 2 ? pale : dark)); }, -150, W + 150, 4);
  for (const y of [-7.6, roadY0 + 0.8]) g.add(box(-220, y - 0.16, W + 220, y + 0.16, 0, 0.012, line));
  g.add(box(-220, roadY0 - 6.5, W + 220, roadY0 - 0.5, -0.02, 0.1, mat('#B8B3A8', { roughness: 0.88 }, 'terrace', 8)));
  // street trees in step, never in front of the gate, and lights between them
  const clear = (x: number) => x > o.gate[0] - 9 && x < o.gate[1] + 9;
  span((x) => { if (!onLink(x) && !clear(x) && (x < -3 || x > W + 3)) g.add(o.tree(x, -4.7, 7.6, 3.7, Math.abs(x) * 0.37 + 1)); }, -140, W + 141, 28);
  for (const x of [-16, W + 16, -100, W + 100]) if (!onLink(x)) g.add(lamp(o, x, -4.9));
  return g;
}
