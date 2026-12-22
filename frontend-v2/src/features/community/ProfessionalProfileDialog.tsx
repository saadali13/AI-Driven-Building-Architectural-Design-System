import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { Link } from 'react-router-dom';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import {
  ArrowUpRight,
  CheckCircle2,
  ClipboardCheck,
  Flag,
  MapPin,
  MessageSquare,
  ShieldCheck,
  Star,
  Wallet,
  X,
} from 'lucide-react';
import { Button } from '../../design-system';
import PeekRating from '../../components/reactbits/PeekRating/PeekRating';
import { CommunityApiError, communityApi, type SentShare } from '../../services/communityApi';
import { apiService } from '../../services/apiService';
import { getProjectId, getProjectPlanImage, getProjectTitle } from '../homeowner/projectHelpers';
import {
  Avatar,
  RatingLine,
  StarDisplay,
  VerifiedBadge,
  ProBadge,
  formatDate,
  formatRelativeDate,
  ownerName,
  parseAbout,
} from './proUi';
import { ThreadPanel } from './ThreadPanel';

export type ProfileTab = 'message' | 'review';

const ARCHITECT_STARTERS = [
  'I have a 10 marla plot and want a 2-storey house. What are your design fees and availability?',
  'Can you check my design is valid and follows the bylaws?',
  'How many layout revisions are included in your design package?',
];

const CONTRACTOR_STARTERS = [
  'What is your grey-structure and turnkey rate per sq ft?',
  'What is the expected construction timeline for a 10 marla house?',
  'Can you estimate the construction cost of this design?',
  'Which materials do you use (cement, steel grade, bricks)? Can we schedule a site visit?',
];

const ARCHITECT_REVIEW_NOTES = [
  'Can you check my design is valid and follows the bylaws?',
  'Please check room sizes, stairs, ventilation and structure.',
  'Would you suggest any layout revisions before submission?',
];

const CONTRACTOR_REVIEW_NOTES = [
  'Can you estimate the construction cost of this design?',
  'Which materials do you use (cement, steel grade, bricks) for this build?',
  'What timeline and grey-structure vs turnkey rate would you quote?',
  'Can we arrange a site visit to review buildability?',
];

interface Props {
  listingId: string | number | null;
  initialTab?: ProfileTab;
  isAuthenticated: boolean;
  user: { id?: string | number; role?: string } | null;
  onClose: () => void;
  onToast: (t: { type: 'success' | 'error'; msg: string }) => void;
  onChanged?: () => void;
}

