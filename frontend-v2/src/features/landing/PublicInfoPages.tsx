import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { FileText, ShieldCheck, Layers, Calculator, GraduationCap } from 'lucide-react';
import { REFERENCE_PLOT_PRESETS, formatDimensionsFtIn } from '../../domain/units';
import { type GalleryItem, useGalleryManifest } from './useGalleryManifest';
import { Modal } from '../../design-system';
import { ScrollStory } from './ScrollStory';
import { PricingSection, ProfessionalsSection } from './LandingSections';
import { GALLERY_COST, formatCrore } from './siteFacts';

// Website 1 (Night Studio) public pages. The previous versions are kept in _backup_web1/phase1/.

const WRAP = 'max-w-[1200px] mx-auto px-4 sm:px-6';
const PRIMARY_LINK =
  'inline-flex items-center gap-2 min-h-12 px-6 rounded-[8px] bg-accent text-on-accent text-sm font-medium hover:bg-[var(--accent-hover)] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-[var(--bg)]';
const SECONDARY_LINK =
  'inline-flex items-center gap-2 min-h-11 px-4 rounded-[8px] border border-line text-sm text-ink-900 hover:border-[var(--muted)] hover:bg-paper transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent';

const PageHero: React.FC<{ title: string; intro: string; kicker?: string }> = ({ title, intro, kicker }) => (
  <section className={`${WRAP} pt-14 pb-12 lg:pt-20 lg:pb-16 space-y-5`}>
    {kicker && <p className="text-sm text-slate-500">{kicker}</p>}
    <h1 className="font-display text-5xl sm:text-6xl text-ink-900 leading-[1.02] max-w-3xl">{title}</h1>
    <p className="text-lg text-slate-500 max-w-2xl leading-relaxed">{intro}</p>
  </section>
);

/* ---------------------------------------------------------------- How it works */

export const HowItWorksPage: React.FC = () => (
  <div>
    <PageHero
      title="From a plot size to plans, 3D and a cost"
      intro="The setbacks come from the regulation, not a guess."
    />
    <ScrollStory />
    <section aria-labelledby="limits-title" className="border-y border-line bg-surface">
      <div className={`${WRAP} py-16 grid md:grid-cols-2 gap-10`}>
        <div className="space-y-3">
          <h2 id="limits-title" className="text-base text-ink-900">What it checks</h2>
          <ul className="space-y-2 text-sm text-slate-500">
            <li>Setbacks for CDA, LDA, RDA, DHA and Bahria Town.</li>
            <li>Room sizes, ventilation and stairs.</li>
                      </ul>
        </div>
        <div className="space-y-3">
          <h2 className="text-base text-ink-900">What it does not do</h2>
          <ul className="space-y-2 text-sm text-slate-500">
            <li>Costs are estimates, not a quotation.</li>
            <li>A licensed architect signs before you build.</li>
          </ul>
        </div>
      </div>
    </section>
    <section className={`${WRAP} py-20 flex flex-col sm:flex-row sm:items-center justify-between gap-6`}>
      <h2 className="font-display text-4xl text-ink-900">Try it with your plot</h2>
      <Link to="/signup?role=homeowner" className={PRIMARY_LINK}>
        Start a design
      </Link>
    </section>
  </div>
);

/* ---------------------------------------------------------------- Gallery */

const FilterChip: React.FC<{ active: boolean; onClick: () => void; children: React.ReactNode }> = ({ active, onClick, children }) => (
  <button
    type="button"
    aria-pressed={active}
    onClick={onClick}
    className={`min-h-10 px-3.5 rounded-full text-sm border cursor-pointer transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent ${
      active ? 'bg-accent text-on-accent border-accent' : 'border-line text-slate-500 hover:text-ink-900'
    }`}
  >
    {children}
  </button>
);

