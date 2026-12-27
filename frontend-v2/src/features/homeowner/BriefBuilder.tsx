import React, { useId, useState } from 'react';
import { Check, Minus, Plus } from 'lucide-react';
import { parsePlotInput } from '../../utils/postel';
import {
  CITY_GROUPS,
  CountKind,
  PLOTS,
  ROOMS,
  STYLES,
  bedsByFloor,
  countLimits,
  getCity,
  getCount,
  getPlot,
  getStyle,
  hasRoom,
  setCity,
  setCount,
  setPlot,
  setStyle,
  toggleRoom,
} from './briefText';

const FOCUS =
  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent)] focus-visible:ring-offset-2 focus-visible:ring-offset-[var(--surface-1)]';

const Section: React.FC<{ title: string; hint?: string; children: React.ReactNode }> = ({ title, hint, children }) => {
  const id = useId();
  return (
    <section aria-labelledby={id} className="rounded-[14px] border border-[var(--border)] bg-[var(--surface-1)] p-4 sm:p-5">
      <div className="mb-3.5 flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
        <h2 id={id} className="text-base font-semibold text-[var(--ink)]">{title}</h2>
        {hint && <p className="text-xs text-[var(--muted)]">{hint}</p>}
      </div>
      {children}
    </section>
  );
};

const Stepper: React.FC<{
  label: string;
  kind: CountKind;
  value: string;
  onChange: (next: string) => void;
  start: number;
  locked?: string;
}> = ({ label, kind, value, onChange, start, locked }) => {
  const n = getCount(value, kind);
  const { min, max } = countLimits(kind);
  const step = (d: 1 | -1) => onChange(setCount(value, kind, n == null ? start : n + d));
  const btn = `h-11 w-11 shrink-0 inline-flex items-center justify-center rounded-[10px] border border-[var(--border)] bg-[var(--surface-1)] text-[var(--ink)] transition-colors hover:border-[var(--accent)] disabled:opacity-40 disabled:hover:border-[var(--border)] cursor-pointer disabled:cursor-not-allowed ${FOCUS}`;
  return (
    <div className="rounded-[12px] bg-[var(--surface-2)] p-3">
      <p className="mb-2 text-xs font-medium text-[var(--muted)]">{label}</p>
      {locked ? (
        <p className="flex min-h-11 items-center text-xs leading-snug text-[var(--ink)]">{locked}</p>
      ) : (
        <div className="flex items-center justify-between gap-2">
          <button type="button" className={btn} aria-label={`Fewer ${label.toLowerCase()}`} disabled={n == null || n <= min} onClick={() => step(-1)}>
            <Minus className="h-4 w-4" />
          </button>
          <output aria-live="polite" aria-label={label} className={`text-xl font-semibold tabular-nums ${n == null ? 'text-[var(--muted)]' : 'text-[var(--ink)]'}`}>
            {n ?? '–'}
          </output>
          <button type="button" className={btn} aria-label={`More ${label.toLowerCase()}`} disabled={n != null && n >= max} onClick={() => step(1)}>
            <Plus className="h-4 w-4" />
          </button>
        </div>
      )}
    </div>
  );
};

interface Props {
  value: string;
  onChange: (next: string) => void;
}

