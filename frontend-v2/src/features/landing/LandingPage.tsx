import React, { Suspense, lazy, useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../../auth/useAuth';
import { ScrollStory } from './ScrollStory';
import { BILLING_ENABLED } from '../../config/billing';
import { FinalCta, HouseGallery, PricingSection, ProductBento, ProfessionalsSection, TrustSection } from './LandingSections';
import { HERO_COST, HERO_HOUSE, HERO_RULES, formatCrore } from './siteFacts';
import { useMedia, useSmoothScroll } from './smoothScroll';
import { HeroPoster } from './HeroPoster';
import type { Scene3D } from '../../components/architectural/House3DViewer';
import SpecularButton from '../../components/reactbits/SpecularButton/SpecularButton';

// Website 1 landing (Night Studio). The previous landing is kept in _backup_web1/phase1/.
const HeroHouse = lazy(() => import('./HeroHouse'));

/** The still picture is on the screen at once; the 3D house starts to load when the page has settled. */
function useDeferred3D(enabled: boolean) {
  const [go, setGo] = useState(false);
  useEffect(() => {
    if (!enabled) return;
    if (typeof window.requestIdleCallback === 'function') {
      const id = window.requestIdleCallback(() => setGo(true), { timeout: 700 });
      return () => window.cancelIdleCallback(id);
    }
    const t = window.setTimeout(() => setGo(true), 120);
    return () => window.clearTimeout(t);
  }, [enabled]);
  return go;
}

function hasWebGLSupport(): boolean {
  if (typeof document === 'undefined') return false;
  try {
    const c = document.createElement('canvas');
    return Boolean(c.getContext('webgl2') || c.getContext('webgl'));
  } catch {
    return false;
  }
}

interface Panel { id: string; title: string; body: string; level?: number; facts?: { k: string; v: string }[]; link?: { to: string; label: string } }
const PANELS: Panel[] = [
  { id: 'start', title: '', body: '' },
  {
    id: 'ground',
    level: 0,
    title: 'Ground floor',
    body: 'Guests come in past the porch and sit in the drawing room. The family has the lounge in the middle, with the kitchen beside it and a bedroom at the quiet end.',
  },
  {
    id: 'first',
    level: 1,
    title: 'First floor',
    body: 'Bedrooms upstairs, each with its own bath. The front one opens to a balcony over the street, and the family gets a second lounge.',
  },
  {
    id: 'roof',
    level: 2,
    title: 'Roof',
    body: 'The stair ends in a mumty with a door to an open roof. A steel spiral stair climbs to the water tank, and a railing goes all the way round.',
  },
  {
    id: 'rules',
    title: 'Drawn inside your setbacks',
    body: `The dashed line is where you may build. For this plot it comes from the ${HERO_RULES.authority} byelaws, clause ${HERO_RULES.clause}.`,
    facts: HERO_RULES.rows.slice(0, 3).map((r) => ({ k: r.label, v: r.value })),
  },
  {
    id: 'street',
    title: 'Seen from your street',
    body: 'Walk around it, go inside, or hand the CAD file to your architect. You know the size of the budget before anyone digs.',
    facts: [
      { k: HERO_HOUSE.plot, v: HERO_HOUSE.sizeFt },
      { k: 'Estimate', v: formatCrore(HERO_COST.grandTotal) },
    ],
    link: { to: '/gallery', label: 'See the gallery' },
  },
];

/** The rooms of one floor with their sizes, read from the model on the screen. */
function roomsOf(scene: Scene3D | null, level?: number): { k: string; v: string }[] {
  if (!scene || level === undefined) return [];
  const nice = (n: string) => n.toLowerCase().replace(/(^|\s)([a-z])/g, (m) => m.toUpperCase()).replace(/\bTv\b/, 'TV');
  return scene.rooms
    .filter((r) => r.level === level && (r.enclosed !== false || ['porch', 'terrace', 'balcony', 'outdoor'].includes(r.category || '')))
    .filter((r) => !/BATH|DRESSING|PASSAGE|LAWN|OPEN|OTS|DRIVE|SETBACK|PATH|COURT/i.test(r.name))
    .reduce<{ k: string; a: number; v: string; n: number }[]>((list, r) => {
      const k = nice(r.name), a = (r.x1 - r.x0) * (r.y1 - r.y0), same = list.find((q) => q.k === k);
      if (same) { same.a += a; same.n += 1; same.v = `${Math.round(same.a).toLocaleString()} sq ft`; }
      else list.push({ k, a, n: 1, v: `${Math.round(r.x1 - r.x0)} × ${Math.round(r.y1 - r.y0)} ft` });
      return list;
    }, [])
    .sort((p, q) => q.a - p.a)
    .slice(0, 6)
    .map(({ k, v }) => ({ k, v }));
}

/** The first screens: one pinned 3D stage, one floor at a time. Without WebGL or motion it is a still picture and text. */
const HeroStage: React.FC<{ reduced: boolean; startPath: string }> = ({ reduced, startPath }) => {
  const navigate = useNavigate();
  const [webglFailed, setWebglFailed] = useState(() => !hasWebGLSupport());
  const load3D = useDeferred3D(!webglFailed);
  const [ready3D, setReady3D] = useState(false);
  const [active, setActive] = useState(0);
  const [scene, setScene] = useState<Scene3D | null>(null);
  const sectionRef = useRef<HTMLElement>(null);
  const progress = useRef(0);
  const pinned = !reduced && !webglFailed;

  useEffect(() => {
    if (!pinned) return;
    const onScroll = () => {
      const el = sectionRef.current;
      if (!el) return;
      const room = el.offsetHeight - window.innerHeight;
      const p = room > 0 ? Math.min(1, Math.max(0, -el.getBoundingClientRect().top / room)) : 0;
      progress.current = p;
      setActive(Math.round(p * (PANELS.length - 1)));
    };
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', onScroll);
    return () => {
      window.removeEventListener('scroll', onScroll);
      window.removeEventListener('resize', onScroll);
    };
  }, [pinned]);

  const goTo = (i: number) => {
    const el = sectionRef.current;
    if (!el) return;
    window.scrollTo({ top: el.offsetTop + ((el.offsetHeight - window.innerHeight) * i) / (PANELS.length - 1), behavior: 'smooth' });
  };

  const intro = (
    <div className="max-w-[36rem] space-y-6 hero-rise">
      <h1 id="hero-title" className="font-sans font-extrabold tracking-[-0.03em] text-[clamp(2.5rem,5.4vw,4.75rem)] leading-[1]">
        Your house,
        <span className="block hero-headline-accent">drawn to the bylaws.</span>
      </h1>
      <p className="max-w-[32rem] text-base leading-relaxed text-white/80 sm:text-lg">
        Tell us about your plot. Get checked floor plans, a front elevation, a 3D house and a PKR estimate, from 3 Marla to 2 Kanal.
      </p>
      <div className="pointer-events-auto flex flex-wrap items-center gap-3">
        <SpecularButton size="lg" lineColor="#ffffff" baseColor="#9DBF52" tint="#C2E76B" tintOpacity={0.94} textColor="#0C1115" onClick={() => navigate(startPath)}>
          Start designing
        </SpecularButton>
        <a href="#how-it-works" className="inline-flex min-h-12 items-center rounded-[10px] border border-white/25 px-5 text-sm font-medium text-white transition-colors hover:border-white/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent">
          See how it works
        </a>
      </div>
    </div>
  );

  return (
    <section
      ref={sectionRef}
      aria-labelledby="hero-title"
      className="relative -mt-[4.75rem] text-white"
      style={pinned ? { height: `${PANELS.length * 82 + 40}svh` } : undefined}
    >
      <div className={`${pinned ? 'sticky top-0' : 'relative'} h-[100svh] min-h-[560px] overflow-hidden stage-ground`}>
        {webglFailed ? (
          <img
            src={HERO_HOUSE.poster}
            alt={`${HERO_HOUSE.plot} ${HERO_HOUSE.style.toLowerCase()} house in ${HERO_HOUSE.place}, generated by ArchiCraft`}
            width={1600}
            height={1156}
            fetchPriority="high"
            decoding="async"
            className="absolute inset-0 h-full w-full object-cover object-[60%_70%] lg:object-center"
          />
        ) : (
          <>
            <HeroPoster hidden={ready3D} />
            {load3D && (
            <Suspense fallback={null}>
              <div data-testid="hero-3d-container" className={`absolute inset-0 transition-opacity duration-700 ${ready3D ? 'opacity-100' : 'opacity-0'}`}>
                <HeroHouse sceneUrl={HERO_HOUSE.scene} reduced={reduced} progress={progress} onReady={() => setReady3D(true)} onScene={setScene} onError={() => setWebglFailed(true)} />
              </div>
            </Suspense>
            )}
          </>
        )}
        <div aria-hidden="true" className="pointer-events-none absolute inset-0 stage-scrim" />

        <div className="pointer-events-none relative mx-auto h-full w-full max-w-[1240px] px-4 sm:px-6">
          {PANELS.map((pn, i) => {
            const on = !pinned ? i === 0 : i === active;
            if (!pinned && i > 0) return null;
            return (
              <div
                key={pn.id}
                aria-hidden={!on}
                inert={!on}
                className={`absolute inset-x-4 top-[6.5rem] transition-[opacity,transform] duration-500 ease-out sm:inset-x-6 lg:top-1/2 lg:right-auto lg:w-[40rem] ${
                  on ? 'opacity-100 translate-y-0 lg:-translate-y-1/2' : `opacity-0 ${i < active ? '-translate-y-6 lg:-translate-y-[60%]' : 'translate-y-6 lg:-translate-y-[40%]'}`
                }`}
              >
                {i === 0 ? intro : (
                  <div className="max-w-[30rem] space-y-5">
                    <h2 className="font-sans text-[clamp(2rem,4vw,3.4rem)] font-bold leading-[1.05] tracking-[-0.02em]">{pn.title}</h2>
                    <p className="text-base leading-relaxed text-white/80 sm:text-lg">{pn.body}</p>
                    {pn.level !== undefined && (
                      <dl className="hidden max-w-[24rem] divide-y divide-white/12 border-y border-white/12 min-[420px]:block">
                        {roomsOf(scene, pn.level).map((f) => (
                          <div key={f.k} className="flex justify-between gap-6 py-2 text-sm sm:text-base">
                            <dt className="text-white/75">{f.k}</dt>
                            <dd className="font-medium tabular-nums">{f.v}</dd>
                          </div>
                        ))}
                      </dl>
                    )}
                    {pn.facts && (
                      <dl className="flex flex-wrap gap-x-8 gap-y-3">
                        {pn.facts.map((f) => (
                          <div key={f.k}>
                            <dt className="text-sm text-white/60">{f.k}</dt>
                            <dd className="text-xl font-semibold tabular-nums">{f.v}</dd>
                          </div>
                        ))}
                      </dl>
                    )}
                    {pn.link && (
                      <Link to={pn.link.to} className="pointer-events-auto inline-flex min-h-11 items-center rounded-[10px] bg-accent px-5 text-sm font-semibold text-[#0C1115] transition hover:brightness-95">
                        {pn.link.label}
                      </Link>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>

        {pinned && (
          <nav aria-label="Stage" className="absolute bottom-6 left-1/2 flex -translate-x-1/2 gap-2 lg:bottom-auto lg:left-auto lg:right-6 lg:top-1/2 lg:-translate-y-1/2 lg:translate-x-0 lg:flex-col">
            {PANELS.map((pn, i) => (
              <button
                key={pn.id}
                type="button"
                aria-label={pn.title || 'Start'}
                aria-current={i === active ? 'step' : undefined}
                onClick={() => goTo(i)}
                className="grid h-8 w-8 cursor-pointer place-items-center lg:h-9"
              >
                <span className={`block rounded-full transition-all duration-300 ${i === active ? 'h-2.5 w-2.5 bg-accent' : 'h-2 w-2 bg-white/40'}`} />
              </button>
            ))}
          </nav>
        )}
      </div>
    </section>
  );
};

export const LandingPage: React.FC = () => {
  const { isAuthenticated, user } = useAuth();
  const reduced = useMedia('(prefers-reduced-motion: reduce)');

  useSmoothScroll(!reduced);

  const startPath =
    isAuthenticated && user?.role === 'customer' ? '/app/homeowner/new-design' : '/signup?role=homeowner';

  return (
    <div className="relative overflow-x-clip">
      <HeroStage reduced={reduced} startPath={startPath} />

      <ScrollStory />
      <ProductBento />
      <div className="border-t border-line">
        <ProfessionalsSection />
      </div>
      <div className="border-t border-line">
        <HouseGallery />
      </div>
      <TrustSection />
      {BILLING_ENABLED && <PricingSection />}
      <FinalCta startPath={startPath} />
    </div>
  );
};
