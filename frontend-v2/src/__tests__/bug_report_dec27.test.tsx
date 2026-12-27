import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { Modal } from '../design-system/Modal';
import { REFERENCE_PLOT_PRESETS, nearestPreset } from '../domain/units';
import { BriefReviewGate, type BriefReading } from '../features/homeowner/BriefReviewGate';
import { BriefBuilder } from '../features/homeowner/BriefBuilder';
import { GuidedFormMethod } from '../features/homeowner/GuidedFormMethod';
import { NewDesignPage } from '../features/homeowner/NewDesignPage';
import { ProjectCard } from '../features/homeowner/ProjectCard';
import { CITY_OPTIONS, PLOTS, applyChange, getCity, setCity, setPlot } from '../features/homeowner/briefText';
import { getDesignTitle, toDate } from '../features/homeowner/projectHelpers';
import { pageMeta } from '../seo/pages';
import { apiService } from '../services/apiService';
import { parsePlotInput } from '../utils/postel';

vi.mock('../auth/useAuth', () => ({ useAuth: () => ({ user: { id: 'u1', role: 'customer' }, designsToday: 0, dailyLimit: 10 }) }));
afterEach(() => { vi.restoreAllMocks(); localStorage.clear(); });

const T = '10 marla house 35x65, 2 storey, 4 bedrooms, drawing room, TV lounge, kitchen, 2-car porch';
const gate = (reading: BriefReading | null, promptText = T, more = {}) => (
  <BriefReviewGate promptText={promptText} reading={reading} budgetTier="standard" onBudgetTierChange={() => {}} onPromptChange={() => {}}
    onReAnalyse={() => {}} onBack={() => {}} onApproveAndGenerate={() => {}} {...more} />
);
const READ: BriefReading = { prompt: T, plot: { width_ft: 35, length_ft: 65 }, storeys: 2, authority: 'LDA', rooms_asked: ['4 bedrooms', 'TV lounge'] };

