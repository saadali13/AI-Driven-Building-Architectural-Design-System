import type { Scene3D } from './House3DViewer';

/**
 * The guided tour of a finished house, and the way a visitor gets from one place in it to another.
 *
 * Everything is in plan feet (x across the street, y away from it, z up) and free of three.js, so it can be tested
 * without a browser. The visitor walks through doors, climbs the stairs, never crosses a wall or a sofa, stops in every
 * room and looks round it. Between the street and the front door, and at the end, the camera is outside.
 */

export type P2 = [number, number];
export interface P3 { x: number; y: number; z: number }
export interface TourStop { name: string; level: number; size: string; note?: string; at: P3; yaw: number; sweep: number; outside?: boolean }
export interface Pose extends P3 { yaw: number; pitch: number }
type Room = Scene3D['rooms'][number];

const CELL = 0.5;
const MARGIN = 14;                 // ft of street in front of the plot
const BODY = 0.75;                 // closest a visitor's shoulder comes to a wall or a sofa
const SKIP = /STAIR|STORE|DRESS|\bOTS\b|\bOPEN\b|DUCT|BATH|POWDER|PASSAGE|GALLERY|LOBBY|MUMTY|CORRIDOR|FOYER/i;

export const yawTo = (a: P2, b: P2) => Math.atan2(-(b[0] - a[0]), b[1] - a[1]);
const turn = (from: number, to: number) => Math.atan2(Math.sin(to - from), Math.cos(to - from));
const dist = (a: P2, b: P2) => Math.hypot(a[0] - b[0], a[1] - b[1]);
const ease = (t: number) => (t < 0.5 ? 2 * t * t : 1 - (2 - 2 * t) ** 2 / 2);

export function inPoly(poly: P2[], x: number, y: number): boolean {
  let hit = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [xi, yi] = poly[i], [xj, yj] = poly[j];
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) hit = !hit;
  }
  return hit;
}
const inRoom = (r: { x0: number; y0: number; x1: number; y1: number; poly?: P2[] }, x: number, y: number) =>
  r.poly?.length ? inPoly(r.poly, x, y) : x >= r.x0 && x <= r.x1 && y >= r.y0 && y <= r.y1;

type Opening = Scene3D['openings'][number];
/** The two ends of an opening on the middle of its wall. */
function openingLine(o: Opening): [P2, P2] {
  if (o.p0 && o.p1) return [o.p0, o.p1];
  const t = (o.t0 + o.t1) / 2;
  return o.orient === 'h' ? [[o.s, t], [o.e, t]] : [[t, o.s], [t, o.e]];
}
const toSegment = (p: P2, a: P2, b: P2) => {
  const dx = b[0] - a[0], dy = b[1] - a[1];
  const t = Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy || 1)));
  return dist(p, [a[0] + dx * t, a[1] + dy * t]);
};

/** Where one can stand on one floor. `room` is the distance in feet from each cell to the nearest thing in the way. */
export class FloorGrid {
  readonly nx: number;
  readonly ny: number;
  readonly room: Float32Array;
  /** cells an eye cannot see through: walls, wardrobes, open door leaves */
  private readonly tall: Uint8Array;

