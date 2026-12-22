import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, XCircle, ExternalLink, ChevronDown, AlertTriangle, RefreshCw } from 'lucide-react';
import { Badge, Button, Skeleton } from '../../design-system';
import { apiService } from '../../services/apiService';

export interface RulesAppliedItem {
  label: string;
  required: string | number;
  design: string | number;
  unit?: string;
  met?: boolean;
  rule_id?: string;
  document?: string;
  clause?: string;
  page?: string | number | null;
  quote?: string;
  status?: string;
  status_label?: string;
  verified?: boolean;
  links?: { official?: string; copy?: string; search?: string };
  plot_band?: string;
}

export interface RulesAppliedReport {
  authority?: string;
  authority_name?: string;
  city?: string;
  source_quality?: string;
  items: RulesAppliedItem[];
  note?: string;
  warnings?: string[];
}

interface RulesAppliedPanelProps {
  projectId?: string;
  initialReport?: RulesAppliedReport | null;
  isAdmin?: boolean;
  onLoaded?: (report: RulesAppliedReport) => void;
}

function statusBadgeProps(item: RulesAppliedItem): { tone: 'success' | 'warning' | 'neutral'; label: string } {
  const st = String(item.status || '').toLowerCase();
  if (item.verified || st === 'verified') {
    return { tone: 'success', label: item.status_label || 'Verified' };
  }
  if (st.includes('need') || st.includes('check') || st.includes('unverified')) {
    return { tone: 'warning', label: item.status_label || 'Needs check' };
  }
  return { tone: 'neutral', label: item.status_label || 'Engineering default' };
}

