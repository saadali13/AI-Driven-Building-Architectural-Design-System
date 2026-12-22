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

  it('loads layout options on brief review and passes selected variant_index to startGenerateJob', async () => {
    vi.spyOn(apiService, 'readBrief').mockResolvedValue({
      prompt: '10 marla 35x65, 2 storey, 4 bedrooms, kitchen, lounge, car porch',
      plot: { width_ft: 35, length_ft: 65, label: '10 Marla' },
      storeys: 2,
      understood_as: '10 Marla 2-storey house',
      checklist: ['4 bedrooms'],
    });
    const getOptionsSpy = vi
      .spyOn(apiService, 'getLayoutOptions')
      .mockResolvedValue({ success: true, options: SAMPLE_OPTIONS });
    const startJobSpy = vi
      .spyOn(apiService, 'startGenerateJob')
      .mockResolvedValue({ success: true, job_id: 'job-r21c-1' });

    render(
      <MemoryRouter>
        <NewDesignPage />
      </MemoryRouter>
    );

    const textarea = screen.getByLabelText(/Describe your home/i);
    fireEvent.change(textarea, {
      target: { value: '10 marla 35x65, 2 storey, 4 bedrooms, kitchen, lounge, car porch' },
    });

    fireEvent.click(screen.getByRole('button', { name: /Prepare design brief/i }));

    await waitFor(() => {
      expect(screen.getByTestId('layout-options-picker')).toBeTruthy();
    });

    expect(getOptionsSpy).toHaveBeenCalled();
    expect(screen.getByText('Front courtyard')).toBeTruthy();
    expect(screen.queryByText(/front_court/i)).toBeNull();

    fireEvent.click(screen.getByTestId('layout-option-1'));

    const checkbox = screen.getByRole('checkbox');
    fireEvent.click(checkbox);

    fireEvent.click(screen.getByRole('button', { name: /Approve & Generate/i }));

    await waitFor(() => {
      expect(startJobSpy).toHaveBeenCalledWith(
        expect.objectContaining({ variant_index: 1 })
      );
    });
  });
});