  constructor(private readonly sc: Scene3D, readonly level: number) {
    const { w, l } = sc.plot;
    this.nx = Math.ceil(w / CELL);
    this.ny = Math.ceil((l + MARGIN) / CELL);
    const solid = new Uint8Array(this.nx * this.ny);
    this.tall = new Uint8Array(this.nx * this.ny);
    const leaves = sc.leaves.filter((q) => q.level === level && !(q as { ext?: boolean }).ext);
    const walls = sc.walls.filter((q) => q.level === level).map((q) => {
      const xs = q.outer.map((p) => p[0]), ys = q.outer.map((p) => p[1]);
      return { ...q, bx: [Math.min(...xs) - 0.3, Math.max(...xs) + 0.3, Math.min(...ys) - 0.3, Math.max(...ys) + 0.3] };
    });
    const shut = sc.openings.filter((o) => o.level === level && o.kind !== 'door').map(openingLine);
    const things = sc.furniture.filter((f) => f.level === level && !/rug|carpet|curtain/i.test(f.type));
    const stairs = sc.rooms.filter((r) => r.level === level && r.category === 'stair');
    const floors = level > 0 ? [...sc.floors.filter((f) => f.level === level), ...sc.rooms.filter((r) => r.level === level)] : null;
    const { gate, t } = sc.boundary;
    for (let j = 0; j < this.ny; j++) {
      for (let i = 0; i < this.nx; i++) {
        const [x, y] = this.at(i, j);
        const inWall = walls.some((q) => x > q.bx[0] && x < q.bx[1] && y > q.bx[2] && y < q.bx[3] && [[0, 0], [-0.2, -0.2], [0.2, -0.2], [-0.2, 0.2], [0.2, 0.2]].some(([a, b]) => inPoly(q.outer, x + a, y + b) && !q.holes.some((h) => inPoly(h, x + a, y + b))));
        this.tall[j * this.nx + i] = Number(inWall || leaves.some((q) => toSegment([x, y], q.hinge, q.tip) < 0.35) ||
          things.some((f) => /wardrobe|refriger|fridge|book|shelf|cabinet_tall/i.test(f.type) && x > f.x && x < f.x + f.w && y > f.y && y < f.y + f.l));
        solid[j * this.nx + i] = Number(
          (floors && !floors.some((f) => inRoom(f, x, y))) ||
          (level === 0 && (x < t || x > w - t) && y > 0) || (level === 0 && y > l - t) ||
          (level === 0 && y >= 0 && y < t && !(gate && x > gate[0] && x < gate[1])) ||
          stairs.some((r) => inRoom(r, x, y)) ||
          inWall ||
          shut.some(([a, b]) => toSegment([x, y], a, b) < 0.4) ||
          things.some((f) => x > f.x && x < f.x + f.w && y > f.y && y < f.y + f.l));
      }
    }
    this.room = this.distances(solid);
  }

  at(i: number, j: number): P2 { return [(i + 0.5) * CELL, (j + 0.5) * CELL - MARGIN]; }
  cell(p: P2): number | null {
    const i = Math.floor(p[0] / CELL), j = Math.floor((p[1] + MARGIN) / CELL);
    return i < 0 || j < 0 || i >= this.nx || j >= this.ny ? null : j * this.nx + i;
  }
  point(c: number): P2 { return this.at(c % this.nx, Math.floor(c / this.nx)); }
  free(p: P2, clear = BODY): boolean { const c = this.cell(p); return c !== null && this.room[c] >= clear; }

