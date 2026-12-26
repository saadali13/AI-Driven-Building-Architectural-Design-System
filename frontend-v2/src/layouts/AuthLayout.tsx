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

/** One picture per page, rendered for this panel from the same houses the gallery shows (public/auth). */
const PANEL_PICTURE: { match: RegExp; src: string; line1: string; line2: string }[] = [
  { match: /^\/(signup|register)/, src: '/auth/signup.webp', line1: 'Modern box frame, 10 marla', line2: '35 × 65 ft, 4 bedrooms, two-car porch' },
  { match: /^\/(forgot-password|reset-password|verify-email)/, src: '/auth/reset.webp', line1: 'Pakistani classic, 1 kanal', line2: '50 × 90 ft, with a room on the roof' },
  { match: /./, src: '/auth/login.webp', line1: 'Spanish villa, 7 marla', line2: '30 × 55 ft, 4 bedrooms, tiled roof' },
];

export const AuthLayout: React.FC = () => {
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const reduced = useReducedMotion();
  const { items } = useGalleryManifest();
  const [failed, setFailed] = useState<string | null>(null);
  const panel = PANEL_PICTURE.find((p) => p.match.test(pathname)) || PANEL_PICTURE[PANEL_PICTURE.length - 1];
  const fallback = useMemo(() => resolveAuthPicture(items, pathname).fallbackSrc, [items, pathname]);
  const src = failed === panel.src ? fallback : panel.src;

  const back = () => (window.history.length > 1 ? navigate(-1) : navigate('/'));

  return (
    <div className="min-h-[100svh] w-full bg-[var(--bg)] text-ink-900 md:grid md:grid-cols-[minmax(0,1fr)_minmax(25rem,1fr)] xl:grid-cols-[minmax(0,1.25fr)_minmax(30rem,1fr)]">
      <aside aria-label="A house designed with ArchiCraft" className="relative h-[13.5rem] overflow-hidden bg-[var(--surface-2)] md:sticky md:top-0 md:h-[100svh]">
        <motion.img
          key={src}
          src={src}
          alt={panel.line1}
          width={1200}
          height={1300}
          onError={() => setFailed(panel.src)}
          initial={reduced ? false : { opacity: 0, scale: 1.03 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.6, ease: [0.16, 1, 0.3, 1] }}
          className="absolute inset-0 h-full w-full object-cover object-[50%_62%]"
        />
        <div aria-hidden="true" className="absolute inset-x-0 bottom-0 h-2/5 bg-gradient-to-t from-[#0C1115]/85 to-transparent" />
        <div className="absolute inset-x-4 bottom-4 text-white md:inset-x-8 md:bottom-8">
          <p className="text-sm font-semibold md:text-lg">{panel.line1}</p>
          <p className="text-sm text-white/80">{panel.line2}</p>
        </div>
      </aside>

      <div className="flex min-h-[calc(100svh-13.5rem)] flex-col px-5 pb-10 pt-5 sm:px-10 md:min-h-[100svh] md:pt-6 lg:px-16">
        <div className="flex items-center justify-between">
          <Link to="/" aria-label="ArchiCraft home" className="rounded-[8px] py-1 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent">
            <ArchiCraftLogo />
          </Link>
          <button
            type="button"
            onClick={back}
            aria-label="Go back"
            className="inline-flex min-h-11 cursor-pointer items-center gap-2 rounded-[8px] px-3 text-sm font-medium text-[var(--text-2)] transition-colors hover:text-ink-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" /> Back
          </button>
        </div>
        <main className="mx-auto w-full max-w-[27rem] pt-8 md:my-auto md:py-10">
          <motion.div key={pathname} initial={reduced ? false : { opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.25 }}>
            <Outlet />
          </motion.div>
        </main>
      </div>
    </div>
  );
};
