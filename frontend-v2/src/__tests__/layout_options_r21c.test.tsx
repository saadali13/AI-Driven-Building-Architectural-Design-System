import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import {
  LayoutOptionsPicker,
  formatConceptLabel,
} from '../features/homeowner/LayoutOptionsPicker';
import { NewDesignPage } from '../features/homeowner/NewDesignPage';
import { apiService, LayoutOptionItem } from '../services/apiService';

vi.mock('../auth/useAuth', () => ({
  useAuth: () => ({
    user: { id: 'u1', name: 'Test User', role: 'homeowner' },
    designsToday: 0,
    dailyLimit: 10,
  }),
}));

const SAMPLE_OPTIONS: LayoutOptionItem[] = [
  {
    label: 'Layout A',
    variant_index: 0,
    concept: { id: 'classic', label: 'classic' },
    corridor_fallback: false,
    rooms_fingerprint: 'REAR LAWN -> TV LOUNGE -> STAIRWELL -> KITCHEN -> DRAWING ROOM -> CAR PORCH',
    stair: 'dog-leg',
    porch: 'front-right',
    room_count: 8,
  },
  {
    label: 'Layout B',
    variant_index: 1,
    concept: { id: 'front_court', label: 'front_court' },
    corridor_fallback: false,
    rooms_fingerprint: 'REAR LAWN -> TV LOUNGE -> COURTYARD LAWN -> CAR PORCH -> DRAWING ROOM',
    stair: 'u-shape',
    porch: 'front-left',
    room_count: 7,
  },
  {
    label: 'Layout C',
    variant_index: 2,
    concept: { id: 'rear_court', label: 'rear_court' },
    corridor_fallback: false,
    rooms_fingerprint: 'REAR COURTYARD LAWN -> BEDROOM 1 -> TV LOUNGE -> KITCHEN -> CAR PORCH',
    stair: 'straight',
    porch: 'front-right',
    room_count: 7,
  },
];

import { NewVariationModal, RefineDesignDrawer } from '../features/workspace/RefineDesignDrawer';

describe('R21c LayoutOptionsPicker & NewDesignPage variant selection', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();
  });

  it('formats concept names in plain English and never exposes raw code names', () => {
    expect(formatConceptLabel('classic')).toBe('Classic band plan');
    expect(formatConceptLabel('front_court')).toBe('Front courtyard');
    expect(formatConceptLabel('rear_court')).toBe('Rear courtyard');
    expect(formatConceptLabel('twin_court')).toBe('Courtyard house');
    expect(formatConceptLabel({ id: 'front_court', label: 'front_court' })).toBe('Front courtyard');
    expect(formatConceptLabel({ id: 'front_court' })).not.toContain('front_court');
  });

  it('renders Layout A / B / C cards with schematic SVG thumbnails and triggers selection', () => {
    const onSelect = vi.fn();
    render(
      <LayoutOptionsPicker
        options={SAMPLE_OPTIONS}
        selectedVariant={0}
        onSelectVariant={onSelect}
      />
    );

    expect(screen.getByText('Layout A')).toBeTruthy();
    expect(screen.getByText('Layout B')).toBeTruthy();
    expect(screen.getByText('Layout C')).toBeTruthy();
    expect(screen.getByText('Classic band plan')).toBeTruthy();
    expect(screen.getByText('Front courtyard')).toBeTruthy();
    expect(screen.getByText('Rear courtyard')).toBeTruthy();
    expect(screen.queryByText(/front_court/i)).toBeNull();

    const svgs = screen.getAllByRole('img', { name: /Schematic floor plan zoning thumbnail/i });
    expect(svgs).toHaveLength(3);

    fireEvent.click(screen.getByTestId('layout-option-1'));
    expect(onSelect).toHaveBeenCalledWith(1);
  });

  it('offers no layouts while the requirements are checked, and generates directly', async () => {
    vi.spyOn(apiService, 'readBrief').mockResolvedValue({
      prompt: '10 marla 35x65, 2 storey, 4 bedrooms, kitchen, lounge, car porch',
      plot: { width_ft: 35, length_ft: 65, label: '10 Marla' },
      storeys: 2,
      authority: 'LDA',
      understood_as: '10 Marla 2-storey house',
      checklist: ['4 bedrooms'],
    });
    vi.spyOn(apiService, 'checkBriefFit').mockResolvedValue({ ok: true });
    const getOptionsSpy = vi.spyOn(apiService, 'getLayoutOptions').mockResolvedValue({ success: true, options: SAMPLE_OPTIONS });
    const startJobSpy = vi.spyOn(apiService, 'startGenerateJob').mockResolvedValue({ success: true, job_id: 'job-r21c-1' });

    render(
      <MemoryRouter>
        <NewDesignPage />
      </MemoryRouter>
    );
    fireEvent.change(screen.getByLabelText(/Describe your home/i), {
      target: { value: '10 marla 35x65, 2 storey, 4 bedrooms, kitchen, lounge, car porch' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Prepare design brief/i }));
    fireEvent.click(await screen.findByRole('checkbox'));
    expect(screen.queryByTestId('layout-options-picker')).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: /Approve & Generate/i }));
    await waitFor(() => expect(startJobSpy).toHaveBeenCalled());
    expect(getOptionsSpy).not.toHaveBeenCalled();
  });

  it('offers three layouts when a new layout is asked for, and builds the one picked', async () => {
    vi.spyOn(apiService, 'getProjectVersions').mockResolvedValue([]);
    const getOptionsSpy = vi.spyOn(apiService, 'getLayoutOptions').mockResolvedValue({
      success: true,
      options: SAMPLE_OPTIONS.map((o) => ({ ...o, option_id: `tok.${o.variant_index}` })),
    });
    const onConfirm = vi.fn();
    render(<NewVariationModal open onClose={() => {}} busy={false} onConfirm={onConfirm} projectId="p1" currentVersion={1} brief="10 marla 35x65, 4 bedrooms" />);
    fireEvent.click(await screen.findByTestId('layout-option-1'));
    expect(getOptionsSpy).toHaveBeenCalledWith(expect.objectContaining({ prompt: '10 marla 35x65, 4 bedrooms', max_options: 3 }));
    expect(onConfirm).toHaveBeenCalledWith(undefined, 'tok.1');
  });

  it('a layout request typed as a refinement opens the layouts instead of editing the plan', async () => {
    vi.spyOn(apiService, 'getProjectVersions').mockResolvedValue([]);
    const onSubmit = vi.fn();
    const onOpenVariation = vi.fn();
    render(
      <RefineDesignDrawer open onClose={() => {}} currentVersion={1} busy={false} error={null} questions={null} onSubmit={onSubmit}
        onAnswerChoice={() => {}} projectId="p1" onOpenVariation={onOpenVariation} />
    );
    fireEvent.change(screen.getByLabelText('What would you like to change?'), { target: { value: 'give me a different layout' } });
    fireEvent.click(screen.getByRole('button', { name: /Apply/ }));
    expect(onOpenVariation).toHaveBeenCalled();
    expect(onSubmit).not.toHaveBeenCalled();
  });
});
