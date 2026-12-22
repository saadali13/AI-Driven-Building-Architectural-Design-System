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
    // Level 1 (Spanish top main terrace) has 2 slabs + 1 sloped eave band group + 2 water tank meshes (stand + tank)
    expect(built.ceilings[1].children.length).toBe(5);
    // Level 2 (mumty) ceiling has 1 slab + 1 hip roof group (with overhang + ridge cap)
    expect(built.ceilings[2].children.length).toBe(2);
  });
});
