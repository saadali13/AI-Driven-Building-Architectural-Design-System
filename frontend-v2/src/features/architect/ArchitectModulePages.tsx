import { budgetText } from '../community/proUi';
import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import {
  BookOpen,
  CalendarClock,
  CheckCircle2,
  Eye,
  EyeOff,
  FileText,
  FolderKanban,
  History,
  ImagePlus,
  Pencil,
  Plus,
  Search,
  Send,
  ShieldCheck,
  Trash2,
  Users,
} from 'lucide-react';
import { Badge, Button, Card, EmptyState, ErrorBanner, PageHeader, Skeleton } from '../../design-system';
import { apiService } from '../../services/apiService';
import { communityApi } from '../../services/communityApi';
import { formatJobKind, proWorkApi } from '../../services/proWorkApi';
import { RulesAppliedPanel } from '../workspace/RulesAppliedPanel';
import ClientManagementHub, { type ProClientItem } from './ClientManagementHub';

const formatPkr = (n?: number | null) => {
  const val = Number(n || 0);
  return `Rs ${val.toLocaleString('en-PK')}`;
};

const WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

export const ArchitectClientsPage: React.FC = () => {
  const [clients, setClients] = useState<ProClientItem[]>([]);
  const [contracts, setContracts] = useState<any[]>([]);
  const [quotations, setQuotations] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);

  const load = useCallback(() => {
    setLoading(true);
    Promise.allSettled([
      proWorkApi.listClients(),
      proWorkApi.myContracts(),
      proWorkApi.listQuotations(),
    ])
      .then(([clRes, ctRes, qtRes]) => {
        if (clRes.status === 'fulfilled') {
          setClients(Array.isArray(clRes.value?.items) ? clRes.value.items : []);
        }
        if (ctRes.status === 'fulfilled') {
          setContracts(Array.isArray(ctRes.value?.items) ? ctRes.value.items : []);
        }
        if (qtRes.status === 'fulfilled') {
          setQuotations(Array.isArray(qtRes.value?.items) ? qtRes.value.items : []);
        }
        if (ctRes.status === 'rejected' && clRes.status === 'rejected') {
          setError(ctRes.reason?.message || 'Failed to load clients & contracts');
        } else {
          setError(null);
        }
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handleSubmitMilestone = async (milestoneId: number, evidence: string) => {
    setBusyId(milestoneId);
    try {
      await proWorkApi.milestoneAction({
        action: 'submit',
        milestone_id: milestoneId,
        evidence: evidence.trim() ? [evidence.trim()] : [],
      });
      load();
    } catch (err: any) {
      setError(err?.message || 'Failed to submit milestone');
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-6 max-w-[1200px]">
      <PageHeader
        title="Clients & Contracts"
        description="Client relationships, signed contracts, pending quotations, and milestone deliverables."
        actions={
          <Link to="/app/architect/reviews">
            <Button variant="primary" size="sm">Open Review Queue</Button>
          </Link>
        }
      />

      <ErrorBanner
        message={error}
        onRetry={load}
        action={
          error?.toLowerCase().includes('verified') ? (
            <Link to="/app/architect/verification" className="underline font-semibold text-[var(--ink)]">
              Get Verified
            </Link>
          ) : undefined
        }
      />

      {loading ? (
        <Skeleton className="h-56 w-full rounded-[12px]" />
      ) : (
        <ClientManagementHub
          clients={clients}
          contracts={contracts}
          quotations={quotations}
          onSubmitMilestone={handleSubmitMilestone}
          busyMilestoneId={busyId}
        />
      )}
    </div>
  );
};

export const ArchitectConsultationsPage: React.FC = () => {
  const [items, setItems] = useState<any[]>([]);
  const [slots, setSlots] = useState<Array<{ weekday: number; start_hhmm: string; end_hhmm: string }>>([]);
  const [loading, setLoading] = useState(true);
  const [savingSlots, setSavingSlots] = useState(false);
  const [newSlot, setNewSlot] = useState({ weekday: 0, start_hhmm: '10:00', end_hhmm: '13:00' });
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    setLoading(true);
    Promise.all([proWorkApi.listConsultations(), proWorkApi.getAvailability()])
      .then(([cRes, aRes]) => {
        setItems(Array.isArray(cRes.items) ? cRes.items : []);
        setSlots(Array.isArray(aRes.items) ? aRes.items : []);
        setError(null);
      })
      .catch((err) => setError(err?.message || 'Failed to load consultations'))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handleAction = async (id: number, action: 'confirm' | 'done' | 'cancel') => {
    await proWorkApi.consultationAction({ action, consultation_id: id });
    load();
  };

  const handleAddSlot = async () => {
    const updated = [...slots, newSlot];
    setSavingSlots(true);
    try {
      await proWorkApi.saveAvailability(updated);
      setSlots(updated);
      setNotice('Availability saved.');
    } finally {
      setSavingSlots(false);
    }
  };

  const handleRemoveSlot = async (idx: number) => {
    const updated = slots.filter((_, i) => i !== idx);
    setSavingSlots(true);
    try {
      await proWorkApi.saveAvailability(updated);
      setSlots(updated);
    } finally {
      setSavingSlots(false);
    }
  };

  return (
    <div className="space-y-6 max-w-[1200px]">
      <PageHeader
        title="Consultations"
        description="Scheduled client plan reviews and weekly studio availability."
        actions={
          <Link to="/app/architect/messages">
            <Button variant="secondary" size="sm">Open Messages</Button>
          </Link>
        }
      />
      <ErrorBanner message={error} onRetry={load} />

      {notice && (
        <div className="rounded-[8px] border border-[var(--accent)]/40 bg-[var(--accent)]/10 px-4 py-2 text-xs text-[var(--accent)]">
          {notice}
        </div>
      )}

      {loading ? (
        <Skeleton className="h-40 w-full rounded-[12px]" />
      ) : items.length === 0 ? (
        <EmptyState
          icon={<CalendarClock className="h-5 w-5" />}
          title="No consultations booked"
          description="When homeowners book a review session with your studio, it appears here."
        />
      ) : (
        <Card padding="none" className="bg-[var(--surface-1)] border-[var(--border)] divide-y divide-[var(--border)]">
          {items.map((c) => (
            <div key={c.id} className="p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
              <div className="flex items-start gap-3">
                <CalendarClock className="h-4 w-4 text-[var(--accent)] mt-0.5 shrink-0" />
                <div>
                  <p className="font-semibold text-[var(--ink)]">
                    {c.client_name || 'Homeowner'} — {c.notes || 'Plan Review'}
                  </p>
                  <p className="text-[var(--muted)]">
                    {c.mode} · {c.minutes} min · {c.start_at}
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2 flex-wrap">
                <Badge tone={c.status === 'confirmed' ? 'accent' : c.status === 'done' ? 'success' : 'neutral'}>
                  {c.status}
                </Badge>
                {c.status === 'requested' && (
                  <Button variant="primary" size="sm" onClick={() => handleAction(c.id, 'confirm')}>Confirm</Button>
                )}
                {c.status === 'confirmed' && (
                  <Button variant="secondary" size="sm" onClick={() => handleAction(c.id, 'done')}>Mark Done</Button>
                )}
                {(c.status === 'requested' || c.status === 'confirmed') && (
                  <Button variant="ghost" size="sm" onClick={() => handleAction(c.id, 'cancel')}>Cancel</Button>
                )}
              </div>
            </div>
          ))}
        </Card>
      )}

      <Card padding="md" className="bg-[var(--surface-1)] border-[var(--border)] space-y-4">
        <div>
          <h3 className="text-sm font-bold text-[var(--ink)]">Weekly Availability Slots</h3>
          <p className="text-xs text-[var(--muted)]">Hours when clients can request 1:1 architectural consultations.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          {slots.map((s, idx) => (
            <div key={`${s.weekday}-${s.start_hhmm}-${idx}`} className="inline-flex items-center gap-2 px-3 py-1.5 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] text-xs text-[var(--ink)]">
              <span className="font-semibold">{WEEKDAYS[s.weekday] || 'Day'}</span>
              <span className="font-mono text-[var(--muted)]">{s.start_hhmm}–{s.end_hhmm}</span>
              <button
                type="button"
                onClick={() => handleRemoveSlot(idx)}
                className="text-[var(--muted)] hover:text-[var(--danger)]"
                aria-label="Remove slot"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
          ))}
        </div>
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <select
            value={newSlot.weekday}
            onChange={(e) => setNewSlot((p) => ({ ...p, weekday: Number(e.target.value) }))}
            className="min-h-[38px] px-2.5 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] text-[var(--ink)]"
          >
            {WEEKDAYS.map((d, i) => (
              <option key={d} value={i}>{d}</option>
            ))}
          </select>
          <input
            type="time"
            value={newSlot.start_hhmm}
            onChange={(e) => setNewSlot((p) => ({ ...p, start_hhmm: e.target.value }))}
            className="min-h-[38px] px-2.5 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] text-[var(--ink)]"
          />
          <span className="text-[var(--muted)]">to</span>
          <input
            type="time"
            value={newSlot.end_hhmm}
            onChange={(e) => setNewSlot((p) => ({ ...p, end_hhmm: e.target.value }))}
            className="min-h-[38px] px-2.5 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] text-[var(--ink)]"
          />
          <Button variant="secondary" size="sm" disabled={savingSlots} onClick={handleAddSlot} leftIcon={<Plus className="h-3.5 w-3.5" />}>
            Add Slot
          </Button>
        </div>
      </Card>
    </div>
  );
};

export { ArchitectValidationPage } from './ArchitectValidationPage';

export const ArchitectRegulationsPage: React.FC = () => {
  const [projects, setProjects] = useState<any[]>([]);
  const [selectedId, setSelectedId] = useState<string>('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadProjects = useCallback(() => {
    setLoading(true);
    setError(null);
    // the designs homeowners sent to this studio, not the architect's own projects
    apiService
      .getSharesWithMe()
      .then((shares: any) => {
        const list = (Array.isArray(shares) ? shares : []).map((s: any) => ({
          project_id: String(s.project_id || s.project?.project_id || s.id || ''),
          title: [s.project?.title || s.title, s.owner?.name || s.owner_name].filter(Boolean).join(' · '),
        }));
        setProjects(list);
        if (list.length > 0 && !selectedId) {
          setSelectedId(String(list[0].project_id || list[0].id || ''));
        }
      })
      .catch((err: any) => setError(err?.message || 'Failed to load client designs.'))
      .finally(() => setLoading(false));
  }, [selectedId]);

  useEffect(() => {
    loadProjects();
  }, [loadProjects]);

  return (
    <div className="space-y-6 max-w-[1200px]">
      <PageHeader
        title="Building Regulations"
        description="Inspect the authority rules, required setbacks, and source citations for a client design."
        actions={
          <Link to="/app/architect/reviews">
            <Button variant="secondary" size="sm">Open Design Reviews</Button>
          </Link>
        }
      />
      {error && (
        <ErrorBanner
          message={error}
          onRetry={loadProjects}
        />
      )}
      {loading ? (
        <Card padding="lg" className="bg-[var(--surface-1)] border-[var(--border)]">
          <Skeleton className="h-40 w-full" />
        </Card>
      ) : projects.length === 0 ? (
        <Card padding="lg" className="bg-[var(--surface-1)] border-[var(--border)]">
          <EmptyState
            icon={<BookOpen className="h-5 w-5" />}
            title="No client designs available"
            description="Open a client design or receive a shared design review to inspect its applied society rules."
            action={
              <Link to="/app/architect/reviews">
                <Button variant="primary" size="sm">Open Design Reviews</Button>
              </Link>
            }
          />
        </Card>
      ) : (
        <Card padding="lg" className="bg-[var(--surface-1)] border-[var(--border)] space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border)] pb-3">
            <label htmlFor="arch-reg-project" className="text-xs font-semibold text-[var(--ink)]">
              Client design
            </label>
            <select
              id="arch-reg-project"
              value={selectedId}
              onChange={(e) => setSelectedId(e.target.value)}
              className="h-9 px-3 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] text-xs text-[var(--ink)] min-w-[260px]"
            >
              {projects.map((p) => {
                const pid = String(p.project_id || p.id || '');
                const label = String(p.project_title || p.title || p.name || pid);
                return (
                  <option key={pid} value={pid}>
                    {label}
                  </option>
                );
              })}
            </select>
          </div>
          {selectedId && <RulesAppliedPanel projectId={selectedId} isAdmin={false} />}
        </Card>
      )}
    </div>
  );
};

export { ArchitectDocumentsPage } from './ArchitectDocumentsPage';

export const ArchitectSavedDesignsPage: React.FC = () => {
  const [shares, setShares] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    setLoading(true);
    apiService
      .getSharesWithMe()
      .then((list) => {
        setShares(Array.isArray(list) ? list : []);
        setError(null);
      })
      .catch((err) => {
        setShares([]);
        setError(err?.message || 'Failed to load shared designs');
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <div className="space-y-6 max-w-[1200px]">
      <PageHeader
        title="Saved Designs"
        description="Client designs shared with your studio."
        actions={
          <Link to="/app/architect/reviews">
            <Button variant="primary" size="sm">Review Queue</Button>
          </Link>
        }
      />
      <ErrorBanner message={error} onRetry={load} />
      {loading ? (
        <Skeleton className="h-40 w-full rounded-[12px]" />
      ) : shares.length === 0 ? (
        <Card padding="lg" className="bg-[var(--surface-1)] border-[var(--border)]">
          <EmptyState
            icon={<FolderKanban className="h-5 w-5" />}
            title="No shared designs yet"
            description="When a homeowner shares a project with you, it appears here for 2D/3D inspection."
            action={
              <Link to="/app/architect/listings">
                <Button variant="secondary" size="sm">Manage Studio Listing</Button>
              </Link>
            }
          />
        </Card>
      ) : (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {shares.map((s) => {
            const pid = String(s.project_id || s.id || '');
            return (
              <Card key={pid} padding="md" className="bg-[var(--surface-1)] border-[var(--border)] space-y-2">
                <p className="text-sm font-bold text-[var(--ink)]">{s.project?.title || s.title || pid}</p>
                <p className="text-xs text-[var(--muted)]">Owner: {s.owner_name || 'Homeowner'}</p>
                <Link to={`/app/homeowner/workspace/${encodeURIComponent(pid)}?tab=2d`}>
                  <Button variant="secondary" size="sm">Open Plan</Button>
                </Link>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
};

export const ArchitectHistoryPage: React.FC = () => {
  const [contracts, setContracts] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    setLoading(true);
    proWorkApi
      .myContracts()
      .then((res) => {
        setContracts(Array.isArray(res.items) ? res.items : []);
        setError(null);
      })
      .catch((err) => {
        setContracts([]);
        setError(err?.message || 'Failed to load project history');
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <div className="space-y-6 max-w-[1200px]">
      <PageHeader
        title="Project History"
        description="Completed and active client contracts across your studio."
        actions={
          <Link to="/app/architect/clients">
            <Button variant="secondary" size="sm">View Contracts</Button>
          </Link>
        }
      />
      <ErrorBanner message={error} onRetry={load} />
      {loading ? (
        <Skeleton className="h-40 w-full rounded-[12px]" />
      ) : contracts.length === 0 ? (
        <Card padding="lg" className="bg-[var(--surface-1)] border-[var(--border)]">
          <EmptyState
            icon={<History className="h-5 w-5" />}
            title="No project history yet"
            description="Your accepted architectural contracts and milestone logs will appear here."
            action={
              <Link to="/app/architect/find-work">
                <Button variant="primary" size="sm">Find Work</Button>
              </Link>
            }
          />
        </Card>
      ) : (
        <Card padding="none" className="bg-[var(--surface-1)] border-[var(--border)] divide-y divide-[var(--border)]">
          {contracts.map((c) => (
            <div key={c.id} className="p-4 flex items-center justify-between gap-3 text-xs">
              <div className="flex items-center gap-3">
                <History className="h-4 w-4 text-[var(--accent)] shrink-0" />
                <div>
                  <p className="font-semibold text-[var(--ink)]">{c.title}</p>
                  <p className="text-[var(--muted)]">Client: {c.client_name || 'Homeowner'}</p>
                </div>
              </div>
              <Badge tone="accent">{c.status}</Badge>
            </div>
          ))}
        </Card>
      )}
    </div>
  );
};

export const ArchitectFindWorkPage: React.FC = () => {
  const [jobs, setJobs] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [cityFilter, setCityFilter] = useState('');
  const [biddingJobId, setBiddingJobId] = useState<number | null>(null);
  const [bidAmount, setBidAmount] = useState('');
  const [bidDays, setBidDays] = useState('');
  const [bidMessage, setBidMessage] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [verLoading, setVerLoading] = useState(true);
  const [isVerified, setIsVerified] = useState(true);

  const load = useCallback(() => {
    setLoading(true);
    proWorkApi
      .listJobs(cityFilter ? { city: cityFilter } : undefined)
      .then((res) => {
        setJobs((Array.isArray(res.items) ? res.items : []).filter((j: any) => j.kind !== 'construction')); // a contractor's work
        setError(null);
      })
      .catch((err) => setError(err?.message || 'Failed to load open jobs'))
      .finally(() => setLoading(false));
  }, [cityFilter]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    communityApi
      .getMyVerification()
      .then((v) => {
        const latest = v?.applications?.[0];
        setIsVerified(Boolean(v?.badge || latest?.status === 'approved'));
      })
      .catch(() => setIsVerified(true))
      .finally(() => setVerLoading(false));
  }, []);

  const handleSendBid = async (jobId: number) => {
    setSubmitting(true);
    setError(null);
    try {
      await proWorkApi.sendBid({
        job_id: jobId,
        amount: Number(bidAmount),
        days: Number(bidDays),
        message: bidMessage.trim(),
      });
      setBiddingJobId(null);
      setBidAmount('');
      setBidDays('');
      setBidMessage('');
      setFeedback('Bid submitted! Track it under My Bids.');
    } catch (err: any) {
      setError(err?.message || 'Could not submit bid');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6 max-w-[1200px]">
      <PageHeader
        title="Find Work"
        description="Open residential design briefs, plan reviews, and consultation requests."
        actions={
          <Link to="/app/architect/my-bids">
            <Button variant="secondary" size="sm">View My Bids</Button>
          </Link>
        }
      />

      <div className="flex flex-wrap items-center gap-3">
        <div className="relative max-w-xs flex-1">
          <Search className="h-4 w-4 text-[var(--muted)] absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="search"
            value={cityFilter}
            onChange={(e) => setCityFilter(e.target.value)}
            placeholder="Filter by city (Islamabad, Lahore...)"
            className="w-full min-h-[40px] pl-9 pr-3 rounded-[8px] border border-[var(--border)] bg-[var(--surface-1)] text-xs text-[var(--ink)]"
          />
        </div>
      </div>

      {!verLoading && !isVerified && (
        <div className="rounded-[8px] border border-[var(--warning)]/40 bg-[var(--warning)]/10 px-4 py-2.5 text-xs text-[var(--warning)] flex flex-wrap items-center gap-2">
          <span>Get verified first to submit bids on open jobs.</span>
          <Link to="/app/architect/verification" className="underline font-semibold text-[var(--ink)]">
            Get Verified
          </Link>
        </div>
      )}
      {feedback && (
        <div className="rounded-[8px] border border-[var(--accent)]/40 bg-[var(--accent)]/10 px-4 py-2.5 text-xs text-[var(--accent)] flex items-center gap-2">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{feedback}</span>
        </div>
      )}
      <ErrorBanner
        message={error}
        onRetry={load}
        action={
          error?.toLowerCase().includes('verified') ? (
            <Link to="/app/architect/verification" className="underline font-semibold text-[var(--ink)]">
              Get Verified
            </Link>
          ) : undefined
        }
      />

      {loading ? (
        <Skeleton className="h-48 w-full rounded-[12px]" />
      ) : jobs.length === 0 ? (
        <EmptyState
          icon={<Search className="h-5 w-5" />}
          title="No open jobs found"
          description="Check back soon or clear your city filter."
        />
      ) : (
        <Card padding="none" className="bg-[var(--surface-1)] border-[var(--border)] divide-y divide-[var(--border)]">
          {jobs.map((j) => (
            <div key={j.id} className="p-4 space-y-3 text-xs">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2 flex-wrap">
                    <p className="font-semibold text-[var(--ink)] text-sm">{j.title}</p>
                    <Badge tone="accent">{formatJobKind(j.kind)}</Badge>
                    {j.city && <Badge tone="neutral">{j.city}</Badge>}
                  </div>
                  <p className="text-[var(--muted)] mt-1">
                    {j.plot_size ? `${j.plot_size} · ` : ''}
                    {budgetText(j)}
                    {j.deadline ? ` · Due ${j.deadline}` : ''}
                    {j.client_name ? ` · Posted by ${j.client_name}` : ''}
                  </p>
                  {j.description && <p className="text-[var(--ink)]/85 mt-1.5">{j.description}</p>}
                </div>
                <Button
                  variant={biddingJobId === j.id ? 'secondary' : 'primary'}
                  size="sm"
                  onClick={() => setBiddingJobId(biddingJobId === j.id ? null : j.id)}
                >
                  {biddingJobId === j.id ? 'Cancel' : 'Send Bid'}
                </Button>
              </div>

              {biddingJobId === j.id && (
                <div className="rounded-[10px] border border-[var(--border)] bg-[var(--surface-2)] p-3 space-y-3">
                  <div className="grid sm:grid-cols-2 gap-3">
                    <label className="space-y-1">
                      <span className="text-[11px] text-[var(--muted)]">Fee (PKR)</span>
                      <input
                        type="number"
                        value={bidAmount}
                        onChange={(e) => setBidAmount(e.target.value)}
                        className="w-full min-h-[38px] px-3 rounded-[6px] border border-[var(--border)] bg-[var(--surface-1)] text-xs text-[var(--ink)]"
                      />
                    </label>
                    <label className="space-y-1">
                      <span className="text-[11px] text-[var(--muted)]">Timeline (days)</span>
                      <input
                        type="number"
                        value={bidDays}
                        onChange={(e) => setBidDays(e.target.value)}
                        className="w-full min-h-[38px] px-3 rounded-[6px] border border-[var(--border)] bg-[var(--surface-1)] text-xs text-[var(--ink)]"
                      />
                    </label>
                  </div>
                  <label className="block space-y-1">
                    <span className="text-[11px] text-[var(--muted)]">Proposal note</span>
                    <textarea
                      rows={2}
                      value={bidMessage}
                      onChange={(e) => setBidMessage(e.target.value)}
                      placeholder="Scope, deliverables, authority experience..."
                      className="w-full p-2.5 rounded-[6px] border border-[var(--border)] bg-[var(--surface-1)] text-xs text-[var(--ink)]"
                    />
                  </label>
                  <div className="flex items-center justify-end gap-3">
                    {!verLoading && !isVerified && (
                      <span className="text-[11px] text-[var(--warning)]">Get verified first</span>
                    )}
                    <Button
                      variant="primary"
                      size="sm"
                      disabled={submitting || !(Number(bidAmount) > 0 && Number(bidDays) > 0) || (!verLoading && !isVerified)}
                      title={!verLoading && !isVerified ? 'Get verified first' : !(Number(bidAmount) > 0 && Number(bidDays) > 0) ? 'Enter your fee and the number of days' : undefined}
                      leftIcon={<Send className="h-3.5 w-3.5" />}
                      onClick={() => handleSendBid(j.id)}
                    >
                      {submitting ? 'Sending...' : 'Submit Bid'}
                    </Button>
                  </div>
                </div>
              )}
            </div>
          ))}
        </Card>
      )}
    </div>
  );
};

export const ArchitectMyBidsPage: React.FC = () => {
  const [bids, setBids] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    setLoading(true);
    proWorkApi
      .myBids()
      .then((res) => {
        setBids(Array.isArray(res.items) ? res.items : []);
        setError(null);
      })
      .catch((err) => {
        setBids([]);
        setError(err?.message || 'Failed to load bids');
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handleWithdraw = async (bidId: number) => {
    setBusyId(bidId);
    try {
      await proWorkApi.decideBid(bidId, 'withdraw');
      load();
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-6 max-w-[1200px]">
      <PageHeader
        title="My Bids"
        description="Track proposals and fee bids submitted to homeowners."
        actions={
          <Link to="/app/architect/find-work">
            <Button variant="primary" size="sm">Find More Work</Button>
          </Link>
        }
      />
      <ErrorBanner message={error} onRetry={load} />

      {loading ? (
        <Skeleton className="h-40 w-full rounded-[12px]" />
      ) : bids.length === 0 ? (
        <EmptyState
          icon={<FileText className="h-5 w-5" />}
          title="No bids submitted yet"
          description="Browse open jobs to submit your first architectural proposal."
          action={
            <Link to="/app/architect/find-work">
              <Button variant="primary" size="sm">Browse Open Jobs</Button>
            </Link>
          }
        />
      ) : (
        <Card padding="none" className="bg-[var(--surface-1)] border-[var(--border)] overflow-x-auto">
          <table className="w-full text-left text-xs min-w-[560px]">
            <thead className="bg-[var(--surface-2)] border-b border-[var(--border)] text-[var(--muted)]">
              <tr>
                <th className="px-4 py-3 font-semibold">Project</th>
                <th className="px-4 py-3 font-semibold text-right">Fee (PKR)</th>
                <th className="px-4 py-3 font-semibold">Timeline</th>
                <th className="px-4 py-3 font-semibold">Status</th>
                <th className="px-4 py-3 font-semibold text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border)]">
              {bids.map((b) => (
                <tr key={b.id} className="hover:bg-[var(--surface-2)]/60">
                  <td className="px-4 py-3">
                    <p className="font-semibold text-[var(--ink)]">{b.job_title || `Job #${b.job_id}`}</p>
                    {b.job_city && <p className="text-[11px] text-[var(--muted)]">{b.job_city}</p>}
                  </td>
                  <td className="px-4 py-3 font-mono text-right text-[var(--ink)]">{formatPkr(b.amount ?? b.amount_pkr)}</td>
                  <td className="px-4 py-3 text-[var(--muted)]">{b.days} days</td>
                  <td className="px-4 py-3">
                    <Badge
                      tone={
                        b.status === 'accepted' || b.status === 'shortlisted'
                          ? 'success'
                          : b.status === 'rejected' || b.status === 'withdrawn'
                          ? 'danger'
                          : 'neutral'
                      }
                    >
                      {b.status}
                    </Badge>
                  </td>
                  <td className="px-4 py-3 text-right">
                    {(b.status === 'sent' || b.status === 'shortlisted') && (
                      <Button
                        variant="ghost"
                        size="sm"
                        disabled={busyId === b.id}
                        onClick={() => handleWithdraw(b.id)}
                      >
                        Withdraw
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
};

export const ArchitectEarningsPage: React.FC = () => {
  const [stats, setStats] = useState<any>(null);
  const [contracts, setContracts] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    setLoading(true);
    Promise.all([proWorkApi.getStats(), proWorkApi.myContracts()])
      .then(([sRes, cRes]) => {
        setStats(sRes);
        setContracts(Array.isArray(cRes.items) ? cRes.items : []);
        setError(null);
      })
      .catch((err) => setError(err?.message || 'Failed to load earnings'))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const paidMilestones = useMemo(() => {
    const out: Array<{
      id: number;
      title: string;
      contractTitle: string;
      clientName: string;
      amount: number;
      dateStr: string;
      ts: number;
    }> = [];
    for (const c of contracts) {
      for (const m of c.milestones || []) {
        if (m.status === 'paid') {
          const ts = Number(m.updated_at || m.created_at || 0);
          const d = ts > 0 ? new Date(ts * 1000) : new Date();
          out.push({
            id: Number(m.id),
            title: String(m.title || 'Milestone'),
            contractTitle: String(c.title || `Contract #${c.id}`),
            clientName: String(c.client_name || 'Homeowner'),
            amount: Number(m.amount ?? m.amount_pkr ?? 0),
            dateStr: d.toLocaleDateString('en-PK', { year: 'numeric', month: 'short', day: 'numeric' }),
            ts: d.getTime(),
          });
        }
      }
    }
    return out.sort((a, b) => b.ts - a.ts);
  }, [contracts]);

  const monthlySeries = useMemo(() => {
    const now = new Date();
    const buckets: Array<{ key: string; label: string; total: number }> = [];
    for (let i = 5; i >= 0; i -= 1) {
      const d = new Date(now.getFullYear(), now.getMonth() - i, 1);
      const key = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`;
      const label = d.toLocaleDateString('en-PK', { month: 'short' });
      buckets.push({ key, label, total: 0 });
    }
    for (const pm of paidMilestones) {
      const d = new Date(pm.ts);
      const key = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`;
      const hit = buckets.find((b) => b.key === key);
      if (hit) hit.total += pm.amount;
    }
    return buckets;
  }, [paidMilestones]);

  const maxMonthly = Math.max(1, ...monthlySeries.map((b) => b.total));

  return (
    <div className="space-y-6 max-w-[1200px]">
      <PageHeader
        title="Earnings"
        description="Monthly earnings and paid milestones across your contracts."
      />
      <ErrorBanner message={error} onRetry={load} />
      {loading ? (
        <Skeleton className="h-32 w-full rounded-[12px]" />
      ) : (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <Card padding="md" className="bg-[var(--surface-1)] border-[var(--border)]">
              <p className="text-xs text-[var(--muted)]">Paid total</p>
              <p className="font-display text-3xl text-[var(--accent)] mt-1">{formatPkr(stats?.earnings_paid_pkr)}</p>
            </Card>
            <Card padding="md" className="bg-[var(--surface-1)] border-[var(--border)]">
              <p className="text-xs text-[var(--muted)]">Pending approval</p>
              <p className="font-display text-3xl text-[var(--ink)] mt-1">{formatPkr(stats?.earnings_pending_pkr)}</p>
            </Card>
            <Card padding="md" className="bg-[var(--surface-1)] border-[var(--border)]">
              <p className="text-xs text-[var(--muted)]">Active contracts</p>
              <p className="font-display text-3xl text-[var(--ink)] mt-1">{stats?.active_contracts ?? 0}</p>
            </Card>
          </div>

          {paidMilestones.length === 0 ? (
            <Card padding="lg" className="bg-[var(--surface-1)] border-[var(--border)]">
              <EmptyState
                icon={<FolderKanban className="h-5 w-5" />}
                title="No paid milestones yet"
                description="When a homeowner marks a milestone paid on an active contract, your monthly chart and payout history will appear here."
              />
            </Card>
          ) : (
            <>
              <Card padding="md" className="bg-[var(--surface-1)] border-[var(--border)] space-y-4">
                <div className="flex items-center justify-between gap-2">
                  <h2 className="text-sm font-bold text-[var(--ink)]">Monthly Earnings (Last 6 Months)</h2>
                  <span className="text-xs text-[var(--muted)] font-mono">PKR</span>
                </div>
                <div className="grid grid-cols-6 gap-3 items-end h-40 pt-4">
                  {monthlySeries.map((b) => {
                    const pct = b.total > 0 ? Math.max(10, Math.round((b.total / maxMonthly) * 100)) : 4;
                    return (
                      <div key={b.key} className="flex flex-col items-center justify-end h-full gap-1.5">
                        <span className="text-[10px] font-mono text-[var(--muted)] truncate max-w-full">
                          {b.total > 0 ? formatPkr(b.total) : 'Rs 0'}
                        </span>
                        <div className="w-full max-w-[44px] flex-1 flex items-end">
                          <div
                            className={`w-full rounded-t-[6px] transition-all ${
                              b.total > 0 ? 'bg-[var(--accent)]' : 'bg-[var(--surface-2)]'
                            }`}
                            style={{ height: `${pct}%` }}
                            title={`${b.label}: ${formatPkr(b.total)}`}
                          />
                        </div>
                        <span className="text-[11px] font-medium text-[var(--ink)]">{b.label}</span>
                      </div>
                    );
                  })}
                </div>
              </Card>

              <Card padding="none" className="bg-[var(--surface-1)] border-[var(--border)] overflow-x-auto">
                <div className="px-4 py-3 border-b border-[var(--border)]">
                  <h2 className="text-sm font-bold text-[var(--ink)]">Paid Milestones</h2>
                </div>
                <table className="w-full text-left text-xs min-w-[560px]">
                  <thead className="bg-[var(--surface-2)] border-b border-[var(--border)] text-[var(--muted)]">
                    <tr>
                      <th className="px-4 py-3 font-semibold">Milestone</th>
                      <th className="px-4 py-3 font-semibold">Contract</th>
                      <th className="px-4 py-3 font-semibold">Client</th>
                      <th className="px-4 py-3 font-semibold">Paid Date</th>
                      <th className="px-4 py-3 font-semibold text-right">Amount</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border)]">
                    {paidMilestones.map((pm) => (
                      <tr key={pm.id}>
                        <td className="px-4 py-3 font-semibold text-[var(--ink)]">{pm.title}</td>
                        <td className="px-4 py-3 text-[var(--muted)]">{pm.contractTitle}</td>
                        <td className="px-4 py-3 text-[var(--muted)]">{pm.clientName}</td>
                        <td className="px-4 py-3 text-[var(--muted)] font-mono">{pm.dateStr}</td>
                        <td className="px-4 py-3 font-mono text-right text-[var(--accent)] font-semibold">
                          {formatPkr(pm.amount)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </Card>
            </>
          )}
        </>
      )}
    </div>
  );
};

export const ArchitectPortfolioPage: React.FC = () => {
  const location = useLocation();
  const isContractor = location.pathname.startsWith('/app/contractor');
  const [items, setItems] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [title, setTitle] = useState('');
  const [city, setCity] = useState('');
  const [year, setYear] = useState(String(new Date().getFullYear()));
  const [plotSize, setPlotSize] = useState('');
  const [imageUrl, setImageUrl] = useState('');
  const [description, setDescription] = useState('');
  const [saving, setSaving] = useState(false);

  const load = useCallback(() => {
    setLoading(true);
    proWorkApi
      .listPortfolio()
      .then((res) => {
        setItems(Array.isArray(res.items) ? res.items : []);
        setError(null);
      })
      .catch((err) => {
        setItems([]);
        setError(err?.message || 'Failed to load portfolio');
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const resetForm = () => {
    setEditingId(null);
    setTitle('');
    setCity('');
    setYear(String(new Date().getFullYear()));
    setPlotSize('');
    setImageUrl('');
    setDescription('');
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim()) return;
    setSaving(true);
    setError(null);
    try {
      await proWorkApi.savePortfolioItem({
        action: editingId ? 'update' : 'create',
        ...(editingId ? { id: editingId } : {}),
        title: title.trim(),
        city,
        year: Number(year) || 2026,
        plot_size: plotSize,
        images: imageUrl.trim() ? [imageUrl.trim()] : [],
        description,
      });
      resetForm();
      load();
    } catch (err: any) {
      setError(err?.message || 'Failed to save portfolio project');
    } finally {
      setSaving(false);
    }
  };

  const handleEdit = (item: any) => {
    setEditingId(item.id);
    setTitle(String(item.title || ''));
    setCity(String(item.city || ''));
    setYear(String(item.year || '2026'));
    setPlotSize(String(item.plot_size || ''));
    setImageUrl(String(item.images?.[0] || ''));
    setDescription(String(item.description || ''));
  };

  const handleToggleHide = async (item: any) => {
    setError(null);
    try {
      await proWorkApi.savePortfolioItem({ action: 'toggle_hide', id: item.id, hidden: !item.hidden });
      load();
    } catch (err: any) {
      setError(err?.message || 'Failed to update visibility');
    }
  };

  const handleDelete = async (id: number) => {
    setError(null);
    try {
      await proWorkApi.savePortfolioItem({ action: 'delete', id });
      load();
    } catch (err: any) {
      setError(err?.message || 'Failed to delete portfolio item');
    }
  };

  return (
    <div className="space-y-6 max-w-[1200px]">
      <PageHeader
        title={isContractor ? 'My Portfolio' : 'Studio Portfolio'}
        description={
          isContractor
            ? 'Your completed residential builds. Manage your public Marketplace listing separately.'
            : 'Completed residential projects for homeowners. Manage your public Marketplace listing separately.'
        }
        actions={
          <Link to={isContractor ? '/app/contractor/listings' : '/app/architect/listings'}>
            <Button variant="secondary" size="sm">Marketplace Listing</Button>
          </Link>
        }
      />

      <ErrorBanner message={error} onRetry={load} />

      <Card padding="md" className="bg-[var(--surface-1)] border-[var(--border)]">
        <form onSubmit={handleSubmit} className="space-y-3 text-xs">
          <p className="font-semibold text-[var(--ink)] flex items-center gap-2">
            <ImagePlus className="h-4 w-4 text-[var(--accent)]" />
            {editingId ? 'Edit Portfolio Project' : 'Add Portfolio Project'}
          </p>
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <input
              type="text"
              required
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Project title (e.g. Modern F-11 Residence)"
              className="min-h-[38px] px-3 rounded-[6px] border border-[var(--border)] bg-[var(--surface-2)] text-[var(--ink)]"
            />
            <input
              type="text"
              value={city}
              onChange={(e) => setCity(e.target.value)}
              placeholder="City"
              className="min-h-[38px] px-3 rounded-[6px] border border-[var(--border)] bg-[var(--surface-2)] text-[var(--ink)]"
            />
            <input
              type="text"
              value={plotSize}
              onChange={(e) => setPlotSize(e.target.value)}
              placeholder="Plot size"
              className="min-h-[38px] px-3 rounded-[6px] border border-[var(--border)] bg-[var(--surface-2)] text-[var(--ink)]"
            />
            <input
              type="number"
              value={year}
              onChange={(e) => setYear(e.target.value)}
              placeholder="Year"
              className="min-h-[38px] px-3 rounded-[6px] border border-[var(--border)] bg-[var(--surface-2)] text-[var(--ink)]"
            />
          </div>
          <div className="grid sm:grid-cols-2 gap-3">
            <input
              type="text"
              value={imageUrl}
              onChange={(e) => setImageUrl(e.target.value)}
              placeholder="Image URL (optional)"
              className="min-h-[38px] px-3 rounded-[6px] border border-[var(--border)] bg-[var(--surface-2)] text-[var(--ink)]"
            />
            <input
              type="text"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Brief project highlights..."
              className="min-h-[38px] px-3 rounded-[6px] border border-[var(--border)] bg-[var(--surface-2)] text-[var(--ink)]"
            />
          </div>
          <div className="flex justify-end gap-2">
            {editingId && (
              <Button type="button" variant="secondary" size="sm" onClick={resetForm}>
                Cancel Edit
              </Button>
            )}
            <Button type="submit" variant="primary" size="sm" disabled={saving}>
              {saving ? 'Saving...' : editingId ? 'Save Changes' : 'Add Project'}
            </Button>
          </div>
        </form>
      </Card>

      {loading ? (
        <Skeleton className="h-40 w-full rounded-[12px]" />
      ) : items.length === 0 ? (
        <EmptyState
          icon={<FolderKanban className="h-5 w-5" />}
          title="No portfolio items yet"
          description="Add your past residential projects above to showcase your work."
        />
      ) : (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {items.map((item) => (
            <Card key={item.id} padding="md" className={`bg-[var(--surface-1)] border-[var(--border)] space-y-2 ${item.hidden ? 'opacity-70' : ''}`}>
              {item.images?.[0] && (
                <img
                  src={item.images[0]}
                  alt={item.title}
                  className="w-full h-36 object-cover rounded-[8px] border border-[var(--border)]"
                />
              )}
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="flex items-center gap-2 flex-wrap">
                    <h4 className="text-sm font-bold text-[var(--ink)]">{item.title}</h4>
                    {item.hidden && <Badge tone="neutral">Hidden</Badge>}
                  </div>
                  <p className="text-xs text-[var(--muted)]">
                    {item.city} · {item.plot_size} · {item.year}
                  </p>
                </div>
                <div className="flex items-center gap-1 shrink-0">
                  <button
                    type="button"
                    onClick={() => handleEdit(item)}
                    className="text-[var(--muted)] hover:text-[var(--ink)] p-1"
                    aria-label="Edit portfolio item"
                    title="Edit"
                  >
                    <Pencil className="h-4 w-4" />
                  </button>
                  <button
                    type="button"
                    onClick={() => handleToggleHide(item)}
                    className="text-[var(--muted)] hover:text-[var(--ink)] p-1"
                    aria-label={item.hidden ? 'Show portfolio item' : 'Hide portfolio item'}
                    title={item.hidden ? 'Show' : 'Hide'}
                  >
                    {item.hidden ? <Eye className="h-4 w-4" /> : <EyeOff className="h-4 w-4" />}
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDelete(item.id)}
                    className="text-[var(--muted)] hover:text-[var(--danger)] p-1"
                    aria-label="Delete portfolio item"
                    title="Delete"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
              {item.description && <p className="text-xs text-[var(--ink)]/85">{item.description}</p>}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
};
