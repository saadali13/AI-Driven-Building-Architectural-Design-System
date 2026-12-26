import React, { useEffect, useRef, useState } from 'react';
import type { Scene3D } from '../../components/architectural/House3DViewer';
import { HERO_COST, HERO_HOUSE, HERO_RULES, formatPkr } from './siteFacts';
import { useMedia } from './smoothScroll';

/**
 * "How it works": one drawing board and one house. The board never changes place; the brief is typed on it, the plot
 * and its setbacks are drawn, the rooms go in, the front and the 3D house stand up, and the estimate adds up.
 * Desktop: the board is sticky and the step beside it follows the scroll. Phone or reduced motion: five boards in a row.
 */

const STEPS = [
  { id: 'brief', label: 'Say what you need', sentence: 'Plot, society, family and rooms, in English or Roman Urdu. An interview asks for whatever is missing.' },
  { id: 'rules', label: 'Your society\u2019s rules go in first', sentence: 'Setbacks come from the published byelaws, with the clause and the page. Your own larger setbacks are kept.' },
  { id: 'plan', label: 'Rooms are drawn inside them', sentence: 'Every door, window and piece of furniture is checked before you see the plan.' },
  { id: 'elevation', label: 'The same plan stands up in 3D', sentence: 'Front elevation, 3D house and CAD file are one model, so they always agree.' },
  { id: 'cost', label: 'And the cost adds up', sentence: 'Quantities measured from the drawing become an estimate in rupees.' },
] as const;

const FILL: Record<string, string> = {
  bedroom: '#CFE0EA', bath: '#DCE6E4', lounge: '#EFE1C6', drawing: '#EBD6CC', kitchen: '#D5E5D2', stair: '#D8D8D4', porch: '#D9D6CD', dressing: '#E4E2DC',
};

function useScene(): Scene3D | null {
  const [s, setS] = useState<Scene3D | null>(null);
  useEffect(() => {
    let on = true;
    fetch(HERO_HOUSE.scene).then((r) => (r.ok ? r.json() : null)).then((d) => { if (on && d) setS(d); }).catch(() => undefined);
    return () => { on = false; };
  }, []);
  return s;
}

