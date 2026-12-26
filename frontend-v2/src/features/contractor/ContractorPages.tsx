import React, { Suspense, lazy, useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  FileCheck2,
  Calculator,
  Package,
  Users,
  RefreshCw,
  Download,
  Search,
  Info,
  Building2,
} from 'lucide-react';
import {
  Button,
  Card,
  Badge,
  PageHeader,
  EmptyState,
  Skeleton,
  Select,
  Tabs,
  Input,
} from '../../design-system';
import { apiService } from '../../services/apiService';
import { formatPKRCurrency } from '../../domain/currency';
import { PlanViewer } from '../workspace/PlanViewer';
import { ElevationWorkspacePanel } from '../workspace/ElevationWorkspacePanel';

const House3DViewer = lazy(() => import('../../components/architectural/House3DViewer'));

type TierId = 'economy' | 'standard' | 'premium';

const CITY_OPTIONS = [
  { value: 'Lahore', label: 'Lahore' },
  { value: 'Karachi', label: 'Karachi' },
  { value: 'Islamabad', label: 'Islamabad' },
  { value: 'Rawalpindi', label: 'Rawalpindi' },
  { value: 'Faisalabad', label: 'Faisalabad' },
  { value: 'Multan', label: 'Multan' },
  { value: 'Peshawar', label: 'Peshawar' },
  { value: 'Quetta', label: 'Quetta' },
  { value: 'Sialkot', label: 'Sialkot' },
  { value: 'Gujranwala', label: 'Gujranwala' },
];

const TIER_OPTIONS = [
  { value: 'economy', label: 'Economy' },
  { value: 'standard', label: 'Standard' },
  { value: 'premium', label: 'Premium' },
];

interface SharedProjectOption {
  id: string;
  title: string;
  ownerName?: string;
  version?: number;
}

function useSharedContractorProjects() {
  const [projects, setProjects] = useState<SharedProjectOption[]>([]);
  const [selectedId, setSelectedId] = useState<string>('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const shares = await apiService.getSharesWithMe();
      const list = Array.isArray(shares) ? shares : [];
      const mapped: SharedProjectOption[] = list
        .map((s: any) => {
          const pid = String(s.project_id || s.project?.project_id || s.id || '');
          const title = String(s.project?.title || s.project_title || s.title || pid);
          return {
            id: pid,
            title,
            ownerName: s.owner_name || s.owner_email,
            version: Number(s.project?.latest_version || 1),
          };
        })
        .filter((x) => x.id);
      setProjects(mapped);
      if (mapped.length > 0) {
        setSelectedId((prev) => (prev && mapped.some((m) => m.id === prev) ? prev : mapped[0].id));
      }
    } catch (e: any) {
      setError(e?.message || 'Could not load shared projects.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const t = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(t);
  }, [load]);

  return { projects, selectedId, setSelectedId, loading, error, reload: load };
}

function useProjectCostDetail(projectId: string, tier: TierId, city: string) {
  const [costItem, setCostItem] = useState<any | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadCost = useCallback(async () => {
    if (!projectId) {
      setCostItem(null);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await apiService.getProjectsCosts({
        ids: [projectId],
        tier,
        city,
        detail: true,
      });
      const item = Array.isArray(res?.items) ? res.items[0] : null;
      if (!item || item.success === false) {
        setCostItem(null);
        setError(item?.error || 'Could not calculate cost for this project.');
      } else {
        setCostItem(item);
      }
    } catch (e: any) {
      setError(e?.message || 'Could not load cost breakdown.');
    } finally {
      setLoading(false);
    }
  }, [projectId, tier, city]);

  useEffect(() => {
    const t = window.setTimeout(() => void loadCost(), 0);
    return () => window.clearTimeout(t);
  }, [loadCost]);

  return { costItem, loading, error, reload: loadCost };
}

const SharedEmptyState: React.FC<{ icon: React.ReactNode }> = ({ icon }) => (
  <Card padding="lg" className="bg-white">
    <EmptyState
      icon={icon}
      title="No shared projects yet"
      description="No projects shared with you yet. Homeowners share designs from your listing."
      action={
        <Link to="/app/contractor/listings">
          <Button variant="primary" size="sm">Create your listing</Button>
        </Link>
      }
    />
  </Card>
);

