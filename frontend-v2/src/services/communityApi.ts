import { apiFetch } from './apiService';
import { secureFetch } from './csrf';
import { buildQuery } from '../features/admin/adminApi';
import { invalidateCache, swrFetch } from './swrCache';

export class CommunityApiError extends Error {
  status: number;
  feature?: string;
  field_errors?: Record<string, string>;
  constructor(status: number, message: string, feature?: string, field_errors?: Record<string, string>) {
    super(message);
    this.status = status;
    this.feature = feature;
    this.field_errors = field_errors;
  }
}

async function req<T>(path: string, init?: RequestInit, auth = true): Promise<T> {
  const res = auth ? await apiFetch(path, init) : await secureFetch(path, init);
  let body: any = null;
  try {
    body = await res.json();
  } catch {
    body = null;
  }
  if (!res.ok) {
    throw new CommunityApiError(
      res.status,
      body?.error || body?.detail || `Request failed (${res.status})`,
      body?.feature,
      body?.field_errors
    );
  }
  return body as T;
}

function post<T>(path: string, payload: unknown, auth = true): Promise<T> {
  return req<T>(
    path,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    },
    auth
  );
}

export interface NoticeItem {
  id: string | number;
  title: string;
  body?: string;
  link?: string;
  read: boolean;
  created_at: number;
}

export interface ConversationPeer {
  id: string | number;
  name: string;
  role: string;
  verified?: boolean;
}

export interface SentShare {
  id: string;
  project_id: string;
  title: string;
  message: string;
  created_at: number;
  with: { id: number; name: string; role: string } | null;
  comments: { open: number; resolved: number; total: number };
  last_comment_at: number | null;
  status?: 'waiting' | 'reviewed' | 'replied';
}

export interface MessageAttachment {
  id: string;
  kind: 'image' | 'design';
  mime?: string;
  size_bytes?: number;
  url?: string;
  project_id?: string;
  title?: string;
  version?: number;
  plan_image?: string | null;
}

export interface ConversationItem {
  id: string | number;
  with?: ConversationPeer | null;
  last_message?: string | null;
  last_from_me?: boolean;
  last_at?: number | string | null;
  unread?: number;
  updated_at?: number | string | null;
  peer_name?: string;
  title?: string;
}

export interface ThreadMessage {
  id: string | number;
  mine?: boolean;
  sender_id?: string | number;
  sender_name?: string;
  text: string;
  hidden?: boolean;
  removed_by_moderator?: boolean;
  seen?: boolean;
  attachments?: MessageAttachment[];
  created_at: number | string;
}

export function normalizeNoticeLink(link?: string, role?: string): string | null {
  if (!link) return null;
  const appRole = role === 'customer' || !role ? 'homeowner' : role;
  if (link.startsWith('/requests?conversation=')) {
    const qs = link.split('?')[1];
    return appRole === 'homeowner'
      ? `/app/homeowner/marketplace?tab=conversations&${qs}`
      : `/app/${appRole}/messages?${qs}`;
  }
  if (link === '/requests') {
    return appRole === 'homeowner'
      ? '/app/homeowner/marketplace?tab=conversations'
      : `/app/${appRole}/messages`;
  }
  if (link.startsWith('/workspace/')) return `/app/homeowner${link}`;
  if (link === '/shared' || link.startsWith('/shared?')) {
    // a design shared with you: homeowners keep it under Shared, professionals under their projects
    return appRole === 'homeowner' ? '/app/homeowner/shared' : `/app/${appRole}/projects`;
  }
  // short addresses that mean "my own page for this", whatever the role
  const mine = /^\/(verification|complaints|marketplace\/my-listings|settings)(\/[A-Za-z0-9-]+)?(\?.*)?$/.exec(link);
  if (mine) {
    const page = mine[1] === 'marketplace/my-listings' ? 'listings' : mine[1];
    return `/app/${appRole}/${page}${mine[3] || ''}`;
  }
  return link;
}

