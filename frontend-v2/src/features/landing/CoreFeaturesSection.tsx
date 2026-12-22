import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Sparkles,
  PenTool,
  Box,
  Layers,
  Building2,
  Wand2,
  Calculator,
  LayoutGrid,
  Ruler,
  FileSpreadsheet,
  Check,
} from 'lucide-react';
import { Card } from '../../design-system';
import { useInView } from './useGalleryManifest';

interface ImageFeatureCardData {
  image: string;
  caption: string;
}

interface CostFeatureCardData {
  example: string;
  currency: string;
  grand_total_pkr: number;
  parts: Array<{ label: string; pkr: number }>;
  front_works_allowance_pkr: number;
  note: string;
}

interface BoqFeatureCardData {
  example: string;
  rows: Array<{ item: string; qty: number; unit: string }>;
}

interface FeaturesJson {
  note: string;
  cards: {
    ai_floor_plan: ImageFeatureCardData;
    cad_2d: ImageFeatureCardData;
    visualisation_3d: ImageFeatureCardData;
    front_elevation: ImageFeatureCardData;
    multi_floor: ImageFeatureCardData;
    ai_modification: ImageFeatureCardData;
    templates: ImageFeatureCardData;
    bylaws: ImageFeatureCardData;
    cost: CostFeatureCardData;
    boq: BoqFeatureCardData;
  };
}

type ImageKey =
  | 'ai_floor_plan'
  | 'cad_2d'
  | 'visualisation_3d'
  | 'front_elevation'
  | 'multi_floor'
  | 'ai_modification'
  | 'templates'
  | 'bylaws';

interface FeatureItem {
  id: string;
  icon: React.ElementType;
  title: string;
  desc: string;
  to: string;
  kind: ImageKey | 'cost' | 'boq';
  fit?: 'cover' | 'contain';
}

const CORE_FEATURES: FeatureItem[] = [
  {
    id: 'ai-floor-plan',
    icon: Sparkles,
    title: 'Floor plans from your brief',
    desc: 'Layouts inside your setbacks, from a prompt, a form or an interview.',
    to: '/app/homeowner/new-design',
    kind: 'ai_floor_plan',
    fit: 'contain',
  },
  {
    id: '2d-cad-planner',
    icon: PenTool,
    title: '2D drawing sheet',
    desc: 'Inspect walls, door swings, room dimensions and setbacks in feet and inches.',
    to: '/app/homeowner/planner-2d',
    kind: 'cad_2d',
    fit: 'contain',
  },
  {
    id: '3d-visualisation',
    icon: Box,
    title: '3D house and walkthrough',
    desc: 'The same design in 3D: orbit around it or walk the rooms.',
    to: '/app/homeowner/viewer-3d',
    kind: 'visualisation_3d',
    fit: 'cover',
  },
  {
    id: 'front-elevation',
    icon: Layers,
    title: 'Front elevation',
    desc: 'Drawn from the plan geometry, in the style you choose.',
    to: '/gallery',
    kind: 'front_elevation',
    fit: 'cover',
  },
  {
    id: 'multi-floor',
    icon: Building2,
    title: 'Every floor, stairs aligned',
    desc: 'Ground, First, Second, Mumty and Basement levels with stair continuity.',
    to: '/how-it-works',
    kind: 'multi_floor',
    fit: 'contain',
  },
  {
    id: 'ai-modification',
    icon: Wand2,
    title: 'Change a room or the style',
    desc: 'Refine rooms or swap styles while preserving full version history.',
    to: '/app/homeowner/assistant',
    kind: 'ai_modification',
    fit: 'contain',
  },
  {
    id: 'cost-estimation',
    icon: Calculator,
    title: 'Construction cost in PKR',
    desc: 'Itemised grey structure and finishing estimates in lakh and crore.',
    to: '/app/homeowner/cost',
    kind: 'cost',
  },
  {
    id: 'templates',
    icon: LayoutGrid,
    title: 'Plot templates',
    desc: 'Start from 3, 5, 7, 10 Marla or 1 Kanal.',
    to: '/templates',
    kind: 'templates',
    fit: 'cover',
  },
  {
    id: 'bylaws',
    icon: Ruler,
    title: 'Plot sizes and bylaws',
    desc: 'Authority-aware Marla sizing and CDA, LDA, DHA and Bahria setbacks.',
    to: '/how-it-works',
    kind: 'bylaws',
    fit: 'contain',
  },
  {
    id: 'boq',
    icon: FileSpreadsheet,
    title: 'BOQ and materials',
    desc: 'Quantities measured from the plan with sourced material rates.',
    to: '/app/homeowner/cost',
    kind: 'boq',
  },
];

