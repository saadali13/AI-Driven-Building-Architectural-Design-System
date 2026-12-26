import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import * as Collapsible from '@radix-ui/react-collapsible';
import { Check, ChevronDown, Minus } from 'lucide-react';
import { useGalleryManifest } from './useGalleryManifest';
import AccordionGallery from '../../components/reactbits/AccordionGallery/AccordionGallery';
import SpecularButton from '../../components/reactbits/SpecularButton/SpecularButton';
import {
  GALLERY_COST,
  HERO_COST,
  HERO_BRIEF,
  HERO_HOUSE,
  HERO_RULES,
  HERO_RULES_QUOTE,
  RULES_COVERAGE,
  formatCrore,
  formatPkr,
} from './siteFacts';

const WRAP = 'max-w-[1200px] mx-auto px-4 sm:px-6';

export const SectionHeading: React.FC<{ id: string; title: string; lead?: string; className?: string }> = ({
  id,
  title,
  lead,
  className = '',
}) => (
  <div className={`max-w-2xl space-y-3 ${className}`}>
    <h2 id={id} className="font-display text-4xl sm:text-5xl text-ink-900 leading-[1.05]">
      {title}
    </h2>
    {lead && <p className="text-base text-slate-500 leading-relaxed">{lead}</p>}
  </div>
);

/* ---------------------------------------------------------------- Bento: real product pieces */

export const ProductBento: React.FC = () => (
  <section aria-labelledby="bento-title" className={`${WRAP} pt-14 pb-20 lg:pt-16 lg:pb-28 space-y-10`}>
    <SectionHeading
      id="bento-title"
      title="What you get for one plot"
      lead={`Real output for one house: ${HERO_HOUSE.plot} (${HERO_HOUSE.sizeFt}) in ${HERO_HOUSE.place}, ${HERO_HOUSE.storeys} floors.`}
    />
    <div className="grid gap-4 md:grid-cols-6 md:auto-rows-[minmax(0,auto)]">
      {/* Plan thumbnail */}
      <figure className="paper-card md:col-span-2 md:row-span-3 rounded-[12px] p-3 flex flex-col">
        <img
          src={HERO_HOUSE.plan}
          alt={`Ground floor plan of the ${HERO_HOUSE.plot} house`}
          width={1800}
          height={3071}
          loading="lazy"
          decoding="async"
          className="w-full h-auto md:flex-1 md:min-h-0 max-h-[760px] object-contain"
        />
        <figcaption className="pt-3 px-1 text-sm">
          <span className="block font-medium">Floor plans</span>
          <span className="block text-xs text-[var(--text-2)]">Ground floor with car porch, furnished</span>
        </figcaption>
      </figure>

      {/* Setback rule for this plot, with clause */}
      <article className="md:col-span-4 rounded-[12px] border border-line bg-surface p-6 space-y-4">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h3 className="text-sm font-medium text-ink-900">Setbacks, {HERO_RULES.authority}, {HERO_RULES.band}</h3>
          <p className="text-xs text-slate-500">
            {HERO_RULES.document}, clause {HERO_RULES.clause}, page {HERO_RULES.page}
          </p>
        </div>
        <dl className="grid grid-cols-2 sm:grid-cols-4 gap-4">
          {HERO_RULES.rows.map((r) => (
            <div key={r.id} className="space-y-1">
              <dt className="text-xs text-slate-500">{r.label}</dt>
              <dd className="font-display text-3xl text-ink-900 tabular-nums">{r.value}</dd>
            </div>
          ))}
        </dl>
        <blockquote className="border-l-2 border-line pl-3 text-xs text-slate-500">
          “{HERO_RULES_QUOTE}” <span className="text-[var(--muted)]">(text on the page)</span>
        </blockquote>
      </article>

      {/* Cost card */}
      <article className="md:col-span-2 rounded-[12px] border border-line bg-surface p-6 space-y-3">
        <h3 className="text-sm font-medium text-ink-900">Cost estimate</h3>
        <p className="font-display text-4xl text-accent tabular-nums leading-none">{formatCrore(HERO_COST.grandTotal)}</p>
        <p className="text-xs text-slate-500 tabular-nums">
          {formatPkr(HERO_COST.grandTotal)}, from this plan's quantities ({HERO_COST.generated} rates).
        </p>
      </article>

      {/* Roman Urdu brief */}
      <article className="md:col-span-2 rounded-[12px] border border-line bg-surface p-6 space-y-4">
        <h3 className="text-sm font-medium text-ink-900">The brief</h3>
        <p className="text-sm text-ink-900 leading-relaxed">“{HERO_BRIEF.text}”</p>
        <dl className="grid grid-cols-2 gap-2 text-xs">
          {HERO_BRIEF.fields.map((f) => (
            <div key={f.label} className="flex justify-between gap-2 border-t border-line pt-2">
              <dt className="text-slate-500">{f.label}</dt>
              <dd className="text-ink-900">{f.value}</dd>
            </div>
          ))}
        </dl>
      </article>

      {/* Walkthrough */}
      <figure className="md:col-span-4 rounded-[12px] border border-line bg-surface overflow-hidden grid sm:grid-cols-5">
        <div className="sm:col-span-3 aspect-[16/10] sm:aspect-auto overflow-hidden bg-[var(--bg)]">
          <img
            src={HERO_HOUSE.view3d}
            alt={`3D view of the ${HERO_HOUSE.plot} ${HERO_HOUSE.style} house`}
            width={1600}
            height={1156}
            loading="lazy"
            decoding="async"
            className="w-full h-full object-cover"
          />
        </div>
        <figcaption className="sm:col-span-2 p-6 space-y-2 self-center">
          <span className="block text-sm font-medium text-ink-900">Walk through it in 3D</span>
          <span className="block text-sm text-slate-500">
            Orbit the house or walk its rooms.
          </span>
          <span className="block text-xs text-slate-500">Briefs in English, Roman Urdu or Urdu all work.</span>
        </figcaption>
      </figure>
    </div>
  </section>
);

