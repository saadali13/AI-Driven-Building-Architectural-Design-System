import React, { useEffect, useState } from 'react';
import { KeyRound, ShieldCheck } from 'lucide-react';
import { Button, Card, Input } from '../../design-system';
import CodeSlots from '../../components/reactbits/CodeSlots/CodeSlots';
import { useAuth } from '../../auth/useAuth';
import { secureFetch } from '../../services/csrf';

async function postJson(path: string, body: unknown): Promise<{ ok: boolean; status: number; data: any; res: Response }> {
  const res = await secureFetch(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify(body ?? {}),
  });
  const data = res.headers.get('Content-Type')?.includes('json') && !res.headers.get('Content-Disposition')
    ? await res.json().catch(() => ({}))
    : null;
  return { ok: res.ok, status: res.status, data, res };
}

/** Settings > Security and privacy: two-step sign-in, sign out everywhere, export and delete (Website 1, Phase 2). */
export const SecuritySection: React.FC = () => {
  const { user, logoutEverywhere, logout, refreshMe } = useAuth();
  const isAdmin = user?.role === 'admin';

  const [twoFactorOn, setTwoFactorOn] = useState<boolean | null>(null);
  const [setup, setSetup] = useState<{ secret: string; uri: string } | null>(null);
  const [code, setCode] = useState('');
  const [codeStatus, setCodeStatus] = useState<'idle' | 'error' | 'success'>('idle');
  const [msg, setMsg] = useState<{ kind: 'ok' | 'error'; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');

  useEffect(() => {
    let alive = true;
    secureFetch('/api/auth/2fa/status', { headers: { Accept: 'application/json' } })
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (alive && d) setTwoFactorOn(Boolean(d.enabled));
      })
      .catch(() => {});
    return () => {
      alive = false;
    };
  }, []);

  const run = async (fn: () => Promise<void>) => {
    if (busy) return;
    setBusy(true);
    setMsg(null);
    try {
      await fn();
    } catch (e: any) {
      setMsg({ kind: 'error', text: e?.message || 'Something went wrong. Please try again.' });
    } finally {
      setBusy(false);
    }
  };

  const startSetup = () =>
    run(async () => {
      const r = await postJson('/api/auth/2fa/setup', {});
      if (!r.ok) throw new Error(r.data?.error || 'Could not start the setup.');
      setCodeStatus('idle');
      setSetup({ secret: r.data.secret, uri: r.data.otpauth_uri });
    });

  const enable = () =>
    run(async () => {
      const r = await postJson('/api/auth/2fa/enable', { code: code.replace(/\s/g, '') });
      if (!r.ok) {
        setCodeStatus('error');
        throw new Error(r.data?.error || 'That code is not right.');
      }
      setCodeStatus('success');
      setTwoFactorOn(true);
      setSetup(null);
      setCode('');
      await refreshMe();
      setMsg({ kind: 'ok', text: 'Two-step sign-in is on. Your other devices were signed out.' });
    });

  const disable = () =>
    run(async () => {
      const r = await postJson('/api/auth/2fa/disable', { code: code.replace(/\s/g, ''), password });
      if (!r.ok) {
        setCodeStatus('error');
        throw new Error(r.data?.error || 'The password or the code is not right.');
      }
      setCodeStatus('success');
      setTwoFactorOn(false);
      setCode('');
      setPassword('');
      setMsg({ kind: 'ok', text: 'Two-step sign-in is off.' });
    });

  const exportData = () =>
    run(async () => {
      const r = await postJson('/api/account/export', { password });
      if (!r.ok) {
        const d = await r.res.json().catch(() => ({}));
        throw new Error(d?.error || 'Could not export your data.');
      }
      const blob = await r.res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'archicraft-my-data.json';
      a.click();
      URL.revokeObjectURL(url);
      setMsg({ kind: 'ok', text: 'Your data was downloaded as a JSON file.' });
    });

  const deleteAccount = () =>
    run(async () => {
      const r = await postJson('/api/account/delete', { password, confirm });
      if (!r.ok) throw new Error(r.data?.error || 'Could not delete the account.');
      await logout();
      window.location.assign('/');
    });

  return (
    <Card padding="lg" className="space-y-5 bg-white">
      <div className="flex items-center gap-2">
        <ShieldCheck className="h-4 w-4 text-accent" aria-hidden="true" />
        <div>
          <h2 className="text-sm font-bold text-ink-900">Security and privacy</h2>
          <p className="text-xs text-slate-500">Two-step sign-in, your devices and your data.</p>
        </div>
      </div>

      <div aria-live="polite">
        {msg && (
          <p role={msg.kind === 'error' ? 'alert' : 'status'} className={`text-xs font-medium ${msg.kind === 'error' ? 'text-danger' : 'text-success'}`}>
            {msg.text}
          </p>
        )}
      </div>

      <section className="space-y-3">
        <h3 className="text-xs font-bold text-ink-900">Two-step sign-in</h3>
        <p className="text-xs text-slate-500">
          {isAdmin
            ? 'Required for administrators. After your password, you type a 6-digit code from an authenticator app.'
            : 'Optional. After your password, you type a 6-digit code from an authenticator app.'}
        </p>
        {twoFactorOn === false && !setup && (
          <Button variant="secondary" size="sm" onClick={() => void startSetup()} loading={busy} leftIcon={<KeyRound className="h-3.5 w-3.5" />}>
            Set up two-step sign-in
          </Button>
        )}
        {setup && (
          <div className="space-y-3">
            <p className="text-xs text-slate-600">
              Add this key to your authenticator app (Google Authenticator, Microsoft Authenticator, 1Password and others), then type the code it shows.
            </p>
            <p className="font-mono text-sm break-all select-all p-2 rounded-[6px] border border-line">{setup.secret}</p>
            <a href={setup.uri} className="inline-flex items-center min-h-6 text-xs underline">Open in an authenticator app on this device</a>
            <div className="space-y-1.5">
              <p className="text-xs font-medium text-ink-900">6-digit code</p>
              <CodeSlots
                length={6}
                value={code}
                status={codeStatus}
                disabled={busy}
                ariaLabel="6-digit authenticator code"
                onChange={(next) => {
                  setCode(next);
                  if (codeStatus !== 'idle') setCodeStatus('idle');
                }}
              />
            </div>
            <Button variant="primary" size="sm" onClick={() => void enable()} loading={busy}>Turn on</Button>
          </div>
        )}
        {twoFactorOn && !isAdmin && (
          <div className="space-y-3">
            <p className="text-xs text-slate-600">Two-step sign-in is on. To turn it off, enter your password and a current code.</p>
            <div className="space-y-1.5">
              <p className="text-xs font-medium text-ink-900">6-digit code</p>
              <CodeSlots
                length={6}
                value={code}
                status={codeStatus}
                disabled={busy}
                ariaLabel="6-digit authenticator code"
                onChange={(next) => {
                  setCode(next);
                  if (codeStatus !== 'idle') setCodeStatus('idle');
                }}
              />
            </div>
            <Input label="Password" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
            <Button variant="secondary" size="sm" onClick={() => void disable()} loading={busy}>Turn off</Button>
          </div>
        )}
        {twoFactorOn && isAdmin && <p className="text-xs text-slate-600">Two-step sign-in is on.</p>}
      </section>

      <section className="space-y-3 pt-4 border-t border-line">
        <h3 className="text-xs font-bold text-ink-900">Your devices</h3>
        <p className="text-xs text-slate-500">Sign out on every phone, tablet and computer, including this one.</p>
        <Button variant="secondary" size="sm" onClick={() => void run(async () => { await logoutEverywhere(); window.location.assign('/login'); })} loading={busy}>
          Sign out everywhere
        </Button>
      </section>

      <section className="space-y-3 pt-4 border-t border-line">
        <h3 className="text-xs font-bold text-ink-900">Your data</h3>
        <p className="text-xs text-slate-500">
          Download everything we store about you, or delete your account. Both ask for your password (leave it empty if you sign in with Google, GitHub or Facebook).
        </p>
        <Input label="Password" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" size="sm" onClick={() => void exportData()} loading={busy}>Download my data</Button>
        </div>
        {!isAdmin && (
          <div className="space-y-2 pt-2">
            <Input label="Type DELETE to delete your account" value={confirm} onChange={(e) => setConfirm(e.target.value)} />
            <Button variant="danger" size="sm" disabled={confirm !== 'DELETE'} onClick={() => void deleteAccount()} loading={busy}>
              Delete my account
            </Button>
          </div>
        )}
      </section>
    </Card>
  );
};