export const RulesAppliedPanel: React.FC<RulesAppliedPanelProps> = ({
  projectId,
  initialReport,
  isAdmin = false,
  onLoaded,
}) => {
  const [report, setReport] = useState<RulesAppliedReport | null>(initialReport ?? null);
  const [loading, setLoading] = useState<boolean>(!initialReport && Boolean(projectId));
  const [error, setError] = useState<string | null>(null);
  const [openQuotes, setOpenQuotes] = useState<Record<number, boolean>>({});

  const load = useCallback(async () => {
    if (!projectId) return;
    setLoading(true);
    setError(null);
    try {
      const res = await apiService.getDesignRules(projectId);
      const rep: RulesAppliedReport | null = res?.rules ?? null;
      setReport(rep);
      if (rep && onLoaded) onLoaded(rep);
    } catch (e: any) {
      setError(e?.message || 'Could not load applied rules.');
    } finally {
      setLoading(false);
    }
  }, [projectId, onLoaded]);

  useEffect(() => {
    if (initialReport) {
      setReport(initialReport);
      setLoading(false);
      setError(null);
      return;
    }
    if (projectId) void load();
  }, [initialReport, projectId, load]);

  if (loading && !report) {
    return (
      <div className="space-y-2" aria-busy="true">
        <Skeleton className="h-8 w-64" />
        <Skeleton className="h-40 w-full" />
      </div>
    );
  }

  if (error && !report) {
    return (
      <div
        role="alert"
        className="rounded-xl border border-red-500/30 bg-red-500/10 p-4 flex flex-wrap items-center justify-between gap-3"
      >
        <div className="flex items-center gap-2 text-xs text-red-300">
          <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{error}</span>
        </div>
        {projectId && (
          <Button variant="secondary" size="sm" onClick={() => void load()} leftIcon={<RefreshCw className="h-3.5 w-3.5" />}>
            Try again
          </Button>
        )}
      </div>
    );
  }

  const items = report?.items || [];
  if (!report || items.length === 0) {
    return (
      <p className="text-xs text-slate-400">
        No society rules recorded for this design yet.
      </p>
    );
  }

  const warnings = [
    ...(report.note ? [report.note] : []),
    ...(Array.isArray(report.warnings) ? report.warnings : []),
  ].filter(Boolean);

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-bold text-ink-900">Rules applied</h3>
          <p className="text-xs text-slate-400">
            {report.authority_name || report.authority || 'Authority'}
            {report.city ? ` · ${report.city}` : ''}
            {report.source_quality ? ` · ${report.source_quality}` : ''}
          </p>
        </div>
      </div>

      <div className="overflow-x-auto rounded-xl border border-line">
        <table className="w-full text-left text-xs">
          <thead className="bg-paper/70 text-[11px] uppercase tracking-wider text-slate-400 border-b border-line">
            <tr>
              <th className="px-3 py-2.5 font-semibold">Rule</th>
              <th className="px-3 py-2.5 font-semibold">Required</th>
              <th className="px-3 py-2.5 font-semibold">In this design</th>
              <th className="px-3 py-2.5 font-semibold text-center">Met</th>
              <th className="px-3 py-2.5 font-semibold">Source</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {items.map((item, idx) => {
              const badge = statusBadgeProps(item);
              const quoteOpen = Boolean(openQuotes[idx]);
              const met = item.met !== false;
              const unit = item.unit ? ` ${item.unit}` : '';
              return (
                <tr key={`${item.rule_id || item.label}-${idx}`} className="align-top hover:bg-paper/30">
                  <td className="px-3 py-2.5 font-medium text-ink-900">
                    <div>{item.label}</div>
                    {item.plot_band && (
                      <div className="text-[11px] text-slate-400 font-normal">{item.plot_band}</div>
                    )}
                  </td>
                  <td className="px-3 py-2.5 font-mono text-ink-900 whitespace-nowrap">
                    {item.required !== '' && item.required !== null && item.required !== undefined
                      ? `${item.required}${unit}`
                      : '—'}
                  </td>
                  <td className="px-3 py-2.5 font-mono text-ink-900 whitespace-nowrap">
                    {item.design !== '' && item.design !== null && item.design !== undefined
                      ? `${item.design}${unit}`
                      : '—'}
                  </td>
                  <td className="px-3 py-2.5 text-center">
                    {met ? (
                      <CheckCircle2 className="h-4 w-4 text-emerald-400 inline" aria-label="Met" />
                    ) : (
                      <XCircle className="h-4 w-4 text-red-400 inline" aria-label="Not met" />
                    )}
                  </td>
                  <td className="px-3 py-2.5 space-y-1.5 min-w-[260px]">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <Badge tone={badge.tone}>{badge.label}</Badge>
                      {item.rule_id && (
                        <span className="font-mono text-[11px] text-slate-300">{item.rule_id}</span>
                      )}
                    </div>
                    <div className="text-[11px] text-slate-400">
                      {[item.document, item.clause, item.page ? `p. ${item.page}` : '']
                        .filter(Boolean)
                        .join(' · ') || 'No source citation'}
                    </div>
                    {item.quote && (
                      <div>
                        <button
                          type="button"
                          onClick={() => setOpenQuotes((p) => ({ ...p, [idx]: !p[idx] }))}
                          className="inline-flex items-center gap-1 text-[11px] font-semibold text-accent hover:underline cursor-pointer"
                        >
                          <ChevronDown className={`h-3 w-3 transition-transform ${quoteOpen ? 'rotate-180' : ''}`} />
                          {quoteOpen ? 'Hide quote' : 'Show quote'}
                        </button>
                        {quoteOpen && (
                          <blockquote className="mt-1 rounded bg-paper/70 border border-line px-2.5 py-1.5 text-[11px] text-slate-300 italic">
                            “{item.quote}”
                          </blockquote>
                        )}
                      </div>
                    )}
                    <div className="flex flex-wrap items-center gap-3 pt-0.5 text-[11px]">
                      {item.links?.official && (
                        <a
                          href={item.links.official}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1 text-accent hover:underline"
                        >
                          Official document
                          <ExternalLink className="h-3 w-3" aria-hidden="true" />
                        </a>
                      )}
                      {item.links?.search && (
                        <a
                          href={item.links.search}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1 text-slate-300 hover:text-ink-900 hover:underline"
                        >
                          Search online
                          <ExternalLink className="h-3 w-3" aria-hidden="true" />
                        </a>
                      )}
                      {isAdmin && item.rule_id && (
                        <Link
                          to={`/admin/regulations?q=${encodeURIComponent(item.rule_id)}${report.authority ? `&authority=${encodeURIComponent(report.authority)}` : ''}`}
                          className="text-[#C6F35E] font-semibold hover:underline"
                        >
                          Open in admin console
                        </Link>
                      )}
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {warnings.length > 0 && (
        <div className="rounded-xl border border-amber-500/35 bg-amber-500/10 px-3.5 py-2.5 space-y-1 text-xs text-amber-200">
          {warnings.map((w, i) => (
            <p key={i} className="flex items-start gap-2">
              <AlertTriangle className="h-3.5 w-3.5 mt-0.5 shrink-0 text-amber-400" aria-hidden="true" />
              <span>{w}</span>
            </p>
          ))}
        </div>
      )}
    </div>
  );
};

export default RulesAppliedPanel;