const HERO_PRIMARY =
  'inline-flex items-center min-h-12 px-6 rounded-[8px] bg-accent text-on-accent text-sm font-medium hover:bg-[var(--accent-hover)] transition-[background-color,transform] active:scale-[0.96] motion-reduce:active:scale-100';
const HERO_SECONDARY =
  'inline-flex items-center min-h-12 px-5 rounded-[8px] border border-line text-sm text-ink-900 hover:border-[var(--muted)] hover:bg-paper transition-colors';

/* ---------------------------------------------------------------- For professionals */

const PRO_ROLES = [
  {
    role: 'Architects',
    licence: 'PCATP registration and CNIC',
    points: [
      'Plans and 3D of shared designs',
      'Verified marketplace listing',
    ],
    to: '/signup?role=architect',
    cta: 'Join as an architect',
  },
  {
    role: 'Contractors',
    licence: 'PEC licence or company papers, and CNIC',
    points: [
      'BOQ from the drawings, at your rates',
      'Verified marketplace listing',
    ],
    to: '/signup?role=contractor',
    cta: 'Join as a contractor',
  },
];

export const ProfessionalsSection: React.FC<{ asPage?: boolean }> = ({ asPage = false }) => (
  <section aria-labelledby="pros-title" className={`${WRAP} py-20 lg:py-28 space-y-10`}>
    <div className="max-w-2xl space-y-3">
      {asPage ? (
        <h1 id="pros-title" className="font-display text-5xl sm:text-6xl text-ink-900 leading-[1.02]">
          For architects and contractors
        </h1>
      ) : (
        <h2 id="pros-title" className="font-display text-4xl sm:text-5xl text-ink-900 leading-[1.05]">
          For architects and contractors
        </h2>
      )}
      <p className="text-base text-slate-500 leading-relaxed">
        Clients bring a brief, plans and a cost. We verify you first.
      </p>
      {asPage && (
        <div className="flex flex-wrap gap-3 pt-3">
          <Link to="/signup?role=architect" className={HERO_PRIMARY}>
            Join as an architect
          </Link>
          <Link to="/signup?role=contractor" className={HERO_SECONDARY}>
            Join as a contractor
          </Link>
        </div>
      )}
    </div>
    <div className="grid gap-4 md:grid-cols-2">
      {PRO_ROLES.map((r) => (
        <article key={r.role} className="rounded-[12px] border border-line bg-surface p-6 sm:p-8 flex flex-col gap-6">
          <div className="space-y-1">
            <h3 className="font-display text-3xl text-ink-900">{r.role}</h3>
            <p className="text-xs text-slate-500">Verification: {r.licence}</p>
          </div>
          <ul className="space-y-3 text-sm text-ink-700">
            {r.points.map((p) => (
              <li key={p} className="flex gap-3">
                <Check className="h-4 w-4 mt-0.5 shrink-0 text-slate-500" strokeWidth={2} aria-hidden="true" />
                <span>{p}</span>
              </li>
            ))}
          </ul>
          {!asPage && (
          <Link
            to={r.to}
            className="mt-auto inline-flex items-center self-start min-h-11 px-4 rounded-[8px] border border-line text-sm text-ink-900 hover:border-[var(--muted)] hover:bg-paper transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            {r.cta}
          </Link>
          )}
        </article>
      ))}
    </div>
    {!asPage && (
    <p className="text-sm text-slate-500">
      Looking for a professional?{' '}
      <Link to="/marketplace" className="inline-flex items-center min-h-6 text-ink-900 underline underline-offset-4 decoration-[var(--muted)] hover:decoration-[var(--text)]">
        Browse the marketplace
      </Link>
      .
    </p>
    )}
  </section>
);

