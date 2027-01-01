import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { BadgeCheck, Edit3, Plus, RefreshCw, ShieldAlert, Wallet } from 'lucide-react';
import { Badge, Button, Card, EmptyState, PageHeader, Skeleton, Toast } from '../../design-system';
import { CommunityApiError, communityApi } from '../../services/communityApi';

type PriceRow = Awaited<ReturnType<typeof communityApi.getContractorPrices>>['items'][number];
type CatalogItem = Awaited<ReturnType<typeof communityApi.getContractorPrices>>['catalog'][number];

type Kind = CatalogItem['kind'];

const CITIES = ['Lahore', 'Islamabad', 'Rawalpindi', 'Karachi', 'Faisalabad', 'Multan', 'Peshawar', 'Quetta', 'Sialkot', 'Gujranwala'];

/** The price our estimates use now for this item in this city, and how far the proposed one is from it. */
function inUse(c: CatalogItem, city: string, proposed: number): string {
  const hit = Object.entries(c.rates || {}).find(([k]) => k.toLowerCase() === city.trim().toLowerCase());
  const any = hit || Object.entries(c.rates || {}).find(([k]) => /pakistan/i.test(k));
  if (!any) return `We have no price for this in ${city || 'this city'} yet. Yours would be the first.`;
  const now = Number(any[1].rate_pkr);
  const d = proposed > 0 ? Math.round(((proposed - now) / now) * 1000) / 10 : null;
  return `In use now${hit ? ` in ${hit[0]}` : ' (country-wide)'}: PKR ${now.toLocaleString('en-PK')} ${c.unit}${any[1].date ? `, dated ${any[1].date}` : ''}.${
    d == null ? '' : d === 0 ? ' Your price is the same.' : ` Yours is ${Math.abs(d)}% ${d > 0 ? 'higher' : 'lower'}.${Math.abs(d) > 20 ? ' Add a bill or quotation in the notes, as the difference is large.' : ''}`
  }`;
}