/** One house, every drawing: large picture, thumbnails, arrow keys. Opens over the list, right where the person is. */
const GalleryDialog: React.FC<{ item: GalleryItem | null; onClose: () => void }> = ({ item, onClose }) => {
  const [at, setAt] = useState(0);
  const views = useMemo(() => {
    if (!item) return [];
    return [
      { label: '3D, front right', src: item.view3d, paper: false },
      ...(item.view3d_alt ? [{ label: '3D, front left', src: item.view3d_alt, paper: false }] : []),
      { label: 'Front elevation', src: item.elevation, paper: true },
      { label: 'Ground floor', src: item.plan, paper: true },
      ...(item.plan_first ? [{ label: 'First floor', src: item.plan_first, paper: true }] : []),
    ];
  }, [item]);
  useEffect(() => {
    if (!item) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'ArrowRight') setAt((n) => (n + 1) % views.length);
      if (e.key === 'ArrowLeft') setAt((n) => (n - 1 + views.length) % views.length);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [item, views.length]);
  const view = views[Math.min(at, views.length - 1)];
  return (
    <Modal
      open={!!item}
      onClose={() => {
        setAt(0);
        onClose();
      }}
      size="xl"
      title={item ? `${item.plot}, ${item.size}` : ''}
      description={item ? `${item.style}${item.summary ? `, ${item.summary.replace(/ · /g, ', ')}` : ''}` : undefined}
    >
      {view && item && (
        <div className="space-y-3">
          <a
            href={view.src}
            target="_blank"
            rel="noreferrer"
            title="Open the full-size picture"
            className={`flex h-[52vh] items-center justify-center overflow-hidden rounded-[10px] ${view.paper ? 'bg-white p-2' : 'bg-[var(--bg)]'} focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent`}
          >
            <img key={view.src} src={view.src} alt={`${item.plot} ${item.style}, ${view.label}`} className="max-h-full max-w-full object-contain" />
          </a>
          <div className="flex gap-2 overflow-x-auto pb-1" role="group" aria-label="Drawings">
            {views.map((v, i) => (
              <button
                key={v.label}
                type="button"
                aria-pressed={i === at}
                onClick={() => setAt(i)}
                className={`w-28 shrink-0 overflow-hidden rounded-[8px] border text-left cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent ${i === at ? 'border-accent' : 'border-line hover:border-[var(--muted)]'}`}
              >
                <span className={`block h-16 ${v.paper ? 'bg-white' : 'bg-[var(--bg)]'}`}>
                  <img src={v.src} alt="" loading="lazy" className={`h-full w-full ${v.paper ? 'object-contain p-0.5' : 'object-cover'}`} />
                </span>
                <span className="block px-2 py-1.5 text-xs text-ink-900">{v.label}</span>
              </button>
            ))}
          </div>
        </div>
      )}
    </Modal>
  );
};

export const GalleryPage: React.FC = () => {
  const { items } = useGalleryManifest();
  const [plotFilter, setPlotFilter] = useState<string>('all');
  const [selected, setSelected] = useState<GalleryItem | null>(null);
  const uniquePlots = useMemo(() => Array.from(new Set(items.map((i) => i.plot))), [items]);
  const filtered = useMemo(() => items.filter((i) => plotFilter === 'all' || i.plot === plotFilter), [items, plotFilter]);

  return (
    <div>
      <PageHero
        title="Houses made with ArchiCraft"
        intro="5 Marla to 2 Kanal designs straight from the engine: floor plans, front elevation and 3D views, all drawn from the same layout."
      />
      <section aria-label="Designs" className={`${WRAP} pb-20 lg:pb-28 space-y-8`}>
        <div className="flex flex-wrap gap-2" role="group" aria-label="Filter by plot size">
          <FilterChip active={plotFilter === 'all'} onClick={() => setPlotFilter('all')}>
            All plots
          </FilterChip>
          {uniquePlots.map((plotLabel) => (
            <FilterChip key={plotLabel} active={plotFilter === plotLabel} onClick={() => setPlotFilter(plotLabel)}>
              {plotLabel}
            </FilterChip>
          ))}
        </div>

        <ul className="grid sm:grid-cols-2 gap-4">
          {filtered.map((item) => {
            const cost = item.cost_pkr;
            return (
              <li key={item.id}>
                <button
                  type="button"
                  onClick={() => setSelected(item)}
                  className="group w-full text-left rounded-[12px] border border-line bg-surface overflow-hidden hover:border-[var(--muted)] transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                >
                  <span className="relative block aspect-[16/10] overflow-hidden bg-[var(--bg)]">
                    <img
                      src={item.photo3d || item.view3d}
                      alt={`${item.plot} ${item.style}, 3D view`}
                      width={1600}
                      height={1156}
                      decoding="async"
                      onError={(e) => {
                        if (item.photo3d && e.currentTarget.src !== item.view3d) e.currentTarget.src = item.view3d;
                      }}
                      className="w-full h-full object-cover"
                    />
                    {item.photo3d && (
                      <span className="absolute top-3 left-3 rounded-full bg-[#0C1115]/80 border border-white/20 px-2.5 py-0.5 text-[10px] font-medium text-white">
                        AI visualisation
                      </span>
                    )}
                  </span>
                  <span className="p-5 grid grid-cols-[1fr_auto] gap-x-4 gap-y-1">
                    <span className="text-base text-ink-900">
                      {item.plot} <span className="text-slate-500">{item.size}</span>
                    </span>
                    <span className="text-sm text-ink-900 tabular-nums">{cost ? formatCrore(Number(cost)) : ''}</span>
                    <span className="text-xs text-slate-500">
                      {item.style}
                      {item.summary ? `, ${item.summary.replace(/ · /g, ', ')}` : ''}
                    </span>
                    <span className="text-xs text-slate-500 group-hover:text-ink-900">View drawings</span>
                  </span>
                </button>
              </li>
            );
          })}
        </ul>

        <GalleryDialog item={selected} onClose={() => setSelected(null)} />
      </section>
    </div>
  );
};

