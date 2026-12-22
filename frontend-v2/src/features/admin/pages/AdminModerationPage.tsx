import React, { useState } from 'react';
import { Button, Card, Tabs, Toast } from '../../../design-system';
import { adminApi } from '../adminApi';
import { useAdminQuery, useUrlQueryState } from '../useAdminQuery';
import { RequireScope } from '../scopes';
import { AdminPageHeader } from '../components/AdminPageHeader';
import { AdminStateGate } from '../components/NotEnabledState';
import { DataTable, type DataTableColumn } from '../components/DataTable';
import { StatusBadge } from '../components/StatusBadge';
import { DetailDrawer } from '../components/DetailDrawer';
import { ConfirmActionModal } from '../components/ConfirmActionModal';
import { formatKarachiTime } from '../components/formatters';

const AdminModerationContent: React.FC = () => {
  const { values, setValues } = useUrlQueryState({ tab: 'cases', status: 'open', type: '', page: '1' });
  const pageNum = Math.max(1, Number(values.page) || 1);

  const casesQuery = useAdminQuery(
    () =>
      adminApi.getModerationCases({
        status: values.status,
        type: values.type || undefined,
        page: pageNum,
        page_size: 25,
      }),
    '/api/admin/moderation/cases',
    [values.tab, values.status, values.type, pageNum]
  );
  const rulesQuery = useAdminQuery(() => adminApi.getModerationRules(), '/api/admin/moderation/rules', [values.tab]);

  const [detail, setDetail] = useState<Record<string, any> | null>(null);
  const [decide, setDecide] = useState<'dismiss' | 'hide' | 'warn' | 'suspend' | 'escalate' | null>(null);
  const [decisionMessage, setDecisionMessage] = useState('');
  const [suspendDuration, setSuspendDuration] = useState('7d');

  const [keywordsDraft, setKeywordsDraft] = useState<string | null>(null);
  const [blockLinksDraft, setBlockLinksDraft] = useState<boolean | null>(null);
  const [flagPhonesDraft, setFlagPhonesDraft] = useState<boolean | null>(null);
  const [saveRulesOpen, setSaveRulesOpen] = useState(false);
  const [testText, setTestText] = useState('');
  const [testFlags, setTestFlags] = useState<unknown>(null);

  const [toast, setToast] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);

  const openCase = async (row: Record<string, any>) => {
    try {
      const full = await adminApi.getModerationCase(row.id);
      setDetail(full);
    } catch {
      setDetail(row);
    }
  };

  const runRuleTest = async () => {
    if (!testText.trim()) return;
    try {
      const res = await adminApi.getModerationRules(testText.trim());
      setTestFlags(res.test);
    } catch (err: any) {
      setToast({ type: 'error', msg: err?.message || 'Test failed.' });
    }
  };

  const columns: DataTableColumn<Record<string, any>>[] = [
    { key: 'category', header: 'Reason', render: (c) => <span className="font-semibold text-ink-900">{String(c.category || c.reason)}</span> },
    { key: 'status', header: 'Status', render: (c) => <StatusBadge status={String(c.status || 'open')} /> },
    { key: 'created_at', header: 'Reported (PKT)', render: (c) => <span className="font-mono text-xs">{formatKarachiTime(c.created_at)}</span> },
  ];

  return (
    <div className="space-y-6 max-w-[1440px] mx-auto animate-fade-rise">
      {toast && <Toast tone={toast.type === 'error' ? 'danger' : 'success'} title={toast.msg} onDismiss={() => setToast(null)} />}

      <AdminPageHeader
        title="Communication Moderation"
        purpose="Act on reported messages and reviews only (private chats are never browsable)."
        breadcrumbs={[{ label: 'Admin', to: '/admin' }, { label: 'Communication Moderation' }]}
      />

      <Tabs
        activeId={values.tab}
        onChange={(tab) => setValues({ tab, page: '1' })}
        items={[
          { id: 'cases', label: 'Reported Cases' },
          { id: 'rules', label: 'Keyword & Link Rules' },
        ]}
      />

      {values.tab === 'cases' && (
        <div className="space-y-4">
          <div className="flex flex-wrap gap-2">
            <select
              value={values.status}
              onChange={(e) => setValues({ status: e.target.value, page: '1' })}
              className="h-9 px-3 rounded-[8px] border border-[var(--border)] text-xs bg-white"
            >
              <option value="open">Open cases</option>
              <option value="closed">Closed cases</option>
            </select>
          </div>
          <AdminStateGate query={casesQuery} skeletonRows={4}>
            {(data) => (
              <DataTable
                columns={columns}
                rows={data.items}
                rowKey={(c) => String(c.id)}
                page={data.page}
                pageSize={data.page_size}
                total={data.total}
                onPageChange={(p) => setValues({ page: String(p) }, false)}
                onRowClick={(c) => void openCase(c)}
                emptyText="No reported messages in queue."
              />
            )}
          </AdminStateGate>
        </div>
      )}

      {values.tab === 'rules' && (
        <AdminStateGate query={rulesQuery} skeletonRows={2}>
          {(rules) => {
            const kwText = keywordsDraft ?? (rules.keywords || []).join(', ');
            const blk = blockLinksDraft ?? Boolean(rules.block_links);
            const flg = flagPhonesDraft ?? Boolean(rules.flag_phone_numbers);
            return (
              <div className="grid lg:grid-cols-2 gap-5">
                <Card padding="lg" className="rounded-[12px] bg-white space-y-4 text-xs">
                  <h2 className="text-sm font-bold text-ink-900">Auto-Flag Rules</h2>
                  <div className="space-y-1">
                    <label className="font-semibold text-ink-900">Blocked Keywords (comma-separated)</label>
                    <textarea
                      rows={3}
                      value={kwText}
                      onChange={(e) => setKeywordsDraft(e.target.value)}
                      className="w-full p-2.5 rounded-[8px] border border-[var(--border)] font-mono text-xs"
                    />
                  </div>
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={blk}
                      onChange={(e) => setBlockLinksDraft(e.target.checked)}
                    />
                    Block external links
                  </label>
                  <label className="flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={flg}
                      onChange={(e) => setFlagPhonesDraft(e.target.checked)}
                    />
                    Flag phone numbers
                  </label>
                  <Button variant="primary" size="sm" onClick={() => setSaveRulesOpen(true)}>
                    Save Rules
                  </Button>
                </Card>

                <Card padding="lg" className="rounded-[12px] bg-white space-y-3 text-xs">
                  <h2 className="text-sm font-bold text-ink-900">Test Message Against Rules</h2>
                  <textarea
                    rows={3}
                    value={testText}
                    onChange={(e) => setTestText(e.target.value)}
                    placeholder="Type a sample message to see what flags trigger..."
                    className="w-full p-2.5 rounded-[8px] border border-[var(--border)]"
                  />
                  <Button variant="secondary" size="sm" onClick={() => void runRuleTest()}>
                    Run Test
                  </Button>
                  {testFlags !== null && (
                    <pre className="p-2.5 rounded-[8px] bg-[#FAF8F5] border border-[var(--border)] font-mono text-[11px] overflow-x-auto">
                      {JSON.stringify(testFlags, null, 2)}
                    </pre>
                  )}
                </Card>
              </div>
            );
          }}
        </AdminStateGate>
      )}

      <DetailDrawer
        open={!!detail}
        onClose={() => setDetail(null)}
        title={`Moderation Case #${detail?.id || ''}`}
        subtitle="Opening case context is recorded in the audit log."
      >
        {detail && (
          <div className="space-y-4 text-xs">
            <Card padding="md" className="rounded-[8px] bg-[#FAF8F5] space-y-2">
              <p className="font-bold text-ink-900">Context</p>
              {Array.isArray(detail.context) && detail.context.length > 0 ? (
                <div className="space-y-1.5">
                  {detail.context.map((m: any, i: number) => (
                    <div
                      key={i}
                      className={`p-2 rounded-[6px] border ${
                        m.reported ? 'bg-rose-50 border-rose-200' : 'bg-white border-[var(--border)]'
                      }`}
                    >
                      <p className="font-mono text-[10px] text-[var(--text-2)]">
                        {m.sender_label || m.sender_id} {m.reported ? '(REPORTED)' : ''}
                      </p>
                      <p className="text-ink-900">{String(m.text || m.content || '')}</p>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-ink-900">{String(detail.content || detail.message || '—')}</p>
              )}
            </Card>
            <div className="flex flex-wrap gap-2">
              <Button variant="secondary" size="sm" onClick={() => setDecide('dismiss')}>Dismiss</Button>
              <Button variant="danger" size="sm" onClick={() => setDecide('hide')}>Hide Message</Button>
              <Button variant="secondary" size="sm" onClick={() => setDecide('warn')}>Warn User</Button>
              <Button variant="danger" size="sm" onClick={() => setDecide('suspend')}>Suspend User</Button>
              <Button variant="secondary" size="sm" onClick={() => setDecide('escalate')}>Escalate to Disputes</Button>
            </div>
          </div>
        )}
      </DetailDrawer>

      <ConfirmActionModal
        open={decide !== null}
        onClose={() => setDecide(null)}
        title={`Moderation action: ${decide || ''}`}
        description="Provide an audit reason."
        confirmLabel="Apply Decision"
        destructive={decide === 'hide' || decide === 'suspend'}
        extraContent={
          (decide === 'warn' || decide === 'suspend') && (
            <div className="space-y-2 text-xs">
              {decide === 'suspend' && (
                <select
                  value={suspendDuration}
                  onChange={(e) => setSuspendDuration(e.target.value)}
                  className="w-full h-9 px-2.5 rounded-[6px] border border-[var(--border)] bg-white"
                >
                  <option value="24h">24 hours</option>
                  <option value="7d">7 days</option>
                  <option value="30d">30 days</option>
                </select>
              )}
              <textarea
                rows={2}
                value={decisionMessage}
                onChange={(e) => setDecisionMessage(e.target.value)}
                placeholder="Warning / notice message..."
                className="w-full p-2 rounded-[6px] border border-[var(--border)]"
              />
            </div>
          )
        }
        onConfirm={async (reason) => {
          if (!detail?.id || !decide) return;
          await adminApi.decideModerationCase({
            id: detail.id,
            decision: decide,
            message: decisionMessage || undefined,
            duration: decide === 'suspend' ? suspendDuration : undefined,
            reason,
          });
          setToast({ type: 'success', msg: `Case ${decide} applied.` });
          setDetail(null);
          await casesQuery.refetch();
        }}
      />

      <ConfirmActionModal
        open={saveRulesOpen}
        onClose={() => setSaveRulesOpen(false)}
        title="Save moderation rules"
        description="Updates blocked keywords and link/phone auto-flagging rules."
        confirmLabel="Save Rules"
        onConfirm={async (reason) => {
          const rules = rulesQuery.data;
          const kws = (keywordsDraft ?? (rules?.keywords || []).join(', '))
            .split(',')
            .map((s) => s.trim())
            .filter(Boolean);
          await adminApi.saveModerationRules({
            keywords: kws,
            link_rules: {
              block_links: blockLinksDraft ?? Boolean(rules?.block_links),
              flag_phone_numbers: flagPhonesDraft ?? Boolean(rules?.flag_phone_numbers),
            },
            reason,
          });
          setKeywordsDraft(null);
          setBlockLinksDraft(null);
          setFlagPhonesDraft(null);
          setToast({ type: 'success', msg: 'Moderation rules updated.' });
          await rulesQuery.refetch();
        }}
      />
    </div>
  );
};

export const AdminModerationPage: React.FC = () => (
  <RequireScope scope="moderator">
    <AdminModerationContent />
  </RequireScope>
);
