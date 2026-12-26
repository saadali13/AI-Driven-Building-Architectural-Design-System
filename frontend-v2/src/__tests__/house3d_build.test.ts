import { describe, it, expect } from 'vitest';
import { buildHouse, Scene3D } from '../components/architectural/House3DViewer';

describe('buildHouse (F2)', () => {
  it('builds merged slabs without stepped per-slab roofs, adds top outline roof + mumty tank/rail', () => {
    const mockScene: Scene3D = {
      plot: { w: 35, l: 65 },
      palette: {
        wall_base: '#EAE4D7',
        wall_upper: '#EAE4D7',
        roof_type: 'sloped',
        tile: '#9E4B33',
        parapet: '#CBD5E1',
      },
      heights: { plinth: 1.5, ftf: 10, slab: 0.5, parapet: 3, mumty: 8.5 },
      storeys: 2,
      levels: [
        { level: 0, z0: 1.5, wall_h: 9.5, roof: false, label: 'Ground floor' },
        { level: 1, z0: 11.5, wall_h: 9.5, roof: false, label: 'First floor' },
        { level: 2, z0: 21.5, wall_h: 8.5, roof: true, label: 'Roof' },
      ],
      walls: [],
      openings: [],
      leaves: [],
      floors: [
        { level: 1, x0: 2, y0: 2, x1: 12, y1: 10, z: 11.5, finish: 'terrace_tile', room: 'Terrace' },
      ],
      slabs: [
        // 3 slabs on ground floor, 2 on first floor, 1 on mumty
        { level: 0, x0: 2, y0: 10, x1: 15, y1: 30, z: 11.0, t: 0.5 },
        { level: 0, x0: 15, y0: 10, x1: 30, y1: 30, z: 11.0, t: 0.5 },
        { level: 0, x0: 2, y0: 30, x1: 30, y1: 50, z: 11.0, t: 0.5 },
        { level: 1, x0: 2, y0: 15, x1: 18, y1: 45, z: 21.0, t: 0.5 },
        { level: 1, x0: 18, y0: 15, x1: 30, y1: 45, z: 21.0, t: 0.5 },
        { level: 2, x0: 10, y0: 20, x1: 18, y1: 30, z: 30.0, t: 0.5 },
      ],
      stairs: [],
      parapets: [],
      columns: [],
      furniture: [],
      site: [
        { kind: 'lawn', x0: 2, y0: 2, x1: 14, y1: 10, name: 'Front Lawn' },
      ],
      rooms: [],
      boundary: { h_front: 5, h: 7, t: 0.75, gate: [10, 22] },
    };

    const built = buildHouse(mockScene);
    // Level 0 ceiling has only its 3 slabs (no pitched roof cap)
    expect(built.ceilings[0].children.length).toBe(3);
    // Level 1 (Spanish top main terrace) has 2 slabs + 1 sloped eave band group; the tank comes from the engine (scene.tank)
    expect(built.ceilings[1].children.length).toBe(3);
    // Level 2 (mumty) ceiling has 1 slab + 1 hip roof group (with overhang + ridge cap)
    expect(built.ceilings[2].children.length).toBe(2);

    // the engine's tank, spiral stair and terrace roof are drawn; a door in an outside wall can be hidden for walking
    const full = buildHouse({
      ...mockScene,
      tank: { x0: 5, y0: 30, x1: 8.8, y1: 33.8, z0: 26.5, z1: 30.5, stand: true, base: 21.5 },
      spiral: { x: 20, y: 28, r: 2.25, side: 'right', z0: 21.5, z1: 26.5 },
      covers: [{ level: 1, x0: 2, y0: 45, x1: 12, y1: 52, z0: 11.5, z: 19.9, t: 0.45, posts: [[2.4, 51.6]] }],
      leaves: [{ level: 0, z0: 1.5, hinge: [5, 10], tip: [8, 10], h: 7, ext: true } as never],
    });
    expect(full.ceilings[2].children.length).toBeGreaterThan(20);
    expect(full.ceilings[1].children.length).toBe(6);
    expect(full.extLeaves).toHaveLength(1);
  });
});
