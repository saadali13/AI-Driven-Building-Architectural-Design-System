import { budgetText, isoDay } from '../community/proUi';
import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Camera,
  CheckCircle2,
  FileSpreadsheet,
  FileText,
  FolderKanban,
  HardHat,
  Plus,
  Search,
  Send,
  Trash2,
} from 'lucide-react';
import { Badge, Button, Card, EmptyState, ErrorBanner, PageHeader, Skeleton } from '../../design-system';
import { ClientPicker } from '../../components/pro/ClientPicker';
import { apiService } from '../../services/apiService';
import { communityApi } from '../../services/communityApi';
import { formatJobKind, proWorkApi } from '../../services/proWorkApi';

const formatPkr = (n?: number | null) => `Rs ${Number(n || 0).toLocaleString('en-PK')}`;

export const ContractorProgressPage: React.FC = () => {
  const [contracts, setContracts] = useState<any[]>([]);
  const [logsByContract, setLogsByContract] = useState<Record<number, any[]>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [openLogContractId, setOpenLogContractId] = useState<number | null>(null);
  const [logStage, setLogStage] = useState('plinth');
  const [logPercent, setLogPercent] = useState('');
  const [logNote, setLogNote] = useState('');
  const [logPhoto, setLogPhoto] = useState('');
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await proWorkApi.myContracts();
      const list = Array.isArray(res.items) ? res.items : [];
      setContracts(list);
      const logEntries = await Promise.all(
        list.map(async (c: any) => {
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
      setError(err?.message || 'Failed to load site contracts');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handleSubmitMilestone = async (milestoneId: number) => {
    try {
      setError(null);
      await proWorkApi.milestoneAction({
        action: 'submit',
        milestone_id: milestoneId,
        evidence: [],
      });
      load();
    } catch (err: any) {
      setError(err?.message || 'Failed to submit milestone');
    }
  };

  const handleCreateLog = async (contractId: number) => {
    if (!logNote.trim()) return;
    if (logPercent.trim() === '' || Number(logPercent) < 0 || Number(logPercent) > 100) {
      setError('Write how much is done, from 0 to 100 percent.');
      return;
    }
    setError(null);
    setSaving(true);
    try {
      await proWorkApi.createSiteLog({
        contract_id: contractId,
        stage: logStage,
        percent: Number(logPercent) || 0,
        note: logNote.trim(),
        photos: logPhoto.trim() ? [logPhoto.trim()] : [],
      });
      setLogNote('');
      setLogPhoto('');
      setOpenLogContractId(null);
      load();
    } catch (err: any) {
      setError(err?.message || 'Failed to save site log');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6 max-w-[1200px]">
      <PageHeader
        title="Sites & Progress"
        description="Active construction contracts, milestone submissions, and daily site logs."
        actions={
          <Link to="/app/contractor/drawings">
            <Button variant="secondary" size="sm">Approved Drawings</Button>
          </Link>
        }
      />

      <ErrorBanner message={error} onRetry={load} />

      {loading ? (
        <Skeleton className="h-48 w-full rounded-[12px]" />
      ) : contracts.length === 0 ? (
        <EmptyState
          icon={<HardHat className="h-5 w-5" />}
          title="No active site contracts"
          description="Accepted construction bids appear here with milestones and daily site logs."
          action={
            <Link to="/app/contractor/find-work">
              <Button variant="primary" size="sm">Find Construction Jobs</Button>
            </Link>
          }
        />
      ) : (
        <div className="space-y-4">
          {contracts.map((c) => {
            const logs = logsByContract[c.id] || [];
            return (
              <Card key={c.id} padding="md" className="bg-[var(--surface-1)] border-[var(--border)] space-y-4">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2 flex-wrap">
                      <h3 className="text-sm font-bold text-[var(--ink)]">{c.title}</h3>
                      <Badge tone={c.status === 'active' ? 'accent' : 'success'}>{c.status}</Badge>
                    </div>
                    <p className="text-xs text-[var(--muted)] mt-0.5">
                      Client: {c.client_name || 'Homeowner'} · Total: <span className="font-mono text-[var(--ink)]">{formatPkr(c.total ?? c.total_pkr)}</span>
                    </p>
                  </div>
                  <Button
                    variant="primary"
                    size="sm"
                    leftIcon={<Camera className="h-3.5 w-3.5" />}
                    onClick={() => setOpenLogContractId(openLogContractId === c.id ? null : c.id)}
                  >
                    {openLogContractId === c.id ? 'Close Log Form' : 'Post Site Log'}
                  </Button>
                </div>

                {openLogContractId === c.id && (
                  <div className="rounded-[10px] border border-[var(--border)] bg-[var(--surface-2)] p-3 space-y-3 text-xs">
                    <div className="grid sm:grid-cols-3 gap-3">
                      <label className="space-y-1">
                        <span className="text-[11px] text-[var(--muted)]">Stage</span>
                        <select
                          value={logStage}
                          onChange={(e) => setLogStage(e.target.value)}
                          className="w-full min-h-[38px] px-2.5 rounded-[6px] border border-[var(--border)] bg-[var(--surface-1)] text-[var(--ink)]"
                        >
                          <option value="excavation">Excavation</option>
                          <option value="foundation">Foundation</option>
                          <option value="plinth">Plinth & DPC</option>
                          <option value="structure_gf">Ground Floor Structure</option>
                          <option value="structure_ff">First Floor Structure</option>
                          <option value="roof">Roof Slab</option>
                          <option value="plaster">Plaster & MEP</option>
                          <option value="finishing">Finishing</option>
                        </select>
                      </label>
                      <label className="space-y-1">
                        <span className="text-[11px] text-[var(--muted)]">Completion (%)</span>
                        <input
                          type="number"
                          min={0}
                          max={100}
                          value={logPercent}
                          onChange={(e) => setLogPercent(e.target.value)}
                          className="w-full min-h-[38px] px-2.5 rounded-[6px] border border-[var(--border)] bg-[var(--surface-1)] text-[var(--ink)]"
                        />
                      </label>
                      <label className="space-y-1">
                        <span className="text-[11px] text-[var(--muted)]">Site Photo URL</span>
                        <input
                          type="text"
                          value={logPhoto}
                          onChange={(e) => setLogPhoto(e.target.value)}
                          placeholder="https://... or /assets/..."
                          className="w-full min-h-[38px] px-2.5 rounded-[6px] border border-[var(--border)] bg-[var(--surface-1)] text-[var(--ink)]"
                        />
                      </label>
                    </div>
                    <label className="block space-y-1">
                      <span className="text-[11px] text-[var(--muted)]">Daily note</span>
                      <textarea
                        rows={2}
                        value={logNote}
                        onChange={(e) => setLogNote(e.target.value)}
                        placeholder="Pouring lintel beam, 12 masons on site..."
                        className="w-full p-2.5 rounded-[6px] border border-[var(--border)] bg-[var(--surface-1)] text-[var(--ink)]"
                      />
                    </label>
                    <div className="flex justify-end">
                      <Button variant="primary" size="sm" disabled={saving} onClick={() => handleCreateLog(c.id)}>
                        {saving ? 'Saving...' : 'Save Site Log'}
                      </Button>
                    </div>
                  </div>
                )}

                {(c.milestones || []).length > 0 && (
                  <div className="space-y-2 border-t border-[var(--border)] pt-3">
                    <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--muted)]">Milestones</p>
                    <div className="divide-y divide-[var(--border)] rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)]/40">
                      {(c.milestones || []).map((m: any) => (
                        <div key={m.id} className="p-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs">
                          <div>
                            <span className="font-semibold text-[var(--ink)]">{m.title}</span>
                            <span className="text-[var(--muted)] ml-2">{formatPkr(m.amount ?? m.amount_pkr)}</span>
                          </div>
                          <div className="flex items-center gap-2">
                            <Badge tone={m.status === 'paid' || m.status === 'approved' ? 'success' : m.status === 'submitted' ? 'warning' : 'neutral'}>
                              {m.status}
                            </Badge>
                            {m.status === 'pending' && (
                              <Button variant="secondary" size="sm" onClick={() => handleSubmitMilestone(m.id)}>
                                Submit
                              </Button>
                            )}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                <div className="space-y-2 border-t border-[var(--border)] pt-3">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--muted)]">
                    Site Logs ({logs.length})
                  </p>
                  {logs.length === 0 ? (
                    <p className="text-xs text-[var(--muted)]">No daily site logs posted yet.</p>
                  ) : (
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
                                  alt={`Site log ${l.stage}`}
                                  className="h-20 w-28 object-cover rounded-[6px] border border-[var(--border)]"
                                />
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

export const ContractorBudgetPage: React.FC = () => {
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
      .catch((err) => setError(err?.message || 'Failed to load budget'))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <div className="space-y-6 max-w-[1200px]">
      <PageHeader
        title="Earnings & Budget"
        description="Milestone payouts received, pending approvals, and contract values."
        actions={
          <Link to="/app/contractor/boq">
            <Button variant="primary" size="sm">Open BOQ</Button>
          </Link>
        }
      />
      <ErrorBanner message={error} onRetry={load} />
      {loading ? (
        <Skeleton className="h-32 w-full rounded-[12px]" />
      ) : (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <Card padding="md" className="bg-[var(--surface-1)] border-[var(--border)]">
              <p className="text-xs text-[var(--muted)]">Paid</p>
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
          {contracts.length > 0 && (
            <Card padding="none" className="bg-[var(--surface-1)] border-[var(--border)] overflow-x-auto">
              <table className="w-full text-left text-xs min-w-[520px]">
                <thead className="bg-[var(--surface-2)] border-b border-[var(--border)] text-[var(--muted)]">
                  <tr>
                    <th className="px-4 py-3 font-semibold">Site Contract</th>
                    <th className="px-4 py-3 font-semibold">Client</th>
                    <th className="px-4 py-3 font-semibold text-right">Value (PKR)</th>
                    <th className="px-4 py-3 font-semibold">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border)]">
                  {contracts.map((c) => (
                    <tr key={c.id}>
                      <td className="px-4 py-3 font-semibold text-[var(--ink)]">{c.title}</td>
                      <td className="px-4 py-3 text-[var(--muted)]">{c.client_name || 'Homeowner'}</td>
                      <td className="px-4 py-3 font-mono text-right text-[var(--ink)]">{formatPkr(c.total ?? c.total_pkr)}</td>
                      <td className="px-4 py-3"><Badge tone="accent">{c.status}</Badge></td>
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

export const ContractorQuotationsPage: React.FC = () => {
  const [quotations, setQuotations] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [title, setTitle] = useState('');
  const [clientId, setClientId] = useState('');
  const [validUntil, setValidUntil] = useState(() => isoDay(30));
  const [items, setItems] = useState<Array<{ description: string; qty: number; unit: string; rate: number }>>([
    { description: 'Grey Structure RCC & Brick Masonry', qty: 2450, unit: 'sqft', rate: 2850 },
  ]);
  const [saving, setSaving] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    setLoading(true);
    proWorkApi
      .listQuotations()
      .then((res) => {
        setQuotations(Array.isArray(res.items) ? res.items : []);
        setError(null);
      })
      .catch((err) => {
        setQuotations([]);
        setError(err?.message || 'Failed to load quotations');
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const totalPkr = items.reduce((sum, r) => sum + (Number(r.qty) || 0) * (Number(r.rate) || 0), 0);

  const handleSave = async (send: boolean) => {
    if (!title.trim() || !clientId.trim()) return;
    setSaving(true);
    setError(null);
    try {
      await proWorkApi.saveQuotation({
        client_id: Number(clientId),
        title: title.trim(),
        valid_until: validUntil,
        send,
        items,
      });
      setTitle('');
      setFeedback(send ? 'Quotation sent to client.' : 'Quotation saved as draft.');
      load();
    } catch (err: any) {
      setError(err?.message || 'Could not save quotation');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6 max-w-[1200px]">
      <PageHeader
        title="Proposals & Quotations"
        description="Build itemized BOQ quotations in PKR and track client responses."
        actions={
          <Link to="/app/contractor/prices">
            <Button variant="secondary" size="sm">Update My Prices</Button>
          </Link>
        }
      />

      {feedback && (
        <div className="rounded-[8px] border border-[var(--accent)]/40 bg-[var(--accent)]/10 px-4 py-2 text-xs text-[var(--accent)]">
          {feedback}
        </div>
      )}
      <ErrorBanner
        message={error}
        onRetry={load}
        action={
          error?.toLowerCase().includes('verified') ? (
            <Link to="/app/contractor/verification" className="underline font-semibold text-[var(--ink)]">
              Get Verified
            </Link>
          ) : undefined
        }
      />

      <Card padding="md" className="bg-[var(--surface-1)] border-[var(--border)] space-y-4 text-xs">
        <h2 className="text-sm font-bold text-[var(--ink)]">Build New Quotation</h2>
        <div className="grid sm:grid-cols-3 gap-3 items-start">
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Quotation title (e.g. 10 Marla Grey Structure)"
            className="min-h-[38px] px-3 rounded-[6px] border border-[var(--border)] bg-[var(--surface-2)] text-[var(--ink)]"
          />
          <ClientPicker value={clientId} onChange={setClientId} />
          <input
            type="date"
            min={isoDay()}
            value={validUntil}
            onChange={(e) => setValidUntil(e.target.value)}
            className="min-h-[38px] px-3 rounded-[6px] border border-[var(--border)] bg-[var(--surface-2)] text-[var(--ink)]"
          />
        </div>

        <div className="space-y-2">
          <div className="hidden sm:grid sm:grid-cols-12 gap-2 text-[11px] font-semibold text-[var(--muted)] px-0.5">
            <span className="col-span-5">Item</span>
            <span className="col-span-2">Quantity</span>
            <span className="col-span-2">Unit</span>
            <span className="col-span-2">Rate (PKR)</span>
            <span className="col-span-1" />
          </div>
          {items.map((row, idx) => (
            <div key={idx} className="grid grid-cols-1 sm:grid-cols-12 gap-2 sm:items-center rounded-[8px] sm:rounded-none border sm:border-0 border-[var(--border)] p-2.5 sm:p-0 bg-[var(--surface-2)]/40 sm:bg-transparent">
              <div className="sm:col-span-5 space-y-1">
                <span className="block sm:hidden text-[11px] font-semibold text-[var(--muted)]">Item</span>
                <input
                  type="text"
                  value={row.description}
                  onChange={(e) => setItems((prev) => prev.map((r, i) => (i === idx ? { ...r, description: e.target.value } : r)))}
                  placeholder="Item description"
                  className="w-full min-h-[36px] px-2.5 rounded-[6px] border border-[var(--border)] bg-[var(--surface-2)] text-[var(--ink)]"
                />
              </div>
              <div className="sm:col-span-2 space-y-1">
                <span className="block sm:hidden text-[11px] font-semibold text-[var(--muted)]">Quantity</span>
                <input
                  type="number"
                  value={row.qty}
                  onChange={(e) => setItems((prev) => prev.map((r, i) => (i === idx ? { ...r, qty: Number(e.target.value) } : r)))}
                  placeholder="Qty"
                  className="w-full min-h-[36px] px-2.5 rounded-[6px] border border-[var(--border)] bg-[var(--surface-2)] text-[var(--ink)]"
                />
              </div>
              <div className="sm:col-span-2 space-y-1">
                <span className="block sm:hidden text-[11px] font-semibold text-[var(--muted)]">Unit</span>
                <input
                  type="text"
                  value={row.unit}
                  onChange={(e) => setItems((prev) => prev.map((r, i) => (i === idx ? { ...r, unit: e.target.value } : r)))}
                  placeholder="Unit"
                  className="w-full min-h-[36px] px-2.5 rounded-[6px] border border-[var(--border)] bg-[var(--surface-2)] text-[var(--ink)]"
                />
              </div>
              <div className="sm:col-span-2 space-y-1">
                <span className="block sm:hidden text-[11px] font-semibold text-[var(--muted)]">Rate (PKR)</span>
                <input
                  type="number"
                  value={row.rate}
                  onChange={(e) => setItems((prev) => prev.map((r, i) => (i === idx ? { ...r, rate: Number(e.target.value) } : r)))}
                  placeholder="Rate PKR"
                  className="w-full min-h-[36px] px-2.5 rounded-[6px] border border-[var(--border)] bg-[var(--surface-2)] text-[var(--ink)]"
                />
              </div>
              <button
                type="button"
                onClick={() => setItems((prev) => prev.filter((_, i) => i !== idx))}
                className="sm:col-span-1 flex justify-end sm:justify-center text-[var(--muted)] hover:text-[var(--danger)] py-1"
                aria-label="Remove item"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          ))}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-[var(--border)]">
          <div className="flex items-center gap-3">
            <Button
              variant="ghost"
              size="sm"
              leftIcon={<Plus className="h-3.5 w-3.5" />}
              onClick={() => setItems((prev) => [...prev, { description: '', qty: 1, unit: 'job', rate: 0 }])}
            >
              Add Line Item
            </Button>
            <span className="font-mono font-semibold text-[var(--ink)]">Total: {formatPkr(totalPkr)}</span>
          </div>
          <div className="flex items-center gap-2">
            <Button variant="secondary" size="sm" disabled={saving} onClick={() => handleSave(false)}>
              Save Draft
            </Button>
            <Button variant="primary" size="sm" disabled={saving} onClick={() => handleSave(true)}>
              Send Quotation
            </Button>
          </div>
        </div>
      </Card>

      {loading ? (
        <Skeleton className="h-40 w-full rounded-[12px]" />
      ) : quotations.length === 0 ? (
        <EmptyState
          icon={<FileSpreadsheet className="h-5 w-5" />}
          title="No quotations yet"
          description="Create your first itemized quotation above."
        />
      ) : (
        <Card padding="none" className="bg-[var(--surface-1)] border-[var(--border)] overflow-x-auto">
          <table className="w-full text-left text-xs min-w-[540px]">
            <thead className="bg-[var(--surface-2)] border-b border-[var(--border)] text-[var(--muted)]">
              <tr>
                <th className="px-4 py-3 font-semibold">Quotation</th>
                <th className="px-4 py-3 font-semibold">Client</th>
                <th className="px-4 py-3 font-semibold text-right">Total (PKR)</th>
                <th className="px-4 py-3 font-semibold">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border)]">
              {quotations.map((q) => (
                <tr key={q.id} className="hover:bg-[var(--surface-2)]/60">
                  <td className="px-4 py-3 font-semibold text-[var(--ink)]">{q.title}</td>
                  <td className="px-4 py-3 text-[var(--muted)]">{q.client_name || `Client #${q.client_id}`}</td>
                  <td className="px-4 py-3 font-mono text-right text-[var(--ink)]">{formatPkr(q.total ?? q.total_pkr)}</td>
                  <td className="px-4 py-3">
                    <Badge tone={q.status === 'accepted' ? 'success' : q.status === 'sent' ? 'accent' : 'neutral'}>
                      {q.status}
                    </Badge>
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

export const ContractorFindWorkPage: React.FC = () => {
  const [jobs, setJobs] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [city, setCity] = useState('');
  const [biddingId, setBiddingId] = useState<number | null>(null);
  const [amount, setAmount] = useState('');
  const [days, setDays] = useState('');
  const [message, setMessage] = useState('');
  const [feedback, setFeedback] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [verLoading, setVerLoading] = useState(true);
  const [isVerified, setIsVerified] = useState(true);

  const loadJobs = useCallback(() => {
    setLoading(true);
    proWorkApi
      .listJobs(city ? { city } : undefined)
      .then((res) => {
        setJobs((Array.isArray(res.items) ? res.items : []).filter((j: any) => !['full_design', 'design_review'].includes(j.kind))); // an architect's work
        setError(null);
      })
      .catch((err) => {
        setJobs([]);
        setError(err?.message || 'Failed to load open jobs');
      })
      .finally(() => setLoading(false));
  }, [city]);

  useEffect(() => {
    loadJobs();
  }, [loadJobs]);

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

  const submitBid = async (jobId: number) => {
    setError(null);
    try {
      await proWorkApi.sendBid({
        job_id: jobId,
        amount: Number(amount),
        days: Number(days),
        message: message.trim(),
      });
      setBiddingId(null);
      setAmount('');
      setDays('');
      setMessage('');
      setFeedback('Bid submitted! View it in My Bids.');
    } catch (err: any) {
      setError(err?.message || 'Could not submit bid');
    }
  };

  return (
    <div className="space-y-6 max-w-[1200px]">
      <PageHeader
        title="Find Work"
        description="Open residential construction tenders from homeowners."
        actions={
          <Link to="/app/contractor/my-bids">
            <Button variant="secondary" size="sm">My Bids</Button>
          </Link>
        }
      />
      <div className="relative max-w-xs">
        <Search className="h-4 w-4 text-[var(--muted)] absolute left-3 top-1/2 -translate-y-1/2" />
        <input
          type="search"
          value={city}
          onChange={(e) => setCity(e.target.value)}
          placeholder="Filter by city..."
          className="w-full min-h-[40px] pl-9 pr-3 rounded-[8px] border border-[var(--border)] bg-[var(--surface-1)] text-xs text-[var(--ink)]"
        />
      </div>
      {!verLoading && !isVerified && (
        <div className="rounded-[8px] border border-[var(--warning)]/40 bg-[var(--warning)]/10 px-4 py-2.5 text-xs text-[var(--warning)] flex flex-wrap items-center gap-2">
          <span>Get verified first to submit bids on open jobs.</span>
          <Link to="/app/contractor/verification" className="underline font-semibold text-[var(--ink)]">
            Get Verified
          </Link>
        </div>
      )}
      {feedback && (
        <div className="rounded-[8px] border border-[var(--accent)]/40 bg-[var(--accent)]/10 px-4 py-2 text-xs text-[var(--accent)]">
          {feedback}
        </div>
      )}
      <ErrorBanner
        message={error}
        onRetry={loadJobs}
        action={
          error?.toLowerCase().includes('verified') ? (
            <Link to="/app/contractor/verification" className="underline font-semibold text-[var(--ink)]">
              Get Verified
            </Link>
          ) : undefined
        }
      />
      {loading ? (
        <Skeleton className="h-40 w-full rounded-[12px]" />
      ) : jobs.length === 0 ? (
        <EmptyState icon={<Search className="h-5 w-5" />} title="No open jobs" description="Check back soon for new residential projects." />
      ) : (
        <Card padding="none" className="bg-[var(--surface-1)] border-[var(--border)] divide-y divide-[var(--border)]">
          {jobs.map((j) => (
            <div key={j.id} className="p-4 space-y-3 text-xs">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-sm text-[var(--ink)]">{j.title}</span>
                    <Badge tone="accent">{formatJobKind(j.kind)}</Badge>
                  </div>
                  <p className="text-[var(--muted)] mt-0.5">
                    {j.city} · {j.plot_size} · {budgetText(j)}
                  </p>
                </div>
                <Button variant="primary" size="sm" onClick={() => setBiddingId(biddingId === j.id ? null : j.id)}>
                  {biddingId === j.id ? 'Cancel' : 'Send Bid'}
                </Button>
              </div>
              {biddingId === j.id && (
                <div className="rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] p-3 space-y-2">
                  <div className="grid sm:grid-cols-2 gap-2">
                    <input
                      type="number"
                      value={amount}
                      onChange={(e) => setAmount(e.target.value)}
                      placeholder="Your price (PKR)"
                      aria-label="Your price (PKR)"
                      className="min-h-[36px] px-2.5 rounded-[6px] border border-[var(--border)] bg-[var(--surface-1)] text-[var(--ink)]"
                    />
                    <input
                      type="number"
                      value={days}
                      onChange={(e) => setDays(e.target.value)}
                      placeholder="Time needed (days)"
                      aria-label="Time needed (days)"
                      className="min-h-[36px] px-2.5 rounded-[6px] border border-[var(--border)] bg-[var(--surface-1)] text-[var(--ink)]"
                    />
                  </div>
                  <textarea
                    rows={2}
                    value={message}
                    onChange={(e) => setMessage(e.target.value)}
                    placeholder="Material grade, payment schedule, crew strength..."
                    className="w-full p-2 rounded-[6px] border border-[var(--border)] bg-[var(--surface-1)] text-[var(--ink)]"
                  />
                  <div className="flex items-center justify-end gap-3">
                    {!verLoading && !isVerified && (
                      <span className="text-[11px] text-[var(--warning)]">Get verified first</span>
                    )}
                    <Button
                      variant="primary"
                      size="sm"
                      disabled={!(Number(amount) > 0 && Number(days) > 0) || (!verLoading && !isVerified)}
                      title={!verLoading && !isVerified ? 'Get verified first' : !(Number(amount) > 0 && Number(days) > 0) ? 'Enter your price and the number of days' : undefined}
                      leftIcon={<Send className="h-3.5 w-3.5" />}
                      onClick={() => submitBid(j.id)}
                    >
                      Submit Bid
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

export const ContractorMyBidsPage: React.FC = () => {
  const [bids, setBids] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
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

  const withdraw = async (id: number) => {
    await proWorkApi.decideBid(id, 'withdraw');
    load();
  };

  return (
    <div className="space-y-6 max-w-[1200px]">
      <PageHeader
        title="My Bids"
        description="Track submitted construction bids and client shortlists."
        actions={
          <Link to="/app/contractor/find-work">
            <Button variant="primary" size="sm">Find Work</Button>
          </Link>
        }
      />
      <ErrorBanner message={error} onRetry={load} />
      {loading ? (
        <Skeleton className="h-40 w-full rounded-[12px]" />
      ) : bids.length === 0 ? (
        <EmptyState icon={<FileText className="h-5 w-5" />} title="No bids yet" description="Submit a bid from Find Work." />
      ) : (
        <Card padding="none" className="bg-[var(--surface-1)] border-[var(--border)] overflow-x-auto">
          <table className="w-full text-left text-xs min-w-[520px]">
            <thead className="bg-[var(--surface-2)] border-b border-[var(--border)] text-[var(--muted)]">
              <tr>
                <th className="px-4 py-3 font-semibold">Project</th>
                <th className="px-4 py-3 font-semibold text-right">Amount (PKR)</th>
                <th className="px-4 py-3 font-semibold">Timeline</th>
                <th className="px-4 py-3 font-semibold">Status</th>
                <th className="px-4 py-3 font-semibold text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border)]">
              {bids.map((b) => (
                <tr key={b.id}>
                  <td className="px-4 py-3 font-semibold text-[var(--ink)]">{b.job_title || `Job #${b.job_id}`}</td>
                  <td className="px-4 py-3 font-mono text-right text-[var(--ink)]">{formatPkr(b.amount ?? b.amount_pkr)}</td>
                  <td className="px-4 py-3 text-[var(--muted)]">{b.days} days</td>
                  <td className="px-4 py-3">
                    <Badge tone={b.status === 'accepted' || b.status === 'shortlisted' ? 'success' : 'neutral'}>{b.status}</Badge>
                  </td>
                  <td className="px-4 py-3 text-right">
                    {(b.status === 'sent' || b.status === 'shortlisted') && (
                      <Button variant="ghost" size="sm" onClick={() => withdraw(b.id)}>Withdraw</Button>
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

export const ContractorSavedDesignsPage: React.FC = () => {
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
        setError(err?.message || 'Failed to load shared drawings');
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
        description="Approved drawings and BOQs shared with your contracting team."
        actions={
          <Link to="/app/contractor/projects">
            <Button variant="primary" size="sm">Client Designs</Button>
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
            title="No shared drawings yet"
            description="Once a homeowner shares a project, its drawings and BOQ appear here."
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
                <Link to="/app/contractor/drawings">
                  <Button variant="secondary" size="sm">Open Drawings</Button>
                </Link>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
};

export const ContractorDocumentsPage: React.FC = () => (
  <div className="space-y-6 max-w-[1200px]">
    <PageHeader
      title="Project Documents"
      description="Site drawings, specifications, and soil test PDFs."
      actions={
        <Link to="/app/contractor/drawings">
          <Button variant="secondary" size="sm">Approved Drawings</Button>
        </Link>
      }
    />
    <Card padding="lg" className="bg-[var(--surface-1)] border-[var(--border)]">
      <EmptyState
        icon={<FileText className="h-5 w-5" />}
        title="No project documents yet"
        description="Approved client drawings and site specification PDFs will appear here."
        action={
          <Link to="/app/contractor/drawings">
            <Button variant="primary" size="sm">Open Approved Drawings</Button>
          </Link>
        }
      />
    </Card>
  </div>
);

export { ContractorReportsPage } from './ContractorReportsPage';
export { ContractorTeamPage } from './ContractorTeamPage';
