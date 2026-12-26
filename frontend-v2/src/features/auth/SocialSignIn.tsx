import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../../auth/useAuth';
import { authService } from '../../auth/authService';
import { secureFetch } from '../../services/csrf';
import { getRoleHomeRoute } from '../../auth/permissions';
import { Button, Card } from '../../design-system';
import { Home, Compass, HardHat, CheckCircle2 } from 'lucide-react';

type Provider = { id: 'google' | 'github' | 'facebook' | string; label: string };

let cached: Provider[] | null = null;

/** The sign-in options the server has set up (Google / GitHub / Facebook), loaded once. */
export function useSocialProviders(): Provider[] {
  const [list, setList] = useState<Provider[]>(cached || []);
  useEffect(() => {
    if (cached) return;
    let alive = true;
    fetch('/api/auth/oauth/providers', { headers: { Accept: 'application/json' } })
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        cached = Array.isArray(d?.providers) ? d.providers : [];
        if (alive) setList(cached as Provider[]);
      })
      .catch(() => {});
    return () => {
      alive = false;
    };
  }, []);
  return list;
}

/** Each provider's own logo, in its own colours. */
function ProviderLogo({ id }: { id: string }) {
  if (id === 'google') {
    return (
      <svg width="18" height="18" viewBox="0 0 48 48" aria-hidden="true">
        <path fill="#FFC107" d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.1 7.9 3l5.7-5.7C34.1 6.1 29.3 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.4-.4-3.5z" />
        <path fill="#FF3D00" d="M6.3 14.7l6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.8 1.1 7.9 3l5.7-5.7C34.1 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z" />
        <path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-7.9l-6.5 5C9.5 39.6 16.2 44 24 44z" />
        <path fill="#1976D2" d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C37 39.2 44 34 44 24c0-1.3-.1-2.4-.4-3.5z" />
      </svg>
    );
  }
  if (id === 'github') {
    return (
      <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" fill="currentColor">
        <path d="M12 .5C5.7.5.5 5.7.5 12c0 5.1 3.3 9.4 7.9 10.9.6.1.8-.3.8-.6v-2.1c-3.2.7-3.9-1.5-3.9-1.5-.5-1.3-1.3-1.7-1.3-1.7-1.1-.7.1-.7.1-.7 1.2.1 1.8 1.2 1.8 1.2 1 1.8 2.8 1.3 3.5 1 .1-.8.4-1.3.7-1.6-2.6-.3-5.3-1.3-5.3-5.7 0-1.3.5-2.3 1.2-3.1-.1-.3-.5-1.5.1-3.1 0 0 1-.3 3.2 1.2a11 11 0 0 1 5.8 0C17.3 4.4 18.3 4.7 18.3 4.7c.6 1.6.2 2.8.1 3.1.8.8 1.2 1.8 1.2 3.1 0 4.4-2.7 5.4-5.3 5.7.4.4.8 1.1.8 2.2v3.3c0 .3.2.7.8.6A11.5 11.5 0 0 0 23.5 12C23.5 5.7 18.3.5 12 .5z" />
      </svg>
    );
  }
  if (id === 'facebook') {
    return (
      <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">
        <path fill="#1877F2" d="M24 12a12 12 0 1 0-13.9 11.9v-8.4H7.1V12h3V9.4c0-3 1.8-4.7 4.5-4.7 1.3 0 2.7.2 2.7.2v3h-1.5c-1.5 0-2 .9-2 1.9V12h3.4l-.5 3.5h-2.9v8.4A12 12 0 0 0 24 12z" />
      </svg>
    );
  }
  return null;
}

/**
 * "Continue with Google / GitHub / Facebook". Shows nothing until the server has at least one of them set up.
 * On the sign-up page the chosen account type is passed on, so a new account gets that role.
 */
