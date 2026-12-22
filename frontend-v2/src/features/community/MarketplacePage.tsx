import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Building2, Check, Clock, ClipboardCheck, MapPin, MessageSquare, Plus, Search, Wallet, X } from 'lucide-react';
import { Button, Card, EmptyState, ErrorBanner, PageHeader, Skeleton, Toast } from '../../design-system';
import { useAuth } from '../../auth/useAuth';
import { CommunityApiError, communityApi } from '../../services/communityApi';
import { usePublicConfig } from '../../services/publicConfig';
import { useUnreadMessagesCount } from '../../services/useUnreadMessages';
import { ProfessionalProfileDialog, type ProfileTab } from './ProfessionalProfileDialog';
import { CompareDialog } from './CompareDialog';
import { MessagesPage } from './MessagesPage';
import { Avatar, ProBadge, RatingLine, VerifiedBadge, firstSentence, listingRating, ownerName } from './proUi';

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
];

const MAX_COMPARE = 3;
const PAGE_SIZE = 12;

export const MarketplacePage: React.FC<{
  publicView?: boolean;
  initialCategory?: string;
  pageTitle?: string;
  pageDescription?: string;
}> = ({ publicView = false, initialCategory = '', pageTitle, pageDescription }) => {
  const { user, isAuthenticated } = useAuth();
  const publicConfig = usePublicConfig();
  const unreadMessages = useUnreadMessagesCount();
  const [searchParams, setSearchParams] = useSearchParams();
  const showTabs = !publicView && isAuthenticated;
  const activeTab: 'find' | 'conversations' =
    showTabs && searchParams.get('tab') === 'conversations' ? 'conversations' : 'find';

  const [category, setCategory] = useState(() => searchParams.get('category') ?? initialCategory);
  const [city, setCity] = useState(() => searchParams.get('city') ?? '');
  const [q, setQ] = useState(() => searchParams.get('q') ?? '');
  const [verifiedOnly, setVerifiedOnly] = useState(() => searchParams.get('verified') === '1');
  const [sortBy, setSortBy] = useState<'featured' | 'rating' | 'newest'>(() => {
    const s = searchParams.get('sort');
    return s === 'rating' || s === 'newest' ? s : 'featured';
  });
  const [visibleCount, setVisibleCount] = useState(PAGE_SIZE);

  const [items, setItems] = useState<any[]>([]);
  const [categories, setCategories] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [featureClosed, setFeatureClosed] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [profile, setProfile] = useState<{ id: string | number; tab: ProfileTab } | null>(null);
  const [compareIds, setCompareIds] = useState<Array<string | number>>([]);
  const [compareOpen, setCompareOpen] = useState(false);
  const [toast, setToast] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);
  const showToast = useCallback((t: { type: 'success' | 'error'; msg: string }) => setToast(t), []);

  const syncUrlParams = useCallback(
    (next: { category?: string; city?: string; q?: string; verifiedOnly?: boolean; sortBy?: string }) => {
      if (activeTab === 'conversations') return;
      const p = new URLSearchParams();
      if (next.category && next.category !== initialCategory) p.set('category', next.category);
      if (next.city?.trim()) p.set('city', next.city.trim());
      if (next.q?.trim()) p.set('q', next.q.trim());
      if (next.verifiedOnly) p.set('verified', '1');
      if (next.sortBy && next.sortBy !== 'featured') p.set('sort', next.sortBy);
      setSearchParams(p, { replace: true });
    },
    [activeTab, initialCategory, setSearchParams]
  );

  const switchTab = (nextTab: 'find' | 'conversations') => {
    if (nextTab === 'conversations') {
      const p = new URLSearchParams();
      p.set('tab', 'conversations');
      const conv = searchParams.get('conversation');
      if (conv) p.set('conversation', conv);
      setSearchParams(p, { replace: true });
    } else {
      syncUrlParams({ category, city, q, verifiedOnly, sortBy });
      const p = new URLSearchParams();
      if (category && category !== initialCategory) p.set('category', category);
      if (city.trim()) p.set('city', city.trim());
      if (q.trim()) p.set('q', q.trim());
      if (verifiedOnly) p.set('verified', '1');
      if (sortBy !== 'featured') p.set('sort', sortBy);
      setSearchParams(p, { replace: true });
    }
  };

  const load = useCallback(async () => {
    setLoading(true);
    setFeatureClosed(false);
    setLoadError(null);
    try {
      const res = await communityApi.getMarketplaceListings({
        category: category || undefined,
        city: city.trim() || undefined,
        q: q.trim() || undefined,
      });
      setItems(res.items || []);
      if (Array.isArray(res.categories)) setCategories(res.categories);
    } catch (err: any) {
      if (err instanceof CommunityApiError && err.status === 403 && err.feature === 'feature_marketplace') {
        setFeatureClosed(true);
      } else {
        setLoadError(err?.message || 'Could not load marketplace listings.');
      }
      setItems([]);
    } finally {
      setLoading(false);
    }
  }, [category, city, q]);

  useEffect(() => {
    syncUrlParams({ category, city, q, verifiedOnly, sortBy });
  }, [category, city, q, verifiedOnly, sortBy, syncUrlParams]);

  useEffect(() => {
    void Promise.resolve().then(load);
  }, [load]);

  const filteredItems = useMemo(() => {
    let list = [...items];
    if (verifiedOnly) {
      list = list.filter((l) => Boolean(l.verified));
    }
    if (sortBy === 'rating') {
      list.sort((a, b) => (listingRating(b) ?? 0) - (listingRating(a) ?? 0));
    } else if (sortBy === 'newest') {
      list.sort((a, b) => Number(b.created_at ?? b.id ?? 0) - Number(a.created_at ?? a.id ?? 0));
    }
    return list;
  }, [items, verifiedOnly, sortBy]);

  const visibleItems = filteredItems.slice(0, visibleCount);
  const remainingCount = Math.max(0, filteredItems.length - visibleItems.length);

  const openProfile = (id: string | number, tab: ProfileTab = 'message') => setProfile({ id, tab });

  const toggleCompare = (id: string | number) => {
    setCompareIds((prev) => {
      if (prev.some((x) => String(x) === String(id))) return prev.filter((x) => String(x) !== String(id));
      if (prev.length >= MAX_COMPARE) {
        setToast({ type: 'error', msg: `You can compare up to ${MAX_COMPARE} at a time.` });
        return prev;
      }
      return [...prev, id];
    });
  };
  const compareItems = compareIds
    .map((id) => items.find((l) => String(l.id) === String(id)))
    .filter(Boolean) as any[];

  const clearFilters = () => {
    setCategory(initialCategory);
    setCity('');
    setQ('');
    setVerifiedOnly(false);
    setSortBy('featured');
    setVisibleCount(PAGE_SIZE);
  };

  if (publicConfig?.feature_marketplace === false || featureClosed) {
    return (
      <div className={publicView ? 'max-w-5xl mx-auto py-12 px-4' : 'space-y-6'}>
        <PageHeader
          title={pageTitle || 'Professional Marketplace'}
          description={pageDescription || 'Browse verified architects, engineers, contractors, and material suppliers across Pakistan.'}
        />
        <Card padding="lg" className="rounded-[12px] mt-4">
          <EmptyState
            icon={<Clock className="h-5 w-5" />}
            title="Marketplace is switched off"
            description="Marketplace is switched off by the site admin."
          />
        </Card>
      </div>
    );
  }

  const roleNoun =
    category === 'architects'
      ? 'architects'
      : category === 'contractors'
      ? 'contractors'
      : 'professionals';
  const emptyTitle = city.trim()
    ? `No ${roleNoun} listed in ${city.trim()} yet`
    : `No ${roleNoun} listed yet`;
  const hasFilters = Boolean(q.trim() || city.trim() || verifiedOnly || category !== initialCategory);

  return (
    <div
      className={`${publicView ? 'max-w-6xl mx-auto py-10 px-4 space-y-6' : 'space-y-6'} ${compareItems.length ? 'pb-24' : ''}`}
    >
      {toast && (
        <Toast
          tone={toast.type === 'error' ? 'danger' : 'success'}
          title={toast.msg}
          onDismiss={() => setToast(null)}
        />
      )}

      <PageHeader
        title={pageTitle || 'Professional Marketplace'}
        description={pageDescription || 'Connect with verified architects and contractors, compare profiles, and message directly.'}
      />

      {loadError && <ErrorBanner message={loadError} onRetry={() => void load()} />}

      {showTabs && (
        <div role="tablist" aria-label="Marketplace sections" className="inline-flex p-1 rounded-xl bg-white border border-line gap-1">
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'find'}
            onClick={() => switchTab('find')}
            className={`inline-flex items-center gap-2 px-4 min-h-[40px] rounded-lg text-xs font-semibold cursor-pointer transition-colors ${
              activeTab === 'find' ? 'bg-ink-900 text-white' : 'text-slate-600 hover:text-ink-900'
            }`}
          >
            <Building2 className="h-3.5 w-3.5" aria-hidden="true" />
            Find professionals
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'conversations'}
            onClick={() => switchTab('conversations')}
            className={`inline-flex items-center gap-2 px-4 min-h-[40px] rounded-lg text-xs font-semibold cursor-pointer transition-colors ${
              activeTab === 'conversations' ? 'bg-ink-900 text-white' : 'text-slate-600 hover:text-ink-900'
            }`}
          >
            <MessageSquare className="h-3.5 w-3.5" aria-hidden="true" />
            Conversations
            {unreadMessages > 0 && (
              <span
                className={`px-1.5 py-0.5 rounded-full text-[10px] font-mono font-bold tabular-nums leading-none ${
                  activeTab === 'conversations' ? 'bg-[var(--accent)] text-white' : 'bg-[var(--primary)] text-white'
                }`}
              >
                {unreadMessages}
              </span>
            )}
          </button>
        </div>
      )}

      {activeTab === 'conversations' ? (
        <MessagesPage embedded onFindPros={() => switchTab('find')} />
      ) : (
        <>
      {/* Filters Bar */}
      <Card padding="md" className="rounded-[12px] bg-white space-y-3">
        <div className="flex flex-wrap gap-2.5 items-center">
          <div className="relative flex-1 min-w-[190px]">
            <Search className="h-3.5 w-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              type="search"
              aria-label="Search professionals or services"
              value={q}
              onChange={(e) => {
                setQ(e.target.value);
                setVisibleCount(PAGE_SIZE);
              }}
              placeholder="Search professionals or services..."
              className="h-10 w-full pl-8 pr-3 rounded-[8px] border border-[var(--field-border)] text-xs bg-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            />
          </div>

          <input
            type="text"
            aria-label="Filter by city"
            list="mk-cities-datalist"
            value={city}
            onChange={(e) => {
              setCity(e.target.value);
              setVisibleCount(PAGE_SIZE);
            }}
            placeholder="City (e.g. Lahore)"
            className="h-10 w-full sm:w-40 px-3 rounded-[8px] border border-[var(--field-border)] text-xs bg-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          />
          <datalist id="mk-cities-datalist">
            {PAKISTAN_CITIES.map((c) => (
              <option key={c} value={c} />
            ))}
          </datalist>

          <select
            aria-label="Filter by category"
            value={category}
            onChange={(e) => {
              setCategory(e.target.value);
              setVisibleCount(PAGE_SIZE);
            }}
            className="h-10 w-full sm:w-auto px-3 rounded-[8px] border border-[var(--field-border)] text-xs bg-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <option value="">All categories</option>
            <option value="architects">Architects</option>
            <option value="contractors">Contractors</option>
            {categories
              .filter((c: any) => !['architects', 'contractors'].includes(String(c.id)))
              .map((c: any) => (
                <option key={c.id} value={c.id}>{c.name}</option>
              ))}
          </select>

          <select
            aria-label="Sort listings"
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value as 'featured' | 'rating' | 'newest')}
            className="h-10 w-full sm:w-auto px-3 rounded-[8px] border border-[var(--field-border)] text-xs bg-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <option value="featured">Sort: Featured</option>
            <option value="rating">Sort: Highest rated</option>
            <option value="newest">Sort: Newest</option>
          </select>

          <label className="inline-flex items-center gap-2 text-xs text-ink-900 px-2 py-2 cursor-pointer select-none">
            <input
              type="checkbox"
              checked={verifiedOnly}
              onChange={(e) => setVerifiedOnly(e.target.checked)}
              className="rounded border-line text-accent focus:ring-accent"
            />
            <span>Verified only</span>
          </label>
        </div>
      </Card>

      {/* Listings Grid */}
      {loading ? (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {[1, 2, 3, 4, 5, 6].map((i) => (
            <Skeleton key={i} className="h-52 rounded-[12px]" />
          ))}
        </div>
      ) : filteredItems.length === 0 ? (
        <Card padding="lg" className="rounded-[12px] bg-white">
          <EmptyState
            icon={<Building2 className="h-6 w-6" />}
            title={emptyTitle}
            description={
              hasFilters
                ? 'Try clearing your filters or searching another city.'
                : 'Verified professionals who publish a listing will appear here.'
            }
            action={
              <div className="flex flex-wrap items-center justify-center gap-2">
                {hasFilters && (
                  <Button variant="secondary" size="sm" onClick={clearFilters}>
                    Clear filters
                  </Button>
                )}
                <Link
                  to={
                    user?.role === 'architect'
                      ? '/app/architect/listings'
                      : user?.role === 'contractor'
                      ? '/app/contractor/listings'
                      : '/signup?role=architect'
                  }
                >
                  <Button variant="primary" size="sm">
                    Are you an architect? Create a listing
                  </Button>
                </Link>
              </div>
            }
          />
        </Card>
      ) : (
        <>
          <p className="text-xs text-[var(--text-2)]" role="status">
            {filteredItems.length} {filteredItems.length === 1 ? roleNoun.replace(/s$/, '') : roleNoun}
            {city.trim() ? ` in ${city.trim()}` : ''} · select up to {MAX_COMPARE} to compare side by side
          </p>
          <div className="grid sm:grid-cols-2 xl:grid-cols-3 gap-4">
            {visibleItems.map((l) => {
              const idKey = String(l.id);
              const name = ownerName(l);
              const selected = compareIds.some((x) => String(x) === idKey);
              const services: string[] = Array.isArray(l.services) ? l.services.map(String) : [];
              return (
                <article
                  key={idKey}
                  className={`group relative flex flex-col rounded-2xl border bg-[var(--surface)] p-5 transition-[transform,border-color,box-shadow] duration-200 motion-safe:hover:-translate-y-0.5 hover:shadow-[var(--shadow-card-hover)] active:scale-[0.99] min-w-0 ${
                    selected ? 'border-[var(--primary)] ring-1 ring-[var(--primary)]' : 'border-[var(--border)] hover:border-ink-900/25'
                  }`}
                >
                  <div className="flex items-start gap-3 min-w-0">
                    <Avatar name={name} size={48} photo={l.photo_url || l.avatar_url} />
                    <div className="min-w-0 flex-1">
                      <h3 className="text-[15px] font-bold text-ink-900 leading-snug break-words">
                        <button
                          type="button"
                          onClick={() => openProfile(l.id, 'message')}
                          title={l.title}
                          className="block max-w-full min-h-7 py-0.5 truncate text-left cursor-pointer hover:text-[var(--primary)] focus-visible:outline-none focus-visible:underline after:absolute after:inset-0 after:content-['']"
                        >
                          {l.title}
                        </button>
                      </h3>
                      <p className="text-xs text-[var(--text-2)] truncate mt-0.5">{name}</p>
                    </div>
                  </div>

                  <div className="mt-3 flex flex-wrap items-center gap-2">
                    <VerifiedBadge verified={l.verified} />
                    <ProBadge pro={Boolean(l.pro)} />
                    <RatingLine listing={l} />
                  </div>

                  <p className="mt-3 text-sm text-ink-900/80 leading-relaxed line-clamp-3 break-words">
                    {firstSentence(l.description) || 'Residential design and planning services.'}
                  </p>

                  {services.length > 0 && (
                    <div className="mt-3 flex flex-wrap gap-1">
                      {services.slice(0, 3).map((srv, idx) => (
                        <span key={idx} className="px-2 py-0.5 rounded-full bg-[var(--bg)] border border-[var(--border)] text-[11px] text-ink-900">
                          {srv}
                        </span>
                      ))}
                    </div>
                  )}

                  <dl className="mt-4 grid grid-cols-2 gap-3 text-xs">
                    <div className="min-w-0">
                      <dt className="text-[var(--text-2)]">City</dt>
                      <dd className="mt-0.5 font-medium text-ink-900 inline-flex items-center gap-1 min-w-0">
                        <MapPin className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                        <span className="truncate">{l.city || 'Pakistan'}</span>
                      </dd>
                    </div>
                    <div className="min-w-0">
                      <dt className="text-[var(--text-2)]">Fees</dt>
                      <dd className="mt-0.5 font-medium text-ink-900 inline-flex items-center gap-1 min-w-0">
                        <Wallet className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                        <span className="truncate">{l.price_text || 'Ask them'}</span>
                      </dd>
                    </div>
                  </dl>

                  {l.review_offer && (
                    <p className="relative z-10 mt-3 inline-flex items-center gap-1.5 rounded-full bg-[var(--accent-soft)] px-2.5 py-1 text-xs text-ink-900">
                      <ClipboardCheck className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                      Design review &amp; stamp: PKR {Number(l.review_offer.price_pkr).toLocaleString()} - {l.review_offer.turnaround_days} days
                    </p>
                  )}
                  <div className="relative z-10 mt-auto pt-4 flex items-center gap-2">
                    <Button variant="primary" size="sm" className="flex-1" onClick={() => openProfile(l.id, 'message')}>
                      View profile
                    </Button>
                    <Button
                      variant="secondary"
                      size="sm"
                      className="flex-1"
                      leftIcon={<ClipboardCheck className="h-3.5 w-3.5" />}
                      onClick={() => openProfile(l.id, 'review')}
                    >
                      Send design
                    </Button>
                    <button
                      type="button"
                      aria-pressed={selected}
                      aria-label={selected ? `Remove ${l.title} from comparison` : `Add ${l.title} to comparison`}
                      title={selected ? 'Remove from comparison' : 'Compare'}
                      onClick={() => toggleCompare(l.id)}
                      className={`h-8 w-8 shrink-0 inline-flex items-center justify-center rounded-lg border cursor-pointer transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)] ${
                        selected
                          ? 'bg-[var(--primary)] border-[var(--primary)] text-white'
                          : 'border-[var(--border)] text-[var(--text-2)] hover:text-ink-900 hover:border-ink-900/30'
                      }`}
                    >
                      {selected ? <Check className="h-4 w-4" /> : <Plus className="h-4 w-4" />}
                    </button>
                  </div>
                </article>
              );
            })}
          </div>

          {remainingCount > 0 && (
            <div className="flex justify-center pt-2">
              <Button
                variant="secondary"
                size="sm"
                onClick={() => setVisibleCount((c) => c + PAGE_SIZE)}
              >
                Load more ({remainingCount} remaining)
              </Button>
            </div>
          )}
        </>
      )}

      {/* Compare bar */}
      {compareItems.length > 0 && (
        <div className="fixed bottom-4 left-1/2 -translate-x-1/2 z-40 w-[min(640px,calc(100vw-2rem))]">
          <div className="flex items-center gap-3 rounded-2xl bg-ink-900 text-white px-4 py-3 shadow-2xl">
            <div className="flex -space-x-2">
              {compareItems.map((l) => (
                <div key={String(l.id)} className="rounded-full ring-2 ring-ink-900">
                  <Avatar name={ownerName(l)} size={30} />
                </div>
              ))}
            </div>
            <p className="text-sm flex-1 min-w-0 truncate">
              {compareItems.length} selected{compareItems.length < 2 ? ' · pick one more to compare' : ''}
            </p>
            <button
              type="button"
              onClick={() => setCompareIds([])}
              className="p-1.5 rounded-lg text-white/70 hover:text-white cursor-pointer"
              aria-label="Clear comparison"
            >
              <X className="h-4 w-4" />
            </button>
            <button
              type="button"
              disabled={compareItems.length < 2}
              onClick={() => setCompareOpen(true)}
              className="h-9 px-4 rounded-lg bg-white text-ink-900 text-sm font-semibold cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed hover:bg-white/90"
            >
              Compare
            </button>
          </div>
        </div>
      )}

      <CompareDialog
        open={compareOpen && compareItems.length >= 2}
        items={compareItems}
        onClose={() => setCompareOpen(false)}
        onChoose={(id) => {
          setCompareOpen(false);
          openProfile(id, 'message');
        }}
      />

      <ProfessionalProfileDialog
        listingId={profile?.id ?? null}
        initialTab={profile?.tab}
        isAuthenticated={isAuthenticated}
        user={user as any}
        onClose={() => setProfile(null)}
        onToast={showToast}
        onChanged={() => void load()}
      />
        </>
      )}
    </div>
  );
};
