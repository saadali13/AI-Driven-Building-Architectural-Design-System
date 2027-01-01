import { apiFetch } from '../../services/apiService';
import { stripSecrets } from './stripSecrets';
import type { AdminScope } from './scopeUtils';

export type AdminErrorKind =
  | 'NOT_ENABLED'
  | 'FORBIDDEN'
  | 'CONFLICT'
  | 'VALIDATION'
  | 'RATE_LIMIT'
  | 'SERVER_ERROR';

export class AdminApiError extends Error {
  status: number;
  kind: AdminErrorKind;
  endpoint: string;
  requiredScope?: string;
  twoFactorRequired?: boolean;
  fieldErrors?: Record<string, string | string[]>;

  constructor(
    status: number,
    message: string,
    kind: AdminErrorKind,
    endpoint: string,
    opts?: { requiredScope?: string; twoFactorRequired?: boolean; fieldErrors?: Record<string, string | string[]> }
  ) {
    super(message);
    this.name = 'AdminApiError';
    this.status = status;
    this.kind = kind;
    this.endpoint = endpoint;
    this.requiredScope = opts?.requiredScope;
    this.twoFactorRequired = opts?.twoFactorRequired;
    this.fieldErrors = opts?.fieldErrors;
  }
}

export interface PaginatedResponse<T> {
  items: T[];
  page: number;
  page_size: number;
  total: number;
}

export interface PendingChangeResponse {
  pending_change_id: string | number;
  status: 'pending_approval';
}

export interface PendingChangeItem {
  id: string | number;
  action: string;
  summary: string;
  requested_by: { id: string | number; email: string; email_masked?: string };
  requested_at: number;
  required_scope: AdminScope;
  reason: string;
  diff?: Record<string, { old: unknown; new: unknown }>;
  can_approve?: boolean;
}

export interface AttentionItem {
  id?: string;
  kind: string;
  severity?: 'high' | 'medium' | 'low';
  title?: string;
  label?: string;
  count: number;
  link: string;
}

export interface AdminOverviewResponse {
  system_status?: 'green' | 'amber' | 'red';
  system_status_reason?: string;
  system?: {
    database?: string;
    database_ok?: boolean;
    database_ms?: number;
    ai_model_configured?: boolean;
    require_auth?: boolean;
    daily_limit?: number;
    workers?: number;
    maintenance_mode?: boolean;
    version?: string;
  };
  users: {
    total: number;
    new_7d: number;
    active_7d: number;
    suspended: number;
    by_role: Record<string, number>;
  };
  designs: {
    today: number;
    last_7d: number;
    last_30d: number;
    pass_rate_30d: number | null;
    avg_seconds_30d: number | null;
  };
  jobs?: {
    queued: number;
    running: number;
    failed_24h: number;
  };
  queues?: {
    pending_changes?: number;
    quota_hits_today?: number;
    open_verifications: number | null;
    open_complaints: number | null;
    reported_messages: number | null;
    pending_listings?: number | null;
    jobs_queued?: number;
    jobs_failed_24h?: number;
  };
  needs_attention?: AttentionItem[];
  attention?: AttentionItem[];
  series_30d: Array<{ day: string; designs: number; pass: number; signups: number }>;
}

export interface AdminAuditItem {
  id: number | string;
  at: number;
  actor: { id: number | string; email: string; email_masked?: string };
  scope_used?: string;
  action: string;
  action_label?: string;
  target_type: string;
  target_id: string;
  reason: string;
  ip?: string;
  result?: 'success' | 'denied';
  details: Record<string, unknown>;
  diff?: Record<string, { old: unknown; new: unknown }>;
}

