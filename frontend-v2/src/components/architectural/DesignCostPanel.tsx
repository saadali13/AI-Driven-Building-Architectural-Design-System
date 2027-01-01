import { Fragment } from 'react';
import { ExternalLink } from 'lucide-react';

/**
 * Construction cost of THIS design (backend: generation/design_cost.py).
 * Quantities are measured from the checked plan; every priced line cites its source row; items without a
 * verified unit price are listed but not priced; the total is cross-checked against named market websites
 * (each website's published rate x this design's covered area - no live scraping).
 * Colours come from the theme tokens, so the panel reads the same in dark and light mode.
 */
interface BoqLine {
  group: string; item: string; quantity: number; unit: string;
  rate_pkr: number | null; amount_pkr: number | null; rate_source: string; quantity_basis: string;
  contractor?: string; approved_on?: string;
}
export interface MarketSource {
  source: string; url?: string | null; cost_id?: string; city?: string | null; tier?: string | null;
  rate_date?: string | null; rate_pkr_per_sqft: number; total_pkr: number; formula: string; exact_match?: boolean;
}
interface DesignCost {
  city: string; tier: string;
  quantities: Record<string, any>;
  boq: BoqLine[];
  summary: { grey_structure_materials_pkr: number; labour_pkr: number; finishing_pkr: number; contingency_pct: number;
    contingency_pkr: number; grand_total_pkr: number; covered_sqft: number; per_sqft_pkr: number | null;
    front_works_allowance_pkr?: number; grand_total_with_front_works_pkr?: number;
    basement_pkr?: number; basement_sqft?: number };
  cross_check: { market_turnkey_rate_pkr_per_sqft: number | null; market_turnkey_total_pkr: number | null;
    rate_source: string; difference_pct: number | null; materials_benchmark_pkr?: number | null;
    materials_difference_pct?: number | null; why_lower?: string;
    sources?: MarketSource[]; range_pkr?: [number, number] | null; median_pkr?: number | null; sources_note?: string };
  notes: string[];
  previous_total_pkr?: number;
  contractor_prices?: { item: string; rate_pkr: number; unit: string; contractor: string; approved_on?: string }[];
}

const pkr = (v: number | null | undefined) =>
  v == null ? '-' : v >= 1e7 ? `PKR ${(v / 1e7).toFixed(2)} crore` : v >= 1e5 ? `PKR ${(v / 1e5).toFixed(2)} lakh` : `PKR ${Math.round(v).toLocaleString()}`;
