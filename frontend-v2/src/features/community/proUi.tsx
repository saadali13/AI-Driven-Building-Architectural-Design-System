import React from 'react';
import { BadgeCheck, Crown } from 'lucide-react';

/** Small shared pieces for the marketplace directory, profile and compare views. */

const AVATAR_COLORS = ['#0F1B2D', '#0F766E', '#B4532A', '#1E3A5F', '#15803D', '#334155'];
export const STAR_LABELS: Record<number, string> = { 1: 'Poor', 2: 'Fair', 3: 'Good', 4: 'Very good', 5: 'Excellent' };

export function getAvatarColor(seed: string): string {
  let h = 0;
  for (const ch of seed) h = (h * 31 + ch.codePointAt(0)!) >>> 0;
  return AVATAR_COLORS[h % AVATAR_COLORS.length];
}

export function getInitials(name: string): string {
  const parts = (name || 'P').trim().split(/\s+/).filter(Boolean);
  if (parts.length >= 2) return `${Array.from(parts[0])[0] || ''}${Array.from(parts[1])[0] || ''}`.toUpperCase();
  return (Array.from(name.trim() || 'P')[0] || 'P').toUpperCase();
}

/** Accepts ISO strings and the server's epoch seconds. */
export function toDate(v: unknown): Date | null {
  if (v === null || v === undefined || v === '') return null;
  const n = typeof v === 'number' ? v : Number(v);
  const d = Number.isFinite(n) ? new Date(n < 1e12 ? n * 1000 : n) : new Date(String(v));
  return isNaN(d.getTime()) ? null : d;
}

export function formatRelativeDate(v: unknown): string {
  const d = toDate(v);
  if (!d) return '';
  const days = Math.floor((Date.now() - d.getTime()) / 86_400_000);
  if (days <= 0) return 'Today';
  if (days === 1) return 'Yesterday';
  if (days < 30) return `${days} days ago`;
  const months = Math.floor(days / 30);
  if (months < 12) return `${months} mo ago`;
  return `${Math.floor(months / 12)} yr ago`;
}

export function formatDate(v: unknown): string {
  const d = toDate(v);
  return d ? d.toLocaleDateString('en-PK', { day: 'numeric', month: 'short', year: 'numeric' }) : '';
}

