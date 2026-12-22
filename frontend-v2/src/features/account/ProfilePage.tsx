import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { BadgeCheck, Lock, MapPin, RefreshCw, Save, Store } from 'lucide-react';
import { Badge, Button, Card, Input, PageHeader, Skeleton, Toast } from '../../design-system';
import { apiService } from '../../services/apiService';
import { ROLE_LABELS } from '../../auth/permissions';
import { normalizeRole } from '../../auth/authService';
import { normalizePhone, trimInput } from '../../utils/postel';

const PAKISTAN_CITIES = [
  'Lahore',
  'Islamabad',
  'Rawalpindi',
  'Karachi',
  'Faisalabad',
  'Multan',
  'Peshawar',
  'Sialkot',
  'Gujranwala',
  'Bahawalpur',
  'Quetta',
  'Hyderabad',
];

const AVATAR_COLORS = [
  '#0F1B2D',
  '#0F766E',
  '#B4532A',
  '#1E3A5F',
  '#4338CA',
  '#15803D',
  '#7C2D12',
];

function getAvatarColor(seed: string): string {
  let h = 0;
  for (const ch of seed) {
    h = (h * 31 + ch.codePointAt(0)!) >>> 0;
  }
  return AVATAR_COLORS[h % AVATAR_COLORS.length];
}

function getInitials(nameOrEmail: string): string {
  const clean = (nameOrEmail || 'U').trim();
  const parts = clean.split(/\s+/).filter(Boolean);
  if (parts.length >= 2) {
    const a = Array.from(parts[0])[0] || '';
    const b = Array.from(parts[1])[0] || '';
    return `${a}${b}`.toUpperCase();
  }
  return (Array.from(clean)[0] || 'U').toUpperCase();
}

