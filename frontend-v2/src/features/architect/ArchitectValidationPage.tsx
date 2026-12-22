import React, { useCallback, useEffect, useState } from 'react';
import { Download, ShieldCheck, X } from 'lucide-react';
import { Badge, Button, Card, EmptyState, PageHeader, Skeleton } from '../../design-system';
import { apiService } from '../../services/apiService';
import { release2Api } from '../../services/release2Api';
import { RulesAppliedPanel } from '../workspace/RulesAppliedPanel';

type ValidationFilter = 'all' | 'failed' | 'unverified';

interface ValidationRow {
  project_id: string;
  design_id?: string | null;
  title?: string;
  relation?: string;
  plot?: any;
  available: boolean;
  reason?: string;
  authority?: string;
  authority_name?: string;
  city?: string;
  source_quality?: string;
  rules_count?: number;
  met_count?: number;
  verified_count?: number;
  failed?: string[];
  has_failed?: boolean;
  has_unverified?: boolean;
  warnings?: string[];
}

function formatPlot(plot: any): string {
  if (!plot) return '';
  if (typeof plot === 'string') return plot;
  if (typeof plot === 'object') {
    return String(
      plot.label ||
        plot.size ||
        (plot.width_ft && plot.depth_ft ? `${plot.width_ft}×${plot.depth_ft} ft` : '') ||
        ''
    );
  }
  return '';
}

