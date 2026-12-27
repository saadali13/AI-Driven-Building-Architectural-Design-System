import React, { useEffect, useState } from 'react';
import { BILLING_ENABLED } from '../../config/billing';
import { Link, useSearchParams } from 'react-router-dom';
import * as Tabs from '@radix-ui/react-tabs';
import {
  Bell,
  CheckCircle2,
  CreditCard,
  KeyRound,
  LogOut,
  Monitor,
  Moon,
  Shield,
  Sun,
  User as UserIcon,
} from 'lucide-react';
import { Badge, Button, Card, Input, PageHeader, useTheme, type ThemePreference } from '../../design-system';
import { apiService } from '../../services/apiService';
import { useAuth } from '../../auth/useAuth';
import { getRoleHomeRoute, ROLE_LABELS } from '../../auth/permissions';
import { SecuritySection } from './SecuritySection';

export const SettingsPage: React.FC<{ defaultTab?: string }> = ({ defaultTab = 'profile' }) => {
  const [params] = useSearchParams();
  const openTab = params.get('tab') || defaultTab;
  const { user, logout } = useAuth();
  const { preference, setPreference } = useTheme();
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const [mail, setMail] = useState<{ designs: boolean; people: boolean } | null>(null);
  const [mailNote, setMailNote] = useState<string | null>(null);
  useEffect(() => {
    let live = true;
    apiService.emailPrefs().then((d) => live && setMail(d.prefs)).catch((e) => live && setMailNote(e.message));
    return () => { live = false; };
  }, []);
  const saveMail = async (change: { designs?: boolean; people?: boolean }) => {
    const before = mail;
    setMail((m) => (m ? { ...m, ...change } : m));
    setMailNote(null);
    try {
      setMail((await apiService.emailPrefs(change)).prefs);
      setMailNote('Saved.');
    } catch (e: any) {
      setMail(before);
      setMailNote(e?.message || 'Your choice was not saved.');
    }
  };

  const notificationsPath = user ? `${getRoleHomeRoute(user.role)}/notifications` : '/login';
  const profilePath = user ? `${getRoleHomeRoute(user.role)}/profile` : '/login';

  const handlePasswordSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (busy) return;
    setError(null);
    setSuccess(null);

    if (!currentPassword) {
      setError('Enter your current password.');
      return;
    }
    if (newPassword.length < 8) {
      setError('New password must be at least 8 characters.');
      return;
    }
    if (newPassword !== confirmPassword) {
      setError('New passwords do not match.');
      return;
    }

    setBusy(true);
    try {
      await apiService.changeMyPassword(currentPassword, newPassword);
      setSuccess('Password updated. You have been signed out on other devices.');
      setCurrentPassword('');
      setNewPassword('');
      setConfirmPassword('');
    } catch (err: any) {
      setError(err?.message || 'Could not update password.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6 max-w-[1200px] animate-fade-rise">
      <PageHeader
        title="Settings"
        description={`Profile, account, security, notification preferences${BILLING_ENABLED ? ', appearance and billing' : ' and appearance'}.`}
      />

      <Tabs.Root defaultValue={openTab} className="space-y-4">
        <Tabs.List
          aria-label="Settings sections"
          className="flex flex-wrap gap-1.5 border-b border-[var(--border)] pb-3"
        >
          {[
            { id: 'profile', label: 'Profile', Icon: UserIcon },
            { id: 'account', label: 'Account', Icon: KeyRound },
            { id: 'security', label: 'Security', Icon: Shield },
            { id: 'notifications', label: 'Notifications', Icon: Bell },
            { id: 'appearance', label: 'Appearance', Icon: Monitor },
            { id: 'billing', label: 'Billing', Icon: CreditCard },
          ].filter((t) => BILLING_ENABLED || t.id !== 'billing').map(({ id, label, Icon }) => (
            <Tabs.Trigger
              key={id}
              value={id}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-[var(--radius-sm)] text-xs font-medium text-[var(--muted)] hover:text-[var(--ink)] hover:bg-[var(--surface-2)] data-[state=active]:bg-[var(--surface-2)] data-[state=active]:text-[var(--ink)] data-[state=active]:border data-[state=active]:border-[var(--border)] transition-colors cursor-pointer"
            >
              <Icon className="h-3.5 w-3.5" />
              <span>{label}</span>
            </Tabs.Trigger>
          ))}
        </Tabs.List>

        <Tabs.Content value="profile" className="focus:outline-none">
          <Card padding="lg" className="space-y-4 bg-[var(--surface-1)] border-[var(--border)]">
            <div className="flex items-center justify-between border-b border-[var(--border)] pb-3">
              <div>
                <h2 className="text-sm font-bold text-[var(--ink)]">Profile Overview</h2>
                <p className="text-xs text-[var(--muted)]">Your active studio identity and role.</p>
              </div>
              <Link to={profilePath}>
                <Button variant="secondary" size="sm">Edit Full Profile</Button>
              </Link>
            </div>
            <dl className="grid sm:grid-cols-3 gap-4 text-xs">
              <div>
                <dt className="text-[var(--muted)]">Name</dt>
                <dd className="mt-1 font-semibold text-[var(--ink)]">{user?.name || 'Studio Member'}</dd>
              </div>
              <div>
                <dt className="text-[var(--muted)]">Email</dt>
                <dd className="mt-1 font-mono text-[var(--ink)]">{user?.email || '—'}</dd>
              </div>
              <div>
                <dt className="text-[var(--muted)]">Role</dt>
                <dd className="mt-1">
                  <Badge tone="neutral">{user ? ROLE_LABELS[user.role] || 'Homeowner' : 'Homeowner'}</Badge>
                </dd>
              </div>
            </dl>
          </Card>
        </Tabs.Content>

        <Tabs.Content value="account" className="space-y-4 focus:outline-none">
          <Card padding="lg" className="space-y-4 bg-[var(--surface-1)] border-[var(--border)]">
            <div className="flex items-center gap-2 border-b border-[var(--border)] pb-3">
              <KeyRound className="h-4 w-4 text-[var(--accent)]" />
              <h2 className="text-sm font-bold text-[var(--ink)]">Change Password</h2>
            </div>

            <form onSubmit={handlePasswordSubmit} className="space-y-3.5">
              {error && (
                <div role="alert" className="p-2.5 rounded-[6px] bg-red-500/10 border border-red-500/30 text-xs text-danger">
                  {error}
                </div>
              )}
              {success && (
                <div role="status" className="p-2.5 rounded-[6px] bg-emerald-500/10 border border-emerald-500/30 text-xs text-success flex items-center gap-1.5">
                  <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
                  <span>{success}</span>
                </div>
              )}

              <Input
                label="Current Password"
                type="password"
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                autoComplete="current-password"
                required
              />
              <Input
                label="New Password"
                type="password"
                hint="Minimum 8 characters"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                autoComplete="new-password"
                required
              />
              <Input
                label="Confirm New Password"
                type="password"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                autoComplete="new-password"
                required
              />

              <div className="flex justify-end">
                <Button type="submit" variant="primary" size="sm" loading={busy} disabled={busy}>
                  Update Password
                </Button>
              </div>
            </form>
          </Card>

          <Card padding="lg" className="space-y-3 bg-[var(--surface-1)] border-[var(--border)]">
            <div className="flex items-center justify-between gap-3">
              <div className="flex items-center gap-2 text-xs text-[var(--muted)]">
                <Shield className="h-4 w-4 shrink-0" />
                <span>
                  Your projects and uploaded plot images stay private to your account unless you share them.
                </span>
              </div>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => void logout()}
                leftIcon={<LogOut className="h-3.5 w-3.5" />}
              >
                Sign Out
              </Button>
            </div>
          </Card>
        </Tabs.Content>

        <Tabs.Content value="security" className="focus:outline-none">
          <SecuritySection />
        </Tabs.Content>

        <Tabs.Content value="notifications" className="focus:outline-none">
          <Card padding="lg" className="space-y-4 bg-[var(--surface-1)] border-[var(--border)]">
            <div className="flex items-center justify-between border-b border-[var(--border)] pb-3">
              <div className="flex items-center gap-2">
                <Bell className="h-4 w-4 text-[var(--accent)]" />
                <div>
                  <h2 className="text-base font-semibold text-[var(--ink)]">Emails you get</h2>
                  <p className="text-sm text-[var(--muted)]">Everything also appears in your feed on the site.</p>
                </div>
              </div>
              <Link to={notificationsPath}>
                <Button variant="secondary" size="sm">Open Feed</Button>
              </Link>
            </div>

            <div className="divide-y divide-[var(--border)]">
              {([
                { key: 'designs', title: 'My designs', desc: 'A design is ready, someone commented, or an architect finished a review.' },
                { key: 'people', title: 'Messages and work', desc: 'Messages, shared designs, bids, quotations, milestones and consultations.' },
              ] as const).map((item) => (
                <label key={item.key} className="flex min-h-14 cursor-pointer items-center justify-between gap-4 py-3">
                  <span>
                    <span className="block text-[15px] font-medium text-[var(--ink)]">{item.title}</span>
                    <span className="block text-sm text-[var(--muted)]">{item.desc}</span>
                  </span>
                  <input
                    type="checkbox"
                    disabled={!mail}
                    checked={mail?.[item.key] ?? false}
                    onChange={(e) => void saveMail({ [item.key]: e.target.checked })}
                    className="h-5 w-5 rounded accent-[var(--accent)]"
                  />
                </label>
              ))}
              <p className="py-3 text-sm text-[var(--muted)]">
                Security, payment, verification and complaint emails are always sent.
              </p>
            </div>
            {mailNote && <p role="status" className="text-sm text-[var(--text-2)]">{mailNote}</p>}
          </Card>
        </Tabs.Content>

        <Tabs.Content value="appearance" className="focus:outline-none">
          <Card padding="lg" className="space-y-3 bg-[var(--surface-1)] border-[var(--border)]">
            <div className="flex items-center gap-2 border-b border-[var(--border)] pb-3">
              <Monitor className="h-4 w-4 text-[var(--accent)]" />
              <h2 className="text-sm font-bold text-[var(--ink)]">Appearance</h2>
            </div>
            <p className="text-xs text-[var(--muted)]">
              Choose dark, light, or follow your operating system setting. Architectural plan sheets stay crisp white.
            </p>
            <div className="inline-flex rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] p-0.5 text-xs">
              {(
                [
                  { id: 'system', label: 'System', Icon: Monitor },
                  { id: 'light', label: 'Light', Icon: Sun },
                  { id: 'dark', label: 'Dark', Icon: Moon },
                ] as Array<{ id: ThemePreference; label: string; Icon: React.ElementType }>
              ).map(({ id, label, Icon }) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => setPreference(id)}
                  aria-pressed={preference === id}
                  className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-[6px] font-medium cursor-pointer transition-colors ${
                    preference === id
                      ? 'bg-[var(--surface-1)] text-[var(--ink)] border border-[var(--border)]'
                      : 'text-[var(--muted)] hover:text-[var(--ink)]'
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  <span>{label}</span>
                </button>
              ))}
            </div>
          </Card>
        </Tabs.Content>

        <Tabs.Content value="billing" className="focus:outline-none">
          <Card padding="lg" className="space-y-3 bg-[var(--surface-1)] border-[var(--border)]">
            <div className="flex items-center justify-between border-b border-[var(--border)] pb-3">
              <div className="flex items-center gap-2">
                <CreditCard className="h-4 w-4 text-[var(--accent)]" />
                <h2 className="text-sm font-bold text-[var(--ink)]">Billing & Plans</h2>
              </div>
              <Badge tone="neutral">Coming soon</Badge>
            </div>
            <p className="text-xs text-[var(--muted)]">
              Subscription plans, invoices, and usage quotas will be managed here in Release 2.
            </p>
          </Card>
        </Tabs.Content>
      </Tabs.Root>
    </div>
  );
};
