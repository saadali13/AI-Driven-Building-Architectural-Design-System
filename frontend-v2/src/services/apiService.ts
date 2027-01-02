import type { TriedChange } from '../features/homeowner/briefText';
import { authService } from '../auth/authService';
import { announceUpgrade, UpgradeRequiredError } from './upgrade';
import { secureFetch } from './csrf';
import { invalidateCache, swrFetch } from './swrCache';
import {
  DATABASE_UNREACHABLE_MESSAGE,
  isNetworkError,
  isUnreachableStatus,
  reportServerOffline,
  reportServerOnline,
  SERVER_UNREACHABLE_MESSAGE,
} from './serverStatus';

export interface BackendStatus {
  system: string;
  version: string;
  status: string;
  blender_available: boolean;
  cad_engine_ready: boolean;
  gemini_rag_engine?: boolean;
}

export interface GenerateDesignPayload {
  prompt: string;
  prompt_only?: boolean;
  reading?: any;
  plot_width?: number;
  plot_length?: number;
  floors?: number;
  bedrooms?: number;
  bathrooms?: number;
  style?: string;
  shape?: string;
  budget_tier?: string;
  currency?: string;
  seed?: number;
  strategy?: string;
  variant_index?: number;
  layout_option_id?: string;
  custom_room_dimensions?: any[];
  api_key?: string;
}

export interface LayoutPlanFloor {
  level: number;
  label?: string | null;
  rooms: { n: string; c: string; x: number; y: number; w: number; l: number; p?: [number, number][] }[];
}

export interface InterviewTurn {
  id: string;
  q: string;
  a: string;
  skipped?: boolean;
}

export interface InterviewReply {
  success: boolean;
  done: boolean;
  can_finish: boolean;
  asked: number;
  about_left: number;
  reflection?: string;
  summary: { label: string; value: string }[];
  question?: { id: string; question: string; why?: string; placeholder?: string; required?: boolean; options: { label: string; value: string; note?: string }[] };
  brief?: string;
  notes?: string[];
  assumed?: string[];
  error?: string;
  stages?: { id: string; label: string; state: 'done' | 'now' | 'open' }[];
  plot?: { w: number; l: number; box?: { x0: number; y0: number; x1: number; y1: number } | null; authority?: string; outline?: [number, number][] | null; road_side?: string | null };
}

/** One builder's rate for this house: printed on their website, or written in their ArchiCraft listing. */
export interface BuilderRate {
  id: string;
  builder: string;
  scope: string;
  scope_label: string;
  low: number;
  high: number;
  total_low: number;
  total_high: number;
  includes?: string;
  excludes?: string;
  page_date?: string;
  read_on?: string;
  office?: string;
  phone?: string;
  url?: string;
  note?: string;
  changed?: boolean;
  city?: string;
  price_text?: string;
  rating?: number | null;
  reviews?: number;
}

export interface BuilderRatesReply {
  success: boolean;
  published: {
    items: BuilderRate[]; status: string; note?: string | null; checked_on?: string | null;
    market?: Record<string, { builders: number; low: number; middle: number; high: number; total_low: number; total_middle: number; total_high: number }>;
  };
  listed: BuilderRate[];
}

export interface LayoutOptionItem {
  /** the stored layout this card shows; generation builds exactly this one */
  option_id?: string;
  key?: string;
  plan?: LayoutPlanFloor[];
  plot?: { w: number; l: number };
  facts?: { covered_sqft: number; largest_bedroom?: string | null; lounge?: string | null; bedrooms: number };
  points?: string[];
  front?: { id: string; label: string; wall: string; base: string; accent: string };
  label: string;
  variant_index: number;
  concept: {
    id: string;
    label?: string;
  } | string;
  corridor_fallback?: boolean;
  rooms_fingerprint?: string;
  stair?: string;
  porch?: string;
  room_count?: number;
}

export async function apiFetch(input: string, init: RequestInit = {}): Promise<Response> {
  // the session travels as an HttpOnly cookie; writes also carry the CSRF token (services/csrf.ts)
  let res: Response;
  try {
    res = await secureFetch(input, init);
  } catch (err) {
    if (isNetworkError(err)) {
      reportServerOffline();
      throw new Error(SERVER_UNREACHABLE_MESSAGE);
    }
    throw err;
  }
  if (isUnreachableStatus(res.status)) {
    reportServerOffline();
    if (res.status === 503) {
      const errData = await res.clone().json().catch(() => ({}));
      if (errData?.database_unavailable) {
        throw new Error(DATABASE_UNREACHABLE_MESSAGE);
      }
    }
    throw new Error(SERVER_UNREACHABLE_MESSAGE);
  }
  reportServerOnline();
  if (res.status === 401) {
    authService.triggerUnauthorized();
    throw new Error('Authentication required (HTTP 401).');
  }
  return res;
}