/** A day as a date box wants it, in the person's own time zone: isoDay(30) is thirty days from now. */
export function isoDay(plusDays = 0): string {
  const d = new Date();
  d.setDate(d.getDate() + plusDays);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

/** What a job may cost, in words. A homeowner who gave no budget did not say "Rs 0". */
export function budgetText(j: any): string {
  const lo = Number(j?.budget_min ?? j?.budget_min_pkr ?? 0), hi = Number(j?.budget_max ?? j?.budget_max_pkr ?? 0);
  const rs = (n: number) => `Rs ${n.toLocaleString('en-PK')}`;
  if (lo && hi) return lo === hi ? rs(lo) : `${rs(lo)} to ${rs(hi)}`;
  return hi ? `up to ${rs(hi)}` : lo ? `from ${rs(lo)}` : 'budget not given';
}

export function listingRating(l: any): number | null {
  const r = l?.rating_avg ?? l?.rating;
  return r === null || r === undefined ? null : Number(r);
}

export function listingReviewCount(l: any): number {
  return Number(l?.reviews_count ?? l?.review_count ?? (typeof l?.reviews === 'number' ? l.reviews : 0)) || 0;
}

export function ownerName(l: any): string {
  return l?.owner?.name || l?.owner_name || 'Professional';
}

/** What the verification proves, in the homeowner's words. */
export function verifiedLabel(v: any): string {
  const kind = String(v?.kind || '');
  if (kind === 'architect') return 'PCATP verified';
  if (kind === 'contractor') return 'PEC verified';
  if (kind) return 'Verified';
  return 'Verified';
}

/** Professional or Studio plan holder (listed first in the marketplace). */
export const ProBadge: React.FC<{ pro?: boolean; size?: 'sm' | 'md' }> = ({ pro, size = 'sm' }) => {
  if (!pro) return null;
  return (
    <span
      title="Professional plan member"
      className={`inline-flex items-center gap-1 rounded-full border border-[var(--accent)]/50 text-[var(--ink)] font-semibold shrink-0 ${
        size === 'md' ? 'px-2.5 py-1 text-xs' : 'px-2 py-0.5 text-[11px]'
      }`}
    >
      <Crown className={size === 'md' ? 'h-4 w-4' : 'h-3.5 w-3.5'} aria-hidden="true" />
      Pro
    </span>
  );
};

export const VerifiedBadge: React.FC<{ verified: any; size?: 'sm' | 'md' }> = ({ verified, size = 'sm' }) => {
  if (!verified) return null;
  const until = verified?.valid_until ? formatDate(verified.valid_until) : '';
  return (
    <span
      title={until ? `Registration checked by ArchiCraft · valid until ${until}` : 'Registration checked by ArchiCraft'}
      className={`inline-flex items-center gap-1 rounded-full bg-[var(--primary-soft)] text-[var(--primary)] font-semibold shrink-0 ${
        size === 'md' ? 'px-2.5 py-1 text-xs' : 'px-2 py-0.5 text-[11px]'
      }`}
    >
      <BadgeCheck className={size === 'md' ? 'h-4 w-4' : 'h-3.5 w-3.5'} aria-hidden="true" />
      {verifiedLabel(verified)}
    </span>
  );
};

export const Avatar: React.FC<{ name: string; size?: number; photo?: string | null }> = ({ name, size = 44, photo }) => {
  const [broken, setBroken] = React.useState(false);
  if (photo && !broken) {
    return (
      <img
        src={photo}
        alt=""
        onError={() => setBroken(true)}
        style={{ width: size, height: size }}
        className="rounded-full object-cover border border-[var(--border)] shrink-0"
      />
    );
  }
  return (
    <div
      aria-hidden="true"
      style={{ width: size, height: size, backgroundColor: getAvatarColor(name), fontSize: Math.round(size * 0.34) }}
      className="rounded-full text-white font-bold flex items-center justify-center shrink-0 select-none"
    >
      {getInitials(name)}
    </div>
  );
};

/** Stars with fractional fill. Each instance gets its own clip ids, so many can share a page. */
export function StarDisplay({ rating, size = 'sm' }: { rating: number; size?: 'sm' | 'md' | 'lg' }) {
  const base = React.useId().replace(/:/g, '');
  const dim = size === 'lg' ? 22 : size === 'md' ? 17 : 13;
  return (
    <span className="inline-flex items-center gap-px" role="img" aria-label={`${rating.toFixed(1)} out of 5 stars`}>
      {[1, 2, 3, 4, 5].map((n) => {
        const pct = Math.round(Math.min(1, Math.max(0, rating - (n - 1))) * 100);
        const uid = `st-${base}-${n}`;
        return (
          <svg key={n} width={dim} height={dim} viewBox="0 0 24 24" aria-hidden="true" focusable="false">
            <defs>
              <clipPath id={uid}>
                <rect x="0" y="0" width={`${pct}%`} height="24" />
              </clipPath>
            </defs>
            <path d="M12 17.27L18.18 21l-1.64-7.03L22 9.24l-7.19-.61L12 2 9.19 8.63 2 9.24l5.46 4.73L5.82 21z" fill="#d6d3cd" />
            <path
              d="M12 17.27L18.18 21l-1.64-7.03L22 9.24l-7.19-.61L12 2 9.19 8.63 2 9.24l5.46 4.73L5.82 21z"
              fill="#D97706"
              clipPath={`url(#${uid})`}
            />
          </svg>
        );
      })}
    </span>
  );
}

/** Rating summary used on cards and in the profile header. */
export const RatingLine: React.FC<{ listing: any; size?: 'sm' | 'md' }> = ({ listing, size = 'sm' }) => {
  const rating = listingRating(listing);
  const count = listingReviewCount(listing);
  if (!count || rating === null) {
    return (
      <span className="inline-flex items-center px-2 py-0.5 rounded-full bg-[var(--accent-soft)] text-[var(--accent)] text-[11px] font-semibold">
        New on ArchiCraft
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5">
      <StarDisplay rating={rating} size={size === 'md' ? 'md' : 'sm'} />
      <span className="text-xs font-semibold text-ink-900 tabular-nums">{rating.toFixed(1)}</span>
      <span className="text-xs text-[var(--text-2)] tabular-nums">
        ({count} review{count === 1 ? '' : 's'})
      </span>
    </span>
  );
};

/** Accessible radio-group star picker. */
export function StarPicker({ value, onChange }: { value: number; onChange: (n: number) => void }) {
  const [hover, setHover] = React.useState(0);
  const name = React.useId();
  return (
    <fieldset className="border-0 p-0 m-0">
      <legend className="text-xs text-[var(--text-2)] mb-1">Your rating</legend>
      <div className="flex items-center gap-1" onMouseLeave={() => setHover(0)}>
        {[1, 2, 3, 4, 5].map((n) => {
          const filled = n <= (hover || value);
          return (
            <label key={n} className="cursor-pointer" title={STAR_LABELS[n]}>
              <input
                type="radio"
                name={name}
                value={n}
                checked={value === n}
                onChange={() => onChange(n)}
                className="sr-only peer"
                aria-label={`${n} star${n > 1 ? 's' : ''}, ${STAR_LABELS[n]}`}
              />
              <svg
                width={24}
                height={24}
                viewBox="0 0 24 24"
                aria-hidden="true"
                focusable="false"
                onMouseEnter={() => setHover(n)}
                className="block rounded peer-focus-visible:ring-2 peer-focus-visible:ring-[var(--primary)]"
              >
                <path
                  d="M12 17.27L18.18 21l-1.64-7.03L22 9.24l-7.19-.61L12 2 9.19 8.63 2 9.24l5.46 4.73L5.82 21z"
                  fill={filled ? '#D97706' : '#d6d3cd'}
                />
              </svg>
            </label>
          );
        })}
        <span className="ml-1 text-xs text-[var(--text-2)]">{STAR_LABELS[hover || value]}</span>
      </div>
    </fieldset>
  );
}

/** Splits a listing description into an intro and "Label: value" facts written as bullet points ("•"). */
export function parseAbout(text: string): { intro: string; facts: Array<{ label: string; value: string }>; extra: string[] } {
  const raw = String(text || '').trim();
  if (!raw.includes('•')) return { intro: raw, facts: [], extra: [] };
  const [head, ...rest] = raw.split('•');
  const facts: Array<{ label: string; value: string }> = [];
  const extra: string[] = [];
  for (const part of rest) {
    const p = part.trim();
    if (!p) continue;
    const m = p.match(/^([^:]{2,40}):\s*(.+)$/);
    if (m) facts.push({ label: m[1].trim(), value: m[2].trim() });
    else extra.push(p);
  }
  // a heading such as "Core Credentials & Practice Details:" at the end of the intro is shown as the facts' title
  return { intro: head.trim().replace(/\s*[A-Z][^.]{3,60}:\s*$/, '').trim(), facts, extra };
}

/** Pulls a short first sentence for cards. */
export function firstSentence(text: string, max = 150): string {
  const t = String(text || '').split('•')[0].trim();
  // a real sentence end: ". " followed by a capital, after at least 60 characters (so "Ltd." or "Pvt." don't end it)
  const m = t.match(/^(.{60,}?[.!?])\s+(?=[A-Z])/);
  const s = m ? m[1] : t;
  return s.length > max ? `${s.slice(0, max - 1).trimEnd()}…` : s;
}