function formatLakhCrore(pkr: number): string {
  if (!Number.isFinite(pkr) || pkr <= 0) return '—';
  if (pkr >= 10_000_000) {
    return `${(pkr / 10_000_000).toFixed(2)} Crore`;
  }
  return `${(pkr / 100_000).toFixed(1)} Lakh`;
}

function formatQty(qty: number): string {
  return Number.isInteger(qty)
    ? qty.toLocaleString('en-PK')
    : qty.toLocaleString('en-PK', { maximumFractionDigits: 1 });
}

const ImageFeatureVisual: React.FC<{
  data?: ImageFeatureCardData;
  fit: 'cover' | 'contain';
}> = ({ data, fit }) => {
  if (!data) {
    return <div className="h-44 w-full rounded-[10px] border border-line skeleton-shimmer" />;
  }
  return (
    <div
      className={`relative h-44 w-full rounded-[10px] border border-line overflow-hidden ${
        fit === 'contain' ? 'paper-card p-1.5' : 'bg-[var(--bg)]'
      }`}
    >
      <img
        src={data.image}
        alt={data.caption}
        loading="lazy"
        className={`w-full h-full transition-opacity duration-[600ms] ease-out ${
          fit === 'contain' ? 'object-contain' : 'object-cover object-center'
        }`}
      />
    </div>
  );
};

const CostFeatureVisual: React.FC<{ data?: CostFeatureCardData; inView: boolean }> = ({
  data,
  inView,
}) => {
  const [animatedTotal, setAnimatedTotal] = useState<number | null>(null);

  useEffect(() => {
    if (!data || !inView) return;
    const reducedMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    if (reducedMotion) return;
    let rafId = 0;
    const duration = 700;
    const start = performance.now();
    const target = data.grand_total_pkr;
    const tick = (now: number) => {
      const progress = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - progress, 3);
      setAnimatedTotal(Math.round(target * eased));
      if (progress < 1) {
        rafId = window.requestAnimationFrame(tick);
      }
    };
    rafId = window.requestAnimationFrame(tick);
    return () => window.cancelAnimationFrame(rafId);
  }, [data, inView]);

  if (!data) {
    return <div className="h-44 w-full rounded-[10px] border border-line skeleton-shimmer" />;
  }

  const displayTotal = animatedTotal ?? data.grand_total_pkr;

  const maxBarBase = Math.max(
    data.grand_total_pkr,
    ...data.parts.map((p) => p.pkr),
    data.front_works_allowance_pkr
  );
  const partColors = ['bg-[var(--text-2)]', 'bg-[var(--muted)]', 'bg-[var(--border)]'];

  return (
    <div className="min-h-44 w-full min-w-0 overflow-hidden rounded-[10px] border border-line bg-[var(--bg)] p-3 flex flex-col justify-between gap-2">
      <div className="flex items-center justify-between gap-2 text-[11px]">
        <span className="text-[var(--text-2)] truncate">{data.example}</span>
        <span className="text-[var(--accent)] font-bold tabular-nums shrink-0">
          {formatLakhCrore(displayTotal)}
        </span>
      </div>

      <div className="space-y-1.5">
        {data.parts.map((part, idx) => {
          const pct = Math.max(8, Math.round((part.pkr / maxBarBase) * 100));
          return (
            <div key={part.label}>
              <div className="flex justify-between text-[11px] text-ink-700 mb-0.5 gap-1">
                <span className="truncate">{part.label}</span>
                <span className="font-mono tabular-nums shrink-0">{formatLakhCrore(part.pkr)}</span>
              </div>
              <div className="h-1.5 rounded-full bg-line overflow-hidden">
                <div
                  className={`h-full w-full origin-left ${partColors[idx % partColors.length]} transition-transform duration-700 ease-out`}
                  style={{ transform: `scaleX(${inView ? pct / 100 : 0})` }}
                />
              </div>
            </div>
          );
        })}

        <div>
          <div className="flex justify-between text-[11px] text-ink-700 mb-0.5 gap-1">
            <span className="truncate">
              Front works <span className="text-slate-500">(allowance)</span>
            </span>
            <span className="font-mono tabular-nums shrink-0">
              {formatLakhCrore(data.front_works_allowance_pkr)}
            </span>
          </div>
          <div className="h-2 rounded-full bg-transparent border border-dashed border-[var(--warning)]/70 overflow-hidden p-[1px]">
            <div
              className="h-full w-full origin-left rounded-full bg-[var(--warning)]/40 transition-transform duration-700 ease-out"
              style={{
                transform: `scaleX(${
                  inView ? Math.max(8, Math.round((data.front_works_allowance_pkr / maxBarBase) * 100)) / 100 : 0
                })`,
              }}
            />
          </div>
        </div>
      </div>

    </div>
  );
};