export const communityApi = {
  // Notices
  getNotices: () =>
    swrFetch('community:notices', () => req<{ items: NoticeItem[]; unread: number }>('/api/me/notices')),
  markNoticesRead: async (payload: { ids?: Array<string | number>; all?: boolean }) => {
    const res = await post<{ ok: boolean }>('/api/me/notices/read', payload);
    invalidateCache('community:notices');
    return res;
  },

  // Verification (architect / contractor / provider)
  getMyVerification: () =>
    req<{
      applications: any[];
      badge: { label: string; valid_until?: string } | null;
      kind: string | null;
      fields: { required: string[]; optional: string[] } | null;
      enabled: boolean;
    }>('/api/verification/mine'),
  saveVerification: (payload: Record<string, unknown>) =>
    post<{ id: string | number; application?: any }>('/api/verification/save', payload),
  uploadVerificationDocument: (payload: {
    verification_id: string | number;
    name: string;
    mime: string;
    data_base64: string;
  }) => post<{ id: string | number; name: string }>('/api/verification/document', payload),
  deleteVerificationDocument: (id: string | number) =>
    post<{ ok: boolean }>('/api/verification/document/delete', { id }),
  submitVerification: (id: string | number, note?: string) =>
    post<{ ok: boolean }>('/api/verification/submit', { id, note }),

  // Marketplace
  getMarketplaceCategories: () =>
    swrFetch('community:mk_cats', () =>
      req<{ items: Array<{ id: string; name: string }> }>('/api/marketplace/categories', undefined, false)
    ),
  getMarketplaceListings: (params?: { category?: string; city?: string; q?: string }) => {
    const qs = buildQuery(params || {});
    return swrFetch(`community:mk_listings:${qs}`, () =>
      req<{ items: any[]; categories?: any[] }>(`/api/marketplace/listings${qs}`, undefined, false)
    );
  },
  getMarketplaceListing: (id: string | number) =>
    req<{ listing: any; reviews: any[] }>(`/api/marketplace/listing${buildQuery({ id })}`, undefined, false),
  getMyListings: () =>
    req<{ items: any[]; verified: boolean | null }>('/api/marketplace/my-listings'),
  saveMyListing: (payload: Record<string, unknown>) =>
    post<{ id: string | number; duplicate?: boolean }>('/api/marketplace/listing/save', payload),
  getSharesSent: (withUser?: string | number) =>
    req<{ items: SentShare[] }>(`/api/shares/sent${buildQuery({ with_user: withUser })}`),
  removeMyListing: (id: string | number) =>
    post<{ ok: boolean }>('/api/marketplace/listing/remove', { id }),
  postReview: (payload: { listing_id: string | number; rating: number; text: string }) =>
    post<{ ok: boolean }>('/api/marketplace/review', payload),

  // Messages
  getConversations: () =>
    swrFetch('community:conversations', () =>
      req<{ items: ConversationItem[]; unread_total?: number }>('/api/messages/conversations')
    ),
  getThread: (conversation_id: string | number) =>
    req<{ conversation_id?: string | number; conversation?: any; with?: ConversationPeer | null; messages: ThreadMessage[] }>(
      `/api/messages/thread${buildQuery({ conversation_id })}`
    ),
  sendMessage: async (payload: {
    conversation_id?: string | number;
    listing_id?: string | number;
    project_id?: string;
    text: string;
    attachments?: Array<
      | { kind: 'image'; mime: string; data_base64: string; name?: string }
      | { kind: 'design'; project_id: string }
    >;
  }) => {
    const res = await post<{ id?: string; message?: any; conversation_id?: string | number; warning?: string; attachments?: MessageAttachment[] }>('/api/messages/send', payload);
    invalidateCache('community:conversations');
    return res;
  },

  // Contractor material & labour price submissions
  getContractorPrices: () =>
    req<{
      items: Array<{
        id: string;
        category: 'material' | 'labour';
        item_key: string;
        item_label: string;
        unit: string;
        rate_pkr: number;
        city: string;
        effective_from: string;
        notes: string;
        status: 'pending' | 'approved' | 'rejected' | 'superseded';
        admin_note?: string;
        updated_at: number;
      }>;
      catalog: Array<{
        item_key: string;
        label: string;
        category: 'material' | 'labour';
        kind: 'material' | 'labour' | 'rate';
        unit: string;
        current_rate_pkr: number | null;
        city: string;
        rates: Record<string, { rate_pkr: number; date?: string | null; approved?: boolean }>;
      }>;
      verified: boolean;
    }>('/api/contractor/prices'),
  saveContractorPrice: (payload: {
    id?: string;
    category: 'material' | 'labour';
    item_key: string;
    rate_pkr: number;
    city: string;
    effective_from: string;
    notes?: string;
  }) => post<{ item: any }>('/api/contractor/prices/save', payload),

  // Report & Complaints
  createReport: (payload: { kind: string; target_id: string | number; reason: string; details?: string }) =>
    post<{ ok: boolean }>('/api/report', payload),
  getMyComplaints: () =>
    req<{ items: any[]; categories: string[] }>('/api/complaints/mine'),
  getMyComplaint: (id: string | number) =>
    req<{ complaint: any; timeline: any[]; guidance?: string }>(`/api/complaints/detail${buildQuery({ id })}`),
  createComplaint: (payload: {
    subject: string;
    category: string;
    description: string;
    against_user_id?: string | number;
    listing_id?: string | number;
    project_id?: string;
  }) => post<{ id: string | number }>('/api/complaints/create', payload),
  replyMyComplaint: (id: string | number, text: string) =>
    post<{ ok: boolean }>('/api/complaints/reply', { id, text }),
  rateMyComplaint: (id: string | number, rating: number) =>
    post<{ ok: boolean }>('/api/complaints/rate', { id, rating }),

  // Design Reviews (owner + shared reviewers)
  getReviewsSummary: () =>
    req<{
      reviewing: Array<{
        project_id: string;
        project: any;
        shared_at: number;
        owner: { id?: number | string; name?: string };
        open: number;
        resolved: number;
        mine: number;
        last_comment_at: number | null;
      }>;
      my_projects: Array<{
        project_id: string;
        project: any;
        open: number;
        resolved: number;
        mine: number;
        last_comment_at: number | null;
      }>;
      totals: { reviewing: number; open_on_reviewing: number; open_on_mine: number };
    }>('/api/reviews/summary'),
  getReviewComments: (project_id: string, status: 'all' | 'open' | 'resolved' = 'all') =>
    req<{ project_id: string; my_role: 'owner' | 'reviewer'; items: any[]; open: number }>(
      `/api/reviews/comments${buildQuery({ project_id, status })}`
    ),
  addReviewComment: (payload: {
    project_id: string;
    text: string;
    parent_id?: string;
    floor?: number;
    x_ft?: number;
    y_ft?: number;
    room_id?: string;
    version?: number;
  }) => post<any>('/api/reviews/comments/add', payload),
  resolveReviewComment: (comment_id: string, reopen = false) =>
    post<any>('/api/reviews/comments/resolve', { comment_id, reopen }),
  deleteReviewComment: (comment_id: string) =>
    post<{ success: boolean }>('/api/reviews/comments/delete', { comment_id }),
};
