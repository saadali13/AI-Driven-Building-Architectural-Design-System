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
  storeys?: number;
  style?: string;
  plot_width_ft?: number;
  plot_length_ft?: number;
  plot?: { width_ft?: number; length_ft?: number; label?: string; marla?: number };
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

/** The name of a design wherever it is shown: the name its owner gave it, else the name the engine gave it. */
export function getDesignTitle(d: any): string {
  const w = d?.plot?.width_ft || d?.plot_width_ft, l = d?.plot?.length_ft || d?.plot_length_ft;
  return d?.saved_title || d?.title || d?.name || d?.project_title || (w && l ? `${w}' x ${l}' house` : 'Your house');
}

/** The front that was drawn is more exact than the style word in the brief, so it is the style shown everywhere. */
export const getDesignStyle = (d: any): string => d?.front?.style || d?.style || '';

/** Seconds, milliseconds or an ISO date from the server. */
export function toDate(raw: string | number | null | undefined): Date | null {
  if (raw == null || raw === '') return null;
  const n = Number(raw);
  const d = new Date(Number.isFinite(n) && n > 0 ? (n < 1e11 ? n * 1000 : n) : raw);
  return Number.isNaN(d.getTime()) ? null : d;
}

export function getProjectPlanImage(p: BackendProjectItem): string | undefined {
  return p.images?.ground_furnishing || p.images?.ground || p.images?.composite;
}

export function getProject3DImage(p: BackendProjectItem): string | undefined {
  return (
    p.images?.['3d_front_right'] ||
    p.images?.view3d_front_right ||
    p.images?.['3d'] ||
    p.images?.three_d ||
    p.images?.render_3d ||
    p.images?.perspective
  );
}

export function getProjectDate(p: BackendProjectItem): string | undefined {
  const d = toDate(p.updated_at || p.updatedAt || p.created_at || p.createdAt || p.timestamp);
  return d?.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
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