  private distances(solid: Uint8Array): Float32Array {
    const { nx, ny } = this, d = new Float32Array(nx * ny).fill(99);
    for (let k = 0; k < d.length; k++) if (solid[k]) d[k] = 0;
    const relax = (k: number, i: number, j: number, s: number) => {
      for (const [a, b, c] of [[-s, 0, 1], [0, -s, 1], [-s, -s, Math.SQRT2], [s, -s, Math.SQRT2]] as const) {
        const ii = i + a, jj = j + b;
        if (ii >= 0 && jj >= 0 && ii < nx && jj < ny) d[k] = Math.min(d[k], d[jj * nx + ii] + c * CELL);
      }
    };
    for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) relax(j * nx + i, i, j, 1);
    for (let j = ny - 1; j >= 0; j--) for (let i = nx - 1; i >= 0; i--) relax(j * nx + i, i, j, -1);
    return d;
  }

  /** What a person standing at `p` and facing `yaw` sees of a room: long views count, a thing right in front of the eyes costs. */
  view(p: P2, yaw: number, mask: Uint8Array): number {
    let sum = 0;
    for (let r = -4; r <= 4; r++) {
      const a = yaw + r * 0.15, dx = -Math.sin(a) * CELL, dy = Math.cos(a) * CELL;
      let n = 0;
      for (let x = p[0], y = p[1]; n < 34; n++) {
        x += dx; y += dy;
        const c = this.cell([x, y]);
        if (c === null || this.tall[c] || !mask[c]) break;
      }
      sum += n * CELL - (n < 8 ? 9 : 0);
    }
    return sum;
  }

  /** The free cell closest to a place. */
  nearest(p: P2, within = 6): P2 | null {
    let best: P2 | null = null, bd = within;
    for (let k = 0; k < this.room.length; k++) {
      if (this.room[k] < BODY) continue;
      const q = this.point(k), dd = dist(p, q);
      if (dd < bd) { bd = dd; best = q; }
    }
    return best;
  }

  /** Shortest walk that keeps away from walls where it can; null when there is no way through. */
  walk(from: P2, to: P2): P2[] | null {
    // a tight spot between a sofa and a door is passed sideways, as people do
    return this.route(from, to, BODY) || this.route(from, to, 0.5) || this.route(from, to, 0.3);
  }
  private route(from: P2, to: P2, body: number): P2[] | null {
    const a0 = this.free(from) ? from : this.nearest(from), b0 = this.free(to) ? to : this.nearest(to);
    if (!a0 || !b0) return null;
    const s = this.cell(a0)!, e = this.cell(b0)!, { nx } = this;
    const cost = new Map<number, number>([[s, 0]]), prev = new Map<number, number>();
    const heap: [number, number][] = [[0, s]];
    const push = (v: [number, number]) => {
      heap.push(v);
      for (let i = heap.length - 1; i > 0;) { const q = (i - 1) >> 1; if (heap[q][0] <= heap[i][0]) break; [heap[q], heap[i]] = [heap[i], heap[q]]; i = q; }
    };
    const pop = () => {
      const top = heap[0], last = heap.pop()!;
      if (heap.length) {
        heap[0] = last;
        for (let i = 0; ;) {
          let m = i;
          for (const q of [2 * i + 1, 2 * i + 2]) if (q < heap.length && heap[q][0] < heap[m][0]) m = q;
          if (m === i) break;
          [heap[m], heap[i]] = [heap[i], heap[m]]; i = m;
        }
      }
      return top[1];
    };
    const done = new Set<number>();
    while (heap.length) {
      const k = pop();
      if (k === e) break;
      if (done.has(k)) continue;
      done.add(k);
      const i = k % nx;
      for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1]]) {
        const n = k + dy * nx + dx;
        if (i + dx < 0 || i + dx >= nx || n < 0 || n >= this.room.length || this.room[n] < body) continue;
        const g = cost.get(k)! + Math.hypot(dx, dy) * CELL * (1 + Math.max(0, 1.75 - this.room[n]) * 1.5);
        if (g < (cost.get(n) ?? Infinity)) { cost.set(n, g); prev.set(n, k); push([g + dist(this.point(n), b0), n]); }
      }
    }
    if (s !== e && !prev.has(e)) return null;
    const cells: P2[] = [];
    for (let k: number | undefined = e; k !== undefined; k = prev.get(k)) cells.push(this.point(k));
    return this.straighten(cells.reverse());
  }

  clearLine(a: P2, b: P2, clear = BODY): boolean {
    const n = Math.max(1, Math.ceil(dist(a, b) / 0.25));
    for (let i = 0; i <= n; i++) if (!this.free([a[0] + ((b[0] - a[0]) * i) / n, a[1] + ((b[1] - a[1]) * i) / n], clear)) return false;
    return true;
  }
  private straighten(p: P2[]): P2[] {
    const out = [p[0]];
    for (let i = 0; i < p.length - 1;) {
      let j = p.length - 1;
      while (j > i + 1 && !this.clearLine(p[i], p[j], Math.min(1.1, this.room[this.cell(p[i])!], this.room[this.cell(p[j])!]))) j--;
      out.push(p[j]);
      i = j;
    }
    return out;
  }
  get plan() { return this.sc; }
}

