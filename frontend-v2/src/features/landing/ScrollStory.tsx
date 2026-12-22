import React, { useLayoutEffect, useRef, useState } from 'react';
import { HERO_COST, HERO_HOUSE, HERO_RULES, formatPkr } from './siteFacts';
import { gsap, useMedia } from './smoothScroll';

/**
 * "How it works" as one house, five steps: brief -> bylaw rules -> floor plan -> elevation and 3D -> cost.
 * Desktop with motion allowed: the section pins and the steps change as you scroll (GSAP ScrollTrigger).
 * Mobile or reduced motion: the same steps stacked, no pinning.
 */

interface Step {
  id: string;
  label: string;
  sentence: string;
  Visual: React.FC;
}

const BriefVisual: React.FC = () => (
  <div className="rounded-[12px] border border-line bg-surface p-6 space-y-5 w-full max-w-md">
    <p className="text-xs text-slate-500">Brief for this house</p>
    <dl className="grid grid-cols-2 gap-x-6 gap-y-4">
      {[
        ['Plot', `${HERO_HOUSE.plot}, ${HERO_HOUSE.sizeFt}`],
        ['Society', HERO_HOUSE.place],
        ['Storeys', String(HERO_HOUSE.storeys)],
        ['Bedrooms', String(HERO_HOUSE.bedrooms)],
      ].map(([k, v]) => (
        <div key={k} className="space-y-1">
          <dt className="text-xs text-slate-500">{k}</dt>
          <dd className="text-base text-ink-900 tabular-nums">{v}</dd>
        </div>
      ))}
    </dl>
    <p className="text-xs text-slate-500 border-t border-line pt-4">You check every field before anything is drawn.</p>
  </div>
);

const RulesVisual: React.FC = () => (
  <div className="rounded-[12px] border border-line bg-surface p-6 space-y-4 w-full max-w-md">
    <div className="space-y-1">
      <p className="text-sm text-ink-900">{HERO_RULES.authority}</p>
      <p className="text-xs text-slate-500">
        {HERO_RULES.document}, clause {HERO_RULES.clause}, page {HERO_RULES.page}
      </p>
    </div>
    <table className="w-full text-sm">
      <caption className="sr-only">Setbacks for plots of {HERO_RULES.band}</caption>
      <tbody>
        {HERO_RULES.rows.map((r) => (
          <tr key={r.id} className="border-t border-line">
            <th scope="row" className="py-2.5 text-left font-normal text-slate-500">{r.label}</th>
            <td className="py-2.5 text-right text-ink-900 tabular-nums">{r.value}</td>
          </tr>
        ))}
      </tbody>
    </table>
    <p className="text-xs text-slate-500">Plot band: {HERO_RULES.band}</p>
  </div>
);

const PlanVisual: React.FC = () => (
  <figure className="paper-card rounded-[12px] p-3 w-auto max-w-lg">
    <img
      src={HERO_HOUSE.plan}
      alt={`Ground floor plan of the ${HERO_HOUSE.plot} house, ${HERO_HOUSE.sizeFt}`}
      width={1800}
      height={3071}
      loading="lazy"
      decoding="async"
      className="w-full h-auto max-h-[56vh] lg:max-h-[62vh] object-contain"
    />
    <figcaption className="px-1 pt-2 text-xs">Ground floor, {HERO_HOUSE.sizeFt}</figcaption>
  </figure>
);

const ElevationVisual: React.FC = () => (
  <div className="grid gap-3 w-full max-w-lg">
    <figure className="paper-card rounded-[12px] p-3">
      <img
        src={HERO_HOUSE.elevation}
        alt={`Front elevation of the ${HERO_HOUSE.plot} house`}
        width={1800}
        height={1351}
        loading="lazy"
        decoding="async"
        className="w-full h-auto max-h-[30vh] object-contain"
      />
    </figure>
    <figure className="rounded-[12px] overflow-hidden border border-line bg-surface aspect-[16/9]">
      <img
        src={HERO_HOUSE.view3d}
        alt={`3D view of the ${HERO_HOUSE.plot} house from the front left`}
        width={1600}
        height={1156}
        loading="lazy"
        decoding="async"
        className="w-full h-[108%] object-cover object-top"
      />
    </figure>
  </div>
);

const CostVisual: React.FC = () => {
  const max = Math.max(...HERO_COST.groups.map((g) => g.pkr));
  return (
    <div className="rounded-[12px] border border-line bg-surface p-6 space-y-5 w-full max-w-md">
      <div className="space-y-1">
        <p className="text-xs text-slate-500">Concept estimate, {HERO_HOUSE.plot}</p>
        <p className="font-display text-4xl text-accent tabular-nums">{formatPkr(HERO_COST.grandTotal)}</p>
      </div>
      <ul className="space-y-3">
        {HERO_COST.groups.map((g) => (
          <li key={g.label} className="space-y-1.5">
            <div className="flex justify-between text-sm">
              <span className="text-slate-500">{g.label}</span>
              <span className="text-ink-900 tabular-nums">{formatPkr(g.pkr)}</span>
            </div>
            <div className="h-1 rounded-full bg-paper">
              <div className="h-1 rounded-full bg-[var(--text-2)]" style={{ width: `${(g.pkr / max) * 100}%` }} />
            </div>
          </li>
        ))}
      </ul>
      <p className="text-xs text-slate-500 border-t border-line pt-4">
        Front works are a separate allowance ({formatPkr(HERO_COST.frontWorksAllowance)}). Ask a contractor to quote them.
      </p>
    </div>
  );
};

