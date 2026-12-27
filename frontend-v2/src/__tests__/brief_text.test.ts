import { describe, expect, it } from 'vitest';
import { bedsByFloor, getCity, getCount, getPlot, getStyle, hasRoom, setCity, setCount, setPlot, setStyle, toggleRoom, PLOTS, STYLES, ROOMS, CITIES } from '../features/homeowner/briefText';
import { buildLiveBriefChips } from '../features/homeowner/liveBriefChips';

const T = '10 marla house 35x65, 2 storey, 4 bedrooms, drawing room, TV lounge, kitchen, car porch, modern style, DHA Islamabad';

describe('brief text pickers', () => {
  it('read their state from the text', () => {
    expect(getPlot(T)?.id).toBe('10_marla');
    expect(getCount(T, 'storeys')).toBe(2);
    expect(getCount(T, 'bedrooms')).toBe(4);
    expect(getCount(T, 'cars')).toBe(1);
    expect(getStyle(T)?.id).toBe('boxframe');
    expect(getCity(T)?.id).toBe('dha-isb');
    expect(hasRoom(T, 'dining')).toBe(false);
  });

  it('change only the matching words', () => {
    expect(setPlot(T, PLOTS[1])).toBe(T.replace('10 marla house 35x65', '5 marla house 25x45'));
    expect(setCount(T, 'bedrooms', 5)).toBe(T.replace('4 bedrooms', '5 bedrooms'));
    expect(setCount(T, 'cars', 2)).toBe(T.replace('car porch', '2-car porch'));
    expect(setStyle(T, 'spanish')).toBe(T.replace('modern style', 'Spanish villa style'));
    expect(setCity(T, 'lda')).toBe(T.replace('DHA Islamabad', 'LDA Lahore'));
    expect(setCity(T, '')).toBe(T.replace(', DHA Islamabad', ''));
  });

  it('build a brief from nothing, and every pick reads back', () => {
    let t = setPlot('', PLOTS[4]);
    expect(t).toBe('10 marla house 35x65');
    t = setCount(setCount(t, 'storeys', 2), 'bedrooms', 1);
    expect(t).toBe('10 marla house 35x65, 2 storey, 1 bedroom');
    for (const s of STYLES) expect(getStyle(setStyle(t, s.id))?.id).toBe(s.id);
    for (const a of STYLES) for (const b of STYLES) expect(getStyle(setStyle(setStyle(t, a.id), b.id))?.id).toBe(b.id);
    for (const c of CITIES) expect(getCity(setCity(t, c.id))?.id).toBe(c.id);
    for (const p of PLOTS) expect(getPlot(setPlot(t, p))?.id).toBe(p.id);
  });

  it('switch a room on and off without leaving stray commas', () => {
    for (const r of ROOMS) {
      const on = toggleRoom('5 marla house 25x45, 2 storey', r.id);
      expect(hasRoom(on, r.id)).toBe(true);
      expect(toggleRoom(on, r.id)).toBe('5 marla house 25x45, 2 storey');
    }
    expect(toggleRoom(T, 'lounge')).toBe(T.replace('TV lounge, ', ''));
  });

  it('take custom sizes and leave beds set floor by floor alone', () => {
    const c = setPlot(T, { w: 41, l: 66 });
    expect(c).toContain('41x66');
    expect(c).not.toContain('35x65');
    expect(getPlot(c)?.id).toBe('custom');
    expect(bedsByFloor('5 marla, 1 ground bedroom, 2 first floor bedrooms')).toBe(true);
    expect(bedsByFloor(T)).toBe(false);
  });

  it('never shows a bath count the person did not write', () => {
    const chips = buildLiveBriefChips(T, { checklist: ['1 bath', '4 bedrooms'], understood_as: 'house with 1 bath' }).chips;
    expect(chips.find((c) => c.id === 'baths')?.status).toBe('missing');
    expect(buildLiveBriefChips(`${T}, attached baths`, null).chips.find((c) => c.id === 'baths')?.value).toBe('4 attached baths');
  });
});
