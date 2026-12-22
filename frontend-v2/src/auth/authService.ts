import { User, UserRole } from '../types';
import {
  isNetworkError,
  isUnreachableStatus,
  reportServerOffline,
  reportServerOnline,
  SERVER_UNREACHABLE_MESSAGE,
} from '../services/serverStatus';
import { secureFetch } from '../services/csrf';

// Website 1, Phase 2: the session is an HttpOnly cookie set by the server. Nothing about the session is kept in
// localStorage; the signed-in user lives in memory and is re-read from /api/auth/me on every page load.
const LEGACY_KEYS = ['archicraft_v2_token', 'archicraft_v2_user'];
try {
  for (const k of LEGACY_KEYS) localStorage.removeItem(k);
} catch {
  // storage blocked: nothing to clean up
}

/** Thrown by login() when the account has two-step sign-in: ask for the code, then call verifyTwoFactor(). */
export class TwoFactorRequiredError extends Error {
  challenge: string;
  constructor(challenge: string) {
    super('Enter the 6-digit code from your authenticator app.');
    this.name = 'TwoFactorRequiredError';
    this.challenge = challenge;
  }
}

export class RateLimitError extends Error {
  retryAfterSeconds: number;
  constructor(message: string, retryAfterSeconds: number) {
    super(message);
    this.name = 'RateLimitError';
    this.retryAfterSeconds = Math.max(1, Math.round(retryAfterSeconds));
  }
}

let memoryUser: User | null = null;
let onUnauthorizedHandler: (() => void) | null = null;

export function normalizeRole(rawRole: string | undefined | null): UserRole {
  if (rawRole === 'homeowner' || rawRole === 'customer') return 'customer';
  if (rawRole === 'architect') return 'architect';
  if (rawRole === 'contractor') return 'contractor';
  if (rawRole === 'provider') return 'provider';
  if (rawRole === 'admin') return 'admin';
  return 'customer';
}

export function toBackendRole(role: UserRole): 'homeowner' | 'architect' | 'contractor' {
  if (role === 'architect') return 'architect';
  if (role === 'contractor') return 'contractor';
  return 'homeowner';
}

function mapBackendUser(raw: any): User {
  return {
    id: String(raw?.id ?? ''),
    name: String(raw?.name ?? ''),
    email: String(raw?.email ?? ''),
    phone: String(raw?.phone ?? ''),
    role: normalizeRole(raw?.role),
    status: 'active',
    verified: true,
    emailVerified: raw?.email_verified === undefined ? undefined : Boolean(raw.email_verified),
    twoFactorSession: raw?.session_mfa === undefined ? undefined : Boolean(raw.session_mfa),
    scopes: Array.isArray(raw?.scopes) ? raw.scopes.map(String) : undefined,
    createdAt: raw?.created_at || new Date().toISOString().split('T')[0],
  };
}

export interface SignUpInput {
  name: string;
  email: string;
  password: string;
  role: Exclude<UserRole, 'admin'>;
  terms_accepted?: boolean;
  /** bot check (components/security/HumanCheck) */
  captcha_token?: string;
  company_website?: string;
}

export interface AuthMeResult {
  user: User;
  designs_today?: number;
  daily_limit?: number;
  plan?: UserPlan;
}

/** The signed-in user's plan and what it unlocks (store/plans.py). */
export interface UserPlan {
  code: string;
  name: string;
  features: { dxf: boolean; clean_pdf: boolean; pro_badge: boolean };
}