/** The climb from a floor to the next one: from the stair door, up every tread, out of the door above. */
export function stairWay(sc: Scene3D, level: number): { below: P2; above: P2; climb: P3[] } | null {
  const st = sc.stairs.find((s) => s.level === level);
  if (!st || !st.steps.length) return null;
  const z0 = sc.levels.find((l) => l.level === level)?.z0 ?? st.z0, z1 = sc.levels.find((l) => l.level === level + 1)?.z0;
  if (z1 === undefined) return null;
  const treads: P3[] = [
    ...st.steps.map((s) => ({ x: (s[0] + s[2]) / 2, y: (s[1] + s[3]) / 2, z: s[4] })),
    ...(st.landing ? [{ x: (st.landing[0] + st.landing[2]) / 2, y: (st.landing[1] + st.landing[3]) / 2, z: st.landing[4] }] : []),
    ...(st.wedges || []).map((w) => ({ x: w.poly.reduce((a, p) => a + p[0], 0) / w.poly.length, y: w.poly.reduce((a, p) => a + p[1], 0) / w.poly.length, z: w.z })),
  ].sort((a, b) => a.z - b.z);
  const way = (lv: number, foot: P3): { door: P2; out: P2 } | null => {
    const rooms = sc.rooms.filter((r) => r.level === lv && r.category === 'stair');
    let best: { door: P2; out: P2 } | null = null, bd = Infinity;
    for (const o of sc.openings) {
      if (o.level !== lv || o.kind !== 'door') continue;
      const [a, b] = openingLine(o), m: P2 = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], len = dist(a, b) || 1;
      const n: P2 = [-(b[1] - a[1]) / len, (b[0] - a[0]) / len];
      for (const s of [1, -1]) {
        const inn: P2 = [m[0] - n[0] * s, m[1] - n[1] * s], out: P2 = [m[0] + n[0] * s * 1.9, m[1] + n[1] * s * 1.9];
        if (!rooms.some((r) => inRoom(r, ...inn)) || rooms.some((r) => inRoom(r, ...out))) continue;
        const d = dist(m, [foot.x, foot.y]);
        if (d < bd) { bd = d; best = { door: m, out }; }
      }
    }
    return best;
  };
  const lo = way(level, treads[0]), hi = way(level + 1, treads[treads.length - 1]);
  if (!lo || !hi) return null;
  // treads run up to the middle of the walls: a person walks a foot inside them
  const box = sc.rooms.find((r) => r.level === level && r.category === 'stair' && inRoom(r, (treads[0].x + treads[treads.length - 1].x) / 2, treads[0].y)) || sc.rooms.find((r) => r.level === level && r.category === 'stair');
  if (box) for (const t of treads) { t.x = Math.max(box.x0 + 1.1, Math.min(box.x1 - 1.1, t.x)); t.y = Math.max(box.y0 + 1.1, Math.min(box.y1 - 1.1, t.y)); }
  return { below: lo.out, above: hi.out, climb: [{ x: lo.door[0], y: lo.door[1], z: z0 }, ...treads, { x: hi.door[0], y: hi.door[1], z: z1 }, { x: hi.out[0], y: hi.out[1], z: z1 }] };
}

const feet = (v: number) => { const n = Math.round(v * 12); return n % 12 ? `${Math.floor(n / 12)}'-${n % 12}"` : `${n / 12}'`; };
export const sayRoom = (name: string) => name.charAt(0) + name.slice(1).toLowerCase().replace(/\btv\b/g, 'TV');
export const roomLabel = (r: Room) => sayRoom(r.name.replace(/^TV /, 'TV ')).replace(/^Tv /, 'TV ');
export const roomSize = (r: Room) => `${feet(r.x1 - r.x0)} x ${feet(r.y1 - r.y0)}`;

