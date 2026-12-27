import React, { useEffect, useMemo, useRef, useState } from 'react';
import { AlertTriangle, ArrowLeft, ArrowRight, Check, Loader2, Minus, Pencil, Plus, RotateCcw, Sparkles } from 'lucide-react';
import { Button, Card, Input } from '../../design-system';
import { apiService } from '../../services/apiService';
import { PlotImageDetails } from './PlotImageCard';
import { PlotPreview } from './PlotPreview';
import { SetbackInputs } from './SetbackInputs';
import type { BriefReading } from './BriefReviewGate';
import { CITIES, CITY_GROUPS, PLOTS, ROOMS, STYLES, Setbacks, TriedChange, getCity, setbackPhrase, usualHouse } from './briefText';

type Budget = 'economy' | 'standard' | 'luxury';

interface GuidedFormMethodProps {
  initialPreset?: string | null;
  busy?: boolean;
  appliedPlot?: { details: PlotImageDetails; seq: number } | null;
  onCompilePrompt: (prompt: string, budgetTier: Budget) => void;
}

/** Room size norms from data/d8_room_norms/room_norms.jsonl */
export interface RoomNormSpec {
  key: 'master_bedroom' | 'bedroom' | 'kitchen' | 'bathroom' | 'drawing' | 'lounge' | 'car_porch';
  label: string;
  promptKeyword: string;
  minW: number;
  minL: number;
  minArea: number;
  typW: number;
  typL: number;
  note: string;
}

export const D8_ROOM_NORMS: RoomNormSpec[] = [
  {
    key: 'master_bedroom',
    label: 'Master Bedroom',
    promptKeyword: 'master bedroom',
    minW: 10,
    minL: 12,
    minArea: 120,
    typW: 12,
    typL: 12,
    note: 'Min 10×12 ft (120 sq ft) · Typical 12×12 ft',
  },
  {
    key: 'bedroom',
    label: 'Other Bedrooms',
    promptKeyword: 'all other bedrooms',
    minW: 9,
    minL: 10,
    minArea: 90,
    typW: 10,
    typL: 12,
    note: 'Min 9×10 ft (90 sq ft) · Typical 10×12 ft',
  },
  {
    key: 'kitchen',
    label: 'Main Kitchen',
    promptKeyword: 'kitchen',
    minW: 6,
    minL: 10,
    minArea: 60,
    typW: 8,
    typL: 10,
    note: 'Min 6×10 ft (60 sq ft) · Typical 8×10 ft',
  },
  {
    key: 'bathroom',
    label: 'Bathrooms',
    promptKeyword: 'each bathroom',
    minW: 5,
    minL: 6,
    minArea: 30,
    typW: 6,
    typL: 8,
    note: 'Min 5×6 ft (30 sq ft) · Typical 6×8 ft',
  },
  {
    key: 'drawing',
    label: 'Drawing Room',
    promptKeyword: 'drawing room',
    minW: 12,
    minL: 12.5,
    minArea: 150,
    typW: 12,
    typL: 14,
    note: 'Min 150 sq ft · Typical 12×14 ft',
  },
  {
    key: 'lounge',
    label: 'TV Lounge',
    promptKeyword: 'lounge',
    minW: 12,
    minL: 12.5,
    minArea: 150,
    typW: 14,
    typL: 14,
    note: 'Min 150 sq ft · Typical 14×14 ft',
  },
  {
    key: 'car_porch',
    label: 'Car Porch',
    promptKeyword: 'car porch',
    minW: 10,
    minL: 12,
    minArea: 120,
    typW: 10,
    typL: 16,
    note: 'Min 10×12 ft (120 sq ft) · Typical 10×16 ft',
  },
];

const sideError = (typed: string, min: number, max: number): string | undefined => {
  const n = Number(typed);
  if (!typed.trim() || !Number.isFinite(n)) return `Enter a number from ${min} to ${max} ft.`;
  return n < min || n > max ? `Must be from ${min} to ${max} ft.` : undefined;
};

const STEPS = ['Plot', 'City and rules', 'House', 'Rooms', 'Style', 'Check'];
const FORM_DRAFT_KEY = 'archicraft_v2_form_draft';

interface FormState {
  preset: string;
  width: string;
  length: string;
  corner: boolean;
  facing: string;
  cityId: string;
  /** set when the person's own city has no rules here and another authority's rules are followed */
  otherCity: string;
  setbacks: Setbacks;
  storeys: number;
  basement: boolean;
  stair: '' | 'dog-leg stair' | 'round stair' | 'winder stair';
  bedrooms: number;
  /** 0: the design decides */
  groundBeds: number;
  cars: number;
  bikes: number;
  rooms: string[];
  ownSizes: boolean;
  sizes: Record<string, { w: number; l: number }>;
  style: string;
  budget: Budget;
  notes: string;
  /** the person set the rooms: a new plot size no longer changes them */
  touched: boolean;
}