const num = (v: number) => (Math.abs(v) >= 100 ? Math.round(v).toLocaleString() : (Math.round(v * 10) / 10).toLocaleString());
const safeUrl = (u?: string | null) => (u && /^https:\/\//i.test(u) ? u : null);
const host = (u: string) => {
  try { return new URL(u).hostname.replace(/^www\./, ''); } catch { return u; }
};

const FRONT_WORKS_GROUP = 'Front works (allowance - replace with a contractor quote)';

function Card({ label, value, sub }: { label: string; value: string; sub: string }) {
  return (
    <div className="p-3.5 rounded-xl bg-surface-2 border border-line space-y-1">
      <span className="text-[10px] text-slate-500 font-semibold block">{label}</span>
      <p className="text-base font-bold font-mono text-ink-900">{value}</p>
      <span className="text-[10px] text-muted">{sub}</span>
    </div>
  );
}

function BoqRow({ b }: { b: BoqLine }) {
  return (
    <tr className="border-t border-line">
      <td className="p-2 text-ink-900">{b.item}<div className="text-[10px] text-muted">{b.quantity_basis}</div></td>
      <td className="p-2 text-right font-mono text-ink-700">{num(b.quantity)} {b.unit}</td>
      <td className="p-2 text-right font-mono text-ink-700">{b.rate_pkr == null ? '-' : b.rate_pkr.toLocaleString()}</td>
      <td className="p-2 text-right font-mono text-ink-900">{b.amount_pkr == null ? '-' : b.amount_pkr.toLocaleString()}</td>
      <td className={`p-2 text-[10px] ${b.amount_pkr == null ? 'text-warning' : 'text-slate-500'}`}>{b.contractor ? `${b.contractor}, verified contractor. Approved on ${b.approved_on || '-'}` : b.rate_source}</td>
    </tr>
  );
}

export function MarketSourcesTable({ x, coveredSqft }: { x: DesignCost['cross_check']; coveredSqft: number }) {
  const rows = x.sources || [];
  if (!rows.length) return null;
  return (
    <section className="rounded-xl border border-line bg-surface overflow-hidden" aria-labelledby="market-sources-h">
      <div className="p-3 space-y-1 border-b border-line">
        <h4 id="market-sources-h" className="font-bold text-ink-900 text-[13px]">Estimated cost from construction websites</h4>
        <p className="text-slate-500">
          Each website's published rate per sq ft x this house's {num(coveredSqft)} sq ft.
          {x.range_pkr && <> Range <b className="text-ink-900">{pkr(x.range_pkr[0])} - {pkr(x.range_pkr[1])}</b>,</>}
          {x.median_pkr != null && <> median <b className="text-ink-900">{pkr(x.median_pkr)}</b>.</>}
        </p>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-[11px]">
          <thead className="bg-surface-2 text-slate-500">
            <tr>
              <th scope="col" className="text-left p-2">Website</th>
              <th scope="col" className="text-left p-2">City / finish</th>
              <th scope="col" className="text-left p-2">Rate date</th>
              <th scope="col" className="text-right p-2">Rate / sq ft</th>
              <th scope="col" className="text-right p-2">This house</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => {
              const url = safeUrl(r.url);
              return (
                <tr key={`${r.source}-${r.cost_id ?? r.rate_pkr_per_sqft}`} className="border-t border-line align-top">
                  <td className="p-2 text-ink-900">
                    {url ? (
                      <a href={url} target="_blank" rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 font-semibold underline decoration-line underline-offset-2 hover:text-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent rounded">
                        {r.source}<ExternalLink className="h-3 w-3" aria-hidden="true" />
                        <span className="sr-only">(opens {host(url)} in a new tab)</span>
                      </a>
                    ) : <span className="font-semibold">{r.source}</span>}
                    {r.exact_match && <span className="ml-1.5 text-[9px] px-1.5 py-0.5 rounded-full bg-accent-soft text-ink-900">same city and finish</span>}
                    <div className="text-[10px] text-muted font-mono">{r.formula}</div>
                  </td>
                  <td className="p-2 text-ink-700 capitalize">{[r.city, r.tier].filter(Boolean).join(' / ') || '-'}</td>
                  <td className="p-2 text-ink-700 font-mono">{r.rate_date || '-'}</td>
                  <td className="p-2 text-right font-mono text-ink-700">{Math.round(r.rate_pkr_per_sqft).toLocaleString()}</td>
                  <td className="p-2 text-right font-mono font-bold text-ink-900">{pkr(r.total_pkr)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {x.sources_note && <p className="p-3 pt-2 text-[10px] text-muted border-t border-line">{x.sources_note}</p>}
    </section>
  );
}

export default function DesignCostPanel({ cost }: { cost: DesignCost }) {
  const s = cost.summary, x = cost.cross_check, q = cost.quantities || {};
  const groups = Array.from(new Set(cost.boq.map((b) => b.group)));
  const sourcedGroups = groups.filter((g) => g !== FRONT_WORKS_GROUP);
  const frontWorksLines = cost.boq.filter((b) => b.group === FRONT_WORKS_GROUP);
  const hasFrontWorks = frontWorksLines.length > 0 || s.front_works_allowance_pkr != null;
  const hasBasement = (s.basement_pkr || 0) > 0;
  return (
    <div className="space-y-5 text-xs">
      <div className="border-b border-line pb-3">
        <h3 className="font-bold text-ink-900 text-sm">Construction cost of this design</h3>
        <p className="text-[11px] text-slate-500">
          Measured from this house's own plan ({cost.city}, {cost.tier} finish). Updates with every change and regenerate.
        </p>
      </div>
      <div className={`grid grid-cols-2 gap-3 ${hasBasement ? 'sm:grid-cols-5' : 'sm:grid-cols-4'}`}>
        <Card label="Total estimate" value={pkr(s.grand_total_pkr)} sub={`incl. ${s.contingency_pct}% contingency${hasBasement ? ' and basement' : ''}`} />
        <Card label="Per sq ft" value={s.per_sqft_pkr ? `PKR ${s.per_sqft_pkr.toLocaleString()}` : '-'} sub={`${num(s.covered_sqft)} sq ft covered incl. porch`} />
        <Card label="Grey structure" value={pkr(s.grey_structure_materials_pkr + s.labour_pkr)} sub="materials + labour" />
        <Card label="Finishing" value={pkr(s.finishing_pkr)} sub="tiles, doors, windows, sanitary, kitchen, electrical, paint" />
        {hasBasement && <Card label="Basement" value={pkr(s.basement_pkr)} sub={`${num(s.basement_sqft || 0)} sq ft, structure + finishing`} />}
      </div>
      {(cost.contractor_prices?.length || 0) > 0 && (
        <div className="p-3 rounded-xl border border-line bg-accent-soft space-y-1 text-ink-900" role="status">
          <p className="font-bold">{cost.contractor_prices!.length === 1 ? '1 price' : `${cost.contractor_prices!.length} prices`} in {cost.city} updated by verified contractors</p>
          <p>{cost.contractor_prices!.map((c) => `${c.item.split(':')[0]}: PKR ${c.rate_pkr.toLocaleString()} (${c.contractor}, approved ${c.approved_on || '-'})`).join('. ')}.</p>
          {cost.previous_total_pkr != null && <p>The total was {pkr(cost.previous_total_pkr)} before this change.</p>}
        </div>
      )}
      <div className="p-3 rounded-xl border border-line bg-surface space-y-1">
        <p className="font-bold text-ink-900">Cross-check with the market rate</p>
        <p className="text-ink-700">
          Same house at the sourced turnkey rate ({x.market_turnkey_rate_pkr_per_sqft ? `PKR ${x.market_turnkey_rate_pkr_per_sqft.toLocaleString()}/sq ft` : '-'}):{' '}
          <b className="text-ink-900">{pkr(x.market_turnkey_total_pkr)}</b>
          {x.difference_pct != null && <> - this estimate is {Math.abs(x.difference_pct)}% {x.difference_pct < 0 ? 'lower' : 'higher'}.</>}
        </p>
        {x.materials_benchmark_pkr != null && (
          <p className="text-ink-700">Materials vs sourced bulk-material benchmark: {pkr(x.materials_benchmark_pkr)} ({x.materials_difference_pct}%).</p>
        )}
        {x.why_lower && <p className="text-[10px] text-muted">{x.why_lower}</p>}
        <p className="text-[10px] text-muted">Rate source: {x.rate_source}</p>
      </div>
      <MarketSourcesTable x={x} coveredSqft={s.covered_sqft} />
      <div className="overflow-x-auto rounded-xl border border-line bg-surface">
        <table className="w-full text-[11px]">
          <thead className="bg-surface-2 text-slate-500">
            <tr>
              <th scope="col" className="text-left p-2">Item</th><th scope="col" className="text-right p-2">Quantity</th>
              <th scope="col" className="text-right p-2">Rate</th><th scope="col" className="text-right p-2">Amount</th>
              <th scope="col" className="text-left p-2">Price source</th>
            </tr>
          </thead>
          <tbody>
            {sourcedGroups.map((g) => (
              <Fragment key={`g-${g}`}>
                <tr className="bg-surface-2 border-t border-line"><td colSpan={5} className="p-2 font-bold text-ink-900">{g}</td></tr>
                {cost.boq.filter((b) => b.group === g).map((b, i) => <BoqRow key={`${g}-${i}`} b={b} />)}
              </Fragment>
            ))}
            <tr className="border-t border-line text-ink-700"><td className="p-2" colSpan={3}>Contingency ({s.contingency_pct}%, engineering default, unverified)</td>
              <td className="p-2 text-right font-mono">{s.contingency_pkr.toLocaleString()}</td><td /></tr>
            <tr className="bg-accent-soft border-t border-line font-bold text-ink-900"><td className="p-2" colSpan={3}>Sourced construction total</td>
              <td className="p-2 text-right font-mono">{s.grand_total_pkr.toLocaleString()}</td><td /></tr>
            {hasFrontWorks && (
              <>
                <tr className="border-t-2 border-line" style={{ background: 'color-mix(in srgb, var(--warning) 12%, transparent)' }}>
                  <td colSpan={5} className="p-2 font-bold text-warning">{FRONT_WORKS_GROUP}</td>
                </tr>
                {frontWorksLines.map((b, i) => <BoqRow key={`fw-${i}`} b={b} />)}
                {s.front_works_allowance_pkr != null && (
                  <tr className="border-t border-line text-ink-700">
                    <td className="p-2" colSpan={3}>Front works allowance (unverified - replace with contractor quote)</td>
                    <td className="p-2 text-right font-mono">{s.front_works_allowance_pkr.toLocaleString()}</td><td />
                  </tr>
                )}
                {s.grand_total_with_front_works_pkr != null && (
                  <tr className="bg-accent-soft font-bold border-t border-line text-ink-900">
                    <td className="p-2" colSpan={3}>Grand total (incl. front works allowance)</td>
                    <td className="p-2 text-right font-mono">{s.grand_total_with_front_works_pkr.toLocaleString()}</td><td />
                  </tr>
                )}
              </>
            )}
          </tbody>
        </table>
      </div>
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-[11px]">
        {[['Brick walls', `${num(q.brick_masonry_cft || 0)} cft`], ['RCC slabs', `${num(q.slab_concrete_cft || 0)} cft`],
          ['Stairs', `${num(q.stair_concrete_cft || 0)} cft`], ['Wall length', `${num(q.wall_length_ft || 0)} ft`],
          ['Doors', `${(q.doors || 0) + (q.main_doors || 0)}`], ['Windows / ventilators', `${q.windows || 0} / ${q.ventilators || 0}`],
          ['Plaster area', `${num(q.plaster_sqft || 0)} sq ft`], ['Boundary wall', `${num(q.boundary_wall_cft || 0)} cft`]].map(([k, v]) => (
          <div key={k} className="p-2 rounded-lg border border-line bg-surface-2"><span className="text-slate-500">{k}</span><div className="font-mono font-bold text-ink-900">{v}</div></div>
        ))}
      </div>
      <ul className="list-disc pl-5 text-[10px] text-slate-500 space-y-0.5">{cost.notes.map((n) => <li key={n}>{n}</li>)}</ul>
    </div>
  );
}