export interface AdminUserItem {
  id: number | string;
  email: string;
  email_masked?: string;
  name: string;
  role: 'homeowner' | 'architect' | 'contractor' | 'provider' | 'admin' | string;
  verified?: boolean;
  status?: 'active' | 'suspended' | 'pending_email' | string;
  suspended: boolean;
  suspended_until?: number | null;
  suspended_reason?: string | null;
  created_at: number;
  last_seen_at: number | null;
  projects: number;
  designs_today: number;
  daily_limit?: number;
  designs_total: number;
  scopes?: AdminScope[];
}

export interface AdminUserDetailResponse {
  user: AdminUserItem;
  sessions: Array<{
    id: string;
    device: string;
    browser: string;
    last_active_at: number;
    ip?: string;
  }>;
  projects: Array<{
    root_id: string;
    title: string;
    status: string;
    latest_version: number;
    updated_at: number;
    deleted: boolean;
  }>;
  usage_30d: Array<{ day: string; designs: number }>;
  verification?: { id: string | number; kind: string; status: string } | null;
  complaints?: Array<{ id: string | number; subject: string; status: string; role: 'filed' | 'against' }>;
  recent_audit: AdminAuditItem[];
  timeline?: Array<{ at: number; event: string; detail?: string }>;
}

export interface AdminRolesResponse {
  platform_matrix: {
    capabilities: Array<string | { key: string; label: string }>;
    roles: Record<string, string[]>;
  };
  scopes: Array<{
    scope: AdminScope;
    description: string;
    holders: number;
  }>;
}

export interface AdminProjectItem {
  root_id: string;
  title: string;
  owner: { id: number | string; email: string; email_masked?: string };
  plot?: string;
  style?: string;
  status: 'PASS' | 'NEEDS_USER_CHOICE' | 'NO_VALID_DESIGN' | string;
  latest_version: number;
  versions: number;
  created_at: number;
  updated_at: number;
  deleted: boolean;
  reports_count?: number;
}

export interface AdminJobItem {
  job_id: string;
  owner: { id: number | string; email: string } | null;
  status: 'queued' | 'running' | 'done' | 'failed' | string;
  stage: string;
  progress: number;
  created_at: number;
  updated_at: number;
  seconds: number | null;
  error: string | null;
}

export interface QualityWatchItem {
  id: string;
  root_id: string | null;
  version?: number | null;
  title: string;
  issue: string;
  pattern?: string;
  occurrences: number;
  last_seen_at: number;
}

export interface AdminSystemStatusResponse {
  database: {
    provider: string;
    region: string;
    ok: boolean;
    latency_ms: number;
    table_counts: Record<string, number | null>;
    designs_stored: number;
    total_versions: number;
    counts_cached?: boolean;
  };
  rag: {
    index_used: string;
    bm25_docs: number | null;
    last_built: string | null;
    vector_docs: number | null;
    vector_backend: string | null;
    rag_ready: boolean;
    regulations_by_authority: Record<string, number>;
  };
  rebuild: {
    running: boolean;
    started_at: number | null;
    finished_at: number | null;
    last_error: string | null;
    last_result: string | null;
  };
  can_rebuild: boolean;
}

export interface SettingField {
  key: string;
  label: string;
  help?: string;
  type: 'bool' | 'int' | 'str' | 'list';
  constraints?: { min?: number; max?: number; max_len?: number; min_len?: number; choices?: string[]; min_items?: number; email?: boolean; date?: boolean };
  value: unknown;
  default: unknown;
  takes_effect?: string;
}

export interface AdminSettingsResponse {
  platform: SettingField[];
  security: SettingField[];
  features: SettingField[];
  branding: SettingField[];
  server_info: {
    database?: string;
    database_backend?: string;
    database_ok?: boolean;
    database_ms: number;
    storage_used_mb?: number;
    max_body_mb?: number;
    version?: string;
    uptime_s: number;
    allowed_origin: string;
    workers: number;
    ai_model_configured?: boolean;
  };
  can_edit?: boolean;
}

