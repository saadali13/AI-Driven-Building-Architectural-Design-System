import React, { useId, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ChevronRight,
  FileCheck2,
  MessageSquare,
  Search,
  Users,
} from 'lucide-react';
import { Badge, Button, Card, EmptyState } from '../../design-system';
import { formatRelativeDate, getInitials } from '../community/proUi';
import { formatLabel } from '../../utils/labels';

const formatPkr = (n?: number | null) => `Rs ${Number(n || 0).toLocaleString('en-PK')}`;

const formatShortPkr = (n?: number | null): string => {
  const val = Number(n || 0);
  if (val >= 10_000_000) {
    const cr = val / 10_000_000;
    return `Rs ${Number.isInteger(cr) ? cr : cr.toFixed(1).replace(/\.0$/, '')} crore`;
  }
  if (val >= 100_000) {
    const lk = val / 100_000;
    return `Rs ${Number.isInteger(lk) ? lk : lk.toFixed(1).replace(/\.0$/, '')} lakh`;
  }
  if (val >= 1_000) {
    return `Rs ${Math.round(val / 1_000)}k`;
  }
  return `Rs ${val.toLocaleString('en-PK')}`;
};

export interface ProClientItem {
  id: number;
  name: string;
  email?: string;
  source?: string;
}

export interface ClientManagementHubProps {
  clients: ProClientItem[];
  contracts: any[];
  quotations: any[];
  onSubmitMilestone: (milestoneId: number, evidence: string) => Promise<void>;
  busyMilestoneId: number | null;
}

interface HubClientRecord {
  key: string;
  clientId?: number;
  name: string;
  projectTitle: string;
  status: string;
  lastActivity: string;
  totalPkr: number | null;
  progressPct: number;
  contracts: any[];
}

const AvatarProgressRing: React.FC<{
  name: string;
  progress: number;
  size?: number;
}> = ({ name, progress, size = 54 }) => {
  const gradId = useId();
  const strokeWidth = 3;
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;
  const clamped = Math.max(0, Math.min(100, progress));
  const offset = circumference - (clamped / 100) * circumference;

  return (
    <div className="relative inline-flex items-center justify-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90" aria-hidden="true">
        <defs>
          <linearGradient id={gradId} x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#C2E76B" />
            <stop offset="100%" stopColor="#4ADE80" />
          </linearGradient>
        </defs>
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="var(--border)"
          strokeWidth={strokeWidth}
        />
        {clamped > 0 && (
          <circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            fill="none"
            stroke={`url(#${gradId})`}
            strokeWidth={strokeWidth}
            strokeDasharray={circumference}
            strokeDashoffset={offset}
            strokeLinecap="round"
          />
        )}
      </svg>
      <span
        className="absolute inset-1.5 rounded-full bg-[var(--surface-2)] border border-[var(--border)] flex items-center justify-center text-xs font-bold text-[var(--ink)]"
        aria-hidden="true"
      >
        {getInitials(name)}
      </span>
    </div>
  );
};

