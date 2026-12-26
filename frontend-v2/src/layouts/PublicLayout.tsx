import React from 'react';
import { BILLING_ENABLED } from '../config/billing';
import { Link, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '../auth/useAuth';
import { getRoleHomeRoute } from '../auth/permissions';
import { useTheme } from '../design-system';
import CardNav, { type CardNavItem } from '../components/reactbits/CardNav/CardNav';

// Website 1 (Night Studio) public shell. The previous version is kept in _backup_web1/phase1/.

const CURRENT_YEAR = new Date().getFullYear();

const CARD_NAV_ITEMS: CardNavItem[] = [
  {
    label: 'Product',
    description: 'Floor plans, elevations, 3D and PKR cost.',
    links: [
      { label: 'Features', href: '/features' },
      { label: 'How it works', href: '/how-it-works' },
      { label: 'Design gallery', href: '/gallery' },
    ],
  },
  {
    label: 'For professionals',
    description: 'Verified architects, engineers and contractors.',
    links: [
      { label: 'Marketplace', href: '/marketplace' },
      { label: 'Get verified', href: '/professionals' },
    ],
  },
  {
    label: 'Help',
    description: 'Support and platform policies.',
    links: [
      { label: 'Help & support', href: '/support' },
      { label: 'Privacy', href: '/privacy' },
      { label: 'Terms', href: '/terms' },
    ],
  },
];

const RouterCardLink: React.FC<{ href?: string; children?: React.ReactNode } & Record<string, any>> = ({
  href = '/',
  children,
  ...rest
}) => (
  <Link to={href} {...rest}>
    {children}
  </Link>
);

const FOOTER_GROUPS = [
  {
    title: 'Product',
    links: [
      { label: 'Features', to: '/features' },
      { label: 'How it works', to: '/how-it-works' },
      { label: 'Gallery', to: '/gallery' },
      { label: 'Templates', to: '/templates' },
      ...(BILLING_ENABLED ? [{ label: 'Pricing', to: '/pricing' }] : []),
    ],
  },
  {
    title: 'People',
    links: [
      { label: 'For professionals', to: '/professionals' },
      { label: 'Find a professional', to: '/marketplace' },
    ],
  },
  {
    title: 'Company',
    links: [
      { label: 'About', to: '/about' },
      { label: 'Contact', to: '/contact' },
      { label: 'Support', to: '/support' },
    ],
  },
  {
    title: 'Legal',
    links: [
      { label: 'Terms', to: '/terms' },
      { label: 'Privacy', to: '/privacy' },
      { label: 'Refund', to: '/refund' },
      { label: 'Acceptable use', to: '/acceptable-use' },
    ],
  },
];

/** Mark + wordmark. `dark` is kept for older callers; the mark reads on both themes. */
export const ArchiCraftLogo: React.FC<{ dark?: boolean }> = () => (
  <span className="inline-flex items-center gap-2.5">
    <svg width="26" height="26" viewBox="0 0 28 28" fill="none" aria-hidden="true" className="shrink-0">
      <rect x="0.75" y="0.75" width="26.5" height="26.5" rx="6" stroke="var(--border)" strokeWidth="1.5" fill="var(--surface-1)" />
      <path d="M7 8h14v12H7V8Zm0 6h8m0-6v12m0-4h6" stroke="var(--accent)" strokeWidth="1.5" strokeLinecap="square" />
    </svg>
    <span className="text-[15px] font-medium tracking-tight text-ink-900">ArchiCraft</span>
  </span>
);

export const PublicLayout: React.FC = () => {
  const { isAuthenticated, user } = useAuth();
  const { resolved: themeMode } = useTheme();
  const location = useLocation();

  const ctaHref = isAuthenticated && user ? getRoleHomeRoute(user.role) : '/signup';
  const secondaryCta =
    isAuthenticated && user
      ? { label: 'Dashboard', href: getRoleHomeRoute(user.role) }
      : { label: 'Sign in', href: '/login' };

  return (
    <div className="min-h-screen flex flex-col bg-canvas text-ink-900">
      <a
        href="#main"
        className="fixed top-3 left-3 z-[60] inline-flex items-center min-h-11 px-4 rounded-[6px] bg-accent text-on-accent text-sm -translate-y-[200%] focus-visible:translate-y-0"
      >
        Skip to content
      </a>
      <header className="sticky top-0 z-40 px-4 sm:px-6 pt-3 pb-2 pointer-events-none">
        <div className="pointer-events-auto">
          <CardNav
            logo={<ArchiCraftLogo />}
            logoAlt="ArchiCraft home"
            logoHref="/"
            items={CARD_NAV_ITEMS}
            secondaryCta={secondaryCta}
            cta={{ label: 'Start designing', href: ctaHref }}
            theme={themeMode === 'light' ? 'light' : 'dark'}
            accentColor="#C2E76B"
            openOn="click"
            linkComponent={RouterCardLink}
            ariaLabel="Primary"
          />
        </div>
      </header>

      <main id="main" className="flex-1">
        <Outlet />
      </main>

      <footer className="border-t border-line">
        <div className="max-w-[1200px] mx-auto px-4 sm:px-6 py-14 grid grid-cols-2 md:grid-cols-6 gap-10">
          <div className="col-span-2 space-y-3">
            <ArchiCraftLogo />
            <p className="text-sm text-slate-500 leading-relaxed max-w-xs">House design for Pakistani plots. Your architect and engineer stamp the set before you build.</p>
          </div>
          {FOOTER_GROUPS.map((g) => (
            <div key={g.title} className="space-y-3">
              <p className="text-xs text-[var(--muted)]">{g.title}</p>
              <ul className="space-y-2">
                {g.links.map((l) => (
                  <li key={l.to}>
                    <Link to={l.to} className="inline-flex items-center min-h-6 whitespace-nowrap text-sm text-slate-500 hover:text-ink-900 transition-colors">
                      {l.label}
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
        <div className="border-t border-line">
          <div className="max-w-[1200px] mx-auto px-4 sm:px-6 py-5 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2 text-xs text-[var(--muted)]">
            <span>© {CURRENT_YEAR} ArchiCraft AI Studio</span>
            <span>Made in Pakistan</span>
          </div>
        </div>
      </footer>
    </div>
  );
};
