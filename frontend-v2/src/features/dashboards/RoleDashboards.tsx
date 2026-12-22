import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  FileCheck2,
  HardHat,
  Briefcase,
  ShieldCheck,
  ArrowRight,
  FolderKanban,
  MessageSquare,
  Star,
  CheckCircle2,
  Circle,
  AlertCircle,
  Bell,
  RefreshCw,
} from 'lucide-react';
import { Badge, Button, Card, EmptyState, ErrorBanner, PageHeader, Skeleton, useTheme } from '../../design-system';
import Counter from '../../components/reactbits/Counter/Counter';
import SpotlightCard from '../../components/reactbits/SpotlightCard/SpotlightCard';
import { useAuth } from '../../auth/useAuth';
import { apiService } from '../../services/apiService';
import { communityApi, normalizeNoticeLink } from '../../services/communityApi';
import { proWorkApi } from '../../services/proWorkApi';

function formatRelativeTime(ts?: number | string | null): string {
  if (!ts) return '';
  const num = Number(ts);
  const ms = Number.isFinite(num) ? (num < 1e12 ? num * 1000 : num) : Date.parse(String(ts));
  if (!Number.isFinite(ms)) return '';
  const diffSec = Math.max(0, Math.floor((Date.now() - ms) / 1000));
  if (diffSec < 60) return 'just now';
  if (diffSec < 3600) return `${Math.floor(diffSec / 60)}m ago`;
  if (diffSec < 86400) return `${Math.floor(diffSec / 3600)}h ago`;
  if (diffSec < 86400 * 7) return `${Math.floor(diffSec / 86400)}d ago`;
  return new Date(ms).toLocaleDateString();
}

interface ProOverviewProps {
  roleKind: 'architect' | 'contractor';
}