// Batch 2 & 3 Types (Part F complete coverage)
export interface AdminAnalyticsOverview {
  dau: number;
  wau: number;
  mau: number;
  signups: number;
  designs: number;
  pass_rate: number;
  avg_seconds: number;
  deltas?: Record<string, number>;
  series: Array<{ day: string; dau: number; signups: number; designs: number; pass: number }>;
}

export interface AdminVerificationItem {
  id: string | number;
  kind: 'architect' | 'contractor' | 'provider';
  applicant_name: string;
  applicant_email: string;
  registration_masked: string;
  status: string;
  assignee?: { id: string | number; name: string } | null;
  submitted_at: number;
  sla_breached?: boolean;
  valid_until?: string | null;
}

export function buildQuery(params: Record<string, string | number | boolean | undefined | null>): string {
  const qs = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v === undefined || v === null || v === '') continue;
    qs.set(k, String(v));
  }
  const s = qs.toString();
  return s ? `?${s}` : '';
}

async function adminRequest<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await apiFetch(path, init);
  } catch {
    throw new AdminApiError(0, 'Unable to reach admin endpoint.', 'NOT_ENABLED', path);
  }

  let body: any = null;
  const ct = res.headers.get('content-type') || '';
  if (ct.includes('application/json')) {
    try {
      body = await res.json();
    } catch {
      body = null;
    }
  } else {
    try {
      const txt = await res.text();
      body = txt ? { error: txt } : null;
    } catch {
      body = null;
    }
  }

  if (!res.ok) {
    const msg = body?.error || body?.detail || body?.message || `Request failed (${res.status})`;
    if (res.status === 404 || res.status === 501) {
      throw new AdminApiError(res.status, msg, 'NOT_ENABLED', path);
    }
    if (res.status === 403) {
      throw new AdminApiError(403, msg, 'FORBIDDEN', path, {
        requiredScope: body?.required_scope,
        twoFactorRequired: Boolean(body?.two_factor_required),
      });
    }
    if (res.status === 409) {
      throw new AdminApiError(409, msg, 'CONFLICT', path, { fieldErrors: body?.field_errors });
    }
    if (res.status === 422) {
      throw new AdminApiError(422, msg, 'VALIDATION', path, { fieldErrors: body?.field_errors });
    }
    if (res.status === 429) {
      throw new AdminApiError(429, msg, 'RATE_LIMIT', path);
    }
    throw new AdminApiError(res.status, msg, 'SERVER_ERROR', path);
  }

  return stripSecrets(body as T);
}

