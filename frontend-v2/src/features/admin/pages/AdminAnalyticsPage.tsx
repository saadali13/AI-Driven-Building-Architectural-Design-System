import React, { useState } from 'react';
import { Download } from 'lucide-react';
import { Button, Card, Tabs } from '../../../design-system';
import { adminApi } from '../adminApi';
import { useAdminQuery, useUrlQueryState } from '../useAdminQuery';
import { RequireScope } from '../scopes';
import { AdminPageHeader } from '../components/AdminPageHeader';
import { AdminStateGate } from '../components/NotEnabledState';
import { KpiCard } from '../components/KpiCard';
import { FunnelChart, LineChart, StackedBarChart } from '../components/AdminCharts';
import { formatNumber } from '../components/formatters';

const DEFAULT_PARAMS = { tab: 'overview', compare: '1' };

function downloadChartCsv(filename: string, headers: string[], rows: Array<Array<string | number>>) {
  const csv = [headers.join(','), ...rows.map((r) => r.map((v) => `"${String(v).replace(/"/g, '""')}"`).join(','))].join('\n');
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

const AdminAnalyticsContent: React.FC = () => {
  const { values, setValues } = useUrlQueryState(DEFAULT_PARAMS);
  const [customFrom, setCustomFrom] = useState('');
  const [customTo, setCustomTo] = useState('');

  const rangeParams = {
    from: customFrom || undefined,
    to: customTo || undefined,
    compare: values.compare === '1' ? 1 : 0,
  };

  const overviewQuery = useAdminQuery(
    () => adminApi.getAnalyticsOverview(rangeParams),
    '/api/admin/analytics/overview',
    [values.tab, values.compare, customFrom, customTo]
  );
  const funnelQuery = useAdminQuery(
    () => adminApi.getAnalyticsFunnel({ from: customFrom || undefined, to: customTo || undefined }),
    '/api/admin/analytics/funnel',
    [values.tab, customFrom, customTo]
  );
  const qualityQuery = useAdminQuery(
    () => adminApi.getAnalyticsQuality({ from: customFrom || undefined, to: customTo || undefined }),
    '/api/admin/analytics/quality',
    [values.tab, customFrom, customTo]
  );
  const engagementQuery = useAdminQuery(
    () => adminApi.getAnalyticsEngagement({ from: customFrom || undefined, to: customTo || undefined }),
    '/api/admin/analytics/engagement',
    [values.tab, customFrom, customTo]
  );
  const aiQuery = useAdminQuery(
    () => adminApi.getAnalyticsAi({ from: customFrom || undefined, to: customTo || undefined }),
    '/api/admin/analytics/ai',
    [values.tab, customFrom, customTo]
  );

  return (
    <div className="space-y-6 max-w-[1440px] mx-auto animate-fade-rise">
      <AdminPageHeader
        title="Analytics"
        purpose="Aggregated platform usage, design funnel, quality metrics, retention, and AI telemetry."
        breadcrumbs={[{ label: 'Admin', to: '/admin' }, { label: 'Analytics' }]}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <label className="inline-flex items-center gap-1.5 text-xs text-ink-700 cursor-pointer">
              <input
                type="checkbox"
                checked={values.compare === '1'}
                onChange={(e) => setValues({ compare: e.target.checked ? '1' : '0' })}
              />
              Compare to previous period
            </label>
            <input
              type="date"
              value={customFrom}
              onChange={(e) => setCustomFrom(e.target.value)}
              aria-label="From date"
              className="h-8 px-2 rounded-[6px] border border-[var(--border)] text-xs bg-white"
            />
            <input
              type="date"
              value={customTo}
              onChange={(e) => setCustomTo(e.target.value)}
              aria-label="To date"
              className="h-8 px-2 rounded-[6px] border border-[var(--border)] text-xs bg-white"
            />
          </div>
        }
      />

      <Tabs
        activeId={values.tab}
        onChange={(tab) => setValues({ tab })}
        items={[
          { id: 'overview', label: 'Overview' },
          { id: 'funnel', label: 'Design Funnel' },
          { id: 'quality', label: 'Design Quality' },
          { id: 'engagement', label: 'Engagement' },
          { id: 'ai', label: 'AI Usage' },
        ]}
      />

      {values.tab === 'overview' && (
        <AdminStateGate query={overviewQuery} skeletonRows={3}>
          {(ov: any) => {
            const cur = ov.current || {};
            const au = ov.active_users || {};
            const series = Array.isArray(ov.series) ? ov.series : [];
            return (
              <div className="space-y-5">
                <div className="grid grid-cols-2 md:grid-cols-4 xl:grid-cols-7 gap-3">
                  <KpiCard label="DAU" value={au.dau ?? null} />
                  <KpiCard label="WAU" value={au.wau ?? null} />
                  <KpiCard label="MAU" value={au.mau ?? null} />
                  <KpiCard label="Signups" value={cur.signups ?? null} />
                  <KpiCard label="Designs" value={cur.designs ?? null} />
                  <KpiCard label="Pass Rate" value={cur.pass_rate ?? null} suffix="%" decimals={1} />
                  <KpiCard label="Avg Time" value={cur.avg_seconds ?? null} suffix="s" decimals={1} />
                </div>

                <Card padding="lg" className="rounded-[12px] bg-white space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <h2 className="text-sm font-bold text-ink-900">Daily Activity Trend</h2>
                    <Button
                      variant="secondary"
                      size="sm"
                      leftIcon={<Download className="h-3.5 w-3.5" />}
                      onClick={() =>
                        downloadChartCsv(
                          'analytics-overview.csv',
                          ['day', 'designs', 'pass', 'signups'],
                          series.map((r: any) => [r.day, r.designs, r.pass, r.signups])
                        )
                      }
                    >
                      Download CSV
                    </Button>
                  </div>
                  <LineChart
                    labels={series.map((d: any) => String(d.day).slice(5))}
                    series={[
                      { name: 'Designs', color: '#0F766E', values: series.map((d: any) => Number(d.designs || 0)) },
                      { name: 'PASS', color: '#15803D', values: series.map((d: any) => Number(d.pass || 0)) },
                      { name: 'Signups', color: '#B45309', values: series.map((d: any) => Number(d.signups || 0)) },
                    ]}
                  />
                </Card>
              </div>
            );
          }}
        </AdminStateGate>
      )}

      {values.tab === 'funnel' && (
        <AdminStateGate query={funnelQuery} skeletonRows={3}>
          {(fn: any) => {
            const steps = Array.isArray(fn.steps) ? fn.steps : [];
            return (
              <Card padding="lg" className="rounded-[12px] bg-white space-y-4">
                <div className="flex items-center justify-between gap-2">
                  <div>
                    <h2 className="text-sm font-bold text-ink-900">Signup to Edit Funnel</h2>
                    {fn.note && <p className="text-[11px] text-[var(--text-2)]">{fn.note}</p>}
                  </div>
                  <Button
                    variant="secondary"
                    size="sm"
                    leftIcon={<Download className="h-3.5 w-3.5" />}
                    onClick={() =>
                      downloadChartCsv(
                        'analytics-funnel.csv',
                        ['step', 'users', 'drop_off_pct'],
                        steps.map((s: any) => [s.step || s.label, s.users ?? s.count ?? 0, s.drop_off_pct ?? ''])
                      )
                    }
                  >
                    Download CSV
                  </Button>
                </div>
                <FunnelChart
                  steps={steps.map((s: any) => ({
                    label: String(s.step || s.label),
                    count: Number(s.users ?? s.count ?? 0),
                  }))}
                />
              </Card>
            );
          }}
        </AdminStateGate>
      )}

      {values.tab === 'quality' && (
        <AdminStateGate query={qualityQuery} skeletonRows={3}>
          {(q: any) => {
            const totals = q.totals || {};
            const perDay = Array.isArray(q.per_day) ? q.per_day : [];
            return (
              <div className="space-y-5">
                <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                  <KpiCard label="Total Versions" value={totals.versions ?? null} />
                  <KpiCard label="PASS Versions" value={totals.pass ?? null} tone="success" />
                  <KpiCard label="Failed Jobs" value={totals.failed_jobs ?? null} tone="danger" />
                  <KpiCard label="Consistency Failures" value={q.consistency_failures ?? null} tone="warning" />
                </div>

                {perDay.length > 0 && (
                  <Card padding="lg" className="rounded-[12px] bg-white space-y-3">
                    <div className="flex items-center justify-between">
                      <h2 className="text-sm font-bold text-ink-900">Daily Outcomes (PASS / Other / Failed Jobs)</h2>
                      <Button
                        variant="secondary"
                        size="sm"
                        leftIcon={<Download className="h-3.5 w-3.5" />}
                        onClick={() =>
                          downloadChartCsv(
                            'analytics-quality.csv',
                            ['day', 'pass', 'other', 'failed_jobs'],
                            perDay.map((d: any) => [d.day, d.pass ?? 0, d.other ?? 0, d.failed_jobs ?? 0])
                          )
                        }
                      >
                        Download CSV
                      </Button>
                    </div>
                    <StackedBarChart
                      items={perDay.map((d: any) => ({
                        label: d.day,
                        segments: [
                          { name: 'PASS', value: Number(d.pass || 0), color: '#15803D' },
                          { name: 'Other', value: Number(d.other || 0), color: '#B45309' },
                          { name: 'Failed', value: Number(d.failed_jobs || 0), color: '#B91C1C' },
                        ],
                      }))}
                    />
                  </Card>
                )}

                {Array.isArray(q.top_refusals) && q.top_refusals.length > 0 && (
                  <Card padding="lg" className="rounded-[12px] bg-white space-y-2">
                    <h2 className="text-sm font-bold text-ink-900">Top Refusal Reasons</h2>
                    <div className="divide-y divide-[var(--border)] text-xs">
                      {q.top_refusals.slice(0, 10).map((r: any, i: number) => (
                        <div key={i} className="py-2 flex justify-between gap-2">
                          <span className="text-ink-900">{r.reason}</span>
                          <span className="font-mono font-semibold">{formatNumber(r.count)}</span>
                        </div>
                      ))}
                    </div>
                  </Card>
                )}
              </div>
            );
          }}
        </AdminStateGate>
      )}

      {values.tab === 'engagement' && (
        <AdminStateGate query={engagementQuery} skeletonRows={3}>
          {(eng: any) => (
            <div className="space-y-5">
              <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
                <KpiCard label="Designs / Active User" value={eng.designs_per_active_user ?? null} decimals={2} />
                <KpiCard label="Versions / Project" value={eng.versions_per_project ?? null} decimals={2} />
                <KpiCard label="Retention Cohorts" value={Array.isArray(eng.retention) ? eng.retention.length : 0} />
              </div>
              {Array.isArray(eng.retention) && eng.retention.length > 0 && (
                <Card padding="lg" className="rounded-[12px] bg-white space-y-3 overflow-x-auto">
                  <h2 className="text-sm font-bold text-ink-900">Weekly Retention Cohorts</h2>
                  <table className="w-full text-xs">
                    <thead className="border-b border-[var(--border)] text-[var(--text-2)]">
                      <tr>
                        <th className="py-2 text-left">Cohort</th>
                        <th className="py-2 text-right">Users</th>
                        {(eng.retention[0]?.active_by_week || []).map((_: any, i: number) => (
                          <th key={i} className="py-2 text-right font-mono">W{i}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[var(--border)]">
                      {eng.retention.map((c: any) => (
                        <tr key={c.cohort}>
                          <td className="py-2 font-mono text-ink-900">{c.cohort}</td>
                          <td className="py-2 text-right font-mono">{c.users}</td>
                          {(c.active_by_week || []).map((cnt: number, i: number) => (
                            <td key={i} className="py-2 text-right font-mono">{cnt}</td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </Card>
              )}
              {eng.note && <p className="text-[11px] text-[var(--text-2)]">{eng.note}</p>}
            </div>
          )}
        </AdminStateGate>
      )}

      {values.tab === 'ai' && (
        <AdminStateGate query={aiQuery} skeletonRows={3}>
          {(ai: any) => {
            const perDay = Array.isArray(ai.per_day) ? ai.per_day : [];
            const errPct = typeof ai.error_rate === 'number' ? ai.error_rate * 100 : null;
            return (
              <div className="space-y-5">
                <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
                  <KpiCard label="LLM Calls" value={ai.calls ?? null} />
                  <KpiCard label="Error Rate" value={errPct} suffix="%" decimals={1} tone="warning" />
                  <KpiCard label="Avg Latency" value={ai.avg_latency_ms ?? null} suffix=" ms" />
                  <KpiCard label="Avg Tokens" value={ai.avg_tokens ?? null} />
                  <KpiCard label="Estimated Cost" value={ai.estimated_cost ?? null} sublabel="Estimate only" />
                </div>

                {perDay.length > 0 && (
                  <Card padding="lg" className="rounded-[12px] bg-white space-y-3">
                    <div className="flex items-center justify-between">
                      <h2 className="text-sm font-bold text-ink-900">LLM Calls & Errors per Day</h2>
                      <Button
                        variant="secondary"
                        size="sm"
                        leftIcon={<Download className="h-3.5 w-3.5" />}
                        onClick={() =>
                          downloadChartCsv(
                            'analytics-ai.csv',
                            ['day', 'calls', 'errors'],
                            perDay.map((d: any) => [d.day, d.calls ?? 0, d.errors ?? 0])
                          )
                        }
                      >
                        Download CSV
                      </Button>
                    </div>
                    <LineChart
                      labels={perDay.map((d: any) => String(d.day).slice(5))}
                      series={[
                        { name: 'Calls', color: '#0F766E', values: perDay.map((d: any) => Number(d.calls || 0)) },
                        { name: 'Errors', color: '#B91C1C', values: perDay.map((d: any) => Number(d.errors || 0)) },
                      ]}
                    />
                  </Card>
                )}

                <div className="grid md:grid-cols-2 gap-4">
                  {Array.isArray(ai.by_model) && (
                    <Card padding="lg" className="rounded-[12px] bg-white space-y-2">
                      <h3 className="text-sm font-bold text-ink-900">Calls by Model</h3>
                      <div className="divide-y divide-[var(--border)] text-xs">
                        {ai.by_model.map((m: any) => (
                          <div key={m.model} className="py-1.5 flex justify-between">
                            <span className="font-mono text-ink-900">{m.model}</span>
                            <span className="font-mono font-semibold">{formatNumber(m.calls)}</span>
                          </div>
                        ))}
                      </div>
                    </Card>
                  )}
                  {Array.isArray(ai.by_purpose) && (
                    <Card padding="lg" className="rounded-[12px] bg-white space-y-2">
                      <h3 className="text-sm font-bold text-ink-900">Calls by Purpose</h3>
                      <div className="divide-y divide-[var(--border)] text-xs">
                        {ai.by_purpose.map((p: any) => (
                          <div key={p.purpose} className="py-1.5 flex justify-between">
                            <span className="capitalize text-ink-900">{p.purpose}</span>
                            <span className="font-mono font-semibold">{formatNumber(p.calls)}</span>
                          </div>
                        ))}
                      </div>
                    </Card>
                  )}
                </div>
              </div>
            );
          }}
        </AdminStateGate>
      )}
    </div>
  );
};

export const AdminAnalyticsPage: React.FC = () => (
  <RequireScope scope="analyst">
    <AdminAnalyticsContent />
  </RequireScope>
);
