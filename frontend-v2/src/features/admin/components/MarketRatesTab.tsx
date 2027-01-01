import React, { useEffect, useState } from 'react';
import { ExternalLink, Plus, RefreshCw } from 'lucide-react';
import { Badge, Button } from '../../../design-system';
import { adminApi, type MarketRate } from '../adminApi';
import { useAdminQuery } from '../useAdminQuery';
import { AdminStateGate } from './NotEnabledState';
import { ConfirmActionModal } from './ConfirmActionModal';
import { DataTable } from './DataTable';
import { formatNumber } from './formatters';

/**
 * Rates that named builders print on their own websites. The server opens every page once a day; a figure that is no
 * longer there is listed first, with what the page says now. Clients see a new figure only after it is saved here.
 */
const STATE: Record<MarketRate['state'], { label: string; tone: 'success' | 'warning' | 'danger' | 'neutral' }> = {
  same: { label: 'Still on the page', tone: 'success' },
  changed: { label: 'Changed', tone: 'warning' },
  no_page: { label: 'Page did not open', tone: 'danger' },
  not_checked: { label: 'Not checked yet', tone: 'neutral' },
  no_builder: { label: 'No builder found', tone: 'neutral' },
};
const field = 'h-11 w-full rounded-[8px] border border-[var(--border)] bg-[var(--surface)] px-3 text-sm text-ink-900';
const span = (r: { low: number | null; high: number | null }) =>
  r.low == null ? '—' : r.low === r.high ? formatNumber(r.low) : `${formatNumber(r.low)} to ${formatNumber(r.high || 0)}`;
const today = () => new Date().toISOString().slice(0, 10);

type Form = { id?: string; builder: string; city: string; scope: string; tier: string; low: string; high: string; page_date: string; url: string; office: string; remove?: boolean };