/** The best place to stand in a room: well inside, clear of the furniture, with the longest view across it. */
export function standIn(g: FloorGrid, r: Room, from?: P2): { at: P2; yaw: number; sweep: number } | null {
  const mask = new Uint8Array(g.room.length);
  const doors = g.plan.openings.filter((o) => o.level === g.level && o.kind === 'door').map(openingLine);
  const free: number[] = [];
  for (let k = 0; k < g.room.length; k++) {
    if (!inRoom(r, ...g.point(k))) continue;
    mask[k] = 1;
    if (g.room[k] >= BODY) free.push(k);
  }
  // not in a doorway, where the frame fills half the picture; every second cell each way is close enough
  const clear = free.filter((k) => (k % g.nx) % 2 === 0 && Math.floor(k / g.nx) % 2 === 0 && !doors.some(([a, b]) => toSegment(g.point(k), a, b) < 1.9));
  const spots = clear.length ? clear : free;
  let best: { at: P2; yaw: number; sweep: number } | null = null, bs = -Infinity;
  for (const k of spots) {
    const p = g.point(k), near = from ? dist(p, from) * 0.25 : 0;
    for (let h = 0; h < 16; h++) {
      const yaw = (h * Math.PI) / 8, v = g.view(p, yaw, mask) - near + Math.min(1.6, g.room[k]) * 2;
      if (v > bs) { bs = v; best = { at: p, yaw, sweep: 0.4 }; }
    }
  }
  return best;
}

const RANK: Record<string, number> = { lounge: 0, drawing: 1, dining: 2, kitchen: 3, dirty_kitchen: 4, bedroom: 5 };
const rank = (r: Room) => RANK[r.category || ''] ?? (r.enclosed === false ? 8 : 6);

export type Shot =
  | { kind: 'walk'; pts: P3[]; len: number; stop: number }
  | { kind: 'look'; stop: number; sec: number }
  | { kind: 'outside'; view: 'arrive' | 'leave'; stop: number; sec: number };

export interface TourPlan { stops: TourStop[]; shots: Shot[]; grids: FloorGrid[] }

const length3 = (p: P3[]) => p.slice(1).reduce((s, q, i) => s + Math.hypot(q.x - p[i].x, q.y - p[i].y, q.z - p[i].z), 0);

