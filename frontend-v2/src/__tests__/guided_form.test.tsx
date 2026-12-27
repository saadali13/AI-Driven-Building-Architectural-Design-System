import React from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import { GuidedFormMethod } from '../features/homeowner/GuidedFormMethod';
import { apiService } from '../services/apiService';
import { CITY_OPTIONS, getCity, getCount, getFacing, getPlot, getSetbacks, getStyle, hasRoom, isCorner, nextStep, setCorner, setFacing, setSetbacks, toggleRoom } from '../features/homeowner/briefText';

const click = (name: string | RegExp) => fireEvent.click(screen.getByRole('button', { name }));
const brief = () => screen.getByTestId('form-brief').textContent || '';

describe('guided form', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.spyOn(apiService, 'readBrief').mockResolvedValue({});
  });
  afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.useRealTimers(); });

  it('writes a brief the page reads back the same way', () => {
    render(<GuidedFormMethod onCompilePrompt={() => {}} />);
    click(/^10 Marla, 35/);
    click('North');
    click(/Corner plot/);
    click(/Next/);
    expect((screen.getByRole('button', { name: /Next/ }) as HTMLButtonElement).disabled).toBe(true); // no society yet
    click('DHA Multan');
    click(/Next/);
    click(/Next/);
    click('More bedrooms');
    click('More on the ground floor');
    click('Prayer room');
    const t = brief();
    expect(getPlot(t)?.id).toBe('10_marla');
    expect(getCity(t)?.id).toBe('dha-mul');
    expect(getFacing(t)).toBe('North');
    expect(isCorner(t)).toBe(true);
    expect(getCount(t, 'bedrooms')).toBe(5);
    expect(t).toContain('5 bedrooms (1 on the ground floor)');
    expect(hasRoom(t, 'prayer') && hasRoom(t, 'dining')).toBe(true);
    expect(getStyle(t)?.id).toBe('boxframe');
  });

  it('is still filled in after the page is opened again', () => {
    const first = render(<GuidedFormMethod onCompilePrompt={() => {}} />);
    click(/^1 Kanal/);
    click(/Next/);
    click('KDA / SBCA Karachi');
    const said = brief();
    first.unmount();
    render(<GuidedFormMethod onCompilePrompt={() => {}} />);
    expect(brief()).toBe(said);
    expect(screen.getByText('Step 2 of 6')).toBeTruthy();
  });

  it('a damaged saved form does not break the page', () => {
    localStorage.setItem('archicraft_v2_form_draft', '{"step":99,"form":{"rooms":"x","sizes":7,"style":"no","bedrooms":-4}}');
    render(<GuidedFormMethod onCompilePrompt={() => {}} />);
    expect(brief()).toContain('house');
  });

  it('a house that does not fit is stopped, and a tested change fixes the form', async () => {
    vi.useFakeTimers();
    vi.spyOn(apiService, 'checkBriefFit')
      .mockResolvedValueOnce({ ok: false, changes: [{ label: '2 bedrooms instead of 3', storeys: 2, bedrooms: 2, cars: 1, drawing: false }] })
      .mockResolvedValue({ ok: true, notes: [] });
    const done = vi.fn();
    render(<GuidedFormMethod onCompilePrompt={done} />);
    click(/Next/);
    click('LDA Lahore');
    for (let i = 0; i < 4; i++) click(/Next/);
    await act(async () => { await vi.advanceTimersByTimeAsync(400); });
    expect((screen.getByRole('button', { name: /Prepare design brief/ }) as HTMLButtonElement).disabled).toBe(true);
    click('2 bedrooms instead of 3');
    await act(async () => { await vi.advanceTimersByTimeAsync(400); });
    click(/Prepare design brief/);
    expect(done.mock.calls[0][0]).toContain('2 bedrooms');
    expect(done.mock.calls[0][1]).toBe('standard');
  });
});

describe('writing helper', () => {
  it('leads from an empty box to a full brief, one tap at a time', () => {
    let t = '';
    const asked: string[] = [];
    for (let n = nextStep(t); n; n = nextStep(t)) {
      asked.push(n.id);
      expect(asked.length).toBeLessThan(9);
      t = n.picks[0].apply(t);
    }
    expect(asked).toEqual(['plot', 'city', 'storeys', 'bedrooms', 'cars', 'rooms', 'style']);
    expect(getCount(t, 'cars')).toBe(0);
    expect(nextStep('10 marla house 35x65 in DHA')?.picks).toHaveLength(7); // which DHA?
  });

  it('writes facing, corner and own setbacks into the brief and takes them out again', () => {
    const T = '5 marla house 25x45, 2 storey';
    const v = { front: '8', rear: '', left: '3', right: '' };
    const t = setSetbacks(setCorner(setFacing(T, 'East'), true), v);
    expect(t).toBe(`${T}, East facing, corner plot, setbacks: 8 ft front, 3 ft left`);
    expect(getSetbacks(t)).toEqual(v);
    expect(setSetbacks(setCorner(setFacing(t, ''), false), { front: '', rear: '', left: '', right: '' })).toBe(T);
  });

  it('a dirty kitchen is not the kitchen, and no drawing room is not a drawing room', () => {
    expect(hasRoom('dirty kitchen', 'kitchen')).toBe(false);
    expect(toggleRoom('kitchen, dirty kitchen', 'kitchen')).toBe('dirty kitchen');
    expect(hasRoom('no separate drawing room', 'drawing')).toBe(false);
    expect(toggleRoom('TV lounge, no separate drawing room', 'drawing')).toBe('TV lounge, drawing room');
    expect(CITY_OPTIONS).toHaveLength(16);
  });
});

describe('jobs and bids', () => {
  it('says the budget in words and never offers a day that is over', async () => {
    const { budgetText, isoDay } = await import('../features/community/proUi');
    expect(budgetText({ budget_min: 100000, budget_max: 300000 })).toBe('Rs 100,000 to Rs 300,000');
    expect(budgetText({ budget_max: 300000 })).toBe('up to Rs 300,000');
    expect(budgetText({})).toBe('budget not given');
    expect(isoDay() <= isoDay(1)).toBe(true);
    expect(isoDay(30) > isoDay()).toBe(true);
  });
});