export const ProfilePage: React.FC = () => {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [profile, setProfile] = useState<any>(null);

  const [name, setName] = useState('');
  const [phone, setPhone] = useState('');
  const [city, setCity] = useState('');
  const [bio, setBio] = useState('');

  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);
  const [toast, setToast] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiService.getMyProfile();
      setProfile(data);
      setName(data?.name || '');
      setPhone(data?.phone || '');
      setCity(data?.city || '');
      setBio(data?.bio || '');
    } catch (e: any) {
      setError(e?.message || 'Could not load profile.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const t = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(t);
  }, [load]);

  const isDirty = useMemo(() => {
    if (!profile) return false;
    return (
      name !== (profile.name || '') ||
      phone !== (profile.phone || '') ||
      city !== (profile.city || '') ||
      bio !== (profile.bio || '')
    );
  }, [profile, name, phone, city, bio]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (saving || !isDirty) return;
    let normalizedPhone = trimInput(phone);
    if (normalizedPhone) {
      const phoneCheck = normalizePhone(normalizedPhone);
      if (!phoneCheck.ok) {
        setFieldErrors({ phone: phoneCheck.error || 'Check the phone number format.' });
        return;
      }
      normalizedPhone = phoneCheck.display || phoneCheck.value || normalizedPhone;
    }
    setSaving(true);
    setFieldErrors({});
    setError(null);
    setToast(null);
    try {
      const res = await apiService.updateMyProfile({
        name: trimInput(name),
        phone: normalizedPhone,
        city: trimInput(city),
        bio: trimInput(bio),
      });
      setProfile(res);
      setName(res?.name ?? name.trim());
      setPhone(res?.phone ?? phone.trim());
      setCity(res?.city ?? city.trim());
      setBio(res?.bio ?? bio.trim());
      setToast({ type: 'success', msg: 'Profile updated.' });
    } catch (e: any) {
      if (e?.field_errors && typeof e.field_errors === 'object') {
        setFieldErrors(e.field_errors);
      } else {
        setError(e?.message || 'Could not update profile.');
      }
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="space-y-4 max-w-[1200px]">
        <Skeleton className="h-10 w-1/2" />
        <Skeleton className="h-28 w-full rounded-[12px]" />
        <Skeleton className="h-64 w-full rounded-[12px]" />
      </div>
    );
  }

  const normRole = normalizeRole(profile?.role);
  const isPro = normRole === 'architect' || normRole === 'contractor' || normRole === 'provider';
  const verifyPath =
    normRole === 'architect'
      ? '/app/architect/verification'
      : normRole === 'contractor'
      ? '/app/contractor/verification'
      : '/app/provider/verification';
  const listingsPath =
    normRole === 'architect'
      ? '/app/architect/listings'
      : normRole === 'contractor'
      ? '/app/contractor/listings'
      : '/app/provider/services';

  const used = Number(profile?.designs_today ?? 0);
  const limit = Number(profile?.daily_limit ?? 20);
  const pct = limit > 0 ? Math.min(100, Math.round((used / limit) * 100)) : 0;
  const avatarBg = getAvatarColor(profile?.name || profile?.email || 'U');

  return (
    <div className="space-y-6 max-w-[1200px]">
      {toast && (
        <Toast
          tone={toast.type === 'error' ? 'danger' : 'success'}
          title={toast.msg}
          onDismiss={() => setToast(null)}
        />
      )}

      <PageHeader
        title="Profile"
        description="Manage your display details, city, bio, and daily design allowance."
      />

      {error && (
        <Card padding="md" className="border-danger/40 bg-red-50/40 flex items-center justify-between gap-2">
          <p className="text-xs text-danger">{error}</p>
          <Button variant="secondary" size="sm" onClick={() => void load()} leftIcon={<RefreshCw className="h-3.5 w-3.5" />}>
            Retry
          </Button>
        </Card>
      )}

      {profile && (
        <>
          {/* Header Card */}
          <Card padding="lg" className="bg-white">
            <div className="flex flex-wrap items-center gap-4 min-w-0">
              <div
                className="h-16 w-16 rounded-full text-white font-bold text-xl flex items-center justify-center shrink-0 select-none"
                style={{ backgroundColor: avatarBg }}
                aria-hidden="true"
              >
                {getInitials(profile.name || profile.email || 'U')}
              </div>
              <div className="space-y-1 min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2 min-w-0">
                  <h2 className="text-base font-bold text-ink-900 break-words min-w-0">
                    {profile.name || 'ArchiCraft User'}
                  </h2>
                  <Badge tone="accent">{ROLE_LABELS[normRole]}</Badge>
                  {profile.verified ? (
                    <Badge tone="success">
                      <BadgeCheck className="h-3 w-3" /> Verified
                    </Badge>
                  ) : isPro ? (
                    <Link
                      to={verifyPath}
                      className="text-xs font-semibold text-accent hover:underline"
                    >
                      Get verified →
                    </Link>
                  ) : null}
                </div>
                <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-500">
                  <span className="break-all">{profile.email}</span>
                  {profile.city && (
                    <span className="inline-flex items-center gap-1 text-ink-700">
                      <MapPin className="h-3 w-3 shrink-0" />
                      <span className="break-words">{profile.city}</span>
                    </span>
                  )}
                </div>
                {profile.created_at && (
                  <p className="text-[11px] font-mono text-slate-500">
                    Member since {new Date(Number(profile.created_at) * 1000).toLocaleDateString()}
                  </p>
                )}
              </div>
            </div>
          </Card>

          {/* Inline Edit Form */}
          <Card padding="lg" className="bg-white space-y-5">
            <h3 className="text-sm font-bold text-ink-900">Edit profile</h3>
            <form onSubmit={handleSave} className="space-y-4" noValidate>
              <div className="grid sm:grid-cols-2 gap-4">
                <Input
                  label="Name"
                  value={name}
                  onChange={(e) => {
                    setName(e.target.value);
                    setFieldErrors((f) => ({ ...f, name: '' }));
                  }}
                  error={fieldErrors.name}
                  required
                />

                <div className="space-y-1">
                  <Input
                    label="Phone"
                    type="tel"
                    placeholder="0300 1234567"
                    value={phone}
                    onChange={(e) => {
                      setPhone(e.target.value);
                      setFieldErrors((f) => ({ ...f, phone: '' }));
                    }}
                    error={fieldErrors.phone}
                  />
                  <p className="text-[11px] text-slate-500 flex items-center gap-1">
                    <Lock className="h-3 w-3 shrink-0" />
                    <span>Your phone number is private. It is not shown on your profile or listing.</span>
                  </p>
                </div>
              </div>

              <div>
                <Input
                  label="City"
                  list="pk-cities-datalist"
                  placeholder="e.g. Lahore"
                  value={city}
                  onChange={(e) => {
                    setCity(e.target.value);
                    setFieldErrors((f) => ({ ...f, city: '' }));
                  }}
                  error={fieldErrors.city}
                />
                <datalist id="pk-cities-datalist">
                  {PAKISTAN_CITIES.map((c) => (
                    <option key={c} value={c} />
                  ))}
                </datalist>
              </div>

              <div className="space-y-1.5">
                <div className="flex items-center justify-between">
                  <label htmlFor="profile-bio" className="block text-xs font-semibold text-ink-900">
                    About you
                  </label>
                  <span className="text-[11px] font-mono text-slate-500 tabular-nums">
                    {bio.length}/500
                  </span>
                </div>
                <textarea
                  id="profile-bio"
                  rows={3}
                  maxLength={500}
                  value={bio}
                  onChange={(e) => {
                    setBio(e.target.value);
                    setFieldErrors((f) => ({ ...f, bio: '' }));
                  }}
                  placeholder="Tell homeowners or collaborators about your background or project focus..."
                  className="w-full rounded-[6px] border border-line bg-surface px-3 py-2 text-xs text-ink-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                />
                {fieldErrors.bio && (
                  <p className="text-xs text-danger">{fieldErrors.bio}</p>
                )}
              </div>

              <div className="flex justify-end pt-1">
                <Button
                  type="submit"
                  variant="primary"
                  size="sm"
                  loading={saving}
                  disabled={saving || !isDirty || !name.trim()}
                  leftIcon={<Save className="h-3.5 w-3.5" />}
                >
                  Save changes
                </Button>
              </div>
            </form>
          </Card>

          {/* Usage Card */}
          <Card padding="lg" className="bg-white space-y-2.5">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold text-ink-900">Designs today</span>
              <span className="font-mono text-ink-700 tabular-nums">
                {used} / {limit}
              </span>
            </div>
            <div className="h-2 rounded-full bg-[#FAF8F5] border border-line overflow-hidden">
              <div className="h-full bg-accent transition-all duration-300" style={{ width: `${pct}%` }} />
            </div>
          </Card>

          {/* Professionals Public Listing Card */}
          {isPro && (
            <Card padding="lg" className="bg-white flex flex-wrap items-center justify-between gap-4">
              <div className="space-y-1 min-w-0">
                <div className="flex items-center gap-2">
                  <Store className="h-4 w-4 text-accent shrink-0" />
                  <h3 className="text-sm font-bold text-ink-900">Your public listing</h3>
                </div>
                <p className="text-xs text-slate-500">
                  {profile.verified
                    ? 'Your account is verified — manage how homeowners find you in the directory.'
                    : 'Complete credential verification to publish your listing in the public directory.'}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2 shrink-0">
                <Link to={verifyPath}>
                  <Button variant="secondary" size="sm">
                    {profile.verified ? 'Verification status' : 'Get verified'}
                  </Button>
                </Link>
                <Link to={listingsPath}>
                  <Button variant="primary" size="sm">
                    {profile.verified ? 'Manage My Listings' : 'Create your listing'}
                  </Button>
                </Link>
              </div>
            </Card>
          )}
        </>
      )}
    </div>
  );
};
