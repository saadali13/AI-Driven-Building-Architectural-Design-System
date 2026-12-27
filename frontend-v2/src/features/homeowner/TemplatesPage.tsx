import React, { useEffect, useState, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { LayoutGrid, RefreshCw, Search, Eye, PencilRuler, Hourglass } from 'lucide-react';
import {
  Button,
  Card,
  Badge,
  PageHeader,
  EmptyState,
  Skeleton,
  Modal,
} from '../../design-system';
import { apiService } from '../../services/apiService';
import { useAuth } from '../../auth/useAuth';

export interface TemplatePreview {
  key: string;
  url: string;
}

/** The finished design behind a template (built once by the administrator, no AI). */
export interface BuiltTemplateInfo {
  design_id: string;
  previews: TemplatePreview[];
  total_cost_pkr?: number | null;
  covered_sqft?: number | null;
  status?: string | null;
  storeys?: number | null;
  bedrooms?: number | null;
  note?: string | null;
  style?: string | null;
}

export interface BackendTemplateItem {
  id: string;
  name: string;
  category?: string;
  plot_dimensions_ft?: string;
  plot_width_ft?: number;
  plot_length_ft?: number;
  plot_area_sqft?: number;
  style?: string;
  floors?: number;
  bedrooms?: number;
  bathrooms?: number;
  covered_area_sqft?: number;
  description?: string;
  highlights?: string[];
  prompt?: string;
  built?: BuiltTemplateInfo | null;
}

const PREVIEW_LABELS: Record<string, string> = {
  elevation: 'Front elevation',
  elevation_side: 'Side elevation (corner)',
  view3d_front_right: '3D view',
  view3d_front_left: '3D view (left)',
  ground: 'Ground floor plan',
  groundFloor: 'Ground floor plan',
  first: 'First floor plan',
  firstFloor: 'First floor plan',
  all: 'All floors',
  multiFloor: 'All floors',
};

export function previewLabel(key: string): string {
  return PREVIEW_LABELS[key] || 'Drawing';
}

export function formatPkr(v?: number | null): string | null {
  if (v == null || !Number.isFinite(v) || v <= 0) return null;
  if (v >= 10_000_000) return `PKR ${(v / 10_000_000).toFixed(2)} crore`;
  if (v >= 100_000) return `PKR ${(v / 100_000).toFixed(1)} lakh`;
  return `PKR ${Math.round(v).toLocaleString()}`;
}

/** Facts on the card come from the built design when there is one, otherwise from the catalogue entry. */
function facts(tpl: BackendTemplateItem) {
  const b = tpl.built;
  return {
    floors: b?.storeys ?? tpl.floors,
    bedrooms: b?.bedrooms ?? tpl.bedrooms,
    covered: b?.covered_sqft,      // only a figure measured on finished drawings
    style: b?.style || tpl.style,
  };
}

export const TemplatesPage: React.FC<{ isPublic?: boolean }> = ({ isPublic = false }) => {
  const navigate = useNavigate();
  const { isAuthenticated, user } = useAuth();

  const [templates, setTemplates] = useState<BackendTemplateItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [category, setCategory] = useState<string>('all');
  const [search, setSearch] = useState<string>('');
  const [viewing, setViewing] = useState<BackendTemplateItem | null>(null);
  const [viewIdx, setViewIdx] = useState(0);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [useError, setUseError] = useState<string | null>(null);

  const loadTemplates = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiService.getTemplates();
      setTemplates(Array.isArray(data) ? data : []);
    } catch (e: any) {
      setError(e?.message || 'Could not load the templates.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let alive = true;
    apiService
      .getTemplates()
      .then((data) => {
        if (alive) setTemplates(Array.isArray(data) ? data : []);
      })
      .catch((e: any) => {
        if (alive) setError(e?.message || 'Could not load the templates.');
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, []);

  const categories = Array.from(new Set(templates.map((t) => t.category).filter(Boolean))) as string[];

  const filtered = templates.filter((t) => {
    if (category !== 'all' && t.category !== category) return false;
    if (search.trim()) {
      const q = search.toLowerCase();
      return (
        t.name.toLowerCase().includes(q) ||
        (t.style || '').toLowerCase().includes(q) ||
        (t.plot_dimensions_ft || '').toLowerCase().includes(q) ||
        (t.description || '').toLowerCase().includes(q)
      );
    }
    return true;
  });

  const isHomeowner = isAuthenticated && user?.role === 'customer';

  /** Copies the finished design into the user's projects and opens it in the workspace to change. */
  const handleUseDesign = async (tpl: BackendTemplateItem) => {
    setUseError(null);
    if (!isHomeowner) {
      navigate(`/login?returnTo=${encodeURIComponent('/app/homeowner/templates')}`);
      return;
    }
    setBusyId(tpl.id);
    try {
      const r = await apiService.useTemplate(tpl.id);
      if (r.ok && r.data?.project_id) {
        navigate(`/app/homeowner/workspace/${encodeURIComponent(r.data.project_id)}`);
        return;
      }
      if (r.status === 401) {
        navigate(`/login?returnTo=${encodeURIComponent('/app/homeowner/templates')}`);
        return;
      }
      setUseError(r.data?.error || 'This design could not be opened. Please try again.');
    } catch (e: any) {
      setUseError(e?.message || 'This design could not be opened. Please try again.');
    } finally {
      setBusyId(null);
    }
  };

  /** Only for a template whose design is not ready yet: start a new design from its brief. */
  const handleStartFromBrief = (tpl: BackendTemplateItem) => {
    const promptStr =
      tpl.prompt ||
      `${tpl.name} ${tpl.plot_dimensions_ft || ''}, ${tpl.floors || 2} storey, ${tpl.bedrooms || 3} bedrooms, ${tpl.style || 'modern'}`;
    const target = `/app/homeowner/new-design?templatePrompt=${encodeURIComponent(promptStr)}`;
    if (!isHomeowner) {
      navigate(`/login?returnTo=${encodeURIComponent(target)}`);
      return;
    }
    navigate(target);
  };

  const openViewer = (tpl: BackendTemplateItem) => {
    setViewIdx(0);
    setViewing(tpl);
  };

  const viewPreviews = viewing?.built?.previews || [];
  const current = viewPreviews[Math.min(viewIdx, Math.max(0, viewPreviews.length - 1))];

  return (
    <div className={isPublic ? 'max-w-7xl mx-auto px-4 sm:px-6 py-10 space-y-6' : 'space-y-6'}>
      <PageHeader
        title="Ready-made designs"
        description={
          templates.length > 0 && templates.every((t) => !t.built)
            ? 'Standard plots with a tested brief. Start from one and your house is drawn in a minute or two.'
            : 'Finished, checked designs with plans, elevation, 3D and cost. Open one, then change it in your workspace.'
        }
      />

      <Card padding="sm" className="flex flex-col sm:flex-row gap-3 items-stretch sm:items-center justify-between">
        <div className="relative flex-1">
          <Search className="h-4 w-4 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by name, style or plot size..."
            aria-label="Search templates"
            className="w-full pl-9 pr-3 py-2 text-xs bg-paper border border-line rounded-[6px] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          />
        </div>
        <div className="flex flex-wrap gap-1.5">
          <button
            type="button"
            onClick={() => setCategory('all')}
            className={`px-3 py-1.5 rounded-[6px] text-xs font-medium border cursor-pointer ${
              category === 'all' ? 'bg-ink-900 text-white border-ink-900' : 'bg-surface border-line text-ink-700'
            }`}
          >
            All ({templates.length})
          </button>
          {categories.map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => setCategory(cat)}
              className={`px-3 py-1.5 rounded-[6px] text-xs font-medium border cursor-pointer ${
                category === cat ? 'bg-ink-900 text-white border-ink-900' : 'bg-surface border-line text-ink-700'
              }`}
            >
              {cat.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())}
            </button>
          ))}
        </div>
      </Card>

      {useError && (
        <Card padding="sm" className="border-danger/40">
          <p role="alert" className="text-xs text-danger">{useError}</p>
        </Card>
      )}

      {loading && (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {[1, 2, 3].map((i) => (
            <Card key={i} padding="md" className="space-y-3">
              <Skeleton className="h-40 w-full" />
              <Skeleton className="h-5 w-2/3" />
              <Skeleton className="h-8 w-1/2" />
            </Card>
          ))}
        </div>
      )}

      {!loading && error && (
        <Card padding="lg" className="border-danger/40 space-y-3">
          <p className="text-sm font-semibold text-danger">Could not load templates</p>
          <p className="text-xs text-ink-700">{error}</p>
          <Button variant="secondary" size="sm" onClick={loadTemplates} leftIcon={<RefreshCw className="h-3.5 w-3.5" />}>
            Retry
          </Button>
        </Card>
      )}

      {!loading && !error && filtered.length === 0 && (
        <EmptyState
          icon={<LayoutGrid className="h-5 w-5" />}
          title="No templates found"
          description="No templates matched your search."
        />
      )}

      {!loading && !error && filtered.length > 0 && (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {filtered.map((tpl) => {
            const f = facts(tpl);
            const cover = tpl.built?.previews?.find((p) => p.key.startsWith('view3d')) || tpl.built?.previews?.[0];
            const cost = formatPkr(tpl.built?.total_cost_pkr);
            return (
              <Card key={tpl.id} padding="none" className="flex flex-col overflow-hidden">
                {cover ? (
                  <button
                    type="button"
                    onClick={() => openViewer(tpl)}
                    className="block aspect-[4/3] bg-paper border-b border-line cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                    aria-label={`View the design of ${tpl.name}`}
                  >
                    <img
                      src={cover.url}
                      alt={`${previewLabel(cover.key)} of ${tpl.name}`}
                      loading="lazy"
                      className="w-full h-full object-contain"
                    />
                  </button>
                ) : (
                  <div className="aspect-[4/3] bg-paper border-b border-line flex flex-col items-center justify-center gap-2 text-slate-500">
                    <Hourglass className="h-5 w-5" aria-hidden="true" />
                    <span className="text-xs">The drawings of this one are not ready yet</span>
                  </div>
                )}

                <div className="p-4 flex flex-col flex-1 justify-between gap-4">
                  <div className="space-y-2.5">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <h3 className="text-sm font-bold text-ink-900">{tpl.name}</h3>
                        <p className="text-xs text-slate-500 mt-0.5">
                          {tpl.plot_dimensions_ft ? `${tpl.plot_dimensions_ft} ft plot` : ''}
                          {f.covered ? ` · ${Math.round(f.covered).toLocaleString()} sq ft covered` : ''}
                        </p>
                      </div>
                      {f.style && <Badge tone="accent">{f.style}</Badge>}
                    </div>

                    <div className="flex flex-wrap gap-2 text-[11px] text-ink-700">
                      {f.floors != null && <span className="px-2 py-0.5 rounded bg-paper border border-line">{f.floors} {f.floors === 1 ? 'storey' : 'storeys'}</span>}
                      {f.bedrooms != null && <span className="px-2 py-0.5 rounded bg-paper border border-line">{f.bedrooms} bedrooms</span>}
                      {cost && <span className="px-2 py-0.5 rounded bg-paper border border-line">Est. {cost}</span>}
                    </div>

                    {tpl.built?.note && <p className="text-[11px] text-warning leading-relaxed">{tpl.built.note}</p>}

                    {tpl.description && (
                      <p className="text-xs text-slate-500 leading-relaxed line-clamp-2">{tpl.description}</p>
                    )}
                  </div>

                  <div className="pt-3 border-t border-line flex items-center justify-end gap-2">
                    {tpl.built ? (
                      <>
                        <Button variant="secondary" size="sm" onClick={() => openViewer(tpl)} leftIcon={<Eye className="h-3.5 w-3.5" />}>
                          View design
                        </Button>
                        <Button
                          variant="primary"
                          size="sm"
                          onClick={() => handleUseDesign(tpl)}
                          disabled={busyId !== null}
                          leftIcon={<PencilRuler className="h-3.5 w-3.5" />}
                        >
                          {busyId === tpl.id ? 'Opening…' : 'Use this design'}
                        </Button>
                      </>
                    ) : (
                      <Button variant="ghost" size="sm" onClick={() => handleStartFromBrief(tpl)}>
                        Design from this brief
                      </Button>
                    )}
                  </div>
                </div>
              </Card>
            );
          })}
        </div>
      )}

      <Modal
        open={viewing !== null}
        onClose={() => setViewing(null)}
        title={viewing?.name || 'Design'}
        description={
          viewing
            ? [
                viewing.plot_dimensions_ft ? `${viewing.plot_dimensions_ft} ft plot` : '',
                formatPkr(viewing.built?.total_cost_pkr) ? `estimated ${formatPkr(viewing.built?.total_cost_pkr)}` : '',
              ]
                .filter(Boolean)
                .join(' · ')
            : undefined
        }
        size="lg"
        footer={
          viewing?.built ? (
            <div className="flex justify-end gap-2">
              <Button variant="secondary" size="sm" onClick={() => setViewing(null)}>
                Close
              </Button>
              <Button
                variant="primary"
                size="sm"
                disabled={busyId !== null}
                onClick={() => viewing && handleUseDesign(viewing)}
                leftIcon={<PencilRuler className="h-3.5 w-3.5" />}
              >
                {busyId === viewing.id ? 'Opening…' : 'Use this design and change it'}
              </Button>
            </div>
          ) : undefined
        }
      >
        {current ? (
          <div className="space-y-3">
            <div className="bg-paper border border-line rounded-[6px] aspect-[4/3] flex items-center justify-center overflow-hidden">
              <img src={current.url} alt={`${previewLabel(current.key)} of ${viewing?.name}`} className="max-w-full max-h-full object-contain" />
            </div>
            <div className="flex flex-wrap gap-1.5" role="tablist" aria-label="Drawings">
              {viewPreviews.map((p, i) => (
                <button
                  key={p.key}
                  type="button"
                  role="tab"
                  aria-selected={i === viewIdx}
                  onClick={() => setViewIdx(i)}
                  className={`px-2.5 py-1 rounded-[6px] text-xs border cursor-pointer ${
                    i === viewIdx ? 'bg-ink-900 text-white border-ink-900' : 'bg-surface border-line text-ink-700'
                  }`}
                >
                  {previewLabel(p.key)}
                </button>
              ))}
            </div>
            <p className="text-xs text-slate-500">
              Using it makes your own copy. In the workspace you can ask for changes, try a variation or another front, then
              export the drawings.
            </p>
          </div>
        ) : (
          <p className="text-xs text-slate-500">The drawings of this design are not available yet.</p>
        )}
      </Modal>
    </div>
  );
};
