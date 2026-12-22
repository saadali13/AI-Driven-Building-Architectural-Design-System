import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';

vi.mock('../services/apiService', () => ({
  apiService: {
    getProjectVersions: vi.fn(async () => [
      { version: 1, source: 'generate', summary: '', request_text: '', created_at: 1796000000 },
      { version: 2, source: 'refine_requirements', summary: 'kitchen made 1 ft longer', request_text: 'make the kitchen 1 ft longer', created_at: 1796000100 },
      { version: 3, source: 'regenerate_variant', summary: '', request_text: '', created_at: 1796000200 },
    ]),
  },
}));

import { RefineDesignDrawer, NewVariationModal } from '../features/workspace/RefineDesignDrawer';
import { BriefBanner } from '../features/workspace/BriefBanner';

describe('Refine / New variation dialog', () => {
  it('shows earlier requests as a conversation and submits a new one', async () => {
    const onSubmit = vi.fn();
    render(
      <RefineDesignDrawer open onClose={() => {}} currentVersion={3} busy={false} error={null} questions={null}
        onSubmit={onSubmit} onAnswerChoice={() => {}} projectId="p1" onOpenVariation={() => {}} />
    );
    await waitFor(() => expect(screen.getByText('make the kitchen 1 ft longer')).toBeTruthy());
    expect(screen.getByText('Create a new variation of this design')).toBeTruthy();
    expect(screen.getByRole('dialog')).toBeTruthy();
    expect(screen.getByRole('tab', { name: /New variation/ })).toBeTruthy();
    fireEvent.change(screen.getByLabelText('What would you like to change?'), { target: { value: 'bigger porch' } });
    fireEvent.click(screen.getByRole('button', { name: /Apply/ }));
    expect(onSubmit).toHaveBeenCalledWith('bigger porch');
  });

  it('new variation runs from the same centred dialog', async () => {
    const onConfirm = vi.fn();
    render(<NewVariationModal open onClose={() => {}} busy={false} onConfirm={onConfirm} projectId="p1" currentVersion={3} />);
    fireEvent.click(await screen.findByRole('button', { name: /Create new variation/ }));
    expect(onConfirm).toHaveBeenCalled();
  });
});

describe('BriefBanner', () => {
  it('shows the brief and the change behind the current version', () => {
    render(<BriefBanner brief="10 marla 2 storey, 4 bedrooms" latestRequest="make the kitchen 1 ft longer" version={2} />);
    expect(screen.getByText('10 marla 2 storey, 4 bedrooms')).toBeTruthy();
    expect(screen.getByText(/make the kitchen 1 ft longer/)).toBeTruthy();
  });
});
