import React, { Suspense, lazy, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../../auth/useAuth';
import { ScrollStory } from './ScrollStory';
import { BILLING_ENABLED } from '../../config/billing';
import { FinalCta, HouseGallery, PricingSection, ProductBento, ProfessionalsSection, TrustSection } from './LandingSections';
import { HERO_COST, HERO_HOUSE, formatCrore } from './siteFacts';
import { useMedia, useSmoothScroll } from './smoothScroll';
import SpecularButton from '../../components/reactbits/SpecularButton/SpecularButton';
import ScrollExpand from '../../components/reactbits/ScrollExpand/ScrollExpand';

// Website 1 landing (Night Studio). The previous landing is kept in _backup_web1/phase1/.
const HeroHouse = lazy(() => import('./HeroHouse'));

/**
 * Start loading the 3D hero right after first paint so the house begins rotating smoothly on load.
 */
function useDeferred3D(enabled: boolean) {
  const [go, setGo] = useState(false);
  useEffect(() => {
    if (!enabled) return;
    const raf = window.requestAnimationFrame(() => setGo(true));
    return () => window.cancelAnimationFrame(raf);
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

export const LandingPage: React.FC = () => {
  const { isAuthenticated, user } = useAuth();
  const navigate = useNavigate();
  const reduced = useMedia('(prefers-reduced-motion: reduce)');
  const tabletUp = useMedia('(min-width: 768px)');
  const desktop = useMedia('(min-width: 1024px)');
  const [webglFailed, setWebglFailed] = useState(() => !hasWebGLSupport());
  const load3D = useDeferred3D(!webglFailed);
  const [ready3D, setReady3D] = useState(false);

  useSmoothScroll(!reduced);

  const startPath =
    isAuthenticated && user?.role === 'customer' ? '/app/homeowner/new-design' : '/signup?role=homeowner';

  return (
    <div className="relative overflow-x-clip">
      {/* Hero: dark gradient stage with grain, the real 10 Marla house floating in a wireframe orbit (3D on
          desktop after first interaction, still render elsewhere). Always dark, in both themes. */}
      <section
        aria-labelledby="hero-title"
        className="hero-stage relative isolate -mt-[4.75rem] pt-[4.75rem] min-h-[100svh] flex flex-col overflow-hidden text-white"
      >
        <div aria-hidden="true" className="absolute inset-0 -z-10 bg-[#090C10]" />
        <div aria-hidden="true" className="absolute inset-0 -z-10 hero-gradient" />
        <div aria-hidden="true" className="absolute inset-0 -z-10 hero-grid" />
        <div aria-hidden="true" className="absolute inset-0 -z-10 hero-grain" />

        <div className="relative flex-1 max-w-[1240px] w-full mx-auto px-4 sm:px-6 grid lg:grid-cols-12 gap-10 items-center pt-8 pb-14 lg:py-10">
          <div className="lg:col-span-6 relative z-10 space-y-7 hero-rise">
            <p className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-[rgba(255,255,255,0.06)] backdrop-blur-md px-3.5 py-1.5 text-xs font-medium text-white/80">
              <span className="h-1.5 w-1.5 rounded-full bg-[#5EEAD4] shadow-[0_0_10px_#5EEAD4]" aria-hidden="true" />
              AI house design for Pakistani plots
            </p>
            <h1 id="hero-title" className="font-sans font-extrabold tracking-[-0.03em] text-[clamp(2.6rem,5.2vw,4.75rem)] leading-[0.98]">
              Your house,
              <span className="block hero-headline-accent">drawn to the bylaws.</span>
            </h1>
            <p className="text-lg text-white/75 leading-relaxed max-w-[34rem]">
              Write one sentence about your plot. Get checked floor plans, the front elevation, a 3D model and a
              PKR cost estimate, from 3 Marla to 2 Kanal.
            </p>
            <div className="flex flex-wrap items-center gap-3">
              <SpecularButton
                size="lg"
                lineColor="#ffffff"
                baseColor="#9DC942"
                tint="#C6F35E"
                tintOpacity={0.9}
                textColor="#0E1113"
                onClick={() => navigate(startPath)}
              >
                Start designing
              </SpecularButton>
              <a
                href="#how-it-works"
                className="inline-flex items-center min-h-12 px-5 rounded-full border border-white/20 bg-[rgba(255,255,255,0.06)] backdrop-blur-md text-sm font-medium text-white hover:bg-[rgba(255,255,255,0.12)] hover:border-white/35 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C6F35E]"
              >
                See how it works
              </a>
            </div>
            <ul className="flex flex-wrap gap-2 pt-1 text-xs" aria-label="What every design includes">
              {['Bylaw setbacks checked', '2D CAD plans + elevation', '3D model', 'PKR bill of quantities'].map((t) => (
                <li key={t} className="rounded-full border border-white/12 bg-[rgba(255,255,255,0.05)] px-3 py-1.5 text-white/75">{t}</li>
              ))}
            </ul>
          </div>

          {/* The house */}
          <div className="lg:col-span-6 relative">
            <div className="relative h-[340px] sm:h-[460px] lg:h-[min(74svh,680px)] -mx-4 sm:mx-0">
              <div aria-hidden="true" className="absolute inset-[8%] rounded-full hero-orb" />
              <svg aria-hidden="true" viewBox="0 0 600 600" className="absolute inset-0 m-auto h-full w-full max-w-[680px] hero-orbit">
                <ellipse cx="300" cy="330" rx="285" ry="118" fill="none" stroke="rgba(255,255,255,0.16)" strokeWidth="1" />
                <ellipse cx="300" cy="330" rx="230" ry="92" fill="none" stroke="rgba(94,234,212,0.30)" strokeWidth="1" strokeDasharray="2 7" />
                <ellipse cx="300" cy="300" rx="150" ry="270" fill="none" stroke="rgba(255,255,255,0.08)" strokeWidth="1" />
                <circle cx="585" cy="330" r="3.5" fill="#C6F35E" />
                <circle cx="70" cy="330" r="2.5" fill="#5EEAD4" />
              </svg>
              {webglFailed ? (
                <img
                  src={HERO_HOUSE.poster}
                  alt={`${HERO_HOUSE.plot} ${HERO_HOUSE.style.toLowerCase()} house in ${HERO_HOUSE.place}, generated by ArchiCraft`}
                  width={1600}
                  height={1156}
                  fetchPriority="high"
                  decoding="async"
                  className={`absolute ${
                    desktop
                      ? 'inset-0 w-full h-full object-contain [mask-image:radial-gradient(ellipse_at_center,black_42%,transparent_70%)]'
                      : 'inset-x-4 top-4 bottom-16 w-[calc(100%-2rem)] h-[calc(100%-5rem)] object-cover rounded-3xl border border-white/15 shadow-[0_20px_60px_rgba(0,0,0,0.45)]'
                  }`}
                />
              ) : (
                load3D && (
                  <Suspense fallback={null}>
                    <div
                      data-testid="hero-3d-container"
                      className={`absolute inset-0 [mask-image:radial-gradient(ellipse_48%_46%_at_center,black_38%,rgba(0,0,0,0.55)_54%,transparent_70%)] transition-opacity duration-300 ${ready3D ? 'opacity-100' : 'opacity-0'}`}
                    >
                      <HeroHouse
                        sceneUrl={HERO_HOUSE.scene}
                        reduced={reduced}
                        onReady={() => setReady3D(true)}
                        onError={() => setWebglFailed(true)}
                      />
                    </div>
                  </Suspense>
                )
              )}
              <dl className="absolute left-2 sm:left-4 bottom-3 sm:bottom-6 z-10 rounded-2xl border border-white/15 bg-[#0E1113]/55 backdrop-blur-xl px-4 py-3 text-xs shadow-[0_10px_40px_rgba(0,0,0,0.35)]">
                <div className="flex gap-6">
                  <div>
                    <dt className="text-white/55">House</dt>
                    <dd className="text-white font-medium">{HERO_HOUSE.plot}, {HERO_HOUSE.sizeFt}</dd>
                  </div>
                  <div>
                    <dt className="text-white/55">Place</dt>
                    <dd className="text-white font-medium">{HERO_HOUSE.place}</dd>
                  </div>
                  <div>
                    <dt className="text-white/55">Estimate</dt>
                    <dd className="text-[#C6F35E] font-semibold tabular-nums">{formatCrore(HERO_COST.grandTotal)}</dd>
                  </div>
                </div>
              </dl>
            </div>
          </div>
        </div>
      </section>

      <section aria-label="Brief to buildable house" className="border-t border-line">
        <ScrollExpand
          useWindowScroll
          enabled={tabletUp && !reduced}
          src="/gallery/10m/photo_3d.webp"
          alt="10 Marla Modern Box-Frame residence generated by ArchiCraft"
          title="From a one-line brief to a buildable house"
          scrollHint="Scroll to expand"
        >
          <div className="max-w-xl space-y-4 text-white">
            <p className="text-base sm:text-lg text-white/90">
              Verified Pakistani setbacks, 2D CAD floor plans, elevations, 3D walkthroughs, and a full PKR BOQ.
            </p>
            <Link
              to="/gallery"
              className="inline-flex items-center min-h-11 px-5 rounded-[8px] bg-[#C6F35E] text-[#11150C] text-sm font-semibold hover:brightness-95 transition"
            >
              See the gallery
            </Link>
          </div>
        </ScrollExpand>
      </section>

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