function postJson<T>(path: string, payload: unknown): Promise<T> {
  return adminRequest<T>(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export interface MarketRate {
  id: string; builder: string; city: string; scope: string; scope_label: string; tier: string;
  low: number | null; high: number | null; url: string; office: string; page_date: string; read_on: string;
  state: 'same' | 'changed' | 'no_page' | 'not_checked' | 'no_builder'; checked_on?: string; found: { low: number; high: number }[]; note: string;
}
export interface MarketRates { items: MarketRate[]; total: number; last_check: string | null; running: boolean; changed: number }

export const adminApi = {
  // Core (D0, D2)
  getOverview: () => adminRequest<AdminOverviewResponse>('/api/admin/overview'),
  getPendingChanges: () => adminRequest<{ items: PendingChangeItem[] }>('/api/admin/pending-changes'),
  approvePendingChange: (id: string | number, reason: string) =>
    postJson<{ ok: boolean }>('/api/admin/pending-change/approve', { id, reason }),
  rejectPendingChange: (id: string | number, reason: string) =>
    postJson<{ ok: boolean }>('/api/admin/pending-change/reject', { id, reason }),
  getAudit: (params: {
    actor_id?: string;
    action?: string;
    target_type?: string;
    target_id?: string;
    result?: string;
    from?: string;
    to?: string;
    page?: number;
    page_size?: number;
    sort?: string;
    q?: string;
  }) => adminRequest<PaginatedResponse<AdminAuditItem>>(`/api/admin/audit${buildQuery(params)}`),
  exportAuditCsv: async (params: Record<string, string | undefined>): Promise<Blob> => {
    const path = `/api/admin/audit/export${buildQuery(params)}`;
    let res: Response;
    try {
      res = await apiFetch(path);
    } catch {
      throw new AdminApiError(0, 'Unable to reach export endpoint.', 'NOT_ENABLED', path);
    }
    if (!res.ok) {
      if (res.status === 404 || res.status === 501) {
        throw new AdminApiError(res.status, 'Not enabled on the server yet.', 'NOT_ENABLED', path);
      }
      throw new AdminApiError(res.status, `Export failed (${res.status})`, 'SERVER_ERROR', path);
    }
    return res.blob();
  },

  // Analytics & Reports (D1, D16)
  getAnalyticsOverview: (params: { from?: string; to?: string; compare?: number }) =>
    adminRequest<AdminAnalyticsOverview>(`/api/admin/analytics/overview${buildQuery(params)}`),
  getAnalyticsFunnel: (params?: { from?: string; to?: string }) =>
    adminRequest<{ steps: Array<{ label: string; count: number }> }>(`/api/admin/analytics/funnel${buildQuery(params || {})}`),
  getAnalyticsQuality: (params?: { from?: string; to?: string }) =>
    adminRequest<Record<string, unknown>>(`/api/admin/analytics/quality${buildQuery(params || {})}`),
  getAnalyticsEngagement: (params?: { from?: string; to?: string }) =>
    adminRequest<Record<string, unknown>>(`/api/admin/analytics/engagement${buildQuery(params || {})}`),
  getAnalyticsAi: (params?: { from?: string; to?: string }) =>
    adminRequest<Record<string, unknown>>(`/api/admin/analytics/ai${buildQuery(params || {})}`),
  getReports: (params?: { page?: number; page_size?: number }) =>
    adminRequest<PaginatedResponse<Record<string, unknown>>>(`/api/admin/reports${buildQuery(params || {})}`),
  generateReport: (payload: { type: string; from?: string; to?: string; filters?: Record<string, unknown>; format: string; reason: string }) =>
    postJson<{ job_id: string }>('/api/admin/reports/generate', payload),
  downloadReport: (id: string | number) =>
    adminRequest<{ url: string; expires_at: string }>(`/api/admin/report/download${buildQuery({ id })}`),

  // Users & Roles (D3, D4)
  getUsers: (params: {
    q?: string;
    role?: string;
    status?: string;
    verified?: string;
    from?: string;
    to?: string;
    sort?: string;
    page?: number;
    page_size?: number;
  }) => adminRequest<PaginatedResponse<AdminUserItem>>(`/api/admin/users${buildQuery(params)}`),
  getUser: (id: string | number) =>
    adminRequest<AdminUserDetailResponse>(`/api/admin/user${buildQuery({ id })}`),
  setUserRole: (user_id: string | number, role: string, reason: string, notify?: { enabled: boolean; message?: string }) =>
    postJson<{ ok: boolean } | PendingChangeResponse>('/api/admin/user/role', { user_id, role, reason, notify }),
  suspendUser: (
    user_id: string | number,
    suspended: boolean,
    duration: '24h' | '7d' | '30d' | 'indefinite',
    reason: string,
    notify?: { enabled: boolean; message?: string }
  ) => postJson<{ ok: boolean }>('/api/admin/user/suspend', { user_id, suspended, duration, reason, notify }),
  logoutUser: (user_id: string | number, reason: string) =>
    postJson<{ ok: boolean }>('/api/admin/user/logout', { user_id, reason }),
  resetUserQuota: (user_id: string | number, reason: string) =>
    postJson<{ ok: boolean }>('/api/admin/user/reset-quota', { user_id, reason }),
  revokeUserSession: (user_id: string | number, session_id: string, reason: string) =>
    postJson<{ ok: boolean }>('/api/admin/user/session/revoke', { user_id, session_id, reason }),
  anonymiseUser: (user_id: string | number, reason: string) =>
    postJson<PendingChangeResponse>('/api/admin/user/anonymise', { user_id, reason }),
  getRoles: () => adminRequest<AdminRolesResponse>('/api/admin/roles'),
  getAdmins: () => adminRequest<{ items: AdminUserItem[] }>('/api/admin/admins'),
  setAdminScopes: (user_id: string | number, scopes: AdminScope[], reason: string) =>
    postJson<{ ok: boolean } | PendingChangeResponse>('/api/admin/admin/scopes', { user_id, scopes, reason }),

  // Verification (D5-D7)
  getVerifications: (params: { kind?: string; status?: string; assignee?: string; expiring_days?: number; q?: string; page?: number; page_size?: number }) =>
    adminRequest<PaginatedResponse<AdminVerificationItem>>(`/api/admin/verifications${buildQuery(params)}`),
  getVerification: (id: string | number) =>
    adminRequest<Record<string, unknown>>(`/api/admin/verification${buildQuery({ id })}`),
  getVerificationDocument: (id: string | number) =>
    adminRequest<{ url: string; expires_at: string | number; name?: string; mime?: string }>(`/api/admin/verification/document${buildQuery({ id })}`),
  assignVerification: (id: string | number, assignee_id: string | number, reason: string) =>
    postJson<{ ok: boolean }>('/api/admin/verification/assign', { id, assignee_id, reason }),
  saveVerificationChecklist: (id: string | number, items: Record<string, { ok: boolean; note?: string }>, reason: string) =>
    postJson<{ ok: boolean }>('/api/admin/verification/checklist', { id, items, reason }),
  addVerificationNote: (id: string | number, text: string, reason: string) =>
    postJson<{ ok: boolean }>('/api/admin/verification/note', { id, text, reason }),
  decideVerification: (payload: {
    id: string | number;
    decision: 'approve' | 'request_info' | 'reject' | 'revoke';
    valid_until?: string;
    message?: string;
    reason?: string;
    checklist?: Record<string, { ok: boolean; note?: string }>;
  }) =>
    postJson<{ ok?: boolean; success?: boolean; status?: string }>('/api/admin/verification/decide', payload),

  // Projects & Jobs (D8)
  getProjects: (params: { q?: string; status?: string; owner_id?: string; deleted?: string; reported?: string; sort?: string; page?: number; page_size?: number }) =>
    adminRequest<PaginatedResponse<AdminProjectItem>>(`/api/admin/projects${buildQuery(params)}`),
  viewProjectReadOnly: (root_id: string, reason: string) =>
    postJson<{ design_url: string; api_url?: string }>('/api/admin/project/view', { root_id, reason }),
  hideProject: (root_id: string, reason: string) =>
    postJson<{ ok: boolean }>('/api/admin/project/hide', { root_id, reason }),
  restoreProject: (root_id: string, reason: string) =>
    postJson<{ ok: boolean }>('/api/admin/project/restore', { root_id, reason }),
  getJobs: (params: { status?: string; q?: string; page?: number; page_size?: number }) =>
    adminRequest<PaginatedResponse<AdminJobItem>>(`/api/admin/jobs${buildQuery(params)}`),
  getQualityWatch: (params?: { page?: number; page_size?: number }) =>
    adminRequest<PaginatedResponse<QualityWatchItem>>(`/api/admin/quality-watch${buildQuery(params || {})}`),
  reportQualityWatch: (project_ids: string[], note: string, reason: string) =>
    postJson<{ ok: boolean }>('/api/admin/quality-watch/report', { project_ids, note, reason }),

  // Templates & Datasets (D9, D10)
  getTemplates: (params?: { status?: string; q?: string; page?: number; page_size?: number }) =>
    adminRequest<PaginatedResponse<Record<string, unknown>>>(`/api/admin/templates${buildQuery(params || {})}`),
  getTemplate: (id: string | number) =>
    adminRequest<Record<string, unknown>>(`/api/admin/template${buildQuery({ id })}`),
  saveTemplate: (template: Record<string, unknown>, reason: string) =>
    postJson<Record<string, unknown>>('/api/admin/template/save', { template, reason }),
  validateTemplate: (id: string | number, reason: string) =>
    postJson<{ job_id: string }>('/api/admin/template/validate', { id, reason }),
  publishTemplate: (id: string | number, reason: string) =>
    postJson<{ ok: boolean }>('/api/admin/template/publish', { id, reason }),
  unpublishTemplate: (id: string | number, reason: string) =>
    postJson<{ ok: boolean }>('/api/admin/template/unpublish', { id, reason }),
  archiveTemplate: (id: string | number, reason: string) =>
    postJson<{ ok: boolean }>('/api/admin/template/archive', { id, reason }),
  deleteTemplate: (id: string | number, reason: string) =>
    postJson<{ ok: boolean } | PendingChangeResponse>('/api/admin/template/delete', { id, reason }),
  setGalleryTemplate: (plot: string, template_id: string | number, reason: string) =>
    postJson<{ ok: boolean }>('/api/admin/gallery/set', { plot, template_id, reason }),
  getDatasetSources: (params?: { status?: string; authority?: string; page?: number; page_size?: number }) =>
    adminRequest<PaginatedResponse<Record<string, unknown>>>(`/api/admin/datasets/sources${buildQuery(params || {})}`),
  uploadDatasetSource: (formData: FormData) =>
    adminRequest<Record<string, unknown>>('/api/admin/datasets/source/upload', { method: 'POST', body: formData }),
  approveDatasetSource: (id: string | number, reason: string) =>
    postJson<{ ok: boolean }>('/api/admin/datasets/source/approve', { id, reason }),
  excludeDatasetSource: (id: string | number, reason: string) =>
    postJson<{ ok: boolean }>('/api/admin/datasets/source/exclude', { id, reason }),
  getDatasetIndex: () => adminRequest<Record<string, unknown>>('/api/admin/datasets/index'),
  rebuildDatasetIndex: (reason: string) =>
    postJson<{ job_id: string }>('/api/admin/datasets/index/rebuild', { reason }),
  testDatasetRetrieval: (question: string) =>
    postJson<{ results: Array<{ doc: string; score: number; source: string }> }>('/api/admin/datasets/retrieval-test', { question }),
  getVerifiedDesigns: (params?: { page?: number; page_size?: number }) =>
    adminRequest<PaginatedResponse<Record<string, unknown>>>(`/api/admin/datasets/verified-designs${buildQuery(params || {})}`),
  addVerifiedDesign: (root_id: string, version: number, reason: string) =>
    postJson<{ ok: boolean }>('/api/admin/datasets/verified-designs/add', { root_id, version, reason }),
  removeVerifiedDesign: (id: string | number, reason: string) =>
    postJson<{ ok: boolean }>('/api/admin/datasets/verified-designs/remove', { id, reason }),

  // Regulations & Costs (D11, D13)
  getRegulations: (params?: { authority?: string; topic?: string; verified?: string; q?: string; page?: number; page_size?: number }) =>
    adminRequest<PaginatedResponse<Record<string, unknown>>>(`/api/admin/regulations${buildQuery(params || {})}`),
  getRegulation: (id: string | number) =>
    adminRequest<Record<string, unknown>>(`/api/admin/regulation${buildQuery({ id })}`),
  proposeRegulation: (payload: Record<string, unknown>) =>
    postJson<PendingChangeResponse>('/api/admin/regulation/propose', payload),
  getRegulationImpact: (id: string | number, value: string | number) =>
    adminRequest<Record<string, unknown>>(`/api/admin/regulation/impact${buildQuery({ id, value })}`),
  getCostRates: (params?: { city?: string; status?: string; stale?: number; q?: string; page?: number; page_size?: number }) =>
    adminRequest<PaginatedResponse<Record<string, unknown>>>(`/api/admin/costs/rates${buildQuery(params || {})}`),
  getCostFactors: () => adminRequest<PaginatedResponse<Record<string, unknown>>>('/api/admin/costs/factors'),
  getCostAllowances: () => adminRequest<PaginatedResponse<Record<string, unknown>>>('/api/admin/costs/allowances'),
  getCostCities: () => adminRequest<PaginatedResponse<Record<string, unknown>>>('/api/admin/costs/cities'),
  getCostDetail: (id: string | number) =>
    adminRequest<Record<string, unknown>>(`/api/admin/cost${buildQuery({ id })}`),
  proposeCost: (payload: Record<string, unknown>) =>
    postJson<PendingChangeResponse>('/api/admin/cost/propose', payload),
  bulkUploadCosts: (csv: string, reason: string) =>
    postJson<{ rows: Array<{ row: number; ok: boolean; errors?: string[] }>; pending_change_id?: string | number }>(
      '/api/admin/costs/bulk-upload',
      { csv, reason }
    ),
  getCostImpact: (id: string | number, value: number) =>
    adminRequest<Record<string, unknown>>(`/api/admin/cost/impact${buildQuery({ id, value })}`),
  getCostSubmissions: (params?: { status?: string; city?: string; page?: number; page_size?: number }) =>
    adminRequest<PaginatedResponse<Record<string, unknown>>>(`/api/admin/costs/submissions${buildQuery(params || {})}`),
  decideCostSubmission: (payload: { id: string; decision: 'approve' | 'reject'; reason: string }) =>
    postJson<{ id: string; status: string; in_use?: boolean; sample_before_pkr?: number | null; sample_after_pkr?: number | null }>('/api/admin/costs/submission/decide', payload),
  withdrawCostSubmission: (id: string, reason: string) =>
    postJson<{ id: string; status: string }>('/api/admin/costs/submission/withdraw', { id, reason }),
  getMarketRates: () => adminRequest<MarketRates>('/api/admin/costs/market'),
  checkMarketRates: () => postJson<{ started: boolean }>('/api/admin/costs/market/check', {}),
  saveMarketRate: (payload: Record<string, unknown>) => postJson<{ id: string }>('/api/admin/costs/market/save', payload),
  getCostApplyPreview: () =>
    adminRequest<{ items: Array<Record<string, unknown>>; total: number }>('/api/admin/costs/apply-preview'),
  applyApprovedCosts: (reason: string) =>
    postJson<{ applied: number; versions: string[] }>('/api/admin/costs/apply-approved', { reason }),

  // AI Services (D12)
  getAiStatus: () => adminRequest<Record<string, unknown>>('/api/admin/ai'),
  saveAiSettings: (payload: Record<string, unknown>) =>
    postJson<{ ok?: boolean; success?: boolean; applied?: Record<string, unknown> }>('/api/admin/ai/settings', payload),
  replaceAiKey: (key: string, reason: string) =>
    postJson<{ ok: boolean; tested_at: string | number | null }>('/api/admin/ai/key', { key, reason }),
  testAiConnection: () =>
    postJson<{ ok: boolean; latency_ms?: number; model?: string; error?: string }>('/api/admin/ai/test', {}),

  // Marketplace, Moderation, Complaints (D14, D15, D17)
  getMarketplaceListings: (params?: Record<string, string | number | undefined>) =>
    adminRequest<PaginatedResponse<Record<string, unknown>>>(`/api/admin/marketplace/listings${buildQuery(params || {})}`),
  decideMarketplaceListing: (payload: { id: string | number; decision: string; message?: string; reason: string }) =>
    postJson<{ ok: boolean }>('/api/admin/marketplace/listing/decide', payload),
  getMarketplaceCategories: () => adminRequest<{ items: Array<Record<string, unknown>> }>('/api/admin/marketplace/categories'),
  saveMarketplaceCategory: (payload: Record<string, unknown>) =>
    postJson<{ ok: boolean }>('/api/admin/marketplace/category/save', payload),
  setMarketplaceFeatured: (category: string, listing_ids: Array<string | number>, reason: string) =>
    postJson<{ ok: boolean }>('/api/admin/marketplace/featured', { category, listing_ids, reason }),
  getMarketplaceReviews: (params?: { reported?: number; page?: number; page_size?: number }) =>
    adminRequest<PaginatedResponse<Record<string, unknown>>>(`/api/admin/marketplace/reviews${buildQuery(params || {})}`),
  hideMarketplaceReview: (id: string | number, reason: string, hidden = true) =>
    postJson<{ ok: boolean }>('/api/admin/marketplace/review/hide', { id, hidden, reason }),
  getModerationCases: (params?: { status?: string; type?: string; page?: number; page_size?: number }) =>
    adminRequest<PaginatedResponse<Record<string, unknown>>>(`/api/admin/moderation/cases${buildQuery(params || {})}`),
  getModerationCase: (id: string | number) =>
    adminRequest<Record<string, unknown>>(`/api/admin/moderation/case${buildQuery({ id })}`),
  decideModerationCase: (payload: { id: string | number; decision: string; message?: string; duration?: string; reason: string }) =>
    postJson<{ ok: boolean }>('/api/admin/moderation/case/decide', payload),
  getModerationRules: (test?: string) =>
    adminRequest<{ keywords: string[]; block_links?: boolean; flag_phone_numbers?: boolean; test?: unknown }>(`/api/admin/moderation/rules${buildQuery({ test })}`),
  saveModerationRules: (payload: { keywords: string[]; link_rules: { block_links: boolean; flag_phone_numbers: boolean }; reason: string }) =>
    postJson<{ ok: boolean }>('/api/admin/moderation/rules', payload),
  getComplaints: (params?: Record<string, string | number | undefined>) =>
    adminRequest<PaginatedResponse<Record<string, unknown>>>(`/api/admin/complaints${buildQuery(params || {})}`),
  getComplaint: (id: string | number) =>
    adminRequest<Record<string, unknown>>(`/api/admin/complaint${buildQuery({ id })}`),
  assignComplaint: (id: string | number, assignee_id: string | number, reason: string) =>
    postJson<{ ok: boolean }>('/api/admin/complaint/assign', { id, assignee_id, reason }),
  setComplaintPriority: (id: string | number, priority: string, reason: string) =>
    postJson<{ ok: boolean }>('/api/admin/complaint/priority', { id, priority, reason }),
  replyComplaint: (id: string | number, to: string, text: string, reason: string) =>
    postJson<{ ok: boolean }>('/api/admin/complaint/reply', { id, to, text, reason }),
  noteComplaint: (id: string | number, text: string, reason: string) =>
    postJson<{ ok: boolean }>('/api/admin/complaint/note', { id, text, reason }),
  setComplaintStatus: (id: string | number, status: string, reason: string, resolution?: string) =>
    postJson<{ ok: boolean }>('/api/admin/complaint/status', { id, status, resolution, reason }),

  // Settings (D18)
  getSettings: () => adminRequest<AdminSettingsResponse>('/api/admin/settings'),
  saveSettings: (section: string, changes: Record<string, unknown>, reason: string) =>
    postJson<{ applied: string[]; requires_restart: string[] }>('/api/admin/settings', { section, changes, reason }),
  getSystemStatus: () => adminRequest<AdminSystemStatusResponse>('/api/admin/system-status'),
  rebuildSystemIndex: (reason: string) =>
    postJson<{ success: boolean; rebuild: AdminSystemStatusResponse['rebuild'] }>('/api/admin/datasets/index/rebuild', { reason }),
};
