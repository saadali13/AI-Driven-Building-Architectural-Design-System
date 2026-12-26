import React, { useEffect, useId, useMemo, useRef, useState } from 'react';
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom';
import { motion, useReducedMotion } from 'motion/react';
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Check,
  CheckCircle2,
  Compass,
  Eye,
  EyeOff,
  HardHat,
  Home,
  LifeBuoy,
  Loader2,
  Mail,
} from 'lucide-react';
import { Badge, Button, Stepper, useTheme } from '../../design-system';
import CodeSlots from '../../components/reactbits/CodeSlots/CodeSlots';
import PixelCard from '../../components/reactbits/PixelCard/PixelCard';
import { useAuth } from '../../auth/useAuth';
import { RateLimitError, TwoFactorRequiredError, toBackendRole } from '../../auth/authService';
import { secureFetch } from '../../services/csrf';
import { getRoleHomeRoute, ROLE_LABELS } from '../../auth/permissions';
import { usePublicConfig } from '../../services/publicConfig';
import { SERVER_UNREACHABLE_MESSAGE } from '../../services/serverStatus';
import { User, UserRole } from '../../types';
import { SocialSignIn } from './SocialSignIn';
import { normalizeEmail } from '../../utils/postel';
import { HumanCheck, HumanCheckFields } from '../../components/security/HumanCheck';

function isRouteAllowedForRole(path: string, role: UserRole): boolean {
  const prefix = getRoleHomeRoute(role);
  return path.startsWith(prefix);
}

const COMMON_PASSWORDS = new Set([
  'password',
  'password1',
  'password123',
  '12345678',
  '123456789',
  '1234567890',
  'qwerty123',
  'admin123',
  'welcome1',
  'letmein1',
  'iloveyou',
  'pakistan1',
  'archicraft',
]);

export interface PasswordStrengthResult {
  level: 'weak' | 'ok' | 'strong';
  label: 'Weak' | 'Ok' | 'Strong';
  score: 0 | 1 | 2 | 3;
  color: string;
  rules: {
    minLength: boolean;
    hasNumber: boolean;
    notCommon: boolean;
  };
}

export function evaluatePasswordStrength(pw: string, minLength = 8): PasswordStrengthResult {
  const minOk = pw.length >= minLength;
  const hasNumber = /\d/.test(pw);
  const notCommon = pw.length > 0 && !COMMON_PASSWORDS.has(pw.trim().toLowerCase());
  const passed = [minOk, hasNumber, notCommon].filter(Boolean).length;

  if (!pw) {
    return {
      level: 'weak',
      label: 'Weak',
      score: 0,
      color: 'bg-[#2B353C]',
      rules: { minLength: false, hasNumber: false, notCommon: false },
    };
  }
  if (passed <= 1 || !notCommon || !minOk) {
    return {
      level: 'weak',
      label: 'Weak',
      score: 1,
      color: 'bg-[var(--danger)]',
      rules: { minLength: minOk, hasNumber, notCommon },
    };
  }
  if (passed === 2 || (pw.length < 10 && !/[A-Z]/.test(pw) && !/[^A-Za-z0-9]/.test(pw))) {
    return {
      level: 'ok',
      label: 'Ok',
      score: 2,
      color: 'bg-amber-500',
      rules: { minLength: minOk, hasNumber, notCommon },
    };
  }
  return {
    level: 'strong',
    label: 'Strong',
    score: 3,
    color: 'bg-[#C2E76B]',
    rules: { minLength: minOk, hasNumber, notCommon },
  };
}

interface PillInputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  labelRight?: React.ReactNode;
  error?: string;
  rightAdornment?: React.ReactNode;
}

const PillInput: React.FC<PillInputProps> = ({
  label,
  labelRight,
  error,
  rightAdornment,
  id,
  className = '',
  ...rest
}) => {
  const autoId = useId();
  const inputId = id || autoId;
  const errorId = `${inputId}-error`;

  return (
    <div className="space-y-1.5">
      {(label || labelRight) && (
        <div className="flex items-center justify-between gap-2">
          {label && (
            <label htmlFor={inputId} className="block text-sm font-medium text-[var(--ink)]">
              {label}
              {rest.required && <span className="text-[var(--danger)] ml-0.5" aria-hidden="true">*</span>}
            </label>
          )}
          {labelRight}
        </div>
      )}
      <div className="relative">
        <input
          id={inputId}
          aria-invalid={!!error || undefined}
          aria-describedby={error ? errorId : undefined}
          className={`h-12 w-full rounded-[10px] border bg-[var(--surface-1)] px-4 text-base text-ink-900 placeholder:text-[var(--muted)] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C2E76B] focus-visible:border-[#C2E76B] disabled:opacity-60 ${
            error ? 'border-[var(--danger)] focus-visible:ring-[var(--danger)]' : 'border-[#2B353C]'
          } ${rightAdornment ? 'pr-12' : ''} ${className}`}
          {...rest}
        />
        {rightAdornment && (
          <div className="absolute inset-y-0 right-3 flex items-center">{rightAdornment}</div>
        )}
      </div>
      {error && (
        <p id={errorId} role="alert" className="px-2 text-xs text-red-300 font-medium">
          {error}
        </p>
      )}
    </div>
  );
};

const PillSubmitButton: React.FC<{
  loading?: boolean;
  disabled?: boolean;
  children: React.ReactNode;
}> = ({ loading, disabled, children }) => (
  <button
    type="submit"
    disabled={disabled || loading}
    className="h-12 w-full rounded-[10px] bg-[#C2E76B] text-[#0C1115] hover:bg-[#D0F07F] font-semibold text-sm inline-flex items-center justify-center gap-2 transition-[background-color,transform] duration-150 active:scale-[0.99] disabled:opacity-60 disabled:cursor-not-allowed cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C2E76B] focus-visible:ring-offset-2 focus-visible:ring-offset-[#131A1F]"
  >
    {loading ? (
      <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
    ) : null}
    <span>{children}</span>
    {!loading && <ArrowRight className="h-4 w-4" aria-hidden="true" />}
  </button>
);