export const ContractorPricesPage: React.FC = () => {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [items, setItems] = useState<PriceRow[]>([]);
  const [catalog, setCatalog] = useState<CatalogItem[]>([]);
  const [verified, setVerified] = useState(false);

  const [editingId, setEditingId] = useState<string | null>(null);
  const [category, setCategory] = useState<Kind>('material');
  const [itemKey, setItemKey] = useState('');
  const [ratePkr, setRatePkr] = useState('');
  const [city, setCity] = useState('Lahore');
  const [effectiveFrom, setEffectiveFrom] = useState(() => new Date().toISOString().slice(0, 10));
  const [notes, setNotes] = useState('');
  const [saving, setSaving] = useState(false);
  const [toast, setToast] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await communityApi.getContractorPrices();
      setItems(res.items || []);
      setCatalog(res.catalog || []);
      setVerified(Boolean(res.verified));
      if (!itemKey && res.catalog?.length) {
        const first = res.catalog.find((c) => c.kind === 'material') || res.catalog[0];
        if (first) {
          setCategory(first.kind);
          setItemKey(first.item_key);
        }
      }
    } catch (err: any) {
      setError(err?.message || 'Could not load price submissions.');
    } finally {
      setLoading(false);
    }
  }, [itemKey]);

  useEffect(() => {
    void load();
  }, [load]);

  const filteredCatalog = useMemo(
    () => catalog.filter((c) => c.kind === category),
    [catalog, category]
  );

  const selectedCatalogItem = useMemo(
    () => catalog.find((c) => c.item_key === itemKey) || null,
    [catalog, itemKey]
  );

  const handleCategoryChange = (nextCat: Kind) => {
    setCategory(nextCat);
    const first = catalog.find((c) => c.kind === nextCat);
    if (first) setItemKey(first.item_key);
  };

  const startEdit = (row: PriceRow) => {
    setEditingId(row.id);
    const known = catalog.find((c) => c.item_key === row.item_key);
    setCategory(known?.kind || row.category);
    setItemKey(row.item_key);
    setRatePkr(String(row.rate_pkr));
    setCity(row.city);
    setEffectiveFrom(row.effective_from || new Date().toISOString().slice(0, 10));
    setNotes(row.notes || '');
  };

  const resetForm = () => {
    setEditingId(null);
    setRatePkr('');
    setNotes('');
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const numericRate = Number(ratePkr);
    if (!itemKey || !Number.isFinite(numericRate) || numericRate <= 0 || !city.trim()) {
      setToast({ type: 'error', msg: 'Please choose an item, enter a positive PKR rate, and enter a city.' });
      return;
    }
    setSaving(true);
    try {
      await communityApi.saveContractorPrice({
        ...(editingId ? { id: editingId } : {}),
        category: category === 'labour' ? 'labour' : 'material',
        item_key: itemKey,
        rate_pkr: numericRate,
        city: city.trim(),
        effective_from: effectiveFrom,
        notes: notes.trim(),
      });
      setToast({
        type: 'success',
        msg: editingId ? 'Pending rate updated.' : 'Sent. You will get a message when an administrator has decided.',
      });
      resetForm();
      await load();
    } catch (err: any) {
      setToast({
        type: 'error',
        msg: err instanceof CommunityApiError ? err.message : err?.message || 'Could not save rate.',
      });
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-5 max-w-[1200px]">
      {toast && (
        <Toast
          tone={toast.type === 'error' ? 'danger' : 'success'}
          title={toast.msg}
          onDismiss={() => setToast(null)}
        />
      )}

      <PageHeader
        title="My Prices"
        description="Tell us when a price changes in your city. An administrator checks it, and once approved every estimate in that city uses it."
      />

      {!loading && !verified && (
        <Card padding="md" className="border-amber-200 bg-amber-50/70 flex items-center justify-between gap-3 flex-wrap">
          <div className="flex items-start gap-2.5">
            <ShieldAlert className="h-4 w-4 text-amber-700 shrink-0 mt-0.5" aria-hidden="true" />
            <div className="text-xs text-ink-900">
              <p className="font-semibold">PEC verification required to submit prices</p>
              <p className="text-[11px] text-ink-700">
                Only verified contractors can submit material and labour rates to the platform cross-check queue.
              </p>
            </div>
          </div>
          <Link to="/app/contractor/verification">
            <Button variant="primary" size="sm" leftIcon={<BadgeCheck className="h-3.5 w-3.5" />}>
              Get Verified
            </Button>
          </Link>
        </Card>
      )}

      {/* Submit / Edit Form */}
      <Card padding="md" className="bg-[var(--surface-1)] border-[var(--border)] space-y-4">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-sm font-bold text-[var(--ink)]">
            {editingId ? 'Edit pending rate submission' : 'Propose a new price'}
          </h2>
          {editingId && (
            <Button variant="ghost" size="sm" onClick={resetForm}>
              Cancel edit
            </Button>
          )}
        </div>

        <form onSubmit={(e) => void handleSubmit(e)} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3 items-end">
          <div className="space-y-1">
            <label htmlFor="cp-category" className="block text-[11px] font-semibold text-[var(--muted)]">
              Category
            </label>
            <select
              id="cp-category"
              value={category}
              disabled={!verified}
              onChange={(e) => handleCategoryChange(e.target.value as Kind)}
              className="min-h-[44px] sm:min-h-[40px] w-full px-3 rounded-[8px] border border-[var(--border)] text-xs bg-[var(--surface-2)] text-[var(--ink)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent)]"
            >
              <option value="material">Material</option>
              <option value="labour">Labour</option>
              <option value="rate">Your rate per sq ft</option>
            </select>
          </div>

          <div className="space-y-1 lg:col-span-2">
            <label htmlFor="cp-item" className="block text-[11px] font-semibold text-[var(--muted)]">
              Item ({selectedCatalogItem?.unit || 'unit'})
            </label>
            <select
              id="cp-item"
              value={itemKey}
              disabled={!verified}
              onChange={(e) => setItemKey(e.target.value)}
              className="min-h-[44px] sm:min-h-[40px] w-full px-3 rounded-[8px] border border-[var(--border)] text-xs bg-[var(--surface-2)] text-[var(--ink)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent)]"
            >
              {filteredCatalog.map((c) => (
                <option key={c.item_key} value={c.item_key}>
                  {c.label} ({c.unit})
                </option>
              ))}
            </select>
          </div>

          <div className="space-y-1">
            <label htmlFor="cp-rate" className="block text-[11px] font-semibold text-[var(--muted)]">
              Rate (PKR)
            </label>
            <input
              id="cp-rate"
              type="number"
              inputMode="decimal"
              min={1}
              max={10000000}
              step="any"
              disabled={!verified}
              value={ratePkr}
              onChange={(e) => setRatePkr(e.target.value)}
              placeholder="e.g. 1350"
              className="min-h-[44px] sm:min-h-[40px] w-full px-3 rounded-[8px] border border-[var(--border)] text-xs bg-[var(--surface-2)] text-[var(--ink)] font-mono focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent)]"
            />
          </div>

          <div className="space-y-1">
            <label htmlFor="cp-city" className="block text-[11px] font-semibold text-[var(--muted)]">
              City
            </label>
            <input
              id="cp-city"
              type="text"
              list="cp-city-list"
              disabled={!verified}
              value={city}
              onChange={(e) => setCity(e.target.value)}
              placeholder="Lahore"
              className="min-h-[44px] sm:min-h-[40px] w-full px-3 rounded-[8px] border border-[var(--border)] text-xs bg-[var(--surface-2)] text-[var(--ink)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent)]"
            />
            <datalist id="cp-city-list">
              {CITIES.map((c) => (
                <option key={c} value={c} />
              ))}
            </datalist>
          </div>

          <div className="space-y-1">
            <label htmlFor="cp-date" className="block text-[11px] font-semibold text-[var(--muted)]">
              Effective date
            </label>
            <input
              id="cp-date"
              type="date"
              disabled={!verified}
              value={effectiveFrom}
              onChange={(e) => setEffectiveFrom(e.target.value)}
              className="min-h-[44px] sm:min-h-[40px] w-full px-3 rounded-[8px] border border-[var(--border)] text-xs bg-[var(--surface-2)] text-[var(--ink)] font-mono focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent)]"
            />
          </div>

          <div className="space-y-1 sm:col-span-2 lg:col-span-5">
            <label htmlFor="cp-notes" className="block text-[11px] font-semibold text-[var(--muted)]">
              Source / notes (dealer name, brand, receipt ref)
            </label>
            <input
              id="cp-notes"
              type="text"
              maxLength={300}
              disabled={!verified}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="e.g. Maple Leaf cement quote from Hall Road dealer"
              className="min-h-[44px] sm:min-h-[40px] w-full px-3 rounded-[8px] border border-[var(--border)] text-xs bg-[var(--surface-2)] text-[var(--ink)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent)]"
            />
          </div>

          {selectedCatalogItem && (
            <p className="text-sm text-[var(--text-2)] sm:col-span-2 lg:col-span-6" aria-live="polite">{inUse(selectedCatalogItem, city, Number(ratePkr))}</p>
          )}

          <div className="flex justify-end">
            <Button
              type="submit"
              variant="primary"
              size="sm"
              loading={saving}
              disabled={!verified || saving || !ratePkr || !city.trim()}
              leftIcon={<Plus className="h-3.5 w-3.5" />}
              className="w-full min-h-[44px] sm:min-h-[40px]"
            >
              {editingId ? 'Update' : 'Submit'}
            </Button>
          </div>
        </form>
      </Card>

      {/* Submissions Table */}
      <Card padding="md" className="bg-[var(--surface-1)] border-[var(--border)] space-y-3">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-sm font-bold text-[var(--ink)]">Your submitted prices</h2>
          <Button variant="ghost" size="sm" onClick={() => void load()} leftIcon={<RefreshCw className="h-3.5 w-3.5" />}>
            Refresh
          </Button>
        </div>

        {loading ? (
          <Skeleton className="h-36 w-full" />
        ) : error ? (
          <p className="text-xs text-danger py-4">{error}</p>
        ) : items.length === 0 ? (
          <EmptyState
            icon={<Wallet className="h-5 w-5" />}
            title="No price submissions yet"
            description="Propose a material, labour or per sq ft price above. It waits until an administrator has checked it."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-[var(--border)] text-[11px] text-[var(--muted)] text-left">
                  <th className="py-2 pr-2 font-semibold">Category</th>
                  <th className="py-2 pr-2 font-semibold">Item</th>
                  <th className="py-2 pr-2 font-semibold">Unit</th>
                  <th className="py-2 pr-2 font-semibold text-right">Rate (PKR)</th>
                  <th className="py-2 pr-2 font-semibold">City</th>
                  <th className="py-2 pr-2 font-semibold">Effective</th>
                  <th className="py-2 pr-2 font-semibold">Notes</th>
                  <th className="py-2 pr-2 font-semibold">Status</th>
                  <th className="py-2 text-right font-semibold">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border)]">
                {items.map((r) => (
                  <tr key={r.id} className="hover:bg-[var(--surface-2)]/60">
                    <td className="py-2.5 pr-2 capitalize text-[var(--text-2)]">{r.category}</td>
                    <td className="py-2.5 pr-2 font-semibold text-ink-900">{r.item_label || r.item_key}</td>
                    <td className="py-2.5 pr-2 text-[var(--text-2)]">{r.unit}</td>
                    <td className="py-2.5 pr-2 text-right font-mono font-semibold text-ink-900 tabular-nums">
                      PKR {Number(r.rate_pkr).toLocaleString('en-IN')}
                    </td>
                    <td className="py-2.5 pr-2">{r.city}</td>
                    <td className="py-2.5 pr-2 font-mono text-[var(--text-2)]">{r.effective_from}</td>
                    <td className="py-2.5 pr-2 max-w-[200px] truncate text-[var(--text-2)]" title={r.notes}>
                      {r.notes || '—'}
                    </td>
                    <td className="py-2.5 pr-2">
                      <div className="space-y-0.5">
                        <Badge
                          tone={
                            r.status === 'approved'
                              ? 'success'
                              : r.status === 'rejected'
                              ? 'danger'
                              : r.status === 'pending'
                              ? 'warning'
                              : 'neutral'
                          }
                        >
                          {r.status}
                        </Badge>
                        {r.admin_note && (
                          <p className="text-[10px] text-[var(--text-2)] max-w-[160px] truncate" title={r.admin_note}>
                            {r.admin_note}
                          </p>
                        )}
                      </div>
                    </td>
                    <td className="py-2.5 text-right">
                      {r.status === 'pending' ? (
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => startEdit(r)}
                          leftIcon={<Edit3 className="h-3 w-3" />}
                        >
                          Edit
                        </Button>
                      ) : (
                        <span className="text-[11px] text-slate-400">—</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
};