export function planTour(sc: Scene3D): TourPlan {
  const grids = sc.levels.map((l) => new FloorGrid(sc, l.level));
  const z = (lv: number) => sc.levels.find((l) => l.level === lv)?.z0 ?? 0;
  const { gate } = sc.boundary;
  const gx = gate ? (gate[0] + gate[1]) / 2 : sc.plot.w / 2;
  const front: TourStop = { name: 'The house from the street', level: 0, size: `${feet(sc.plot.w)} x ${feet(sc.plot.l)} plot`, at: { x: gx, y: -10, z: 0 }, yaw: 0, sweep: 0, outside: true };
  const stops: TourStop[] = [front];
  const shots: Shot[] = [{ kind: 'outside', view: 'arrive', stop: 0, sec: 7 }];
  let here: P2 = [gx, 2];
  sc.levels.forEach((lv, li) => {
    const g = grids[li];
    const h = z(lv.level);
    let todo = sc.rooms.filter((r) => r.level === lv.level && r.category !== 'stair' && r.category !== 'porch' && !SKIP.test(r.name) &&
      (r.enclosed !== false || lv.level > 0) && (r.x1 - r.x0) * (r.y1 - r.y0) > 45);
    if (lv.roof) {
      // on the roof: the rooms, and the largest terrace
      const open = todo.filter((r) => r.enclosed === false).sort((a, b) => (b.x1 - b.x0) * (b.y1 - b.y0) - (a.x1 - a.x0) * (a.y1 - a.y0));
      todo = [...todo.filter((r) => r.enclosed !== false), ...open.slice(0, 1)];
    }
    let lead: P3[] = [];
    if (li > 0) {
      const up = stairWay(sc, sc.levels[li - 1].level);
      const to = up && grids[li - 1].walk(here, up.below);
      if (!up || !to) return;                              // no way up: this floor is not walked
      lead = [...to.map(([x, y]) => ({ x, y, z: z(sc.levels[li - 1].level) })), ...up.climb];
      if (!todo.length) return;
      here = up.above;
    }
    while (todo.length) {
      let pick: { r: Room; stand: NonNullable<ReturnType<typeof standIn>>; way: P2[]; score: number } | null = null;
      for (const r of [...todo]) {
        const stand = standIn(g, r, here), way = stand && g.walk(here, stand.at);
        if (!stand || !way) { todo = todo.filter((q) => q !== r); continue; }
        const d = way.slice(1).reduce((s, q, i) => s + dist(q, way[i]), 0);
        const score = d + rank(r) * 9;
        if (!pick || score < pick.score) pick = { r, stand, way, score };
      }
      if (!pick) break;
      const { r, stand, way } = pick;
      const pts = [...lead, ...way.map(([x, y]) => ({ x, y, z: h }))];
      lead = [];
      stops.push({ name: roomLabel(r), level: lv.level, size: roomSize(r), at: { x: stand.at[0], y: stand.at[1], z: h }, yaw: stand.yaw, sweep: stand.sweep });
      shots.push({ kind: 'walk', pts, len: length3(pts), stop: stops.length - 1 }, { kind: 'look', stop: stops.length - 1, sec: 5 });
      here = way[way.length - 1];
      todo = todo.filter((q) => q !== r);
    }
  });
  stops.push({ ...front, name: 'The whole house' });
  shots.push({ kind: 'outside', view: 'leave', stop: stops.length - 1, sec: 9 });
  return { stops, shots, grids };
}

const PACE = 4.6;        // ft per second, an easy walk
const FADE = 0.45;       // s, each way, when the camera changes place without walking
const EYE = 5.25;

/** Plays a plan: give it the seconds that passed, get the camera back. */
export class TourPlayer {
  shot = 0;
  t = 0;
  playing = true;
  speed = 1;
  ended = false;
  private yaw = 0;
  private pitch = 0;
  private fade = 1;
  private jump: number | null = null;

  constructor(readonly plan: TourPlan) {}

  get stop(): number { return this.plan.shots[this.shot].stop; }
  private seconds(s: Shot) { return s.kind === 'walk' ? Math.max(0.6, s.len / PACE) : s.sec; }
  /** 0 to 1 over the whole tour. */
  get progress(): number {
    const all = this.plan.shots.map((s) => this.seconds(s)), sum = all.reduce((a, b) => a + b, 0);
    return Math.min(1, (all.slice(0, this.shot).reduce((a, b) => a + b, 0) + this.t) / sum);
  }

  /** Goes to a stop with a short fade: no flying through walls. */
  seek(stop: number): void {
    const n = this.plan.stops.length;
    const to = Math.max(0, Math.min(n - 1, stop));
    this.jump = this.plan.shots.findIndex((s) => s.stop === to && s.kind !== 'walk');
    this.ended = false;
    this.playing = true;
  }

