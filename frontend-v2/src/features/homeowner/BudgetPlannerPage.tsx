import React, { useCallback, useEffect, useState } from 'react';
import { Plus, Download, Pencil, Trash2, Check, X } from 'lucide-react';
import { Badge, Button, Card, EmptyState, ErrorBanner, PageHeader, Skeleton, Toast } from '../../design-system';
import { formatLabel } from '../../utils/labels';
import { parsePkrAmount, trimInput } from '../../utils/postel';
import {
  release2Api,
  type BudgetItem,
  type BudgetSummary,
  type R2DesignRef,
} from '../../services/release2Api';

const formatRs = (n?: number | null) => `Rs ${Math.round(Number(n || 0)).toLocaleString('en-PK')}`;

const QUALITY_TIERS = [
  { id: 'economy', label: 'Economy' },
  { id: 'standard', label: 'Standard' },
  { id: 'premium', label: 'Premium' },
  { id: 'luxury', label: 'Luxury' },
];

export const BudgetPlannerPage: React.FC = () => {
  const [designs, setDesigns] = useState<R2DesignRef[]>([]);
  const [projectId, setProjectId] = useState<string>('');
  const [items, setItems] = useState<BudgetItem[]>([]);
  const [summary, setSummary] = useState<BudgetSummary | null>(null);
  const [categories, setCategories] = useState<string[]>([
    'Grey Structure',
    'Labour',
    'Finishing',
    'MEP & Fixtures',
    'Contingency',
    'Other',
  ]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [qualityTier, setQualityTier] = useState('standard');
  const [importing, setImporting] = useState(false);
  const [toast, setToast] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);

  // Add / inline edit state
  const [adding, setAdding] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState({
    category: 'Grey Structure',
    title: '',
    planned_pkr: '',
    spent_pkr: '',
    paid_on: '',
    notes: '',
  });

  const loadBudget = useCallback(async (pid: string) => {
    setLoading(true);
    setError(null);
    try {
      const res = await release2Api.getBudget(pid || null);
      setItems(Array.isArray(res.items) ? res.items : []);
      setSummary(res.summary || null);
      if (Array.isArray(res.categories) && res.categories.length > 0) {
        setCategories(res.categories);
      }
    } catch (e: any) {
      setError(e?.message || 'Could not load budget.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    release2Api
      .getDesigns()
      .then((res) => {
        const list = Array.isArray(res.designs) ? res.designs : [];
        setDesigns(list);
      })
      .catch(() => setDesigns([]));
  }, []);

  useEffect(() => {
    void loadBudget(projectId);
  }, [projectId, loadBudget]);

  const handleImport = async () => {
    if (!projectId) return;
    setImporting(true);
    try {
      const res = await release2Api.importBudget(projectId, qualityTier);
      setItems(Array.isArray(res.items) ? res.items : []);
      setSummary(res.summary || null);
      setToast({ type: 'success', msg: 'Imported Cost & BOQ estimates into budget.' });
    } catch (e: any) {
      setToast({ type: 'error', msg: e?.message || 'Could not import from Cost & BOQ.' });
    } finally {
      setImporting(false);
    }
  };

  const startAdd = () => {
    setEditingId(null);
    setAdding(true);
    setForm({
      category: categories[0] || 'Grey Structure',
      title: '',
      planned_pkr: '',
      spent_pkr: '0',
      paid_on: '',
      notes: '',
    });
  };

  const startEdit = (item: BudgetItem) => {
    setAdding(false);
    setEditingId(item.id);
    setForm({
      category: item.category,
      title: item.title,
      planned_pkr: String(item.planned_pkr ?? 0),
      spent_pkr: String(item.spent_pkr ?? 0),
      paid_on: item.paid_on || '',
      notes: item.notes || '',
    });
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!trimInput(form.title)) return;
    const plannedParsed = form.planned_pkr.trim() ? parsePkrAmount(form.planned_pkr) : { ok: true, amount: 0 };
    if (!plannedParsed.ok) {
      setToast({ type: 'error', msg: plannedParsed.error || 'Could not read planned PKR amount.' });
      return;
    }
    const spentParsed = form.spent_pkr.trim() ? parsePkrAmount(form.spent_pkr) : { ok: true, amount: 0 };
    if (!spentParsed.ok) {
      setToast({ type: 'error', msg: spentParsed.error || 'Could not read spent PKR amount.' });
      return;
    }
    const plannedVal = Math.max(0, plannedParsed.amount ?? 0);
    const spentVal = Math.max(0, spentParsed.amount ?? 0);
    const prevItems = items;
    const prevSummary = summary;
    const tempId = editingId ?? -Date.now();
    const optimisticItem: BudgetItem = {
      id: tempId,
      project_id: projectId || null,
      category: form.category,
      title: trimInput(form.title),
      planned_pkr: plannedVal,
      spent_pkr: spentVal,
      paid_on: form.paid_on || null,
      notes: trimInput(form.notes) || null,
    };
    const nextItems = editingId
      ? items.map((it) => (it.id === editingId ? { ...it, ...optimisticItem } : it))
      : [...items, optimisticItem];
    setItems(nextItems);
    if (summary) {
      const plannedTotal = nextItems.reduce((a, b) => a + Number(b.planned_pkr || 0), 0);
      const spentTotal = nextItems.reduce((a, b) => a + Number(b.spent_pkr || 0), 0);
      setSummary({
        ...summary,
        planned_pkr: plannedTotal,
        spent_pkr: spentTotal,
        remaining_pkr: plannedTotal - spentTotal,
        percent_spent: plannedTotal > 0 ? Math.round((spentTotal / plannedTotal) * 100) : 0,
        over_budget: spentTotal > plannedTotal,
      });
    }
    setAdding(false);
    setEditingId(null);
    setSaving(true);
    try {
      await release2Api.saveBudgetItem({
        ...(editingId ? { id: editingId } : {}),
        project_id: projectId || null,
        category: form.category,
        title: trimInput(form.title),
        planned_pkr: plannedVal,
        spent_pkr: spentVal,
        paid_on: form.paid_on || undefined,
        notes: trimInput(form.notes) || undefined,
      });
      setToast({ type: 'success', msg: editingId ? 'Budget line updated.' : 'Budget line added.' });
      await loadBudget(projectId);
    } catch (err: any) {
      setItems(prevItems);
      setSummary(prevSummary);
      setToast({ type: 'error', msg: err?.message || 'Could not save budget line — changes reverted.' });
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id: number) => {
    const prevItems = items;
    const prevSummary = summary;
    const nextItems = items.filter((it) => it.id !== id);
    setItems(nextItems);
    setConfirmDeleteId(null);
    try {
      await release2Api.deleteBudgetItem(id);
      setToast({ type: 'success', msg: 'Budget line removed.' });
      await loadBudget(projectId);
    } catch (err: any) {
      setItems(prevItems);
      setSummary(prevSummary);
      setToast({ type: 'error', msg: err?.message || 'Could not delete item — restored.' });
    }
  };

  return (
    <div className="space-y-6 max-w-[1200px]">
      {toast && (
        <Toast
          tone={toast.type === 'error' ? 'danger' : 'success'}
          title={toast.msg}
          onDismiss={() => setToast(null)}
        />
      )}

      <PageHeader
        title="Budget Planner"
        description="Track planned vs spent PKR by category and import estimates from your design BOQ."
        actions={
          <Button variant="primary" size="sm" leftIcon={<Plus className="h-3.5 w-3.5" />} onClick={startAdd}>
            Add line
          </Button>
        }
      />

      <Card padding="md" className="bg-[var(--surface-1)] border-[var(--border)] flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <label htmlFor="budget-design-select" className="text-xs font-semibold text-[var(--ink)]">
            Budget scope
          </label>
          <select
            id="budget-design-select"
            value={projectId}
            onChange={(e) => setProjectId(e.target.value)}
            className="h-9 px-3 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] text-xs text-[var(--ink)] min-w-[230px]"
          >
            <option value="">General budget</option>
            {designs.map((d) => (
              <option key={d.project_id} value={d.project_id}>
                {d.title || d.project_id}
              </option>
            ))}
          </select>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="BOQ quality tier"
            value={qualityTier}
            onChange={(e) => setQualityTier(e.target.value)}
            disabled={!projectId || importing}
            className="h-9 px-3 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] text-xs text-[var(--ink)] disabled:opacity-50"
          >
            {QUALITY_TIERS.map((t) => (
              <option key={t.id} value={t.id}>
                {t.label}
              </option>
            ))}
          </select>
          <Button
            variant="secondary"
            size="sm"
            loading={importing}
            disabled={!projectId}
            leftIcon={<Download className="h-3.5 w-3.5" />}
            onClick={() => void handleImport()}
            title={projectId ? 'Import cost breakdown from this design' : 'Select a design first'}
          >
            Import from Cost & BOQ
          </Button>
        </div>
      </Card>

      {error && <ErrorBanner message={error} onRetry={() => void loadBudget(projectId)} />}

      {loading ? (
        <Skeleton className="h-64 w-full rounded-xl" />
      ) : (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
            <Card padding="md" className="bg-[var(--surface-1)] border-[var(--border)]">
              <p className="text-xs text-[var(--muted)]">Planned</p>
              <p className="text-xl font-bold text-[var(--ink)] tabular-nums mt-1">
                {formatRs(summary?.planned_pkr)}
              </p>
            </Card>
            <Card padding="md" className="bg-[var(--surface-1)] border-[var(--border)]">
              <p className="text-xs text-[var(--muted)]">Spent</p>
              <p className="text-xl font-bold text-[var(--ink)] tabular-nums mt-1">
                {formatRs(summary?.spent_pkr)}
              </p>
            </Card>
            <Card padding="md" className="bg-[var(--surface-1)] border-[var(--border)]">
              <p className="text-xs text-[var(--muted)]">Remaining</p>
              <p
                className={`text-xl font-bold tabular-nums mt-1 ${
                  summary?.over_budget ? 'text-red-400' : 'text-emerald-400'
                }`}
              >
                {formatRs(summary?.remaining_pkr)}
              </p>
            </Card>
            <Card padding="md" className="bg-[var(--surface-1)] border-[var(--border)]">
              <p className="text-xs text-[var(--muted)]">% Spent</p>
              <p
                className={`text-xl font-bold tabular-nums mt-1 ${
                  summary?.over_budget ? 'text-red-400' : 'text-[var(--ink)]'
                }`}
              >
                {Math.round(Number(summary?.percent_spent || 0))}%
              </p>
            </Card>
          </div>

          {summary && summary.by_category.length > 0 && (
            <Card padding="md" className="bg-[var(--surface-1)] border-[var(--border)] space-y-3">
              <h2 className="text-sm font-bold text-[var(--ink)]">By Category</h2>
              <div className="space-y-2.5">
                {summary.by_category.map((c) => {
                  const pct = c.planned_pkr > 0 ? Math.min(100, Math.round((c.spent_pkr / c.planned_pkr) * 100)) : 0;
                  return (
                    <div key={c.category} className="space-y-1 text-xs">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-medium text-[var(--ink)]">{formatLabel(c.category)}</span>
                        <span className={`font-mono tabular-nums ${c.over_budget ? 'text-red-400' : 'text-[var(--muted)]'}`}>
                          {formatRs(c.spent_pkr)} / {formatRs(c.planned_pkr)}
                        </span>
                      </div>
                      <div className="h-2 w-full rounded-full bg-[var(--surface-2)] overflow-hidden">
                        <div
                          className={`h-full transition-all ${c.over_budget ? 'bg-red-500' : 'bg-[#C2E76B]'}`}
                          style={{ width: `${c.over_budget ? 100 : pct}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            </Card>
          )}

          {(adding || editingId !== null) && (
            <Card padding="md" className="bg-[var(--surface-1)] border-[#C2E76B]/40">
              <form onSubmit={(e) => void handleSave(e)} className="grid grid-cols-1 md:grid-cols-6 gap-3 items-end">
                <div>
                  <label className="block text-[11px] text-[var(--muted)] mb-1">Category</label>
                  <select
                    value={form.category}
                    onChange={(e) => setForm((p) => ({ ...p, category: e.target.value }))}
                    className="h-9 w-full px-2.5 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] text-xs text-[var(--ink)]"
                  >
                    {categories.map((c) => (
                      <option key={c} value={c}>{formatLabel(c)}</option>
                    ))}
                  </select>
                </div>
                <div className="md:col-span-2">
                  <label className="block text-[11px] text-[var(--muted)] mb-1">Item title</label>
                  <input
                    required
                    value={form.title}
                    onChange={(e) => setForm((p) => ({ ...p, title: e.target.value }))}
                    placeholder="e.g. Cement & Steel"
                    className="h-9 w-full px-2.5 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] text-xs text-[var(--ink)]"
                  />
                </div>
                <div>
                  <label className="block text-[11px] text-[var(--muted)] mb-1">Planned (PKR)</label>
                  <input
                    type="text"
                    placeholder="e.g. 8.5 lakh or 850,000"
                    value={form.planned_pkr}
                    onChange={(e) => setForm((p) => ({ ...p, planned_pkr: e.target.value }))}
                    className="h-9 w-full px-2.5 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] text-xs text-[var(--ink)]"
                  />
                  {form.planned_pkr.trim() && (() => {
                    const p = parsePkrAmount(form.planned_pkr);
                    return (
                      <p className={`mt-1 text-[10px] ${p.ok ? 'text-emerald-400' : 'text-amber-300'}`}>
                        {p.ok ? p.formatted : p.error}
                      </p>
                    );
                  })()}
                </div>
                <div>
                  <label className="block text-[11px] text-[var(--muted)] mb-1">Spent (PKR)</label>
                  <input
                    type="text"
                    placeholder="e.g. 2 lakh or 200,000"
                    value={form.spent_pkr}
                    onChange={(e) => setForm((p) => ({ ...p, spent_pkr: e.target.value }))}
                    className="h-9 w-full px-2.5 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] text-xs text-[var(--ink)]"
                  />
                  {form.spent_pkr.trim() && (() => {
                    const p = parsePkrAmount(form.spent_pkr);
                    return (
                      <p className={`mt-1 text-[10px] ${p.ok ? 'text-emerald-400' : 'text-amber-300'}`}>
                        {p.ok ? p.formatted : p.error}
                      </p>
                    );
                  })()}
                </div>
                <div className="flex items-center gap-2">
                  <Button type="submit" variant="primary" size="sm" loading={saving} leftIcon={<Check className="h-3.5 w-3.5" />}>
                    Save
                  </Button>
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={() => {
                      setAdding(false);
                      setEditingId(null);
                    }}
                    leftIcon={<X className="h-3.5 w-3.5" />}
                  >
                    Cancel
                  </Button>
                </div>
              </form>
            </Card>
          )}

          {items.length === 0 ? (
            <Card padding="lg" className="bg-[var(--surface-1)] border-[var(--border)]">
              <EmptyState
                title="No budget lines yet"
                description={
                  projectId
                    ? 'Add your first line or import the Cost & BOQ breakdown from this design.'
                    : 'Add your first budget line or pick a design to import from Cost & BOQ.'
                }
                action={
                  <Button variant="primary" size="sm" onClick={startAdd}>
                    Add first line
                  </Button>
                }
              />
            </Card>
          ) : (
            <Card padding="none" className="bg-[var(--surface-1)] border-[var(--border)] overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-[var(--border)] text-[11px] uppercase text-[var(--muted)]">
                  <tr>
                    <th className="px-4 py-3">Item</th>
                    <th className="px-4 py-3">Category</th>
                    <th className="px-4 py-3 text-right">Planned</th>
                    <th className="px-4 py-3 text-right">Spent</th>
                    <th className="px-4 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border)]">
                  {items.map((it) => (
                    <tr key={it.id} className="hover:bg-[var(--surface-2)]/50">
                      <td className="px-4 py-3 font-medium text-[var(--ink)]">
                        <div className="flex items-center gap-2">
                          <span>{it.title}</span>
                          {it.source === 'boq' && <Badge tone="neutral">from BOQ</Badge>}
                        </div>
                      </td>
                      <td className="px-4 py-3 text-[var(--muted)]">{formatLabel(it.category)}</td>
                      <td className="px-4 py-3 text-right font-mono tabular-nums text-[var(--ink)]">
                        {formatRs(it.planned_pkr)}
                      </td>
                      <td className="px-4 py-3 text-right font-mono tabular-nums text-[var(--ink)]">
                        {formatRs(it.spent_pkr)}
                      </td>
                      <td className="px-4 py-3 text-right">
                        {confirmDeleteId === it.id ? (
                          <div className="inline-flex items-center gap-1.5">
                            <Button variant="danger" size="sm" onClick={() => void handleDelete(it.id)}>
                              Delete
                            </Button>
                            <Button variant="ghost" size="sm" onClick={() => setConfirmDeleteId(null)}>
                              Cancel
                            </Button>
                          </div>
                        ) : (
                          <div className="inline-flex items-center gap-1">
                            <Button variant="ghost" size="sm" onClick={() => startEdit(it)} aria-label="Edit">
                              <Pencil className="h-3.5 w-3.5" />
                            </Button>
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={() => setConfirmDeleteId(it.id)}
                              aria-label="Remove"
                            >
                              <Trash2 className="h-3.5 w-3.5 text-red-400" />
                            </Button>
                          </div>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>
          )}
        </>
      )}
    </div>
  );
};