export const ClientManagementHub: React.FC<ClientManagementHubProps> = ({
  clients,
  contracts,
  quotations,
  onSubmitMilestone,
  busyMilestoneId,
}) => {
  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState<'all' | 'active' | 'completed'>('all');
  const [selectedKey, setSelectedKey] = useState<string | null>(null);
  const [evidenceMap, setEvidenceMap] = useState<Record<number, string>>({});

  const records = useMemo<HubClientRecord[]>(() => {
    const byKey = new Map<string, HubClientRecord>();

    for (const c of clients) {
      const k = `id:${c.id}`;
      byKey.set(k, {
        key: k,
        clientId: c.id,
        name: c.name || 'Homeowner',
        projectTitle: 'Client inquiry',
        status: 'inquiry',
        lastActivity: 'Active',
        totalPkr: null,
        progressPct: 0,
        contracts: [],
      });
    }

    for (const ct of contracts) {
      const cid = ct.client_id ? Number(ct.client_id) : undefined;
      const k = cid ? `id:${cid}` : `name:${String(ct.client_name || ct.title || ct.id)}`;
      const existing = byKey.get(k);
      const milestones = Array.isArray(ct.milestones) ? ct.milestones : [];
      const done = milestones.filter(
        (m: any) => m.status === 'paid' || m.status === 'approved'
      ).length;
      const pct = milestones.length > 0 ? Math.round((done / milestones.length) * 100) : 25;
      const updated = formatRelativeDate(ct.updated_at || ct.created_at) || 'Active';
      const total = ct.total ?? ct.total_pkr ?? null;

      if (existing) {
        existing.contracts.push(ct);
        existing.projectTitle = ct.title || existing.projectTitle;
        existing.status = ct.status || 'active';
        existing.lastActivity = updated;
        existing.totalPkr = total !== null ? Number(total) : existing.totalPkr;
        existing.progressPct = pct;
      } else {
        byKey.set(k, {
          key: k,
          clientId: cid,
          name: ct.client_name || 'Homeowner',
          projectTitle: ct.title || 'Residential contract',
          status: ct.status || 'active',
          lastActivity: updated,
          totalPkr: total !== null ? Number(total) : null,
          progressPct: pct,
          contracts: [ct],
        });
      }
    }

    return Array.from(byKey.values());
  }, [clients, contracts]);

  const filteredRecords = useMemo(() => {
    const needle = searchQuery.trim().toLowerCase();
    return records.filter((rec) => {
      if (statusFilter === 'active' && rec.status !== 'active') return false;
      if (statusFilter === 'completed' && rec.status !== 'completed') return false;
      if (!needle) return true;
      return (
        rec.name.toLowerCase().includes(needle) ||
        rec.projectTitle.toLowerCase().includes(needle)
      );
    });
  }, [records, searchQuery, statusFilter]);

  const signedContractsCount = useMemo(
    () => contracts.filter((c) => c.status === 'active' || c.status === 'completed').length,
    [contracts]
  );

  const pendingQuotationsCount = useMemo(
    () =>
      quotations.filter((q) => {
        const st = String(q.status || '').toLowerCase();
        return st === 'sent' || st === 'draft' || st === 'pending';
      }).length,
    [quotations]
  );

  const activeRecord = useMemo(
    () => filteredRecords.find((r) => r.key === selectedKey) || null,
    [filteredRecords, selectedKey]
  );

  const visibleContracts = useMemo(() => {
    if (activeRecord) return activeRecord.contracts;
    const needle = searchQuery.trim().toLowerCase();
    return contracts.filter((c) => {
      if (statusFilter === 'active' && c.status !== 'active') return false;
      if (statusFilter === 'completed' && c.status !== 'completed') return false;
      if (!needle) return true;
      return (
        String(c.title || '').toLowerCase().includes(needle) ||
        String(c.client_name || '').toLowerCase().includes(needle)
      );
    });
  }, [activeRecord, contracts, searchQuery, statusFilter]);

  if (records.length === 0) {
    return (
      <EmptyState
        icon={<Users className="h-5 w-5" />}
        title="No clients yet"
        description="Homeowners who accept your bids, quotations, or consultations will appear here."
        action={
          <Link to="/app/architect/find-work">
            <Button variant="primary" size="sm">Find work</Button>
          </Link>
        }
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        <div className="lg:col-span-8 space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="relative flex-1 max-w-md">
              <Search className="h-4 w-4 text-[var(--muted)] absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search clients or projects..."
                className="w-full min-h-[42px] pl-9 pr-3 rounded-[10px] border border-[var(--border)] bg-[var(--surface-1)] text-xs text-[var(--ink)] placeholder:text-[var(--muted)] focus:outline-none focus:border-[var(--accent)]"
              />
            </div>
            <div className="flex items-center gap-1.5" role="group" aria-label="Filter clients by status">
              {(['all', 'active', 'completed'] as const).map((tab) => (
                <button
                  key={tab}
                  type="button"
                  onClick={() => setStatusFilter(tab)}
                  className={`px-3 py-1.5 rounded-full text-xs font-semibold border transition-colors ${
                    statusFilter === tab
                      ? 'bg-[var(--accent)] text-[var(--on-accent)] border-[var(--accent)]'
                      : 'bg-[var(--surface-1)] text-[var(--muted)] border-[var(--border)] hover:text-[var(--ink)]'
                  }`}
                >
                  {tab === 'all' ? 'All' : tab === 'active' ? 'Active' : 'Completed'}
                </button>
              ))}
            </div>
          </div>

          {filteredRecords.length === 0 ? (
            <Card padding="md" className="bg-[var(--surface-1)] border-[var(--border)] text-center py-8">
              <p className="text-xs text-[var(--muted)]">No clients match your search.</p>
            </Card>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4">
              {filteredRecords.map((client) => {
                const isSelected = selectedKey === client.key;
                return (
                  <div
                    key={client.key}
                    onClick={() => setSelectedKey(isSelected ? null : client.key)}
                    role="button"
                    tabIndex={0}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' || e.key === ' ') {
                        e.preventDefault();
                        setSelectedKey(isSelected ? null : client.key);
                      }
                    }}
                    className={`rounded-2xl border p-4 transition-all cursor-pointer flex flex-col justify-between bg-[var(--surface-1)] ${
                      isSelected
                        ? 'border-[var(--accent)] ring-1 ring-[var(--accent)]/40'
                        : 'border-[var(--border)] hover:border-[var(--accent)]/50'
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <Badge
                        tone={
                          client.status === 'active'
                            ? 'accent'
                            : client.status === 'completed'
                            ? 'success'
                            : 'neutral'
                        }
                      >
                        {formatLabel(client.status, 'Active')}
                      </Badge>
                      <Link
                        to="/app/architect/messages"
                        onClick={(e) => e.stopPropagation()}
                        className="w-7 h-7 rounded-full border border-[var(--border)] bg-[var(--surface-2)] hover:border-[var(--accent)] flex items-center justify-center text-[var(--ink)]"
                        title={`Message ${client.name}`}
                        aria-label={`Message ${client.name}`}
                      >
                        <MessageSquare className="w-3.5 h-3.5" />
                      </Link>
                    </div>

                    <div className="flex flex-col items-center text-center my-3">
                      <AvatarProgressRing name={client.name} progress={client.progressPct} />
                      <h3 className="mt-2.5 text-sm font-bold text-[var(--ink)] leading-tight">
                        {client.name}
                      </h3>
                      <p className="text-xs text-[var(--muted)] mt-0.5 line-clamp-1">
                        {client.projectTitle}
                      </p>
                    </div>

                    <div className="pt-2.5 border-t border-[var(--border)] grid grid-cols-2 gap-2 text-center text-[11px]">
                      <div>
                        <span className="block text-[10px] text-[var(--muted)]">Activity</span>
                        <span className="font-semibold text-[var(--ink)] truncate block">
                          {client.lastActivity}
                        </span>
                      </div>
                      <div>
                        <span className="block text-[10px] text-[var(--muted)]">Value</span>
                        <span className="font-mono font-semibold text-[var(--ink)] truncate block">
                          {client.totalPkr !== null ? formatShortPkr(client.totalPkr) : '—'}
                        </span>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        <div className="lg:col-span-4 space-y-4">
          <Card padding="md" className="bg-[var(--surface-1)] border-[var(--border)] space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <FileCheck2 className="h-4 w-4 text-[var(--accent)]" />
                <h3 className="text-sm font-bold text-[var(--ink)]">Agreements overview</h3>
              </div>
              <Link
                to="/app/architect/quotations"
                className="inline-flex items-center gap-0.5 text-xs font-semibold text-[var(--accent)] hover:underline"
              >
                <span>Details</span>
                <ChevronRight className="h-3.5 w-3.5" />
              </Link>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-2)] p-3">
                <p className="text-[11px] text-[var(--muted)]">Signed contracts</p>
                <p className="text-2xl font-bold text-[var(--ink)] mt-1">{signedContractsCount}</p>
              </div>
              <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-2)] p-3">
                <p className="text-[11px] text-[var(--muted)]">Pending quotations</p>
                <p className="text-2xl font-bold text-[var(--ink)] mt-1">{pendingQuotationsCount}</p>
              </div>
            </div>
          </Card>
        </div>
      </div>

      {visibleContracts.length > 0 && (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold text-[var(--ink)]">
              {activeRecord ? `Contracts for ${activeRecord.name}` : 'Active Contracts & Milestones'}
            </h2>
            {activeRecord && (
              <button
                type="button"
                onClick={() => setSelectedKey(null)}
                className="text-xs text-[var(--accent)] hover:underline"
              >
                Show all contracts
              </button>
            )}
          </div>

          {visibleContracts.map((c) => (
            <Card key={c.id} padding="md" className="bg-[var(--surface-1)] border-[var(--border)] space-y-4">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <div>
                  <div className="flex items-center gap-2 flex-wrap">
                    <h3 className="text-sm font-bold text-[var(--ink)]">{c.title}</h3>
                    <Badge tone={c.status === 'active' ? 'accent' : 'success'}>
                      {formatLabel(c.status, 'Active')}
                    </Badge>
                  </div>
                  <p className="text-xs text-[var(--muted)] mt-0.5">
                    Client: {c.client_name || 'Homeowner'} · Total:{' '}
                    <span className="font-mono text-[var(--ink)]">{formatPkr(c.total ?? c.total_pkr)}</span>
                  </p>
                </div>
              </div>

              <div className="border-t border-[var(--border)] pt-3 space-y-2">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--muted)]">
                  Milestones
                </p>
                {(c.milestones || []).length === 0 ? (
                  <p className="text-xs text-[var(--muted)]">No milestones created yet.</p>
                ) : (
                  <div className="divide-y divide-[var(--border)] rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)]/40">
                    {(c.milestones || []).map((m: any) => (
                      <div
                        key={m.id}
                        className="p-3 flex flex-col md:flex-row md:items-center justify-between gap-3 text-xs"
                      >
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
                              {formatLabel(m.status, 'Pending')}
                            </Badge>
                          </div>
                          <p className="text-[var(--muted)] mt-0.5">
                            {formatPkr(m.amount ?? m.amount_pkr)} {m.due_date ? `· Due ${m.due_date}` : ''}
                            {m.evidence ? ` · Note: ${m.evidence}` : ''}
                          </p>
                        </div>
                        {m.status === 'pending' && (
                          <div className="flex items-center gap-2 flex-wrap">
                            <input
                              type="text"
                              value={evidenceMap[m.id] || ''}
                              onChange={(e) =>
                                setEvidenceMap((prev) => ({ ...prev, [m.id]: e.target.value }))
                              }
                              placeholder="Deliverable note / link"
                              className="min-h-[36px] px-2.5 rounded-[6px] border border-[var(--border)] bg-[var(--surface-1)] text-xs text-[var(--ink)]"
                            />
                            <Button
                              variant="primary"
                              size="sm"
                              disabled={busyMilestoneId === m.id}
                              onClick={() => void onSubmitMilestone(m.id, evidenceMap[m.id] || '')}
                            >
                              {busyMilestoneId === m.id ? 'Submitting...' : 'Submit'}
                            </Button>
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
};

export default ClientManagementHub;