export const SocialSignIn: React.FC<{
  role?: string;
  returnTo?: string | null;
  dividerLabel?: string;
  dividerPosition?: 'top' | 'bottom';
}> = ({ role, returnTo, dividerLabel = 'or', dividerPosition = 'top' }) => {
  const providers = useSocialProviders();
  const [going, setGoing] = useState<string | null>(null);
  if (!providers.length) return null;

  const go = (id: string) => {
    setGoing(id);
    const q = new URLSearchParams({ provider: id });
    if (role) q.set('role', role);
    if (returnTo) q.set('returnTo', returnTo);
    window.location.assign(`/api/auth/oauth/start?${q.toString()}`);
  };

  const primaryTwo = providers.filter((p) => p.id === 'google' || p.id === 'github');
  const others = providers.filter((p) => p.id !== 'google' && p.id !== 'github');
  const topRow = primaryTwo.length > 0 ? primaryTwo : providers;

  const renderBtn = (p: Provider, compact: boolean) => (
    <button
      key={p.id}
      type="button"
      disabled={going !== null}
      onClick={() => go(p.id)}
      aria-label={`Continue with ${p.label}`}
      className="h-12 w-full inline-flex items-center justify-center gap-2.5 rounded-full border border-[#2B353C] bg-transparent text-sm font-medium text-white transition-[background-color,border-color,transform] duration-150 hover:bg-white/5 hover:border-[#C2E76B]/60 active:scale-[0.985] disabled:opacity-60 disabled:cursor-wait cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C2E76B] focus-visible:ring-offset-2 focus-visible:ring-offset-[#131A1F]"
    >
      <ProviderLogo id={p.id} />
      <span>{going === p.id ? `Opening ${p.label}…` : compact ? p.label : `Continue with ${p.label}`}</span>
    </button>
  );

  const divider = (
    <div className="flex items-center gap-3 text-xs text-[var(--muted)]" aria-hidden="true">
      <span className="h-px flex-1 bg-[#2B353C]" />
      <span>{dividerLabel}</span>
      <span className="h-px flex-1 bg-[#2B353C]" />
    </div>
  );

  return (
    <div className="space-y-3">
      {dividerPosition === 'top' && divider}
      <div className={`grid gap-2.5 ${topRow.length >= 2 ? 'grid-cols-2' : 'grid-cols-1'}`}>
        {topRow.map((p) => renderBtn(p, topRow.length >= 2))}
      </div>
      {others.length > 0 && (
        <div className="grid grid-cols-1 gap-2">
          {others.map((p) => renderBtn(p, false))}
        </div>
      )}
      {dividerPosition === 'bottom' && divider}
    </div>
  );
};

const ACCOUNT_TYPES: Array<{ id: string; label: string; desc: string; icon: React.ElementType }> = [
  { id: 'homeowner', label: 'Homeowner', desc: 'Design your home, see it in 3D and estimate the cost in PKR.', icon: Home },
  { id: 'architect', label: 'Architect', desc: 'Review client designs and offer your services.', icon: Compass },
  { id: 'contractor', label: 'Contractor / Builder', desc: 'See approved drawings, BOQs and client designs.', icon: HardHat },
];