class ApiService {
  private baseUrl: string = '';

  async saveApiKey(apiKey: string): Promise<{ success: boolean; message?: string; error?: string }> {
    try {
      const res = await apiFetch(`${this.baseUrl}/api/config/api-key`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ api_key: apiKey }),
      });
      return await res.json();
    } catch (e: any) {
      return { success: false, error: e?.message || 'Failed to reach server' };
    }
  }

  async getStatus(): Promise<BackendStatus | null> {
    try {
      const res = await apiFetch(`${this.baseUrl}/api/status`, {
        method: 'GET',
        headers: { Accept: 'application/json' },
      });
      if (!res.ok) return null;
      return await res.json();
    } catch {
      return null;
    }
  }

  async generateDesign(payload: GenerateDesignPayload): Promise<any> {
    const res = await apiFetch(`${this.baseUrl}/api/generate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(payload),
    });

    if (!res.ok) {
      let errText = 'Server error';
      try {
        const errJson = await res.json();
        errText = errJson.error || errJson.message || JSON.stringify(errJson);
      } catch {
        errText = await res.text().catch(() => 'Server error');
      }
      throw new Error(`Generation failed (HTTP ${res.status}): ${errText}`);
    }

    const data = await res.json();
    if (data && data.success === false && !(data.conflicts && data.conflicts.length > 0) && !data.quality_gate && !data.layout_json) {
      throw new Error(data.error || data.message || 'Architectural generation returned an error');
    }
    return data;
  }

  async startGenerateJob(payload: GenerateDesignPayload): Promise<{ success: boolean; job_id: string; status?: string }> {
    const res = await apiFetch(`${this.baseUrl}/api/generate_job`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(payload),
    });

    if (res.status === 429) {
      const errJson = await res.json().catch(() => ({}));
      throw new Error(`QUOTA_429:${errJson.error || 'Daily design limit reached.'}`);
    }

    if (!res.ok) {
      let errText = 'Server error';
      try {
        const errJson = await res.json();
        errText = errJson.error || errJson.message || JSON.stringify(errJson);
      } catch {
        errText = await res.text().catch(() => 'Server error');
      }
      throw new Error(`Job start failed (HTTP ${res.status}): ${errText}`);
    }

    return await res.json();
  }

  async getDesignRules(projectId: string): Promise<any> {
    const res = await apiFetch(
      `${this.baseUrl}/api/design/rules?project_id=${encodeURIComponent(projectId)}`,
      { headers: { Accept: 'application/json' } }
    );
    if (!res.ok) {
      throw new Error(`Could not load design rules (HTTP ${res.status})`);
    }
    return await res.json();
  }

  async getGenerateStatus(jobId: string): Promise<any> {
    const res = await apiFetch(`${this.baseUrl}/api/generate_status?job_id=${encodeURIComponent(jobId)}`, {
      headers: { Accept: 'application/json' },
    });

    if (res.status === 404) {
      throw new Error('JOB_NOT_FOUND_404');
    }
    if (!res.ok) {
      throw new Error(`Status polling failed (HTTP ${res.status})`);
    }

    return await res.json();
  }

  private async postScript(path: string, payload: Record<string, any>): Promise<any> {
    const res = await apiFetch(`${this.baseUrl}${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(payload),
    });
    let data: any = null;
    try {
      data = await res.json();
    } catch {
      throw new Error(`Design script request failed (HTTP ${res.status})`);
    }
    if (!res.ok || (data && data.success === false)) {
      throw new Error((data && (data.error || data.message)) || `Design script request failed (HTTP ${res.status})`);
    }
    return data;
  }

  /** Tries the brief with the real engine: does it fit the plot, and which tested changes make it fit? */
  async checkBriefFit(prompt: string): Promise<{ ok?: boolean; changes?: TriedChange[]; notes?: string[]; checked?: boolean; message?: string }> {
    return this.postScript('/api/brief/fit', { prompt });
  }

  async readBrief(prompt: string): Promise<any> {
    return this.postScript('/api/brief/read', { prompt });
  }

  async getLayoutOptions(payload: {
    prompt: string;
    plot_width?: number;
    plot_length?: number;
    floors?: number;
    authority?: string;
    style?: string;
    max_options?: number;
    exclude_concepts?: string[];
    exclude_keys?: string[];
  }): Promise<{ success: boolean; options?: LayoutOptionItem[]; message?: string; error?: string }> {
    const res = await apiFetch(`${this.baseUrl}/api/layout_options`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || data?.success === false) {
      throw new Error(data?.error || data?.message || `Could not load layout options (HTTP ${res.status}).`);
    }
    return data;
  }

  async interviewTurn(payload: { brief: string; turns: InterviewTurn[]; finish?: boolean }): Promise<InterviewReply> {
    const res = await apiFetch(`${this.baseUrl}/api/interview/turn`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || data?.success === false) throw new Error(data?.error || `The interview could not continue (HTTP ${res.status}).`);
    return data;
  }

  async interviewBrief(payload: {
    prompt: string;
    history?: Array<{ role: string; text: string; topic?: string }>;
    message?: string;
    skipped?: string[];
    answers?: Record<string, string>;
    round_num?: number;
  }): Promise<any> {
    return this.postScript('/api/brief/interview', payload);
  }

  async runDesignScript(payload: Record<string, any>): Promise<any> {
    return this.postScript('/api/script/run', payload);
  }

  async converseDesignScript(payload: Record<string, any>): Promise<any> {
    return this.postScript('/api/script/converse', payload);
  }

  async regenerateDesign(payload: GenerateDesignPayload): Promise<any> {
    const res = await apiFetch(`${this.baseUrl}/api/regenerate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error(`Regeneration failed (HTTP ${res.status})`);
    return await res.json();
  }

  async regenerateWithImprovement(params: {
    plan_id: string;
    improvement_text: string;
    base_version?: number;
    mode?: 'EDIT_CURRENT' | 'REGENERATE_COMPLETE';
    script?: string;
    prompt?: string;
    plot_width?: number;
    plot_length?: number;
    floors?: number;
    bedrooms?: number;
    bathrooms?: number;
    style?: string;
    requirements?: any;
    history?: Array<{ role: string; text: string }>;
    choice?: { question_id: string; option_id: string } | number | string;
    layout_option_id?: string;
  }): Promise<any> {
    const res = await apiFetch(`${this.baseUrl}/api/regenerate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(params),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ error: 'Regeneration failed' }));
      throw new Error(err.error || `Regeneration failed (HTTP ${res.status})`);
    }
    return await res.json();
  }

  async getProject(projectId: string, version?: number): Promise<any> {
    const q = new URLSearchParams({ project_id: projectId });
    if (typeof version === 'number') q.set('version', String(version));
    const res = await apiFetch(`${this.baseUrl}/api/project?${q.toString()}`, {
      method: 'GET',
      headers: { Accept: 'application/json' },
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.error || `Could not load project (HTTP ${res.status})`);
    }
    return await res.json();
  }

  async getProjectVersions(projectId: string): Promise<any[]> {
    try {
      const res = await apiFetch(
        `${this.baseUrl}/api/project/versions?project_id=${encodeURIComponent(projectId)}`,
        { method: 'GET', headers: { Accept: 'application/json' } }
      );
      if (!res.ok) return [];
      const data = await res.json();
      return data.versions || [];
    } catch {
      return [];
    }
  }

  async fetchGeminiMarketRates(apiKey: string, city?: string): Promise<{ success: boolean; source: string; city: string; rates: Record<string, number> }> {
    const res = await apiFetch(`${this.baseUrl}/api/gemini/market-rates`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ api_key: apiKey, city: city || 'Islamabad / Lahore' }),
    });
    if (!res.ok) throw new Error(`Market rates fetch failed (HTTP ${res.status})`);
    return await res.json();
  }

  async calculateCost(params: {
    covered_area_sqft: number;
    floors: number;
    bedrooms: number;
    bathrooms: number;
    budget_tier?: string;
    currency?: string;
    custom_unit_prices?: Record<string, number>;
  }): Promise<any> {
    const res = await apiFetch(`${this.baseUrl}/api/cost-estimation`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(params),
    });
    if (!res.ok) throw new Error(`Cost calculation failed (HTTP ${res.status})`);
    return await res.json();
  }

  async exportFile(format: 'dxf' | 'svg' | 'pdf' | 'blend' | 'obj' | 'png', designData: any): Promise<{ blob: Blob; filename: string }> {
    const endpoint = `/api/export/${format}`;
    const res = await apiFetch(`${this.baseUrl}${endpoint}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(designData),
    });

    if (res.status === 402) {
      // the feature needs a paid plan: one app-wide dialog explains it (see components/UpgradePrompt)
      const j = await res.json().catch(() => ({}));
      const message = j.error || 'This export is part of a paid plan.';
      announceUpgrade({ message, feature: j.feature });
      throw new UpgradeRequiredError(message, j.feature);
    }
    if (!res.ok) {
      let detail = `HTTP ${res.status}`;
      try {
        const errJson = await res.json();
        detail = errJson.error || errJson.message || JSON.stringify(errJson);
      } catch {
        const txt = await res.text().catch(() => '');
        if (txt) detail = txt;
      }
      throw new Error(`Export failed for ${format.toUpperCase()}: ${detail}`);
    }

    const disposition = res.headers.get('Content-Disposition') || '';
    let filename = `design_export.${format === 'blend' ? 'blend' : format}`;
    const match = disposition.match(/filename=["']?([^"';]+)["']?/i);
    if (match && match[1]) filename = match[1];

    const blob = await res.blob();
    return { blob, filename };
  }

  async renameProject(projectId: string, title: string): Promise<any> {
    const res = await apiFetch(`${this.baseUrl}/api/projects/save`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ project_id: projectId, title }),
    });
    if (!res.ok) throw new Error('Failed to rename project');
    return await res.json();
  }

  async deleteProject(projectId: string): Promise<any> {
    const res = await apiFetch(`${this.baseUrl}/api/projects/delete`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ project_id: projectId }),
    });
    if (!res.ok) throw new Error('Failed to delete project from backend database');
    invalidateCache('api:projects');
    return await res.json();
  }

  async getProjects(): Promise<any[]> {
    return swrFetch('api:projects', async () => {
      const res = await apiFetch(`${this.baseUrl}/api/projects`, {
        method: 'GET',
        headers: { Accept: 'application/json' },
      });
      if (!res.ok) throw new Error('Failed to load projects from backend database');
      return await res.json();
    });
  }

  async getTemplates(): Promise<any[]> {
    return swrFetch('api:templates', async () => {
      const res = await apiFetch(`${this.baseUrl}/api/templates`, {
        method: 'GET',
        headers: { Accept: 'application/json' },
      });
      if (!res.ok) throw new Error('Failed to load templates');
      return await res.json();
    });
  }

  /** Copies a built template design into the user's projects (version 1). No AI call, no design credit. */
  async useTemplate(templateId: string): Promise<{ ok: boolean; status: number; data: any }> {
    const res = await apiFetch(`${this.baseUrl}/api/templates/use`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({ template_id: templateId }),
    });
    const data = await res.json().catch(() => ({}));
    return { ok: res.ok, status: res.status, data };
  }

  async getElevation(projectId: string, style: string): Promise<any> {
    const res = await apiFetch(
      `${this.baseUrl}/api/elevation?project_id=${encodeURIComponent(projectId)}&style=${encodeURIComponent(style)}`,
      { method: 'GET', headers: { Accept: 'application/json' } }
    );
    if (!res.ok) throw new Error(`Elevation request failed (HTTP ${res.status})`);
    return await res.json();
  }

  async swapStyle(payload: { project_id: string; style: string; version?: number }): Promise<any> {
    const res = await apiFetch(`${this.baseUrl}/api/design/style`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error(`Style swap failed (HTTP ${res.status})`);
    return await res.json();
  }

  /** Front styles drawn on THIS house (one per style), or one style's 5 variations when `style` is given. */
  async getFronts(projectId: string, style?: string): Promise<any> {
    const q = `project_id=${encodeURIComponent(projectId)}${style ? `&style=${encodeURIComponent(style)}` : ''}`;
    const res = await apiFetch(`${this.baseUrl}/api/fronts?${q}`, { method: 'GET', headers: { Accept: 'application/json' } });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || data?.success === false) throw new Error(data?.error || `Could not load front styles (HTTP ${res.status}).`);
    return data;
  }

  /** Apply a front style + variation: elevation, 3D and cost are redone together and kept as the next version. */
  async applyFront(payload: { project_id: string; recipe_key: string; variation: string; budget_tier?: string }): Promise<any> {
    const res = await apiFetch(`${this.baseUrl}/api/design/front`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || data?.success === false) throw new Error(data?.error || `Could not apply the front style (HTTP ${res.status}).`);
    return data;
  }

  async improvePrompt(
    prompt: string,
    opts?: { mode?: 'new' | 'refine' | 'variation'; brief?: string },
  ): Promise<any> {
    const res = await apiFetch(`${this.baseUrl}/api/prompt/improve`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({
        prompt,
        mode: opts?.mode ?? 'new',
        brief: opts?.brief,
      }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || data?.success === false) {
      throw new Error(data?.error || `Could not improve prompt (HTTP ${res.status}).`);
    }
    return data;
  }

  async readPlotImage(payload: { mime: string; data_base64: string }): Promise<any> {
    const res = await apiFetch(`${this.baseUrl}/api/plot/read-image`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || data?.success === false) {
      const err: any = new Error(
        data?.error || `Could not read plot image (HTTP ${res.status}).`
      );
      err.status = res.status;
      throw err;
    }
    return data;
  }

  async getPlanModel(projectId: string, version?: number): Promise<any> {
    const qs = new URLSearchParams({ project_id: projectId });
    if (version !== undefined) qs.set('version', String(version));
    const res = await apiFetch(`${this.baseUrl}/api/design/plan-model?${qs.toString()}`, {
      method: 'GET',
      headers: { Accept: 'application/json' },
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || data?.success === false) {
      throw new Error(data?.error || 'Could not load 2D vector plan model.');
    }
    return data;
  }

  async getPlanSheet(
    projectId: string,
    opts: { floor?: number; furnished?: boolean; text?: number; version?: number } = {}
  ): Promise<any> {
    const qs = new URLSearchParams({
      project_id: projectId,
      floor: String(opts.floor ?? 0),
      furnished: opts.furnished === false ? '0' : '1',
      text: String(opts.text ?? 1.5),
    });
    if (opts.version !== undefined) qs.set('version', String(opts.version));
    const res = await apiFetch(`${this.baseUrl}/api/design/plan-sheet?${qs.toString()}`, {
      method: 'GET',
      headers: { Accept: 'application/json' },
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || data?.success === false) {
      throw new Error(data?.error || `Could not load technical drawing sheet (HTTP ${res.status}).`);
    }
    return data;
  }

  async downloadPlanSheetSvg(
    projectId: string,
    opts: { floor?: number; furnished?: boolean; text?: number; version?: number } = {}
  ): Promise<Blob> {
    const qs = new URLSearchParams({
      project_id: projectId,
      floor: String(opts.floor ?? 0),
      furnished: opts.furnished === false ? '0' : '1',
      text: String(opts.text ?? 1.5),
      format: 'svg',
    });
    if (opts.version !== undefined) qs.set('version', String(opts.version));
    const res = await apiFetch(`${this.baseUrl}/api/design/plan-sheet?${qs.toString()}`, {
      method: 'GET',
      headers: { Accept: 'image/svg+xml, text/plain, */*' },
    });
    if (!res.ok) {
      throw new Error(`Could not download SVG sheet (HTTP ${res.status}).`);
    }
    return await res.blob();
  }

  async getSharesWithMe(): Promise<any[]> {
    const res = await apiFetch(`${this.baseUrl}/api/shares/with-me`, {
      method: 'GET',
      headers: { Accept: 'application/json' },
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data?.error || 'Could not load shared projects.');
    return Array.isArray(data?.items) ? data.items : [];
  }

  async getProjectShares(projectId: string): Promise<any[]> {
    const res = await apiFetch(
      `${this.baseUrl}/api/shares/project?project_id=${encodeURIComponent(projectId)}`,
      { method: 'GET', headers: { Accept: 'application/json' } }
    );
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data?.error || 'Could not load project shares.');
    return Array.isArray(data?.items) ? data.items : [];
  }

  async createShare(payload: {
    project_id: string;
    email?: string;
    listing_id?: string | number;
    message?: string;
  }): Promise<any> {
    const res = await apiFetch(`${this.baseUrl}/api/shares/create`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || data?.success === false) {
      const err: any = new Error(data?.error || 'Could not share this project.');
      err.status = res.status;
      throw err;
    }
    return data;
  }

  async revokeShare(shareId: number | string): Promise<any> {
    const res = await apiFetch(`${this.baseUrl}/api/shares/revoke`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({ share_id: shareId }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || data?.success === false) {
      throw new Error(data?.error || 'Could not revoke access.');
    }
    return data;
  }

  async getMyProfile(): Promise<any> {
    const res = await apiFetch(`${this.baseUrl}/api/me/profile`, {
      method: 'GET',
      headers: { Accept: 'application/json' },
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data?.error || 'Could not load profile.');
    return data;
  }

  async updateMyProfile(
    input: string | { name?: string; phone?: string; city?: string; bio?: string }
  ): Promise<any> {
    const payload =
      typeof input === 'string'
        ? { name: input }
        : Object.fromEntries(Object.entries(input).filter(([, v]) => v !== undefined));
    const res = await apiFetch(`${this.baseUrl}/api/me/profile`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || data?.success === false) {
      const err: any = new Error(data?.error || 'Could not update profile.');
      err.status = res.status;
      err.field_errors = data?.field_errors;
      throw err;
    }
    const existing = authService.getCurrentUser();
    if (existing) {
      authService.setCurrentUser({
        ...existing,
        name: data.name || existing.name,
        phone: data.phone ?? existing.phone,
      });
    }
    return data;
  }

  async changeMyPassword(currentPassword: string, newPassword: string): Promise<any> {
    const res = await apiFetch(`${this.baseUrl}/api/me/password`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({
        current_password: currentPassword,
        new_password: newPassword,
      }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || data?.success === false) {
      throw new Error(data?.error || 'Could not change password.');
    }
    // the server ended the other sessions and set a fresh session cookie for this device
    return data;
  }

  async emailPrefs(change?: { designs?: boolean; people?: boolean }): Promise<{ prefs: { designs: boolean; people: boolean }; email_ready?: boolean }> {
    const res = await apiFetch(`${this.baseUrl}/api/account/email-prefs`, change
      ? { method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'application/json' }, body: JSON.stringify(change) }
      : { headers: { Accept: 'application/json' } });
    if (!res.ok) throw new Error(`Your email settings could not be ${change ? 'saved' : 'loaded'} (HTTP ${res.status}).`);
    return res.json();
  }

  async builderRates(q: { city: string; sqft: number; marla?: number; tier?: string }): Promise<BuilderRatesReply> {
    const p = new URLSearchParams({ city: q.city, sqft: String(Math.round(q.sqft)), tier: q.tier || 'standard' });
    if (q.marla) p.set('marla', String(q.marla));
    const res = await apiFetch(`${this.baseUrl}/api/cost/builders?${p}`, { headers: { Accept: 'application/json' } });
    if (!res.ok) throw new Error(`The builders' rates could not be loaded (HTTP ${res.status}).`);
    return res.json();
  }

  async quickCost(payload: {
    plot_width_ft?: number;
    plot_length_ft?: number;
    covered_area_sqft?: number;
    storeys: number;
    bedrooms?: number;
    bathrooms?: number;
    tier: 'economy' | 'standard' | 'premium';
    city: string;
  }): Promise<any> {
    const body = Object.fromEntries(
      Object.entries(payload).filter(([, v]) => v !== undefined && v !== null && v !== '')
    );
    const res = await apiFetch(`${this.baseUrl}/api/cost/quick`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(body),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || data?.success === false) {
      const err: any = new Error(data?.error || 'Could not calculate cost estimate.');
      err.status = res.status;
      err.field_errors = data?.field_errors;
      throw err;
    }
    return data;
  }

  async getProjectsCosts(params: {
    ids: string[];
    tier?: 'economy' | 'standard' | 'premium';
    city?: string;
    detail?: boolean;
  }): Promise<any> {
    const qs = new URLSearchParams();
    qs.set('ids', params.ids.join(','));
    if (params.tier) qs.set('tier', params.tier);
    if (params.city) qs.set('city', params.city);
    if (params.detail) qs.set('detail', '1');
    const res = await apiFetch(`${this.baseUrl}/api/projects/costs?${qs.toString()}`, {
      headers: { Accept: 'application/json' },
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || data?.success === false) {
      throw new Error(data?.error || 'Could not load project costs.');
    }
    return data;
  }
}

export const apiService = new ApiService();
