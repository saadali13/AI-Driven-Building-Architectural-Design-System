import { describe, it, expect } from 'vitest';
import * as THREE from 'three';
import { buildHouse, Scene3D } from '../components/architectural/House3DViewer';

const base = (): Scene3D => ({
  plot: { w: 35, l: 65 },
  palette: { wall_base: '#EAE4D7', wall_upper: '#EAE4D7', roof_type: 'sloped', tile: '#9E4B33', parapet: '#CBD5E1' },
  heights: { plinth: 1.5, ftf: 10, slab: 0.5, parapet: 3, mumty: 8.5 },
  storeys: 2,
  levels: [
    { level: 0, z0: 1.5, wall_h: 9.5, roof: false, label: 'Ground floor' },
    { level: 1, z0: 11.5, wall_h: 9.5, roof: false, label: 'First floor' },
    { level: 2, z0: 21.5, wall_h: 8.5, roof: true, label: 'Roof' },
  ],
  walls: [], openings: [], leaves: [], floors: [],
  slabs: [
    { level: 0, x0: 2, y0: 10, x1: 30, y1: 50, z: 11.0, t: 0.5 },
    // L-shaped first-floor roof: the right part is shorter (open terrace behind it)
    { level: 1, x0: 2, y0: 15, x1: 18, y1: 45, z: 21.0, t: 0.5 },
    { level: 1, x0: 18, y0: 15, x1: 30, y1: 30, z: 21.0, t: 0.5 },
    // stair mumty and a separate roof room, far apart
    { level: 2, x0: 4, y0: 20, x1: 12, y1: 32, z: 30.0, t: 0.5 },
    { level: 2, x0: 20, y0: 18, x1: 28, y1: 26, z: 30.0, t: 0.5 },
  ],
  stairs: [], parapets: [], columns: [], furniture: [], site: [], rooms: [],
  boundary: { h_front: 5, h: 7, t: 0.75, gate: [10, 22] },
  front: {
    style: 'spanish',
    boxes: [
      { kind: 'band', x0: 2, y0: 14.5, x1: 30, y1: 15, z0: 20.6, z1: 21.2, color: '#C46A3A' },   // first-floor roof band
      { kind: 'boundary_wall', x0: 0, y0: 0, x1: 35, y1: 0.75, z0: 0, z1: 5, color: '#EEE' },
    ],
    trees: [],
  },
});

describe('3D roofs follow the plan (12 Dec)', () => {
  it('each mumty / roof room gets its own small hip roof, not one roof over both', () => {
    const built = buildHouse(base());
    const hips = built.ceilings[2].children.filter((c) => c instanceof THREE.Group);
    expect(hips.length).toBe(2);
    for (const h of hips) {
      const box = new THREE.Box3().setFromObject(h);
      expect(box.max.x - box.min.x).toBeLessThan(8 + 2 * 0.9 + 0.2);
    }
  });

  it('the eave band runs only along the outer edges (none across the open terrace)', () => {
    const built = buildHouse(base());
    const eave = built.ceilings[1].children.find((c) => c instanceof THREE.Group) as THREE.Group;
    const bands = eave.children.filter((c) => c.name === 'eave-band');
    expect(bands.length).toBe(7);
    // nothing sits over the open terrace (x 18-30, y 30-45)
    for (const b of bands) {
      const at = new THREE.Box3().setFromObject(b).getCenter(new THREE.Vector3());
      const x = at.x, y = -at.z;
      expect(x > 20 && x < 29 && y > 32 && y < 44).toBe(false);
    }
  });

  it('a facade band at the first-floor roof hides with that roof in the cut-away view', () => {
    const built = buildHouse(base());
    const inCeil1 = new THREE.Box3().setFromObject(built.ceilings[1]);
    expect(inCeil1.min.z).toBeLessThanOrEqual(-14.4);           // the band (y 14.5-15) is in ceilings[1]
    const rootMeshes = built.root.children.filter((c) => c instanceof THREE.Mesh) as THREE.Mesh[];
    expect(rootMeshes.some((m) => new THREE.Box3().setFromObject(m).min.y > 20)).toBe(false);
  });
});

describe('corner plot view', () => {
  it('looks from the road junction, whichever side the link road is on', async () => {
    const { homeView, linkSide } = await import('../components/architectural/House3DViewer');
    const roads = [{ side: 'front' as const, kind: 'main' as const, width_ft: 40 }, { side: 'left' as const, kind: 'link' as const, width_ft: 30 }];
    expect(linkSide({ site_context: { corner: true, roads } })).toBe('left');
    expect(linkSide({ site_context: { corner: false, roads } })).toBeUndefined();
    expect(homeView(35, 65, 1.6, 'corner', 'left').pos.x).toBeLessThan(0);
    expect(homeView(35, 65, 1.6, 'corner').pos.x).toBeGreaterThan(35);
  });
});
