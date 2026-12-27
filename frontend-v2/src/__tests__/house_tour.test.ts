import { describe, expect, it } from 'vitest';
import type { Scene3D } from '../components/architectural/House3DViewer';
import { FloorGrid, TourPlayer, inPoly, planTour, type P2 } from '../components/architectural/houseTour';
import raw from './fixtures/scene_two_storey.json';

const sc = raw as unknown as Scene3D;
const plan = planTour(sc);
const inWall = (level: number, x: number, y: number) =>
  sc.walls.some((w) => w.level === level && inPoly(w.outer as P2[], x, y) && !w.holes.some((h) => inPoly(h as P2[], x, y)));

describe('guided tour of a two storey house', () => {
  it('stops in every living room, bedroom and kitchen, on both floors and the roof', () => {
    const names = plan.stops.map((s) => `${s.name} ${s.level}`);
    for (const n of ['TV lounge 0', 'Drawing room 0', 'Kitchen 0', 'Bedroom 1 0', 'Bedroom 2 0', 'Upper lounge 1', 'Bedroom 3 1', 'Bedroom 4 1', 'Roof terrace 2']) expect(names).toContain(n);
    expect(plan.stops[0].outside).toBe(true);
    expect(plan.stops.at(-1)?.outside).toBe(true);
  });

  it('never walks through a wall or a piece of furniture, and never jumps', () => {
    let from = null as null | { x: number; y: number; z: number };
    for (const s of plan.shots) {
      if (s.kind !== 'walk') continue;
      if (from) expect(Math.hypot(s.pts[0].x - from.x, s.pts[0].y - from.y, s.pts[0].z - from.z)).toBeLessThan(0.8);
      from = s.pts[s.pts.length - 1];
      for (let i = 1; i < s.pts.length; i++) {
        const a = s.pts[i - 1], b = s.pts[i];
        if (Math.abs(a.z - b.z) > 0.01) continue;             // on the stairs
        const level = sc.levels.filter((l) => l.z0 <= a.z + 0.1).at(-1)!.level;
        for (let k = 0; k <= 20; k++) {
          const x = a.x + ((b.x - a.x) * k) / 20, y = a.y + ((b.y - a.y) * k) / 20;
          expect(inWall(level, x, y), `${plan.stops[s.stop].name} at ${x.toFixed(1)}, ${y.toFixed(1)}`).toBe(false);
          expect(sc.furniture.some((f) => f.level === level && x > f.x + 0.1 && x < f.x + f.w - 0.1 && y > f.y + 0.1 && y < f.y + f.l - 0.1)).toBe(false);
        }
      }
    }
  });

  it('plays smoothly to the end, pauses, and goes to a chosen room', () => {
    const p = new TourPlayer(plan);
    let last = null as null | { x: number; y: number; z: number }, wasDark = 1, sec = 0;
    while (!p.ended && sec < 600) {
      const f = p.step(1 / 30);
      sec += 1 / 30;
      if (f.pose && last && f.dark < 0.95 && wasDark < 0.95) expect(Math.hypot(f.pose.x - last.x, f.pose.y - last.y, f.pose.z - last.z)).toBeLessThan(0.9);
      last = f.pose ?? null;
      wasDark = f.dark;
    }
    expect(p.ended).toBe(true);
    expect(sec).toBeLessThan(240);
    const bed = plan.stops.findIndex((s) => s.name === 'Bedroom 3');
    p.seek(bed);
    for (let i = 0; i < 40; i++) p.step(1 / 30);
    expect(p.stop).toBe(bed);
    p.playing = false;
    const a = p.step(1 / 30).pose!, b = p.step(1).pose!;
    expect([b.x, b.y, b.yaw]).toEqual([a.x, a.y, a.yaw]);
    p.look(0.3, 0);
    expect(p.step(0.1).pose!.yaw).toBeCloseTo(b.yaw + 0.3);
  });

  it('a click behind a wall is reached through the door', () => {
    const g = new FloorGrid(sc, 0), way = g.walk([14, 40], [12, 47])!;
    expect(way.length).toBeGreaterThan(2);
    for (let i = 1; i < way.length; i++) expect(g.clearLine(way[i - 1], way[i], 0.3)).toBe(true);
    expect(g.walk([14, 40], [-40, 200])).toBeNull();
  });
});
