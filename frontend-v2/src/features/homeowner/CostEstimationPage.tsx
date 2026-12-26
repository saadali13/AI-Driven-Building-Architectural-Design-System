import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Calculator,
  Building2,
  CheckSquare,
  Square,
  ExternalLink,
  AlertCircle,
  RefreshCw,
} from 'lucide-react';
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Input,
  PageHeader,
  Select,
  Skeleton,
  Tabs,
} from '../../design-system';
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip } from 'recharts';
import { apiService } from '../../services/apiService';
import { BuilderRates } from '../../components/architectural/BuilderRates';
import { formatPKRCurrency } from '../../domain/currency';
import { BackendProjectItem, getProjectId, getProjectTitle } from './projectHelpers';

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

function formatPerSqFt(totalPkr: number, sqft: number): string {
  if (!Number.isFinite(totalPkr) || !Number.isFinite(sqft) || sqft <= 0) return '—';
  return `PKR ${Math.round(totalPkr / sqft).toLocaleString('en-IN')} / sq ft`;
}

export const CostEstimationPage: React.FC = () => {
  const [activeTab, setActiveTab] = useState<'quick' | 'projects'>('quick');

  // Tab A: Estimate any house
  const [inputMode, setInputMode] = useState<'plot' | 'area'>('plot');
  const [plotWidth, setPlotWidth] = useState('35');
  const [plotLength, setPlotLength] = useState('65');
  const [coveredArea, setCoveredArea] = useState('2400');
  const [storeys, setStoreys] = useState('2');
  const [bedrooms, setBedrooms] = useState('4');
  const [bathrooms, setBathrooms] = useState('4');
  const [quickTier, setQuickTier] = useState<TierId>('standard');
  const [quickCity, setQuickCity] = useState('Lahore');
  const [quickLoading, setQuickLoading] = useState(false);
  const [quickError, setQuickError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [quickResult, setQuickResult] = useState<any | null>(null);

  // Tab B: My projects
  const [projects, setProjects] = useState<BackendProjectItem[]>([]);
  const [projectsLoading, setProjectsLoading] = useState(true);
  const [projectsError, setProjectsError] = useState<string | null>(null);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [compareTier, setCompareTier] = useState<TierId>('standard');
  const [compareCity, setCompareCity] = useState('Lahore');
  const [compareLoading, setCompareLoading] = useState(false);
  const [compareError, setCompareError] = useState<string | null>(null);
  const [compareItems, setCompareItems] = useState<any[]>([]);

  const runQuickEstimate = useCallback(
    async (e?: React.FormEvent) => {
      if (e) e.preventDefault();
      setQuickLoading(true);
      setQuickError(null);
      setFieldErrors({});
      try {
        const payload: Parameters<typeof apiService.quickCost>[0] = {
          storeys: Number(storeys),
          tier: quickTier,
          city: quickCity,
        };
        if (inputMode === 'plot') {
          payload.plot_width_ft = plotWidth.trim() === '' ? (undefined as any) : Number(plotWidth);
          payload.plot_length_ft = plotLength.trim() === '' ? (undefined as any) : Number(plotLength);
        } else {
          payload.covered_area_sqft =
            coveredArea.trim() === '' ? (undefined as any) : Number(coveredArea);
        }
        if (bedrooms.trim() !== '') payload.bedrooms = Number(bedrooms);
        if (bathrooms.trim() !== '') payload.bathrooms = Number(bathrooms);

        const data = await apiService.quickCost(payload);
        setQuickResult(data);
      } catch (err: any) {
        if (err?.field_errors && typeof err.field_errors === 'object') {
          setFieldErrors(err.field_errors);
        }
        setQuickError(err?.message || 'Could not calculate estimate.');
      } finally {
        setQuickLoading(false);
      }
    },
    [inputMode, plotWidth, plotLength, coveredArea, storeys, bedrooms, bathrooms, quickTier, quickCity]
  );

  // Run an initial estimate on mount so Tab A is immediately informative
  useEffect(() => {
    const t = window.setTimeout(() => void runQuickEstimate(), 0);
    return () => window.clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const loadProjects = useCallback(async () => {
    setProjectsLoading(true);
    setProjectsError(null);
    try {
      const list = await apiService.getProjects();
      const arr = Array.isArray(list) ? list : [];
      setProjects(arr);
      const initialIds = arr
        .slice(0, 2)
        .map((p) => getProjectId(p))
        .filter(Boolean);
      setSelectedIds(initialIds);
    } catch (err: any) {
      setProjectsError(err?.message || 'Could not load your projects.');
    } finally {
      setProjectsLoading(false);
    }
  }, []);

  useEffect(() => {
    const t = window.setTimeout(() => void loadProjects(), 0);
    return () => window.clearTimeout(t);
  }, [loadProjects]);

  const loadComparison = useCallback(async () => {
    if (selectedIds.length === 0) {
      setCompareItems([]);
      return;
    }
    setCompareLoading(true);
    setCompareError(null);
    try {
      const res = await apiService.getProjectsCosts({
        ids: selectedIds,
        tier: compareTier,
        city: compareCity,
      });
      setCompareItems(Array.isArray(res?.items) ? res.items : []);
    } catch (err: any) {
      setCompareError(err?.message || 'Could not load project cost comparison.');
    } finally {
      setCompareLoading(false);
    }
  }, [selectedIds, compareTier, compareCity]);

  useEffect(() => {
    if (activeTab === 'projects') {
      const t = window.setTimeout(() => void loadComparison(), 0);
      return () => window.clearTimeout(t);
    }
    return undefined;
  }, [activeTab, loadComparison]);

  const toggleProject = (pid: string) => {
    setSelectedIds((prev) => {
      if (prev.includes(pid)) return prev.filter((id) => id !== pid);
      if (prev.length >= 4) return prev;
      return [...prev, pid];
    });
  };

  const cheapestProjectId = useMemo(() => {
    let bestId: string | null = null;
    let bestRate = Infinity;
    for (const it of compareItems) {
      if (!it?.success || !it?.summary) continue;
      const sqft = Number(it.summary.covered_sqft);
      const total = Number(it.summary.grand_total_pkr);
      if (sqft > 0 && total > 0) {
        const rate = total / sqft;
        if (rate < bestRate) {
          bestRate = rate;
          bestId = String(it.project_id);
        }
      }
    }
    return bestId;
  }, [compareItems]);

  const maxTotalForChart = useMemo(() => {
    let max = 0;
    for (const it of compareItems) {
      if (!it?.success || !it?.summary) continue;
      const g = Number(it.summary.grey_structure_materials_pkr || 0);
      const l = Number(it.summary.labour_pkr || 0);
      const f = Number(it.summary.finishing_pkr || 0);
      const c = Number(it.summary.contingency_pkr || 0);
      max = Math.max(max, g + l + f + c, Number(it.summary.grand_total_pkr || 0));
    }
    return max > 0 ? max : 1;
  }, [compareItems]);

  return (
    <div className="space-y-6 min-w-0">
      <PageHeader
        title="Cost Estimation"
        description="See what named builders ask for your house, and our own count from material prices beside it."
      />

      <Tabs
        activeId={activeTab}
        onChange={(id) => setActiveTab(id as 'quick' | 'projects')}
        items={[
          { id: 'quick', label: 'Estimate any house' },
          { id: 'projects', label: 'My projects' },
        ]}
      />

      {activeTab === 'quick' && (
        <div className="grid lg:grid-cols-12 gap-6 items-start min-w-0">
          <Card padding="lg" className="lg:col-span-5 space-y-4 min-w-0 w-full">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-sm font-semibold text-ink-900">House parameters</h2>
              <Badge tone="neutral">Area-based</Badge>
            </div>

            <div className="inline-flex rounded-[8px] border border-[var(--border)] bg-paper p-0.5 text-xs">
              <button
                type="button"
                onClick={() => setInputMode('plot')}
                className={`px-3 py-1.5 rounded-[6px] font-medium cursor-pointer transition-colors ${
                  inputMode === 'plot' ? 'bg-ink-900 text-white' : 'text-ink-700 hover:text-ink-900'
                }`}
              >
                Plot size (ft)
              </button>
              <button
                type="button"
                onClick={() => setInputMode('area')}
                className={`px-3 py-1.5 rounded-[6px] font-medium cursor-pointer transition-colors ${
                  inputMode === 'area' ? 'bg-ink-900 text-white' : 'text-ink-700 hover:text-ink-900'
                }`}
              >
                Covered area (sq ft)
              </button>
            </div>

            <form onSubmit={runQuickEstimate} className="space-y-3" noValidate>
              {inputMode === 'plot' ? (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <Input
                    label="Plot width (ft)"
                    type="number"
                    min={10}
                    max={200}
                    value={plotWidth}
                    onChange={(e) => setPlotWidth(e.target.value)}
                    error={fieldErrors.plot_width_ft}
                  />
                  <Input
                    label="Plot length (ft)"
                    type="number"
                    min={15}
                    max={400}
                    value={plotLength}
                    onChange={(e) => setPlotLength(e.target.value)}
                    error={fieldErrors.plot_length_ft}
                  />
                </div>
              ) : (
                <Input
                  label="Covered area (sq ft)"
                  type="number"
                  min={200}
                  max={40000}
                  value={coveredArea}
                  onChange={(e) => setCoveredArea(e.target.value)}
                  error={fieldErrors.covered_area_sqft}
                />
              )}

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <Input
                  label="Storeys"
                  type="number"
                  min={1}
                  max={4}
                  value={storeys}
                  onChange={(e) => setStoreys(e.target.value)}
                  error={fieldErrors.storeys}
                />
                <Input
                  label="Bedrooms"
                  type="number"
                  min={0}
                  max={15}
                  value={bedrooms}
                  onChange={(e) => setBedrooms(e.target.value)}
                  error={fieldErrors.bedrooms}
                />
                <Input
                  label="Bathrooms"
                  type="number"
                  min={0}
                  max={20}
                  value={bathrooms}
                  onChange={(e) => setBathrooms(e.target.value)}
                  error={fieldErrors.bathrooms}
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <Select
                  label="Quality tier"
                  value={quickTier}
                  onChange={(e) => setQuickTier(e.target.value as TierId)}
                  options={TIER_OPTIONS}
                  error={fieldErrors.tier}
                />
                <Select
                  label="City"
                  value={quickCity}
                  onChange={(e) => setQuickCity(e.target.value)}
                  options={CITY_OPTIONS}
                  error={fieldErrors.city}
                />
              </div>

              {quickError && (
                <div
                  role="alert"
                  className="p-2.5 rounded-[6px] bg-red-50 border border-red-200 text-xs text-danger flex items-start gap-2"
                >
                  <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
                  <span>{quickError}</span>
                </div>
              )}

              <Button
                type="submit"
                variant="primary"
                className="w-full"
                loading={quickLoading}
                leftIcon={<Calculator className="h-4 w-4" />}
              >
                Calculate Estimate
              </Button>

              <p className="text-[11px] text-[var(--text-2)] leading-snug">
                Estimate from covered area — not a quotation.
              </p>
            </form>
          </Card>

          <div className="lg:col-span-7 space-y-4 min-w-0 w-full">
            {quickLoading && !quickResult && (
              <Card padding="lg" className="space-y-3">
                <Skeleton className="h-8 w-1/2" />
                <Skeleton className="h-24 w-full" />
                <Skeleton className="h-48 w-full" />
              </Card>
            )}

            {quickResult && (
              <>
                <BuilderRates
                  city={quickResult.city}
                  sqft={Number(quickResult.covered_area_sqft || 0)}
                  marla={inputMode === 'plot' && Number(plotWidth) * Number(plotLength) > 0 ? Math.round((Number(plotWidth) * Number(plotLength)) / 22.5) / 10 : undefined}
                  tier={quickResult.tier}
                />
                <div className="pt-2">
                  <h2 className="text-lg font-semibold text-ink-900">Our own count, from material prices</h2>
                  <p className="text-sm text-[var(--text-2)]">Bricks, steel, cement and labour counted for this size and priced from our sourced price list. Compare it with the builders above.</p>
                </div>
                <Card padding="lg" className="space-y-4">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="text-xs font-medium text-[var(--text-2)] uppercase tracking-wide">
                        Estimated Construction Cost ({quickResult.city} · {quickResult.tier})
                      </p>
                      <p className="text-xl sm:text-2xl font-bold text-ink-900 font-mono tabular-nums mt-1 break-words">
                        {formatPKRCurrency(Number(quickResult.totals?.grand_total_pkr || 0))}
                      </p>
                      <p className="text-xs text-[var(--text-2)] mt-1">
                        <span className="font-mono font-semibold text-ink-900">
                          {formatPerSqFt(
                            Number(quickResult.totals?.grand_total_pkr || 0),
                            Number(quickResult.covered_area_sqft || 0)
                          )}
                        </span>
                        {' · '}
                        {Number(quickResult.covered_area_sqft || 0).toLocaleString()} sq ft covered
                      </p>
                    </div>
                    <Badge tone="warning">Estimate from covered area — not a quotation.</Badge>
                  </div>

                  {quickResult.covered_area_source && (
                    <p className="text-xs text-[var(--text-2)] bg-paper border border-[var(--border)] rounded-[6px] px-3 py-2">
                      {quickResult.covered_area_source}
                    </p>
                  )}

                  {quickResult.contractor_check?.count > 0 && (
                    <p className="text-xs text-[var(--primary)] bg-[var(--primary-soft)]/50 border border-[var(--primary)]/20 rounded-[6px] px-3 py-2 font-medium">
                      Rates checked against {quickResult.contractor_check.count} contractor submission
                      {quickResult.contractor_check.count === 1 ? '' : 's'} in {quickResult.contractor_check.city},{' '}
                      {quickResult.contractor_check.month}.
                    </p>
                  )}

                  <div className="grid sm:grid-cols-2 md:grid-cols-4 gap-3">
                    <div className="p-3 rounded-[8px] bg-paper border border-[var(--border)]">
                      <p className="text-[11px] text-[var(--text-2)]">Grey Structure</p>
                      <p className="text-xs font-mono font-semibold text-ink-900 mt-0.5 tabular-nums">
                        {formatPKRCurrency(Number(quickResult.totals?.grey_structure_pkr || 0))}
                      </p>
                    </div>
                    <div className="p-3 rounded-[8px] bg-paper border border-[var(--border)]">
                      <p className="text-[11px] text-[var(--text-2)]">Labour</p>
                      <p className="text-xs font-mono font-semibold text-ink-900 mt-0.5 tabular-nums">
                        {formatPKRCurrency(Number(quickResult.totals?.labour_pkr || 0))}
                      </p>
                    </div>
                    <div className="p-3 rounded-[8px] bg-paper border border-[var(--border)]">
                      <p className="text-[11px] text-[var(--text-2)]">Finishing</p>
                      <p className="text-xs font-mono font-semibold text-ink-900 mt-0.5 tabular-nums">
                        {formatPKRCurrency(Number(quickResult.totals?.finishing_pkr || 0))}
                      </p>
                    </div>
                    <div className="p-3 rounded-[8px] bg-paper border border-[var(--border)]">
                      <p className="text-[11px] text-[var(--text-2)]">Contingency</p>
                      <p className="text-xs font-mono font-semibold text-ink-900 mt-0.5 tabular-nums">
                        {formatPKRCurrency(Number(quickResult.totals?.contingency_pkr || 0))}
                      </p>
                    </div>
                  </div>
                  <div className="h-44 w-full pt-2">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart
                        data={[
                          { name: 'Grey', amount: Number(quickResult.totals?.grey_structure_pkr || 0) },
                          { name: 'Labour', amount: Number(quickResult.totals?.labour_pkr || 0) },
                          { name: 'Finishing', amount: Number(quickResult.totals?.finishing_pkr || 0) },
                          { name: 'Contingency', amount: Number(quickResult.totals?.contingency_pkr || 0) },
                        ]}
                        margin={{ top: 8, right: 12, left: 0, bottom: 0 }}
                      >
                        <XAxis dataKey="name" tick={{ fill: '#B6C0C6', fontSize: 11 }} axisLine={false} tickLine={false} />
                        <YAxis hide />
                        <Tooltip
                          formatter={(val) => formatPKRCurrency(Number(val ?? 0))}
                          contentStyle={{ backgroundColor: '#121A1F', borderColor: '#29343B', borderRadius: 8, color: '#EFEBE3', fontSize: 12 }}
                        />
                        <Bar dataKey="amount" fill="#C2E76B" radius={[6, 6, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </Card>

                {Array.isArray(quickResult.line_items) && quickResult.line_items.length > 0 && (
                  <Card padding="none" className="overflow-hidden">
                    <div className="px-4 py-3 border-b border-[var(--border)] flex items-center justify-between">
                      <h3 className="text-sm font-semibold text-ink-900">Material &amp; Work Line Items</h3>
                      <span className="text-xs text-[var(--text-2)]">
                        {quickResult.line_items.length} items
                      </span>
                    </div>
                    <div className="overflow-x-auto">
                      <table className="w-full text-xs">
                        <thead className="bg-paper text-[var(--text-2)] border-b border-[var(--border)]">
                          <tr>
                            <th className="text-left font-medium px-4 py-2">Item</th>
                            <th className="text-right font-medium px-3 py-2">Qty</th>
                            <th className="text-right font-medium px-3 py-2">Rate (PKR)</th>
                            <th className="text-right font-medium px-4 py-2">Total (PKR)</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-[var(--border)]">
                          {quickResult.line_items.map((item: any) => (
                            <tr key={item.id || item.name} className="hover:bg-paper/60">
                              <td className="px-4 py-2.5">
                                <div className="font-medium text-ink-900">{item.name}</div>
                                <div className="text-[11px] text-[var(--text-2)]">
                                  {item.citation || item.source_cost_id || item.category}
                                </div>
                              </td>
                              <td className="px-3 py-2.5 text-right font-mono tabular-nums whitespace-nowrap">
                                {Number(item.quantity || 0).toLocaleString()} {item.unit || ''}
                              </td>
                              <td className="px-3 py-2.5 text-right font-mono tabular-nums whitespace-nowrap">
                                {Number(item.adjusted_rate_pkr || 0).toLocaleString('en-IN')}
                              </td>
                              <td className="px-4 py-2.5 text-right font-mono font-semibold text-ink-900 tabular-nums whitespace-nowrap">
                                {formatPKRCurrency(Number(item.line_total_pkr || 0))}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </Card>
                )}

                {(quickResult.benchmarks || (Array.isArray(quickResult.notes) && quickResult.notes.length > 0)) && (
                  <Card padding="md" className="space-y-3">
                    {quickResult.benchmarks && (
                      <div className="flex flex-wrap gap-4 text-xs">
                        <div>
                          <span className="text-[var(--text-2)]">Grey benchmark: </span>
                          <span className="font-mono font-semibold text-ink-900">
                            PKR {Number(quickResult.benchmarks.composite_grey_rate_pkr || 0).toLocaleString('en-IN')}/sq ft
                          </span>
                          {quickResult.benchmarks.composite_grey_source_id && (
                            <span className="text-[var(--text-2)]"> ({quickResult.benchmarks.composite_grey_source_id})</span>
                          )}
                        </div>
                        <div>
                          <span className="text-[var(--text-2)]">Turnkey benchmark: </span>
                          <span className="font-mono font-semibold text-ink-900">
                            PKR {Number(quickResult.benchmarks.composite_turnkey_rate_pkr || 0).toLocaleString('en-IN')}/sq ft
                          </span>
                          {quickResult.benchmarks.composite_turnkey_source_id && (
                            <span className="text-[var(--text-2)]"> ({quickResult.benchmarks.composite_turnkey_source_id})</span>
                          )}
                        </div>
                      </div>
                    )}
                    {Array.isArray(quickResult.notes) && quickResult.notes.length > 0 && (
                      <ul className="list-disc pl-4 space-y-1 text-xs text-[var(--text-2)]">
                        {quickResult.notes.map((n: string, i: number) => (
                          <li key={i}>{n}</li>
                        ))}
                      </ul>
                    )}
                  </Card>
                )}
              </>
            )}
          </div>
        </div>
      )}

      {activeTab === 'projects' && (
        <div className="space-y-5">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-paper border border-[var(--border)] rounded-[10px] px-4 py-3">
            <p className="text-xs text-[var(--text-2)]">
              A uses covered area only; B measures each design&apos;s walls, slabs and finishes.
            </p>
            <Badge tone="neutral">
              Measured from each design&apos;s plan (quantity-based). Contingency: engineering default, unverified.
            </Badge>
          </div>

          {projectsLoading && (
            <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
              {[1, 2, 3].map((i) => (
                <Skeleton key={i} className="h-20 w-full" />
              ))}
            </div>
          )}

          {!projectsLoading && projectsError && (
            <Card padding="lg" className="border-danger/40 bg-red-50/50 space-y-3">
              <p className="text-xs text-danger">{projectsError}</p>
              <Button variant="secondary" size="sm" onClick={loadProjects} leftIcon={<RefreshCw className="h-3.5 w-3.5" />}>
                Retry
              </Button>
            </Card>
          )}

          {!projectsLoading && !projectsError && projects.length === 0 && (
            <EmptyState
              icon={<Building2 className="h-5 w-5" />}
              title="No projects yet"
              description="Create your first design to compare quantity-based BOQ costs across projects."
              action={
                <Link to="/app/homeowner/new-design">
                  <Button variant="primary" size="sm">Create your first design</Button>
                </Link>
              }
            />
          )}

          {!projectsLoading && !projectsError && projects.length > 0 && (
            <>
              <Card padding="md" className="space-y-3">
                <div className="flex flex-wrap items-end justify-between gap-3">
                  <div>
                    <h2 className="text-sm font-semibold text-ink-900">
                      Select 1–4 projects to compare ({selectedIds.length}/4 selected)
                    </h2>
                    <p className="text-xs text-[var(--text-2)]">
                      Changing city or quality tier recalculates every selected project.
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-3">
                    <div className="w-36">
                      <Select
                        label="Quality tier"
                        value={compareTier}
                        onChange={(e) => setCompareTier(e.target.value as TierId)}
                        options={TIER_OPTIONS}
                      />
                    </div>
                    <div className="w-40">
                      <Select
                        label="City"
                        value={compareCity}
                        onChange={(e) => setCompareCity(e.target.value)}
                        options={CITY_OPTIONS}
                      />
                    </div>
                  </div>
                </div>

                <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
                  {projects.map((p) => {
                    const pid = getProjectId(p);
                    const checked = selectedIds.includes(pid);
                    const disabled = !checked && selectedIds.length >= 4;
                    return (
                      <button
                        key={pid}
                        type="button"
                        disabled={disabled}
                        onClick={() => toggleProject(pid)}
                        className={`text-left p-3 rounded-[8px] border transition-colors flex items-start gap-2.5 cursor-pointer ${
                          checked
                            ? 'border-accent bg-accent/5'
                            : 'border-[var(--border)] bg-white hover:bg-paper'
                        } ${disabled ? 'opacity-50 cursor-not-allowed' : ''}`}
                      >
                        {checked ? (
                          <CheckSquare className="h-4 w-4 text-accent shrink-0 mt-0.5" />
                        ) : (
                          <Square className="h-4 w-4 text-[var(--text-2)] shrink-0 mt-0.5" />
                        )}
                        <div className="min-w-0">
                          <p className="text-xs font-semibold text-ink-900 truncate">
                            {getProjectTitle(p)}
                          </p>
                          <p className="text-[11px] font-mono text-[var(--text-2)] truncate">
                            {p.plot?.width_ft && p.plot?.length_ft
                              ? `${p.plot.width_ft}'×${p.plot.length_ft}'`
                              : pid}
                          </p>
                        </div>
                      </button>
                    );
                  })}
                </div>
              </Card>

              {compareError && (
                <Card padding="md" className="border-danger/40 bg-red-50/50 text-xs text-danger">
                  {compareError}
                </Card>
              )}

              {compareLoading && (
                <Card padding="lg" className="space-y-3">
                  <Skeleton className="h-36 w-full" />
                  <Skeleton className="h-48 w-full" />
                </Card>
              )}

              {!compareLoading && selectedIds.length === 0 && (
                <EmptyState
                  icon={<Calculator className="h-5 w-5" />}
                  title="Select at least one project"
                  description="Check 1 to 4 projects above to view cost breakdown and comparison."
                />
              )}

              {!compareLoading && compareItems.length > 0 && (
                <>
                  {/* Plain SVG Stacked Bar Chart */}
                  {compareItems.some((it) => it?.success && it?.summary) && (
                    <Card padding="lg" className="space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h3 className="text-sm font-semibold text-ink-900">
                        Cost Breakdown by Project (PKR)
                      </h3>
                      <div className="flex flex-wrap items-center gap-3 text-[11px] text-[var(--text-2)]">
                        <span className="inline-flex items-center gap-1.5">
                          <span className="w-2.5 h-2.5 rounded-sm bg-[#0F1B2D]" /> Grey structure
                        </span>
                        <span className="inline-flex items-center gap-1.5">
                          <span className="w-2.5 h-2.5 rounded-sm bg-[#0F766E]" /> Labour
                        </span>
                        <span className="inline-flex items-center gap-1.5">
                          <span className="w-2.5 h-2.5 rounded-sm bg-[#C88A3B]" /> Finishing
                        </span>
                        <span className="inline-flex items-center gap-1.5">
                          <span className="w-2.5 h-2.5 rounded-sm bg-[#94A3B8]" /> Contingency
                        </span>
                      </div>
                    </div>

                    <div className="space-y-2.5">
                      {compareItems
                        .filter((it) => it?.success && it?.summary)
                        .map((it) => {
                          const s = it.summary;
                          const grey = Number(s.grey_structure_materials_pkr || 0);
                          const labour = Number(s.labour_pkr || 0);
                          const finishing = Number(s.finishing_pkr || 0);
                          const cont = Number(s.contingency_pkr || 0);
                          const total = grey + labour + finishing + cont || 1;
                          const scale = (v: number) => (v / maxTotalForChart) * 100;
                          return (
                            <div key={it.project_id} className="space-y-1">
                              <div className="flex items-center justify-between text-xs">
                                <span className="font-medium text-ink-900 truncate max-w-[60%]">
                                  {it.title || it.project_id}
                                </span>
                                <span className="font-mono font-semibold text-ink-900 tabular-nums">
                                  {formatPKRCurrency(Number(s.grand_total_pkr || total))}
                                </span>
                              </div>
                              <svg
                                viewBox="0 0 100 6"
                                preserveAspectRatio="none"
                                className="w-full h-4 rounded bg-paper overflow-hidden"
                                role="img"
                                aria-label={`${it.title || it.project_id} cost breakdown`}
                              >
                                <rect x={0} y={0} width={scale(grey)} height={6} fill="#0F1B2D" />
                                <rect x={scale(grey)} y={0} width={scale(labour)} height={6} fill="#0F766E" />
                                <rect
                                  x={scale(grey + labour)}
                                  y={0}
                                  width={scale(finishing)}
                                  height={6}
                                  fill="#C88A3B"
                                />
                                <rect
                                  x={scale(grey + labour + finishing)}
                                  y={0}
                                  width={scale(cont)}
                                  height={6}
                                  fill="#94A3B8"
                                />
                              </svg>
                            </div>
                          );
                        })}
                    </div>
                  </Card>
                  )}

                  {/* Comparison Table */}
                  <Card padding="none" className="overflow-hidden">
                    <div className="overflow-x-auto">
                      <table className="w-full text-xs">
                        <thead className="bg-paper border-b border-[var(--border)]">
                          <tr>
                            <th className="text-left font-medium text-[var(--text-2)] px-4 py-3 min-w-[160px]">
                              Metric
                            </th>
                            {compareItems.map((it) => {
                              const isCheapest = cheapestProjectId && String(it.project_id) === cheapestProjectId;
                              return (
                                <th
                                  key={it.project_id}
                                  className="text-left font-semibold text-ink-900 px-4 py-3 min-w-[200px]"
                                >
                                  <div className="flex items-center gap-2 flex-wrap">
                                    <span className="truncate max-w-[160px]">{it.title || it.project_id}</span>
                                    {isCheapest && <Badge tone="success">Lowest / sq ft</Badge>}
                                  </div>
                                </th>
                              );
                            })}
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-[var(--border)]">
                          {[
                            {
                              label: 'Total',
                              render: (it: any) =>
                                it.success ? formatPKRCurrency(Number(it.summary?.grand_total_pkr || 0)) : null,
                            },
                            {
                              label: 'Per sq ft',
                              render: (it: any) =>
                                it.success
                                  ? formatPerSqFt(
                                      Number(it.summary?.grand_total_pkr || 0),
                                      Number(it.summary?.covered_sqft || 0)
                                    )
                                  : null,
                            },
                            {
                              label: 'Covered area',
                              render: (it: any) =>
                                it.success
                                  ? `${Number(it.summary?.covered_sqft || 0).toLocaleString()} sq ft`
                                  : null,
                            },
                            {
                              label: 'Grey structure',
                              render: (it: any) =>
                                it.success
                                  ? formatPKRCurrency(Number(it.summary?.grey_structure_materials_pkr || 0))
                                  : null,
                            },
                            {
                              label: 'Labour',
                              render: (it: any) =>
                                it.success ? formatPKRCurrency(Number(it.summary?.labour_pkr || 0)) : null,
                            },
                            {
                              label: 'Finishing',
                              render: (it: any) =>
                                it.success ? formatPKRCurrency(Number(it.summary?.finishing_pkr || 0)) : null,
                            },
                            {
                              label: 'Contingency',
                              render: (it: any) =>
                                it.success ? formatPKRCurrency(Number(it.summary?.contingency_pkr || 0)) : null,
                            },
                            {
                              label: 'Market cross-check',
                              render: (it: any) => {
                                if (!it.success) return null;
                                const mc = it.market_crosscheck;
                                if (!mc) return '—';
                                if (typeof mc === 'string') return mc;
                                return mc.summary || mc.source || (mc.total_pkr ? formatPKRCurrency(Number(mc.total_pkr)) : 'Available');
                              },
                            },
                          ].map((row, rowIdx) => (
                            <tr key={row.label} className="hover:bg-paper/50">
                              <td className="px-4 py-2.5 font-medium text-[var(--text-2)]">{row.label}</td>
                              {compareItems.map((it) => {
                                if (!it.success) {
                                  return rowIdx === 0 ? (
                                    <td
                                      key={it.project_id}
                                      rowSpan={8}
                                      className="px-4 py-3 align-top text-danger bg-red-50/40"
                                    >
                                      {it.error || 'Could not calculate cost for this project.'}
                                    </td>
                                  ) : null;
                                }
                                return (
                                  <td
                                    key={it.project_id}
                                    className="px-4 py-2.5 font-mono text-ink-900 tabular-nums"
                                  >
                                    {row.render(it)}
                                  </td>
                                );
                              })}
                            </tr>
                          ))}
                          <tr className="bg-paper/60">
                            <td className="px-4 py-2.5 font-medium text-[var(--text-2)]">BOQ</td>
                            {compareItems.map((it) => (
                              <td key={it.project_id} className="px-4 py-2.5">
                                {it.success ? (
                                  <Link
                                    to={`/app/homeowner/workspace/${encodeURIComponent(it.project_id)}?tab=cost`}
                                    className="inline-flex items-center gap-1 text-xs font-semibold text-accent hover:underline"
                                  >
                                    Open full BOQ <ExternalLink className="h-3.5 w-3.5" />
                                  </Link>
                                ) : (
                                  <span className="text-[var(--text-2)]">—</span>
                                )}
                              </td>
                            ))}
                          </tr>
                        </tbody>
                      </table>
                    </div>
                  </Card>
                </>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
};