export const TwoFactorCodeBoxes: React.FC<{
  value: string;
  onChange: (next: string) => void;
  disabled?: boolean;
}> = ({ value, onChange, disabled }) => {
  const inputRefs = useRef<Array<HTMLInputElement | null>>([]);
  const digits = Array.from({ length: 6 }, (_, i) => value[i] || '');

  const setDigitAt = (index: number, char: string) => {
    const clean = char.replace(/\D/g, '');
    const arr = [...digits];
    if (!clean) {
      arr[index] = '';
      onChange(arr.join(''));
      return;
    }
    if (clean.length > 1) {
      for (let offset = 0; offset < 6 && offset < clean.length; offset++) {
        arr[offset] = clean[offset];
      }
      onChange(arr.join('').slice(0, 6));
      const focusIdx = Math.min(5, clean.length - 1);
      inputRefs.current[focusIdx]?.focus();
      return;
    }
    arr[index] = clean;
    onChange(arr.join(''));
    if (index < 5) {
      inputRefs.current[index + 1]?.focus();
    }
  };

  const handlePaste = (e: React.ClipboardEvent<HTMLInputElement>) => {
    const pasted = e.clipboardData.getData('text').replace(/\D/g, '').slice(0, 6);
    if (!pasted) return;
    e.preventDefault();
    onChange(pasted);
    const focusIdx = Math.min(5, Math.max(0, pasted.length - 1));
    inputRefs.current[focusIdx]?.focus();
  };

  const handleKeyDown = (index: number, e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Backspace' && !digits[index] && index > 0) {
      inputRefs.current[index - 1]?.focus();
    } else if (e.key === 'ArrowLeft' && index > 0) {
      inputRefs.current[index - 1]?.focus();
    } else if (e.key === 'ArrowRight' && index < 5) {
      inputRefs.current[index + 1]?.focus();
    }
  };

  return (
    <fieldset className="space-y-2">
      <legend className="block text-xs font-medium text-[var(--ink)]">6-digit authenticator code</legend>
      <div className="flex items-center justify-between gap-2">
        {digits.map((d, idx) => (
          <input
            key={idx}
            ref={(el) => {
              inputRefs.current[idx] = el;
            }}
            type="text"
            inputMode="numeric"
            autoComplete={idx === 0 ? 'one-time-code' : 'off'}
            maxLength={6}
            disabled={disabled}
            aria-label={`Digit ${idx + 1}`}
            value={d}
            onChange={(e) => setDigitAt(idx, e.target.value)}
            onPaste={handlePaste}
            onKeyDown={(e) => handleKeyDown(idx, e)}
            autoFocus={idx === 0}
            className="h-12 w-12 rounded-full border border-[#2B353C] bg-[#0C1115] text-center font-mono text-base font-semibold text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C2E76B] focus-visible:border-[#C2E76B]"
          />
        ))}
      </div>
    </fieldset>
  );
};

