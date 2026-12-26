import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { FileSpreadsheet, Plus, Printer, X } from 'lucide-react';
import { Badge, Button, Card, EmptyState, PageHeader, Skeleton } from '../../design-system';
import { proWorkApi } from '../../services/proWorkApi';
import { release2Api } from '../../services/release2Api';
import { formatLabel } from '../../utils/labels';

function formatPkr(amount: number): string {
  return `Rs ${Math.round(Number(amount) || 0).toLocaleString('en-PK')}`;
}

function todayIso(): string {
  return new Date().toISOString().slice(0, 10);
}

export const ContractorReportsPage: React.FC = () => {
  const [contracts, setContracts] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [addingFor, setAddingFor] = useState<number | null>(null);
  const [saving, setSaving] = useState(false);
  const [toast, setToast] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);
  const [form, setForm] = useState({
    date: todayIso(),
    stage: '',
    percent: '25',
    note: '',
  });

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await release2Api.getTracker();
      const all = Array.isArray(res?.contracts) ? res.contracts : [];
      setContracts(all.filter((c: any) => c.my_side === 'professional'));
    } catch (e: any) {
      setError(e?.message || 'Could not load site reports.');
      setContracts([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const openAddForm = (contractId: number) => {
    setAddingFor(contractId);
    setForm({ date: todayIso(), stage: '', percent: '25', note: '' });
  };

  const handleAddLog = async (e: React.FormEvent, contractId: number) => {
    e.preventDefault();
    if (!form.stage.trim() || !form.note.trim()) return;
    setSaving(true);
    setToast(null);
    try {
      await proWorkApi.createSiteLog({
        contract_id: contractId,
        date: form.date || todayIso(),
        stage: form.stage.trim(),
        percent: Math.max(0, Math.min(100, Math.round(Number(form.percent) || 0))),
        note: form.note.trim(),
      });
      setAddingFor(null);
      setToast({ type: 'success', msg: 'Site log added.' });
      await load();
    } catch (err: any) {
      setToast({ type: 'error', msg: err?.message || 'Could not add site log.' });
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6 max-w-[1200px]">
      <PageHeader
        title="Site Reports"
        description="Daily site logs, weekly activity, and milestone progress across your active contracts."
        actions={
          <div className="flex items-center gap-2 print:hidden">
            <Button
              variant="secondary"
              size="sm"
              leftIcon={<Printer className="h-3.5 w-3.5" />}
              onClick={() => window.print()}
            >
              Print report
            </Button>
          </div>
        }
      />

      {toast && (
        <div
          role="status"
          className={`print:hidden rounded-[10px] border px-4 py-2.5 text-xs flex items-center justify-between ${
            toast.type === 'success'
              ? 'border-[#C2E76B]/40 bg-[#C2E76B]/10 text-[var(--ink)]'
              : 'border-red-500/40 bg-red-500/10 text-red-300'
          }`}
        >
          <span>{toast.msg}</span>
          <button type="button" onClick={() => setToast(null)} className="text-[var(--muted)] hover:text-[var(--ink)]">
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {error && (
        <div className="print:hidden rounded-[10px] border border-red-500/40 bg-red-500/10 px-4 py-3 text-xs text-red-300 flex items-center justify-between">
          <span>{error}</span>
          <Button variant="secondary" size="sm" onClick={() => void load()}>
            Retry
          </Button>
        </div>
      )}

      {loading ? (
        <Skeleton className="h-52 w-full rounded-[12px]" />
      ) : contracts.length === 0 ? (
        <Card padding="lg" className="bg-[var(--surface-1)] border-[var(--border)]">
          <EmptyState
            icon={<FileSpreadsheet className="h-5 w-5" />}
            title="No active contracts yet"
            description="Win a bid on Find Work to log daily site progress and print client reports."
            action={
              <Link to="/app/contractor/find-work">
                <Button variant="primary" size="sm">Find Work</Button>
              </Link>
            }
          />
        </Card>
      ) : (
        <div className="space-y-5">
          {contracts.map((item) => {
            const c = item.contract || {};
            const cid = Number(c.id);
            const prog = item.progress || {};
            const week = item.this_week || {};
            const logs: any[] = Array.isArray(item.site_logs) ? item.site_logs : [];
            const isAdding = addingFor === cid;
            return (
              <Card key={cid} padding="lg" className="bg-[var(--surface-1)] border-[var(--border)] space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[var(--border)] pb-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <h2 className="text-base font-bold text-[var(--ink)]">{c.title || `Contract #${cid}`}</h2>
                      <Badge tone={c.status === 'active' ? 'success' : 'neutral'}>{c.status || 'active'}</Badge>
                    </div>
                    <p className="text-xs text-[var(--muted)] mt-0.5">
                      Client: <span className="text-[var(--ink)] font-medium">{item.client_name || 'Homeowner'}</span>
                      {prog.latest_stage ? ` · Latest: ${formatLabel(prog.latest_stage)} (${prog.latest_percent ?? 0}%)` : ''}
                    </p>
                  </div>
                  <div className="print:hidden">
                    <Button
                      variant="primary"
                      size="sm"
                      leftIcon={<Plus className="h-3.5 w-3.5" />}
                      onClick={() => (isAdding ? setAddingFor(null) : openAddForm(cid))}
                    >
                      {isAdding ? 'Cancel' : 'Add site log'}
                    </Button>
                  </div>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                  <div className="rounded-[10px] border border-[var(--border)] bg-[var(--surface-2)] p-3">
                    <p className="text-[11px] text-[var(--muted)]">This week&apos;s days logged</p>
                    <p className="text-lg font-bold text-[var(--ink)] font-mono tabular-nums mt-0.5">
                      {week.days_logged ?? 0}
                    </p>
                  </div>
                  <div className="rounded-[10px] border border-[var(--border)] bg-[var(--surface-2)] p-3">
                    <p className="text-[11px] text-[var(--muted)]">Milestones submitted</p>
                    <p className="text-lg font-bold text-[var(--ink)] font-mono tabular-nums mt-0.5">
                      {prog.milestones_submitted ?? 0}
                    </p>
                  </div>
                  <div className="rounded-[10px] border border-[var(--border)] bg-[var(--surface-2)] p-3">
                    <p className="text-[11px] text-[var(--muted)]">Milestones approved</p>
                    <p className="text-lg font-bold text-[var(--ink)] font-mono tabular-nums mt-0.5">
                      {prog.milestones_approved ?? 0} / {prog.milestones_total ?? 0}
                    </p>
                  </div>
                  <div className="rounded-[10px] border border-[var(--border)] bg-[var(--surface-2)] p-3">
                    <p className="text-[11px] text-[var(--muted)]">Approved amount</p>
                    <p className="text-lg font-bold text-[#C2E76B] font-mono tabular-nums mt-0.5">
                      {formatPkr(prog.approved_amount_pkr ?? 0)}
                    </p>
                  </div>
                </div>

                {isAdding && (
                  <form
                    onSubmit={(e) => void handleAddLog(e, cid)}
                    className="print:hidden rounded-[10px] border border-[var(--border)] bg-[var(--surface-2)] p-4 space-y-3"
                  >
                    <p className="text-xs font-bold text-[var(--ink)]">New site log entry</p>
                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                      <div>
                        <label className="block text-[11px] text-[var(--muted)] mb-1">Date</label>
                        <input
                          type="date"
                          value={form.date}
                          onChange={(e) => setForm((p) => ({ ...p, date: e.target.value }))}
                          required
                          className="h-9 w-full px-2.5 rounded-[8px] border border-[var(--border)] bg-[var(--surface-1)] text-xs text-[var(--ink)]"
                        />
                      </div>
                      <div>
                        <label className="block text-[11px] text-[var(--muted)] mb-1">Stage</label>
                        <input
                          type="text"
                          placeholder="e.g. Ground Floor Slab"
                          value={form.stage}
                          onChange={(e) => setForm((p) => ({ ...p, stage: e.target.value }))}
                          required
                          className="h-9 w-full px-2.5 rounded-[8px] border border-[var(--border)] bg-[var(--surface-1)] text-xs text-[var(--ink)]"
                        />
                      </div>
                      <div>
                        <label className="block text-[11px] text-[var(--muted)] mb-1">Completion (%)</label>
                        <input
                          type="number"
                          min={0}
                          max={100}
                          value={form.percent}
                          onChange={(e) => setForm((p) => ({ ...p, percent: e.target.value }))}
                          required
                          className="h-9 w-full px-2.5 rounded-[8px] border border-[var(--border)] bg-[var(--surface-1)] text-xs text-[var(--ink)]"
                        />
                      </div>
                    </div>
                    <div>
                      <label className="block text-[11px] text-[var(--muted)] mb-1">Site note</label>
                      <textarea
                        rows={2}
                        placeholder="Work completed, materials delivered, inspections..."
                        value={form.note}
                        onChange={(e) => setForm((p) => ({ ...p, note: e.target.value }))}
                        required
                        className="w-full p-2.5 rounded-[8px] border border-[var(--border)] bg-[var(--surface-1)] text-xs text-[var(--ink)]"
                      />
                    </div>
                    <div className="flex justify-end gap-2">
                      <Button type="button" variant="ghost" size="sm" onClick={() => setAddingFor(null)}>
                        Cancel
                      </Button>
                      <Button type="submit" variant="primary" size="sm" loading={saving}>
                        Save site log
                      </Button>
                    </div>
                  </form>
                )}

                <div className="space-y-2">
                  <p className="text-[11px] uppercase tracking-wider text-[var(--muted)] font-semibold">
                    Site Logs ({logs.length})
                  </p>
                  {logs.length === 0 ? (
                    <p className="text-xs text-[var(--muted)]">No site logs recorded for this contract yet.</p>
                  ) : (
                    <div className="space-y-2">
                      {logs.map((l) => (
                        <div
                          key={l.id}
                          className="rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] p-3 text-xs space-y-1.5"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-semibold text-[var(--ink)]">
                              {formatLabel(l.stage)} ({l.percent}%)
                            </span>
                            <span className="font-mono text-[var(--muted)]">{l.date}</span>
                          </div>
                          <p className="text-[var(--muted)]">{l.note}</p>
                          {Array.isArray(l.photos) && l.photos.length > 0 && (
                            <div className="flex flex-wrap gap-2 pt-1">
                              {l.photos.map((url: string, idx: number) => (
                                <a key={idx} href={url} target="_blank" rel="noopener noreferrer">
                                  <img
                                    src={url}
                                    alt={`Site log ${idx + 1}`}
                                    className="h-14 w-20 object-cover rounded border border-[var(--border)]"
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
