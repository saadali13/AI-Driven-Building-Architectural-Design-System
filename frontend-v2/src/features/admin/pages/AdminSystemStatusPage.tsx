import React, { useEffect, useState } from 'react';
import { Database, BookOpen, RefreshCw, Play } from 'lucide-react';
import { Badge, Button, Card, Toast } from '../../../design-system';
import { adminApi, type AdminSystemStatusResponse } from '../adminApi';
import { useAdminQuery } from '../useAdminQuery';
import { hasScope, useAdminScopes } from '../scopeUtils';
import { AdminPageHeader } from '../components/AdminPageHeader';
import { AdminStateGate } from '../components/NotEnabledState';
import { ConfirmActionModal } from '../components/ConfirmActionModal';
import { formatKarachiTime, formatNumber } from '../components/formatters';

export const AdminSystemStatusPage: React.FC = () => {
  const scopes = useAdminScopes();
  const canView =
    hasScope(scopes, 'data_steward') ||
    hasScope(scopes, 'analyst') ||
    hasScope(scopes, 'super_admin');

  const statusQuery = useAdminQuery<AdminSystemStatusResponse>(
    () => adminApi.getSystemStatus(),
    '/api/admin/system-status',
    []
  );

  const [rebuildOpen, setRebuildOpen] = useState(false);
  const [toast, setToast] = useState<{ type: 'success' | 'danger'; message: string } | null>(null);

  const isRunning = Boolean(statusQuery.data?.rebuild?.running);

  useEffect(() => {
    if (!isRunning) return;
    const timer = window.setInterval(() => {
      void statusQuery.refetch();
    }, 2000);
    return () => window.clearInterval(timer);
  }, [isRunning, statusQuery]);

  if (!canView) {
    return (
      <div className="p-6">
        <AdminPageHeader
          title="Database & knowledge base"
          purpose="Read-only infrastructure health, table counts, and regulation index status."
        />
        <Card className="p-6 text-sm text-[var(--text-secondary)]">
          You need <code className="font-mono">analyst</code>,{' '}
          <code className="font-mono">data_steward</code>, or{' '}
          <code className="font-mono">super_admin</code> scope to view system status.
        </Card>
      </div>
    );
  }

  const data = statusQuery.data;
  const rebuild = data?.rebuild;
  const canRebuild = Boolean(data?.can_rebuild || hasScope(scopes, 'data_steward'));

  const handleRebuildConfirm = async (reason: string) => {
    const trimmed = reason.trim();
    if (trimmed.length < 10) {
      throw new Error('Audit reason must be at least 10 characters.');
    }
    const res = await adminApi.rebuildSystemIndex(trimmed);
    if (res.success) {
      setToast({
        type: 'success',
        message: 'Vector index rebuild started in the background.',
      });
      await statusQuery.refetch();
    }
  };

  return (
    <div>
      {toast && (
        <div className="fixed bottom-4 right-4 z-50">
          <Toast
            tone={toast.type}
            title={toast.type === 'success' ? 'Success' : 'Error'}
            message={toast.message}
            onDismiss={() => setToast(null)}
          />
        </div>
      )}

      <AdminPageHeader
        title="Database & knowledge base"
        purpose="Read-only database health, table counts, and live regulation index status."
        actions={
          <div className="flex items-center gap-2">
            <Button
              variant="secondary"
              size="sm"
              onClick={() => statusQuery.refetch()}
              disabled={statusQuery.loading}
              leftIcon={<RefreshCw className="w-3.5 h-3.5" />}
            >
              Refresh
            </Button>
            {canRebuild && (
              <Button
                variant="primary"
                size="sm"
                onClick={() => setRebuildOpen(true)}
                disabled={Boolean(rebuild?.running)}
                leftIcon={<Play className="w-3.5 h-3.5" />}
              >
                {rebuild?.running ? 'Rebuilding vector index…' : 'Rebuild vector index'}
              </Button>
            )}
          </div>
        }
      />

      <AdminStateGate query={statusQuery}>
        {(loaded) => {
          const db = loaded.database;
          const rag = loaded.rag;
          const rb = loaded.rebuild;
          const tableEntries = Object.entries(db.table_counts || {});
          const authorityEntries = Object.entries(rag.regulations_by_authority || {});

          return (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* Database Card */}
              <Card className="p-5 space-y-4">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Database className="w-4 h-4 text-[var(--accent-primary)]" />
                    <h2 className="text-base font-semibold text-[var(--text-primary)]">
                      Database
                    </h2>
                  </div>
                  <Badge tone={db.ok ? 'success' : 'danger'}>
                    {db.ok ? 'Connected' : 'Down'}
                  </Badge>
                </div>

                <div className="grid grid-cols-2 gap-3 text-xs">
                  <div className="p-3 rounded-[var(--radius-md)] bg-[var(--bg-subtle)] border border-[var(--border-subtle)]">
                    <div className="text-[var(--text-muted)]">Provider</div>
                    <div className="font-semibold text-[var(--text-primary)] mt-0.5">
                      {db.provider || '—'}
                    </div>
                  </div>
                  <div className="p-3 rounded-[var(--radius-md)] bg-[var(--bg-subtle)] border border-[var(--border-subtle)]">
                    <div className="text-[var(--text-muted)]">Region</div>
                    <div className="font-semibold text-[var(--text-primary)] mt-0.5">
                      {db.region || '—'}
                    </div>
                  </div>
                  <div className="p-3 rounded-[var(--radius-md)] bg-[var(--bg-subtle)] border border-[var(--border-subtle)]">
                    <div className="text-[var(--text-muted)]">Latency</div>
                    <div className="font-semibold text-[var(--text-primary)] mt-0.5 tabular-nums">
                      {`${db.latency_ms} ms`}
                    </div>
                  </div>
                  <div className="p-3 rounded-[var(--radius-md)] bg-[var(--bg-subtle)] border border-[var(--border-subtle)]">
                    <div className="text-[var(--text-muted)]">Designs stored / versions</div>
                    <div className="font-semibold text-[var(--text-primary)] mt-0.5 tabular-nums">
                      {`${formatNumber(db.designs_stored)} / ${formatNumber(db.total_versions)}`}
                    </div>
                  </div>
                </div>

                <div>
                  <div className="flex items-center justify-between mb-2">
                    <h3 className="text-xs font-semibold uppercase tracking-wide text-[var(--text-muted)]">
                      Table row counts
                    </h3>
                    {db.counts_cached && (
                      <span className="text-[11px] text-[var(--text-muted)]">Cached (60s)</span>
                    )}
                  </div>
                  <div className="border border-[var(--border-subtle)] rounded-[var(--radius-md)] overflow-hidden">
                    <table className="w-full text-xs">
                      <thead className="bg-[var(--bg-subtle)] text-[var(--text-muted)]">
                        <tr>
                          <th className="text-left px-3 py-2 font-medium">Table</th>
                          <th className="text-right px-3 py-2 font-medium">Rows</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[var(--border-subtle)]">
                        {tableEntries.map(([tableName, count]) => (
                          <tr key={tableName}>
                            <td className="px-3 py-1.5 font-mono text-[var(--text-primary)]">
                              {tableName}
                            </td>
                            <td className="px-3 py-1.5 text-right tabular-nums text-[var(--text-secondary)]">
                              {count === null ? '—' : formatNumber(count)}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </Card>

              {/* Knowledge Base / RAG Card */}
              <Card className="p-5 space-y-4">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <BookOpen className="w-4 h-4 text-[var(--accent-primary)]" />
                    <h2 className="text-base font-semibold text-[var(--text-primary)]">
                      Knowledge base (RAG)
                    </h2>
                  </div>
                  <Badge tone={rag.rag_ready ? 'success' : 'warning'}>
                    {rag.rag_ready ? 'Ready' : 'Not built'}
                  </Badge>
                </div>

                <div className="grid grid-cols-2 gap-3 text-xs">
                  <div className="p-3 rounded-[var(--radius-md)] bg-[var(--bg-subtle)] border border-[var(--border-subtle)]">
                    <div className="text-[var(--text-muted)]">BM25 index (read-only)</div>
                    <div className="font-mono font-semibold text-[var(--text-primary)] mt-0.5">
                      {rag.index_used || 'data/rag_db'}
                    </div>
                    <div className="text-[11px] text-[var(--text-muted)] mt-1">
                      Built offline; no rebuild from the console.
                    </div>
                  </div>
                  <div className="p-3 rounded-[var(--radius-md)] bg-[var(--bg-subtle)] border border-[var(--border-subtle)]">
                    <div className="text-[var(--text-muted)]">Indexed documents</div>
                    <div className="font-semibold text-[var(--text-primary)] mt-0.5 tabular-nums">
                      {rag.bm25_docs != null ? formatNumber(rag.bm25_docs) : '—'}
                    </div>
                  </div>
                  <div className="p-3 rounded-[var(--radius-md)] bg-[var(--bg-subtle)] border border-[var(--border-subtle)]">
                    <div className="text-[var(--text-muted)]">Last built</div>
                    <div className="font-semibold text-[var(--text-primary)] mt-0.5">
                      {rag.last_built || '—'}
                    </div>
                  </div>
                  <div className="p-3 rounded-[var(--radius-md)] bg-[var(--bg-subtle)] border border-[var(--border-subtle)]">
                    <div className="text-[var(--text-muted)]">Vector store</div>
                    <div className="font-semibold text-[var(--text-primary)] mt-0.5">
                      {rag.vector_backend
                        ? `${rag.vector_backend} (${rag.vector_docs ?? 0})`
                        : 'Not built'}
                    </div>
                  </div>
                </div>

                {(rb.running || rb.last_result || rb.last_error) && (
                  <div className="p-3 rounded-[var(--radius-md)] border border-[var(--border-subtle)] bg-[var(--bg-subtle)] text-xs space-y-1">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-[var(--text-primary)]">
                        Vector index rebuild
                      </span>
                      <Badge
                        tone={
                          rb.running
                            ? 'accent'
                            : rb.last_error
                              ? 'danger'
                              : 'success'
                        }
                      >
                        {rb.running ? 'running' : rb.last_error ? 'failed' : 'completed'}
                      </Badge>
                    </div>
                    {rb.running && (
                      <div className="text-[var(--accent-primary)]">
                        Running since {rb.started_at ? formatKarachiTime(rb.started_at) : '—'}
                      </div>
                    )}
                    {rb.last_result && !rb.running && (
                      <div className="text-[var(--text-secondary)]">
                        {rb.last_result} ({rb.finished_at ? formatKarachiTime(rb.finished_at) : '—'})
                      </div>
                    )}
                    {rb.last_error && (
                      <div className="text-danger">
                        Error: {rb.last_error}
                      </div>
                    )}
                  </div>
                )}

                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-[var(--text-muted)] mb-2">
                    Regulation clauses by authority
                  </h3>
                  <div className="border border-[var(--border-subtle)] rounded-[var(--radius-md)] overflow-hidden">
                    <table className="w-full text-xs">
                      <thead className="bg-[var(--bg-subtle)] text-[var(--text-muted)]">
                        <tr>
                          <th className="text-left px-3 py-2 font-medium">Authority</th>
                          <th className="text-right px-3 py-2 font-medium">Clauses</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[var(--border-subtle)]">
                        {authorityEntries.map(([auth, count]) => (
                          <tr key={auth}>
                            <td className="px-3 py-1.5 font-mono text-[var(--text-primary)]">
                              {auth}
                            </td>
                            <td className="px-3 py-1.5 text-right tabular-nums text-[var(--text-secondary)]">
                              {formatNumber(count)}
                            </td>
                          </tr>
                        ))}
                        {authorityEntries.length === 0 && (
                          <tr>
                            <td colSpan={2} className="px-3 py-3 text-center text-[var(--text-muted)]">
                              No regulation clauses found.
                            </td>
                          </tr>
                        )}
                      </tbody>
                    </table>
                  </div>
                </div>
              </Card>
            </div>
          );
        }}
      </AdminStateGate>

      <ConfirmActionModal
        open={rebuildOpen}
        onClose={() => setRebuildOpen(false)}
        title="Rebuild vector knowledge base index"
        description="Rebuilds data/rag_index/vector in a temporary directory, verifies it with a test search, and swaps atomically. Enter an audit reason (minimum 10 characters)."
        consequence="The live vector index stays active while building. If anything fails, the temporary directory is deleted and the live index is untouched."
        confirmLabel="Start vector rebuild"
        onConfirm={handleRebuildConfirm}
      />
    </div>
  );
};
