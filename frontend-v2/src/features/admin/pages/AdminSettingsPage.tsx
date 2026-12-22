import React, { useState } from 'react';
import { Save } from 'lucide-react';
import { Button, Card, Toast } from '../../../design-system';
import { adminApi, type SettingField } from '../adminApi';
import { useAdminQuery } from '../useAdminQuery';
import { RequireScope } from '../scopes';
import { AdminPageHeader } from '../components/AdminPageHeader';
import { AdminStateGate } from '../components/NotEnabledState';
import { ConfirmActionModal } from '../components/ConfirmActionModal';
import { DiffView } from '../components/DiffView';
import { formatDuration, formatNumber } from '../components/formatters';

type SectionKey = 'platform' | 'security' | 'features' | 'branding';

const SECTION_TITLES: Record<SectionKey, { title: string; subtitle: string }> = {
  platform: { title: 'Platform', subtitle: 'Maintenance mode, signups, and daily design limits.' },
  security: { title: 'Security', subtitle: 'Session lifetime and password rules.' },
  features: { title: 'Feature Flags', subtitle: 'Toggle platform modules.' },
  branding: { title: 'Branding & Announcement', subtitle: 'Site identity, support email, and announcement banner.' },
};

const AdminSettingsContent: React.FC = () => {
  const query = useAdminQuery(() => adminApi.getSettings(), '/api/admin/settings', []);
  const [draftValues, setDraftValues] = useState<Record<string, unknown>>({});
  const [confirmSave, setConfirmSave] = useState<{ section: SectionKey; fields: SettingField[] } | null>(null);
  const [toast, setToast] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);

  const getVal = (field: SettingField) =>
    field.key in draftValues ? draftValues[field.key] : field.value;

  const setVal = (key: string, val: unknown) =>
    setDraftValues((prev) => ({ ...prev, [key]: val }));

  const computeSectionDiff = (fields: SettingField[]) => {
    const diff: Record<string, { old: unknown; new: unknown }> = {};
    for (const f of fields) {
      const next = getVal(f);
      if (JSON.stringify(f.value) !== JSON.stringify(next)) {
        diff[f.key] = { old: f.value, new: next };
      }
    }
    return diff;
  };

  const computeSectionChanges = (fields: SettingField[]) => {
    const changes: Record<string, unknown> = {};
    for (const f of fields) {
      const next = getVal(f);
      if (JSON.stringify(f.value) !== JSON.stringify(next)) {
        changes[f.key] = next;
      }
    }
    return changes;
  };

  return (
    <div className="space-y-6 max-w-[1440px] mx-auto animate-fade-rise">
      {toast && <Toast tone={toast.type === 'error' ? 'danger' : 'success'} title={toast.msg} onDismiss={() => setToast(null)} />}

      <AdminPageHeader
        title="System Settings"
        purpose="Configure platform controls, security thresholds, feature flags, and branding."
        breadcrumbs={[{ label: 'Admin', to: '/admin' }, { label: 'System Settings' }]}
      />

      <AdminStateGate query={query} skeletonRows={4}>
        {(sys) => (
          <div className="space-y-6">
            {(['platform', 'security', 'features', 'branding'] as SectionKey[]).map((secKey) => {
              const fields = Array.isArray(sys[secKey]) ? sys[secKey] : [];
              const meta = SECTION_TITLES[secKey];
              const hasChanges = Object.keys(computeSectionDiff(fields)).length > 0;

              return (
                <Card key={secKey} padding="lg" className="rounded-[12px] bg-white space-y-4">
                  <div className="flex items-center justify-between gap-2">
                    <div>
                      <h2 className="text-sm font-bold text-ink-900">{meta.title}</h2>
                      <p className="text-xs text-[var(--text-2)]">{meta.subtitle}</p>
                    </div>
                    <Button
                      variant="primary"
                      size="sm"
                      disabled={!hasChanges || sys.can_edit === false}
                      leftIcon={<Save className="h-3.5 w-3.5" />}
                      onClick={() => setConfirmSave({ section: secKey, fields })}
                    >
                      Save {meta.title}
                    </Button>
                  </div>

                  <div className="grid md:grid-cols-2 gap-4 text-xs">
                    {fields.map((f) => {
                      const val = getVal(f);
                      return (
                        <div key={f.key} className="p-3 rounded-[8px] border border-[var(--border)] bg-[#FAF8F5] space-y-1.5">
                          <div className="flex items-center justify-between gap-2">
                            <label htmlFor={`setting-${f.key}`} className="font-semibold text-ink-900">
                              {f.label}
                            </label>
                            {f.takes_effect && (
                              <span className="text-[10px] font-mono text-[var(--text-2)]">
                                takes effect: {f.takes_effect}
                              </span>
                            )}
                          </div>
                          {f.type === 'bool' ? (
                            <label className="inline-flex items-center gap-2 cursor-pointer">
                              <input
                                id={`setting-${f.key}`}
                                type="checkbox"
                                checked={Boolean(val)}
                                onChange={(e) => setVal(f.key, e.target.checked)}
                              />
                              <span>{val ? 'Enabled' : 'Disabled'}</span>
                            </label>
                          ) : f.type === 'int' ? (
                            <input
                              id={`setting-${f.key}`}
                              type="number"
                              min={f.constraints?.min}
                              max={f.constraints?.max}
                              value={Number(val ?? 0)}
                              onChange={(e) => setVal(f.key, Number(e.target.value))}
                              className="w-full h-9 px-3 rounded-[8px] border border-[var(--border)] bg-white text-xs"
                            />
                          ) : f.type === 'list' && Array.isArray(f.constraints?.choices) ? (
                            <div className="flex flex-wrap gap-3 pt-1">
                              {f.constraints.choices.map((choice) => {
                                const arr = Array.isArray(val) ? val.map(String) : [];
                                const checked = arr.includes(choice);
                                return (
                                  <label key={choice} className="inline-flex items-center gap-1.5 cursor-pointer capitalize">
                                    <input
                                      type="checkbox"
                                      checked={checked}
                                      onChange={(e) => {
                                        const next = e.target.checked
                                          ? [...arr, choice]
                                          : arr.filter((x) => x !== choice);
                                        setVal(f.key, next);
                                      }}
                                    />
                                    {choice}
                                  </label>
                                );
                              })}
                            </div>
                          ) : (
                            <input
                              id={`setting-${f.key}`}
                              type="text"
                              value={String(val ?? '')}
                              onChange={(e) => setVal(f.key, e.target.value)}
                              className="w-full h-9 px-3 rounded-[8px] border border-[var(--border)] bg-white text-xs"
                            />
                          )}
                          {f.help && <p className="text-[11px] text-[var(--text-2)]">{f.help}</p>}
                        </div>
                      );
                    })}
                  </div>
                </Card>
              );
            })}

            {/* Read-only server info */}
            <Card padding="lg" className="rounded-[12px] bg-white space-y-3">
              <h2 className="text-sm font-bold text-ink-900">Server Runtime (Read-Only)</h2>
              <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
                <div className="p-3 rounded-[8px] bg-[#FAF8F5] border border-[var(--border)]">
                  <p className="text-[11px] text-[var(--text-2)]">Database</p>
                  <p className="font-mono font-semibold text-ink-900">
                    {sys.server_info.database || sys.server_info.database_backend || '—'} ·{' '}
                    {sys.server_info.database_ok ? 'Connected' : 'Down'} ({sys.server_info.database_ms} ms)
                  </p>
                </div>
                <div className="p-3 rounded-[8px] bg-[#FAF8F5] border border-[var(--border)]">
                  <p className="text-[11px] text-[var(--text-2)]">RAG Index</p>
                  <p className="font-mono font-semibold text-ink-900">
                    {(sys.server_info as any).rag?.rag_ready
                      ? `BM25 ${formatNumber((sys.server_info as any).rag.bm25_docs || 0)} · Vector ${formatNumber((sys.server_info as any).rag.vector_docs || 0)}`
                      : 'Not built'}
                  </p>
                </div>
                <div className="p-3 rounded-[8px] bg-[#FAF8F5] border border-[var(--border)]">
                  <p className="text-[11px] text-[var(--text-2)]">Max Body / Origin</p>
                  <p className="font-mono font-semibold text-ink-900">
                    {sys.server_info.max_body_mb !== undefined
                      ? `${sys.server_info.max_body_mb} MB · ${sys.server_info.allowed_origin}`
                      : `${formatNumber(sys.server_info.storage_used_mb)} MB`}
                  </p>
                </div>
                <div className="p-3 rounded-[8px] bg-[#FAF8F5] border border-[var(--border)]">
                  <p className="text-[11px] text-[var(--text-2)]">Workers & AI</p>
                  <p className="font-mono font-semibold text-ink-900">
                    {sys.server_info.workers} workers · AI {sys.server_info.ai_model_configured ? 'OK' : 'Off'}
                  </p>
                </div>
                <div className="p-3 rounded-[8px] bg-[#FAF8F5] border border-[var(--border)]">
                  <p className="text-[11px] text-[var(--text-2)]">Uptime</p>
                  <p className="font-mono font-semibold text-ink-900">{formatDuration(sys.server_info.uptime_s)}</p>
                </div>
              </div>
            </Card>
          </div>
        )}
      </AdminStateGate>

      <ConfirmActionModal
        open={!!confirmSave}
        onClose={() => setConfirmSave(null)}
        title={`Save ${confirmSave?.section || ''} settings`}
        description="Review the changes below before applying."
        confirmLabel="Save Settings"
        extraContent={confirmSave ? <DiffView diff={computeSectionDiff(confirmSave.fields)} /> : undefined}
        onConfirm={async (reason) => {
          if (!confirmSave) return;
          const changes = computeSectionChanges(confirmSave.fields);
          const res = await adminApi.saveSettings(confirmSave.section, changes, reason);
          const restartNote =
            res.requires_restart.length > 0
              ? ` Restart required for: ${res.requires_restart.join(', ')}.`
              : ' Applied immediately.';
          setToast({ type: 'success', msg: `Settings saved.${restartNote}` });
          setDraftValues({});
          await query.refetch();
        }}
      />
    </div>
  );
};

export const AdminSettingsPage: React.FC = () => (
  <RequireScope scope="super_admin">
    <AdminSettingsContent />
  </RequireScope>
);
