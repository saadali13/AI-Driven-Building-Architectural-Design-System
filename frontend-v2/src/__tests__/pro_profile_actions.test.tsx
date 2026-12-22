import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';

const sendMessage = vi.fn(async () => ({ conversation_id: 'cv_1' }));
const createShare = vi.fn(async () => ({ id: 'sh_1' }));
vi.mock('../services/communityApi', () => ({
  CommunityApiError: class extends Error {},
  communityApi: {
    getMarketplaceListing: vi.fn(async () => ({
      listing: { id: 'ls_abc123', title: 'Qureshi & Associates', owner: { id: 7, name: 'Ali Qureshi' }, city: 'Islamabad',
        verified: { kind: 'architect' }, description: 'Residential architects.', category_id: 'architects' },
      review_items: [],
    })),
    getConversations: vi.fn(async () => ({ items: [] })),
    getThread: vi.fn(async () => ({ items: [] })),
    getSharesSent: vi.fn(async () => ({ items: [] })),
    sendMessage: (...a: any[]) => (sendMessage as any)(...a),
    postReview: vi.fn(), createReport: vi.fn(),
  },
}));
vi.mock('../services/apiService', () => ({
  apiService: {
    getProjects: vi.fn(async () => [{ project_id: 'p_house', title: "35' x 65' house", version: 2 }]),
    createShare: (...a: any[]) => (createShare as any)(...a),
  },
}));

import { ProfessionalProfileDialog } from '../features/community/ProfessionalProfileDialog';

function open(tab: 'message' | 'review') {
  const toast = vi.fn();
  render(
    <MemoryRouter>
      <ProfessionalProfileDialog listingId="ls_abc123" initialTab={tab} isAuthenticated user={{ id: 1, role: 'homeowner' }}
        onClose={() => {}} onToast={toast} />
    </MemoryRouter>
  );
  return toast;
}

describe('Professional profile actions', () => {
  it('sends a message to the listing (text id kept as is)', async () => {
    const toast = open('message');
    const box = await screen.findByLabelText(/Message Ali Qureshi/);
    fireEvent.change(box, { target: { value: 'I have a 10 marla plot.' } });
    fireEvent.click(screen.getByRole('button', { name: /^Send$/ }));
    await waitFor(() => expect(sendMessage).toHaveBeenCalledWith(expect.objectContaining({ listing_id: 'ls_abc123', text: 'I have a 10 marla plot.' })));
    await waitFor(() => expect((box as HTMLTextAreaElement).value).toBe(''));
  });

  it('sends a design for review with the real listing id (was NaN -> "enter an email" error)', async () => {
    const toast = open('review');
    await screen.findByText("35' x 65' house");
    fireEvent.click(screen.getByRole('button', { name: 'Can you check my design is valid and follows the bylaws?' }));
    fireEvent.click(screen.getByRole('button', { name: /Send for review/ }));
    await waitFor(() =>
      expect(createShare).toHaveBeenCalledWith({ project_id: 'p_house', listing_id: 'ls_abc123',
        message: 'Can you check my design is valid and follows the bylaws?' }));
    await waitFor(() => expect(toast).toHaveBeenCalledWith(expect.objectContaining({ type: 'success' })));
  });
});
