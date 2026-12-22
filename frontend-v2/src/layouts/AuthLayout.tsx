import React, { useMemo, useState } from 'react';
import { Link, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { motion, useReducedMotion } from 'motion/react';
import { ArrowLeft } from 'lucide-react';
import { ArchiCraftLogo } from './PublicLayout';
import { GalleryItem, useGalleryManifest } from '../features/landing/useGalleryManifest';

export interface AuthPictureSpec {
  src: string;
  fallbackSrc: string;
  isAi: boolean;
  captionLine1: string;
  captionLine2: string;
  titleMobile: string;
}

const ROUTE_PICTURE_MAP: Array<{
  match: (pathname: string) => boolean;
  itemId: string;
  folder: string;
  defaultCaption1: string;
  defaultCaption2: string;
  titleMobile: string;
}> = [
  {
    match: (p) => p.startsWith('/signup') || p.startsWith('/register'),
    itemId: '1_kanal',
    folder: '1k',
    defaultCaption1: 'Modern Contemporary · 1 Kanal',
    defaultCaption2: 'Islamabad · ArchiCraft Studio',
    titleMobile: 'Create an account',
  },
  {
    match: (p) => p.startsWith('/forgot-password'),
    itemId: '10_marla',
    folder: '10m',
    defaultCaption1: 'Modern Box-Frame · 10 Marla',
    defaultCaption2: 'DHA Islamabad · ArchiCraft Studio',
    titleMobile: 'Forgot password',
  },
  {
    match: (p) => p.startsWith('/verify-email'),
    itemId: '12_marla',
    folder: '12m',
    defaultCaption1: 'Contemporary Courtyard · 12 Marla',
    defaultCaption2: 'Lahore · ArchiCraft Studio',
    titleMobile: 'Verification code',
  },
  {
    match: (p) => p.startsWith('/reset-password'),
    itemId: '2_kanal',
    folder: '2k',
    defaultCaption1: 'Signature Estate · 2 Kanal',
    defaultCaption2: 'Islamabad · ArchiCraft Studio',
    titleMobile: 'Reset password',
  },
  {
    match: () => true,
    itemId: '7_marla',
    folder: '7m',
    defaultCaption1: 'Spanish Revival · 7 Marla',
    defaultCaption2: 'Lahore (LDA) · 2 storey · 4 bed',
    titleMobile: 'Log in',
  },
];

export function resolveAuthPicture(items: GalleryItem[], pathname: string): AuthPictureSpec {
  const cfg = ROUTE_PICTURE_MAP.find((r) => r.match(pathname)) || ROUTE_PICTURE_MAP[ROUTE_PICTURE_MAP.length - 1];
  const item = items.find((i) => i.id === cfg.itemId);
  const fallbackSrc = item?.view3d || `/gallery/${cfg.folder}/3d_front_right.webp`;
  const src = item?.photo3d || item?.view3d || fallbackSrc;
  const isAi = Boolean(item?.photo3d && src === item.photo3d);
  const captionLine1 = item ? `${item.style} · ${item.plot}` : cfg.defaultCaption1;
  const captionLine2 = item?.summary || cfg.defaultCaption2;
  return {
    src,
    fallbackSrc,
    isAi,
    captionLine1,
    captionLine2,
    titleMobile: cfg.titleMobile,
  };
}

export const AuthLayout: React.FC = () => {
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const reduced = useReducedMotion();
  const { items } = useGalleryManifest();
  const [failedSrc, setFailedSrc] = useState<string | null>(null);

  const pic = useMemo(() => resolveAuthPicture(items, pathname), [items, pathname]);
  const activeSrc = failedSrc === pic.src ? pic.fallbackSrc : pic.src;
  const showAiLabel = pic.isAi && activeSrc === pic.src;

  const handleBack = () => {
    if (window.history.length > 1) {
      navigate(-1);
    } else {
      navigate('/');
    }
  };

  return (
    <div className="relative min-h-screen w-full overflow-x-hidden bg-[#0E1113] text-[var(--ink)] md:flex md:items-center md:justify-center md:p-4 lg:p-6">
      {/* Soft blurred mood backdrop from the page's picture */}
      <div
        aria-hidden="true"
        className="pointer-events-none fixed inset-0 bg-cover bg-center opacity-35 blur-[60px] scale-110"
        style={{ backgroundImage: `url(${activeSrc})` }}
      />

      {/* Single responsive shell: Mobile (< 768px) stacked sheet, Tablet/Desktop (>= 768px) rounded 2-col card */}
      <div className="relative z-10 flex flex-col min-h-screen w-full md:min-h-[min(720px,calc(100vh-32px))] md:max-w-[1120px] md:grid md:grid-cols-[40%_60%] lg:grid-cols-[48%_52%] md:rounded-[28px] md:border md:border-[#2A2F33] md:bg-[#15191C] md:p-[10px] md:shadow-2xl">
        {/* Picture panel: 220px header on mobile, left rounded panel on tablet/desktop */}
        <aside
          aria-label="ArchiCraft architectural preview"
          className="relative h-[220px] md:h-auto md:min-h-full w-full overflow-hidden rounded-b-[24px] md:rounded-[22px] bg-[#0E1113]"
        >
          <motion.img
            key={activeSrc}
            src={activeSrc}
            alt={pic.captionLine1}
            onError={() => setFailedSrc(pic.src)}
            initial={reduced ? false : { opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: 0.2 }}
            className="absolute inset-0 h-full w-full object-cover object-center"
          />
          <div className="absolute inset-0 bg-gradient-to-t from-[#0E1113]/90 via-[#0E1113]/35 to-[#0E1113]/50" />

          {/* Mobile top controls inside picture header */}
          <div className="md:hidden relative z-10 px-4 pt-4 flex items-center justify-between">
            <button
              type="button"
              onClick={handleBack}
              aria-label="Go back"
              className="h-11 w-11 rounded-full bg-[#0E1113]/70 border border-white/15 text-white inline-flex items-center justify-center focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C6F35E]"
            >
              <ArrowLeft className="h-5 w-5" aria-hidden="true" />
            </button>
            <ArchiCraftLogo />
            {showAiLabel ? (
              <span className="inline-flex items-center rounded-full border border-white/20 bg-[#0E1113]/75 px-2.5 py-0.5 text-[10px] font-medium text-white/90">
                AI visualisation
              </span>
            ) : (
              <span className="w-11" aria-hidden="true" />
            )}
          </div>

          {/* Desktop/Tablet top centered logo */}
          <div className="hidden md:flex relative z-10 justify-center pt-6">
            <Link
              to="/"
              aria-label="ArchiCraft home"
              className="rounded-[8px] px-2 py-1 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C6F35E]"
            >
              <ArchiCraftLogo />
            </Link>
          </div>

          {/* Mobile caption only (title stays on the sheet below) */}
          <div className="md:hidden absolute z-10 inset-x-5 bottom-9">
            <p className="text-xs font-semibold text-white truncate">{pic.captionLine1}</p>
            <p className="text-[11px] text-white/75 truncate">{pic.captionLine2}</p>
          </div>

          {/* Desktop/Tablet 2-line caption + optional AI visualisation label */}
          <div className="hidden md:flex absolute z-10 inset-x-6 bottom-6 items-end justify-between gap-3">
            <div className="space-y-0.5">
              <p className="text-sm font-semibold text-white leading-snug">{pic.captionLine1}</p>
              <p className="text-xs text-white/75">{pic.captionLine2}</p>
            </div>
            {showAiLabel && (
              <span className="inline-flex items-center rounded-full border border-white/20 bg-[#0E1113]/75 px-2.5 py-0.5 text-[10px] font-medium text-white/90 shrink-0">
                AI visualisation
              </span>
            )}
          </div>
        </aside>

        {/* Form column: overlapping sheet on mobile, right column on tablet/desktop */}
        <div className="-mt-6 md:mt-0 relative z-20 flex-1 flex flex-col justify-between rounded-t-[24px] md:rounded-none border-t border-[#2A2F33] md:border-t-0 bg-[#15191C] md:bg-transparent px-5 pt-6 pb-8 md:px-8 lg:px-16 md:py-6">
          <div className="hidden md:flex items-center justify-between">
            <button
              type="button"
              onClick={handleBack}
              aria-label="Go back"
              className="h-11 w-11 rounded-full border border-[#2A2F33] bg-[#0E1113]/60 text-[var(--ink)] hover:border-[#C6F35E]/60 inline-flex items-center justify-center transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C6F35E]"
            >
              <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            </button>
            <span className="h-11" aria-hidden="true" />
          </div>

          <main className="my-auto md:py-4 w-full">
            <motion.div
              key={pathname}
              initial={reduced ? false : { opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.2 }}
            >
              <Outlet />
            </motion.div>
          </main>

          <div className="hidden md:block h-2" aria-hidden="true" />
        </div>
      </div>
    </div>
  );
};
