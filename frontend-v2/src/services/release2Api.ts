import { secureFetch } from './csrf';
import { invalidateCache, swrFetch } from './swrCache';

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

export interface R2DesignRef {
  project_id: string;
  design_id?: string;
  title?: string;
  relation?: string;
  authority?: string;
  plot?: string;
  has_drawings?: boolean;
}

export interface BudgetItem {
  id: number;
  project_id?: string | null;
  category: string;
  title: string;
  planned_pkr: number;
  spent_pkr: number;
  paid_on?: string | null;
  notes?: string | null;
  source?: 'user' | 'boq';
}

export interface BudgetSummary {
  planned_pkr: number;
  spent_pkr: number;
  remaining_pkr: number;
  percent_spent: number;
  over_budget: boolean;
  by_category: Array<{
    category: string;
    planned_pkr: number;
    spent_pkr: number;
    remaining_pkr: number;
    over_budget: boolean;
  }>;
}

export interface VaultFile {
  id: number;
  project_id?: string | null;
  title: string;
  kind: string;
  file_name: string;
  mime: string;
  size: number;
  created_at: number;
  mine: boolean;
  uploaded_by?: string;
  url: string;
}

export const release2Api = {
  getDesigns: () => swrFetch('r2:designs', () => req<{ designs: R2DesignRef[] }>('/api/r2/designs')),

  getBudget: (projectId?: string | null) =>
    swrFetch(`r2:budget:${projectId || 'all'}`, () =>
      req<{ items: BudgetItem[]; summary: BudgetSummary; categories: string[] }>(
        `/api/r2/budget${projectId ? `?project_id=${encodeURIComponent(projectId)}` : ''}`
      )
    ),
  saveBudgetItem: async (payload: {
    id?: number;
    project_id?: string | null;
    category: string;
    title: string;
    planned_pkr: number;
    spent_pkr: number;
    paid_on?: string;
    notes?: string;
  }) => {
    const res = await req<{ item: BudgetItem }>('/api/r2/budget', { method: 'POST', body: JSON.stringify(payload) });
    invalidateCache('r2:budget:');
    return res;
  },
  deleteBudgetItem: async (id: number) => {
    const res = await req('/api/r2/budget/delete', { method: 'POST', body: JSON.stringify({ id }) });
    invalidateCache('r2:budget:');
    return res;
  },
  importBudget: async (projectId: string, qualityTier = 'standard') => {
    const res = await req<{ items: BudgetItem[]; summary: BudgetSummary; estimate?: any }>(
      '/api/r2/budget/import',
      { method: 'POST', body: JSON.stringify({ project_id: projectId, quality_tier: qualityTier }) }
    );
    invalidateCache('r2:budget:');
    return res;
  },

  getTracker: () => swrFetch('r2:tracker', () => req<{ contracts: any[] }>('/api/r2/tracker')),

  getVault: (projectId?: string | null) =>
    swrFetch(`r2:vault:${projectId || 'all'}`, () =>
      req<{ files: VaultFile[]; kinds: string[]; used_bytes: number; max_file_bytes: number }>(
        `/api/r2/vault${projectId ? `?project_id=${encodeURIComponent(projectId)}` : ''}`
      )
    ),
  uploadVaultFile: (payload: {
    project_id?: string | null;
    title: string;
    kind: string;
    file_name: string;
    data_base64: string;
  }) => req<{ file: VaultFile }>('/api/r2/vault/upload', { method: 'POST', body: JSON.stringify(payload) }),
  deleteVaultFile: (id: number) =>
    req('/api/r2/vault/delete', { method: 'POST', body: JSON.stringify({ id }) }),

  getValidation: (filter: 'all' | 'failed' | 'unverified' = 'all') =>
    req<{ reports: any[] }>(`/api/r2/validation?filter=${encodeURIComponent(filter)}`),

  getTeam: () => req<{ members: any[]; trades: string[]; summary: any }>('/api/r2/team'),
  saveTeamMember: (payload: Record<string, any>) =>
    req('/api/r2/team', { method: 'POST', body: JSON.stringify(payload) }),
  deleteTeamMember: (id: number) =>
    req('/api/r2/team/delete', { method: 'POST', body: JSON.stringify({ id }) }),

  getEquipment: () => req<{ equipment: any[]; statuses: string[]; summary: any }>('/api/r2/equipment'),
  saveEquipment: (payload: Record<string, any>) =>
    req('/api/r2/equipment', { method: 'POST', body: JSON.stringify(payload) }),
  deleteEquipment: (id: number) =>
    req('/api/r2/equipment/delete', { method: 'POST', body: JSON.stringify({ id }) }),
};