const clampInt = (v: unknown, lo: number, hi: number, or: number) => {
  const n = Math.round(Number(v));
  return Number.isFinite(n) ? Math.max(lo, Math.min(hi, n)) : or;
};

function freshForm(preset?: string | null, plot?: PlotImageDetails): FormState {
  const known = PLOTS.find((p) => p.id === preset);
  const w = Number(plot?.width_ft) > 0 ? Number(plot?.width_ft) : null;
  const l = Number(plot?.length_ft) > 0 ? Number(plot?.length_ft) : null;
  const width = w ?? known?.w ?? 25, length = l ?? known?.l ?? 45;
  const facing = (plot?.facing || '').trim().toLowerCase();
  const read = plot ? getCity(`${plot.society || ''} ${plot.city || ''}`) : null;
  const u = usualHouse(width * length);
  return {
    preset: PLOTS.find((p) => p.w === width && p.l === length)?.id || 'custom',
    width: String(width),
    length: String(length),
    corner: Boolean(plot?.corner),
    facing: ['north', 'south', 'east', 'west'].includes(facing) ? facing[0].toUpperCase() + facing.slice(1) : '',
    cityId: read && !read.hidden ? read.id : '',
    otherCity: '',
    setbacks: { front: '', rear: '', left: '', right: '' },
    storeys: u.storeys,
    basement: false,
    stair: '',
    bedrooms: u.bedrooms,
    groundBeds: 0,
    cars: u.cars,
    bikes: 0,
    rooms: u.rooms,
    ownSizes: false,
    sizes: Object.fromEntries(D8_ROOM_NORMS.map((r) => [r.key, { w: r.typW, l: r.typL }])),
    style: 'boxframe',
    budget: 'standard',
    notes: '',
    touched: false,
  };
}

/** A saved form may be old or damaged: only what still makes sense is taken from it. */
function savedForm(): { form: FormState; step: number } | null {
  try {
    const d = JSON.parse(localStorage.getItem(FORM_DRAFT_KEY) || 'null');
    if (!d?.form || typeof d.form !== 'object') return null;
    const base = freshForm(), f = d.form;
    const str = (v: unknown, or: string) => (typeof v === 'string' ? v.slice(0, 600) : or);
    return {
      step: clampInt(d.step, 0, STEPS.length - 1, 0),
      form: {
        ...base,
        preset: str(f.preset, base.preset),
        width: str(f.width, base.width),
        length: str(f.length, base.length),
        corner: Boolean(f.corner),
        facing: str(f.facing, ''),
        cityId: CITIES.some((c) => c.id === f.cityId && !c.hidden) ? f.cityId : '',
        otherCity: str(f.otherCity, ''),
        setbacks: Object.fromEntries(Object.keys(base.setbacks).map((k) => [k, str(f.setbacks?.[k], '')])) as Setbacks,
        storeys: clampInt(f.storeys, 1, 3, base.storeys),
        basement: Boolean(f.basement),
        stair: STAIRS.some((s) => s.id === f.stair) ? f.stair : '',
        bedrooms: clampInt(f.bedrooms, 1, 8, base.bedrooms),
        groundBeds: clampInt(f.groundBeds, 0, 4, 0),
        cars: clampInt(f.cars, 0, 4, base.cars),
        bikes: clampInt(f.bikes, 0, 4, 0),
        rooms: Array.isArray(f.rooms) ? f.rooms.filter((r: unknown) => ROOMS.some((q) => q.id === r)) : base.rooms,
        ownSizes: Boolean(f.ownSizes),
        sizes: Object.fromEntries(D8_ROOM_NORMS.map((r) => [r.key, { w: Number(f.sizes?.[r.key]?.w) || r.typW, l: Number(f.sizes?.[r.key]?.l) || r.typL }])),
        style: STYLES.some((s) => s.id === f.style) ? f.style : base.style,
        budget: ['economy', 'standard', 'luxury'].includes(f.budget) ? f.budget : 'standard',
        notes: str(f.notes, ''),
        touched: Boolean(f.touched),
      },
    };
  } catch {
    return null;
  }
}

const STAIRS: { id: FormState['stair']; label: string; about: string }[] = [
  { id: '', label: 'Let the design choose', about: 'The one that fits the plan best' },
  { id: 'dog-leg stair', label: 'Straight flights', about: 'Two flights with a landing' },
  { id: 'round stair', label: 'Round', about: 'Needs a wider room' },
  { id: 'winder stair', label: 'Turning steps', about: 'Saves space on a small plot' },
];

