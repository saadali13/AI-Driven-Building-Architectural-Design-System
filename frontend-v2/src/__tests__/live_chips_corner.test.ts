import { describe, it, expect } from 'vitest';
import { buildLiveBriefChips } from '../features/homeowner/liveBriefChips';

describe('live brief chips: corner plot', () => {
  it('a corner plot is not reported as missing facing', () => {
    const { chips } = buildLiveBriefChips('10 marla house 35x65, 2 storey, 4 bedrooms, corner plot', null as any);
    const f = chips.find((c) => c.id === 'facing')!;
    expect(f.status).toBe('found');
    expect(f.value).toBe('Corner plot');
    expect(f.label).toBe('Facing / corner');
  });

  it('facing and corner together', () => {
    const { chips } = buildLiveBriefChips('10 marla north facing corner plot house', null as any);
    expect(chips.find((c: { id: string }) => c.id === 'facing')!.value).toBe('North facing, corner plot');
  });

  it('no corner, no facing: still missing', () => {
    const { chips } = buildLiveBriefChips('10 marla house 35x65, 4 bedrooms', null as any);
    expect(chips.find((c: { id: string }) => c.id === 'facing')!.status).toBe('missing');
  });
});
