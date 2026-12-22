import { apiFetch } from '../../services/apiService';
import { secureFetch } from '../../services/csrf';

/** Architect design review (backend: store/design_review.py). No platform fee and no platform stamp. */
export interface ReviewOffer { price_pkr: number; turnaround_days: number; description: string; active: boolean }
export interface ReviewArchitect extends ReviewOffer { architect_id: number; name: string; city: string; listing_id: string | null }
export interface ArchitectReview {
  id: string; root_id: string; version: number; owner_id: number; architect_id: number;
  status: 'requested' | 'accepted' | 'approved' | 'changes_requested' | 'declined' | 'cancelled';
  price_pkr: number; message: string; notes: string; created_at: number; updated_at: number; decided_at: number | null;
  architect_name?: string; owner_name?: string; project_title?: string;
}

async function read<T>(res: Response): Promise<T> {
  const json = await res.json().catch(() => ({}));
  if (!res.ok || json.success === false) throw new Error(json.error || 'Request failed.');
  return json as T;
}
const post = (path: string, body: unknown) =>
  secureFetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify(body) });

export const reviewApi = {
  architects: async (city = '') =>
    (await read<{ architects: ReviewArchitect[] }>(await apiFetch(`/api/design-review/architects?city=${encodeURIComponent(city)}`))).architects,
  status: async (rootId: string) =>
    read<{ latest_version: number | null; reviews: ArchitectReview[] }>(
      await apiFetch(`/api/design-review/status?root_id=${encodeURIComponent(rootId)}`)),
  request: async (rootId: string, architectId: number, message: string, version?: number) =>
    (await read<{ review: ArchitectReview }>(await post('/api/design-review/request',
      { root_id: rootId, architect_id: architectId, message, version }))).review,
  cancel: async (id: string) => (await read<{ review: ArchitectReview }>(await post('/api/design-review/cancel', { id }))).review,
  offer: async () => (await read<{ offer: ReviewOffer | null }>(await apiFetch('/api/design-review/offer'))).offer,
  saveOffer: async (o: ReviewOffer) => (await read<{ offer: ReviewOffer }>(await post('/api/design-review/offer', o))).offer,
  inbox: async (status: 'open' | 'all' = 'open') =>
    (await read<{ reviews: ArchitectReview[] }>(await apiFetch(`/api/design-review/inbox?status=${status}`))).reviews,
  respond: async (id: string, action: 'accept' | 'decline' | 'approve' | 'changes', notes = '') =>
    (await read<{ review: ArchitectReview }>(await post('/api/design-review/respond', { id, action, notes }))).review,
};

export const STATUS_TEXT: Record<ArchitectReview['status'], string> = {
  requested: 'Waiting for the architect',
  accepted: 'Architect is reviewing',
  approved: 'Approved by the architect',
  changes_requested: 'Changes requested',
  declined: 'Declined',
  cancelled: 'Cancelled',
};

export const pkr = (n: number) => `PKR ${Math.round(n).toLocaleString()}`;
