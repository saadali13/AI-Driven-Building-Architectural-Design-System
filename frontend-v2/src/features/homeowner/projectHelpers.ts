export interface BackendProjectItem {
  id?: string;
  project_id?: string;
  title?: string;
  name?: string;
  prompt?: string;
  brief?: string;
  status?: string;
  version?: number;
  floors?: number;
  style?: string;
  plot_width_ft?: number;
  plot_length_ft?: number;
  plot?: { width_ft?: number; length_ft?: number; label?: string };
  images?: Record<string, string>;
  total_cost_pkr?: number;
  design_cost?: { summary?: { grand_total_pkr?: number } };
  updatedAt?: string;
  updated_at?: string;
  createdAt?: string;
  created_at?: string;
  timestamp?: string;
}

const LAST_PROJECT_KEY = 'archicraft_v2_last_project_id';

export function getProjectId(p: BackendProjectItem): string {
  return p.project_id || p.id || '';
}

export function getProjectTitle(p: BackendProjectItem): string {
  return p.title || p.name || p.prompt?.slice(0, 48) || getProjectId(p) || 'Untitled Project';
}

export function getProjectPlanImage(p: BackendProjectItem): string | undefined {
  return p.images?.ground_furnishing || p.images?.ground || p.images?.composite;
}

export function getProject3DImage(p: BackendProjectItem): string | undefined {
  return (
    p.images?.['3d_front_right'] ||
    p.images?.['3d'] ||
    p.images?.three_d ||
    p.images?.render_3d ||
    p.images?.perspective
  );
}

export function getProjectDate(p: BackendProjectItem): string | undefined {
  const raw = p.updated_at || p.updatedAt || p.created_at || p.createdAt || p.timestamp;
  if (!raw) return undefined;
  // the server sends seconds for some lists and an ISO date for others
  const n = Number(raw);
  const d = new Date(Number.isFinite(n) && n > 0 && n < 1e11 ? n * 1000 : raw);
  return Number.isNaN(d.getTime()) ? undefined : d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
}

export function isDesignReady(p: BackendProjectItem): boolean {
  const st = (p.status || '').toUpperCase();
  return st === 'PASS' || st === 'COMPLETED' || st === 'APPROVED';
}

export function getLastProjectId(): string {
  try {
    return localStorage.getItem(LAST_PROJECT_KEY) || '';
  } catch {
    return '';
  }
}

export function setLastProjectId(projectId: string): void {
  if (!projectId) return;
  try {
    localStorage.setItem(LAST_PROJECT_KEY, projectId);
  } catch {
    // ignore storage errors
  }
}