function triggerDownload(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export const ArchitectValidationPage: React.FC = () => {
  const [filter, setFilter] = useState<ValidationFilter>('all');
  const [reports, setReports] = useState<ValidationRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<ValidationRow | null>(null);
  const [downloadingId, setDownloadingId] = useState<string | null>(null);
  const [toast, setToast] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);

  const load = useCallback(async (f: ValidationFilter) => {
    setLoading(true);
    setError(null);
    try {
      const res = await release2Api.getValidation(f);
      const list = Array.isArray(res?.reports) ? (res.reports as ValidationRow[]) : [];
      setReports(list);
      setSelected((prev) => (prev ? list.find((r) => r.project_id === prev.project_id) || null : null));
    } catch (e: any) {
      setError(e?.message || 'Could not load validation reports.');
      setReports([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load(filter);
  }, [filter, load]);

  const handleDownloadPdf = async (row: ValidationRow, e?: React.MouseEvent) => {
    e?.stopPropagation();
    const targetId = row.design_id || row.project_id;
    setDownloadingId(row.project_id);
    setToast(null);
    try {
      const { blob, filename } = await apiService.exportFile('pdf', { project_id: targetId });
      triggerDownload(blob, filename || `${targetId}_validation.pdf`);
      setToast({ type: 'success', msg: `Downloaded ${filename || 'PDF report'}.` });
    } catch (err: any) {
      setToast({ type: 'error', msg: err?.message || 'Could not download PDF.' });
    } finally {
      setDownloadingId(null);
    }
  };

  return (
    <div className="space-y-6 max-w-[1200px]">
      <PageHeader
        title="Validation Reports"
        description="Authority setbacks, room ventilation, and bylaw compliance checks across your designs."
        actions={
          <div className="inline-flex rounded-[8px] border border-[var(--border)] bg-[var(--surface-1)] p-0.5 text-xs">
            {(
              [
                { id: 'all', label: 'All' },
                { id: 'failed', label: 'Has a failed rule' },
                { id: 'unverified', label: 'Has unverified rules' },
              ] as const
            ).map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => setFilter(tab.id)}
                className={`min-h-[36px] px-3 rounded-[6px] cursor-pointer transition-colors ${
                  filter === tab.id
                    ? 'bg-[var(--surface-2)] text-[var(--ink)] font-semibold'
                    : 'text-[var(--muted)] hover:text-[var(--ink)]'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
        }
      />

      {toast && (
        <div
          role="status"
          className={`rounded-[10px] border px-4 py-2.5 text-xs flex items-center justify-between ${
            toast.type === 'success'
              ? 'border-[#C6F35E]/40 bg-[#C6F35E]/10 text-[var(--ink)]'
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
        <div className="rounded-[10px] border border-red-500/40 bg-red-500/10 px-4 py-3 text-xs text-red-300 flex items-center justify-between">
          <span>{error}</span>
          <Button variant="secondary" size="sm" onClick={() => void load(filter)}>
            Retry
          </Button>
        </div>
      )}

      {loading ? (
        <Skeleton className="h-56 w-full rounded-[12px]" />
      ) : reports.length === 0 ? (
        <Card padding="lg" className="bg-[var(--surface-1)] border-[var(--border)]">
          <EmptyState
            icon={<ShieldCheck className="h-5 w-5" />}
            title={filter === 'all' ? 'No designs to validate yet' : 'No designs match this filter'}
            description={
              filter === 'all'
                ? 'Owned and client-shared designs will appear here once generated.'
                : 'Switch to All to see every design.'
            }
          />
        </Card>
      ) : (
        <Card padding="none" className="bg-[var(--surface-1)] border-[var(--border)] overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="border-b border-[var(--border)] text-[var(--muted)] uppercase tracking-wider text-[10px]">
                  <th className="py-3 px-4">Design</th>
                  <th className="py-3 px-4">Authority</th>
                  <th className="py-3 px-4">Rules Met</th>
                  <th className="py-3 px-4">Verified</th>
                  <th className="py-3 px-4">Failed Rules</th>
                  <th className="py-3 px-4 text-right">PDF</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border)]">
                {reports.map((row) => {
                  const isSelected = selected?.project_id === row.project_id;
                  const plotStr = formatPlot(row.plot);
                  return (
                    <tr
                      key={row.project_id}
                      onClick={() => row.available && setSelected(isSelected ? null : row)}
                      className={`transition-colors ${
                        row.available ? 'cursor-pointer hover:bg-[var(--surface-2)]' : 'opacity-80'
                      } ${isSelected ? 'bg-[#C6F35E]/10' : ''}`}
                    >
                      <td className="py-3 px-4">
                        <div className="flex items-center gap-2">
                          <span className="font-semibold text-[var(--ink)]">{row.title || row.project_id}</span>
                          {row.relation === 'shared' && <Badge tone="neutral">Shared</Badge>}
                        </div>
                        {plotStr && <p className="text-[11px] text-[var(--muted)] mt-0.5">{plotStr}</p>}
                      </td>
                      <td className="py-3 px-4 text-[var(--ink)]">
                        {row.available ? (
                          <div>
                            <span>{row.authority_name || row.authority || '—'}</span>
                            {row.city && <p className="text-[11px] text-[var(--muted)]">{row.city}</p>}
                          </div>
                        ) : (
                          <span className="text-[var(--muted)]">—</span>
                        )}
                      </td>
                      <td className="py-3 px-4">
                        {row.available ? (
                          <span className="font-mono text-[var(--ink)] tabular-nums">
                            {row.met_count ?? 0} of {row.rules_count ?? 0} met
                          </span>
                        ) : (
                          <span className="text-[var(--muted)]">{row.reason || 'Unavailable'}</span>
                        )}
                      </td>
                      <td className="py-3 px-4 font-mono tabular-nums text-[var(--ink)]">
                        {row.available ? row.verified_count ?? 0 : '—'}
                      </td>
                      <td className="py-3 px-4">
                        {!row.available ? (
                          <span className="text-[var(--muted)]">—</span>
                        ) : row.failed && row.failed.length > 0 ? (
                          <span className="text-red-400 font-medium">{row.failed.join(', ')}</span>
                        ) : (
                          <span className="text-[var(--muted)]">None</span>
                        )}
                      </td>
                      <td className="py-3 px-4 text-right">
                        <Button
                          variant="secondary"
                          size="sm"
                          disabled={!row.available}
                          loading={downloadingId === row.project_id}
                          leftIcon={<Download className="h-3 w-3" />}
                          onClick={(e) => void handleDownloadPdf(row, e)}
                        >
                          Download PDF
                        </Button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {selected && selected.available && (
        <Card padding="lg" className="bg-[var(--surface-1)] border-[var(--border)] space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border)] pb-3">
            <div>
              <h2 className="text-sm font-bold text-[var(--ink)]">
                Rules Applied — {selected.title || selected.project_id}
              </h2>
              <p className="text-xs text-[var(--muted)]">
                {[selected.authority_name || selected.authority, selected.city].filter(Boolean).join(' · ') || 'Authority & bylaw breakdown'}
              </p>
            </div>
            <div className="flex items-center gap-2">
              <Button
                variant="secondary"
                size="sm"
                loading={downloadingId === selected.project_id}
                leftIcon={<Download className="h-3.5 w-3.5" />}
                onClick={() => void handleDownloadPdf(selected)}
              >
                Download PDF
              </Button>
              <Button variant="ghost" size="sm" onClick={() => setSelected(null)} aria-label="Close rules panel">
                <X className="h-4 w-4" />
              </Button>
            </div>
          </div>
          <RulesAppliedPanel projectId={selected.design_id || selected.project_id} />
        </Card>
      )}
    </div>
  );
};