const BoqFeatureVisual: React.FC<{ data?: BoqFeatureCardData; inView: boolean }> = ({
  data,
  inView,
}) => {
  if (!data) {
    return <div className="h-44 w-full rounded-[10px] border border-line skeleton-shimmer" />;
  }

  return (
    <div className="min-h-44 w-full overflow-hidden rounded-[10px] border border-line bg-[var(--bg)] p-2.5 flex flex-col justify-between gap-1.5">
      <div className="flex items-center justify-between text-[11px] text-slate-500">
        <span className="truncate">{data.example}</span>
        <span className="shrink-0">BOQ</span>
      </div>
      <div className="space-y-1">
        {data.rows.map((row, idx) => (
          <div
            key={row.item}
            className={`flex items-center justify-between text-[11px] text-ink-700 bg-surface px-2 py-1 rounded border border-line/60 transition-[opacity,transform] duration-300 ${
              inView ? 'translate-y-0' : 'translate-y-1'
            }`}
            style={{ transitionDelay: `${idx * 90}ms` }}
          >
            <span className="truncate mr-1">{row.item}</span>
            <span className="font-mono text-ink-900 tabular-nums shrink-0 inline-flex items-center gap-1">
              {formatQty(row.qty)} {row.unit}
              <Check
                className={`h-3 w-3 text-success transition-opacity duration-300 ${
                  inView ? 'opacity-100' : 'opacity-0'
                }`}
                style={{ transitionDelay: `${idx * 90 + 120}ms` }}
              />
            </span>
          </div>
        ))}
      </div>
    </div>
  );
};

export const CoreFeaturesSection: React.FC<{ headingAsPageTitle?: boolean }> = ({
  headingAsPageTitle = false,
}) => {
  const { ref, inView } = useInView<HTMLDivElement>(0.08);
  const [featuresData, setFeaturesData] = useState<FeaturesJson | null>(null);

  useEffect(() => {
    let active = true;
    fetch('/features/features.json')
      .then((res) => (res.ok ? res.json() : null))
      .then((json: FeaturesJson | null) => {
        if (active && json) setFeaturesData(json);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  return (
    <>
    <section id="features" className="max-w-[1200px] mx-auto px-4 sm:px-6 pt-14 pb-14 lg:pt-16 lg:pb-14">
      <div className="max-w-2xl space-y-4">
        {headingAsPageTitle ? (
          <h1 className="font-display text-5xl sm:text-6xl text-ink-900 leading-[1.02]">
            From brief to building cost
          </h1>
        ) : (
          <h2 className="font-display text-4xl sm:text-5xl text-ink-900 leading-[1.05]">
            From brief to building cost
          </h2>
        )}
        <p className="text-lg text-slate-500 leading-relaxed">
          Ten parts of one workflow, each shown with real output.
        </p>
        {headingAsPageTitle && (
          <div className="pt-3">
            <Link
              to="/signup?role=homeowner"
              className="inline-flex items-center min-h-12 px-6 rounded-[8px] bg-accent text-on-accent text-sm font-medium hover:bg-[var(--accent-hover)] transition-[background-color,transform] active:scale-[0.96] motion-reduce:active:scale-100"
            >
              Start a design
            </Link>
          </div>
        )}
      </div>
    </section>

    <section aria-label="Features" className="max-w-[1200px] mx-auto px-4 sm:px-6 pt-4 lg:pt-16 pb-20 lg:pb-28">

      <div ref={ref} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {CORE_FEATURES.map((f) => {
          const Icon = f.icon;
          const cards = featuresData?.cards;
          return (
            <Card
              key={f.id}
              padding="md"
              className="group relative h-full flex flex-col justify-between space-y-3 transition-colors duration-200 hover:border-[var(--muted)]"
            >
              <div className="space-y-2.5">
                <h3 className="flex items-start gap-2 text-sm font-medium text-ink-900 leading-snug">
                  <Icon className="h-4 w-4 mt-0.5 shrink-0 text-slate-500" aria-hidden="true" />
                  <Link
                    to={f.to}
                    className="inline-flex items-center min-h-7 py-0.5 after:absolute after:inset-0 after:content-[''] hover:underline underline-offset-4"
                  >
                    {f.title}
                  </Link>
                </h3>
              </div>

              {f.kind === 'cost' ? (
                <CostFeatureVisual data={cards?.cost} inView={inView} />
              ) : f.kind === 'boq' ? (
                <BoqFeatureVisual data={cards?.boq} inView={inView} />
              ) : (
                <ImageFeatureVisual
                  data={cards?.[f.kind]}
                  fit={f.fit || 'cover'}
                />
              )}

            </Card>
          );
        })}
      </div>
    </section>
    </>
  );
};