/** The plan sheet: plot, setback lines with their figures, then the rooms one after another. */
const Sheet: React.FC<{ scene: Scene3D | null; step: number }> = ({ scene, step }) => {
  if (!scene) return null;
  const { w, l } = scene.plot;
  const rooms = scene.rooms.filter((r) => r.level === 0 && (r.enclosed !== false || r.category === 'porch'));
  const x0 = Math.min(...rooms.map((r) => r.x0)), x1 = Math.max(...rooms.map((r) => r.x1));
  const y0 = Math.min(...rooms.map((r) => r.y0)), y1 = Math.max(...rooms.map((r) => r.y1));
  const Y = (y: number) => l - y; // the street is at the bottom of the sheet
  const show = (from: number) => ({ opacity: step >= from ? 1 : 0, transition: 'opacity .5s ease' });
  const nice = (n: string) => n.toLowerCase().replace(/(^|\s)([a-z])/g, (m) => m.toUpperCase()).replace(/\bTv\b/, 'TV');
  return (
    <svg viewBox={`-9 -4 ${w + 18} ${l + 12}`} className="h-full w-full" role="img" aria-label={`Ground floor of the ${HERO_HOUSE.plot} house drawn step by step`}>
      <rect x={-7} y={l + 3.2} width={w + 14} height={4} fill="#C9C6BE" />
      <text x={w / 2} y={l + 5.9} textAnchor="middle" fontSize={1.7} fill="#5B5E58">Street</text>
      <rect x={0} y={0} width={w} height={l} fill="#EAF0E2" stroke="#1D2529" strokeWidth={0.35} pathLength={1} style={{ strokeDasharray: 1, strokeDashoffset: step >= 1 ? 0 : 1, fillOpacity: step >= 1 ? 1 : 0, transition: 'stroke-dashoffset 1s ease, fill-opacity .6s ease .5s' }} />
      <g style={{ opacity: step === 0 ? 1 : 0, transition: 'opacity .4s ease' }}>
        <rect x={0} y={0} width={w} height={l} fill="none" stroke="#1D2529" strokeOpacity={0.45} strokeWidth={0.25} strokeDasharray="1 1" />
        <text x={w / 2} y={l / 2 - 1} textAnchor="middle" fontSize={3.2} fontWeight={700} fill="#1D2529">{HERO_HOUSE.plot}</text>
        <text x={w / 2} y={l / 2 + 2.6} textAnchor="middle" fontSize={2.1} fill="#53595B">{HERO_HOUSE.sizeFt}</text>
      </g>
      <rect x={x0} y={Y(y1)} width={x1 - x0} height={y1 - y0} fill="#fff" stroke="#2F7D6E" strokeWidth={0.28} strokeDasharray="1.2 0.8" style={show(1)} />
      <g style={{ ...show(1), transitionDelay: step === 1 ? '.6s' : '0s' }} fontSize={1.75} fill="#2F6157" fontWeight={600}>
        <path d={`M${x0 + 3} ${Y(0)}V${Y(y0)}M${x1 - 3} ${Y(l)}V${Y(y1)}M0 ${Y(l * 0.55)}H${x0}M${x1} ${Y(l * 0.55)}H${w}`} stroke="#2F7D6E" strokeWidth={0.22} />
        <text x={x0 + 4} y={Y(y0 / 2) + 0.6}>{HERO_RULES.rows[0]?.value}</text>
        <text x={-1} y={Y(l * 0.55) + 0.6} textAnchor="end">{HERO_RULES.rows[2]?.value}</text>
        <text x={w + 1} y={Y(l * 0.55) + 0.6}>{HERO_RULES.rows[2]?.value}</text>
        <text x={x1 - 2} y={-1}>{HERO_RULES.rows[1]?.value}</text>
      </g>
      {rooms.map((r, i) => {
        const rw = r.x1 - r.x0, rh = r.y1 - r.y0;
        return (
          <g key={`${r.name}${i}`} style={{ opacity: step >= 2 ? 1 : 0, transform: step >= 2 ? 'none' : 'translateY(1.4px)', transition: `opacity .45s ease ${step === 2 ? i * 0.09 : 0}s, transform .45s ease ${step === 2 ? i * 0.09 : 0}s` }}>
            <rect x={r.x0} y={Y(r.y1)} width={rw} height={rh} fill={FILL[r.category || ''] || '#EFEDE7'} stroke="#1D2529" strokeWidth={r.category === 'porch' ? 0.2 : 0.55} />
            {rw * rh > 62 && (
              <text x={(r.x0 + r.x1) / 2} y={Y((r.y0 + r.y1) / 2)} textAnchor="middle" fontSize={Math.min(1.65, rw / 7.9)} fill="#1D2529">
                <tspan fontWeight={650}>{nice(r.name)}</tspan>
                <tspan x={(r.x0 + r.x1) / 2} dy={2} fill="#53595B">{`${Math.round(rw)} × ${Math.round(rh)}`}</tspan>
              </text>
            )}
          </g>
        );
      })}
    </svg>
  );
};

const BriefLines = [`${HERO_HOUSE.plot} plot in ${HERO_HOUSE.place}.`, 'We are six with my mother.', 'Two storeys, porch for two cars.'];