  /** `out` = the camera is outside, on a path the viewer draws itself: `view` and how far along it (0 to 1). */
  step(dt: number): { pose?: Pose; out?: { view: 'arrive' | 'leave'; k: number }; dark: number; stop: number; level: number } {
    if (this.jump !== null) {
      this.fade = Math.max(0, this.fade - dt / FADE);
      if (this.fade === 0) { this.shot = this.jump; this.t = 0; this.jump = null; this.aim(); }
    } else {
      const s = this.plan.shots[this.shot], next = this.plan.shots[this.shot + 1], end = this.seconds(s);
      if (this.playing && !this.ended) this.t = Math.min(end, this.t + dt * this.speed);
      // in and out of the house the picture goes dark for a moment
      const cut = Boolean(next) && (s.kind === 'outside') !== (next.kind === 'outside');
      const leaving = cut && this.t > end - FADE;
      this.fade = Math.max(0, Math.min(1, this.fade + (leaving ? -1 : 1) * (dt / FADE)));
      if (this.t >= end && (!cut || this.fade === 0)) {
        if (next) { this.shot += 1; this.t = 0; if (cut) this.aim(); } else { this.ended = true; this.playing = false; }
      }
    }
    const s = this.plan.shots[this.shot], stop = this.plan.stops[s.stop];
    const base = { dark: 1 - this.fade, stop: s.stop, level: stop.level };
    if (s.kind === 'outside') return { ...base, out: { view: s.view, k: this.t / s.sec } };
    const { at, want, tilt } = this.where(s);
    const k = 1 - Math.exp(-dt * this.speed * 3.2);
    if (this.playing || this.jump !== null) { this.yaw += turn(this.yaw, want) * k; this.pitch += (tilt - this.pitch) * k; }
    return { ...base, pose: { ...at, z: at.z + EYE, yaw: this.yaw, pitch: this.pitch } };
  }

  /** A person looks round while the tour is paused. */
  look(dyaw: number, dpitch: number): void {
    this.yaw += dyaw;
    this.pitch = Math.max(-1.1, Math.min(1.1, this.pitch + dpitch));
  }

  private aim(): void {
    const s = this.plan.shots[this.shot];
    if (s.kind === 'outside') return;
    const w = this.where(s);
    this.yaw = w.want;
    this.pitch = w.tilt;
  }

  private along(pts: P3[], d: number): P3 {
    let left = d;
    for (let i = 1; i < pts.length; i++) {
      const a = pts[i - 1], b = pts[i], len = Math.hypot(b.x - a.x, b.y - a.y, b.z - a.z);
      if (left <= len || i === pts.length - 1) {
        const k = len ? Math.min(1, left / len) : 1;
        return { x: a.x + (b.x - a.x) * k, y: a.y + (b.y - a.y) * k, z: a.z + (b.z - a.z) * k };
      }
      left -= len;
    }
    return pts[pts.length - 1];
  }

  private where(s: Shot): { at: P3; want: number; tilt: number } {
    const stop = this.plan.stops[s.stop];
    if (s.kind === 'look') {
      const k = s.sec ? this.t / s.sec : 0;
      return { at: stop.at, want: stop.yaw + Math.sin(k * Math.PI * 2) * stop.sweep, tilt: -0.1 };
    }
    if (s.kind !== 'walk') return { at: stop.at, want: stop.yaw, tilt: 0 };
    const k = Math.min(1, this.t / this.seconds(s));
    const soft = s.len > 8 ? (k * s.len < 3 ? ease(Math.min(1, (k * s.len) / 6)) * 6 : k * s.len > s.len - 3 ? s.len - ease(Math.min(1, (s.len - k * s.len) / 6)) * 6 : k * s.len) : ease(k) * s.len;
    const d = Math.max(0, Math.min(s.len, soft));
    const at = this.along(s.pts, d), ahead = this.along(s.pts, Math.min(s.len, d + 3.5));
    const run = Math.hypot(ahead.x - at.x, ahead.y - at.y);
    const near = s.len - d < 4;        // the last steps already turn to the room
    return { at, want: near || run < 0.3 ? stop.yaw : yawTo([at.x, at.y], [ahead.x, ahead.y]), tilt: run > 0.3 ? Math.max(-0.35, Math.min(0.3, Math.atan2(ahead.z - at.z, run) * 0.55)) - 0.04 : -0.08 };
  }
}