/* ---------------------------------------------------------------- Gallery of real generated houses */

export const HouseGallery: React.FC<{ asPage?: boolean }> = ({ asPage = false }) => {
  const { items } = useGalleryManifest();
  const accordionItems = items.slice(0, 6).map((it) => ({
    image: it.photo3d || it.view3d,
    label: `${it.plot} - ${it.style}`,
    link: `/gallery#${it.id}`,
    alt: `${it.plot} ${it.style}, 3D view`,
  }));
  return (
    <section id="gallery" aria-labelledby="gallery-title" className={`${WRAP} py-20 lg:py-28 space-y-10`}>
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-6">
        <div className="max-w-2xl space-y-3">
          {asPage ? (
            <h1 id="gallery-title" className="font-display text-5xl sm:text-6xl text-ink-900 leading-[1.02]">
              Houses made with ArchiCraft
            </h1>
          ) : (
            <h2 id="gallery-title" className="font-display text-4xl sm:text-5xl text-ink-900 leading-[1.05]">
              Houses made with ArchiCraft
            </h2>
          )}
          <p className="text-base text-slate-500 leading-relaxed">
            5 Marla to 2 Kanal designs straight from the engine: floor plans, front elevation, 3D views and AI visualisations.
          </p>
        </div>
        {!asPage && (
          <Link
            to="/gallery"
            className="text-sm font-medium text-accent hover:underline shrink-0"
          >
            View full gallery
          </Link>
        )}
      </div>
      {!asPage ? (
        <AccordionGallery
          items={accordionItems}
          defaultIndex={Math.min(2, Math.max(0, accordionItems.length - 1))}
          accentColor="#C2E76B"
          grayscale
          trigger="hover"
          height={460}
          linkComponent={Link}
        />
      ) : (
        <ul className="grid gap-4 sm:grid-cols-2">
          {items.map((it, idx) => {
            const cost = it.cost_pkr;
            return (
              <li key={it.id} id={it.id} className="rounded-[12px] border border-line bg-surface overflow-hidden">
                <div className="relative aspect-[16/10] overflow-hidden bg-[var(--bg)]">
                  <img
                    src={it.photo3d || it.view3d}
                    alt={`${it.plot} ${it.style}, 3D view`}
                    width={1600}
                    height={1156}
                    loading={idx < 2 ? 'eager' : 'lazy'}
                    decoding="async"
                    onError={(e) => {
                      if (it.photo3d && e.currentTarget.src !== it.view3d) e.currentTarget.src = it.view3d;
                    }}
                    className="w-full h-full object-cover"
                  />
                  {it.photo3d && (
                    <span className="absolute top-3 left-3 rounded-full bg-[#0C1115]/80 border border-white/20 px-2.5 py-0.5 text-[10px] font-medium text-white">
                      AI visualisation
                    </span>
                  )}
                </div>
                <div className="p-5 grid grid-cols-[1fr_auto] gap-x-4 gap-y-1">
                  <h3 className="text-base text-ink-900">
                    {it.plot} <span className="text-slate-500">{it.size}</span>
                  </h3>
                  <p className="text-sm text-ink-900 tabular-nums text-right">{cost ? formatCrore(Number(cost)) : ''}</p>
                  <p className="text-xs text-slate-500">
                    {it.style}
                    {it.summary ? `, ${it.summary.replace(/ · /g, ', ')}` : ''}
                  </p>
                  <p className="text-xs text-slate-500 text-right">{cost ? 'estimate' : ''}</p>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
};

/* ---------------------------------------------------------------- Trust */

export const TrustSection: React.FC = () => (
  <section aria-labelledby="trust-title" className="border-y border-line bg-surface">
    <div className={`${WRAP} py-20 lg:py-28 grid gap-12 lg:grid-cols-2`}>
      <div className="space-y-3">
        <h2 id="trust-title" className="font-display text-4xl text-ink-900 leading-[1.05]">
          Rules you can check
        </h2>
        <p className="text-sm text-slate-500 leading-relaxed">
          Every setback cites its document, clause and page.
        </p>
      </div>
      <div className="space-y-4">
        <h3 className="text-sm font-medium text-ink-900">Authorities covered</h3>
        <ul className="flex flex-wrap gap-2">
          {RULES_COVERAGE.authorities.map((a) => (
            <li key={a} className="px-3 py-1.5 rounded-full border border-line text-xs text-ink-700">
              {a}
            </li>
          ))}
        </ul>
        <p className="text-sm text-slate-500 leading-relaxed">
          <span className="text-ink-900 tabular-nums">{RULES_COVERAGE.verbatimRows}</span> of{' '}
          <span className="text-ink-900 tabular-nums">{RULES_COVERAGE.rows}</span> rule rows quote the regulation word for word.
        </p>
      </div>
    </div>
  </section>
);

/* ---------------------------------------------------------------- Pricing (website_copy.md Section 1) */

interface PricingPlanSpec {
  id: string;
  name: string;
  monthlyPrice: string;
  yearlyPrice?: string;
  monthlyNote: string;
  yearlyNote?: string;
  yearlyBadge?: string;
  audience: string;
  points: string[];
  cta: string;
  to: string;
  popular?: boolean;
  landingSummary?: boolean;
}

const PLANS: PricingPlanSpec[] = [
  {
    id: 'free',
    name: 'Free',
    monthlyPrice: 'Rs 0',
    monthlyNote: 'per month',
    audience: 'Trying it out',
    points: [
      '2 designs a month',
      '5 Marla to 1 Kanal plots',
      'Floor plans & front elevation',
      '3D viewer',
      'Watermarked PDF',
    ],
    cta: 'Start free',
    to: '/signup',
    landingSummary: true,
  },
  {
    id: 'plot-pass',
    name: 'Plot Pass',
    monthlyPrice: 'Rs 2,999',
    monthlyNote: 'one-time per plot',
    audience: 'One family, one house',
    points: [
      '60 days of unlimited variations & refinements for one plot',
      'Clean PDF drawing set',
      'Cost and BOQ PDF',
      'DXF and GLB export',
    ],
    cta: 'Choose Plot Pass',
    to: '/signup?plan=plot-pass',
    popular: true,
    landingSummary: true,
  },
  {
    id: 'homeowner-pro',
    name: 'Homeowner Pro',
    monthlyPrice: 'Rs 1,499',
    yearlyPrice: 'Rs 14,999',
    monthlyNote: 'per month',
    yearlyNote: 'per year',
    yearlyBadge: '2 months free',
    audience: 'People comparing several plots',
    points: [
      'Unlimited plots',
      'All clean exports (PDF, DXF, GLB)',
      'Full design history',
      'Priority generation',
    ],
    cta: 'Choose Pro',
    to: '/signup?plan=homeowner-pro',
  },
  {
    id: 'professional',
    name: 'Professional',
    monthlyPrice: 'Rs 2,499',
    yearlyPrice: 'Rs 24,999',
    monthlyNote: 'per month',
    yearlyNote: 'per year',
    yearlyBadge: '2 months free',
    audience: 'Architects and contractors',
    points: [
      'Verified badge',
      'Job inbox and bids',
      'Proposals and quotations with your logo',
      'Client sharing',
      '5 active client projects',
    ],
    cta: 'Choose Professional',
    to: '/signup?plan=professional',
    landingSummary: true,
  },
  {
    id: 'studio',
    name: 'Studio',
    monthlyPrice: 'Rs 7,999',
    monthlyNote: 'per month',
    audience: 'Firms',
    points: [
      '5 team seats',
      'Unlimited client projects',
      'Your own title block',
      'Everything in Professional',
    ],
    cta: 'Choose Studio',
    to: '/signup?plan=studio',
  },
];

const COMPARISON_ROWS: Array<{ feature: string; values: [string | boolean, string | boolean, string | boolean, string | boolean, string | boolean] }> = [
  { feature: 'Designs / plots', values: ['2 / month', '1 plot (60 days)', 'Unlimited', '5 active clients', 'Unlimited clients'] },
  { feature: '5 Marla to 1 Kanal', values: [true, true, true, true, true] },
  { feature: '2D plans, elevation & 3D', values: [true, true, true, true, true] },
  { feature: 'Clean PDF, DXF & GLB export', values: [false, true, true, true, true] },
  { feature: 'Full design history', values: [false, true, true, true, true] },
  { feature: 'Priority generation', values: [false, false, true, true, true] },
  { feature: 'Verified badge & job inbox', values: [false, false, false, true, true] },
  { feature: 'Own logo / title block', values: [false, false, false, 'Logo', 'Title block + 5 seats'] },
];

const PRICING_FAQS: Array<{ q: string; a: React.ReactNode }> = [
  {
    q: 'Is it a real architect drawing?',
    a: (
      <>
        Not straight away. You get a complete design set: floor plans, elevation, 3D model, CAD file and bill of quantities. Before building, a licensed architect (PCATP) and a structural engineer must check it, add the structural design and stamp it for your authority. See{' '}
        <Link to="/terms#important-concept-designs-only" className="text-[var(--accent)] underline underline-offset-2">
          Terms section 4
        </Link>.
      </>
    ),
  },
  {
    q: 'Which payment methods are accepted?',
    a: 'Prices are in PKR. Pay by card, JazzCash or Easypaisa.',
  },
  {
    q: 'Can I cancel any time?',
    a: 'Yes. Cancel any time in Settings; you keep access until the end of the period you paid for. A Plot Pass is a one-time pass, not a subscription.',
  },
  {
    q: 'Do I own my design?',
    a: 'You own the briefs, sketches and files you upload, and subject to your plan you may use the generated designs for your own project (including sharing them with your architect, engineer or contractor).',
  },
  {
    q: 'Which plot sizes are supported?',
    a: 'Standard Pakistani residential plots from 5 Marla (25×45 ft) to 1 Kanal (50×90 ft), including 7 Marla and 10 Marla (35×65 ft), checked against CDA, LDA, DHA, RDA and Bahria Town rules.',
  },
  {
    q: 'How do refunds work?',
    a: (
      <>
        Plot Pass includes a full refund within 7 days if you have not downloaded a clean PDF, DXF or GLB export. Read the full{' '}
        <Link to="/refund" className="text-[var(--accent)] underline underline-offset-2">
          Refund Policy
        </Link>.
      </>
    ),
  },
];

export const PricingSection: React.FC<{ asPage?: boolean }> = ({ asPage = false }) => {
  const [billing, setBilling] = useState<'monthly' | 'yearly'>('monthly');
  const [openFaq, setOpenFaq] = useState<number | null>(0);
  const shownPlans = asPage ? PLANS : PLANS.filter((p) => p.landingSummary);

  return (
    <section id="pricing" aria-labelledby="pricing-title" className={`${WRAP} py-20 lg:py-28 space-y-10`}>
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-6">
        <div className="max-w-2xl space-y-3">
          {asPage ? (
            <h1 id="pricing-title" className="font-display text-5xl sm:text-6xl text-ink-900 leading-[1.02]">
              Start free. Pay when you build.
            </h1>
          ) : (
            <h2 id="pricing-title" className="font-display text-4xl sm:text-5xl text-ink-900 leading-[1.05]">
              Start free. Pay when you build.
            </h2>
          )}
          <p className="text-base text-slate-500 leading-relaxed">
            Clear PKR pricing for families, architects, and contractors.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {asPage && (
            <div
              role="group"
              aria-label="Billing interval"
              className="inline-flex rounded-[8px] border border-line bg-surface p-1 text-xs"
            >
              <button
                type="button"
                aria-pressed={billing === 'monthly'}
                onClick={() => setBilling('monthly')}
                className={`min-h-[40px] px-3.5 rounded-[6px] font-semibold cursor-pointer transition-colors ${
                  billing === 'monthly'
                    ? 'bg-accent text-on-accent'
                    : 'text-slate-400 hover:text-ink-900'
                }`}
              >
                Monthly
              </button>
              <button
                type="button"
                aria-pressed={billing === 'yearly'}
                onClick={() => setBilling('yearly')}
                className={`min-h-[40px] px-3.5 rounded-[6px] font-semibold cursor-pointer transition-colors inline-flex items-center gap-1.5 ${
                  billing === 'yearly'
                    ? 'bg-accent text-on-accent'
                    : 'text-slate-400 hover:text-ink-900'
                }`}
              >
                <span>Yearly</span>
                <span className={`text-[10px] px-1.5 py-0.5 rounded-full ${billing === 'yearly' ? 'bg-[#0C1115]/15 text-[#0C1115]' : 'bg-[var(--accent-soft)] text-[var(--accent)]'}`}>
                  2 months free
                </span>
              </button>
            </div>
          )}
          {!asPage && (
            <Link
              to="/pricing"
              className="inline-flex items-center min-h-11 px-4 rounded-[8px] border border-line text-sm text-ink-900 hover:border-[var(--muted)] hover:bg-[var(--surface-2)] transition-colors"
            >
              See all plans
            </Link>
          )}
        </div>
      </div>

      <ul className={`grid gap-4 ${asPage ? 'md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5' : 'md:grid-cols-3'}`}>
        {shownPlans.map((p) => {
          const isYearly = billing === 'yearly' && Boolean(p.yearlyPrice);
          const price = isYearly ? p.yearlyPrice! : p.monthlyPrice;
          const note = isYearly ? p.yearlyNote : p.monthlyNote;
          return (
            <li
              key={p.id}
              className={`rounded-[12px] border bg-surface p-6 flex flex-col gap-5 relative ${
                p.popular ? 'border-[var(--accent)] ring-1 ring-[var(--accent)]/40' : 'border-line'
              }`}
            >
              <div className="space-y-1.5">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="text-sm font-semibold text-ink-900">{p.name}</h3>
                  {p.popular && (
                    <span className="px-2 py-0.5 rounded-full bg-accent text-on-accent text-[10px] font-bold">
                      Most popular
                    </span>
                  )}
                </div>
                <p className="text-xs text-slate-500 min-h-[2rem]">{p.audience}</p>
              </div>

              <div className="space-y-1">
                <p className="flex items-baseline gap-2 flex-wrap">
                  <span className="font-display text-3xl text-ink-900 tabular-nums">{price}</span>
                  <span className="text-xs text-slate-500">{note}</span>
                </p>
                {isYearly && p.yearlyBadge && (
                  <p className="text-[11px] font-semibold text-[var(--accent)]">{p.yearlyBadge}</p>
                )}
              </div>

              <ul className="space-y-2 text-xs text-ink-700">
                {p.points.map((pt) => (
                  <li key={pt} className="flex gap-2.5">
                    <Check className="h-3.5 w-3.5 mt-0.5 shrink-0 text-[var(--accent)]" strokeWidth={2.2} aria-hidden="true" />
                    <span>{pt}</span>
                  </li>
                ))}
              </ul>

              <Link
                to={p.to}
                className={`mt-auto inline-flex items-center justify-center whitespace-nowrap min-h-11 px-4 rounded-[8px] text-xs font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-[var(--bg)] ${
                  p.popular
                    ? 'bg-accent text-on-accent hover:bg-[var(--accent-hover)]'
                    : 'border border-line text-ink-900 hover:border-[var(--muted)] hover:bg-[var(--surface-2)]'
                }`}
              >
                {p.cta}
              </Link>
            </li>
          );
        })}
      </ul>

      {asPage && (
        <>
          {/* Comparison Table */}
          <div className="space-y-3 pt-4">
            <h2 className="font-display text-2xl text-ink-900">Compare plans</h2>
            <div className="overflow-x-auto rounded-[12px] border border-line bg-surface">
              <table className="w-full text-left text-xs min-w-[680px]">
                <thead className="border-b border-line bg-[var(--surface-2)] text-slate-400">
                  <tr>
                    <th className="px-4 py-3 font-semibold">Feature</th>
                    {PLANS.map((p) => (
                      <th key={p.id} className="px-4 py-3 font-semibold text-ink-900">
                        {p.name}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {COMPARISON_ROWS.map((row) => (
                    <tr key={row.feature} className="hover:bg-[var(--surface-2)]/50">
                      <th scope="row" className="px-4 py-3 font-medium text-ink-900">
                        {row.feature}
                      </th>
                      {row.values.map((val, idx) => (
                        <td key={idx} className="px-4 py-3 text-slate-400">
                          {val === true ? (
                            <Check className="h-4 w-4 text-[var(--accent)]" aria-label="Included" />
                          ) : val === false ? (
                            <Minus className="h-4 w-4 text-slate-600" aria-label="Not included" />
                          ) : (
                            <span className="text-ink-900">{val}</span>
                          )}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <p className="text-xs text-slate-500 leading-relaxed max-w-3xl">
            Prices in PKR. Pay by card, JazzCash or Easypaisa. Yearly plans include two months free. Cancel any time; you keep access until the end of the period you paid for. A Plot Pass is not a subscription.
          </p>

          {/* 6-question FAQ accordion */}
          <div className="space-y-4 pt-4 max-w-3xl">
            <h2 className="font-display text-2xl text-ink-900">Frequently asked questions</h2>
            <div className="space-y-2">
              {PRICING_FAQS.map((item, idx) => {
                const isOpen = openFaq === idx;
                return (
                  <Collapsible.Root
                    key={item.q}
                    open={isOpen}
                    onOpenChange={(open) => setOpenFaq(open ? idx : null)}
                    className="rounded-[10px] border border-line bg-surface overflow-hidden"
                  >
                    <Collapsible.Trigger className="w-full min-h-[44px] px-4 py-3 flex items-center justify-between gap-3 text-left text-sm font-medium text-ink-900 hover:bg-[var(--surface-2)] cursor-pointer">
                      <span>{item.q}</span>
                      <ChevronDown className={`h-4 w-4 shrink-0 text-slate-400 transition-transform ${isOpen ? 'rotate-180' : ''}`} />
                    </Collapsible.Trigger>
                    <Collapsible.Content className="px-4 pb-4 pt-2 border-t border-line text-sm text-slate-400 leading-relaxed">
                      {item.a}
                    </Collapsible.Content>
                  </Collapsible.Root>
                );
              })}
            </div>
          </div>
        </>
      )}
    </section>
  );
};

/* ---------------------------------------------------------------- Closing call to action */

export const FinalCta: React.FC<{ startPath: string }> = ({ startPath }) => {
  const navigate = useNavigate();
  return (
    <section aria-labelledby="cta-title" className={`${WRAP} py-24 lg:py-32`}>
      <div className="grid gap-8 lg:grid-cols-12 items-end border-t border-line pt-12">
        <h2 id="cta-title" className="lg:col-span-8 font-display text-5xl sm:text-6xl text-ink-900 leading-[1.02]">
          Bring your plot size. Leave with plans, a 3D house and a cost.
        </h2>
        <div className="lg:col-span-4 flex flex-wrap gap-3 lg:justify-end">
          <SpecularButton
            size="lg"
            lineColor="#ffffff"
            baseColor="#9DC942"
            tint="#C2E76B"
            tintOpacity={0.9}
            textColor="var(--on-accent)"
            onClick={() => navigate(startPath)}
          >
            Start designing
          </SpecularButton>
        </div>
      </div>
    </section>
  );
};
