import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { BadgeCheck, Clock, MapPin, Plus, ShieldCheck, Star } from 'lucide-react';
import { Badge, Button, Card, EmptyState, ErrorBanner, PageHeader, Skeleton, Toast } from '../../design-system';
import { communityApi, CommunityApiError } from '../../services/communityApi';
import { usePublicConfig } from '../../services/publicConfig';
import { useAuth } from '../../auth/useAuth';
import { StatusBadge } from '../admin/components/StatusBadge';

export const MyListingsPage: React.FC = () => {
  const publicConfig = usePublicConfig();
  const { user } = useAuth();
  const [items, setItems] = useState<any[]>([]);
  const [categories, setCategories] = useState<Array<{ id: string; name: string }>>([]);
  const [verified, setVerified] = useState<boolean | null>(null);
  const [loading, setLoading] = useState(true);
  const [featureClosed, setFeatureClosed] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [editing, setEditing] = useState<Record<string, any> | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [toast, setToast] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);
  const [saving, setSaving] = useState(false);
  const [confirmRemove, setConfirmRemove] = useState<string | null>(null);
  const [removing, setRemoving] = useState<string | null>(null);

  const defaultCategory = useMemo(() => {
    if (user?.role === 'contractor') return 'contractors';
    if (user?.role === 'architect') return 'architects';
    if (user?.role === 'provider') {
      return categories.find((c) => c.id !== 'architects')?.id || 'structural_engineers';
    }
    return categories[0]?.id || 'architects';
  }, [user?.role, categories]);

  const categoryNameMap = useMemo(() => {
    const map: Record<string, string> = {};
    for (const c of categories) map[c.id] = c.name;
    return map;
  }, [categories]);

  const getCategoryLabel = (idOrName?: string, fallbackName?: string) => {
    if (idOrName && categoryNameMap[idOrName]) return categoryNameMap[idOrName];
    return fallbackName || idOrName || 'Uncategorised';
  };

  const verifyPath =
    user?.role === 'contractor'
      ? '/app/contractor/verification'
      : user?.role === 'provider'
      ? '/app/provider/verification'
      : '/app/architect/verification';

  const load = async () => {
    setLoading(true);
    try {
      const [res, cats] = await Promise.all([
        communityApi.getMyListings(),
        communityApi.getMarketplaceCategories().catch(() => ({ items: [] })),
      ]);
      setItems(res.items || []);
      setVerified(res.verified ?? null);
      if (Array.isArray(cats?.items) && cats.items.length > 0) {
        setCategories(cats.items);
      }
      setLoadError(null);
    } catch (err: any) {
      if (err instanceof CommunityApiError && err.status === 403 && err.feature === 'feature_marketplace') {
        setFeatureClosed(true);
      } else {
        setLoadError(err?.message || 'Could not load your listings.');
      }
      setItems([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void Promise.resolve().then(load);
  }, []);

  if (publicConfig?.feature_marketplace === false || featureClosed) {
    return (
      <div className="space-y-6 max-w-[1200px]">
        <PageHeader title="My Listings" description="Manage your professional marketplace listings." />
        <Card padding="lg" className="rounded-[12px]">
          <EmptyState
            icon={<Clock className="h-5 w-5" />}
            title="Marketplace is switched off"
            description="Marketplace is switched off by the site admin."
          />
        </Card>
      </div>
    );
  }

  const startNew = () => {
    setFieldErrors({});
    setEditing({
      title: '',
      category_id: defaultCategory,
      city: 'Lahore',
      description: '',
      status: 'draft',
    });
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing || saving) return; // one save at a time: extra clicks must not create copies
    setFieldErrors({});
    setSaving(true);
    try {
      const categoryId = editing.category_id || defaultCategory;
      const res: any = await communityApi.saveMyListing({
        ...editing,
        category_id: categoryId,
      });
      setEditing(null);
      setToast({ type: 'success', msg: res?.duplicate ? 'You already have this listing — no copy was made.' : 'Listing saved.' });
      await load();
    } catch (err: any) {
      if (err?.field_errors && typeof err.field_errors === 'object') {
        setFieldErrors(err.field_errors);
      }
      setToast({ type: 'error', msg: err?.message || 'Save failed.' });
    } finally {
      setSaving(false);
    }
  };

  const handleRemove = async (id: string) => {
    if (removing) return;
    setRemoving(id);
    try {
      await communityApi.removeMyListing(id);
      setItems((prev) => prev.filter((x) => String(x.id) !== id));
      setToast({ type: 'success', msg: 'Listing removed.' });
    } catch (err: any) {
      setToast({ type: 'error', msg: err?.message || 'Could not remove the listing.' });
    } finally {
      setRemoving(null);
      setConfirmRemove(null);
    }
  };

  return (
    <div className="space-y-6 max-w-[1200px]">
      {toast && <Toast tone={toast.type === 'error' ? 'danger' : 'success'} title={toast.msg} onDismiss={() => setToast(null)} />}

      <PageHeader
        title="My Listings"
        description="Create and manage your marketplace service listings."
        actions={
          <Button
            variant="primary"
            size="sm"
            leftIcon={<Plus className="h-3.5 w-3.5" />}
            onClick={startNew}
          >
            New Listing
          </Button>
        }
      />

      {loadError && <ErrorBanner message={loadError} onRetry={() => void load()} />}

      {!loading && !verified && (
        <Card padding="md" className="rounded-[12px] bg-amber-50 border-amber-200 flex flex-wrap items-center justify-between gap-3 text-xs text-amber-900">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-amber-700 shrink-0" />
            <span>Listings go live after verification.</span>
          </div>
          <Link to={verifyPath}>
            <Button variant="secondary" size="sm">Get verified</Button>
          </Link>
        </Card>
      )}

      {editing && (
        <div className="grid lg:grid-cols-12 gap-5 items-start">
          <Card padding="lg" className="lg:col-span-7 rounded-[12px] bg-white">
            <form onSubmit={(e) => void handleSave(e)} className="space-y-3 text-xs">
              <h2 className="text-sm font-bold text-ink-900">{editing.id ? 'Edit Listing' : 'New Listing'}</h2>
              <div className="grid sm:grid-cols-2 gap-3">
                <div className="space-y-1">
                  <label htmlFor="listing-title" className="block font-semibold text-ink-900">
                    Listing title
                  </label>
                  <input
                    id="listing-title"
                    type="text"
                    required
                    value={editing.title || ''}
                    onChange={(e) => {
                      setEditing({ ...editing, title: e.target.value });
                      if (fieldErrors.title) setFieldErrors((p) => ({ ...p, title: '' }));
                    }}
                    placeholder="e.g., Residential Architecture & LDA Submissions"
                    className="w-full h-9 px-3 rounded-[8px] border border-line"
                  />
                  {fieldErrors.title && (
                    <p role="alert" className="text-[11px] text-danger font-medium">{fieldErrors.title}</p>
                  )}
                </div>
                <div className="space-y-1">
                  <label htmlFor="listing-city" className="block font-semibold text-ink-900">
                    City
                  </label>
                  <input
                    id="listing-city"
                    type="text"
                    value={editing.city || ''}
                    onChange={(e) => {
                      setEditing({ ...editing, city: e.target.value });
                      if (fieldErrors.city) setFieldErrors((p) => ({ ...p, city: '' }));
                    }}
                    placeholder="Lahore"
                    className="w-full h-9 px-3 rounded-[8px] border border-line"
                  />
                  {fieldErrors.city && (
                    <p role="alert" className="text-[11px] text-danger font-medium">{fieldErrors.city}</p>
                  )}
                </div>
              </div>

              <div className="space-y-1">
                <label htmlFor="listing-category" className="block font-semibold text-ink-900">
                  Category
                </label>
                <select
                  id="listing-category"
                  value={editing.category_id || defaultCategory}
                  onChange={(e) => {
                    setEditing({ ...editing, category_id: e.target.value });
                    if (fieldErrors.category_id) setFieldErrors((p) => ({ ...p, category_id: '' }));
                  }}
                  className="w-full h-9 px-3 rounded-[8px] border border-line bg-white"
                >
                  {categories.length > 0 ? (
                    categories.map((c) => (
                      <option key={c.id} value={c.id}>{c.name}</option>
                    ))
                  ) : (
                    <option value={defaultCategory}>{defaultCategory}</option>
                  )}
                </select>
                {fieldErrors.category_id && (
                  <p role="alert" className="text-[11px] text-danger font-medium">{fieldErrors.category_id}</p>
                )}
              </div>

              <div className="space-y-1">
                <label htmlFor="listing-desc" className="block font-semibold text-ink-900">
                  Description
                </label>
                <textarea
                  id="listing-desc"
                  rows={4}
                  required
                  value={editing.description || ''}
                  onChange={(e) => {
                    setEditing({ ...editing, description: e.target.value });
                    if (fieldErrors.description) setFieldErrors((p) => ({ ...p, description: '' }));
                  }}
                  placeholder="Describe your experience, plot sizes, and services..."
                  className="w-full p-2.5 rounded-[8px] border border-line"
                />
                {fieldErrors.description && (
                  <p role="alert" className="text-[11px] text-danger font-medium">{fieldErrors.description}</p>
                )}
              </div>
              <div className="flex gap-2">
                <Button type="submit" variant="primary" size="sm" loading={saving}>
                  {saving ? 'Saving…' : 'Save Listing'}
                </Button>
                <Button type="button" variant="secondary" size="sm" disabled={saving} onClick={() => { setEditing(null); setFieldErrors({}); }}>Cancel</Button>
              </div>
            </form>
          </Card>

          {/* Preview Card as homeowners see it */}
          <Card padding="lg" className="lg:col-span-5 rounded-[12px] bg-[#FAF8F5] space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-semibold uppercase tracking-wide text-[var(--text-2)]">
                Homeowner preview
              </span>
              <StatusBadge status={String(editing.status || (verified ? 'pending' : 'draft'))} />
            </div>
            <Card padding="md" className="bg-white space-y-2.5 text-xs">
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <p className="text-sm font-bold text-ink-900 truncate">
                    {editing.title?.trim() || 'Your listing title'}
                  </p>
                  <p className="text-[11px] text-[var(--text-2)] flex items-center gap-1 mt-0.5">
                    <span>{user?.name || 'Professional'}</span>
                    {verified && <BadgeCheck className="h-3.5 w-3.5 text-accent" />}
                  </p>
                </div>
                <Badge tone="neutral">
                  {getCategoryLabel(editing.category_id || defaultCategory, editing.category)}
                </Badge>
              </div>
              <p className="text-ink-700 line-clamp-3 leading-relaxed">
                {editing.description?.trim() || 'Your service description will appear here.'}
              </p>
              <div className="flex items-center justify-between pt-2 border-t border-line text-[11px] text-[var(--text-2)]">
                <span className="inline-flex items-center gap-1">
                  <MapPin className="h-3 w-3" /> {editing.city || 'City'}
                </span>
                <span className="inline-flex items-center gap-1">
                  <Star className="h-3 w-3 text-amber-500" /> New
                </span>
              </div>
            </Card>
          </Card>
        </div>
      )}

      {loading ? (
        <Skeleton className="h-32 w-full rounded-[12px]" />
      ) : items.length === 0 ? (
        <Card padding="lg" className="rounded-[12px] bg-white">
          <EmptyState
            variant="document"
            title="No listings yet"
            description="Create your first service listing to appear in the marketplace."
            action={
              <Button
                variant="primary"
                size="sm"
                onClick={startNew}
              >
                Create Listing
              </Button>
            }
          />
        </Card>
      ) : (
        <div className="space-y-3">
          {items.map((l) => (
            <Card key={String(l.id)} padding="md" className="rounded-[12px] space-y-2 text-xs bg-white">
              <div className="flex items-center justify-between gap-2">
                <div>
                  <h3 className="text-sm font-bold text-ink-900">{l.title}</h3>
                  <p className="text-slate-500">
                    {l.city} · {getCategoryLabel(l.category_id, l.category)}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={String(l.status || 'draft')} />
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => {
                      setFieldErrors({});
                      const matchedCat =
                        l.category_id ||
                        categories.find((c) => c.name === l.category || c.id === l.category)?.id ||
                        defaultCategory;
                      setEditing({ ...l, category_id: matchedCat });
                    }}
                  >
                    Edit
                  </Button>
                  {confirmRemove === String(l.id) ? (
                    <>
                      <Button
                        variant="danger"
                        size="sm"
                        loading={removing === String(l.id)}
                        onClick={() => void handleRemove(String(l.id))}
                      >
                        Confirm remove
                      </Button>
                      <Button variant="ghost" size="sm" disabled={removing !== null} onClick={() => setConfirmRemove(null)}>
                        Keep
                      </Button>
                    </>
                  ) : (
                    <Button variant="ghost" size="sm" onClick={() => setConfirmRemove(String(l.id))}>
                      Remove
                    </Button>
                  )}
                </div>
              </div>
              {l.admin_message && (
                <p className="p-2 rounded bg-amber-50 border border-amber-200 text-amber-900">
                  Admin note: {l.admin_message}
                </p>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
};