/** The form in the words the engine reads: the same brief a person would write. */
export function formBrief(f: FormState): string {
  const w = Number(f.width), l = Number(f.length);
  const known = PLOTS.find((p) => p.w === w && p.l === l);
  const place = CITIES.find((c) => c.id === f.cityId);
  const say = (id: string) => f.rooms.includes(id);
  const beds = `${f.bedrooms} bedroom${f.bedrooms === 1 ? '' : 's'}`;
  const ground = f.storeys > 1 && f.groundBeds > 0 && f.groundBeds <= f.bedrooms ? ` (${f.groundBeds} on the ground floor)` : '';
  const sizes = f.ownSizes ? normRooms(f).map((r) => `${r.promptKeyword} ${f.sizes[r.key].w}x${f.sizes[r.key].l} ft`) : [];
  return [
    known ? `${known.label.toLowerCase()} house ${w}x${l}` : `house on a ${w}x${l} plot`,
    place ? `${place.phrase}${f.otherCity.trim() ? ` rules (site in ${f.otherCity.trim()})` : ''}` : '',
    f.corner ? 'corner plot' : '',
    f.facing ? `${f.facing} facing` : '',
    `${f.storeys} storey`,
    beds + ground,
    say('attached') ? 'attached baths' : '',
    // the engine gives larger plots a drawing room by itself: not wanting one has to be said
    say('drawing') ? 'drawing room' : w * l >= 2000 ? 'no separate drawing room' : '',
    ...ROOMS.filter((r) => !['attached', 'drawing'].includes(r.id) && say(r.id)).map((r) => r.phrase),
    f.cars ? `${f.cars}-car porch` : 'no car porch',
    f.bikes ? `${f.bikes} motorbike${f.bikes === 1 ? '' : 's'} parking` : '',
    f.basement ? 'basement' : '',
    f.storeys > 1 ? f.stair : '',
    STYLES.find((s) => s.id === f.style)?.phrase || '',
    setbackPhrase(f.setbacks),
    ...sizes,
    f.notes.trim().replace(/[.\s]+$/, ''),
  ].filter(Boolean).join(', ');
}

const normRooms = (f: FormState) =>
  D8_ROOM_NORMS.filter((r) => (r.key === 'drawing' || r.key === 'lounge' || r.key === 'kitchen' ? f.rooms.includes(r.key) : r.key === 'car_porch' ? f.cars > 0 : r.key === 'bedroom' ? f.bedrooms > 1 : true));

const FOCUS = 'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent)]';
const tile = (on: boolean) =>
  `rounded-[12px] border text-left transition-colors cursor-pointer ${FOCUS} ${on ? 'border-[var(--accent)] bg-[var(--accent-soft)]' : 'border-[var(--border)] bg-[var(--surface-2)] hover:border-[var(--muted)]'}`;
const pill = (on: boolean) =>
  `inline-flex min-h-11 items-center gap-1.5 rounded-full border px-4 text-sm transition-colors cursor-pointer ${FOCUS} ${on ? 'border-[var(--accent)] bg-[var(--accent-soft)] text-[var(--ink)]' : 'border-[var(--border)] text-[var(--text-2)] hover:border-[var(--muted)]'}`;

const Group: React.FC<{ title: string; hint?: string; children: React.ReactNode }> = ({ title, hint, children }) => (
  <fieldset className="min-w-0">
    <legend className="text-sm font-semibold text-[var(--ink)]">{title}</legend>
    {hint && <p className="mt-0.5 text-xs text-[var(--muted)]">{hint}</p>}
    <div className="mt-2.5">{children}</div>
  </fieldset>
);

const Counter: React.FC<{ label: string; value: number; min: number; max: number; zero?: string; onChange: (n: number) => void }> = ({ label, value, min, max, zero, onChange }) => {
  const btn = `inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-[10px] border border-[var(--border)] bg-[var(--surface-1)] text-[var(--ink)] hover:border-[var(--accent)] disabled:opacity-40 cursor-pointer disabled:cursor-not-allowed ${FOCUS}`;
  return (
    <div className="rounded-[12px] bg-[var(--surface-2)] p-3">
      <p className="mb-2 text-xs font-medium text-[var(--muted)]">{label}</p>
      <div className="flex items-center justify-between gap-2">
        <button type="button" className={btn} aria-label={`Fewer ${label.toLowerCase()}`} disabled={value <= min} onClick={() => onChange(value - 1)}><Minus className="h-4 w-4" /></button>
        <output aria-live="polite" aria-label={label} className={`text-center font-semibold tabular-nums text-[var(--ink)] ${value === 0 && zero ? 'text-sm' : 'text-xl'}`}>{value === 0 && zero ? zero : value}</output>
        <button type="button" className={btn} aria-label={`More ${label.toLowerCase()}`} disabled={value >= max} onClick={() => onChange(value + 1)}><Plus className="h-4 w-4" /></button>
      </div>
    </div>
  );
};

/** What the form shows after the engine has really tried this house on this plot. */
type Fit = { prompt: string; ok: boolean; changes: TriedChange[]; notes: string[]; checked: boolean };