describe('bug report, 27 Dec', () => {
  it('1: typing changes no other state on the way, however fast the letters come', () => {
    vi.spyOn(apiService, 'readBrief').mockResolvedValue({});
    const err = vi.spyOn(console, 'error').mockImplementation(() => {});
    render(<MemoryRouter><NewDesignPage /></MemoryRouter>);
    const box = screen.getByLabelText(/Describe your home/i) as HTMLTextAreaElement;
    const text = T.repeat(2);
    act(() => { for (let i = 1; i <= text.length; i++) fireEvent.change(box, { target: { value: text.slice(0, i) } }); });
    expect(box.value).toBe(text);
    expect(err.mock.calls.flat().join(' ')).not.toMatch(/Maximum update depth/);
  });

  it('2: every place offers the same authorities, and picking one replaces the old one', () => {
    render(<BriefBuilder value={T} onChange={() => {}} />);
    const labels = [...(screen.getByLabelText(/City or society/i) as HTMLSelectElement).options].map((o) => o.text).slice(1);
    expect(labels).toEqual(CITY_OPTIONS.map((c) => c.label));
    expect(labels.join()).toMatch(/KDA.*PDA/);
    expect(setCity(`${T}, KDA Karachi`, 'dha-lhr')).toBe(`${T}, DHA Lahore`);
    expect(getCity('house in Bahria Town Karachi')?.id).toBe('bahria-khi');
    expect(getCity('house in DHA Karachi')?.id).toBe('dha-khi');
  });

  it('4: a brief without an authority cannot be approved, one with it can', async () => {
    vi.spyOn(apiService, 'checkBriefFit').mockResolvedValue({ ok: true });
    const { unmount } = render(gate({ ...READ, authority: null, authority_assumed: true }));
    fireEvent.click(screen.getByRole('checkbox'));
    expect((screen.getByRole('button', { name: /Approve/ }) as HTMLButtonElement).disabled).toBe(true);
    expect(screen.getByText(/Choose your city or society/)).toBeTruthy();
    unmount();
    render(gate(READ));
    fireEvent.click(screen.getByRole('checkbox'));
    await screen.findByText(/These rooms fit your plot/);
    expect((screen.getByRole('button', { name: /Approve/ }) as HTMLButtonElement).disabled).toBe(false);
    expect(screen.getByText('TV lounge')).toBeTruthy();
  });

  it('5: a brief that does not fit says so before anything is generated and offers tested changes', async () => {
    const change = { label: '3 bedrooms instead of 4', storeys: 2, bedrooms: 3, cars: 2, drawing: true };
    vi.spyOn(apiService, 'checkBriefFit').mockResolvedValue({ ok: false, changes: [change] });
    const onTryChange = vi.fn();
    render(gate(READ, T, { onTryChange }));
    fireEvent.click(screen.getByRole('checkbox'));
    fireEvent.click(await screen.findByRole('button', { name: change.label }));
    expect(onTryChange).toHaveBeenCalledWith(change);
    expect((screen.getByRole('button', { name: /Approve/ }) as HTMLButtonElement).disabled).toBe(true);
    expect(applyChange(T, change)).toBe(T.replace('4 bedrooms', '3 bedrooms'));
    expect(applyChange(T, { label: 'x', drawing: false, cars: 0 })).toBe('10 marla house 35x65, 2 storey, 4 bedrooms, TV lounge, kitchen, no car porch, no separate drawing room');
    expect(applyChange('25x45, 1 ground bedroom, 2 first floor bedrooms', { label: 'x', bedrooms: 2 })).toBe('25x45, 2 bedrooms');
  });

  it('6: the guided form keeps what was typed and stops at an impossible plot', () => {
    render(<GuidedFormMethod onCompilePrompt={() => {}} />);
    const w = screen.getByLabelText(/Plot Width/i) as HTMLInputElement;
    const next = () => screen.getByRole('button', { name: /Next/ }) as HTMLButtonElement;
    for (const bad of ['5', '-5', '']) {
      fireEvent.change(w, { target: { value: bad } });
      expect(w.value).toBe(bad);
      expect(next().disabled).toBe(true);
    }
    fireEvent.change(w, { target: { value: '33' } });
    expect(next().disabled).toBe(false);
  });

  it('7: seconds, milliseconds and dates all read as the same day', () => {
    const s = 1798300000;
    expect(toDate(s)?.getFullYear()).toBe(2026);
    expect(toDate(String(s))?.getTime()).toBe(toDate(s * 1000)?.getTime());
    expect(toDate('')).toBeNull();
  });

  it('9: a pop-up is drawn on the page, not inside the card that opened it', () => {
    const { container } = render(<div style={{ transform: 'translateY(-2px)' }}><Modal open onClose={() => {}} title="Share">x</Modal></div>);
    expect(container.querySelector('[role=dialog]')).toBeNull();
    expect(screen.getByRole('dialog').parentElement).toBe(document.body);
  });

  it('10, 11: a card counts storeys without the roof, and a design keeps one name', () => {
    render(<MemoryRouter><ProjectCard project={{ project_id: 'p', title: 'My house', storeys: 2, floors: 3 }} /></MemoryRouter>);
    expect(screen.getByText(/2 storeys/)).toBeTruthy();
    expect(getDesignTitle({ saved_title: 'My house', project_title: "35' x 65'" })).toBe('My house');
    expect(getDesignTitle({ project_title: "35' x 65' - 2-storey house" })).toBe("35' x 65' - 2-storey house");
  });

  it('13: one place shows the suggestions, the main button stays, and Clear removes them', async () => {
    vi.spyOn(apiService, 'readBrief').mockResolvedValue({});
    vi.spyOn(apiService, 'improvePrompt').mockResolvedValue({ success: true, original: T, understood: [], clauses: [], questions: [], options: [{ label: 'Plain', text: 'x' }] } as any);
    render(<MemoryRouter><NewDesignPage /></MemoryRouter>);
    fireEvent.change(screen.getByLabelText(/Describe your home/i), { target: { value: T } });
    fireEvent.click(screen.getByRole('button', { name: /Improve with AI/i }));
    await screen.findByRole('region', { name: /AI prompt suggestions/i });
    expect(screen.getByRole('button', { name: /Prepare design brief/i })).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: /Clear/ }));
    await waitFor(() => expect(screen.queryByRole('region', { name: /AI prompt suggestions/i })).toBeNull());
  });

  it('17, 22, 24: one list of plot sizes everywhere', () => {
    for (const p of REFERENCE_PLOT_PRESETS) {
      expect(parsePlotInput(p.label).normalized).toBe(`${p.widthFt}x${p.lengthFt}`);
      expect(Math.abs((p.widthFt * p.lengthFt) / 225 - p.marla) / p.marla, p.label).toBeLessThan(0.06);
      expect(nearestPreset(p.widthFt, p.lengthFt)?.id).toBe(p.id);
    }
    const twelve = PLOTS.find((p) => p.id === '12_marla')!;
    expect(setPlot(setPlot(T, { w: 41, l: 66 }), twelve)).toBe(T.replace('10 marla house 35x65', '12 marla house 40x68'));
    expect(setPlot('house on a 41x66 plot, 2 storey', twelve)).toBe('12 marla house 40x68, 2 storey');
  });

  it('25: each page of an account has its own browser title', () => {
    const pages = ['projects', 'planner-2d', 'viewer-3d', 'elevation', 'cost', 'assistant', 'templates', 'saved', 'history', 'shared', 'jobs', 'marketplace', 'budget-planner', 'construction-tracker', 'documents', 'notifications', 'complaints', 'profile', 'settings', 'help', 'new-design'];
    const titles = pages.map((p) => pageMeta(`/app/homeowner/${p}`).title);
    expect(new Set(titles).size).toBe(pages.length);
    expect(pageMeta('/app/homeowner/history').index).toBe(false);
  });
});
