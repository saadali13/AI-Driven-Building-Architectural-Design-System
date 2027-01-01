import React, { useEffect, useState } from 'react';
import { ExternalLink, Loader2, MapPin } from 'lucide-react';
import { Link } from 'react-router-dom';
import { apiService, type BuilderRate, type BuilderRatesReply } from '../../services/apiService';

/**
 * What this house costs at the rates of named builders: rates companies print on their own websites, and rates
 * verified contractors wrote in their ArchiCraft listing. Every figure comes from the server with its source.
 */

const money = (v: number) =>
  v >= 1e7 ? `${(v / 1e7).toFixed(2)} crore` : v >= 1e5 ? `${(v / 1e5).toFixed(1)} lakh` : Math.round(v).toLocaleString('en-PK');
const span = (a: number, b: number, f: (v: number) => string) => (a === b ? f(a) : `${f(a)} to ${f(b)}`);
const plain = (v: number) => v.toLocaleString('en-PK');

function day(s?: string) {
  if (!s) return 'date not printed';
  if (/^\d{4}$/.test(s)) return `${s}, no exact date`;
  const q = /^(\d{4})-Q(\d)$/.exec(s);
  if (q) return `quarter ${q[2]} of ${q[1]}`;
  if (/^\d{4}-\d{2}$/.test(s)) return new Date(`${s}-01T00:00:00`).toLocaleDateString('en-GB', { month: 'long', year: 'numeric' });
  const d = new Date(`${s}T00:00:00`);
  return Number.isNaN(d.getTime()) ? s : d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
}

const Row: React.FC<{ r: BuilderRate; here?: boolean }> = ({ r, here }) => {
  const url = r.url && /^https:\/\//i.test(r.url) ? r.url : null;
  return (
    <li className="grid gap-x-6 gap-y-1 px-4 py-4 sm:grid-cols-[minmax(0,1fr)_auto] sm:px-5">
      <div className="min-w-0 space-y-1">
        <p className="text-base font-semibold text-ink-900">
          {url ? (
            <a href={url} target="_blank" rel="noopener noreferrer nofollow" className="inline-flex items-center gap-1.5 underline decoration-[var(--border)] underline-offset-4 hover:text-accent">
              {r.builder}
              <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
              <span className="sr-only">(their website, new tab)</span>
            </a>
          ) : here ? <Link to="/marketplace" className="underline decoration-[var(--border)] underline-offset-4 hover:text-accent">{r.builder}</Link> : r.builder}
        </p>
        {(r.office || url) && (
          <p className="flex flex-wrap items-baseline gap-x-3 text-sm text-[var(--text-2)]">
            {r.office && <span className="inline-flex items-baseline gap-1"><MapPin className="h-3.5 w-3.5 shrink-0 translate-y-0.5" aria-hidden="true" />{r.office}</span>}
            {r.phone && <a href={`tel:${r.phone.replace(/[^+\d]/g, '')}`} className="underline decoration-[var(--border)] underline-offset-4">{r.phone}</a>}
            {url && <span className="break-all">{new URL(url).hostname.replace(/^www\./, '')}</span>}
          </p>
        )}
        {r.includes && <p className="text-sm text-[var(--text-2)]">With: {r.includes}</p>}
        {r.excludes && <p className="text-sm text-[var(--text-2)]">Not in it: {r.excludes}</p>}
        {r.note && <p className="text-sm text-[var(--muted)]">{r.note}</p>}
        {here ? (
          <p className="text-sm text-[var(--muted)]">{[r.city, r.price_text, r.rating ? `${r.rating} of 5 from ${r.reviews} review${r.reviews === 1 ? '' : 's'}` : ''].filter(Boolean).join(' · ')}</p>
        ) : (
          <p className="text-sm text-[var(--muted)]">Page dated {day(r.page_date)}. Read on {day(r.read_on)}.</p>
        )}
        {r.changed && <p className="text-sm text-[var(--warning)]">This figure is no longer on their page. Open it for the new rate.</p>}
      </div>
      <div className="sm:text-right">
        <p className="text-base font-semibold tabular-nums text-ink-900">PKR {span(r.total_low, r.total_high, money)}</p>
        <p className="text-sm tabular-nums text-[var(--text-2)]">{span(r.low, r.high, plain)} per sq ft</p>
      </div>
    </li>
  );
};

interface Props {
  city: string;
  sqft: number;
  marla?: number;
  tier?: string;
}

