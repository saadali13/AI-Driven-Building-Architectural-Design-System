import { budgetText, isoDay } from '../community/proUi';
import React, { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Briefcase,
  CheckCircle2,
  ClipboardCheck,
  HardHat,
  Plus,
} from 'lucide-react';
import { Badge, Button, Card, EmptyState, ErrorBanner, PageHeader, Skeleton } from '../../design-system';
import { proWorkApi } from '../../services/proWorkApi';

const formatPkr = (n?: number | null) => `Rs ${Number(n || 0).toLocaleString('en-PK')}`;

export const HomeownerJobsPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const initialProjectId = searchParams.get('projectId') || '';

  const [jobs, setJobs] = useState<any[]>([]);
  const [selectedJobId, setSelectedJobId] = useState<number | null>(null);
  const [jobBids, setJobBids] = useState<any[]>([]);
  const [contracts, setContracts] = useState<any[]>([]);
  const [logsByContract, setLogsByContract] = useState<Record<number, any[]>>({});
  const [quotations, setQuotations] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [showPostForm, setShowPostForm] = useState(Boolean(initialProjectId));
  const [kind, setKind] = useState<'full_design' | 'design_review' | 'construction' | 'renovation' | 'consultation'>('full_design');
  const [title, setTitle] = useState('');
  const [city, setCity] = useState('');
  const [plotSize, setPlotSize] = useState('');
  const [budgetMin, setBudgetMin] = useState('');
  const [budgetMax, setBudgetMax] = useState('');
  const [deadline, setDeadline] = useState('');
  const [description, setDescription] = useState('');
  const [posting, setPosting] = useState(false);

  const [msFormContractId, setMsFormContractId] = useState<number | null>(null);
  const [msTitle, setMsTitle] = useState('');
  const [msAmount, setMsAmount] = useState('');
  const [msDue, setMsDue] = useState('');

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [jRes, cRes, qRes] = await Promise.all([
        proWorkApi.listJobs({ mine: true }),
        proWorkApi.myContracts(),
        proWorkApi.listQuotations(),
      ]);
      const jList = Array.isArray(jRes.items) ? jRes.items : [];
      const cList = Array.isArray(cRes.items) ? cRes.items : [];
      setJobs(jList);
      setContracts(cList);
      setQuotations(Array.isArray(qRes.items) ? qRes.items : []);

      if (jList.length > 0) {
        const targetId = selectedJobId && jList.some((j: any) => j.id === selectedJobId) ? selectedJobId : jList[0].id;
        setSelectedJobId(targetId);
        const detail = await proWorkApi.getJobDetail(targetId);
        setJobBids(Array.isArray(detail.bids) ? detail.bids : []);
      } else {
        setSelectedJobId(null);
        setJobBids([]);
      }

      const logEntries = await Promise.all(
        cList.map(async (c: any) => {
          try {
            const l = await proWorkApi.listSiteLogs(c.id);
            return [c.id, Array.isArray(l.items) ? l.items : []] as const;
          } catch {
            return [c.id, []] as const;
          }
        })
      );
      setLogsByContract(Object.fromEntries(logEntries));
      setError(null);
    } catch (err: any) {
      setError(err?.message || 'Failed to load jobs and contracts');
    } finally {
      setLoading(false);
    }
  }, [selectedJobId]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const selectJob = async (jobId: number) => {
    setSelectedJobId(jobId);
    try {
      const detail = await proWorkApi.getJobDetail(jobId);
      setJobBids(Array.isArray(detail.bids) ? detail.bids : []);
    } catch {
      setJobBids([]);
    }
  };

  const handlePostJob = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim()) return;
    if (Number(budgetMin) > 0 && Number(budgetMax) > 0 && Number(budgetMin) > Number(budgetMax)) {
      setError('The lowest budget is more than the highest one. Please correct it.');
      return;
    }
    setError(null);
    setPosting(true);
    try {
      await proWorkApi.createJob({
        project_id: initialProjectId || undefined,
        kind,
        title: title.trim(),
        city: city.trim(),
        plot_size: plotSize.trim(),
        budget_min: Number(budgetMin) || 0,
        budget_max: Number(budgetMax) || 0,
        deadline,
        description,
      });
      setTitle('');
      setDescription('');
      setBudgetMin('');
      setBudgetMax('');
      setDeadline('');
      setShowPostForm(false);
      setNotice('Job posted! Verified architects and contractors can now send bids.');
      await loadAll();
    } catch (err: any) {
      setError(err?.message || 'Could not post job');
    } finally {
      setPosting(false);
    }
  };

  const handleBidDecision = async (bidId: number, decision: 'shortlist' | 'accept' | 'reject') => {
    try {
      await proWorkApi.decideBid(bidId, decision);
      setNotice(
        decision === 'accept'
          ? 'Bid accepted and contract created!'
          : decision === 'shortlist'
          ? 'Bid shortlisted.'
          : 'Bid rejected.'
      );
      await loadAll();
    } catch (err: any) {
      setError(err?.message || 'Action failed');
    }
  };

  const handleMilestoneAction = async (milestoneId: number, action: 'approve' | 'reject' | 'mark_paid') => {
    try {
      await proWorkApi.milestoneAction({ action, milestone_id: milestoneId });
      setNotice(
        action === 'approve'
          ? 'Milestone approved.'
          : action === 'reject'
          ? 'Milestone rejected for revision.'
          : 'Milestone marked as paid.'
      );
      await loadAll();
    } catch (err: any) {
      setError(err?.message || 'Failed to update milestone');
    }
  };

  const handleCreateMilestone = async (contractId: number) => {
    if (!msTitle.trim()) return;
    try {
      await proWorkApi.milestoneAction({
        action: 'create',
        contract_id: contractId,
        title: msTitle.trim(),
        amount: Number(msAmount) || 0,
        due_date: msDue,
      });
      setMsTitle('');
      setMsAmount('');
      setMsFormContractId(null);
      setNotice('Milestone added to contract.');
      await loadAll();
    } catch (err: any) {
      setError(err?.message || 'Failed to create milestone');
    }
  };

  const handleQuotationDecision = async (quotationId: number, decision: 'accept' | 'decline') => {
    await proWorkApi.decideQuotation(quotationId, decision);
    setNotice(decision === 'accept' ? 'Quotation accepted.' : 'Quotation declined.');
    await loadAll();
  };

  return (
    <div className="space-y-6 max-w-[1200px]">
      <PageHeader
        title="Jobs, Bids & Contracts"
        description="Post design or construction briefs, compare bids, approve milestones, and view site logs."
        actions={
          <Button
            variant="primary"
            size="sm"
            leftIcon={<Plus className="h-3.5 w-3.5" />}
            onClick={() => setShowPostForm((v) => !v)}
          >
            {showPostForm ? 'Close Form' : 'Post a Job'}
          </Button>
        }
      />

      {notice && (
        <div className="rounded-[8px] border border-[var(--accent)]/40 bg-[var(--accent)]/10 px-4 py-2.5 text-xs text-[var(--accent)] flex items-center gap-2">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{notice}</span>
        </div>
      )}
      <ErrorBanner message={error} onRetry={loadAll} />

      {showPostForm && (
        <Card padding="md" className="bg-[var(--surface-1)] border-[var(--border)]">
          <form onSubmit={handlePostJob} className="space-y-3 text-xs">
            <h2 className="text-sm font-bold text-[var(--ink)]">Post a New Job</h2>
            <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
              <label className="space-y-1">
                <span className="text-[11px] text-[var(--muted)]">Job Type</span>
                <select
                  value={kind}
                  onChange={(e) => setKind(e.target.value as any)}
                  className="w-full min-h-[38px] px-2.5 rounded-[6px] border border-[var(--border)] bg-[var(--surface-2)] text-[var(--ink)]"
                >
                  <option value="full_design">Full Architectural Design</option>
                  <option value="design_review">Plan Review & Bylaws</option>
                  <option value="construction">Construction / Turnkey Build</option>
                  <option value="renovation">Renovation</option>
                  <option value="consultation">Consultation</option>
                </select>
              </label>
              <label className="space-y-1 sm:col-span-2">
                <span className="text-[11px] text-[var(--muted)]">Job Title</span>
                <input
                  type="text"
                  required
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="e.g. 10 Marla Modern Villa Design & CDA Submission"
                  className="w-full min-h-[38px] px-3 rounded-[6px] border border-[var(--border)] bg-[var(--surface-2)] text-[var(--ink)]"
                />
              </label>
              <label className="space-y-1">
                <span className="text-[11px] text-[var(--muted)]">City</span>
                <input
                  type="text"
                  required
                  placeholder="e.g. Lahore"
                  value={city}
                  onChange={(e) => setCity(e.target.value)}
                  className="w-full min-h-[38px] px-3 rounded-[6px] border border-[var(--border)] bg-[var(--surface-2)] text-[var(--ink)]"
                />
              </label>
              <label className="space-y-1">
                <span className="text-[11px] text-[var(--muted)]">Plot Size</span>
                <input
                  type="text"
                  required
                  placeholder="e.g. 10 marla (35x65)"
                  value={plotSize}
                  onChange={(e) => setPlotSize(e.target.value)}
                  className="w-full min-h-[38px] px-3 rounded-[6px] border border-[var(--border)] bg-[var(--surface-2)] text-[var(--ink)]"
                />
              </label>
              <label className="space-y-1">
                <span className="text-[11px] text-[var(--muted)]">Target Deadline</span>
                <input
                  type="date"
                  min={isoDay()}
                  value={deadline}
                  onChange={(e) => setDeadline(e.target.value)}
                  className="w-full min-h-[38px] px-3 rounded-[6px] border border-[var(--border)] bg-[var(--surface-2)] text-[var(--ink)]"
                />
              </label>
              <label className="space-y-1">
                <span className="text-[11px] text-[var(--muted)]">Min Budget (PKR)</span>
                <input
                  type="number"
                  min={0}
                  value={budgetMin}
                  onChange={(e) => setBudgetMin(e.target.value)}
                  className="w-full min-h-[38px] px-3 rounded-[6px] border border-[var(--border)] bg-[var(--surface-2)] text-[var(--ink)]"
                />
              </label>
              <label className="space-y-1">
                <span className="text-[11px] text-[var(--muted)]">Max Budget (PKR)</span>
                <input
                  type="number"
                  min={0}
                  value={budgetMax}
                  onChange={(e) => setBudgetMax(e.target.value)}
                  className="w-full min-h-[38px] px-3 rounded-[6px] border border-[var(--border)] bg-[var(--surface-2)] text-[var(--ink)]"
                />
              </label>
            </div>
            <label className="block space-y-1">
              <span className="text-[11px] text-[var(--muted)]">Brief & Requirements</span>
              <textarea
                rows={2}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Floors, bedrooms, style preference, authority..."
                className="w-full p-2.5 rounded-[6px] border border-[var(--border)] bg-[var(--surface-2)] text-[var(--ink)]"
              />
            </label>
            <div className="flex justify-end">
              <Button type="submit" variant="primary" size="sm" disabled={posting}>
                {posting ? 'Posting...' : 'Publish Job'}
              </Button>
            </div>
          </form>
        </Card>
      )}

      {loading ? (
        <Skeleton className="h-48 w-full rounded-[12px]" />
      ) : (
        <>
          <div className="grid lg:grid-cols-12 gap-4">
            <Card padding="none" className="lg:col-span-5 bg-[var(--surface-1)] border-[var(--border)] divide-y divide-[var(--border)]">
              <div className="px-4 py-3 border-b border-[var(--border)] flex items-center justify-between">
                <h2 className="text-sm font-bold text-[var(--ink)]">My Posted Jobs ({jobs.length})</h2>
              </div>
              {jobs.length === 0 ? (
                <div className="p-6">
                  <EmptyState
                    icon={<Briefcase className="h-5 w-5" />}
                    title="No jobs posted yet"
                    description="Click Post a Job to invite architects and contractors."
                  />
                </div>
              ) : (
                jobs.map((j) => (
                  <button
                    key={j.id}
                    type="button"
                    onClick={() => selectJob(j.id)}
                    className={`w-full text-left p-4 text-xs transition-colors ${
                      selectedJobId === j.id ? 'bg-[var(--surface-2)]' : 'hover:bg-[var(--surface-2)]/50'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-[var(--ink)]">{j.title}</span>
                      <Badge tone={j.status === 'open' ? 'accent' : 'neutral'}>{j.status}</Badge>
                    </div>
                    <p className="text-[var(--muted)] mt-1">
                      {j.city} · {j.plot_size} · {budgetText(j)}
                    </p>
                  </button>
                ))
              )}
            </Card>

            <Card padding="none" className="lg:col-span-7 bg-[var(--surface-1)] border-[var(--border)] overflow-x-auto">
              <div className="px-4 py-3 border-b border-[var(--border)]">
                <h2 className="text-sm font-bold text-[var(--ink)]">Received Bids & Compare ({jobBids.length})</h2>
              </div>
              {jobBids.length === 0 ? (
                <div className="p-6">
                  <EmptyState
                    icon={<ClipboardCheck className="h-5 w-5" />}
                    title="No bids received yet"
                    description="Select a posted job or wait for professionals to respond."
                  />
                </div>
              ) : (
                <table className="w-full text-left text-xs min-w-[520px]">
                  <thead className="bg-[var(--surface-2)] border-b border-[var(--border)] text-[var(--muted)]">
                    <tr>
                      <th className="px-4 py-2.5 font-semibold">Professional</th>
                      <th className="px-4 py-2.5 font-semibold text-right">Fee (PKR)</th>
                      <th className="px-4 py-2.5 font-semibold">Days</th>
                      <th className="px-4 py-2.5 font-semibold">Status</th>
                      <th className="px-4 py-2.5 font-semibold text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border)]">
                    {jobBids.map((b) => (
                      <tr key={b.id}>
                        <td className="px-4 py-3">
                          <p className="font-semibold text-[var(--ink)]">{b.pro_name || `Pro #${b.pro_id}`}</p>
                          <p className="text-[11px] text-[var(--muted)]">{b.message}</p>
                        </td>
                        <td className="px-4 py-3 font-mono text-right text-[var(--ink)]">{formatPkr(b.amount ?? b.amount_pkr)}</td>
                        <td className="px-4 py-3 text-[var(--muted)]">{b.days}d</td>
                        <td className="px-4 py-3">
                          <Badge tone={b.status === 'accepted' || b.status === 'shortlisted' ? 'success' : 'neutral'}>
                            {b.status}
                          </Badge>
                        </td>
                        <td className="px-4 py-3 text-right">
                          {(b.status === 'sent' || b.status === 'shortlisted') && (
                            <div className="inline-flex items-center gap-1.5">
                              {b.status === 'sent' && (
                                <Button variant="secondary" size="sm" onClick={() => handleBidDecision(b.id, 'shortlist')}>
                                  Shortlist
                                </Button>
                              )}
                              <Button variant="primary" size="sm" onClick={() => handleBidDecision(b.id, 'accept')}>
                                Accept
                              </Button>
                            </div>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </Card>
          </div>

          <div className="space-y-4">
            <h2 className="text-base font-bold text-[var(--ink)]">Active Contracts, Milestones & Site Logs ({contracts.length})</h2>
            {contracts.length === 0 ? (
              <Card padding="lg" className="bg-[var(--surface-1)] border-[var(--border)]">
                <EmptyState
                  icon={<HardHat className="h-5 w-5" />}
                  title="No contracts yet"
                  description="Accept a bid above to start a milestone-tracked contract."
                />
              </Card>
            ) : (
              contracts.map((c) => {
                const logs = logsByContract[c.id] || [];
                return (
                  <Card key={c.id} padding="md" className="bg-[var(--surface-1)] border-[var(--border)] space-y-4">
                    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                      <div>
                        <div className="flex items-center gap-2 flex-wrap">
                          <h3 className="text-sm font-bold text-[var(--ink)]">{c.title}</h3>
                          <Badge tone="accent">{c.status}</Badge>
                        </div>
                        <p className="text-xs text-[var(--muted)] mt-0.5">
                          Professional: {c.pro_name || `Pro #${c.pro_id}`} · Contract Value: <span className="font-mono text-[var(--ink)]">{formatPkr(c.total ?? c.total_pkr)}</span>
                        </p>
                      </div>
                      <Button
                        variant="secondary"
                        size="sm"
                        leftIcon={<Plus className="h-3.5 w-3.5" />}
                        onClick={() => setMsFormContractId(msFormContractId === c.id ? null : c.id)}
                      >
                        Add Milestone
                      </Button>
                    </div>

                    {msFormContractId === c.id && (
                      <div className="grid sm:grid-cols-4 gap-2 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] p-3 text-xs">
                        <input
                          type="text"
                          value={msTitle}
                          onChange={(e) => setMsTitle(e.target.value)}
                          placeholder="Milestone title"
                          aria-label="Milestone title"
                          className="min-h-[36px] px-2.5 rounded-[6px] border border-[var(--border)] bg-[var(--surface-1)] text-[var(--ink)]"
                        />
                        <input
                          type="number"
                          value={msAmount}
                          onChange={(e) => setMsAmount(e.target.value)}
                          placeholder="Amount (PKR)"
                          className="min-h-[36px] px-2.5 rounded-[6px] border border-[var(--border)] bg-[var(--surface-1)] text-[var(--ink)]"
                        />
                        <input
                          type="date"
                          min={isoDay()}
                          aria-label="Due date"
                          value={msDue}
                          onChange={(e) => setMsDue(e.target.value)}
                          className="min-h-[36px] px-2.5 rounded-[6px] border border-[var(--border)] bg-[var(--surface-1)] text-[var(--ink)]"
                        />
                        <Button variant="primary" size="sm" disabled={!msTitle.trim() || !(Number(msAmount) > 0)} onClick={() => handleCreateMilestone(c.id)}>
                          Save Milestone
                        </Button>
                      </div>
                    )}

                    <div className="space-y-2 border-t border-[var(--border)] pt-3">
                      <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--muted)]">Milestones</p>
                      {(c.milestones || []).length === 0 ? (
                        <p className="text-xs text-[var(--muted)]">No milestones added yet.</p>
                      ) : (
                        <div className="divide-y divide-[var(--border)] rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)]/40">
                          {(c.milestones || []).map((m: any) => (
                            <div key={m.id} className="p-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs">
                              <div>
                                <div className="flex items-center gap-2">
                                  <span className="font-semibold text-[var(--ink)]">{m.title}</span>
                                  <Badge
                                    tone={
                                      m.status === 'paid' || m.status === 'approved'
                                        ? 'success'
                                        : m.status === 'submitted'
                                        ? 'warning'
                                        : 'neutral'
                                    }
                                  >
                                    {m.status}
                                  </Badge>
                                </div>
                                <p className="text-[var(--muted)] mt-0.5">
                                  {formatPkr(m.amount ?? m.amount_pkr)} {m.due_date ? `· Due ${m.due_date}` : ''}
                                  {m.evidence ? ` · Deliverable: ${m.evidence}` : ''}
                                </p>
                              </div>
                              <div className="flex items-center gap-2">
                                {m.status === 'submitted' && (
                                  <>
                                    <Button variant="primary" size="sm" onClick={() => handleMilestoneAction(m.id, 'approve')}>
                                      Approve
                                    </Button>
                                    <Button variant="secondary" size="sm" onClick={() => handleMilestoneAction(m.id, 'reject')}>
                                      Reject
                                    </Button>
                                  </>
                                )}
                                {m.status === 'approved' && (
                                  <Button variant="secondary" size="sm" onClick={() => handleMilestoneAction(m.id, 'mark_paid')}>
                                    Mark Paid
                                  </Button>
                                )}
                              </div>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>

                    {logs.length > 0 && (
                      <div className="space-y-2 border-t border-[var(--border)] pt-3">
                        <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--muted)]">
                          Site Logs Feed ({logs.length})
                        </p>
                        <div className="space-y-2">
                          {logs.map((l: any) => (
                            <div key={l.id} className="rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)]/40 p-3 text-xs space-y-2">
                              <div className="flex items-center justify-between gap-2">
                                <span className="font-semibold text-[var(--ink)]">{l.stage} · {l.percent}%</span>
                                <span className="font-mono text-[var(--muted)]">{l.date}</span>
                              </div>
                              <p className="text-[var(--ink)]/90">{l.note}</p>
                              {(l.photos || []).length > 0 && (
                                <div className="flex flex-wrap gap-2">
                                  {(l.photos || []).map((url: string, idx: number) => (
                                    <img
                                      key={idx}
                                      src={url}
                                      alt={`Site progress ${l.stage}`}
                                      className="h-24 w-32 object-cover rounded-[6px] border border-[var(--border)]"
                                    />
                                  ))}
                                </div>
                              )}
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </Card>
                );
              })
            )}
          </div>

          {quotations.length > 0 && (
            <Card padding="none" className="bg-[var(--surface-1)] border-[var(--border)] overflow-x-auto">
              <div className="px-4 py-3 border-b border-[var(--border)]">
                <h2 className="text-sm font-bold text-[var(--ink)]">Received Quotations</h2>
              </div>
              <table className="w-full text-left text-xs min-w-[520px]">
                <thead className="bg-[var(--surface-2)] border-b border-[var(--border)] text-[var(--muted)]">
                  <tr>
                    <th className="px-4 py-2.5 font-semibold">Quotation</th>
                    <th className="px-4 py-2.5 font-semibold">From</th>
                    <th className="px-4 py-2.5 font-semibold text-right">Total (PKR)</th>
                    <th className="px-4 py-2.5 font-semibold">Status</th>
                    <th className="px-4 py-2.5 font-semibold text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border)]">
                  {quotations.map((q) => (
                    <tr key={q.id}>
                      <td className="px-4 py-3 font-semibold text-[var(--ink)]">{q.title}</td>
                      <td className="px-4 py-3 text-[var(--muted)]">{q.pro_name || `Pro #${q.pro_id}`}</td>
                      <td className="px-4 py-3 font-mono text-right text-[var(--ink)]">{formatPkr(q.total ?? q.total_pkr)}</td>
                      <td className="px-4 py-3"><Badge tone={q.status === 'accepted' ? 'success' : 'neutral'}>{q.status}</Badge></td>
                      <td className="px-4 py-3 text-right">
                        {q.status === 'sent' && (
                          <div className="inline-flex gap-1.5">
                            <Button variant="primary" size="sm" onClick={() => handleQuotationDecision(q.id, 'accept')}>Accept</Button>
                            <Button variant="ghost" size="sm" onClick={() => handleQuotationDecision(q.id, 'decline')}>Decline</Button>
                          </div>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>
          )}
        </>
      )}
    </div>
  );
};