const ProOverviewDashboard: React.FC<ProOverviewProps> = ({ roleKind }) => {
  const { user } = useAuth();
  const { resolved: themeMode } = useTheme();
  const base = roleKind === 'architect' ? '/app/architect' : '/app/contractor';
  const isArch = roleKind === 'architect';

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [summary, setSummary] = useState<any>(null);
  const [shares, setShares] = useState<any[]>([]);
  const [verification, setVerification] = useState<any>(null);
  const [listings, setListings] = useState<any[]>([]);
  const [conversations, setConversations] = useState<any[]>([]);
  const [notices, setNotices] = useState<any[]>([]);
  const [profile, setProfile] = useState<any>(null);
  const [priceRows, setPriceRows] = useState<any[]>([]);
  const [proStats, setProStats] = useState<any>(null);
  const [consultations, setConsultations] = useState<any[]>([]);
  const [openJobs, setOpenJobs] = useState<any[]>([]);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [sumRes, shRes, verRes, listRes, convRes, notRes, profRes, priceRes, statsRes, consRes, jobsRes] = await Promise.allSettled([
        communityApi.getReviewsSummary(),
        apiService.getSharesWithMe(),
        communityApi.getMyVerification(),
        communityApi.getMyListings(),
        communityApi.getConversations(),
        communityApi.getNotices(),
        apiService.getMyProfile(),
        isArch ? Promise.resolve(null) : communityApi.getContractorPrices(),
        proWorkApi.getStats(),
        isArch ? proWorkApi.listConsultations() : Promise.resolve(null),
        isArch ? Promise.resolve(null) : proWorkApi.listJobs(),
      ]);

      setSummary(sumRes.status === 'fulfilled' ? sumRes.value : null);
      setShares(shRes.status === 'fulfilled' && Array.isArray(shRes.value) ? shRes.value : []);
      setVerification(verRes.status === 'fulfilled' ? verRes.value : null);
      setListings(listRes.status === 'fulfilled' && Array.isArray(listRes.value?.items) ? listRes.value.items : []);
      setConversations(convRes.status === 'fulfilled' && Array.isArray(convRes.value?.items) ? convRes.value.items : []);
      setNotices(notRes.status === 'fulfilled' && Array.isArray(notRes.value?.items) ? notRes.value.items : []);
      setProfile(profRes.status === 'fulfilled' ? profRes.value : null);
      setPriceRows(priceRes.status === 'fulfilled' && Array.isArray(priceRes.value?.items) ? priceRes.value.items : []);
      setProStats(statsRes.status === 'fulfilled' ? statsRes.value : null);
      setConsultations(consRes.status === 'fulfilled' && Array.isArray(consRes.value?.items) ? consRes.value.items : []);
      setOpenJobs(jobsRes.status === 'fulfilled' && Array.isArray(jobsRes.value?.items) ? jobsRes.value.items : []);
    } catch (e: any) {
      setError(e?.message || 'Could not load dashboard.');
    } finally {
      setLoading(false);
    }
  }, [isArch]);

  useEffect(() => {
    const t = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(t);
  }, [load]);

  const reviewingArr: any[] = useMemo(
    () => (Array.isArray(summary?.reviewing) ? summary.reviewing : []),
    [summary]
  );
  const reviewByProject = useMemo(() => {
    const m: Record<string, any> = {};
    for (const r of reviewingArr) m[String(r.project_id)] = r;
    return m;
  }, [reviewingArr]);

  const clientDesigns = useMemo(() => {
    const rows = shares.map((s) => {
      const pid = String(s.project_id || s.id || '');
      const rv = reviewByProject[pid];
      const open = Number(rv?.open || 0);
      const resolved = Number(rv?.resolved || 0);
      const total = open + resolved;
      const awaiting = total === 0 || open > 0;
      const statusLabel = total === 0 ? 'Awaiting your review' : open > 0 ? 'Open comments' : 'Reviewed';
      return {
        project_id: pid,
        title: s.project?.title || s.title || rv?.project?.title || pid,
        homeowner: s.owner_name || s.with?.name || rv?.owner?.name || 'Homeowner',
        sent_at: s.created_at || rv?.shared_at || 0,
        open,
        resolved,
        total,
        awaiting,
        statusLabel,
      };
    });
    return rows.sort((a, b) => {
      if (a.awaiting !== b.awaiting) return a.awaiting ? -1 : 1;
      return Number(b.sent_at || 0) - Number(a.sent_at || 0);
    });
  }, [shares, reviewByProject]);

  const assignedCount = clientDesigns.length || (summary?.totals?.reviewing ?? 0);
  const awaitingReplyCount = clientDesigns.filter((d) => d.awaiting).length;
  const unreadMessagesCount = useMemo(
    () => conversations.reduce((acc, c) => acc + Number(c.unread || 0), 0),
    [conversations]
  );

  const primaryListing = listings[0] || null;
  const ratingAvg = Number(primaryListing?.rating_avg ?? 0);
  const ratingCount = Number(primaryListing?.rating_count ?? 0);

  // Setup checklist state
  const profileComplete = Boolean(profile?.city?.trim() && profile?.bio?.trim());
  const latestVer = verification?.applications?.[0] || null;
  const verStatus: string = verification?.badge ? 'approved' : latestVer?.status || 'draft';
  const isVerified = Boolean(verification?.badge || verStatus === 'approved');
  const listingStatus: string = primaryListing?.status || 'none';
  const listingLive = listingStatus === 'live';

  const recentConversations = useMemo(() => {
    return [...conversations]
      .sort((a, b) => {
        const ua = Number(a.unread || 0) > 0 ? 1 : 0;
        const ub = Number(b.unread || 0) > 0 ? 1 : 0;
        if (ub !== ua) return ub - ua;
        return Number(b.last_at || b.updated_at || 0) - Number(a.last_at || a.updated_at || 0);
      })
      .slice(0, 5);
  }, [conversations]);

  const nextActions = useMemo(() => {
    const acts: Array<{ id: string; label: string; detail: string; to: string; tone: 'warning' | 'primary' | 'neutral' }> = [];
    if (unreadMessagesCount > 0) {
      acts.push({
        id: 'unread-msgs',
        label: `Reply to ${unreadMessagesCount} unread message${unreadMessagesCount === 1 ? '' : 's'}`,
        detail: 'Homeowners waiting in your inbox.',
        to: `${base}/messages`,
        tone: 'warning',
      });
    }
    if (awaitingReplyCount > 0) {
      acts.push({
        id: 'awaiting-designs',
        label: `Review ${awaitingReplyCount} client design${awaitingReplyCount === 1 ? '' : 's'}`,
        detail: 'Open read-only workspace to pin comments or reply.',
        to: isArch ? `${base}/reviews` : `${base}/projects`,
        tone: 'primary',
      });
    }
    if (!isVerified) {
      acts.push({
        id: 'verify',
        label: verStatus === 'submitted' ? 'Verification under review' : 'Complete verification',
        detail: isArch ? 'Submit your PCATP registration.' : 'Submit your PEC licence to unlock verified badge & My Prices.',
        to: `${base}/verification`,
        tone: 'neutral',
      });
    }
    if (!listingLive) {
      acts.push({
        id: 'listing',
        label: listingStatus === 'none' ? 'Publish a marketplace listing' : `Listing status: ${listingStatus}`,
        detail: 'Homeowners find and message you through your listing.',
        to: `${base}/listings`,
        tone: 'neutral',
      });
    }
    if (!isArch && isVerified && priceRows.length === 0) {
      acts.push({
        id: 'prices',
        label: 'Submit your material & labour rates',
        detail: 'Keep regional cost estimates accurate in My Prices.',
        to: '/app/contractor/prices',
        tone: 'neutral',
      });
    }
    return acts;
  }, [unreadMessagesCount, awaitingReplyCount, isVerified, verStatus, listingLive, listingStatus, isArch, priceRows.length, base]);

  const recentNotices = useMemo(() => notices.slice(0, 6), [notices]);

  return (
    <div className="space-y-5 max-w-[1200px]">
      <PageHeader
        title={`${isArch ? 'Architect Studio' : 'Contractor Overview'} — ${user?.name || (isArch ? 'Architect' : 'Contractor')}`}
        description={
          isArch
            ? 'Review assigned homeowner plans, pin feedback on drawings, and manage your studio listing.'
            : 'Inspect assigned plans, review open technical comments, and manage your contracting listing.'
        }
        actions={
          <Link to={isArch ? `${base}/reviews` : `${base}/drawings`}>
            <Button variant="primary" rightIcon={<ArrowRight className="h-4 w-4" />}>
              {isArch ? 'Open Design Reviews' : 'Open Approved Drawings'}
            </Button>
          </Link>
        }
      />

      <ErrorBanner message={error} onRetry={load} />

      {/* KPI Row — 5 compact high-density cards */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
        {loading ? (
          [1, 2, 3, 4, 5].map((i) => <Skeleton key={i} className="h-24 rounded-[12px]" />)
        ) : (
          <>
            <SpotlightCard
              theme={themeMode}
              spotlightColor="rgba(15, 118, 110, 0.12)"
              intensity={0.12}
              borderGlow={0.35}
              className="!rounded-[12px] !p-3.5 bg-white border border-line"
            >
              <div className="flex items-center justify-between text-[11px] text-[var(--text-2)]">
                <span>Client designs</span>
                <FolderKanban className="h-3.5 w-3.5 text-[var(--primary)]" />
              </div>
              <div className="text-xl font-bold text-ink-900 font-mono tabular-nums mt-1.5">
                <Counter value={assignedCount} fontSize={22} fontWeight={700} />
              </div>
              <Link to={isArch ? `${base}/reviews` : `${base}/projects`} className="text-[11px] font-medium text-accent hover:underline mt-1 inline-block">
                View designs
              </Link>
            </SpotlightCard>

            <SpotlightCard
              theme={themeMode}
              spotlightColor="rgba(15, 118, 110, 0.12)"
              intensity={0.12}
              borderGlow={0.35}
              className="!rounded-[12px] !p-3.5 bg-white border border-line"
            >
              <div className="flex items-center justify-between text-[11px] text-[var(--text-2)]">
                <span>Awaiting reply</span>
                <FileCheck2 className="h-3.5 w-3.5 text-accent" />
              </div>
              <div className="text-xl font-bold text-ink-900 font-mono tabular-nums mt-1.5" aria-live="polite">
                <Counter value={awaitingReplyCount} fontSize={22} fontWeight={700} />
              </div>
              <Link to={isArch ? `${base}/reviews` : `${base}/projects`} className="text-[11px] font-medium text-accent hover:underline mt-1 inline-block">
                {awaitingReplyCount > 0 ? 'Review now' : 'All caught up'}
              </Link>
            </SpotlightCard>

            <SpotlightCard
              theme={themeMode}
              spotlightColor="rgba(15, 118, 110, 0.12)"
              intensity={0.12}
              borderGlow={0.35}
              className="!rounded-[12px] !p-3.5 bg-white border border-line"
            >
              <div className="flex items-center justify-between text-[11px] text-[var(--text-2)]">
                <span>Unread messages</span>
                <MessageSquare className="h-3.5 w-3.5 text-[var(--primary)]" />
              </div>
              <div className="text-xl font-bold text-ink-900 font-mono tabular-nums mt-1.5" aria-live="polite">
                <Counter value={unreadMessagesCount} fontSize={22} fontWeight={700} />
              </div>
              <Link to={`${base}/messages`} className="text-[11px] font-medium text-accent hover:underline mt-1 inline-block">
                Open inbox
              </Link>
            </SpotlightCard>

            <SpotlightCard
              theme={themeMode}
              spotlightColor="rgba(15, 118, 110, 0.12)"
              intensity={0.12}
              borderGlow={0.35}
              className="!rounded-[12px] !p-3.5 bg-white border border-line"
            >
              <div className="flex items-center justify-between text-[11px] text-[var(--text-2)]">
                <span>Listing status</span>
                <Star className="h-3.5 w-3.5 text-amber-500" />
              </div>
              <p className="text-base font-bold text-ink-900 mt-2 capitalize">
                {listingStatus === 'none' ? 'Not listed' : listingStatus}
              </p>
              <Link to={`${base}/listings`} className="text-[11px] font-medium text-accent hover:underline mt-1 inline-block">
                {ratingCount > 0 ? `${ratingAvg.toFixed(1)} ★ (${ratingCount})` : 'Manage listing'}
              </Link>
            </SpotlightCard>

            <SpotlightCard
              theme={themeMode}
              spotlightColor="rgba(15, 118, 110, 0.12)"
              intensity={0.12}
              borderGlow={0.35}
              className="!rounded-[12px] !p-3.5 bg-white border border-line"
            >
              <div className="flex items-center justify-between text-[11px] text-[var(--text-2)]">
                <span>Verification</span>
                <ShieldCheck className="h-3.5 w-3.5 text-[var(--primary)]" />
              </div>
              <p className="text-base font-bold text-ink-900 mt-2 capitalize">
                {isVerified ? 'Verified' : verStatus === 'under_review' ? 'Submitted' : verStatus}
              </p>
              <Link to={`${base}/verification`} className="text-[11px] font-medium text-accent hover:underline mt-1 inline-block">
                {isVerified ? 'View badge' : 'Complete check'}
              </Link>
            </SpotlightCard>
          </>
        )}
      </div>

      {/* Pro Work Stats Row — real numbers from /api/pro/stats (0 when empty, never hidden) */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3" aria-label="Work and earnings overview">
        <SpotlightCard
          theme={themeMode}
          spotlightColor="rgba(15, 118, 110, 0.12)"
          intensity={0.12}
          borderGlow={0.35}
          className="!rounded-[12px] !p-3.5 bg-white border border-line"
        >
          <div className="flex items-center justify-between text-[11px] text-[var(--text-2)]">
            <span>Open jobs</span>
          </div>
          <div className="text-xl font-bold text-ink-900 font-mono tabular-nums mt-1.5">
            {Number(proStats?.open_jobs ?? 0)}
          </div>
          <Link to={`${base}/find-work`} className="text-[11px] font-medium text-accent hover:underline mt-1 inline-block">
            Browse jobs
          </Link>
        </SpotlightCard>

        <SpotlightCard
          theme={themeMode}
          spotlightColor="rgba(15, 118, 110, 0.12)"
          intensity={0.12}
          borderGlow={0.35}
          className="!rounded-[12px] !p-3.5 bg-white border border-line"
        >
          <div className="flex items-center justify-between text-[11px] text-[var(--text-2)]">
            <span>My active bids</span>
          </div>
          <div className="text-xl font-bold text-ink-900 font-mono tabular-nums mt-1.5">
            {Number(proStats?.active_bids ?? 0)}
          </div>
          <Link to={`${base}/my-bids`} className="text-[11px] font-medium text-accent hover:underline mt-1 inline-block">
            View bids
          </Link>
        </SpotlightCard>

        <SpotlightCard
          theme={themeMode}
          spotlightColor="rgba(15, 118, 110, 0.12)"
          intensity={0.12}
          borderGlow={0.35}
          className="!rounded-[12px] !p-3.5 bg-white border border-line"
        >
          <div className="flex items-center justify-between text-[11px] text-[var(--text-2)]">
            <span>Active contracts</span>
          </div>
          <div className="text-xl font-bold text-ink-900 font-mono tabular-nums mt-1.5">
            {Number(proStats?.active_contracts ?? 0)}
          </div>
          <Link to={isArch ? `${base}/clients` : `${base}/contracts`} className="text-[11px] font-medium text-accent hover:underline mt-1 inline-block">
            View contracts
          </Link>
        </SpotlightCard>

        <SpotlightCard
          theme={themeMode}
          spotlightColor="rgba(15, 118, 110, 0.12)"
          intensity={0.12}
          borderGlow={0.35}
          className="!rounded-[12px] !p-3.5 bg-white border border-line"
        >
          <div className="flex items-center justify-between text-[11px] text-[var(--text-2)]">
            <span>Milestones waiting</span>
          </div>
          <div className="text-xl font-bold text-ink-900 font-mono tabular-nums mt-1.5">
            {Number(proStats?.milestones_waiting ?? 0)}
          </div>
          <Link to={isArch ? `${base}/clients` : `${base}/contracts`} className="text-[11px] font-medium text-accent hover:underline mt-1 inline-block">
            Review milestones
          </Link>
        </SpotlightCard>

        <SpotlightCard
          theme={themeMode}
          spotlightColor="rgba(15, 118, 110, 0.12)"
          intensity={0.12}
          borderGlow={0.35}
          className="!rounded-[12px] !p-3.5 bg-white border border-line"
        >
          <div className="flex items-center justify-between text-[11px] text-[var(--text-2)]">
            <span>Earnings this month</span>
          </div>
          <div className="text-lg font-bold text-ink-900 font-mono tabular-nums mt-1.5">
            Rs {Number(proStats?.earnings_this_month_pkr ?? 0).toLocaleString()}
          </div>
          <Link to={`${base}/earnings`} className="text-[11px] font-medium text-accent hover:underline mt-1 inline-block">
            View earnings
          </Link>
        </SpotlightCard>
      </div>

      {/* Main High-Density Grid: Client Designs Table + Next Actions & Recent Conversations */}
      <div className="grid lg:grid-cols-12 gap-4 items-start">
        <div className="lg:col-span-7 space-y-4">
          <Card padding="md" className="bg-white space-y-3">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-sm font-bold text-ink-900">Client designs</h2>
              <Link to={isArch ? `${base}/reviews` : `${base}/projects`} className="text-xs font-medium text-accent hover:underline">
                View all ({clientDesigns.length})
              </Link>
            </div>
            {loading ? (
              <Skeleton className="h-36 w-full" />
            ) : clientDesigns.length === 0 ? (
              <EmptyState
                variant="plan"
                icon={<FileCheck2 className="h-5 w-5" />}
                title="No client designs yet"
                description="Homeowners find your profile in the Marketplace and send designs for review or costing."
                action={
                  <Link to={`${base}/listings`}>
                    <Button variant="secondary" size="sm">
                      {listingLive ? 'View your listing' : 'Publish your listing'}
                    </Button>
                  </Link>
                }
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="border-b border-line text-[11px] text-[var(--text-2)] text-left">
                      <th className="py-2 pr-2 font-semibold">Homeowner</th>
                      <th className="py-2 pr-2 font-semibold">Design</th>
                      <th className="py-2 pr-2 font-semibold">Sent</th>
                      <th className="py-2 pr-2 font-semibold">Status</th>
                      <th className="py-2 text-right font-semibold">Comments</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line">
                    {clientDesigns.slice(0, 8).map((d) => (
                      <tr key={d.project_id} className="hover:bg-paper/60">
                        <td className="py-2.5 pr-2 font-medium text-ink-900 whitespace-nowrap">{d.homeowner}</td>
                        <td className="py-2.5 pr-2">
                          <Link
                            to={`/app/homeowner/workspace/${encodeURIComponent(d.project_id)}?tab=2d&comments=1`}
                            className="font-semibold text-[var(--primary)] hover:underline"
                          >
                            {d.title}
                          </Link>
                        </td>
                        <td className="py-2.5 pr-2 text-[var(--text-2)] whitespace-nowrap">{formatRelativeTime(d.sent_at)}</td>
                        <td className="py-2.5 pr-2 whitespace-nowrap">
                          <Badge tone={d.awaiting ? 'warning' : 'success'}>{d.statusLabel}</Badge>
                        </td>
                        <td className="py-2.5 text-right font-mono tabular-nums text-ink-900">{d.total}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>

          {!isArch && (
            <Card padding="md" className="bg-white flex items-center justify-between gap-4 flex-wrap">
              <div className="space-y-0.5">
                <h2 className="text-sm font-bold text-ink-900">Material &amp; labour price list</h2>
                <p className="text-xs text-[var(--text-2)]">
                  {priceRows.length === 0
                    ? 'Submit current city rates so homeowner estimates stay realistic.'
                    : `${priceRows.length} submitted · ${priceRows.filter((p) => p.status === 'approved').length} approved · ${priceRows.filter((p) => p.status === 'pending').length} pending`}
                </p>
              </div>
              <Link to="/app/contractor/prices">
                <Button variant="secondary" size="sm" rightIcon={<ArrowRight className="h-3.5 w-3.5" />}>
                  Manage My Prices
                </Button>
              </Link>
            </Card>
          )}
        </div>

        <div className="lg:col-span-5 space-y-4">
          {/* Next actions */}
          <Card padding="md" className="bg-white space-y-2.5">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold text-ink-900">Next actions</h2>
              <Badge tone="neutral">{nextActions.length}</Badge>
            </div>
            {loading ? (
              <Skeleton className="h-24 w-full" />
            ) : nextActions.length === 0 ? (
              <p className="text-xs text-[var(--text-2)] py-2">
                You are verified, listed, and caught up on all messages and client designs.
              </p>
            ) : (
              <div className="space-y-2">
                {nextActions.map((act) => (
                  <Link
                    key={act.id}
                    to={act.to}
                    className="flex items-center justify-between gap-2 p-2.5 rounded-lg border border-line hover:border-[var(--primary)] bg-paper/40 transition-colors"
                  >
                    <div className="min-w-0">
                      <p className="text-xs font-semibold text-ink-900 truncate">{act.label}</p>
                      <p className="text-[11px] text-[var(--text-2)] truncate">{act.detail}</p>
                    </div>
                    <ArrowRight className="h-3.5 w-3.5 text-[var(--primary)] shrink-0" />
                  </Link>
                ))}
              </div>
            )}
          </Card>

          {/* Recent conversations */}
          <Card padding="md" className="bg-white space-y-2.5">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold text-ink-900">Recent conversations</h2>
              <Link to={`${base}/messages`} className="text-xs font-medium text-accent hover:underline">
                Open inbox
              </Link>
            </div>
            {loading ? (
              <Skeleton className="h-24 w-full" />
            ) : recentConversations.length === 0 ? (
              <p className="text-xs text-[var(--text-2)] py-2">
                No conversations yet. Homeowners message you from your Marketplace listing.
              </p>
            ) : (
              <div className="divide-y divide-line">
                {recentConversations.map((c) => (
                  <Link
                    key={String(c.id)}
                    to={`${base}/messages?conversation=${encodeURIComponent(String(c.id))}`}
                    className="py-2 flex items-center justify-between gap-2 hover:bg-paper/60 px-1.5 -mx-1.5 rounded"
                  >
                    <div className="min-w-0">
                      <p className={`text-xs truncate ${Number(c.unread || 0) > 0 ? 'font-bold text-ink-900' : 'font-medium text-ink-900'}`}>
                        {c.with?.name || 'Homeowner'}
                      </p>
                      <p className="text-[11px] text-[var(--text-2)] truncate">
                        {c.last_from_me ? 'You: ' : ''}{c.last_message || 'No messages'}
                      </p>
                    </div>
                    <div className="flex items-center gap-1.5 shrink-0">
                      {Number(c.unread || 0) > 0 && (
                        <Badge tone="warning">{c.unread}</Badge>
                      )}
                      <span className="text-[10px] font-mono text-[var(--text-2)]">
                        {formatRelativeTime(c.last_at || c.updated_at)}
                      </span>
                    </div>
                  </Link>
                ))}
              </div>
            )}
          </Card>

          {/* Recent activity */}
          <Card padding="md" className="bg-white space-y-2.5">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-sm font-bold text-ink-900">Recent activity</h2>
              <Link to={`${base}/notifications`} className="text-xs font-medium text-accent hover:underline">
                All notices
              </Link>
            </div>

            {loading ? (
              <Skeleton className="h-24 w-full" />
            ) : recentNotices.length === 0 ? (
              <p className="text-xs text-[var(--text-2)] py-2">No recent activity yet.</p>
            ) : (
              <div className="divide-y divide-[var(--border)]">
                {recentNotices.map((n) => {
                  const target = normalizeNoticeLink(n.link, user?.role);
                  const content = (
                    <div className="py-2 flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <p className={`text-xs ${n.read ? 'text-ink-700' : 'font-semibold text-ink-900'} truncate`}>
                          {n.title}
                        </p>
                        {n.body && (
                          <p className="text-[11px] text-[var(--text-2)] line-clamp-1">{n.body}</p>
                        )}
                      </div>
                      <span className="text-[10px] font-mono text-[var(--text-2)] shrink-0">
                        {formatRelativeTime(n.created_at)}
                      </span>
                    </div>
                  );
                return target ? (
                  <Link key={String(n.id)} to={target} className="block hover:bg-paper -mx-2 px-2 rounded">
                    {content}
                  </Link>
                ) : (
                  <div key={String(n.id)}>{content}</div>
                );
              })}
            </div>
          )}
          </Card>

          {/* Role-specific Pro Work Preview Card */}
          {isArch ? (
            <Card padding="md" className="bg-[var(--surface-1)] border-[var(--border)] space-y-3">
              <div className="flex items-center justify-between gap-2">
                <h2 className="text-sm font-bold text-[var(--ink)]">Upcoming consultations</h2>
                <Badge tone="accent">{proStats?.active_contracts ?? 0} active</Badge>
              </div>
              {consultations.length === 0 ? (
                <p className="text-xs text-[var(--muted)] py-2">No consultations booked yet.</p>
              ) : (
                <div className="divide-y divide-[var(--border)]">
                  {consultations.slice(0, 3).map((c) => (
                    <div key={c.id} className="py-2 space-y-0.5 text-xs">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-[var(--ink)]">{c.client_name || 'Homeowner'}</span>
                        <span className="font-mono text-[11px] text-[var(--accent)]">{c.start_at}</span>
                      </div>
                      <p className="text-[11px] text-[var(--muted)]">{c.notes || c.mode}</p>
                    </div>
                  ))}
                </div>
              )}
              <Link to="/app/architect/consultations" className="text-xs font-medium text-[var(--accent)] hover:underline inline-block">
                View schedule →
              </Link>
            </Card>
          ) : (
            <Card padding="md" className="bg-[var(--surface-1)] border-[var(--border)] space-y-3">
              <div className="flex items-center justify-between gap-2">
                <h2 className="text-sm font-bold text-[var(--ink)]">Open jobs near me</h2>
                <Badge tone="accent">{proStats?.open_jobs ?? openJobs.length} open</Badge>
              </div>
              {openJobs.length === 0 ? (
                <p className="text-xs text-[var(--muted)] py-2">No open jobs posted yet.</p>
              ) : (
                <div className="divide-y divide-[var(--border)]">
                  {openJobs.slice(0, 2).map((j) => (
                    <div key={j.id} className="py-2 space-y-1 text-xs">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-[var(--ink)] truncate">{j.title}</span>
                        <Link to="/app/contractor/find-work">
                          <Button variant="secondary" size="sm">Bid</Button>
                        </Link>
                      </div>
                      <p className="text-[11px] text-[var(--muted)]">
                        {j.city} · Rs {Number(j.budget_min ?? j.budget_min_pkr ?? 0).toLocaleString('en-PK')} – {Number(j.budget_max ?? j.budget_max_pkr ?? 0).toLocaleString('en-PK')}
                      </p>
                    </div>
                  ))}
                </div>
              )}
              <p className="text-[11px] text-[var(--muted)] pt-1 border-t border-[var(--border)]">
                Active contracts: {proStats?.active_contracts ?? 0} · <Link to="/app/contractor/quotations" className="text-[var(--accent)] hover:underline">Open quotations</Link>
              </p>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
};

export const ArchitectDashboardPage: React.FC = () => <ProOverviewDashboard roleKind="architect" />;

export const ContractorDashboardPage: React.FC = () => <ProOverviewDashboard roleKind="contractor" />;

export const ProviderDashboardPage: React.FC = () => (
  <div className="space-y-6 animate-fade-rise">
    <PageHeader
      title="Marketplace Provider Studio"
      description="Service listings, portfolio items, client requests and PKR quotations."
    />
    <Card padding="lg" className="space-y-2 bg-white max-w-2xl">
      <div className="flex items-center gap-2 text-sm font-semibold text-ink-900">
        <Briefcase className="h-4 w-4 text-[var(--primary)]" />
        <span>Provider Portal</span>
      </div>
      <p className="text-xs text-[var(--text-2)] leading-relaxed">
        Manage your verification, service listings, and client messages from the sidebar.
      </p>
    </Card>
  </div>
);

export const AdminDashboardPage: React.FC = () => (
  <div className="space-y-6 animate-fade-rise">
    <PageHeader
      title="Administrator Console"
      description="Platform governance, user management, rate tables and system health."
    />
    <Card padding="lg" className="space-y-2 bg-white max-w-2xl">
      <div className="flex items-center gap-2 text-sm font-semibold text-ink-900">
        <HardHat className="h-4 w-4 text-[var(--primary)]" />
        <span>Admin Tools</span>
      </div>
      <p className="text-xs text-[var(--text-2)] leading-relaxed">
        Select an administration module from the sidebar.
      </p>
    </Card>
  </div>
);

// Re-export AlertCircle to keep icon imports used if needed
void AlertCircle;