/** Plot, rooms and style pickers. They hold no state of their own: each one reads and rewrites the brief text. */
export const BriefBuilder: React.FC<Props> = ({ value, onChange }) => {
  const plot = getPlot(value);
  const style = getStyle(value);
  const city = getCity(value);
  const [custom, setCustom] = useState('');
  const parsed = custom.trim() ? parsePlotInput(custom) : null;
  const cityId = useId();
  const customId = useId();

  const applyCustom = () => {
    if (!parsed?.ok || !parsed.normalized) return;
    const typed = getPlot(parsed.normalized);
    if (typed) {
      onChange(setPlot(value, typed));
      setCustom('');
    }
  };

  return (
    <div className="space-y-4">
      <Section title="Your plot" hint="Drawn to the same scale">
        <div className="grid grid-cols-4 gap-2 sm:grid-cols-8" role="group" aria-label="Plot size">
          {PLOTS.map((p) => {
            const on = plot?.id === p.id;
            return (
              <button
                key={p.id}
                type="button"
                aria-pressed={on}
                aria-label={`${p.label}, ${p.w} by ${p.l} feet`}
                onClick={() => onChange(setPlot(value, p))}
                className={`flex flex-col items-center justify-end gap-2 rounded-[12px] border px-1 pb-2 pt-2.5 transition-colors cursor-pointer ${FOCUS} ${
                  on ? 'border-[var(--accent)] bg-[var(--accent-soft)]' : 'border-[var(--border)] bg-[var(--surface-2)] hover:border-[var(--muted)]'
                }`}
              >
                <span className="flex h-[62px] items-end" aria-hidden="true">
                  <span
                    className={`block rounded-[2px] border ${on ? 'border-[var(--accent)] bg-[var(--accent)]/25' : 'border-[var(--muted)] bg-[var(--surface-1)]'}`}
                    style={{ width: p.w * 0.5, height: p.l * 0.5 }}
                  />
                </span>
                <span className="text-center leading-tight">
                  <span className="block whitespace-nowrap text-xs font-semibold text-[var(--ink)]">{p.label}</span>
                  <span className="block text-[11px] tabular-nums text-[var(--muted)]">{p.w} x {p.l}</span>
                </span>
              </button>
            );
          })}
        </div>

        <div className="mt-3.5 grid gap-3 sm:grid-cols-2">
          <div>
            <label htmlFor={customId} className="mb-1 block text-xs font-medium text-[var(--muted)]">Another size</label>
            <div className="flex gap-2">
              <input
                id={customId}
                type="text"
                value={custom}
                onChange={(e) => setCustom(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') {
                    e.preventDefault();
                    applyCustom();
                  }
                }}
                placeholder="45x75 or 15 marla"
                className={`h-11 min-w-0 flex-1 rounded-[10px] border border-[var(--border)] bg-[var(--surface-2)] px-3 text-sm text-[var(--ink)] placeholder:text-[var(--muted-2)] ${FOCUS}`}
              />
              <button
                type="button"
                disabled={!parsed?.ok}
                onClick={applyCustom}
                className={`h-11 shrink-0 rounded-[10px] border border-[var(--border)] bg-[var(--surface-2)] px-4 text-sm font-semibold text-[var(--ink)] hover:border-[var(--accent)] disabled:opacity-40 cursor-pointer disabled:cursor-not-allowed ${FOCUS}`}
              >
                Use
              </button>
            </div>
            {parsed && (
              <p className={`mt-1 text-xs ${parsed.ok ? 'text-[var(--muted)]' : 'text-[var(--warning)]'}`} role={parsed.ok ? undefined : 'alert'} data-testid="plot-understood">
                {parsed.ok ? `Understood: ${parsed.summary}` : parsed.error}
              </p>
            )}
            {!parsed && plot?.id === 'custom' && <p className="mt-1 text-xs text-[var(--muted)]">Using {plot.label}</p>}
          </div>
          <div>
            <label htmlFor={cityId} className="mb-1 block text-xs font-medium text-[var(--muted)]">City or society (sets the by-laws)</label>
            <select
              id={cityId}
              value={city && !city.hidden ? city.id : ''}
              onChange={(e) => onChange(setCity(value, e.target.value))}
              className={`h-11 w-full rounded-[10px] border border-[var(--border)] bg-[var(--surface-2)] px-3 text-sm text-[var(--ink)] cursor-pointer ${FOCUS}`}
            >
              <option value="">{city?.hidden ? `${city.label}: which city?` : 'Not sure yet'}</option>
              {CITY_GROUPS.map((g) => (
                <optgroup key={g.area} label={g.area}>
                  {g.items.map((c) => (
                    <option key={c.id} value={c.id}>{c.label}</option>
                  ))}
                </optgroup>
              ))}
            </select>
          </div>
        </div>
      </Section>

      <Section title="Rooms">
        <div className="grid gap-2.5 sm:grid-cols-3">
          <Stepper label="Storeys" kind="storeys" value={value} onChange={onChange} start={2} />
          <Stepper label="Bedrooms" kind="bedrooms" value={value} onChange={onChange} start={3} locked={bedsByFloor(value) ? 'Set floor by floor in your brief' : undefined} />
          <Stepper label="Cars" kind="cars" value={value} onChange={onChange} start={1} />
        </div>
        <div className="mt-3 flex flex-wrap gap-2" role="group" aria-label="Rooms and spaces">
          {ROOMS.map((r) => {
            const on = hasRoom(value, r.id);
            return (
              <button
                key={r.id}
                type="button"
                aria-pressed={on}
                onClick={() => onChange(toggleRoom(value, r.id))}
                className={`inline-flex min-h-10 items-center gap-1.5 rounded-full border px-3.5 text-sm transition-colors cursor-pointer ${FOCUS} ${
                  on ? 'border-[var(--accent)] bg-[var(--accent-soft)] text-[var(--ink)]' : 'border-[var(--border)] text-[var(--text-2)] hover:border-[var(--muted)]'
                }`}
              >
                {on && <Check className="h-3.5 w-3.5 text-[var(--accent)]" aria-hidden="true" />}
                {r.label}
              </button>
            );
          })}
        </div>
      </Section>

      <Section title="Style" hint="Real designs from the engine">
        <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4" role="group" aria-label="House style">
          {STYLES.map((s) => {
            const on = style?.id === s.id;
            return (
              <button
                key={s.id}
                type="button"
                aria-pressed={on}
                onClick={() => onChange(setStyle(value, s.id))}
                className={`group overflow-hidden rounded-[12px] border text-left transition-colors cursor-pointer ${FOCUS} ${
                  on ? 'border-[var(--accent)]' : 'border-[var(--border)] hover:border-[var(--muted)]'
                }`}
              >
                <span className="relative block aspect-[4/3] bg-[var(--surface-2)]">
                  <img src={s.image} alt="" width={400} height={300} loading="lazy" className="h-full w-full object-cover" />
                  {on && (
                    <span className="absolute right-2 top-2 inline-flex h-6 w-6 items-center justify-center rounded-full bg-[var(--accent)] text-[var(--on-accent)]">
                      <Check className="h-3.5 w-3.5" aria-hidden="true" />
                    </span>
                  )}
                </span>
                <span className={`block px-2.5 py-2 text-sm font-medium text-[var(--ink)] ${on ? 'bg-[var(--accent-soft)]' : 'bg-[var(--surface-2)]'}`}>{s.label}</span>
              </button>
            );
          })}
        </div>
      </Section>
    </div>
  );
};
