import { describe, expect, it } from 'vitest';
import { build } from '../seo/prerender';
import { rulesFor } from '../seo/SearchPages';
import { PUBLIC_PAGES, SIZE_PAGES, crore, pageMeta } from '../seo/pages';

describe('pages for search engines', () => {
  const pages = build();

  it('every public page has its own title and description of a sensible length', () => {
    expect(new Set(PUBLIC_PAGES.map((p) => p.title)).size).toBe(PUBLIC_PAGES.length);
    expect(new Set(PUBLIC_PAGES.map((p) => p.description)).size).toBe(PUBLIC_PAGES.length);
    for (const p of PUBLIC_PAGES) {
      expect(p.title.length, p.path).toBeLessThanOrEqual(65);
      expect(p.description.length, p.path).toBeLessThanOrEqual(185);
    }
  });

  it('writes one heading per page and the real rooms and cost of a size page', () => {
    for (const p of pages) expect(p.html.match(/<h1/g), p.meta.path).toHaveLength(1);
    const ten = pages.find((p) => p.meta.path === '/house-design/10-marla')!;
    expect(ten.html).toContain('Drawing Room');
    expect(ten.html).toContain(crore(SIZE_PAGES.find((s) => s.slug === '10-marla')!.houses[0].cost.total));
  });

  it('answers the common searches with a page of its own, linked from the others', () => {
    for (const path of ['/house-map', '/3d-house-design', '/corner-house-design', '/single-storey-house-design', '/house-design/3-marla', '/house-design/12-marla']) {
      const page = pages.find((p) => p.meta.path === path)!;
      expect(page.html.length, path).toBeGreaterThan(4000);
      expect(page.images.length, path).toBeGreaterThan(0);
      expect(pages.find((p) => p.meta.path === '/house-design')!.html, path).toContain(`href="${path}"`);
    }
    expect(pages.find((p) => p.meta.path === '/single-storey-house-design')!.html).not.toContain('First floor');
  });

  it('keeps private and unknown addresses out of search', () => {
    for (const p of ['/app/homeowner', '/admin', '/reset-password', '/no-such-page']) expect(pageMeta(p).index, p).toBe(false);
    expect(pageMeta('/gallery/').index).not.toBe(false);
  });

  it('picks the printed setback row for the plot', () => {
    const ten = rulesFor(10, 35, 65);
    expect(ten.find((r) => r.authority === 'LDA Lahore')).toMatchObject({ front: 10, rear: 7, side: 5, coverage: 70 });
    expect(ten.find((r) => r.authority === 'DHA Lahore')).toMatchObject({ front: 10.75, height: 39 });
    expect(ten.find((r) => r.authority.startsWith('DHA Isl'))).toMatchObject({ front: 10, rear: 3, coverage: 70 });
    expect(rulesFor(40, 75, 120).find((r) => r.authority === 'DHA Lahore')).toMatchObject({ front: 20.75 });
  });
});