/** What stands beside the sheet at each step. */
const Side: React.FC<{ step: number }> = ({ step }) => {
  const max = Math.max(...HERO_COST.groups.map((g) => g.pkr));
  if (step === 0) {
    return (
      <div className="space-y-3">
        {BriefLines.map((t, i) => (
          <p key={t} className="story-in w-fit max-w-[19rem] rounded-2xl rounded-bl-md bg-[#1D2529] px-4 py-2.5 text-[0.95rem] text-white" style={{ animationDelay: `${i * 0.35}s` }}>{t}</p>
        ))}
        <p className="story-in ml-auto w-fit max-w-[19rem] rounded-2xl rounded-br-md bg-[#D9EDB0] px-4 py-2.5 text-[0.95rem] text-[#1D2529]" style={{ animationDelay: '1.1s' }}>
          Should your mother&rsquo;s bedroom be on the ground floor, away from the stairs?
        </p>
      </div>
    );
  }
  if (step === 1 || step === 2) {
    const rows = step === 1 ? HERO_RULES.rows.map((r) => [r.label, r.value]) : [['Plot', HERO_HOUSE.sizeFt], ['Storeys', String(HERO_HOUSE.storeys)], ['Bedrooms', String(HERO_HOUSE.bedrooms)]];
    return (
      <div className="story-in space-y-3 text-[#1D2529]">
        <p className="text-base font-semibold">{step === 1 ? HERO_RULES.authority : 'Inside the line, to the inch'}</p>
        <dl className="divide-y divide-black/10 border-y border-black/10">
          {rows.map(([k, v]) => (
            <div key={k} className="flex justify-between gap-6 py-2.5 text-[0.95rem]"><dt className="text-[#4F575A]">{k}</dt><dd className="font-semibold tabular-nums">{v}</dd></div>
          ))}
        </dl>
        {step === 1 && <p className="text-sm text-[#4F575A]">{HERO_RULES.document}, clause {HERO_RULES.clause}, page {HERO_RULES.page}</p>}
      </div>
    );
  }
  if (step === 3) {
    return (
      <div className="story-in space-y-3">
        <img src={HERO_HOUSE.view3d} alt={`3D view of the ${HERO_HOUSE.plot} house`} loading="lazy" decoding="async" className="aspect-[16/10] w-full rounded-[10px] object-cover" />
        <img src={HERO_HOUSE.elevation} alt={`Front elevation of the ${HERO_HOUSE.plot} house`} loading="lazy" decoding="async" className="w-full rounded-[10px] bg-white object-contain" />
      </div>
    );
  }
  return (
    <div className="story-in space-y-5 text-[#1D2529]">
      <p className="font-sans text-[2.4rem] font-bold leading-none tracking-[-0.02em] tabular-nums">{formatPkr(HERO_COST.grandTotal)}</p>
      <ul className="space-y-3.5">
        {HERO_COST.groups.map((g, i) => (
          <li key={g.label} className="space-y-1.5">
            <div className="flex justify-between text-[0.95rem]"><span className="text-[#4F575A]">{g.label}</span><span className="font-semibold tabular-nums">{formatPkr(g.pkr)}</span></div>
            <div className="h-2 rounded-full bg-black/10"><div className="story-bar h-2 rounded-full bg-[#2F7D6E]" style={{ width: `${(g.pkr / max) * 100}%`, animationDelay: `${0.15 + i * 0.15}s` }} /></div>
          </li>
        ))}
      </ul>
      <p className="text-sm text-[#4F575A]">Estimate of {HERO_COST.generated}. Compare it with builders&rsquo; own rates inside the app.</p>
    </div>
  );
};

const Board: React.FC<{ scene: Scene3D | null; step: number; tall?: boolean }> = ({ scene, step, tall }) => (
  <div className={`grid overflow-hidden rounded-[14px] bg-[#F3F1EA] shadow-[0_30px_80px_rgba(0,0,0,.45)] ${tall ? 'h-full grid-cols-[minmax(0,1.05fr)_minmax(0,1fr)]' : 'sm:grid-cols-2'}`}>
    <div className={`story-grid p-4 ${tall ? 'min-h-0' : 'h-[22rem] sm:h-[26rem]'} ${!tall && (step === 0 || step > 2) ? 'hidden sm:block' : ''}`}><Sheet scene={scene} step={step} /></div>
    <div key={step} className="flex flex-col justify-center p-6 lg:p-8"><Side step={step} /></div>
  </div>
);

