import { afterEach, describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import ArchitectReviewCard from '../features/workspace/ArchitectReviewCard';

const apiFetch = vi.fn();
vi.mock('../services/apiService', () => ({ apiFetch: (...a: unknown[]) => apiFetch(...a) }));
vi.mock('../services/csrf', () => ({ secureFetch: vi.fn() }));
const reply = (body: unknown) => Promise.resolve(new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } }));

afterEach(() => apiFetch.mockReset());

describe('ArchitectReviewCard', () => {
  it('lists architects with their own price and no platform fee', async () => {
    apiFetch.mockImplementation((url: string) => url.includes('/architects')
      ? reply({ success: true, architects: [{ architect_id: 7, name: 'Ayesha Khan', city: 'Lahore', price_pkr: 15000,
          turnaround_days: 5, description: 'DHA bylaws check and stamp', active: true, listing_id: null }] })
      : reply({ success: true, latest_version: 1, reviews: [] }));
    render(<ArchitectReviewCard rootId="archi_x" version={1} />);
    await waitFor(() => expect(screen.getByText('Ayesha Khan')).toBeTruthy());
    expect(screen.getByText(/PKR 15,000/)).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Send version 1 for review' })).toBeTruthy();
    expect(screen.queryByText(/2,500/)).toBeNull();
  });

  it('shows the architect result and note', async () => {
    const rv = { id: 'ar_1', root_id: 'archi_x', version: 2, owner_id: 1, architect_id: 7, status: 'approved', price_pkr: 15000,
      message: '', notes: 'Stamped set sent by email', created_at: 1, updated_at: 2, decided_at: 2, architect_name: 'Ayesha Khan' };
    apiFetch.mockImplementation((url: string) => url.includes('/architects')
      ? reply({ success: true, architects: [] }) : reply({ success: true, latest_version: 2, reviews: [rv] }));
    render(<ArchitectReviewCard rootId="archi_x" version={2} />);
    await waitFor(() => expect(screen.getByText(/Approved by the architect/)).toBeTruthy());
    expect(screen.getByText(/Stamped set sent by email/)).toBeTruthy();
  });
});