export const GuidedFormMethod: React.FC<GuidedFormMethodProps> = ({ initialPreset, busy = false, appliedPlot, onCompilePrompt }) => {
  const start = useMemo(() => (appliedPlot || initialPreset ? null : savedForm()), []); // eslint-disable-line react-hooks/exhaustive-deps
  const [form, setForm] = useState<FormState>(() => start?.form || freshForm(initialPreset, appliedPlot?.details));
  const [step, setStep] = useState(start?.step || 0);
  const [furthest, setFurthest] = useState(start?.step || 0);
  const [reading, setReading] = useState<BriefReading | null>(null);
  const [fit, setFit] = useState<Fit | null>(null);
  const [otherOpen, setOtherOpen] = useState(Boolean(start?.form.otherCity));
  const topRef = useRef<HTMLHeadingElement>(null);
  const set = (patch: Partial<FormState>) => setForm((f) => ({ ...f, ...patch }));

  const w = Number(form.width), l = Number(form.length);
  // the boxes keep what is typed; a wrong number is explained, never turned into another one
  const widthError = sideError(form.width, 15, 150), lengthError = sideError(form.length, 20, 200);
  const plotOk = !widthError && !lengthError;
  const prompt = plotOk ? formBrief(form) : '';
  const place = CITIES.find((c) => c.id === form.cityId);
  const blocked = (s: number) => (s === 0 ? !plotOk : s === 1 ? !form.cityId : false);
  const firstOpen = [0, 1].find(blocked);

  useEffect(() => {
    try {
      localStorage.setItem(FORM_DRAFT_KEY, JSON.stringify({ form, step }));
    } catch {
      /* private window: the form still works, it is only not remembered */
    }
  }, [form, step]);

  // the setbacks in the drawing are the server's, for this plot and society
  useEffect(() => {
    if (!prompt || !form.cityId) return;
    let alive = true;
    const t = window.setTimeout(() => {
      apiService.readBrief(prompt).then((r) => alive && setReading(r)).catch(() => undefined);
    }, 500);
    return () => {
      alive = false;
      window.clearTimeout(t);
    };
  }, [prompt, form.cityId]);

  // on the last step the engine draws the house once, unseen, so a plan that cannot fit is known here
  useEffect(() => {
    if (step !== 5 || !prompt || !form.cityId) return;
    let alive = true;
    const t = window.setTimeout(() => {
      apiService
        .checkBriefFit(prompt)
        .then((r) => alive && setFit({ prompt, ok: r?.ok !== false, changes: r?.changes || [], notes: r?.notes || [], checked: r?.checked !== false }))
        .catch(() => alive && setFit({ prompt, ok: true, changes: [], notes: [], checked: false }));
    }, 300);
    return () => {
      alive = false;
      window.clearTimeout(t);
    };
  }, [step, prompt, form.cityId]);
  const tried = fit?.prompt === prompt ? fit : null;

  const go = (s: number) => {
    setStep(s);
    setFurthest((m) => Math.max(m, s));
    window.setTimeout(() => {
      const el = topRef.current;
      el?.focus({ preventScroll: true });
      // the step starts at its heading, not in the middle of the last one
      if (el && el.getBoundingClientRect().top < 90) el.scrollIntoView?.({ block: 'start' });
    }, 0);
  };
  const setPlotSize = (width: string, length: string) => {
    const preset = PLOTS.find((p) => String(p.w) === width.trim() && String(p.l) === length.trim())?.id || 'custom';
    const ok = !sideError(width, 15, 150) && !sideError(length, 20, 200);
    const u = usualHouse(Number(width) * Number(length));
    set({ preset, width, length, ...(ok && !form.touched ? { storeys: u.storeys, bedrooms: u.bedrooms, cars: u.cars, rooms: u.rooms, groundBeds: 0 } : {}) });
  };
  const touch = (patch: Partial<FormState>) => set({ ...patch, touched: true });
  const toggle = (id: string) => touch({ rooms: form.rooms.includes(id) ? form.rooms.filter((r) => r !== id) : [...form.rooms, id] });
  const applyFit = (c: TriedChange) => {
    let rooms = form.rooms;
    if (c.drawing === false) rooms = rooms.filter((r) => r !== 'drawing');
    rooms = rooms.filter((r) => !(c.without || []).includes(r));
    const bedrooms = c.bedrooms || form.bedrooms;
    touch({
      storeys: c.storeys || form.storeys,
      bedrooms,
      cars: c.cars ?? form.cars,
      rooms,
      groundBeds: bedrooms !== form.bedrooms || /distribute/i.test(c.label) ? 0 : form.groundBeds,
      ...(c.site ? { setbacks: { front: '', rear: '', left: '', right: '' } } : {}),
    });
  };
  const restart = () => {
    setForm(freshForm());
    setOtherOpen(false);
    setFit(null);
    setReading(null);
    setFurthest(0);
    go(0);
  };

  const roomNames = ROOMS.filter((r) => form.rooms.includes(r.id)).map((r) => r.label);
  const style = STYLES.find((s) => s.id === form.style);
  const summary: { step: number; name: string; say: string }[] = [
    { step: 0, name: 'Plot', say: plotOk ? `${w} x ${l} ft${form.corner ? ', corner' : ''}${form.facing ? `, ${form.facing} facing` : ''}` : 'Not set' },
    { step: 1, name: 'Rules', say: place ? `${place.label}${form.otherCity.trim() ? ` (site in ${form.otherCity.trim()})` : ''}` : 'Not set' },
    { step: 2, name: 'House', say: [`${form.storeys} storey${form.storeys > 1 ? 's' : ''}`, form.basement ? 'basement' : '', form.storeys > 1 && form.stair ? form.stair : ''].filter(Boolean).join(', ') },
    { step: 3, name: 'Rooms', say: [`${form.bedrooms} bedroom${form.bedrooms > 1 ? 's' : ''}${form.storeys > 1 && form.groundBeds ? ` (${form.groundBeds} downstairs)` : ''}`, form.cars ? `${form.cars}-car porch` : 'no car porch', form.bikes ? `${form.bikes} motorbike${form.bikes > 1 ? 's' : ''}` : '', ...roomNames].filter(Boolean).join(', ') },
    { step: 4, name: 'Style', say: `${style?.label || 'Not set'}, ${form.budget} budget` },
  ];

  return (
    <div className="grid items-start gap-5 lg:grid-cols-12">
      <Card padding="lg" className="!rounded-[14px] border-[var(--border)] bg-[var(--surface-1)] lg:col-span-7 xl:col-span-8 min-w-0">
        <ol aria-label="Form steps" className="mb-6 flex gap-1.5">
          {STEPS.map((name, i) => {
            const open = i <= furthest && (firstOpen === undefined || i <= firstOpen);
            return (
              <li key={name} className="min-w-0 flex-1">
                <button type="button" disabled={!open || i === step} aria-current={i === step ? 'step' : undefined} aria-label={`Step ${i + 1}: ${name}`} onClick={() => go(i)}
                  className={`group block w-full rounded-[6px] text-left ${FOCUS} ${open && i !== step ? 'cursor-pointer' : 'cursor-default'}`}>
                  <span className={`block h-1.5 rounded-full ${i <= step ? 'bg-[var(--accent)]' : 'bg-[var(--border)]'}`} />
                  <span className={`mt-1.5 hidden truncate text-xs md:block ${i === step ? 'font-semibold text-[var(--ink)]' : 'text-[var(--muted)]'} ${open && i !== step ? 'group-hover:text-[var(--ink)]' : ''}`}>{name}</span>
                </button>
              </li>
            );
          })}
        </ol>

        <div className="mb-5 flex items-start justify-between gap-3">
          <div>
            <p className="text-xs text-[var(--muted)]">Step {step + 1} of {STEPS.length}</p>
            <h2 ref={topRef} tabIndex={-1} className="scroll-mt-32 font-display text-xl text-[var(--ink)] outline-none">
              {['How big is your plot?', 'Where is it?', 'What kind of house?', 'Which rooms do you need?', 'How should it look?', 'Check it'][step]}
            </h2>
          </div>
          {(furthest > 0 || form.touched) && (
            <button type="button" onClick={restart} className={`inline-flex min-h-9 shrink-0 items-center gap-1 rounded-[6px] px-2 text-xs text-[var(--muted)] hover:text-[var(--ink)] cursor-pointer ${FOCUS}`}>
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" /> Start again
            </button>
          )}
        </div>

        {step === 0 && (
          <div className="space-y-6">
            <div className="grid grid-cols-4 gap-2 sm:grid-cols-8" role="group" aria-label="Plot size">
              {PLOTS.map((p) => (
                <button key={p.id} type="button" aria-pressed={form.preset === p.id} aria-label={`${p.label}, ${p.w} by ${p.l} feet`} onClick={() => setPlotSize(String(p.w), String(p.l))}
                  className={`flex flex-col items-center justify-end gap-2 px-1 pb-2 pt-2.5 ${tile(form.preset === p.id)}`}>
                  <span className="flex h-[62px] items-end" aria-hidden="true">
                    <span className={`block rounded-[2px] border ${form.preset === p.id ? 'border-[var(--accent)] bg-[var(--accent)]/25' : 'border-[var(--muted)] bg-[var(--surface-1)]'}`} style={{ width: p.w * 0.5, height: p.l * 0.5 }} />
                  </span>
                  <span className="text-center leading-tight">
                    <span className="block whitespace-nowrap text-xs font-semibold text-[var(--ink)]">{p.label}</span>
                    <span className="block text-[11px] tabular-nums text-[var(--muted)]">{p.w} x {p.l}</span>
                  </span>
                </button>
              ))}
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <Input label="Plot width, along the road (ft)" type="number" inputMode="decimal" min={15} max={150} value={form.width} error={widthError} onChange={(e) => setPlotSize(e.target.value, form.length)} />
              <Input label="Plot length, front to back (ft)" type="number" inputMode="decimal" min={20} max={200} value={form.length} error={lengthError} onChange={(e) => setPlotSize(form.width, e.target.value)} />
            </div>
            <Group title="Which side faces the road?" hint="Not sure? Leave it. It turns the north arrow and the sun.">
              <div className="flex flex-wrap gap-2">
                {['North', 'East', 'South', 'West'].map((d) => (
                  <button key={d} type="button" aria-pressed={form.facing === d} onClick={() => set({ facing: form.facing === d ? '' : d })} className={pill(form.facing === d)}>{d}</button>
                ))}
              </div>
            </Group>
            <button type="button" aria-pressed={form.corner} onClick={() => set({ corner: !form.corner })} className={pill(form.corner)}>
              {form.corner && <Check className="h-4 w-4 text-[var(--accent)]" aria-hidden="true" />} Corner plot, road on two sides
            </button>
          </div>
        )}

        {step === 1 && (
          <div className="space-y-6">
            <p className="-mt-3 text-sm text-[var(--muted)]">Every society has its own rules for open space, covered area and height. Pick yours.</p>
            <div className="grid gap-x-6 gap-y-5 sm:grid-cols-2">
              {CITY_GROUPS.map((g) => (
                <Group key={g.area} title={g.area}>
                  <div className="flex flex-wrap gap-2">
                    {g.items.map((c) => (
                      <button key={c.id} type="button" aria-pressed={form.cityId === c.id} onClick={() => set({ cityId: c.id })} className={pill(form.cityId === c.id)}>
                        {form.cityId === c.id && <Check className="h-4 w-4 text-[var(--accent)]" aria-hidden="true" />}
                        {c.label}
                      </button>
                    ))}
                  </div>
                </Group>
              ))}
            </div>
            {otherOpen ? (
              <div className="space-y-2 rounded-[12px] bg-[var(--surface-2)] p-3.5">
                <Input label="Your city or society" value={form.otherCity} maxLength={60} placeholder="e.g. Sialkot" onChange={(e) => set({ otherCity: e.target.value })} />
                <p className="text-xs text-[var(--muted)]">
                  We do not have its rules yet. {place ? `${place.label} rules will be used instead` : 'Pick above whose rules to follow'}. Ask your own authority before you build.
                </p>
              </div>
            ) : (
              <button type="button" onClick={() => setOtherOpen(true)} className={`text-sm font-medium text-[var(--accent)] hover:underline cursor-pointer ${FOCUS}`}>My city or society is not here</button>
            )}
            <Group title="Your own setbacks (optional)" hint="Only if you want more open space than the rules ask.">
              <SetbackInputs value={form.setbacks} onChange={(v) => set({ setbacks: v })} />
            </Group>
          </div>
        )}

        {step === 2 && (
          <div className="space-y-6">
            <div className="grid gap-2.5 sm:grid-cols-3" role="group" aria-label="Storeys">
              {[1, 2, 3].map((n) => (
                <button key={n} type="button" aria-pressed={form.storeys === n} onClick={() => touch({ storeys: n })} className={`flex items-end gap-3 p-4 ${tile(form.storeys === n)}`}>
                  <span className="flex w-10 shrink-0 flex-col gap-0.5" aria-hidden="true">
                    {Array.from({ length: n }, (_, i) => <span key={i} className={`h-4 rounded-[2px] border ${form.storeys === n ? 'border-[var(--accent)] bg-[var(--accent)]/25' : 'border-[var(--muted)]'}`} />)}
                  </span>
                  <span>
                    <span className="block text-sm font-semibold text-[var(--ink)]">{['Single storey', 'Two storeys', 'Three storeys'][n - 1]}</span>
                    <span className="block text-xs text-[var(--muted)]">{['Everything on the ground', 'Ground and first floor', 'Ground, first and second'][n - 1]}</span>
                  </span>
                </button>
              ))}
            </div>
            {form.storeys > 1 && (
              <Group title="Stairs">
                <div className="grid gap-2.5 sm:grid-cols-2">
                  {STAIRS.map((s) => (
                    <button key={s.label} type="button" aria-pressed={form.stair === s.id} onClick={() => set({ stair: s.id })} className={`p-3.5 ${tile(form.stair === s.id)}`}>
                      <span className="block text-sm font-semibold text-[var(--ink)]">{s.label}</span>
                      <span className="block text-xs text-[var(--muted)]">{s.about}</span>
                    </button>
                  ))}
                </div>
              </Group>
            )}
            <button type="button" aria-pressed={form.basement} onClick={() => set({ basement: !form.basement })} className={pill(form.basement)}>
              {form.basement && <Check className="h-4 w-4 text-[var(--accent)]" aria-hidden="true" />} Add a basement
            </button>
            {form.basement && <p className="text-xs text-[var(--muted)]">Ask your society first: many allow a basement only on larger plots or with a structural engineer's certificate.</p>}
          </div>
        )}

        {step === 3 && (
          <div className="space-y-6">
            <div className="grid grid-cols-2 gap-2.5 xl:grid-cols-4">
              <Counter label="Bedrooms" value={form.bedrooms} min={1} max={8} onChange={(n) => touch({ bedrooms: n, groundBeds: Math.min(form.groundBeds, n) })} />
              {form.storeys > 1 && <Counter label="On the ground floor" value={form.groundBeds} min={0} max={Math.min(4, form.bedrooms)} zero="Any" onChange={(n) => touch({ groundBeds: n })} />}
              <Counter label="Cars" value={form.cars} min={0} max={4} onChange={(n) => touch({ cars: n })} />
              <Counter label="Motorbikes" value={form.bikes} min={0} max={4} onChange={(n) => touch({ bikes: n })} />
            </div>
            <Group title="Rooms and spaces" hint={form.touched ? undefined : 'Marked for you: what a plot of this size usually has.'}>
              <div className="flex flex-wrap gap-2">
                {ROOMS.map((r) => (
                  <button key={r.id} type="button" aria-pressed={form.rooms.includes(r.id)} onClick={() => toggle(r.id)} className={pill(form.rooms.includes(r.id))}>
                    {form.rooms.includes(r.id) && <Check className="h-4 w-4 text-[var(--accent)]" aria-hidden="true" />}
                    {r.label}
                  </button>
                ))}
              </div>
            </Group>
            <div>
              <button type="button" aria-pressed={form.ownSizes} onClick={() => set({ ownSizes: !form.ownSizes })} className={pill(form.ownSizes)}>
                {form.ownSizes && <Check className="h-4 w-4 text-[var(--accent)]" aria-hidden="true" />} I want to set room sizes
              </button>
              {form.ownSizes && (
                <div className="mt-3 grid gap-2.5 sm:grid-cols-2">
                  {normRooms(form).map((spec) => {
                    const cur = form.sizes[spec.key];
                    const small = cur.w < spec.minW || cur.l < spec.minL || cur.w * cur.l < spec.minArea;
                    const put = (k: 'w' | 'l', v: string) => set({ sizes: { ...form.sizes, [spec.key]: { ...cur, [k]: Number(v) || 0 } } });
                    return (
                      <div key={spec.key} className="rounded-[12px] bg-[var(--surface-2)] p-3">
                        <div className="mb-2 flex items-baseline justify-between gap-2">
                          <span className="text-sm font-semibold text-[var(--ink)]">{spec.label}</span>
                          <span className="text-xs tabular-nums text-[var(--muted)]">{Math.round(cur.w * cur.l)} sq ft</span>
                        </div>
                        <div className="grid grid-cols-2 gap-2">
                          <Input label="Width (ft)" type="number" step="0.5" min={3} max={40} value={cur.w || ''} onChange={(e) => put('w', e.target.value)} />
                          <Input label="Length (ft)" type="number" step="0.5" min={3} max={40} value={cur.l || ''} onChange={(e) => put('l', e.target.value)} />
                        </div>
                        <p className={`mt-1.5 text-xs ${small ? 'text-[var(--warning)]' : 'text-[var(--muted)]'}`}>{small ? `Too small. ${spec.note}` : spec.note}</p>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </div>
        )}

        {step === 4 && (
          <div className="space-y-6">
            <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4" role="group" aria-label="House style">
              {STYLES.map((s) => (
                <button key={s.id} type="button" aria-pressed={form.style === s.id} onClick={() => set({ style: s.id })} className={`overflow-hidden ${tile(form.style === s.id)}`}>
                  <span className="relative block aspect-[4/3]">
                    <img src={s.image} alt="" width={400} height={300} loading="lazy" className="h-full w-full object-cover" />
                    {form.style === s.id && <span className="absolute right-2 top-2 inline-flex h-6 w-6 items-center justify-center rounded-full bg-[var(--accent)] text-[var(--on-accent)]"><Check className="h-3.5 w-3.5" aria-hidden="true" /></span>}
                  </span>
                  <span className="block px-2.5 py-2 text-sm font-medium text-[var(--ink)]">{s.label}</span>
                </button>
              ))}
            </div>
            <Group title="Budget" hint="Changes the cost estimate and the finishes, not the plan.">
              <div className="grid gap-2.5 sm:grid-cols-3">
                {([['economy', 'Economy', 'Simple finishes'], ['standard', 'Standard', 'Good middle quality'], ['luxury', 'Luxury', 'Imported finishes']] as [Budget, string, string][]).map(([id, name, about]) => (
                  <button key={id} type="button" aria-pressed={form.budget === id} onClick={() => set({ budget: id })} className={`p-3.5 ${tile(form.budget === id)}`}>
                    <span className="block text-sm font-semibold text-[var(--ink)]">{name}</span>
                    <span className="block text-xs text-[var(--muted)]">{about}</span>
                  </button>
                ))}
              </div>
            </Group>
          </div>
        )}

        {step === 5 && (
          <div className="space-y-5">
            <dl className="divide-y divide-[var(--border)] rounded-[12px] border border-[var(--border)]">
              {summary.map((r) => (
                <div key={r.name} className="flex items-start gap-3 px-3.5 py-3">
                  <dt className="w-14 shrink-0 pt-0.5 text-xs text-[var(--muted)]">{r.name}</dt>
                  <dd className="min-w-0 flex-1 break-words text-sm text-[var(--ink)]">{r.say}</dd>
                  <button type="button" onClick={() => go(r.step)} aria-label={`Change ${r.name.toLowerCase()}`} className={`inline-flex shrink-0 items-center gap-1 rounded-[6px] px-1.5 py-1 text-xs font-semibold text-[var(--accent)] hover:underline cursor-pointer ${FOCUS}`}>
                    <Pencil className="h-3 w-3" aria-hidden="true" /> Change
                  </button>
                </div>
              ))}
            </dl>
            <div>
              <label htmlFor="form-notes" className="mb-1.5 block text-sm font-semibold text-[var(--ink)]">Anything else? <span className="font-normal text-[var(--muted)]">(optional)</span></label>
              <textarea id="form-notes" rows={2} maxLength={500} value={form.notes} onChange={(e) => set({ notes: e.target.value.replace(/\n/g, ' ') })} placeholder="e.g. open kitchen, slanted walls, swimming pool, lift"
                className={`w-full resize-y rounded-[10px] border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2.5 text-sm text-[var(--ink)] placeholder:text-[var(--muted-2)] ${FOCUS}`} />
            </div>
            <div aria-live="polite" data-testid="form-fit">
              {!tried ? (
                <p className="flex items-center gap-2 text-sm text-[var(--muted)]"><Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> Trying this house on your plot. It can take up to a minute.</p>
              ) : tried.ok ? (
                <div className="space-y-1 text-sm text-[var(--ink)]">
                  {tried.checked && <p className="flex items-start gap-2"><Check className="mt-0.5 h-4 w-4 shrink-0 text-[var(--accent)]" aria-hidden="true" /> We tried it: this house fits your plot and passes the checks.</p>}
                  {tried.notes.map((n) => <p key={n} className="pl-6 text-xs text-[var(--muted)]">{n}</p>)}
                </div>
              ) : (
                <div role="alert" className="space-y-3 rounded-[12px] border border-[var(--edge-warning)] bg-[var(--tint-warning)] p-3.5">
                  <p className="flex items-start gap-2 text-sm text-[var(--ink)]"><AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[var(--warning)]" aria-hidden="true" />
                    {tried.changes.length ? 'All of this does not fit on the plot. Each of these changes was tried and works:' : 'All of this does not fit on the plot. Ask for fewer rooms or one more storey.'}
                  </p>
                  <div className="flex flex-wrap gap-2">
                    {tried.changes.map((c) => <button key={c.label} type="button" onClick={() => applyFit(c)} className={`${pill(false)} bg-[var(--surface-1)]`}>{c.label}</button>)}
                  </div>
                </div>
              )}
            </div>
          </div>
        )}

        <div className="mt-7 flex items-center justify-between gap-3 border-t border-[var(--border)] pt-4">
          <Button variant="secondary" disabled={step === 0} onClick={() => go(step - 1)} leftIcon={<ArrowLeft className="h-4 w-4" />}>Back</Button>
          {step < STEPS.length - 1 ? (
            <Button variant="primary" disabled={blocked(step)} onClick={() => go(step + 1)} rightIcon={<ArrowRight className="h-4 w-4" />}>Next</Button>
          ) : (
            <Button variant="primary" loading={busy} disabled={firstOpen !== undefined || Boolean(tried && !tried.ok)} onClick={() => onCompilePrompt(prompt, form.budget)} leftIcon={<Sparkles className="h-4 w-4" />}>Prepare design brief</Button>
          )}
        </div>
      </Card>

      <Card padding="lg" className="!rounded-[14px] space-y-3.5 border-[var(--border)] bg-[var(--surface-1)] lg:sticky lg:top-4 lg:col-span-5 xl:col-span-4 min-w-0">
        <h2 className="text-sm font-bold text-[var(--ink)]">Your plot</h2>
        <PlotPreview prompt={prompt} reading={form.cityId ? reading : null} waiting={!form.cityId ? 'Pick your city or society and the open spaces are drawn here.' : undefined} />
        {prompt && (
          <div>
            <p className="mb-1 text-xs font-medium text-[var(--muted)]">Your brief in words</p>
            <p className="break-words text-sm leading-relaxed text-[var(--ink)]" data-testid="form-brief">{prompt}</p>
          </div>
        )}
      </Card>
    </div>
  );
};
