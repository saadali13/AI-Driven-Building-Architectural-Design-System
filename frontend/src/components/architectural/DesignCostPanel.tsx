import { Fragment } from 'react';

/**
 * Construction cost of THIS design (backend: generation/design_cost.py).
 * Quantities are measured from the checked plan; every priced line cites its source row; items without a
 * verified unit price are listed but not priced; the total is cross-checked against the sourced market rate.
 */
interface BoqLine {
  group: string; item: string; quantity: number; unit: string;
  rate_pkr: number | null; amount_pkr: number | null; rate_source: string; quantity_basis: string;
}
interface DesignCost {
  city: string; tier: string;
  quantities: Record<string, any>;
  boq: BoqLine[];
  summary: { grey_structure_materials_pkr: number; labour_pkr: number; finishing_pkr: number; contingency_pct: number;
    contingency_pkr: number; grand_total_pkr: number; covered_sqft: number; per_sqft_pkr: number | null };
  cross_check: { market_turnkey_rate_pkr_per_sqft: number | null; market_turnkey_total_pkr: number | null;
    rate_source: string; difference_pct: number | null; materials_benchmark_pkr?: number | null;
    materials_difference_pct?: number | null; why_lower?: string };
  notes: string[];
}

const pkr = (v: number | null | undefined) =>
  v == null ? '-' : v >= 1e7 ? `PKR ${(v / 1e7).toFixed(2)} crore` : v >= 1e5 ? `PKR ${(v / 1e5).toFixed(2)} lakh` : `PKR ${Math.round(v).toLocaleString()}`;
const num = (v: number) => (Math.abs(v) >= 100 ? Math.round(v).toLocaleString() : (Math.round(v * 10) / 10).toLocaleString());