/* ---------------------------------------------------------------- Templates */

const TEMPLATE_META: Record<string, { storeys: string; beds: string; galleryId?: string }> = {
  '3_marla': { storeys: '2 storeys', beds: '2 to 3 bedrooms' },
  '5_marla': { storeys: '2 storeys', beds: '3 bedrooms', galleryId: '5_marla' },
  '7_marla': { storeys: '2 storeys', beds: '4 bedrooms', galleryId: '7_marla' },
  '10_marla': { storeys: '2 storeys', beds: '4 bedrooms', galleryId: '10_marla' },
  '1_kanal': { storeys: '2 storeys', beds: '5 bedrooms', galleryId: '1_kanal' },
};

export const PublicTemplatesPage: React.FC = () => {
  const { items } = useGalleryManifest();
  return (
    <div>
      <PageHero
        title="Start from a standard plot"
        intro="Pick a plot size to fill in the dimensions, then choose your authority and rooms."
      />
      <ul className={`${WRAP} pb-20 lg:pb-28 grid sm:grid-cols-2 lg:grid-cols-3 gap-4`}>
        {REFERENCE_PLOT_PRESETS.map((preset) => {
          const meta = TEMPLATE_META[preset.id] || { storeys: '2 storeys', beds: '3 bedrooms' };
          const galleryMatch = items.find((g) => g.id === meta.galleryId);
          return (
            <li key={preset.id} className="rounded-[12px] border border-line bg-surface overflow-hidden flex flex-col">
              <div className="aspect-[16/10] overflow-hidden bg-[var(--bg)] flex items-center justify-center">
                {galleryMatch?.view3d ? (
                  <img
                    src={galleryMatch.view3d}
                    alt={`${preset.label} house, 3D view`}
                    width={1600}
                    height={1156}
                    loading="lazy"
                    decoding="async"
                    className="w-full h-[108%] object-cover object-top"
                  />
                ) : (
                  <span className="font-mono text-sm text-slate-500">
                    {formatDimensionsFtIn(preset.widthFt, preset.lengthFt)}
                  </span>
                )}
              </div>
              <div className="p-5 flex flex-col gap-4 flex-1">
                <div>
                  <h2 className="text-base text-ink-900">{preset.label}</h2>
                  <p className="text-sm text-slate-500 tabular-nums">
                    {formatDimensionsFtIn(preset.widthFt, preset.lengthFt)}, {meta.storeys}, {meta.beds}
                  </p>
                </div>
                <Link to={`/app/homeowner/new-design?preset=${preset.id}`} className={`${SECONDARY_LINK} mt-auto self-start`}>
                  Start with this plot
                </Link>
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
};

/* ---------------------------------------------------------------- Professionals, pricing */

export const ProfessionalsPage: React.FC = () => <ProfessionalsSection asPage />;

export const PricingPage: React.FC = () => <PricingSection asPage />;

/* ---------------------------------------------------------------- About, contact */

export const AboutPage: React.FC = () => {
  const { items } = useGalleryManifest();
  const showcase = items.find((i) => i.id === '10_marla') || items[0];
  return (
  <div>
    <PageHero
      title="Your house, drawn to the bylaws."
      intro="ArchiCraft AI helps Pakistani families plan a house before they spend on it. Describe your plot in English or Roman Urdu and get floor plans, a front elevation, a 3D model you can walk through, and a cost estimate in PKR, checked against the setbacks of your society or authority. When you are ready to build, find verified architects and contractors, compare their bids and track the work in one place."
    />
    <section className={`${WRAP} pb-20 lg:pb-28 space-y-16`}>
      {showcase && (
        <div className="relative overflow-hidden rounded-[14px] border border-line bg-surface">
          <img
            src={showcase.photo3d || showcase.view3d}
            alt={`${showcase.plot} ${showcase.style}`}
            onError={(e) => {
              if (showcase.photo3d && e.currentTarget.src !== showcase.view3d) e.currentTarget.src = showcase.view3d;
            }}
            className="w-full max-h-[380px] object-cover object-center"
          />
          {showcase.photo3d && (
            <span className="absolute top-3 left-3 rounded-full bg-[#0C1115]/80 border border-white/20 px-2.5 py-0.5 text-[10px] font-medium text-white">
              AI visualisation
            </span>
          )}
        </div>
      )}
      {/* How it works: 4 steps with icons */}
      <div className="space-y-5">
        <h2 className="font-display text-2xl sm:text-3xl text-ink-900">How it works</h2>
        <ol className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[
            {
              num: '01',
              title: 'Read your brief',
              desc: 'Describe plot size, city/society, storeys and rooms in English or Roman Urdu.',
              Icon: FileText,
            },
            {
              num: '02',
              title: 'Look up the rules',
              desc: 'We check authority setbacks with their published clause and page number.',
              Icon: ShieldCheck,
            },
            {
              num: '03',
              title: 'Plan & draw it',
              desc: 'We plan the layout and draw synchronised 2D floor plans, front elevation and 3D.',
              Icon: Layers,
            },
            {
              num: '04',
              title: 'Estimate the cost',
              desc: 'We measure quantities from the plan and estimate construction cost in PKR.',
              Icon: Calculator,
            },
          ].map(({ num, title, desc, Icon }) => (
            <li key={num} className="rounded-[12px] border border-line bg-surface p-5 space-y-3">
              <div className="flex items-center justify-between">
                <span className="h-9 w-9 rounded-[8px] bg-[var(--accent-soft)] text-[var(--accent)] flex items-center justify-center">
                  <Icon className="h-4 w-4" aria-hidden="true" />
                </span>
                <span className="font-mono text-xs text-[var(--muted)]">{num}</span>
              </div>
              <h3 className="text-base font-semibold text-ink-900">{title}</h3>
              <p className="text-sm text-slate-400 leading-relaxed">{desc}</p>
            </li>
          ))}
        </ol>
      </div>

      {/* What we believe: 3 cards */}
      <div className="space-y-5">
        <h2 className="font-display text-2xl sm:text-3xl text-ink-900">What we believe</h2>
        <div className="grid md:grid-cols-3 gap-4">
          {[
            {
              title: 'Good design should not be a guess',
              desc: 'Start with real plot geometry, room sizes and quantities before spending on site.',
            },
            {
              title: 'Rules should be shown, not hidden',
              desc: 'Every setback and by-law check cites its authority, clause and page.',
            },
            {
              title: 'Professionals sign off before building',
              desc: 'A licensed PCATP architect and engineer should always review and sign off before anything is built.',
            },
          ].map((v) => (
            <div key={v.title} className="rounded-[12px] border border-line bg-surface p-6 space-y-2">
              <h3 className="text-base font-semibold text-ink-900">{v.title}</h3>
              <p className="text-sm text-slate-400 leading-relaxed">{v.desc}</p>
            </div>
          ))}
        </div>
      </div>

      {/* Team block */}
      <div className="rounded-[12px] border border-line bg-surface p-6 sm:p-8 flex flex-col sm:flex-row items-start sm:items-center gap-5">
        <span className="h-12 w-12 rounded-[10px] bg-[var(--surface-2)] border border-line text-[var(--accent)] flex items-center justify-center shrink-0">
          <GraduationCap className="h-6 w-6" aria-hidden="true" />
        </span>
        <div className="space-y-1.5">
          <p className="text-xs font-semibold uppercase tracking-wider text-[var(--muted)]">Team</p>
          <p className="text-base text-ink-900 leading-relaxed">
            ArchiCraft AI started as a final-year project at Capital University of Science and Technology (CUST), Islamabad, by Saad Ali Qureshi.
          </p>
        </div>
      </div>
    </section>
  </div>
  );
};

export const ContactPage: React.FC = () => (
  <div>
    <PageHero title="Contact" intro="Questions about plots, exports or your account? Write to us." />
    <section className={`${WRAP} pb-20 lg:pb-28 grid md:grid-cols-2 gap-4`}>
      <div className="rounded-[12px] border border-line bg-surface p-6 space-y-3">
        <h2 className="text-base text-ink-900">Email</h2>
        <p className="text-sm text-slate-500 leading-relaxed">Feedback, bug reports and account questions.</p>
        <a
          href="mailto:support@archicraft.pk?subject=ArchiCraft%20question"
          className="inline-flex items-center gap-2 min-h-11 text-base text-ink-900 underline underline-offset-4 decoration-[var(--muted)] hover:decoration-[var(--text)]"
        >
          support@archicraft.pk
        </a>
      </div>
      <div className="rounded-[12px] border border-line bg-surface p-6 space-y-3">
        <h2 className="text-base text-ink-900">Reply time</h2>
        <p className="text-sm text-slate-500 leading-relaxed">
          We usually reply within 1 to 2 working days. Signed in? Open a request from your dashboard.
        </p>
        <Link to="/support" className={SECONDARY_LINK}>
          Help and support
        </Link>
      </div>
    </section>
  </div>
);

/* ---------------------------------------------------------------- Simple text pages (privacy, terms, support) */

export const PublicSectionPage: React.FC<{
  title: string;
  description: string;
  body: string;
}> = ({ title, description, body }) => (
  <div>
    <PageHero title={title} intro={description} />
    <section className={`${WRAP} pb-20 lg:pb-28`}>
      <div className="max-w-2xl border-t border-line pt-8 space-y-6">
        <p className="text-base text-ink-700 leading-relaxed">{body}</p>
        <Link to="/contact" className={SECONDARY_LINK}>
          Contact us
        </Link>
      </div>
    </section>
  </div>
);

const PRIVACY_SECTIONS: { title: string; items: string[] }[] = [
  {
    title: 'What we store',
    items: [
      'Your account: name, email, account type, and your password as a one-way hash we cannot read.',
      'Your designs: the briefs you write, the plans, elevations, 3D models and cost estimates made from them.',
      'Messages, reviews and complaints you send through the site.',
      'For architects and contractors who apply for verification: the licence PDFs you upload. Only our reviewers open them.',
      'A security log of sign-ins, failed sign-ins and account changes, with a shortened IP address. It never holds passwords, codes or your design briefs.',
    ],
  },
  {
    title: 'Cookies',
    items: [
      'Two cookies, both needed to sign you in safely: a session cookie your browser cannot read from page scripts, and a check value against forged requests.',
      'No advertising or tracking cookies.',
    ],
  },
  {
    title: 'Who sees it',
    items: [
      'Your projects are private unless you share one. A shared project is read only for the person you shared it with.',
      'To make a design, your brief is sent to the AI service the site uses (Google Gemini or Anthropic Claude).',
      'We do not sell your personal information.',
    ],
  },
  {
    title: 'Your choices',
    items: [
      'Download everything we store about you, or delete your account, in Settings under Security and privacy.',
      'Deleting removes your sign-in, profile and listings and closes your projects. Messages stay for the person you wrote to, under a removed account.',
    ],
  },
];

/** /privacy: what we store, in plain words (Website 1, Phase 2). */
export const PrivacyPage: React.FC = () => (
  <div>
    <PageHero title="Privacy policy" intro="What we store about you, and how to download or delete it." />
    <section className={`${WRAP} pb-20 lg:pb-28`}>
      <div className="max-w-2xl border-t border-line pt-8 space-y-10">
        {PRIVACY_SECTIONS.map((sec) => (
          <div key={sec.title} className="space-y-3">
            <h2 className="text-lg font-semibold text-ink-900">{sec.title}</h2>
            <ul className="list-disc pl-5 space-y-2 text-base text-ink-700 leading-relaxed">
              {sec.items.map((it) => (
                <li key={it}>{it}</li>
              ))}
            </ul>
          </div>
        ))}
        <Link to="/contact" className={SECONDARY_LINK}>
          Contact us
        </Link>
      </div>
    </section>
  </div>
);
