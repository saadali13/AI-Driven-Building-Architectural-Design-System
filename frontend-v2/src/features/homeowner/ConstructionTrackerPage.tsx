import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, HardHat, XCircle } from 'lucide-react';
import { Badge, Button, Card, EmptyState, ErrorBanner, PageHeader, Skeleton, Toast } from '../../design-system';
import { release2Api } from '../../services/release2Api';
import { proWorkApi } from '../../services/proWorkApi';
import { formatLabel } from '../../utils/labels';

const formatRs = (n?: number | null) => `Rs ${Math.round(Number(n || 0)).toLocaleString('en-PK')}`;

export const ConstructionTrackerPage: React.FC = () => {
  const [contracts, setContracts] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [rejectingId, setRejectingId] = useState<number | null>(null);
  const [rejectReason, setRejectReason] = useState('');
  const [toast, setToast] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await release2Api.getTracker();
      setContracts(Array.isArray(res.contracts) ? res.contracts : []);
    } catch (e: any) {
      setError(e?.message || 'Could not load construction tracker.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleApprove = async (milestoneId: number) => {
    setBusyId(milestoneId);
    try {
      await proWorkApi.milestoneAction({ action: 'approve', milestone_id: milestoneId });
      setToast({ type: 'success', msg: 'Milestone approved.' });
      await load();
    } catch (e: any) {
      setToast({ type: 'error', msg: e?.message || 'Could not approve milestone.' });
    } finally {
      setBusyId(null);
    }
  };

  const handleReject = async (milestoneId: number) => {
    if (!rejectReason.trim()) return;
    setBusyId(milestoneId);
    try {
      await proWorkApi.milestoneAction({ action: 'reject', milestone_id: milestoneId, reason: rejectReason.trim() });
      setRejectingId(null);
      setRejectReason('');
      setToast({ type: 'success', msg: 'Milestone sent back with feedback.' });
      await load();
    } catch (e: any) {
      setToast({ type: 'error', msg: e?.message || 'Could not reject milestone.' });
    } finally {
      setBusyId(null);
    }
  };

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
        title="Construction Tracker"
        description="Site progress, submitted contractor milestones, and field photo logs across your active builds."
        actions={
          <Link to="/app/homeowner/jobs">
            <Button variant="secondary" size="sm">Open Jobs & Bids</Button>
          </Link>
        }
      />

      {error && <ErrorBanner message={error} onRetry={() => void load()} />}

      {loading ? (
        <Skeleton className="h-64 w-full rounded-xl" />
      ) : contracts.length === 0 ? (
        <Card padding="lg" className="bg-[var(--surface-1)] border-[var(--border)]">
          <EmptyState
            icon={<HardHat className="h-5 w-5" />}
            title="No contractor hired yet"
            description="Post a construction job and accept a verified contractor bid to track milestones and site logs here."
            action={
              <Link to="/app/homeowner/jobs">
                <Button variant="primary" size="sm">Open Jobs</Button>
              </Link>
            }
          />
        </Card>
      ) : (
        <div className="space-y-5">
          {contracts.map((row) => {
            const c = row.contract || {};
            const prog = row.progress || {};
            const pct = Math.min(100, Math.max(0, Math.round(Number(prog.percent_milestones || 0))));
            const milestones: any[] = Array.isArray(row.milestones) ? row.milestones : [];
            const logs: any[] = Array.isArray(row.site_logs) ? row.site_logs : [];
            return (
              <Card key={c.id} padding="lg" className="bg-[var(--surface-1)] border-[var(--border)] space-y-5">
                <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[var(--border)] pb-4">
                  <div>
                    <h2 className="text-base font-bold text-[var(--ink)]">{c.title || `Contract #${c.id}`}</h2>
                    <p className="text-xs text-[var(--muted)] mt-0.5">
                      Professional: <span className="font-semibold text-[var(--ink)]">{row.pro_name || 'Contractor'}</span>
                      {prog.latest_stage ? ` · Latest: ${formatLabel(prog.latest_stage)} (${prog.latest_percent ?? 0}%)` : ''}
                      {prog.last_log_date ? ` · Last log: ${prog.last_log_date}` : ''}
                    </p>
                  </div>
                  <div className="text-right text-xs">
                    <p className="text-[var(--muted)]">Approved</p>
                    <p className="font-mono font-bold text-[var(--ink)]">{formatRs(prog.approved_amount_pkr)}</p>
                  </div>
                </div>

                <div className="space-y-1.5">
                  <div className="flex items-center justify-between text-xs">
                    <span className="text-[var(--muted)]">
                      Milestones ({prog.milestones_approved ?? 0} of {prog.milestones_total ?? milestones.length} approved)
                    </span>
                    <span className="font-mono font-bold text-[#C6F35E]">{pct}%</span>
                  </div>
                  <div className="h-2 w-full rounded-full bg-[var(--surface-2)] overflow-hidden">
                    <div className="h-full bg-[#C6F35E] transition-all" style={{ width: `${pct}%` }} />
                  </div>
                </div>

                <div className="space-y-2">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-[var(--muted)]">Milestones</h3>
                  {milestones.length === 0 ? (
                    <p className="text-xs text-[var(--muted)]">No milestones added yet.</p>
                  ) : (
                    <div className="divide-y divide-[var(--border)] rounded-xl border border-[var(--border)]">
                      {milestones.map((m) => (
                        <div key={m.id} className="p-3 space-y-2 text-xs">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <div className="min-w-0">
                              <span className="font-semibold text-[var(--ink)]">{m.title}</span>
                              <span className="ml-2 font-mono text-[var(--muted)]">{formatRs(m.amount)}</span>
                              {m.due_date && <span className="ml-2 text-[var(--muted)]">Due {m.due_date}</span>}
                            </div>
                            <div className="flex items-center gap-2">
                              <Badge
                                tone={
                                  m.status === 'approved' || m.status === 'paid'
                                    ? 'success'
                                    : m.status === 'submitted'
                                    ? 'accent'
                                    : m.status === 'rejected'
                                    ? 'danger'
                                    : 'neutral'
                                }
                              >
                                {m.status}
                              </Badge>
                              {row.my_side === 'client' && m.status === 'submitted' && (
                                <>
                                  <Button
                                    variant="primary"
                                    size="sm"
                                    loading={busyId === m.id}
                                    leftIcon={<CheckCircle2 className="h-3.5 w-3.5" />}
                                    onClick={() => void handleApprove(m.id)}
                                  >
                                    Approve
                                  </Button>
                                  <Button
                                    variant="danger"
                                    size="sm"
                                    disabled={busyId === m.id}
                                    leftIcon={<XCircle className="h-3.5 w-3.5" />}
                                    onClick={() => {
                                      setRejectingId(m.id);
                                      setRejectReason('');
                                    }}
                                  >
                                    Reject
                                  </Button>
                                </>
                              )}
                            </div>
                          </div>
                          {rejectingId === m.id && (
                            <div className="flex flex-wrap items-center gap-2 pt-1">
                              <input
                                value={rejectReason}
                                onChange={(e) => setRejectReason(e.target.value)}
                                placeholder="Reason for rejection..."
                                className="h-8 flex-1 min-w-[200px] px-2.5 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] text-xs text-[var(--ink)]"
                              />
                              <Button
                                variant="danger"
                                size="sm"
                                disabled={!rejectReason.trim() || busyId === m.id}
                                onClick={() => void handleReject(m.id)}
                              >
                                Confirm reject
                              </Button>
                              <Button variant="ghost" size="sm" onClick={() => setRejectingId(null)}>
                                Cancel
                              </Button>
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                <div className="space-y-2">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-[var(--muted)]">Site Logs</h3>
                  {logs.length === 0 ? (
                    <p className="text-xs text-[var(--muted)]">No site logs recorded yet.</p>
                  ) : (
                    <div className="space-y-2">
                      {logs.map((lg) => (
                        <div key={lg.id} className="rounded-xl border border-[var(--border)] bg-[var(--surface-2)]/40 p-3 text-xs space-y-2">
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-semibold text-[var(--ink)]">
                              {formatLabel(lg.stage, 'Site update')} ({lg.percent ?? 0}%)
                            </span>
                            <span className="font-mono text-[var(--muted)]">{lg.date}</span>
                          </div>
                          {lg.note && <p className="text-[var(--muted)]">{lg.note}</p>}
                          {Array.isArray(lg.photos) && lg.photos.length > 0 && (
                            <div className="flex flex-wrap gap-2">
                              {lg.photos.map((url: string, idx: number) => (
                                <a key={idx} href={url} target="_blank" rel="noopener noreferrer">
                                  <img
                                    src={url}
                                    alt={`Site log ${idx + 1}`}
                                    className="h-16 w-20 object-cover rounded border border-[var(--border)]"
                                  />
                                </a>
                              ))}
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
};