export const BuilderRates: React.FC<Props> = ({ city, sqft, marla, tier = 'standard' }) => {
  const [data, setData] = useState<BuilderRatesReply | null>(null);
  const [failed, setFailed] = useState(false);
  const [scope, setScope] = useState<string>('');

  useEffect(() => {
    if (!(sqft > 0)) return undefined;
    let live = true;
    setFailed(false);
    apiService
      .builderRates({ city, sqft, marla, tier })
      .then((r) => live && setData(r))
      .catch(() => live && setFailed(true));
    return () => {
      live = false;
    };
  }, [city, sqft, marla, tier]);

  const items = data?.published?.items || [];
  const scopes = Array.from(new Map(items.map((i) => [i.scope, i.scope_label])).entries());
  const now = scopes.some(([s]) => s === scope) ? scope : scopes[0]?.[0] || '';
  const shown = items.filter((i) => i.scope === now);
  const listed = data?.listed || [];
  const m = data?.published?.market?.[now];

  return (
    <section className="overflow-hidden rounded-[12px] border border-line bg-surface" aria-labelledby="builder-rates-h">
      <header className="space-y-1 border-b border-line px-4 py-4 sm:px-5">
        <h3 id="builder-rates-h" className="text-lg font-semibold text-ink-900">What builders ask for this house</h3>
        <p className="text-sm text-[var(--text-2)]">
          {Math.round(sqft).toLocaleString('en-PK')} sq ft in {city}, at the rates named companies print on their own websites. {data?.published?.checked_on ? `Pages last checked on ${day(data.published.checked_on)}.` : ''} Not a quotation: ask for a written BOQ.
        </p>
      </header>

      {!data && !failed && <p className="flex items-center gap-2 px-5 py-6 text-sm text-[var(--text-2)]"><Loader2 className="h-4 w-4 animate-spin" /> Reading the rates</p>}
      {failed && <p className="px-5 py-6 text-sm text-[var(--text-2)]">The builders' rates could not be loaded. Reload the page to try again.</p>}

      {data && (
        <>
          {scopes.length > 1 && (
            <div className="flex gap-2 overflow-x-auto px-4 pt-4 sm:px-5" role="group" aria-label="Scope of work">
              {scopes.map(([s, label]) => (
                <button key={s} type="button" aria-pressed={now === s} onClick={() => setScope(s)}
                  className={`min-h-11 shrink-0 cursor-pointer rounded-[8px] border px-3.5 text-sm font-medium transition-colors ${now === s ? 'border-accent bg-accent-soft text-ink-900' : 'border-line text-[var(--text-2)] hover:text-ink-900'}`}>
                  {label}
                </button>
              ))}
            </div>
          )}
          {m && (
            <dl className="mx-4 mt-4 grid grid-cols-3 gap-3 rounded-[10px] border border-line bg-[var(--surface-2)] p-4 sm:mx-5">
              {([['Lowest', m.low, m.total_low], [m.builders > 1 ? `Middle of ${m.builders} builders` : 'Middle', m.middle, m.total_middle], ['Highest', m.high, m.total_high]] as const).map(([k, rate, total]) => (
                <div key={k} className="min-w-0">
                  <dt className="text-sm text-[var(--text-2)]">{k}</dt>
                  <dd className="text-base font-semibold tabular-nums text-ink-900">PKR {money(total)}</dd>
                  <dd className="text-sm tabular-nums text-[var(--text-2)]">{plain(rate)} per sq ft</dd>
                </div>
              ))}
            </dl>
          )}
          {shown.length > 0 ? (
            <ul className="divide-y divide-[var(--border)]">{shown.map((r) => <Row key={r.id} r={r} />)}</ul>
          ) : (
            <p className="px-5 py-5 text-[15px] text-[var(--text-2)]">{data.published?.note}</p>
          )}
          <div className="border-t border-line bg-[var(--surface-2)] px-4 py-4 sm:px-5">
            <h4 className="text-base font-semibold text-ink-900">Verified contractors on ArchiCraft</h4>
            {listed.length === 0 && (
              <p className="mt-1 text-sm text-[var(--text-2)]">
                No contractor has listed a rate per sq ft yet. You can still <Link to="/marketplace" className="underline underline-offset-4 hover:text-accent">ask one for a quotation</Link>.
              </p>
            )}
          </div>
          {listed.length > 0 && <ul className="divide-y divide-[var(--border)]">{listed.map((r) => <Row key={r.id} r={r} here />)}</ul>}
        </>
      )}
    </section>
  );
};