const STEPS: Step[] = [
  { id: 'brief', label: 'Brief', sentence: 'Describe the plot and the rooms, in English or Roman Urdu.', Visual: BriefVisual },
  { id: 'rules', label: 'Bylaw rules', sentence: 'We look up the setbacks for your authority, with the clause and the page.', Visual: RulesVisual },
  { id: 'plan', label: 'Floor plan', sentence: 'The engine draws every floor inside those limits.', Visual: PlanVisual },
  { id: 'elevation', label: 'Elevation and 3D', sentence: 'The same model gives the front elevation and a 3D house you can walk through.', Visual: ElevationVisual },
  { id: 'cost', label: 'Cost', sentence: 'Quantities taken from the plan become a PKR estimate.', Visual: CostVisual },
];

/** Height of the sticky story stage on desktop: its content, not the whole viewport. */
const STAGE_H = 'min(76vh, 680px)';

export const ScrollStory: React.FC = () => {
  const pinnedMode = useMedia('(min-width: 1024px) and (prefers-reduced-motion: no-preference)');
  const sectionRef = useRef<HTMLElement>(null);
  const pinRef = useRef<HTMLDivElement>(null);
  const [active, setActive] = useState(0);
  const activeRef = useRef(0);

  useLayoutEffect(() => {
    if (!pinnedMode || !sectionRef.current || !pinRef.current) return;
    const stageTop = () => (pinRef.current ? parseFloat(getComputedStyle(pinRef.current).top) || 64 : 64);
    const ctx = gsap.context(() => {
      const panels = gsap.utils.toArray<HTMLElement>('[data-story-panel]');
      gsap.set(panels, { autoAlpha: 0, y: 24 });
      gsap.set(panels[0], { autoAlpha: 1, y: 0 });
      const tl = gsap.timeline({
        defaults: { ease: 'power2.out', duration: 1 },
        // No pin (and so no pin spacer): the stage is CSS sticky inside a section that is exactly as tall as the
        // story needs, and the timeline scrubs across that section.
        scrollTrigger: {
          trigger: sectionRef.current,
          // the stage sticks centred under the header; the story ends when the section's bottom meets the stage's
          // bottom, so the next section follows right under the last card (no empty viewport after it)
          start: () => `top top+=${stageTop()}`,
          end: () => `bottom top+=${stageTop() + (pinRef.current?.offsetHeight ?? 0)}`,
          scrub: 0.4,
          invalidateOnRefresh: true,
          onUpdate: (self) => {
            const idx = Math.min(STEPS.length - 1, Math.round(self.progress * (STEPS.length - 1)));
            if (idx !== activeRef.current) {
              activeRef.current = idx;
              setActive(idx);
            }
          },
        },
      });
      // hold each step, then fade it out before the next one comes in (no muddy overlap mid-scroll)
      for (let i = 1; i < panels.length; i++) {
        tl.to({}, { duration: 0.6 })
          .to(panels[i - 1], { autoAlpha: 0, y: -16, duration: 0.35 })
          .to(panels[i], { autoAlpha: 1, y: 0, duration: 0.35 });
      }
      tl.to({}, { duration: 0.3 });
    }, sectionRef);
    return () => ctx.revert();
  }, [pinnedMode]);

  return (
    <section
      id="how-it-works"
      ref={sectionRef}
      aria-labelledby="story-title"
      className="relative border-t border-line"
      style={pinnedMode ? { height: `calc(${STEPS.length * 60}vh + ${STAGE_H})` } : undefined}
    >
      {pinnedMode ? (
        <div
          ref={pinRef}
          className="sticky max-w-[1200px] mx-auto px-6 grid grid-cols-12 gap-10 items-center"
          style={{ height: STAGE_H, top: `calc(4rem + (100vh - 4rem - ${STAGE_H}) / 2)` }}
        >
          <div className="col-span-5 space-y-8">
            <h2 id="story-title" className="font-display text-5xl text-ink-900 leading-[1.05]">
              One house, five steps
            </h2>
            <ol className="space-y-1">
              {STEPS.map((s, i) => (
                <li
                  key={s.id}
                  aria-current={i === active ? 'step' : undefined}
                  className={`flex gap-4 py-3 border-t border-line transition-colors duration-300 ${
                    i === active ? 'text-ink-900' : 'text-[var(--muted)]'
                  }`}
                >
                  <span className={`font-mono text-xs pt-1 tabular-nums ${i === active ? 'text-accent' : ''}`}>
                    {String(i + 1).padStart(2, '0')}
                  </span>
                  <span className="space-y-1">
                    <span className="block text-sm font-medium">{s.label}</span>
                    <span className={`block text-sm ${i === active ? 'text-slate-500' : 'sr-only'}`}>{s.sentence}</span>
                  </span>
                </li>
              ))}
            </ol>
          </div>
          <div className="col-span-7 relative h-full">
            {STEPS.map((s) => (
              <div key={s.id} data-story-panel className="absolute inset-0 flex items-center justify-center">
                <s.Visual />
              </div>
            ))}
          </div>
        </div>
      ) : (
        <div className="max-w-[1200px] mx-auto px-4 sm:px-6 py-16 space-y-10">
          <h2 id="story-title" className="font-display text-4xl text-ink-900 leading-[1.05]">
            One house, five steps
          </h2>
          <ol className="space-y-12">
            {STEPS.map((s, i) => (
              <li key={s.id} className="space-y-4">
                <div className="flex gap-4">
                  <span className="font-mono text-xs pt-1 text-accent tabular-nums">{String(i + 1).padStart(2, '0')}</span>
                  <div className="space-y-1">
                    <h3 className="text-sm font-medium text-ink-900">{s.label}</h3>
                    <p className="text-sm text-slate-500">{s.sentence}</p>
                  </div>
                </div>
                <div className="flex justify-center">
                  <s.Visual />
                </div>
              </li>
            ))}
          </ol>
        </div>
      )}
    </section>
  );
};