export const MarketRatesTab: React.FC<{ onMessage: (m: { type: 'success' | 'error'; msg: string }) => void }> = ({ onMessage }) => {
  const query = useAdminQuery(() => adminApi.getMarketRates(), '/api/admin/costs/market', []);
  const [form, setForm] = useState<Form | null>(null);
  const [checking, setChecking] = useState(false);
  const running = checking || Boolean(query.data?.running);
  const refetch = query.refetch;

  useEffect(() => {
    if (!checking) return undefined;
    const t = window.setInterval(async () => {
      const r = await adminApi.getMarketRates().catch(() => null);
      if (r && !r.running) {
        setChecking(false);
        void refetch();
        onMessage({ type: 'success', msg: r.changed ? `${r.changed} rate${r.changed === 1 ? '' : 's'} changed. They are at the top.` : 'Checked. No rate has changed.' });
      }
    }, 3000);
    return () => window.clearInterval(t);
  }, [checking, refetch, onMessage]);

  const edit = (r: MarketRate, found?: { low: number; high: number }) =>
    setForm({
      id: r.id, builder: r.builder, city: r.city, scope: r.scope, tier: r.tier, url: r.url, office: r.office, page_date: today(),
      low: String(found?.low ?? r.low ?? ''), high: String(found?.high ?? r.high ?? ''),
    });
  const set = (k: keyof Form) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setForm((f) => (f ? { ...f, [k]: e.target.value } : f));

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="max-w-[60ch] text-sm text-[var(--text-2)]">
          What named builders print on their own websites. Each page is opened once a day. {query.data?.last_check ? `Last check: ${query.data.last_check}.` : 'No check has run yet.'}
        </p>
        <div className="flex gap-2">
          <Button variant="secondary" size="sm" loading={running} leftIcon={<RefreshCw className="h-4 w-4" />}
            onClick={async () => {
              try {
                await adminApi.checkMarketRates();
                setChecking(true);
              } catch (e: any) {
                onMessage({ type: 'error', msg: e?.message || 'The check could not start.' });
              }
            }}>
            {running ? 'Checking the pages' : 'Check now'}
          </Button>
          <Button variant="primary" size="sm" leftIcon={<Plus className="h-4 w-4" />}
            onClick={() => setForm({ builder: '', city: '', scope: 'grey', tier: '', low: '', high: '', page_date: today(), url: 'https://', office: '' })}>
            Add a builder
          </Button>
        </div>
      </div>

      <AdminStateGate query={query} skeletonRows={5}>
        {(data) => (
          <DataTable
            columns={[
              {
                key: 'builder', header: 'Builder',
                render: (r: any) => (
                  <div className="min-w-0 max-w-[280px]">
                    {r.url ? (
                      <a href={r.url} target="_blank" rel="noopener noreferrer nofollow" className="inline-flex items-center gap-1 font-semibold text-ink-900 underline decoration-[var(--border)] underline-offset-4">
                        {r.builder}<ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                      </a>
                    ) : <span className="text-[var(--text-2)]">None yet</span>}
                    {r.office && <p className="text-xs text-[var(--text-2)]">{r.office}</p>}
                  </div>
                ),
              },
              { key: 'city', header: 'City', render: (r: any) => <span className="text-sm">{r.city}</span> },
              { key: 'scope_label', header: 'Work', render: (r: any) => <span className="text-sm">{[r.scope_label, r.tier].filter(Boolean).join(', ') || '—'}</span> },
              { key: 'low', header: 'PKR per sq ft', align: 'right', render: (r: any) => <span className="whitespace-nowrap text-sm font-semibold tabular-nums">{span(r)}</span> },
              {
                key: 'state', header: 'Page',
                render: (r: any) => (
                  <div className="space-y-1">
                    <Badge tone={STATE[r.state as MarketRate['state']].tone}>{STATE[r.state as MarketRate['state']].label}</Badge>
                    {r.state === 'changed' && r.found.map((f: any) => (
                      <button key={`${f.low}-${f.high}`} type="button" onClick={() => edit(r, f)} className="block cursor-pointer text-left text-xs underline underline-offset-4">
                        Page now says {span(f)}
                      </button>
                    ))}
                  </div>
                ),
              },
              { key: 'page_date', header: 'Page date', render: (r: any) => <span className="whitespace-nowrap text-sm">{r.page_date || '—'}</span> },
              {
                key: 'actions', header: '', align: 'right',
                render: (r: any) => r.state !== 'no_builder' && (
                  <div className="flex justify-end gap-1.5">
                    <Button variant="secondary" size="sm" onClick={() => edit(r)}>Update</Button>
                    <Button variant="ghost" size="sm" onClick={() => setForm({ ...({} as Form), id: r.id, builder: r.builder, city: r.city, remove: true } as Form)}>Remove</Button>
                  </div>
                ),
              },
            ]}
            rows={data.items as any}
            rowKey={(r: any) => String(r.id)}
            emptyText="No builder rates yet."
          />
        )}
      </AdminStateGate>

      <ConfirmActionModal
        open={!!form}
        onClose={() => setForm(null)}
        title={form?.remove ? `Remove ${form.builder}, ${form.city}` : form?.id ? `New rate of ${form.builder}` : 'Add a builder'}
        description={form?.remove ? 'Clients no longer see this rate.' : 'Copy the figure from the builder\'s own page. Clients see it with the builder\'s name, the link and the date.'}
        confirmLabel={form?.remove ? 'Remove' : 'Save and show'}
        destructive={Boolean(form?.remove)}
        extraContent={
          form && !form.remove && (
            <div className="grid gap-3 sm:grid-cols-2">
              {!form.id && (
                <>
                  <label className="space-y-1 text-sm">Builder<input className={field} value={form.builder} onChange={set('builder')} /></label>
                  <label className="space-y-1 text-sm">City<input className={field} value={form.city} onChange={set('city')} /></label>
                  <label className="space-y-1 text-sm">Work
                    <select className={field} value={form.scope} onChange={set('scope')}>
                      <option value="grey">Grey structure with material</option>
                      <option value="finishing">Finishing only</option>
                      <option value="turnkey">Complete house</option>
                      <option value="labour">Labour only</option>
                    </select>
                  </label>
                  <label className="space-y-1 text-sm">Finish
                    <select className={field} value={form.tier} onChange={set('tier')}>
                      <option value="">Any</option>
                      <option value="economy">Economy</option>
                      <option value="standard">Standard</option>
                      <option value="premium">Premium</option>
                    </select>
                  </label>
                  <label className="space-y-1 text-sm sm:col-span-2">Address of the page<input className={field} type="url" value={form.url} onChange={set('url')} /></label>
                  <label className="space-y-1 text-sm sm:col-span-2">Office address<input className={field} value={form.office} onChange={set('office')} /></label>
                </>
              )}
              <label className="space-y-1 text-sm">From, PKR per sq ft<input className={field} type="number" min={100} max={40000} value={form.low} onChange={set('low')} /></label>
              <label className="space-y-1 text-sm">To, PKR per sq ft<input className={field} type="number" min={100} max={40000} value={form.high} onChange={set('high')} /></label>
              <label className="space-y-1 text-sm">Date on the page<input className={field} type="date" value={form.page_date} onChange={set('page_date')} /></label>
            </div>
          )
        }
        onConfirm={async (reason) => {
          if (!form) return;
          await adminApi.saveMarketRate(
            form.remove ? { id: form.id, remove: true, reason } : { ...form, low: Number(form.low), high: Number(form.high || form.low), reason }
          );
          onMessage({ type: 'success', msg: form.remove ? 'Rate removed.' : 'Saved. Clients see it now.' });
          refetch();
        }}
      />
    </div>
  );
};