const ProjectToolbar: React.FC<{
  projects: SharedProjectOption[];
  selectedId: string;
  onSelectProject: (id: string) => void;
  tier?: TierId;
  onTierChange?: (t: TierId) => void;
  city?: string;
  onCityChange?: (c: string) => void;
  rightSlot?: React.ReactNode;
}> = ({
  projects,
  selectedId,
  onSelectProject,
  tier,
  onTierChange,
  city,
  onCityChange,
  rightSlot,
}) => (
  <Card padding="md" className="bg-white">
    <div className="flex flex-wrap items-end justify-between gap-3">
      <div className="flex flex-wrap items-end gap-3 flex-1 min-w-0">
        <div className="w-full sm:w-72">
          <Select
            label="Shared project"
            value={selectedId}
            onChange={(e) => onSelectProject(e.target.value)}
            options={projects.map((p) => ({
              value: p.id,
              label: `${p.title}${p.ownerName ? ` — ${p.ownerName}` : ''}`,
            }))}
          />
        </div>
        {tier && onTierChange && (
          <div className="w-36">
            <Select
              label="Quality"
              value={tier}
              onChange={(e) => onTierChange(e.target.value as TierId)}
              options={TIER_OPTIONS}
            />
          </div>
        )}
        {city && onCityChange && (
          <div className="w-40">
            <Select
              label="City"
              value={city}
              onChange={(e) => onCityChange(e.target.value)}
              options={CITY_OPTIONS}
            />
          </div>
        )}
      </div>
      {rightSlot && <div className="shrink-0">{rightSlot}</div>}
    </div>
  </Card>
);

export const ContractorDrawingsPage: React.FC = () => {
  const { projects, selectedId, setSelectedId, loading, error, reload } = useSharedContractorProjects();
  const [viewTab, setViewTab] = useState<'2d' | 'elevation' | '3d'>('2d');
  const [designLoading, setDesignLoading] = useState(false);
  const [designError, setDesignError] = useState<string | null>(null);
  const [design, setDesign] = useState<any | null>(null);

  useEffect(() => {
    if (!selectedId) return;
    let alive = true;
    const t = window.setTimeout(() => {
      setDesignLoading(true);
      setDesignError(null);
      apiService
        .getProject(selectedId)
        .then((payload) => {
          if (!alive) return;
          setDesign(payload?.design ?? payload);
        })
        .catch((e: any) => {
          if (alive) setDesignError(e?.message || 'Could not load project drawings.');
        })
        .finally(() => {
          if (alive) setDesignLoading(false);
        });
    }, 0);
    return () => {
      alive = false;
      window.clearTimeout(t);
    };
  }, [selectedId]);

  return (
    <div className="space-y-5 max-w-[1200px]">
      <PageHeader
        title="Approved Drawings"
        description="Inspect shared floor plans, front elevations, 3D models, and review comments."
        badge={<Badge tone="neutral">View only</Badge>}
      />

      {loading && <Skeleton className="h-64 w-full" />}
      {!loading && error && (
        <Card padding="lg" className="border-danger/40 bg-red-50/50 space-y-3">
          <p className="text-xs text-danger">{error}</p>
          <Button variant="secondary" size="sm" onClick={reload} leftIcon={<RefreshCw className="h-3.5 w-3.5" />}>
            Retry
          </Button>
        </Card>
      )}
      {!loading && !error && projects.length === 0 && (
        <SharedEmptyState icon={<FileCheck2 className="h-5 w-5" />} />
      )}

      {!loading && !error && projects.length > 0 && (
        <>
          <ProjectToolbar
            projects={projects}
            selectedId={selectedId}
            onSelectProject={setSelectedId}
            rightSlot={
              <Tabs
                activeId={viewTab}
                onChange={(id) => setViewTab(id as '2d' | 'elevation' | '3d')}
                items={[
                  { id: '2d', label: '2D Plan & Comments' },
                  { id: 'elevation', label: 'Elevation' },
                  { id: '3d', label: '3D Model' },
                ]}
              />
            }
          />

          {designLoading && <Skeleton className="h-[460px] w-full rounded-[12px]" />}
          {!designLoading && designError && (
            <Card padding="lg" className="border-danger/40 bg-red-50/50 text-xs text-danger">
              {designError}
            </Card>
          )}
          {!designLoading && !designError && design && (
            <>
              {viewTab === '2d' && (
                <PlanViewer
                  projectId={selectedId}
                  design={design}
                  version={Number(design.version || 1)}
                  readOnly
                />
              )}
              {viewTab === 'elevation' && (
                <ElevationWorkspacePanel
                  design={design}
                  version={Number(design.version || 1)}
                  readOnly
                />
              )}
              {viewTab === '3d' && (
                <Card padding="lg" className="space-y-3 bg-white">
                  <div className="flex items-center justify-between border-b border-line pb-2">
                    <h2 className="text-sm font-bold text-ink-900">3D Model</h2>
                    <Badge tone="neutral">View only</Badge>
                  </div>
                  {design.scene3d_url ? (
                    <Suspense fallback={<Skeleton className="h-[480px] w-full" />}>
                      <House3DViewer sceneUrl={design.scene3d_url} />
                    </Suspense>
                  ) : (
                    <p className="text-xs text-[var(--text-2)]">No 3D scene available on this project.</p>
                  )}
                </Card>
              )}
            </>
          )}
        </>
      )}
    </div>
  );
};