export const ScrollStory: React.FC = () => {
  const pinned = useMedia('(min-width: 1024px) and (prefers-reduced-motion: no-preference)');
  const scene = useScene();
  const ref = useRef<HTMLElement>(null);
  const [active, setActive] = useState(0);

  useEffect(() => {
    if (!pinned) return;
    const on = () => {
      const el = ref.current;
      if (!el) return;
      const room = el.offsetHeight - window.innerHeight;
      const p = room > 0 ? Math.min(0.999, Math.max(0, -el.getBoundingClientRect().top / room)) : 0;
      setActive(Math.floor(p * STEPS.length));
    };
    on();
    window.addEventListener('scroll', on, { passive: true });
    window.addEventListener('resize', on);
    return () => { window.removeEventListener('scroll', on); window.removeEventListener('resize', on); };
  }, [pinned]);

  const goTo = (i: number) => {
    const el = ref.current;
    if (el) window.scrollTo({ top: el.offsetTop + ((el.offsetHeight - window.innerHeight) * (i + 0.5)) / STEPS.length, behavior: 'smooth' });
  };

  const title = <h2 id="story-title" className="font-sans text-[clamp(2rem,3.6vw,3.1rem)] font-bold leading-[1.05] tracking-[-0.02em] text-ink-900">From a few words to a house</h2>;
  return (
    <section id="how-it-works" ref={ref} aria-labelledby="story-title" className="relative" style={pinned ? { height: `${STEPS.length * 70 + 100}vh` } : undefined}>
      {pinned ? (
        <div className="sticky top-0 mx-auto flex h-screen max-w-[1320px] flex-col justify-center gap-7 px-6 pt-20 pb-8">
          {title}
          <div className="grid min-h-0 flex-1 grid-cols-[19rem_minmax(0,1fr)] gap-10" style={{ maxHeight: '640px' }}>
            <ol className="flex flex-col justify-between py-1">
              {STEPS.map((s, i) => (
                <li key={s.id} aria-current={i === active ? 'step' : undefined}>
                  <button type="button" onClick={() => goTo(i)} className="group w-full cursor-pointer text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent">
                    <span className="mb-3 block h-[3px] overflow-hidden rounded-full bg-white/10"><span className="block h-full rounded-full bg-accent transition-transform duration-500 ease-out" style={{ transform: `scaleX(${i <= active ? 1 : 0})`, transformOrigin: 'left' }} /></span>
                    <span className={`block text-[1.05rem] font-semibold transition-colors ${i === active ? 'text-ink-900' : 'text-[var(--muted)] group-hover:text-ink-900'}`}>{s.label}</span>
                    <span className={`grid transition-[grid-template-rows,opacity] duration-500 ${i === active ? 'grid-rows-[1fr] opacity-100' : 'grid-rows-[0fr] opacity-0'}`}>
                      <span className="overflow-hidden"><span className="block pt-1.5 text-[0.95rem] leading-relaxed text-slate-500">{s.sentence}</span></span>
                    </span>
                  </button>
                </li>
              ))}
            </ol>
            <Board scene={scene} step={active} tall />
          </div>
        </div>
      ) : (
        <div className="mx-auto max-w-[900px] space-y-10 px-4 py-16 sm:px-6">
          {title}
          <ol className="space-y-12">
            {STEPS.map((s, i) => (
              <li key={s.id} className="space-y-4">
                <div className="space-y-1.5">
                  <h3 className="text-xl font-semibold text-ink-900">{s.label}</h3>
                  <p className="text-base leading-relaxed text-slate-500">{s.sentence}</p>
                </div>
                <Board scene={scene} step={i} />
              </li>
            ))}
          </ol>
        </div>
      )}
    </section>
  );
};