/** A professional's profile with the two things a homeowner does next: talk to them, or send a design for review. */
export const ProfessionalProfileDialog: React.FC<Props> = ({
  listingId,
  initialTab = 'message',
  isAuthenticated,
  user,
  onClose,
  onToast,
  onChanged,
}) => {
  const open = listingId !== null && listingId !== undefined;
  const reduced = useReducedMotion();
  const panelRef = useRef<HTMLDivElement | null>(null);
  const openerRef = useRef<Element | null>(null);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  const [listing, setListing] = useState<any | null>(null);
  const [reviews, setReviews] = useState<any[]>([]);
  const [editingReview, setEditingReview] = useState(false);
  const [loading, setLoading] = useState(false);
  const [tab, setTab] = useState<ProfileTab>(initialTab);

  const [conversationId, setConversationId] = useState<string | number | null>(null);

  const [projects, setProjects] = useState<any[] | null>(null);
  const [projectId, setProjectId] = useState('');
  const [note, setNote] = useState('');
  const [sharing, setSharing] = useState(false);
  const [sent, setSent] = useState<SentShare[]>([]);

  const [reviewRating, setReviewRating] = useState(5);
  const [reviewText, setReviewText] = useState('');
  const [postingReview, setPostingReview] = useState(false);
  const [reviewBlocked, setReviewBlocked] = useState<string | null>(null);

  const owner = listing?.owner || null;
  const ownerId = owner?.id ?? listing?.owner_id ?? null;
  const isOwnListing = ownerId !== null && String(ownerId) === String(user?.id ?? '');
  const role = user?.role === 'customer' || !user?.role ? 'homeowner' : user.role;
  const name = listing ? ownerName(listing) : '';
  const roleNoun = String(listing?.category_id || '').startsWith('contractor') ? 'contractor' : 'architect';
  const starters = roleNoun === 'contractor' ? CONTRACTOR_STARTERS : ARCHITECT_STARTERS;
  const reviewNotes = roleNoun === 'contractor' ? CONTRACTOR_REVIEW_NOTES : ARCHITECT_REVIEW_NOTES;

  const loadSent = useCallback(async (oid: string | number) => {
    try {
      const res = await communityApi.getSharesSent(oid);
      setSent(res.items || []);
    } catch {
      setSent([]);
    }
  }, []);

  // load the listing, the conversation (if any) and my review requests with this person
  useEffect(() => {
    if (!open) return;
    let alive = true;
    openerRef.current = document.activeElement;
    setTab(initialTab);
    setListing(null);
    setReviews([]);
    setEditingReview(false);
    setReviewBlocked(null);
    setConversationId(null);
    setSent([]);
    setLoading(true);
    communityApi
      .getMarketplaceListing(listingId as string | number)
      .then(async (res: any) => {
        if (!alive) return;
        const l = res?.listing || res;
        setListing(l);
        setReviews(Array.isArray(res?.review_items) ? res.review_items : Array.isArray(res?.reviews) ? res.reviews : []);
        const oid = l?.owner?.id ?? l?.owner_id;
        if (isAuthenticated && oid !== undefined && oid !== null) {
          void loadSent(oid);
          communityApi
            .getConversations()
            .then((c) => {
              if (!alive) return;
              const hit = (c.items || []).find((x) => String(x.with?.id ?? '') === String(oid));
              if (hit) setConversationId(hit.id);
            })
            .catch(() => {});
        }
      })
      .catch((err: any) => {
        if (alive) onToast({ type: 'error', msg: err?.message || 'Could not load this profile.' });
      })
      .finally(() => alive && setLoading(false));
    return () => {
      alive = false;
    };
  }, [open, listingId, initialTab, isAuthenticated, loadSent, onToast]);

  // my designs, for the review picker (loaded once)
  useEffect(() => {
    if (!open || !isAuthenticated || projects !== null) return;
    apiService
      .getProjects()
      .then((list) => {
        const arr = Array.isArray(list) ? list : [];
        setProjects(arr);
        if (arr[0]) setProjectId(getProjectId(arr[0]));
      })
      .catch(() => setProjects([]));
  }, [open, isAuthenticated, projects]);

  // Escape closes; focus moves in on open and back to the opener on close
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onCloseRef.current();
    };
    window.addEventListener('keydown', onKey);
    if (!panelRef.current?.contains(document.activeElement)) panelRef.current?.focus();
    const opener = openerRef.current;
    return () => {
      window.removeEventListener('keydown', onKey);
      if (opener instanceof HTMLElement) opener.focus();
    };
  }, [open]);

  const about = useMemo(() => parseAbout(listing?.description || ''), [listing?.description]);
  const sortedReviews = useMemo(
    () => [...reviews].sort((a, b) => Number(new Date(b.created_at || 0)) - Number(new Date(a.created_at || 0))),
    [reviews]
  );
  const distribution = useMemo(
    () => [5, 4, 3, 2, 1].map((s) => ({ star: s, count: reviews.filter((r) => Number(r.rating) === s).length })),
    [reviews]
  );
  const selectedProject = (projects || []).find((p) => getProjectId(p) === projectId);
  const alreadySent = sent.find((s) => s.project_id === projectId);
  const reviewedSomething = sent.some((s) => s.comments.total > 0);
  const messagesHref =
    role === 'homeowner'
      ? `/app/homeowner/marketplace?tab=conversations${conversationId ? `&conversation=${encodeURIComponent(String(conversationId))}` : ''}`
      : `/app/${role}/messages${conversationId ? `?conversation=${encodeURIComponent(String(conversationId))}` : ''}`;

  const sendForReview = async () => {
    if (!listing?.id || !projectId || sharing) return;
    setSharing(true);
    try {
      const res = await apiService.createShare({
        project_id: projectId,
        listing_id: String(listing.id),
        message: note.trim() || undefined,
      });
      setNote('');
      onToast({
        type: 'success',
        msg: res?.already_shared
          ? `${name} already has this design. Their comments will appear below.`
          : `Design sent to ${name} for review (read-only).`,
      });
      if (ownerId !== null) await loadSent(ownerId);
    } catch (err: any) {
      onToast({ type: 'error', msg: err?.message || 'Could not send the design.' });
    } finally {
      setSharing(false);
    }
  };

  const postReview = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!listing?.id || reviewText.trim().length < 10 || postingReview) return;
    setPostingReview(true);
    try {
      await communityApi.postReview({ listing_id: listing.id, rating: reviewRating, text: reviewText.trim() });
      setReviewText('');
      setEditingReview(false);
      setReviewBlocked(null);
      onToast({ type: 'success', msg: 'Thanks, your review is published.' });
      const res: any = await communityApi.getMarketplaceListing(listing.id);
      setListing(res?.listing || res);
      setReviews(Array.isArray(res?.review_items) ? res.review_items : []);
      onChanged?.();
    } catch (err: any) {
      if (err instanceof CommunityApiError && (err.status === 403 || err.status === 409)) {
        setReviewBlocked(err.message);
      } else {
        onToast({ type: 'error', msg: err?.message || 'Could not post the review.' });
      }
    } finally {
      setPostingReview(false);
    }
  };

  const report = async (kind: string, id: string | number) => {
    try {
      await communityApi.createReport({ kind, target_id: id, reason: 'inappropriate', details: 'Reported by user' });
      onToast({ type: 'success', msg: 'Thanks. Our moderators will look at it.' });
    } catch (err: any) {
      onToast({ type: 'error', msg: err?.message || 'Could not send the report.' });
    }
  };

  if (typeof document === 'undefined') return null;

  return createPortal(
    <AnimatePresence>
      {open && (
        <motion.div
          initial={reduced ? undefined : { opacity: 0 }}
          animate={reduced ? undefined : { opacity: 1 }}
          exit={reduced ? undefined : { opacity: 0 }}
          transition={{ duration: 0.16 }}
          className="fixed inset-0 z-50 flex items-center justify-center bg-ink-900/55 p-2 sm:p-5 backdrop-blur-[2px]"
          onClick={(e) => {
            if (e.target === e.currentTarget) onClose();
          }}
        >
          <motion.div
            ref={panelRef}
            tabIndex={-1}
            role="dialog"
            aria-modal="true"
            aria-labelledby="pro-profile-title"
            initial={reduced ? undefined : { opacity: 0, y: 14, scale: 0.985 }}
            animate={reduced ? undefined : { opacity: 1, y: 0, scale: 1 }}
            exit={reduced ? undefined : { opacity: 0, y: 10, scale: 0.985 }}
            transition={reduced ? { duration: 0 } : { type: 'spring', stiffness: 380, damping: 34 }}
            className="w-full max-w-5xl max-h-[92vh] bg-[var(--surface)] rounded-2xl shadow-2xl border border-[var(--border)] flex flex-col overflow-hidden focus:outline-none"
          >
            {/* Header */}
            <header className="px-5 sm:px-7 py-5 border-b border-[var(--border)] flex items-start gap-4">
              {listing ? (
                <Avatar name={name} size={56} photo={listing.photo_url || listing.avatar_url} />
              ) : (
                <div className="h-14 w-14 rounded-full bg-[var(--bg)] animate-pulse shrink-0" />
              )}
              <div className="min-w-0 flex-1 space-y-1.5">
                <div className="flex flex-wrap items-center gap-2">
                  <h2 id="pro-profile-title" className="text-lg font-bold text-ink-900 leading-tight break-words">
                    {listing?.title || (loading ? 'Loading profile…' : 'Professional')}
                  </h2>
                  {listing && <VerifiedBadge verified={listing.verified} size="md" />}
                  {listing && <ProBadge pro={Boolean(listing.pro)} size="md" />}
                </div>
                {listing && (
                  <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-[var(--text-2)]">
                    <span className="font-medium text-ink-900">{name}</span>
                    <span className="inline-flex items-center gap-1">
                      <MapPin className="h-3.5 w-3.5" aria-hidden="true" />
                      {listing.city || 'Pakistan'}
                    </span>
                    {listing.price_text && (
                      <span className="inline-flex items-center gap-1">
                        <Wallet className="h-3.5 w-3.5" aria-hidden="true" />
                        {listing.price_text}
                      </span>
                    )}
                    <RatingLine listing={listing} />
                    {listing.review_offer && (
                      <span className="inline-flex items-center gap-1 text-ink-900">
                        Design review &amp; stamp: PKR {Number(listing.review_offer.price_pkr).toLocaleString()} ({listing.review_offer.turnaround_days} days)
                      </span>
                    )}
                  </div>
                )}
              </div>
              <button
                type="button"
                onClick={onClose}
                aria-label="Close profile"
                className="p-2 -mr-2 -mt-1 rounded-lg text-[var(--text-2)] hover:text-ink-900 hover:bg-[var(--bg)] cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)]"
              >
                <X className="h-5 w-5" />
              </button>
            </header>

            {/* Body: profile on the left, actions on the right */}
            <div className="flex-1 overflow-y-auto lg:overflow-hidden lg:grid lg:grid-cols-[minmax(0,1fr)_380px]">
              <div className="lg:overflow-y-auto px-5 sm:px-7 py-6 space-y-7">
                {loading && !listing ? (
                  <div className="space-y-3" aria-busy="true">
                    {[90, 100, 75, 95].map((w, i) => (
                      <div key={i} className="h-3 rounded bg-[var(--bg)] animate-pulse" style={{ width: `${w}%` }} />
                    ))}
                  </div>
                ) : listing ? (
                  <>
                    {listing.verified && (
                      <div className="flex items-start gap-3 rounded-xl border border-[var(--border)] bg-[var(--primary-soft)]/50 p-4">
                        <ShieldCheck className="h-5 w-5 text-[var(--primary)] shrink-0 mt-0.5" aria-hidden="true" />
                        <p className="text-sm text-ink-900 leading-relaxed">
                          ArchiCraft checked this {roleNoun}'s{' '}
                          {roleNoun === 'contractor' ? 'PEC licence' : 'PCATP registration'} and documents
                          {listing.verified?.valid_until ? (
                            <>
                              {' '}
                              (valid until <span className="font-semibold">{formatDate(listing.verified.valid_until)}</span>)
                            </>
                          ) : null}
                          .
                        </p>
                      </div>
                    )}

                    <section aria-labelledby="pro-about" className="space-y-3">
                      <h3 id="pro-about" className="text-sm font-bold text-ink-900">About</h3>
                      {about.intro && <p className="text-sm text-ink-900/85 leading-relaxed break-words">{about.intro}</p>}
                      {about.facts.length > 0 && (
                        <dl className="grid sm:grid-cols-2 gap-px rounded-xl overflow-hidden border border-[var(--border)] bg-[var(--border)]">
                          {about.facts.map((f, i) => (
                            <div
                              key={i}
                              className={`bg-[var(--surface)] px-4 py-3 min-w-0 ${
                                i === about.facts.length - 1 && about.facts.length % 2 === 1 ? 'sm:col-span-2' : ''
                              }`}
                            >
                              <dt className="text-[11px] font-semibold uppercase tracking-wide text-[var(--text-2)]">{f.label}</dt>
                              <dd className="text-sm text-ink-900 mt-0.5 break-words">{f.value}</dd>
                            </div>
                          ))}
                        </dl>
                      )}
                      {about.extra.length > 0 && (
                        <ul className="list-disc pl-5 space-y-1 text-sm text-ink-900/85">
                          {about.extra.map((x, i) => (
                            <li key={i}>{x}</li>
                          ))}
                        </ul>
                      )}
                    </section>

                    {Array.isArray(listing.services) && listing.services.length > 0 && (
                      <section aria-labelledby="pro-services" className="space-y-2">
                        <h3 id="pro-services" className="text-sm font-bold text-ink-900">Services</h3>
                        <div className="flex flex-wrap gap-1.5">
                          {listing.services.map((s: string, i: number) => (
                            <span key={i} className="px-2.5 py-1 rounded-full bg-[var(--bg)] border border-[var(--border)] text-xs text-ink-900">
                              {s}
                            </span>
                          ))}
                        </div>
                      </section>
                    )}

                    {Array.isArray(listing.portfolio_images) && listing.portfolio_images.length > 0 && (
                      <section aria-labelledby="pro-portfolio" className="space-y-2">
                        <h3 id="pro-portfolio" className="text-sm font-bold text-ink-900">Portfolio</h3>
                        <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                          {listing.portfolio_images.map((src: string, i: number) => (
                            <div key={i} className="overflow-hidden rounded-lg border border-[var(--border)] bg-[var(--bg)]">
                              <img src={src} alt={`Project ${i + 1} by ${name}`} loading="lazy" className="w-full h-32 object-cover" />
                            </div>
                          ))}
                        </div>
                      </section>
                    )}

                    {/* Reviews */}
                    <section aria-labelledby="pro-reviews" className="space-y-4 pt-1">
                      <div className="flex items-end justify-between gap-3 flex-wrap">
                        <h3 id="pro-reviews" className="text-sm font-bold text-ink-900">
                          {reviews.length ? `Reviews from homeowners (${reviews.length})` : 'Reviews from homeowners'}
                        </h3>
                      </div>
                      {reviews.length === 0 ? (
                        <p className="text-sm text-[var(--text-2)]">
                          No reviews yet. Homeowners can rate {name} after they have worked together on ArchiCraft.
                        </p>
                      ) : (
                        <>
                          <div className="flex items-center gap-6 flex-wrap">
                            <div>
                              <p className="text-4xl font-bold text-ink-900 leading-none tabular-nums">
                                {Number(listing.rating ?? 0).toFixed(1)}
                              </p>
                              <div className="mt-1.5">
                                <StarDisplay rating={Number(listing.rating ?? 0)} size="md" />
                              </div>
                            </div>
                            <div className="space-y-1 w-52">
                              {distribution.map(({ star, count }) => (
                                <div key={star} className="flex items-center gap-2 text-[11px] text-[var(--text-2)]">
                                  <span className="w-3 text-right tabular-nums">{star}</span>
                                  <Star className="h-3 w-3 text-amber-600 fill-amber-600 shrink-0" aria-hidden="true" />
                                  <div className="flex-1 h-1.5 rounded-full bg-[var(--bg)] overflow-hidden">
                                    <div
                                      className="h-full bg-amber-600 rounded-full"
                                      style={{ width: `${reviews.length ? (count / reviews.length) * 100 : 0}%` }}
                                    />
                                  </div>
                                  <span className="w-4 tabular-nums">{count}</span>
                                </div>
                              ))}
                            </div>
                          </div>
                          <ul className="space-y-3">
                            {sortedReviews.map((r) => (
                              <li key={String(r.id)} className="rounded-xl border border-[var(--border)] p-4 space-y-2">
                                <div className="flex items-start justify-between gap-3">
                                  <div className="flex items-center gap-2.5 min-w-0">
                                    <Avatar name={r.author || 'Homeowner'} size={32} />
                                    <div className="min-w-0">
                                      <p className="text-sm font-semibold text-ink-900 truncate">{r.author || 'Homeowner'}</p>
                                      <div className="flex items-center gap-2">
                                        <StarDisplay rating={Number(r.rating)} />
                                        <span className="text-[11px] text-[var(--text-2)]">{formatRelativeDate(r.created_at)}</span>
                                      </div>
                                    </div>
                                  </div>
                                  {isAuthenticated && (
                                    <button
                                      type="button"
                                      onClick={() => void report('review', r.id)}
                                      className="text-[11px] text-[var(--text-2)] hover:text-[var(--danger)] cursor-pointer shrink-0"
                                    >
                                      Report
                                    </button>
                                  )}
                                </div>
                                {r.text && <p className="text-sm text-ink-900/85 leading-relaxed break-words">{r.text}</p>}
                              </li>
                            ))}
                          </ul>
                        </>
                      )}

                      {isAuthenticated && !isOwnListing && (() => {
                        const myReview = reviews.find(
                          (r) =>
                            Boolean(r.mine) ||
                            (user?.id != null && String(r.author_id ?? r.user_id ?? '') === String(user.id)) ||
                            (Boolean((user as any)?.name) && String(r.author || '').trim() === String((user as any)?.name || '').trim())
                        );
                        if (myReview && !editingReview) {
                          const stars = Math.max(1, Math.min(5, Math.round(Number(myReview.rating) || 5)));
                          return (
                            <div className="rounded-xl border border-[var(--border)] p-4 space-y-2.5">
                              <div className="flex items-center justify-between gap-2">
                                <p className="text-sm font-semibold text-ink-900">Your review</p>
                                <Button
                                  type="button"
                                  variant="secondary"
                                  size="sm"
                                  onClick={() => {
                                    setReviewRating(stars);
                                    setReviewText(String(myReview.text || ''));
                                    setEditingReview(true);
                                  }}
                                >
                                  Edit review
                                </Button>
                              </div>
                              <p className="text-sm text-amber-400" aria-label={`${stars} out of 5 stars`}>
                                {'★'.repeat(stars)}
                                <span className="text-slate-500">{'☆'.repeat(5 - stars)}</span>
                              </p>
                              {myReview.text && (
                                <p className="text-sm text-ink-900/90 leading-relaxed break-words">{myReview.text}</p>
                              )}
                            </div>
                          );
                        }
                        return (
                          <div className="rounded-xl border border-[var(--border)] p-4 space-y-3">
                            <p className="text-sm font-semibold text-ink-900">
                              {editingReview ? 'Edit your review' : `Rate ${name}`}
                            </p>
                            {reviewBlocked ? (
                              <div role="status" className="space-y-2">
                                <p className="text-sm text-ink-900/85 leading-relaxed">{reviewBlocked}</p>
                                <Button variant="secondary" size="sm" onClick={() => setTab(reviewedSomething ? 'message' : 'review')}>
                                  {reviewedSomething ? 'Message them' : 'Send a design for review'}
                                </Button>
                              </div>
                            ) : (
                              <form onSubmit={(e) => void postReview(e)} className="space-y-3">
                                <PeekRating
                                  value={reviewRating}
                                  onChange={setReviewRating}
                                  count={5}
                                  labels={['Poor', 'Fair', 'Good', 'Very good', 'Excellent']}
                                  activeColor="#f59e0b"
                                  allowClear={false}
                                  ariaLabel="Your rating"
                                />
                                <div>
                                  <label htmlFor="pro-review-text" className="sr-only">
                                    Your review
                                  </label>
                                  <textarea
                                    id="pro-review-text"
                                    rows={3}
                                    maxLength={1000}
                                    value={reviewText}
                                    onChange={(e) => setReviewText(e.target.value)}
                                    placeholder="How was working with them? (at least 10 characters)"
                                    className="w-full p-3 rounded-lg border border-[var(--border)] bg-[var(--surface)] text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)]"
                                  />
                                  <p className="text-[11px] text-[var(--text-2)] text-right tabular-nums">{reviewText.length}/1000</p>
                                </div>
                                <div className="flex items-center gap-2">
                                  <Button
                                    type="submit"
                                    variant="secondary"
                                    size="sm"
                                    loading={postingReview}
                                    disabled={reviewText.trim().length < 10}
                                  >
                                    {editingReview ? 'Save review' : 'Publish review'}
                                  </Button>
                                  {editingReview && (
                                    <Button
                                      type="button"
                                      variant="ghost"
                                      size="sm"
                                      onClick={() => {
                                        setEditingReview(false);
                                        setReviewText('');
                                      }}
                                    >
                                      Cancel
                                    </Button>
                                  )}
                                </div>
                              </form>
                            )}
                          </div>
                        );
                      })()}
                    </section>

                    {isAuthenticated && !isOwnListing && (
                      <button
                        type="button"
                        onClick={() => void report('listing', listing.id)}
                        className="inline-flex items-center gap-1.5 text-xs text-[var(--text-2)] hover:text-[var(--danger)] cursor-pointer"
                      >
                        <Flag className="h-3.5 w-3.5" aria-hidden="true" /> Report this listing
                      </button>
                    )}
                  </>
                ) : null}
              </div>

              {/* Action panel */}
              <aside className="lg:overflow-y-auto border-t lg:border-t-0 lg:border-l border-[var(--border)] bg-[var(--bg)] px-5 sm:px-6 py-6 space-y-5">
                {!isAuthenticated ? (
                  <div className="space-y-3">
                    <p className="text-sm font-semibold text-ink-900">Talk to {name || 'this professional'}</p>
                    <p className="text-sm text-[var(--text-2)] leading-relaxed">
                      Sign in to send a message or a design for review. Your phone number and email stay private.
                    </p>
                    <Link to="/login">
                      <Button variant="primary" size="sm">Sign in to continue</Button>
                    </Link>
                  </div>
                ) : isOwnListing ? (
                  <p className="text-sm text-[var(--text-2)]">This is your listing. Homeowners see this page when they open it.</p>
                ) : (
                  <>
                    <div role="tablist" aria-label="What would you like to do?" className="grid grid-cols-2 p-1 rounded-xl bg-[var(--surface)] border border-[var(--border)]">
                      {(
                        [
                          ['message', 'Message', MessageSquare],
                          ['review', 'Design review', ClipboardCheck],
                        ] as const
                      ).map(([id, label, Icon]) => (
                        <button
                          key={id}
                          type="button"
                          role="tab"
                          id={`pro-tab-${id}`}
                          aria-selected={tab === id}
                          aria-controls={`pro-panel-${id}`}
                          onClick={() => setTab(id)}
                          className={`inline-flex items-center justify-center gap-1.5 h-9 rounded-lg text-sm font-medium cursor-pointer transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)] ${
                            tab === id ? 'bg-ink-900 text-white' : 'text-[var(--text-2)] hover:text-ink-900'
                          }`}
                        >
                          <Icon className="h-4 w-4" aria-hidden="true" />
                          {label}
                        </button>
                      ))}
                    </div>

                    {tab === 'message' ? (
                      <div role="tabpanel" id="pro-panel-message" aria-labelledby="pro-tab-message" className="space-y-3">
                        {conversationId && (
                          <Link
                            to={messagesHref}
                            onClick={() => onClose()}
                            className="flex items-center justify-between gap-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] px-3.5 py-2.5 text-xs text-ink-900 hover:border-[var(--primary)] transition-colors"
                          >
                            <span>Full inbox view with {name}</span>
                            <span className="inline-flex items-center gap-1 font-semibold text-[var(--primary)] shrink-0">
                              Open <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                            </span>
                          </Link>
                        )}
                        <ThreadPanel
                          conversationId={conversationId}
                          listingId={listing?.id}
                          peerName={name}
                          projects={projects}
                          starters={starters}
                          placeholder={
                            roleNoun === 'contractor'
                              ? 'Plot size, city, grey structure or turnkey, and timeline…'
                              : 'Plot size, city, number of storeys and design needs…'
                          }
                          compact
                          autoFocus={initialTab === 'message'}
                          onConversationCreated={(cid) => {
                            setConversationId(cid);
                            if (ownerId !== null) void loadSent(ownerId);
                          }}
                          onSent={() => {
                            if (ownerId !== null) void loadSent(ownerId);
                          }}
                          onToast={onToast}
                        />
                      </div>
                    ) : (
                      <div role="tabpanel" id="pro-panel-review" aria-labelledby="pro-tab-review" className="space-y-4">
                        <ol className="grid grid-cols-3 gap-2 text-[11px] text-[var(--text-2)]">
                          {['Pick a design', `${roleNoun === 'contractor' ? 'They check' : 'They review'} it`, 'Read comments'].map((s, i) => (
                            <li key={s} className="flex flex-col items-center text-center gap-1">
                              <span className="h-6 w-6 rounded-full bg-ink-900 text-white text-[11px] font-bold flex items-center justify-center">
                                {i + 1}
                              </span>
                              {s}
                            </li>
                          ))}
                        </ol>

                        {projects === null ? (
                          <div className="h-24 rounded-xl bg-[var(--surface)] border border-[var(--border)] flex items-center justify-center text-sm text-[var(--text-2)]" aria-busy="true">
                            Loading your designs…
                          </div>
                        ) : projects.length === 0 ? (
                          <div className="rounded-xl border border-dashed border-[var(--border)] bg-[var(--surface)] p-4 space-y-2">
                            <p className="text-sm text-ink-900">You have no designs yet.</p>
                            <Link to="/app/homeowner/new-design">
                              <Button variant="secondary" size="sm">Create a design</Button>
                            </Link>
                          </div>
                        ) : (
                          <fieldset className="space-y-2 border-0 p-0 m-0">
                            <legend className="text-sm font-semibold text-ink-900 mb-2">Which design?</legend>
                            <div className="max-h-56 overflow-y-auto space-y-2 pr-1">
                              {projects.map((p) => {
                                const pid = getProjectId(p);
                                const img = getProjectPlanImage(p);
                                const done = sent.find((s) => s.project_id === pid);
                                const checked = pid === projectId;
                                return (
                                  <label
                                    key={pid}
                                    className={`flex items-center gap-3 rounded-xl border p-2.5 cursor-pointer transition-colors ${
                                      checked
                                        ? 'border-[var(--primary)] bg-[var(--surface)] ring-1 ring-[var(--primary)]'
                                        : 'border-[var(--border)] bg-[var(--surface)] hover:border-ink-900/30'
                                    }`}
                                  >
                                    <input
                                      type="radio"
                                      name="pro-share-project"
                                      value={pid}
                                      checked={checked}
                                      onChange={() => setProjectId(pid)}
                                      className="sr-only"
                                    />
                                    <div className="h-12 w-12 rounded-lg overflow-hidden bg-[var(--bg)] border border-[var(--border)] shrink-0">
                                      {img ? <img src={img} alt="" loading="lazy" className="h-full w-full object-cover" /> : null}
                                    </div>
                                    <div className="min-w-0 flex-1">
                                      <p className="text-sm font-medium text-ink-900 truncate">{getProjectTitle(p)}</p>
                                      <p className="text-[11px] text-[var(--text-2)] truncate">
                                        {done ? `Sent ${formatRelativeDate(done.created_at)}` : `Version ${p.version || 1}`}
                                      </p>
                                    </div>
                                    {checked && <CheckCircle2 className="h-5 w-5 text-[var(--primary)] shrink-0" aria-hidden="true" />}
                                  </label>
                                );
                              })}
                            </div>
                          </fieldset>
                        )}

                        {projects && projects.length > 0 && (
                          <>
                            <div className="space-y-2">
                              <label htmlFor="pro-note" className="block text-sm font-semibold text-ink-900">
                                What should they check?
                              </label>
                                <textarea
                                id="pro-note"
                                rows={3}
                                maxLength={1000}
                                value={note}
                                onChange={(e) => setNote(e.target.value)}
                                placeholder={
                                  roleNoun === 'contractor'
                                    ? 'e.g. Can you estimate the construction cost of this design?'
                                    : 'e.g. Can you check my design is valid and follows the bylaws?'
                                }
                                className="w-full p-3 rounded-xl border border-[var(--border)] bg-[var(--surface)] text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)]"
                              />
                              <div className="flex flex-wrap gap-1.5">
                                {reviewNotes.map((s) => (
                                  <button
                                    key={s}
                                    type="button"
                                    onClick={() => setNote((n) => (n.trim() ? `${n.trim()} ${s}` : s))}
                                    className="text-left text-xs px-2.5 py-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface)] text-ink-900 hover:border-[var(--primary)] cursor-pointer transition-colors"
                                  >
                                    {s}
                                  </button>
                                ))}
                              </div>
                            </div>
                            <Button
                              variant="primary"
                              size="sm"
                              className="w-full"
                              loading={sharing}
                              disabled={!selectedProject}
                              leftIcon={<ClipboardCheck className="h-4 w-4" />}
                              onClick={() => void sendForReview()}
                            >
                              {alreadySent ? 'Send note again' : 'Send for review'}
                            </Button>
                            <p className="text-[11px] text-[var(--text-2)] leading-relaxed">
                              {name} gets read-only access and can pin comments on your plan. Nothing is changed, and you can
                              withdraw access at any time.
                            </p>
                          </>
                        )}
                      </div>
                    )}

                    {sent.length > 0 && (
                      <section aria-labelledby="pro-sent" className="space-y-2 pt-1">
                        <h3 id="pro-sent" className="text-sm font-semibold text-ink-900">
                          Designs you sent to {name}
                        </h3>
                        <ul className="space-y-2">
                          {sent.map((s) => {
                            const statusLabel =
                              s.status === 'replied'
                                ? 'Replied'
                                : s.comments.total
                                ? `Reviewed (${s.comments.total} comment${s.comments.total === 1 ? '' : 's'})`
                                : 'Waiting';
                            const pillClass =
                              s.status === 'replied' || s.comments.total
                                ? 'bg-[var(--primary-soft)] text-[var(--primary)]'
                                : 'bg-[var(--accent-soft)] text-[var(--accent)]';
                            return (
                            <li key={s.id} className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-3 space-y-1.5">
                              <div className="flex items-start justify-between gap-2">
                                <p className="text-sm font-medium text-ink-900 break-words">{s.title}</p>
                                <span className={`shrink-0 text-[11px] font-semibold px-2 py-0.5 rounded-full ${pillClass}`}>
                                  {statusLabel}
                                </span>
                              </div>
                              <p className="text-[11px] text-[var(--text-2)]">
                                Sent {formatRelativeDate(s.created_at)}
                                {s.comments.total
                                  ? ` · ${s.comments.total} comment${s.comments.total === 1 ? '' : 's'}${
                                      s.comments.open ? ` (${s.comments.open} open)` : ''
                                    }`
                                  : ''}
                              </p>
                              {s.comments.total > 0 && (
                                <Link
                                  to={`/app/homeowner/workspace/${encodeURIComponent(s.project_id)}?tab=2d&comments=1`}
                                  className="inline-flex items-center gap-1 text-xs font-semibold text-[var(--primary)] hover:underline"
                                >
                                  Read the comments <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                                </Link>
                              )}
                            </li>
                            );
                          })}
                        </ul>
                      </section>
                    )}
                  </>
                )}
              </aside>
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>,
    document.body
  );
};