export const ContractorBoqPage: React.FC = () => {
  const { projects, selectedId, setSelectedId, loading, error, reload } = useSharedContractorProjects();
  const [tier, setTier] = useState<TierId>('standard');
  const [city, setCity] = useState('Lahore');
  const [search, setSearch] = useState('');
  const { costItem, loading: costLoading, error: costError, reload: reloadCost } = useProjectCostDetail(
    selectedId,
    tier,
    city
  );

  const groupedBoq = useMemo(() => {
    const boq: any[] = Array.isArray(costItem?.boq) ? costItem.boq : [];
    const q = search.trim().toLowerCase();
    const filtered = q
      ? boq.filter(
          (r) =>
            String(r.item || '').toLowerCase().includes(q) ||
            String(r.group || '').toLowerCase().includes(q)
        )
      : boq;
    const map = new Map<string, { group: string; rows: any[]; subtotal: number }>();
    for (const row of filtered) {
      const grp = String(row.group || 'General');
      if (!map.has(grp)) map.set(grp, { group: grp, rows: [], subtotal: 0 });
      const entry = map.get(grp)!;
      entry.rows.push(row);
      entry.subtotal += Number(row.amount_pkr || 0);
    }
    return Array.from(map.values());
  }, [costItem, search]);

  const handleExportCsv = () => {
    if (!costItem || !Array.isArray(costItem.boq)) return;
    const header = ['Group', 'Item', 'Quantity', 'Unit', 'Rate (PKR)', 'Amount (PKR)', 'Rate Source', 'Quantity Basis'];
    const lines = [header.join(',')];
    for (const r of costItem.boq) {
      const cells = [
        r.group || '',
        r.item || '',
        r.quantity ?? '',
        r.unit || '',
        r.rate_pkr ?? '',
        r.amount_pkr ?? '',
        r.rate_source || '',
        r.quantity_basis || '',
      ].map((v) => `"${String(v).replace(/"/g, '""')}"`);
      lines.push(cells.join(','));
    }
    const blob = new Blob([lines.join('\n')], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `boq_${selectedId}_${city.toLowerCase()}_${tier}.csv`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-5 max-w-[1200px]">
      <PageHeader
        title="Bill of Quantities (BOQ)"
        description="Quantity-measured materials, labour, and sourced PKR rates for shared designs."
        badge={<Badge tone="neutral">View only</Badge>}
        actions={<Badge tone="warning">Estimate, not a contractor's quotation</Badge>}
      />

      {loading && <Skeleton className="h-64 w-full" />}
      {!loading && error && (
        <Card padding="lg" className="border-danger/40 bg-red-50/50 space-y-3">
          <p className="text-xs text-danger">{error}</p>
          <Button variant="secondary" size="sm" onClick={reload} leftIcon={<RefreshCw className="h-3.5 w-3.5" />}>
            Retry
          </Button>
        </Card>
      )}
      {!loading && !error && projects.length === 0 && (
        <SharedEmptyState icon={<Calculator className="h-5 w-5" />} />
      )}

      {!loading && !error && projects.length > 0 && (
        <>
          <ProjectToolbar
            projects={projects}
            selectedId={selectedId}
            onSelectProject={setSelectedId}
            tier={tier}
            onTierChange={setTier}
            city={city}
            onCityChange={setCity}
            rightSlot={
              <Button
                variant="secondary"
                size="sm"
                disabled={!costItem?.boq?.length}
                onClick={handleExportCsv}
                leftIcon={<Download className="h-3.5 w-3.5" />}
              >
                Export CSV
              </Button>
            }
          />

          {costLoading && <Skeleton className="h-64 w-full rounded-[12px]" />}
          {!costLoading && costError && (
            <Card padding="lg" className="border-danger/40 bg-red-50/50 space-y-2">
              <p className="text-xs text-danger">{costError}</p>
              <Button variant="secondary" size="sm" onClick={reloadCost}>Retry</Button>
            </Card>
          )}

          {!costLoading && !costError && costItem && (
            <div className="space-y-4">
              {/* Summary Strip */}
              <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
                <Card padding="md" className="bg-white">
                  <p className="text-[11px] text-[var(--text-2)]">Grand total</p>
                  <p className="text-sm font-bold font-mono text-ink-900 mt-1 tabular-nums">
                    {formatPKRCurrency(Number(costItem.summary?.grand_total_pkr || 0))}
                  </p>
                </Card>
                <Card padding="md" className="bg-white">
                  <p className="text-[11px] text-[var(--text-2)]">Per sq ft</p>
                  <p className="text-sm font-bold font-mono text-ink-900 mt-1 tabular-nums">
                    PKR {Number(costItem.summary?.per_sqft_pkr || 0).toLocaleString('en-IN')} / sq ft
                  </p>
                </Card>
                <Card padding="md" className="bg-white">
                  <p className="text-[11px] text-[var(--text-2)]">Covered area</p>
                  <p className="text-sm font-bold font-mono text-ink-900 mt-1 tabular-nums">
                    {Number(costItem.summary?.covered_sqft || 0).toLocaleString()} sq ft
                  </p>
                </Card>
                <Card padding="md" className="bg-white">
                  <p className="text-[11px] text-[var(--text-2)]">Incl. front works</p>
                  <p className="text-sm font-bold font-mono text-ink-900 mt-1 tabular-nums">
                    {formatPKRCurrency(Number(costItem.summary?.grand_total_with_front_works_pkr || 0))}
                  </p>
                </Card>
              </div>

              {/* Search + Grouped Table */}
              <Card padding="none" className="overflow-hidden bg-white">
                <div className="p-3 border-b border-[var(--border)] flex flex-wrap items-center justify-between gap-3">
                  <div className="relative w-full sm:w-72">
                    <Search className="h-3.5 w-3.5 text-[var(--text-2)] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                    <Input
                      aria-label="Search BOQ items"
                      placeholder="Filter BOQ items or groups…"
                      value={search}
                      onChange={(e) => setSearch(e.target.value)}
                      className="pl-8"
                    />
                  </div>
                  <span className="text-xs text-[var(--text-2)]">
                    {costItem.boq?.length || 0} line items · Estimate, not a contractor's quotation
                  </span>
                </div>

                <div className="max-h-[540px] overflow-auto">
                  <table className="w-full text-xs text-left">
                    <thead className="bg-paper text-[var(--text-2)] sticky top-0 z-10 border-b border-[var(--border)]">
                      <tr>
                        <th className="p-3 font-medium">Item</th>
                        <th className="p-3 font-medium text-right">Quantity</th>
                        <th className="p-3 font-medium text-right">Rate (PKR)</th>
                        <th className="p-3 font-medium text-right">Amount (PKR)</th>
                        <th className="p-3 font-medium">Source</th>
                      </tr>
                    </thead>
                    <tbody>
                      {groupedBoq.map((grp) => (
                        <React.Fragment key={grp.group}>
                          <tr className="bg-[#FAF8F5] border-y border-[var(--border)]">
                            <td colSpan={3} className="px-3 py-2 font-bold text-ink-900">
                              {grp.group}
                            </td>
                            <td className="px-3 py-2 text-right font-mono font-bold text-ink-900 tabular-nums">
                              {formatPKRCurrency(grp.subtotal)}
                            </td>
                            <td />
                          </tr>
                          {grp.rows.map((r, idx) => (
                            <tr key={`${grp.group}-${r.item}-${idx}`} className="border-b border-[var(--border)]/60 hover:bg-paper/40">
                              <td className="px-3 py-2.5">
                                <p className="font-medium text-ink-900">{r.item}</p>
                                {r.quantity_basis && (
                                  <p className="text-[11px] text-[var(--text-2)]">{r.quantity_basis}</p>
                                )}
                              </td>
                              <td className="px-3 py-2.5 text-right font-mono tabular-nums whitespace-nowrap">
                                {Number(r.quantity || 0).toLocaleString()} {r.unit || ''}
                              </td>
                              <td className="px-3 py-2.5 text-right font-mono tabular-nums whitespace-nowrap">
                                {r.rate_pkr == null ? '—' : Number(r.rate_pkr).toLocaleString('en-IN')}
                              </td>
                              <td className="px-3 py-2.5 text-right font-mono font-semibold text-ink-900 tabular-nums whitespace-nowrap">
                                {r.amount_pkr == null ? '—' : formatPKRCurrency(Number(r.amount_pkr))}
                              </td>
                              <td className="px-3 py-2.5 text-[11px] text-[var(--text-2)]">
                                {r.rate_source ? (
                                  <span title={r.rate_source} className="inline-flex items-center gap-1 max-w-[200px] truncate cursor-help">
                                    <Info className="h-3 w-3 shrink-0 text-accent" />
                                    <span className="truncate">{r.rate_source}</span>
                                  </span>
                                ) : (
                                  '—'
                                )}
                              </td>
                            </tr>
                          ))}
                        </React.Fragment>
                      ))}
                    </tbody>
                    <tfoot className="bg-paper border-t-2 border-[var(--border)] text-xs">
                      <tr>
                        <td colSpan={3} className="px-3 py-2 font-medium text-[var(--text-2)]">
                          Contingency ({costItem.summary?.contingency_pct ?? 5}% — {costItem.summary?.contingency_basis || 'engineering default'})
                        </td>
                        <td className="px-3 py-2 text-right font-mono font-semibold tabular-nums">
                          {formatPKRCurrency(Number(costItem.summary?.contingency_pkr || 0))}
                        </td>
                        <td />
                      </tr>
                      <tr>
                        <td colSpan={3} className="px-3 py-2 font-bold text-ink-900">Grand Total</td>
                        <td className="px-3 py-2 text-right font-mono font-bold text-ink-900 tabular-nums">
                          {formatPKRCurrency(Number(costItem.summary?.grand_total_pkr || 0))}
                        </td>
                        <td />
                      </tr>
                      <tr>
                        <td colSpan={3} className="px-3 py-2 font-medium text-[var(--text-2)]">
                          Front works allowance (gate, paving, landscaping)
                        </td>
                        <td className="px-3 py-2 text-right font-mono font-semibold tabular-nums">
                          {formatPKRCurrency(Number(costItem.summary?.front_works_allowance_pkr || 0))}
                        </td>
                        <td />
                      </tr>
                    </tfoot>
                  </table>
                </div>
              </Card>

              {Array.isArray(costItem.unpriced) && costItem.unpriced.length > 0 && (
                <Card padding="md" className="bg-amber-50 border-amber-200 text-xs text-amber-900">
                  <span className="font-semibold">Unpriced items (awaiting contractor quote): </span>
                  {costItem.unpriced.join(', ')}
                </Card>
              )}

              {Array.isArray(costItem.notes) && costItem.notes.length > 0 && (
                <Card padding="md" className="bg-white">
                  <ul className="list-disc pl-4 space-y-1 text-xs text-[var(--text-2)]">
                    {costItem.notes.map((n: string, i: number) => (
                      <li key={i}>{n}</li>
                    ))}
                  </ul>
                </Card>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
};

export const ContractorMaterialsPage: React.FC = () => {
  const { projects, selectedId, setSelectedId, loading, error, reload } = useSharedContractorProjects();
  const [tier, setTier] = useState<TierId>('standard');
  const [city, setCity] = useState('Lahore');
  const { costItem, loading: costLoading, error: costError } = useProjectCostDetail(selectedId, tier, city);

  const materialRows = useMemo(() => {
    const boq: any[] = Array.isArray(costItem?.boq) ? costItem.boq : [];
    return boq.filter((b) => {
      const g = String(b.group || '').toLowerCase();
      const it = String(b.item || '').toLowerCase();
      return !(g.includes('labour') || it.includes('labour') || it.includes('mason'));
    });
  }, [costItem]);

  const perFloor: any[] = Array.isArray(costItem?.quantities?.per_floor) ? costItem.quantities.per_floor : [];
  const finishEntries = Object.entries(costItem?.quantities?.finish_sqft || {});

  return (
    <div className="space-y-5 max-w-[1200px]">
      <PageHeader
        title="Material Estimation"
        description="Material quantities, per-floor breakdowns, and finish areas measured from shared plans."
        badge={<Badge tone="neutral">View only</Badge>}
        actions={<Badge tone="warning">Estimate, not a contractor's quotation</Badge>}
      />

      {loading && <Skeleton className="h-64 w-full" />}
      {!loading && error && (
        <Card padding="lg" className="border-danger/40 bg-red-50/50 space-y-3">
          <p className="text-xs text-danger">{error}</p>
          <Button variant="secondary" size="sm" onClick={reload}>Retry</Button>
        </Card>
      )}
      {!loading && !error && projects.length === 0 && (
        <SharedEmptyState icon={<Package className="h-5 w-5" />} />
      )}

      {!loading && !error && projects.length > 0 && (
        <>
          <ProjectToolbar
            projects={projects}
            selectedId={selectedId}
            onSelectProject={setSelectedId}
            tier={tier}
            onTierChange={setTier}
            city={city}
            onCityChange={setCity}
          />

          {costLoading && <Skeleton className="h-64 w-full rounded-[12px]" />}
          {!costLoading && costError && (
            <Card padding="lg" className="border-danger/40 bg-red-50/50 text-xs text-danger">
              {costError}
            </Card>
          )}

          {!costLoading && !costError && costItem && (
            <div className="space-y-5">
              {/* Material Item Cards */}
              <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
                {materialRows.map((m, i) => (
                  <Card key={`${m.item}-${i}`} padding="md" className="bg-white space-y-1.5">
                    <div className="flex items-start justify-between gap-2">
                      <p className="text-xs font-bold text-ink-900">{m.item}</p>
                      <Badge tone="neutral">{m.group}</Badge>
                    </div>
                    <p className="text-sm font-mono font-bold text-ink-900 tabular-nums">
                      {Number(m.quantity || 0).toLocaleString()} {m.unit}
                    </p>
                    <p className="text-xs font-mono text-accent font-semibold tabular-nums">
                      {m.amount_pkr == null ? 'Unpriced' : formatPKRCurrency(Number(m.amount_pkr))}
                    </p>
                    {m.rate_source && (
                      <p className="text-[11px] text-[var(--text-2)] truncate" title={m.rate_source}>
                        {m.rate_source}
                      </p>
                    )}
                  </Card>
                ))}
              </div>

              {/* Per-floor quantities + Finishes by material */}
              <div className="grid lg:grid-cols-12 gap-4 items-start">
                <Card padding="lg" className="lg:col-span-7 bg-white space-y-3">
                  <div className="flex items-center gap-2">
                    <Building2 className="h-4 w-4 text-accent" />
                    <h2 className="text-sm font-bold text-ink-900">Per-floor quantities</h2>
                  </div>
                  <div className="overflow-x-auto">
                    <table className="w-full text-xs text-left">
                      <thead className="bg-paper text-[var(--text-2)] border-b border-[var(--border)]">
                        <tr>
                          <th className="p-2.5">Floor</th>
                          <th className="p-2.5 text-right">Covered (sq ft)</th>
                          <th className="p-2.5 text-right">Porch (sq ft)</th>
                          <th className="p-2.5 text-right">Wall length (ft)</th>
                          <th className="p-2.5 text-right">Brick (cft)</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[var(--border)]">
                        {perFloor.map((f) => (
                          <tr key={f.label}>
                            <td className="p-2.5 font-medium text-ink-900">{f.label}</td>
                            <td className="p-2.5 text-right font-mono tabular-nums">{Number(f.covered_sqft || 0).toLocaleString()}</td>
                            <td className="p-2.5 text-right font-mono tabular-nums">{Number(f.porch_sqft || 0).toLocaleString()}</td>
                            <td className="p-2.5 text-right font-mono tabular-nums">{Number(f.wall_len_ft || 0).toLocaleString()}</td>
                            <td className="p-2.5 text-right font-mono tabular-nums">{Number(f.brick_cft || 0).toLocaleString()}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </Card>

                <Card padding="lg" className="lg:col-span-5 bg-white space-y-3">
                  <h2 className="text-sm font-bold text-ink-900">Finishes by material</h2>
                  {finishEntries.length === 0 ? (
                    <p className="text-xs text-[var(--text-2)]">No finish areas recorded.</p>
                  ) : (
                    <div className="divide-y divide-[var(--border)] text-xs">
                      {finishEntries.map(([mat, sqft]) => (
                        <div key={mat} className="py-2 flex items-center justify-between">
                          <span className="capitalize font-medium text-ink-900">{mat.replace(/_/g, ' ')}</span>
                          <span className="font-mono font-semibold tabular-nums">
                            {Number(sqft || 0).toLocaleString()} sq ft
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </Card>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
};

export const ContractorLabourPage: React.FC = () => {
  const { projects, selectedId, setSelectedId, loading, error, reload } = useSharedContractorProjects();
  const [tier, setTier] = useState<TierId>('standard');
  const [city, setCity] = useState('Lahore');
  const { costItem, loading: costLoading, error: costError } = useProjectCostDetail(selectedId, tier, city);

  const labourRows = useMemo(() => {
    const boq: any[] = Array.isArray(costItem?.boq) ? costItem.boq : [];
    return boq.filter((b) => {
      const g = String(b.group || '').toLowerCase();
      const it = String(b.item || '').toLowerCase();
      return g.includes('labour') || it.includes('labour') || it.includes('mason');
    });
  }, [costItem]);

  const labourTotal = Number(costItem?.summary?.labour_pkr || 0);
  const grandTotal = Number(costItem?.summary?.grand_total_pkr || 0);
  const labourSharePct = grandTotal > 0 ? ((labourTotal / grandTotal) * 100).toFixed(1) : '0.0';
  const coveredSqft = Number(costItem?.summary?.covered_sqft || 0);
  const labourPerSqft = coveredSqft > 0 ? Math.round(labourTotal / coveredSqft) : 0;

  const phases = [
    { phase: '1. Excavation & Foundation', pct: 18, note: 'Site layout, trenches, PCC & foundation masonry' },
    { phase: '2. Grey Structure & Slabs', pct: 42, note: 'Ground/first floor brickwork, lintels, RCC slabs & stairs' },
    { phase: '3. Plaster & Rough-in', pct: 20, note: 'Internal/external plaster, electrical & plumbing chases' },
    { phase: '4. Finishing & Fixtures', pct: 20, note: 'Flooring, tiles, woodwork, paint & sanitary fitting' },
  ];

  return (
    <div className="space-y-5 max-w-[1200px]">
      <PageHeader
        title="Labour Estimation"
        description="Labour breakdown, share of total construction cost, and phase schedule."
        badge={<Badge tone="neutral">View only</Badge>}
        actions={<Badge tone="warning">Estimate, not a contractor's quotation</Badge>}
      />

      {loading && <Skeleton className="h-64 w-full" />}
      {!loading && error && (
        <Card padding="lg" className="border-danger/40 bg-red-50/50 space-y-3">
          <p className="text-xs text-danger">{error}</p>
          <Button variant="secondary" size="sm" onClick={reload}>Retry</Button>
        </Card>
      )}
      {!loading && !error && projects.length === 0 && (
        <SharedEmptyState icon={<Users className="h-5 w-5" />} />
      )}

      {!loading && !error && projects.length > 0 && (
        <>
          <ProjectToolbar
            projects={projects}
            selectedId={selectedId}
            onSelectProject={setSelectedId}
            tier={tier}
            onTierChange={setTier}
            city={city}
            onCityChange={setCity}
          />

          {costLoading && <Skeleton className="h-64 w-full rounded-[12px]" />}
          {!costLoading && costError && (
            <Card padding="lg" className="border-danger/40 bg-red-50/50 text-xs text-danger">
              {costError}
            </Card>
          )}

          {!costLoading && !costError && costItem && (
            <div className="space-y-5">
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <Card padding="md" className="bg-white">
                  <p className="text-[11px] text-[var(--text-2)]">Total labour</p>
                  <p className="text-base font-bold font-mono text-ink-900 mt-1 tabular-nums">
                    {formatPKRCurrency(labourTotal)}
                  </p>
                </Card>
                <Card padding="md" className="bg-white">
                  <p className="text-[11px] text-[var(--text-2)]">Share of total cost</p>
                  <p className="text-base font-bold font-mono text-ink-900 mt-1 tabular-nums">
                    {labourSharePct}%
                  </p>
                </Card>
                <Card padding="md" className="bg-white">
                  <p className="text-[11px] text-[var(--text-2)]">Labour per sq ft</p>
                  <p className="text-base font-bold font-mono text-ink-900 mt-1 tabular-nums">
                    PKR {labourPerSqft.toLocaleString('en-IN')} / sq ft
                  </p>
                </Card>
              </div>

              {/* Labour BOQ lines */}
              <Card padding="none" className="overflow-hidden bg-white">
                <div className="px-4 py-3 border-b border-[var(--border)] flex items-center justify-between">
                  <h2 className="text-sm font-bold text-ink-900">Labour Line Items</h2>
                  <span className="text-xs text-[var(--text-2)]">{labourRows.length} item(s)</span>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-xs text-left">
                    <thead className="bg-paper text-[var(--text-2)] border-b border-[var(--border)]">
                      <tr>
                        <th className="p-3">Item</th>
                        <th className="p-3 text-right">Quantity</th>
                        <th className="p-3 text-right">Rate (PKR)</th>
                        <th className="p-3 text-right">Amount (PKR)</th>
                        <th className="p-3">Source</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[var(--border)]">
                      {labourRows.map((r, i) => (
                        <tr key={`${r.item}-${i}`}>
                          <td className="p-3">
                            <p className="font-medium text-ink-900">{r.item}</p>
                            {r.quantity_basis && <p className="text-[11px] text-[var(--text-2)]">{r.quantity_basis}</p>}
                          </td>
                          <td className="p-3 text-right font-mono tabular-nums">
                            {Number(r.quantity || 0).toLocaleString()} {r.unit || ''}
                          </td>
                          <td className="p-3 text-right font-mono tabular-nums">
                            {r.rate_pkr == null ? '—' : Number(r.rate_pkr).toLocaleString('en-IN')}
                          </td>
                          <td className="p-3 text-right font-mono font-semibold tabular-nums">
                            {r.amount_pkr == null ? '—' : formatPKRCurrency(Number(r.amount_pkr))}
                          </td>
                          <td className="p-3 text-[11px] text-[var(--text-2)]">{r.rate_source || '—'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Card>

              {/* Phase timeline */}
              <Card padding="lg" className="bg-white space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="text-sm font-bold text-ink-900">Phase Labour Split</h2>
                  <Badge tone="warning">Engineering default, unverified</Badge>
                </div>
                <div className="space-y-3">
                  {phases.map((ph) => {
                    const amt = Math.round((labourTotal * ph.pct) / 100);
                    return (
                      <div key={ph.phase} className="space-y-1 text-xs">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-ink-900">{ph.phase}</span>
                          <span className="font-mono font-semibold text-ink-900 tabular-nums">
                            {ph.pct}% · {formatPKRCurrency(amt)}
                          </span>
                        </div>
                        <div className="h-2 rounded-full bg-paper overflow-hidden">
                          <div className="h-full bg-accent rounded-full" style={{ width: `${ph.pct}%` }} />
                        </div>
                        <p className="text-[11px] text-[var(--text-2)]">{ph.note}</p>
                      </div>
                    );
                  })}
                </div>
              </Card>
            </div>
          )}
        </>
      )}
    </div>
  );
};
