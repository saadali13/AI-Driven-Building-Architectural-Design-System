import { describe, expect, it } from 'vitest';
import { buildLiveBriefChips, commercialType } from '../features/homeowner/liveBriefChips';

describe('commercial briefs', () => {
  it('recognises plaza, school and restaurant like the server', () => {
    expect(commercialType('commercial plaza G+3 on 1 kanal')).toBe('Shops + offices plaza');
    expect(commercialType('school building 2 kanal')).toBe('School');
    expect(commercialType('restaurant on 10 marla')).toBe('Restaurant');
    expect(commercialType('house with a shop in front, 3 bedrooms')).toBeNull();
  });

  it('shows the building type and drops house-only chips', () => {
    const { chips } = buildLiveBriefChips('school building on 2 kanal plot 90x100, 2 storey, Islamabad', null);
    const ids = chips.map((c) => c.id);
    expect(ids).toContain('building');
    expect(ids).not.toContain('bedrooms');
    expect(chips.find((c) => c.id === 'building')?.value).toBe('School');
  });
});
