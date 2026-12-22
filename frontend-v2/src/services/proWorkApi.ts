import { secureFetch } from './csrf';

async function req<T = any>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await secureFetch(path, {
    ...init,
    headers: {
      Accept: 'application/json',
      ...(init.body ? { 'Content-Type': 'application/json' } : {}),
      ...(init.headers || {}),
    },
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok || data?.success === false) {
    throw new Error(data?.error || `HTTP ${res.status}`);
  }
  return data as T;
}

export const JOB_KIND_LABELS: Record<string, string> = {
  full_design: 'Full design',
  design_review: 'Design review',
  construction: 'Construction',
  renovation: 'Renovation',
  consultation: 'Consultation',
};

export function formatJobKind(kind?: string | null): string {
  if (!kind) return '';
  return JOB_KIND_LABELS[kind] || kind.replace(/_/g, ' ').replace(/^\w/, (c) => c.toUpperCase());
}

export const proWorkApi = {
  getStats: () => req<{
    open_jobs: number;
    bids_sent: number;
    active_bids: number;
    bids_won: number;
    active_contracts: number;
    milestones_waiting: number;
    earnings_paid_pkr: number;
    earnings_this_month_pkr: number;
    earnings_pending_pkr: number;
  }>('/api/pro/stats'),

  listJobs: (params?: { city?: string; kind?: string; mine?: boolean }) => {
    const q = new URLSearchParams();
    if (params?.city) q.set('city', params.city);
    if (params?.kind) q.set('kind', params.kind);
    if (params?.mine) q.set('mine', '1');
    const qs = q.toString();
    return req<{ items: any[] }>(`/api/pro/jobs${qs ? `?${qs}` : ''}`);
  },

  createJob: (body: {
    project_id?: string;
    kind: string;
    title: string;
    city: string;
    plot_size: string;
    budget_min: number;
    budget_max: number;
    deadline?: string;
    description?: string;
  }) => req<{ job: any }>('/api/pro/jobs', { method: 'POST', body: JSON.stringify(body) }),

  getJobDetail: (id: number) => req<{ job: any; bids: any[] }>(`/api/pro/jobs/detail?id=${id}`),

  closeJob: (job_id: number) =>
    req('/api/pro/jobs/close', { method: 'POST', body: JSON.stringify({ job_id }) }),

  sendBid: (body: { job_id: number; amount: number; days: number; message: string }) =>
    req<{ bid: any }>('/api/pro/bids', { method: 'POST', body: JSON.stringify(body) }),

  myBids: () => req<{ items: any[] }>('/api/pro/bids/mine'),

  decideBid: (bid_id: number, decision: 'shortlist' | 'accept' | 'reject' | 'withdraw') =>
    req<{ bid_id: number; status: string; contract?: any }>('/api/pro/bids/decide', {
      method: 'POST',
      body: JSON.stringify({ bid_id, decision }),
    }),

  listQuotations: () => req<{ items: any[] }>('/api/pro/quotations'),

  saveQuotation: (body: {
    id?: number;
    client_id: number;
    job_id?: number;
    project_id?: string;
    title: string;
    valid_until?: string;
    send?: boolean;
    items: Array<{ description: string; qty: number; unit: string; rate: number }>;
  }) => req<{ quotation: any }>('/api/pro/quotations', { method: 'POST', body: JSON.stringify(body) }),

  decideQuotation: (quotation_id: number, decision: 'accept' | 'decline') =>
    req<{ quotation_id: number; status: string; contract?: any }>('/api/pro/quotations/decide', {
      method: 'POST',
      body: JSON.stringify({ quotation_id, decision }),
    }),

  myContracts: () => req<{ items: any[] }>('/api/pro/contracts/mine'),

  listClients: () =>
    req<{ items: Array<{ id: number; name: string; email: string; source: string }> }>('/api/pro/clients'),

  milestoneAction: (body: Record<string, any>) =>
    req('/api/pro/milestones', { method: 'POST', body: JSON.stringify(body) }),

  listSiteLogs: (contract_id: number) =>
    req<{ items: any[] }>(`/api/pro/site_logs?contract_id=${contract_id}`),

  createSiteLog: (body: {
    contract_id: number;
    date?: string;
    stage: string;
    percent: number;
    note: string;
    photos?: string[];
  }) => req<{ site_log: any }>('/api/pro/site_logs', { method: 'POST', body: JSON.stringify(body) }),

  listConsultations: () => req<{ items: any[] }>('/api/pro/consultations'),

  consultationAction: (body: Record<string, any>) =>
    req('/api/pro/consultations', { method: 'POST', body: JSON.stringify(body) }),

  listPortfolio: (pro_id?: number) =>
    req<{ items: any[] }>(`/api/pro/portfolio${pro_id ? `?pro_id=${pro_id}` : ''}`),

  savePortfolioItem: (body: Record<string, any>) =>
    req('/api/pro/portfolio', { method: 'POST', body: JSON.stringify(body) }),

  getAvailability: (pro_id?: number) =>
    req<{ items: any[] }>(`/api/pro/availability${pro_id ? `?pro_id=${pro_id}` : ''}`),

  saveAvailability: (slots: Array<{ weekday: number; start_hhmm: string; end_hhmm: string }>) =>
    req<{ items: any[] }>('/api/pro/availability', { method: 'POST', body: JSON.stringify({ slots }) }),
};