export const LoginPage: React.FC = () => {
  const { login, verifyTwoFactor } = useAuth();
  const publicConfig = usePublicConfig();
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams] = useSearchParams();
  const returnTo = searchParams.get('returnTo');
  const sessionEnded =
    Boolean((location.state as { sessionEnded?: boolean } | null)?.sessionEnded) ||
    searchParams.get('reason') === 'session_ended';
  const loginNotice = (location.state as { notice?: string } | null)?.notice;

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [rememberMe, setRememberMe] = useState(true);
  const [showPassword, setShowPassword] = useState(false);
  const [capsLockOn, setCapsLockOn] = useState(false);
  const [error, setError] = useState<string | null>(() => searchParams.get('oauth_error'));
  const [emailError, setEmailError] = useState<string | undefined>(undefined);
  const [passwordError, setPasswordError] = useState<string | undefined>(undefined);
  const [loading, setLoading] = useState(false);
  const [rateLimitSeconds, setRateLimitSeconds] = useState(0);
  const [challenge, setChallenge] = useState<string | null>(() =>
    new URLSearchParams(window.location.hash.replace(/^#/, '')).get('mfa')
  );
  const [code, setCode] = useState('');
  const [codeStatus, setCodeStatus] = useState<'idle' | 'error' | 'success'>('idle');
  const [resendTimer, setResendTimer] = useState(24);

  useEffect(() => {
    if (window.location.hash.includes('mfa=')) {
      window.history.replaceState(null, '', window.location.pathname + window.location.search);
    }
  }, []);

  useEffect(() => {
    if (!challenge || resendTimer <= 0) return;
    const id = window.setInterval(() => setResendTimer((s) => (s <= 1 ? 0 : s - 1)), 1000);
    return () => window.clearInterval(id);
  }, [challenge, resendTimer]);

  const goHome = (role: Parameters<typeof getRoleHomeRoute>[0]) => {
    if (returnTo && isRouteAllowedForRole(decodeURIComponent(returnTo), role)) {
      navigate(decodeURIComponent(returnTo), { replace: true });
    } else {
      navigate(getRoleHomeRoute(role), { replace: true });
    }
  };

  const runVerifyCode = async (rawCode: string) => {
    if (loading || !challenge) return;
    setError(null);
    const clean = rawCode.replace(/\s/g, '');
    if (!/^\d{6}$/.test(clean)) {
      setCodeStatus('error');
      setError('Enter the 6-digit code from your authenticator app.');
      return;
    }
    setLoading(true);
    try {
      const loggedIn = await verifyTwoFactor(challenge, clean);
      setCodeStatus('success');
      goHome(loggedIn.role);
    } catch (err: any) {
      setCodeStatus('error');
      if (err instanceof RateLimitError) setRateLimitSeconds(err.retryAfterSeconds);
      setError(err?.message || 'That code is not right. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  const submitCode = async (e: React.FormEvent) => {
    e.preventDefault();
    await runVerifyCode(code);
  };

  useEffect(() => {
    if (rateLimitSeconds <= 0) return;
    const id = window.setInterval(() => {
      setRateLimitSeconds((s) => (s <= 1 ? 0 : s - 1));
    }, 1000);
    return () => window.clearInterval(id);
  }, [rateLimitSeconds]);

  const submitLogin = async () => {
    if (loading || rateLimitSeconds > 0) return;
    setError(null);
    setEmailError(undefined);
    setPasswordError(undefined);

    const emailCheck = normalizeEmail(email);
    if (!emailCheck.ok) {
      const msg = emailCheck.error || 'Enter a valid email address.';
      setEmailError(msg);
      setError(msg);
      document.getElementById('login-email')?.focus();
      return;
    }
    if (!password) {
      const msg = 'Password is required.';
      setPasswordError(msg);
      setError(msg);
      document.getElementById('login-password')?.focus();
      return;
    }

    setLoading(true);
    try {
      const loggedIn = await login(emailCheck.value || email.trim().toLowerCase(), password);
      if (!rememberMe) {
        try {
          sessionStorage.setItem('archicraft_v2_session_only', '1');
        } catch {
          // ignore
        }
      }
      goHome(loggedIn.role);
    } catch (err: any) {
      if (err instanceof TwoFactorRequiredError) {
        setChallenge(err.challenge);
        setResendTimer(24);
        setPassword('');
        return;
      }
      if (err instanceof RateLimitError || (typeof err?.retryAfterSeconds === 'number' && err.retryAfterSeconds > 0)) {
        setRateLimitSeconds(Number(err.retryAfterSeconds) || 60);
      }
      const msg = err?.message || 'Email or password is incorrect.';
      setError(msg);
      setPasswordError(msg);
      document.getElementById('login-password')?.focus();
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    await submitLogin();
  };

  const handlePasswordKey = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (typeof e.getModifierState === 'function') {
      setCapsLockOn(e.getModifierState('CapsLock'));
    }
  };

  if (challenge) {
    return (
      <div className="space-y-5">
        <div className="space-y-1.5">
          <h1 className="text-[1.9rem] sm:text-[2.25rem] font-semibold tracking-[-0.02em] text-ink-900 leading-[1.1]">Verification code</h1>
          <p className="text-sm text-[var(--muted)]">
            Enter or paste the 6-digit code from your authenticator app.
          </p>
        </div>

        <div aria-live="polite">
          {(error || rateLimitSeconds > 0) && (
            <div role="alert" className="p-3 rounded-[14px] bg-red-950/50 border border-[var(--danger)]/60 text-xs text-red-200 font-medium">
              {rateLimitSeconds > 0 ? `Too many attempts. Try again in ${rateLimitSeconds}s.` : error}
            </div>
          )}
        </div>

        <form className="space-y-4" onSubmit={submitCode} noValidate>
          <div className="flex justify-center">
            <CodeSlots
              length={6}
              autoFocus
              value={code}
              status={codeStatus}
              disabled={loading}
              ariaLabel="6-digit authenticator code"
              onChange={(next) => {
                setCode(next);
                if (codeStatus !== 'idle') setCodeStatus('idle');
              }}
              onComplete={(full) => {
                void runVerifyCode(full);
              }}
            />
          </div>
          <div className="flex justify-end">
            <span className="text-xs font-mono text-[var(--muted)]">
              Resend code in 00:{String(resendTimer).padStart(2, '0')}
            </span>
          </div>
          <PillSubmitButton loading={loading} disabled={rateLimitSeconds > 0}>
            Verify and log in
          </PillSubmitButton>
        </form>

        <button
          type="button"
          className="inline-flex items-center min-h-8 text-xs font-semibold underline text-[var(--muted)] hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C2E76B] rounded"
          onClick={() => {
            setChallenge(null);
            setCode('');
            setError(null);
          }}
        >
          Back to log in
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <div className="space-y-1.5">
        <h1 className="text-[1.9rem] sm:text-[2.25rem] font-semibold tracking-[-0.02em] text-ink-900 leading-[1.1]">Log in</h1>
        {publicConfig?.signups_open !== false && (
          <p className="text-sm text-[var(--muted)]">
            Don&apos;t have an account?{' '}
            <Link
              to="/signup"
              className="font-semibold text-white underline underline-offset-4 decoration-[#C2E76B]/60 hover:decoration-[#C2E76B] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C2E76B] rounded"
            >
              Create an account
            </Link>
          </p>
        )}
      </div>

      <div aria-live="polite" className="space-y-2">
        {loginNotice && !error && (
          <div role="status" className="p-3 rounded-[14px] bg-emerald-950/40 border border-emerald-500/40 text-xs text-emerald-200 font-medium">
            {loginNotice}
          </div>
        )}
        {sessionEnded && !error && rateLimitSeconds <= 0 && (
          <div role="status" className="p-3 rounded-[14px] bg-amber-950/40 border border-amber-500/40 text-xs text-amber-200 font-medium">
            Your session ended, please sign in again.
          </div>
        )}
        {(error || rateLimitSeconds > 0) && (
          <div role="alert" className="p-3 rounded-[14px] bg-red-950/50 border border-[var(--danger)]/60 text-xs text-red-200 font-medium space-y-2">
            <p>
              {rateLimitSeconds > 0
                ? `Too many attempts. Try again in ${Math.max(1, Math.ceil(rateLimitSeconds / 60))} minute${Math.ceil(rateLimitSeconds / 60) === 1 ? '' : 's'} (${rateLimitSeconds}s).`
                : error}
            </p>
            {error === SERVER_UNREACHABLE_MESSAGE && rateLimitSeconds <= 0 && (
              <Button type="button" variant="secondary" size="sm" onClick={() => void submitLogin()} disabled={loading}>
                Try again
              </Button>
            )}
          </div>
        )}
      </div>

      <form className="space-y-4" onSubmit={handleSubmit} noValidate>
        <PillInput
          id="login-email"
          label="Email address"
          type="email"
          value={email}
          error={emailError}
          onChange={(e) => {
            setEmail(e.target.value);
            if (emailError) setEmailError(undefined);
          }}
          required
          autoComplete="email"
        />

        <div className="space-y-1.5">
          <PillInput
            id="login-password"
            label="Password"
            labelRight={
              <Link
                to="/forgot-password"
                className="text-xs font-medium text-[var(--ink)] underline underline-offset-4 decoration-[var(--muted)] hover:decoration-[#C2E76B] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C2E76B] rounded"
              >
                Forgot password?
              </Link>
            }
            type={showPassword ? 'text' : 'password'}
            value={password}
            error={passwordError}
            onKeyDown={handlePasswordKey}
            onKeyUp={handlePasswordKey}
            onChange={(e) => {
              setPassword(e.target.value);
              if (passwordError) setPasswordError(undefined);
            }}
            required
            autoComplete="current-password"
            rightAdornment={
              <button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                aria-label={showPassword ? 'Hide password' : 'Show password'}
                className="p-1.5 text-[var(--muted)] hover:text-white cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C2E76B] rounded-full"
              >
                {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            }
          />
          {capsLockOn && (
            <p role="status" className="px-2 inline-flex items-center gap-1.5 text-[11px] text-amber-300 font-medium">
              <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              Caps Lock is on
            </p>
          )}
        </div>

        <label className="inline-flex items-center gap-2 px-1 text-xs text-[var(--ink)] cursor-pointer">
          <input
            type="checkbox"
            checked={rememberMe}
            onChange={(e) => setRememberMe(e.target.checked)}
            className="h-4 w-4 rounded border-[#2B353C] accent-[#C2E76B] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C2E76B]"
          />
          <span>Keep me signed in</span>
        </label>

        <PillSubmitButton loading={loading} disabled={rateLimitSeconds > 0}>
          {rateLimitSeconds > 0 ? `Try again in ${rateLimitSeconds}s` : 'Log in'}
        </PillSubmitButton>
      </form>

      <SocialSignIn
        returnTo={returnTo ? decodeURIComponent(returnTo) : null}
        dividerLabel="or"
        dividerPosition="top"
      />
    </div>
  );
};

export const SignUpPage: React.FC = () => {
  const { signup } = useAuth();
  const { resolved: themeMode } = useTheme();
  const publicConfig = usePublicConfig();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const reduced = useReducedMotion();
  const initialRoleParam = searchParams.get('role');

  const initialRole: Exclude<UserRole, 'admin' | 'provider'> =
    initialRoleParam === 'architect' || initialRoleParam === 'contractor'
      ? initialRoleParam
      : 'customer';

  const [step, setStep] = useState(0);
  const [role, setRole] = useState<Exclude<UserRole, 'admin' | 'provider'>>(initialRole);
  const [firstName, setFirstName] = useState('');
  const [lastName, setLastName] = useState('');
  const [human, setHuman] = useState<HumanCheckFields>({});
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);
  const [acceptedTerms, setAcceptedTerms] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [rateLimitSeconds, setRateLimitSeconds] = useState(0);
  const [createdUser, setCreatedUser] = useState<User | null>(null);
  const [resendCooldown, setResendCooldown] = useState(0);
  const [resendMessage, setResendMessage] = useState<string | null>(null);

  const minPasswordLength =
    Number((publicConfig as any)?.password_min_length ?? (publicConfig as any)?.min_password_length) || 8;

  useEffect(() => {
    if (rateLimitSeconds <= 0) return;
    const id = window.setInterval(() => {
      setRateLimitSeconds((s) => (s <= 1 ? 0 : s - 1));
    }, 1000);
    return () => window.clearInterval(id);
  }, [rateLimitSeconds]);

  useEffect(() => {
    if (resendCooldown <= 0) return;
    const id = window.setInterval(() => {
      setResendCooldown((s) => (s <= 1 ? 0 : s - 1));
    }, 1000);
    return () => window.clearInterval(id);
  }, [resendCooldown]);

  const strength = useMemo(() => evaluatePasswordStrength(password, minPasswordLength), [password, minPasswordLength]);
  const passwordsMatch = confirmPassword.length > 0 && password === confirmPassword;

  const allAccountCards: {
    id: Exclude<UserRole, 'admin' | 'provider'>;
    backendKey: string;
    label: string;
    desc: string;
    note?: string;
    icon: React.ElementType;
  }[] = [
    {
      id: 'customer',
      backendKey: 'homeowner',
      label: 'Homeowner',
      desc: 'Generate floor plans, 3D views & PKR cost estimates for your plot.',
      icon: Home,
    },
    {
      id: 'architect',
      backendKey: 'architect',
      label: 'Architect',
      desc: 'Bid on design briefs, review client plans & manage milestones.',
      note: 'Needs licence check (PCATP)',
      icon: Compass,
    },
    {
      id: 'contractor',
      backendKey: 'contractor',
      label: 'Contractor / Builder',
      desc: 'Quote BOQs, win construction contracts & post daily site logs.',
      note: 'Needs licence check (PEC)',
      icon: HardHat,
    },
  ];

  const allowedRoles = publicConfig?.signup_roles;
  const accountCards = Array.isArray(allowedRoles) && allowedRoles.length > 0
    ? allAccountCards.filter((c) => allowedRoles.includes(c.backendKey) || allowedRoles.includes(c.id))
    : allAccountCards;

  if (publicConfig?.signups_open === false) {
    return (
      <div className="space-y-4 text-center">
        <h1 className="text-[1.9rem] sm:text-[2.25rem] font-semibold tracking-[-0.02em] text-ink-900 leading-[1.1]">New signups are closed</h1>
        <p className="text-sm text-[var(--muted)]">
          Registration is temporarily paused by the administrator. Please check back later or sign in to an existing account.
        </p>
        <Link to="/login" className="inline-flex items-center min-h-6 text-xs text-white underline underline-offset-4">
          Back to log in
        </Link>
      </div>
    );
  }

  const handleResend = async () => {
    if (resendCooldown > 0) return;
    setResendMessage(null);
    try {
      const res = await secureFetch('/api/auth/email/resend', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify({ email: email.trim() }),
      });
      if (!res.ok) {
        const d = await res.json().catch(() => ({}));
        setResendMessage(d?.error || 'Could not resend right now.');
        return;
      }
      setResendCooldown(60);
      setResendMessage('Confirmation email sent.');
    } catch {
      setResendMessage('Could not resend right now.');
    }
  };

  if (createdUser) {
    return (
      <div className="space-y-5">
        <div className="inline-flex h-12 w-12 items-center justify-center rounded-full bg-[#C2E76B]/15 text-[#C2E76B]">
          <Mail className="h-5 w-5" aria-hidden="true" />
        </div>
        <div className="space-y-1.5">
          <h1 className="text-[1.9rem] sm:text-[2.25rem] font-semibold tracking-[-0.02em] text-ink-900 leading-[1.1]">Check your email</h1>
          <p className="text-sm text-[var(--muted)] leading-relaxed">
            We sent a confirmation link to <span className="font-semibold text-white">{createdUser.email || email}</span>.
          </p>
        </div>

        {resendMessage && (
          <p role="status" className="text-xs text-[#C2E76B] font-medium">
            {resendMessage}
          </p>
        )}

        <div className="flex flex-wrap gap-2">
          <Button
            type="button"
            variant="secondary"
            size="sm"
            disabled={resendCooldown > 0}
            onClick={() => void handleResend()}
          >
            {resendCooldown > 0 ? `Resend (${resendCooldown}s)` : 'Resend'}
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={() => {
              setCreatedUser(null);
              setStep(1);
            }}
          >
            Change email
          </Button>
        </div>

        <button
          type="button"
          onClick={() => navigate(getRoleHomeRoute(createdUser.role), { replace: true })}
          className="h-12 w-full rounded-[10px] bg-[#C2E76B] text-[#0C1115] hover:bg-[#D0F07F] font-semibold text-sm inline-flex items-center justify-center gap-2 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C2E76B]"
        >
          <span>Continue to workspace</span>
          <ArrowRight className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>
    );
  }

  const submitSignup = async () => {
    if (loading || rateLimitSeconds > 0) return;
    setError(null);
    const fullName = `${firstName.trim()} ${lastName.trim()}`.trim();
    if (!firstName.trim()) {
      setError('First name is required.');
      document.getElementById('signup-first-name')?.focus();
      return;
    }
    const emailCheck = normalizeEmail(email);
    if (!emailCheck.ok) {
      setError(emailCheck.error || 'Valid email address is required.');
      document.getElementById('signup-email')?.focus();
      return;
    }
    if (password.length < minPasswordLength) {
      setError(`Password must be at least ${minPasswordLength} characters.`);
      document.getElementById('signup-password')?.focus();
      return;
    }
    if (!strength.rules.hasNumber) {
      setError('Password must include at least one number.');
      document.getElementById('signup-password')?.focus();
      return;
    }
    if (!strength.rules.notCommon) {
      setError('Please choose a less common password.');
      document.getElementById('signup-password')?.focus();
      return;
    }
    if (password !== confirmPassword) {
      setError('Passwords do not match.');
      document.getElementById('signup-confirm')?.focus();
      return;
    }
    if (!acceptedTerms) {
      setError('You must accept the Terms and Privacy Policy.');
      document.getElementById('signup-terms')?.focus();
      return;
    }

    setLoading(true);
    try {
      const created = await signup({ name: fullName.trim(), email: emailCheck.value || email.trim().toLowerCase(), password, role, terms_accepted: true, ...human });
      setCreatedUser(created);
      setResendCooldown(60);
    } catch (err: any) {
      if (err instanceof RateLimitError || (typeof err?.retryAfterSeconds === 'number' && err.retryAfterSeconds > 0)) {
        setRateLimitSeconds(Number(err.retryAfterSeconds) || 60);
      }
      setError(err?.message || 'Registration failed.');
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    await submitSignup();
  };

  return (
    <div className="space-y-4">
      <div className="space-y-2.5">
        <div className="flex items-center justify-between gap-2">
          <h1 className="text-[1.9rem] sm:text-[2.25rem] font-semibold tracking-[-0.02em] text-ink-900 leading-[1.1]">Create an account</h1>
          <Badge tone="neutral">Step {step + 1} of 2</Badge>
        </div>
        <p className="text-sm text-[var(--muted)]">
          Already have an account?{' '}
          <Link to="/login" className="font-semibold text-white underline underline-offset-4 decoration-[#C2E76B]/60 hover:decoration-[#C2E76B]">
            Log in
          </Link>
        </p>
        <Stepper steps={['Role', 'Account']} currentStep={step} />
      </div>

      <div aria-live="polite">
        {(error || rateLimitSeconds > 0) && (
          <div role="alert" className="p-3 rounded-[14px] bg-red-950/50 border border-[var(--danger)]/60 text-xs text-red-200 font-medium space-y-2">
            <p>
              {rateLimitSeconds > 0
                ? `Too many attempts. Try again in ${Math.max(1, Math.ceil(rateLimitSeconds / 60))} minute${Math.ceil(rateLimitSeconds / 60) === 1 ? '' : 's'} (${rateLimitSeconds}s).`
                : error}
            </p>
            {error === SERVER_UNREACHABLE_MESSAGE && rateLimitSeconds <= 0 && (
              <Button type="button" variant="secondary" size="sm" onClick={() => void submitSignup()} disabled={loading}>
                Try again
              </Button>
            )}
          </div>
        )}
      </div>

      {step === 0 && (
        <div className="space-y-3.5 animate-slide-in-right">
          <div className="grid grid-cols-1 gap-2.5">
            {accountCards.map((c, idx) => {
              const Icon = c.icon;
              const selected = role === c.id;
              return (
                <PixelCard
                  key={c.id}
                  trigger={selected ? 'always' : 'hover'}
                  noFocus
                  introDelay={idx * 80}
                  colors={themeMode === 'light' ? ['#4D7C0F', '#65A30D', '#84CC16'] : ['#C2E76B', '#AEE03D', '#E2F9A6']}
                  glowColor={themeMode === 'light' ? '#65A30D' : '#C2E76B'}
                  opacity={0.35}
                  fade={0.7}
                  radius={18}
                  theme={themeMode === 'light' ? 'light' : 'dark'}
                  className={selected ? 'ring-1 ring-[#C2E76B]' : ''}
                >
                  <button
                    type="button"
                    onClick={() => setRole(c.id)}
                    aria-pressed={selected}
                    className={`w-full p-3.5 rounded-[18px] border text-left transition-colors cursor-pointer flex items-start gap-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C2E76B] ${
                      selected
                        ? 'border-[#C2E76B] bg-[#C2E76B]/10'
                        : 'border-[#2B353C] bg-[#0C1115]/85 hover:border-[var(--muted)]'
                    }`}
                  >
                    <Icon className={`h-5 w-5 mt-0.5 shrink-0 ${selected ? 'text-[#C2E76B]' : 'text-[var(--muted)]'}`} aria-hidden="true" />
                    <div className="space-y-0.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="text-sm font-bold text-white">{c.label}</p>
                        {c.note && (
                          <span className="text-[10px] font-medium px-2 py-0.5 rounded-full bg-[#131A1F] border border-[#2B353C] text-[var(--muted)]">
                            {c.note}
                          </span>
                        )}
                      </div>
                      <p className="text-xs text-[var(--muted)]">{c.desc}</p>
                    </div>
                  </button>
                </PixelCard>
              );
            })}
          </div>
          <button
            type="button"
            onClick={() => setStep(1)}
            className="h-12 w-full rounded-[10px] bg-[#C2E76B] text-[#0C1115] hover:bg-[#D0F07F] font-semibold text-sm inline-flex items-center justify-center gap-2 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C2E76B]"
          >
            <span>Continue</span>
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
      )}

      {step === 1 && (
        <form className="space-y-3 animate-slide-in-right" onSubmit={handleSubmit} noValidate>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <PillInput
              id="signup-first-name"
              label="First name"
              value={firstName}
              onChange={(e) => setFirstName(e.target.value)}
              required
              autoComplete="given-name"
            />
            <PillInput
              id="signup-last-name"
              label="Last name"
              value={lastName}
              onChange={(e) => setLastName(e.target.value)}
              autoComplete="family-name"
            />
          </div>

          <PillInput
            id="signup-email"
            label="Email address"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
            autoComplete="email"
          />

          <div className="space-y-1.5">
            <PillInput
              id="signup-password"
              label="Password"
              type={showPassword ? 'text' : 'password'}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              autoComplete="new-password"
              rightAdornment={
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  className="p-1.5 text-[var(--muted)] hover:text-white cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C2E76B] rounded-full"
                >
                  {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              }
            />

            <div className="px-1 space-y-1">
              <div className="grid grid-cols-3 gap-1">
                {[1, 2, 3].map((bar) => {
                  const active = strength.score >= bar;
                  return (
                    <div key={bar} className="h-1.5 rounded-full bg-[#0C1115] overflow-hidden">
                      <motion.div
                        initial={false}
                        animate={{ scaleX: active ? 1 : 0 }}
                        transition={reduced ? { duration: 0 } : { duration: 0.2, ease: 'easeOut' }}
                        style={{ transformOrigin: 'left' }}
                        className={`h-full w-full rounded-full ${active ? strength.color : 'bg-transparent'}`}
                      />
                    </div>
                  );
                })}
              </div>
              {password.length > 0 && (
                <p className="text-[11px] text-[var(--muted)]">
                  Strength: <span className="font-semibold text-white">{strength.label}</span>
                </p>
              )}
              <ul className="flex flex-wrap gap-x-3 gap-y-0.5 text-[11px]">
                {[
                  { ok: strength.rules.minLength, text: `${minPasswordLength}+ characters` },
                  { ok: strength.rules.hasNumber, text: 'A number' },
                  { ok: strength.rules.notCommon, text: 'Not a common password' },
                ].map((rule) => (
                  <li key={rule.text} className={`inline-flex items-center gap-1 ${rule.ok ? 'text-[#C2E76B]' : 'text-[var(--muted)]'}`}>
                    <Check className="h-3 w-3 shrink-0" aria-hidden="true" />
                    <span>{rule.text}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>

          <div className="space-y-1">
            <PillInput
              id="signup-confirm"
              label="Confirm password"
              type={showConfirm ? 'text' : 'password'}
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              required
              autoComplete="new-password"
              rightAdornment={
                <div className="flex items-center gap-1">
                  {passwordsMatch && (
                    <CheckCircle2 className="h-4 w-4 text-[#C2E76B]" aria-label="Passwords match" />
                  )}
                  <button
                    type="button"
                    onClick={() => setShowConfirm(!showConfirm)}
                    aria-label={showConfirm ? 'Hide confirm password' : 'Show confirm password'}
                    className="p-1.5 text-[var(--muted)] hover:text-white cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C2E76B] rounded-full"
                  >
                    {showConfirm ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
              }
            />
            {confirmPassword.length > 0 && !passwordsMatch && (
              <p className="px-2 text-[11px] text-red-300">Passwords do not match yet.</p>
            )}
          </div>

          <HumanCheck onChange={setHuman} />
          <div className="flex items-center gap-2 pt-1">
            <button
              type="button"
              onClick={() => setStep(0)}
              disabled={loading}
              aria-label="Back to role selection"
              className="h-12 px-4 rounded-full border border-[#2B353C] text-xs font-medium text-[var(--ink)] hover:border-[#C2E76B]/60 inline-flex items-center gap-1.5 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C2E76B]"
            >
              <ArrowLeft className="h-4 w-4" aria-hidden="true" />
              <span>Back</span>
            </button>
            <div className="flex-1">
              <PillSubmitButton loading={loading} disabled={rateLimitSeconds > 0}>
                {rateLimitSeconds > 0 ? `Try again in ${rateLimitSeconds}s` : `Create ${ROLE_LABELS[role]} Account`}
              </PillSubmitButton>
            </div>
          </div>

          <label htmlFor="signup-terms" className="flex items-start gap-2 px-1 text-xs text-[var(--ink)] cursor-pointer">
            <input
              id="signup-terms"
              type="checkbox"
              required
              checked={acceptedTerms}
              onChange={(e) => setAcceptedTerms(e.target.checked)}
              className="mt-0.5 h-4 w-4 shrink-0 rounded border-[#2B353C] accent-[#C2E76B] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C2E76B]"
            />
            <span>
              I agree to the{' '}
              <Link
                to="/terms"
                target="_blank"
                rel="noopener noreferrer"
                className="text-white underline underline-offset-4 decoration-[var(--muted)] hover:decoration-[#C2E76B]"
              >
                Terms
              </Link>{' '}
              and{' '}
              <Link
                to="/privacy"
                target="_blank"
                rel="noopener noreferrer"
                className="text-white underline underline-offset-4 decoration-[var(--muted)] hover:decoration-[#C2E76B]"
              >
                Privacy Policy
              </Link>
              .
            </span>
          </label>
        </form>
      )}

      {step === 1 && <SocialSignIn role={toBackendRole(role)} dividerLabel="or" dividerPosition="top" />}
    </div>
  );
};

export const ForgotPasswordPage: React.FC = () => {
  const [email, setEmail] = useState('');
  const [human, setHuman] = useState<HumanCheckFields>({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (loading) return;
    setError(null);
    const emailCheck = normalizeEmail(email);
    if (!emailCheck.ok) {
      setSuccessMsg(null);
      setError(emailCheck.error || 'Enter the email address of your account.');
      document.getElementById('forgot-email')?.focus();
      return;
    }

    setLoading(true);
    try {
      const res = await secureFetch('/api/auth/password/forgot', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify({ email: emailCheck.value || email.trim().toLowerCase(), ...human }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok || data?.success === false) {
        setError(data?.error || 'Could not send reset link. Please try again.');
        return;
      }
      setSuccessMsg(
        data?.message ||
          'If an account uses this email, a reset link has been sent. It works once, for 30 minutes.'
      );
    } catch (err: any) {
      setError(err?.message || 'Could not reach the server. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  const errorBox = error && (
    <div role="alert" className="rounded-[10px] border border-[var(--edge-danger)] bg-[var(--tint-danger)] p-3.5 text-sm text-ink-900">
      {error}
    </div>
  );

  if (successMsg) {
    return (
      <div className="space-y-6">
        <span aria-hidden="true" className="grid h-12 w-12 place-items-center rounded-[12px] bg-accent text-[var(--on-accent)]"><Mail className="h-6 w-6" /></span>
        <div className="space-y-2">
          <h1 className="text-[1.9rem] sm:text-[2.25rem] font-semibold tracking-[-0.02em] text-ink-900 leading-[1.1]">Check your email</h1>
          <p role="status" className="text-base leading-relaxed text-[var(--text-2)]">{successMsg}</p>
          <p className="text-base text-ink-900 [overflow-wrap:anywhere]">{email.trim().toLowerCase()}</p>
        </div>
        <ol className="space-y-3 text-[15px] text-ink-900">
          {['Open the email from ArchiCraft. Look in spam if it is not there in two minutes.', 'Press the button in it. It opens a page only you can use.', 'Choose a new password. Every other device is signed out.'].map((t, i) => (
            <li key={t} className="flex gap-3">
              <span className="grid h-6 w-6 shrink-0 place-items-center rounded-full border border-[var(--field-border)] text-sm tabular-nums">{i + 1}</span>
              <span>{t}</span>
            </li>
          ))}
        </ol>
        {errorBox}
        <form onSubmit={handleSubmit} noValidate className="space-y-4 border-t border-line pt-5">
          <HumanCheck onChange={setHuman} />
          <Button type="submit" size="lg" variant="secondary" loading={loading} className="w-full">Send reset link again</Button>
        </form>
        <div className="flex flex-wrap justify-between gap-3 text-sm">
          <button type="button" onClick={() => { setSuccessMsg(null); setError(null); }} className="min-h-10 cursor-pointer text-[var(--text-2)] underline underline-offset-4 hover:text-ink-900">Use another email</button>
          <Link to="/login" className="inline-flex min-h-10 items-center text-[var(--text-2)] underline underline-offset-4 hover:text-ink-900">Back to log in</Link>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="space-y-2">
        <h1 className="text-[1.9rem] sm:text-[2.25rem] font-semibold tracking-[-0.02em] text-ink-900 leading-[1.1]">Forgot password</h1>
        <p className="text-base leading-relaxed text-[var(--text-2)]">Enter the email of your account. We send a link to set a new password. It works once and for 30 minutes.</p>
      </div>
      <div aria-live="polite">{errorBox}</div>
      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        <PillInput
          id="forgot-email"
          label="Email"
          type="email"
          value={email}
          onChange={(e) => {
            setEmail(e.target.value);
            if (error) setError(null);
          }}
          placeholder="you@example.com"
          autoComplete="email"
          required
        />
        <HumanCheck onChange={setHuman} />
        <PillSubmitButton loading={loading}>Send reset link</PillSubmitButton>
      </form>
      <p className="text-sm text-[var(--text-2)]">
        Remembered it?{' '}
        <Link to="/login" className="text-ink-900 underline underline-offset-4">Back to log in</Link>
      </p>
    </div>
  );
};

export const ResetPasswordPage: React.FC = () => {
  const navigate = useNavigate();
  const publicConfig = usePublicConfig();
  const reduced = useReducedMotion();
  const minPasswordLength = Number((publicConfig as any)?.min_password_length) || 8;

  const [token] = useState(
    () => new URLSearchParams(window.location.hash.replace(/^#/, '')).get('token') || ''
  );
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [tokenInvalid, setTokenInvalid] = useState(false);

  useEffect(() => {
    if (window.location.hash) {
      window.history.replaceState(null, '', window.location.pathname + window.location.search);
    }
  }, []);

  const strength = evaluatePasswordStrength(password, minPasswordLength);
  const passwordsMatch = confirmPassword.length > 0 && password === confirmPassword;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (loading) return;
    setError(null);
    setTokenInvalid(false);

    if (!token) {
      setTokenInvalid(true);
      setError('This reset link is missing or invalid. Please request a new one.');
      return;
    }
    if (password.length < minPasswordLength) {
      setError(`Password must be at least ${minPasswordLength} characters.`);
      document.getElementById('reset-password')?.focus();
      return;
    }
    if (!strength.rules.hasNumber) {
      setError('Password must include at least one number.');
      document.getElementById('reset-password')?.focus();
      return;
    }
    if (!strength.rules.notCommon) {
      setError('Please choose a less common password.');
      document.getElementById('reset-password')?.focus();
      return;
    }
    if (password !== confirmPassword) {
      setError('Passwords do not match.');
      document.getElementById('reset-confirm')?.focus();
      return;
    }

    setLoading(true);
    try {
      const res = await secureFetch('/api/auth/password/reset', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify({ token, password }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok || data?.success === false) {
        if (res.status === 400) setTokenInvalid(true);
        setError(data?.error || 'Could not reset password.');
        return;
      }
      navigate('/login', {
        replace: true,
        state: { notice: 'Password changed, please log in' },
      });
    } catch (err: any) {
      setError(err?.message || 'Could not reach the server. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  if (!token) {
    return (
      <div className="space-y-4">
        <h1 className="text-[1.9rem] sm:text-[2.25rem] font-semibold tracking-[-0.02em] text-ink-900 leading-[1.1]">Reset password</h1>
        <div role="alert" className="p-3 rounded-[14px] bg-red-950/40 border border-red-500/40 text-xs text-red-200 font-medium">
          This password reset link is invalid or expired.
        </div>
        <Link
          to="/forgot-password"
          className="h-12 w-full rounded-[10px] bg-[#C2E76B] text-[#0C1115] hover:bg-[#D0F07F] font-semibold text-sm inline-flex items-center justify-center gap-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C2E76B]"
        >
          <span>Request a new reset link</span>
          <ArrowRight className="h-4 w-4" aria-hidden="true" />
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <div className="space-y-1.5">
        <h1 className="text-[1.9rem] sm:text-[2.25rem] font-semibold tracking-[-0.02em] text-ink-900 leading-[1.1]">Reset password</h1>
        <p className="text-sm text-[var(--muted)]">Choose a new password for your account.</p>
      </div>

      <div aria-live="polite">
        {error && (
          <div role="alert" className="p-3 rounded-[14px] bg-red-950/40 border border-red-500/40 text-xs text-red-200 font-medium space-y-1.5">
            <p>{error}</p>
            {tokenInvalid && (
              <Link to="/forgot-password" className="inline-block underline text-[#C2E76B] font-semibold">
                Request a new reset link
              </Link>
            )}
          </div>
        )}
      </div>

      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        <div className="space-y-2">
          <PillInput
            id="reset-password"
            label="New password"
            type={showPassword ? 'text' : 'password'}
            value={password}
            onChange={(e) => {
              setPassword(e.target.value);
              if (error) setError(null);
            }}
            required
            autoComplete="new-password"
            rightAdornment={
              <button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                aria-label={showPassword ? 'Hide password' : 'Show password'}
                className="p-1.5 text-[var(--muted)] hover:text-white cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C2E76B] rounded-full"
              >
                {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            }
          />

          <div className="px-1 space-y-1">
            <div className="grid grid-cols-3 gap-1">
              {[1, 2, 3].map((bar) => {
                const active = strength.score >= bar;
                return (
                  <div key={bar} className="h-1.5 rounded-full bg-[#0C1115] overflow-hidden">
                    <motion.div
                      initial={false}
                      animate={{ scaleX: active ? 1 : 0 }}
                      transition={reduced ? { duration: 0 } : { duration: 0.2, ease: 'easeOut' }}
                      style={{ transformOrigin: 'left' }}
                      className={`h-full w-full rounded-full ${active ? strength.color : 'bg-transparent'}`}
                    />
                  </div>
                );
              })}
            </div>
            {password.length > 0 && (
              <p className="text-[11px] text-[var(--muted)]">
                Strength: <span className="font-semibold text-white">{strength.label}</span>
              </p>
            )}
            <ul className="flex flex-wrap gap-x-3 gap-y-0.5 text-[11px]">
              {[
                { ok: strength.rules.minLength, text: `${minPasswordLength}+ characters` },
                { ok: strength.rules.hasNumber, text: 'A number' },
                { ok: strength.rules.notCommon, text: 'Not a common password' },
              ].map((rule) => (
                <li key={rule.text} className={`inline-flex items-center gap-1 ${rule.ok ? 'text-[#C2E76B]' : 'text-[var(--muted)]'}`}>
                  <Check className="h-3 w-3 shrink-0" aria-hidden="true" />
                  <span>{rule.text}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>

        <div className="space-y-1">
          <PillInput
            id="reset-confirm"
            label="Confirm new password"
            type={showConfirm ? 'text' : 'password'}
            value={confirmPassword}
            onChange={(e) => setConfirmPassword(e.target.value)}
            required
            autoComplete="new-password"
            rightAdornment={
              <div className="flex items-center gap-1">
                {passwordsMatch && (
                  <CheckCircle2 className="h-4 w-4 text-[#C2E76B]" aria-label="Passwords match" />
                )}
                <button
                  type="button"
                  onClick={() => setShowConfirm(!showConfirm)}
                  aria-label={showConfirm ? 'Hide confirm password' : 'Show confirm password'}
                  className="p-1.5 text-[var(--muted)] hover:text-white cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#C2E76B] rounded-full"
                >
                  {showConfirm ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            }
          />
          {confirmPassword.length > 0 && !passwordsMatch && (
            <p className="px-2 text-[11px] text-red-300">Passwords do not match yet.</p>
          )}
        </div>

        <PillSubmitButton loading={loading}>
          Update password
        </PillSubmitButton>
      </form>

      <div className="pt-2 text-center">
        <Link to="/login" className="text-xs text-[var(--ink)] underline underline-offset-4 decoration-[var(--muted)] hover:decoration-[#C2E76B]">
          Back to log in
        </Link>
      </div>
    </div>
  );
};

/** /verify-email#token=…: the link from the confirmation email. Confirming needs the account to be signed in. */
export const VerifyEmailPage: React.FC = () => {
  const { isAuthenticated, authReady, refreshMe } = useAuth();
  const [token] = useState(() => new URLSearchParams(window.location.hash.replace(/^#/, '')).get('token') || '');
  const [state, setState] = useState<'idle' | 'done' | 'error'>('idle');
  const [message, setMessage] = useState('');
  const started = useRef(false);

  useEffect(() => {
    if (window.location.hash) window.history.replaceState(null, '', window.location.pathname);
  }, []);

  useEffect(() => {
    if (!token || !authReady || !isAuthenticated || started.current) return;
    started.current = true;
    secureFetch('/api/auth/email/confirm', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({ token }),
    })
      .then(async (r) => {
        const d = await r.json().catch(() => ({}));
        if (!r.ok) throw new Error(d?.error || 'This link is not valid or has expired.');
        await refreshMe();
        setState('done');
      })
      .catch((e: any) => {
        setMessage(e?.message || 'This link is not valid or has expired.');
        setState('error');
      });
  }, [token, authReady, isAuthenticated, refreshMe]);

  return (
    <div className="space-y-4">
      <h1 className="text-[1.9rem] sm:text-[2.25rem] font-semibold tracking-[-0.02em] text-ink-900 leading-[1.1]">Verification code</h1>
      <div aria-live="polite" className="text-sm text-[var(--muted)] space-y-3">
        {!token && <p>Open the link in the email we sent you. You need a confirmed email before you can pay for anything.</p>}
        {token && authReady && !isAuthenticated && (
          <>
            <p>Log in first, then open the link from the email again.</p>
            <Link to="/login" className="inline-flex items-center text-xs text-white underline underline-offset-4">
              Go to log in
            </Link>
          </>
        )}
        {token && isAuthenticated && state === 'idle' && <p>Confirming…</p>}
        {state === 'done' && <p role="status" className="text-[#C2E76B]">Your email is confirmed.</p>}
        {state === 'error' && <p role="alert" className="text-red-300">{message}</p>}
      </div>
    </div>
  );
};

export const PendingVerificationPage: React.FC = () => {
  const { logout } = useAuth();
  return (
    <div className="space-y-4 text-center">
      <h1 className="text-[1.9rem] sm:text-[2.25rem] font-semibold tracking-[-0.02em] text-ink-900 leading-[1.1]">Account active</h1>
      <p className="text-sm text-[var(--muted)]">
        Your account is ready to use. Log in to open your workspace.
      </p>
      <Button variant="secondary" size="sm" onClick={() => void logout()}>
        Sign Out
      </Button>
    </div>
  );
};