export default function DesignCostPanel({ cost }: { cost: DesignCost }) {
  const s = cost.summary, x = cost.cross_check, q = cost.quantities || {};
  const groups = Array.from(new Set(cost.boq.map((b) => b.group)));
  const card = (label: string, value: string, sub: string) => (
    <div className="p-3.5 rounded-xl bg-[#F7F7F2] border border-[#E2E7E1] space-y-1">
      <span className="text-[10px] text-[#68736C] font-semibold block">{label}</span>
      <p className="text-base font-bold font-mono text-[#23483D]">{value}</p>
      <span className="text-[9px] text-[#8C9890]">{sub}</span>
    </div>
  );
  return (
    <div className="space-y-5 text-xs">
      <div className="border-b border-[#E2E7E1] pb-3">
        <h3 className="font-bold text-[#202923] text-sm">Construction cost of this design</h3>
        <p className="text-[11px] text-[#68736C]">
          Measured from this house's own plan ({cost.city}, {cost.tier} finish). Updates with every change and regenerate.
        </p>
      </div>
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        {card('Total estimate', pkr(s.grand_total_pkr), `incl. ${s.contingency_pct}% contingency`)}
        {card('Per sq ft', s.per_sqft_pkr ? `PKR ${s.per_sqft_pkr.toLocaleString()}` : '-', `${num(s.covered_sqft)} sq ft covered incl. porch`)}
        {card('Grey structure', pkr(s.grey_structure_materials_pkr + s.labour_pkr), 'materials + labour')}
        {card('Finishing', pkr(s.finishing_pkr), 'tiles, doors, windows, sanitary, kitchen, electrical, paint')}
      </div>
      <div className="p-3 rounded-xl border border-[#E2E7E1] bg-white space-y-1">
        <p className="font-bold text-[#202923]">Cross-check with the market rate</p>
        <p className="text-[#4A5D50]">
          Same house at the sourced turnkey rate ({x.market_turnkey_rate_pkr_per_sqft ? `PKR ${x.market_turnkey_rate_pkr_per_sqft.toLocaleString()}/sq ft` : '-'}):{' '}
          <b>{pkr(x.market_turnkey_total_pkr)}</b>
          {x.difference_pct != null && <> - this estimate is {Math.abs(x.difference_pct)}% {x.difference_pct < 0 ? 'lower' : 'higher'}.</>}
        </p>
        {x.materials_benchmark_pkr != null && (
          <p className="text-[#4A5D50]">Materials vs sourced bulk-material benchmark: {pkr(x.materials_benchmark_pkr)} ({x.materials_difference_pct}%).</p>
        )}
        {x.why_lower && <p className="text-[10px] text-[#8C9890]">{x.why_lower}</p>}
        <p className="text-[10px] text-[#8C9890]">Rate source: {x.rate_source}</p>
      </div>
      <div className="overflow-x-auto rounded-xl border border-[#E2E7E1]">
        <table className="w-full text-[11px]">
          <thead className="bg-[#F7F7F2] text-[#68736C]">
            <tr>
              <th className="text-left p-2">Item</th><th className="text-right p-2">Quantity</th><th className="text-right p-2">Rate</th>
              <th className="text-right p-2">Amount</th><th className="text-left p-2">Price source</th>
            </tr>
          </thead>
          <tbody>
            {groups.map((g) => (
              <Fragment key={`g-${g}`}>
                <tr className="bg-[#EEF4F0]"><td colSpan={5} className="p-2 font-bold text-[#23483D]">{g}</td></tr>
                {cost.boq.filter((b) => b.group === g).map((b, i) => (
                  <tr key={`${g}-${i}`} className="border-t border-[#EEF0EC]">
                    <td className="p-2 text-[#202923]">{b.item}<div className="text-[9px] text-[#8C9890]">{b.quantity_basis}</div></td>
                    <td className="p-2 text-right font-mono">{num(b.quantity)} {b.unit}</td>
                    <td className="p-2 text-right font-mono">{b.rate_pkr == null ? '-' : b.rate_pkr.toLocaleString()}</td>
                    <td className="p-2 text-right font-mono">{b.amount_pkr == null ? '-' : b.amount_pkr.toLocaleString()}</td>
                    <td className={`p-2 text-[10px] ${b.amount_pkr == null ? 'text-[#B45309]' : 'text-[#68736C]'}`}>{b.rate_source}</td>
                  </tr>
                ))}
              </Fragment>
            ))}
            <tr className="border-t border-[#E2E7E1]"><td className="p-2" colSpan={3}>Contingency ({s.contingency_pct}%, engineering default, unverified)</td>
              <td className="p-2 text-right font-mono">{s.contingency_pkr.toLocaleString()}</td><td /></tr>
            <tr className="bg-[#F7F7F2] font-bold"><td className="p-2" colSpan={3}>Total</td>
              <td className="p-2 text-right font-mono">{s.grand_total_pkr.toLocaleString()}</td><td /></tr>
          </tbody>
        </table>
      </div>
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-[11px]">
        {[['Brick walls', `${num(q.brick_masonry_cft || 0)} cft`], ['RCC slabs', `${num(q.slab_concrete_cft || 0)} cft`],
          ['Stairs', `${num(q.stair_concrete_cft || 0)} cft`], ['Wall length', `${num(q.wall_length_ft || 0)} ft`],
          ['Doors', `${(q.doors || 0) + (q.main_doors || 0)}`], ['Windows / ventilators', `${q.windows || 0} / ${q.ventilators || 0}`],
          ['Plaster area', `${num(q.plaster_sqft || 0)} sq ft`], ['Boundary wall', `${num(q.boundary_wall_cft || 0)} cft`]].map(([k, v]) => (
          <div key={k} className="p-2 rounded-lg border border-[#E2E7E1] bg-white"><span className="text-[#68736C]">{k}</span><div className="font-mono font-bold text-[#202923]">{v}</div></div>
        ))}
      </div>
      <ul className="list-disc pl-5 text-[10px] text-[#68736C] space-y-0.5">{cost.notes.map((n) => <li key={n}>{n}</li>)}</ul>
    </div>
  );
}