export const authService = {
  setUnauthorizedHandler(fn: (() => void) | null) {
    onUnauthorizedHandler = fn;
  },

  triggerUnauthorized() {
    this.clearSession();
    if (onUnauthorizedHandler) {
      onUnauthorizedHandler();
    } else if (typeof window !== 'undefined' && !window.location.pathname.startsWith('/login')) {
      const returnTo = encodeURIComponent(window.location.pathname + window.location.search);
      window.location.assign(`/login?returnTo=${returnTo}`);
    }
  },

  /** Kept for older callers: the browser never holds a session token any more. */
  getToken(): string | null {
    return null;
  },

  getCurrentUser(): User | null {
    return memoryUser;
  },

  /** Remember the signed-in user in memory (the session itself is the HttpOnly cookie). */
  setCurrentUser(user: User | null) {
    memoryUser = user;
  },

  clearSession() {
    memoryUser = null;
  },

  async login(email: string, password: string): Promise<User> {
    let res: Response;
    try {
      res = await secureFetch('/api/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify({ email: email.trim(), password }),
      });
    } catch (err) {
      if (isNetworkError(err)) {
        reportServerOffline();
        throw new Error(SERVER_UNREACHABLE_MESSAGE);
      }
      throw err;
    }
    if (isUnreachableStatus(res.status)) {
      reportServerOffline();
      throw new Error(SERVER_UNREACHABLE_MESSAGE);
    }
    reportServerOnline();
    const data = await res.json().catch(() => ({}));
    if (res.status === 429 || data?.rate_limited) {
      const retryAfter = Number(data?.retry_after) || 60;
      const mins = Math.max(1, Math.ceil(retryAfter / 60));
      throw new RateLimitError(
        data?.error || `Too many attempts. Try again in ${mins} minute${mins === 1 ? '' : 's'}.`,
        retryAfter
      );
    }
    if (res.ok && data?.two_factor_required && data?.challenge) {
      throw new TwoFactorRequiredError(String(data.challenge));
    }
    if (!res.ok || !data?.user) {
      throw new Error(data?.error || 'Email or password is incorrect.');
    }
    const user = mapBackendUser(data.user);
    this.setCurrentUser(user);
    return user;
  },

  /** Second step of a two-step sign-in. */
  async verifyTwoFactor(challenge: string, code: string): Promise<User> {
    const res = await secureFetch('/api/auth/2fa/verify', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({ challenge, code: code.replace(/\s/g, '') }),
    });
    const data = await res.json().catch(() => ({}));
    if (res.status === 429 || data?.rate_limited) {
      throw new RateLimitError(data?.error || 'Too many attempts.', Number(data?.retry_after) || 60);
    }
    if (!res.ok || !data?.user) {
      throw new Error(data?.error || 'That code is not right. Please try again.');
    }
    const user = mapBackendUser(data.user);
    this.setCurrentUser(user);
    return user;
  },

  async register(input: SignUpInput): Promise<User> {
    let res: Response;
    try {
      res = await secureFetch('/api/auth/register', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify({
          email: input.email.trim(),
          password: input.password,
          name: input.name.trim(),
          role: toBackendRole(input.role),
          terms_accepted: Boolean(input.terms_accepted),
          captcha_token: input.captcha_token,
          company_website: input.company_website,
        }),
      });
    } catch (err) {
      if (isNetworkError(err)) {
        reportServerOffline();
        throw new Error(SERVER_UNREACHABLE_MESSAGE);
      }
      throw err;
    }
    if (isUnreachableStatus(res.status)) {
      reportServerOffline();
      throw new Error(SERVER_UNREACHABLE_MESSAGE);
    }
    reportServerOnline();
    const data = await res.json().catch(() => ({}));
    if (res.status === 429 || data?.rate_limited) {
      const retryAfter = Number(data?.retry_after) || 60;
      const mins = Math.max(1, Math.ceil(retryAfter / 60));
      throw new RateLimitError(
        data?.error || `Too many attempts. Try again in ${mins} minute${mins === 1 ? '' : 's'}.`,
        retryAfter
      );
    }
    if (!res.ok || !data?.user) {
      throw new Error(data?.error || 'Registration failed. Please try again.');
    }
    const user = mapBackendUser(data.user);
    this.setCurrentUser(user);
    return user;
  },

  async fetchMe(): Promise<AuthMeResult | null> {
    const res = await fetch('/api/auth/me', {
      method: 'GET',
      credentials: 'same-origin',
      headers: { Accept: 'application/json' },
    });
    if (res.status === 401) {
      this.clearSession();
      return null;
    }
    const data = await res.json().catch(() => ({}));
    if (!res.ok || !data?.user) return null;
    const user = mapBackendUser(data.user);
    this.setCurrentUser(user);
    return {
      user,
      designs_today: data.designs_today,
      daily_limit: data.daily_limit,
      plan: data.plan,
    };
  },

  async logout(): Promise<void> {
    this.clearSession();
    try {
      await secureFetch('/api/auth/logout', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
    } catch {
      // ignore network errors on logout
    }
  },

  /** Ends every session of this account, on every device. */
  async logoutEverywhere(): Promise<number> {
    const res = await secureFetch('/api/auth/logout-all', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: '{}',
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data?.error || 'Could not sign out your other devices.');
    this.clearSession();
    return Number(data?.sessions_ended) || 0;
  },
};