/** /auth/choose-account: first sign-in with Google / GitHub from the login page. Nothing is created until a type is picked. */
export const ChooseAccountPage: React.FC = () => {
  const navigate = useNavigate();
  const { refreshMe } = useAuth();
  const [pending] = useState(() => new URLSearchParams(window.location.hash.replace(/^#/, '')).get('pending') || '');
  const [returnTo] = useState(() => new URLSearchParams(window.location.hash.replace(/^#/, '')).get('returnTo') || '');
  const [info, setInfo] = useState<{ provider: string; email: string; name: string; roles: string[] } | null>(null);
  const [role, setRole] = useState('homeowner');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    window.history.replaceState(null, '', window.location.pathname);
    if (!pending) {
      setError('This sign-in has expired. Please try again.');
      return;
    }
    secureFetch('/api/auth/oauth/pending', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({ pending }),
    })
      .then(async (r) => {
        const d = await r.json().catch(() => ({}));
        if (!r.ok) throw new Error(d?.error || 'This sign-in has expired. Please try again.');
        setInfo(d);
        if (Array.isArray(d.roles) && d.roles.length && !d.roles.includes('homeowner')) setRole(d.roles[0]);
      })
      .catch((e: any) => setError(e?.message || 'This sign-in has expired. Please try again.'));
  }, [pending]);

  const finish = async () => {
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      const r = await secureFetch('/api/auth/oauth/complete', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify({ pending, role }),
      });
      const d = await r.json().catch(() => ({}));
      if (!r.ok || !d?.user) throw new Error(d?.error || 'Could not create your account.');
      // the server set the HttpOnly session cookie; read the account back from it
      const me = await authService.fetchMe();
      if (!me) throw new Error('Could not open your account.');
      await refreshMe();
      const home = getRoleHomeRoute(me.user.role);
      navigate(returnTo && returnTo.startsWith(home) ? returnTo : home, { replace: true });
    } catch (e: any) {
      setError(e?.message || 'Could not create your account.');
      setBusy(false);
    }
  };

  const types = ACCOUNT_TYPES.filter((t) => !info || info.roles.includes(t.id));

  return (
    <Card padding="lg" className="space-y-5 animate-fade-rise">
      <div className="space-y-1.5">
        <h1 className="font-display text-4xl text-ink-900 leading-[1.05]">One last step</h1>
        <p className="text-xs text-slate-500">
          {info
            ? `You're signing up with ${info.provider} as ${info.email}. How will you use ArchiCraft?`
            : 'How will you use ArchiCraft?'}
        </p>
      </div>
      {error && (
        <div role="alert" className="p-3 rounded-[6px] bg-red-50 border border-red-200 text-xs text-danger font-medium space-y-2">
          <p>{error}</p>
          <a href="/login" className="inline-flex items-center min-h-6 font-semibold underline">Back to sign in</a>
        </div>
      )}
      {!error && (
        <>
          <div role="radiogroup" aria-label="Account type" className="grid gap-2.5">
            {types.map((t) => {
              const Icon = t.icon;
              const selected = role === t.id;
              return (
                <button
                  key={t.id}
                  type="button"
                  role="radio"
                  aria-checked={selected}
                  onClick={() => setRole(t.id)}
                  disabled={!info}
                  className={`p-3.5 rounded-[10px] border text-left transition-colors cursor-pointer flex items-start gap-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent ${
                    selected ? 'border-accent bg-accent-soft/50' : 'border-line bg-surface hover:bg-paper'
                  }`}
                >
                  <Icon className={`h-4 w-4 mt-0.5 shrink-0 ${selected ? 'text-accent' : 'text-ink-700'}`} />
                  <div className="flex-1">
                    <p className="text-xs font-bold text-ink-900">{t.label}</p>
                    <p className="text-[11px] text-slate-500">{t.desc}</p>
                  </div>
                  {selected && <CheckCircle2 className="h-4 w-4 text-accent shrink-0" aria-hidden="true" />}
                </button>
              );
            })}
          </div>
          <Button variant="primary" className="w-full" loading={busy} disabled={!info} onClick={() => void finish()}>
            Create my {ACCOUNT_TYPES.find((t) => t.id === role)?.label.split(' ')[0] || ''} account
          </Button>
          <p className="text-[11px] text-center text-slate-500">
            Architects and contractors can then get verified to appear in the Marketplace.
          </p>
        </>
      )}
    </Card>
  );
};

/** /auth/callback: the server sends the person here after Google / GitHub / Facebook, with the session already
 * set as an HttpOnly cookie (#signed_in=1). No token ever appears in the address bar. */
export const OAuthCallbackPage: React.FC = () => {
  const navigate = useNavigate();
  const { refreshMe } = useAuth();
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const params = new URLSearchParams(window.location.hash.replace(/^#/, ''));
    const signedIn = params.get('signed_in') === '1';
    const returnTo = params.get('returnTo');
    window.history.replaceState(null, '', window.location.pathname);
    if (!signedIn) {
      navigate('/login?oauth_error=' + encodeURIComponent('Sign-in did not finish. Please try again.'), { replace: true });
      return;
    }
    authService
      .fetchMe()
      .then(async (res) => {
        if (!res) throw new Error('Could not open your account.');
        await refreshMe();
        const home = getRoleHomeRoute(res.user.role);
        const target = returnTo && returnTo.startsWith(home) ? returnTo : home;
        navigate(target, { replace: true });
      })
      .catch((e: any) => {
        authService.clearSession();
        setError(e?.message || 'Could not open your account.');
      });
  }, [navigate, refreshMe]);

  return (
    <Card padding="lg" className="space-y-3 text-center">
      {error ? (
        <>
          <p role="alert" className="text-sm text-danger font-medium">{error}</p>
          <a href="/login" className="inline-flex items-center min-h-6 text-xs text-ink-900 underline underline-offset-4 decoration-[var(--muted)] hover:decoration-[var(--text)]">Back to sign in</a>
        </>
      ) : (
        <p role="status" className="text-sm text-slate-600">Signing you in…</p>
      )}
    </Card>
  );
};
