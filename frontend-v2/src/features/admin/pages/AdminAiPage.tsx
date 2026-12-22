import React, { useState } from 'react';
import { CheckCircle2, Cpu, KeyRound, Play, Sparkles, XCircle } from 'lucide-react';
import { Badge, Button, Card, Toast, Tooltip } from '../../../design-system';
import { adminApi } from '../adminApi';
import { useAdminQuery } from '../useAdminQuery';
import { hasScope, useAdminScopes } from '../scopeUtils';
import { AdminPageHeader } from '../components/AdminPageHeader';
import { AdminStateGate } from '../components/NotEnabledState';
import { KpiCard } from '../components/KpiCard';
import { StatusBadge } from '../components/StatusBadge';
import { ConfirmActionModal } from '../components/ConfirmActionModal';
import { formatKarachiTime, formatRelativeTime } from '../components/formatters';

type ProviderOption = 'auto' | 'gemini' | 'claude';

interface AiStatusInfo {
  provider_setting?: ProviderOption;
  active?: 'claude' | 'gemini' | 'none';
  gemini_configured?: boolean;
  claude_configured?: boolean;
  claude_models?: {
    strong?: string;
    fast?: string;
  };
}

interface TestConnectionResult {
  ok: boolean;
  latency_ms?: number;
  model?: string;
  error?: string;
}

function detectKeyType(raw: string): { kind: 'claude' | 'gemini' | 'unknown' | null; label: string } {
  const trimmed = raw.trim();
  if (!trimmed) return { kind: null, label: '' };
  if (trimmed.startsWith('sk-ant-')) {
    return { kind: 'claude', label: 'Detected: Anthropic Claude key (sk-ant-…)' };
  }
  if (trimmed.startsWith('AIza')) {
    return { kind: 'gemini', label: 'Detected: Google Gemini key (AIza…)' };
  }
  return { kind: 'unknown', label: 'Unrecognized prefix (expected sk-ant-… or AIza…)' };
}

const PROVIDER_LABELS: Record<ProviderOption, string> = {
  auto: 'Auto',
  gemini: 'Gemini',
  claude: 'Claude',
};

export const AdminAiPage: React.FC = () => {
  const scopes = useAdminScopes();
  const isSuperAdmin = hasScope(scopes, 'super_admin');

  const query = useAdminQuery(() => adminApi.getAiStatus(), '/api/admin/ai', []);

  // Provider switch state
  const [providerDraft, setProviderDraft] = useState<ProviderOption | ''>('');
  const [providerReason, setProviderReason] = useState('');
  const [savingProvider, setSavingProvider] = useState(false);
  const [providerError, setProviderError] = useState<string | null>(null);

  // Unified key replacement state
  const [newKey, setNewKey] = useState('');
  const [keyReason, setKeyReason] = useState('');
  const [savingKey, setSavingKey] = useState(false);
  const [keyError, setKeyError] = useState<string | null>(null);

  // Runtime controls state
  const [profile, setProfile] = useState('');
  const [offlineMode, setOfflineMode] = useState<boolean | null>(null);
  const [dailyCap, setDailyCap] = useState('');
  const [modalOpen, setModalOpen] = useState(false);

  // Connection test state
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState<TestConnectionResult | null>(null);
  const [toast, setToast] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);

  const handleTest = async () => {
    setTesting(true);
    try {
      const res = await adminApi.testAiConnection();
      setTestResult(res);
      const modelText = res.model ? `${res.model} ` : '';
      const latencyText = typeof res.latency_ms === 'number' ? `(${res.latency_ms} ms)` : '';
      setToast({
        type: res.ok ? 'success' : 'error',
        msg: res.ok
          ? `Connection OK — ${modelText}${latencyText}`.trim()
          : res.error || 'Connection test failed.',
      });
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Connection test failed.';
      setTestResult({ ok: false, error: msg });
      setToast({ type: 'error', msg });
    } finally {
      setTesting(false);
    }
  };

  const handleSaveProvider = async (currentSetting: ProviderOption) => {
    const nextProvider = (providerDraft || currentSetting) as ProviderOption;
    const trimmedReason = providerReason.trim();
    if (trimmedReason.length < 5) return;
    setSavingProvider(true);
    setProviderError(null);
    try {
      await adminApi.saveAiSettings({
        ai_provider: nextProvider,
        reason: trimmedReason,
      });
      setProviderReason('');
      setProviderDraft('');
      setToast({ type: 'success', msg: `AI provider set to ${PROVIDER_LABELS[nextProvider]}.` });
      await query.refetch();
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Failed to update AI provider.';
      setProviderError(msg);
      setToast({ type: 'error', msg });
    } finally {
      setSavingProvider(false);
    }
  };

  const handleReplaceKey = async () => {
    const trimmedKey = newKey.trim();
    const trimmedReason = keyReason.trim();
    if (!trimmedKey || trimmedReason.length < 5) return;
    setSavingKey(true);
    setKeyError(null);
    try {
      const res = await adminApi.replaceAiKey(trimmedKey, trimmedReason);
      setNewKey('');
      setKeyReason('');
      setToast({
        type: res.ok ? 'success' : 'error',
        msg: res.ok ? 'API key replaced and verified.' : 'Key check failed; old key kept.',
      });
      await query.refetch();
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Key replacement failed; old key kept.';
      setKeyError(msg);
      setToast({ type: 'error', msg });
    } finally {
      setSavingKey(false);
    }
  };

  return (
    <div className="space-y-6 max-w-[1440px] mx-auto animate-fade-rise">
      {toast && <Toast tone={toast.type === 'error' ? 'danger' : 'success'} title={toast.msg} onDismiss={() => setToast(null)} />}

      <AdminPageHeader
        title="AI Services"
        purpose="Switch AI providers (Auto / Gemini / Claude), manage API keys, and monitor model routing and health."
        breadcrumbs={[{ label: 'Admin', to: '/admin' }, { label: 'AI Services' }]}
        actions={
          <Button
            variant="secondary"
            size="sm"
            loading={testing}
            leftIcon={<Play className="h-3.5 w-3.5" />}
            onClick={() => void handleTest()}
          >
            Test connection
          </Button>
        }
      />

      {testResult && (
        <div
          role="status"
          aria-live="polite"
          className={`flex items-center justify-between gap-3 rounded-[10px] border px-4 py-2.5 text-xs ${
            testResult.ok
              ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
              : 'bg-rose-50 border-rose-200 text-rose-900'
          }`}
        >
          <div className="flex items-center gap-2 font-medium">
            {testResult.ok ? (
              <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" aria-hidden="true" />
            ) : (
              <XCircle className="h-4 w-4 text-rose-600 shrink-0" aria-hidden="true" />
            )}
            {testResult.ok ? (
              <span>
                Connection OK —{' '}
                <strong className="font-mono">{testResult.model || 'active model'}</strong>
                {typeof testResult.latency_ms === 'number' ? ` (${testResult.latency_ms} ms)` : ''}
              </span>
            ) : (
              <span>{testResult.error || 'Connection test failed.'}</span>
            )}
          </div>
          <button
            type="button"
            onClick={() => setTestResult(null)}
            className="text-[11px] underline opacity-75 hover:opacity-100"
          >
            Dismiss
          </button>
        </div>
      )}

      <AdminStateGate query={query} skeletonRows={3}>
        {(aiData: Record<string, unknown>) => {
          const aiInfo = (aiData.ai || {}) as AiStatusInfo;
          const currentSetting = (String(aiData.ai_provider || aiInfo.provider_setting || 'auto').toLowerCase() as ProviderOption);
          const selectedProvider = (providerDraft || currentSetting) as ProviderOption;
          const providersList: ProviderOption[] = Array.isArray(aiData.ai_providers)
            ? (aiData.ai_providers.map((p) => String(p).toLowerCase()) as ProviderOption[])
            : ['auto', 'gemini', 'claude'];

          const geminiConfigured =
            typeof aiInfo.gemini_configured === 'boolean'
              ? aiInfo.gemini_configured
              : Boolean(aiData.key_configured && aiInfo.active === 'gemini');
          const claudeConfigured =
            typeof aiInfo.claude_configured === 'boolean'
              ? aiInfo.claude_configured
              : Boolean(aiData.key_configured && aiInfo.active === 'claude');

          const activeKind = aiInfo.active || (aiData.provider === 'Anthropic Claude' ? 'claude' : aiData.provider === 'Google Gemini' ? 'gemini' : 'none');
          const activeProviderName = String(aiData.provider || (activeKind === 'claude' ? 'Anthropic Claude' : activeKind === 'gemini' ? 'Google Gemini' : 'None'));

          const effProfile = profile || String(aiData.profile || 'free');
          const effOffline = offlineMode !== null ? offlineMode : Boolean(aiData.offline_mode);
          const effCap = dailyCap !== '' ? Number(dailyCap) : Number(aiData.daily_cap ?? 0);
          const stats = (aiData.stats_7d || {}) as {
            calls?: number;
            errors?: number;
            error_rate?: number | null;
            avg_latency_ms?: number | null;
          };
          const errRatePct = typeof stats.error_rate === 'number' ? stats.error_rate * 100 : null;

          const lastErr = aiData.last_error as string | { at?: number; outcome?: string; http_status?: number } | null | undefined;
          const lastErrText =
            typeof lastErr === 'string'
              ? lastErr
              : lastErr
                ? `HTTP ${lastErr.http_status || lastErr.outcome} (${formatRelativeTime(lastErr.at)})`
                : null;

          const modelsByTask = aiData.models_by_task as Record<string, string[]> | undefined;
          const detectedKey = detectKeyType(newKey);
          const providerReasonValid = providerReason.trim().length >= 5 && providerReason.trim().length <= 500;
          const keyReasonValid = keyReason.trim().length >= 5 && keyReason.trim().length <= 500;
          const keyFormatValid = detectedKey.kind === 'claude' || detectedKey.kind === 'gemini';

          const isOptionDisabled = (opt: ProviderOption): boolean => {
            if (!isSuperAdmin) return true;
            if (opt === 'gemini') return !geminiConfigured;
            if (opt === 'claude') return !claudeConfigured;
            return false;
          };

          const missingKeyForOption = (opt: ProviderOption): boolean => {
            if (opt === 'gemini') return !geminiConfigured;
            if (opt === 'claude') return !claudeConfigured;
            return false;
          };

          return (
            <div className="space-y-6">
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3.5">
                <KpiCard label="Calls (7d)" value={stats.calls ?? null} />
                <KpiCard label="Errors (7d)" value={stats.errors ?? null} tone="warning" />
                <KpiCard label="Error Rate (7d)" value={errRatePct} suffix="%" decimals={1} />
                <KpiCard label="Avg Latency" value={stats.avg_latency_ms ?? null} suffix=" ms" />
              </div>

              <div className="grid lg:grid-cols-2 gap-5">
                {/* 1. AI provider card */}
                <Card padding="lg" className="rounded-[12px] bg-white space-y-4 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2 text-sm font-bold text-ink-900">
                      <Sparkles className="h-4 w-4 text-[var(--primary)]" aria-hidden="true" />
                      AI provider
                    </div>
                    <StatusBadge status={activeKind !== 'none' ? 'Active' : 'Failed'} />
                  </div>

                  <div className="space-y-2">
                    <div
                      role="radiogroup"
                      aria-label="AI provider"
                      className="grid grid-cols-3 gap-2"
                    >
                      {providersList.map((opt) => {
                        const missingKey = missingKeyForOption(opt);
                        const disabled = isOptionDisabled(opt);
                        const active = selectedProvider === opt;
                        const btn = (
                          <button
                            key={opt}
                            type="button"
                            role="radio"
                            aria-checked={active}
                            disabled={disabled}
                            onClick={() => {
                              setProviderError(null);
                              setProviderDraft(opt);
                            }}
                            className={`w-full h-9 px-3 rounded-[8px] border text-xs font-semibold transition-colors ${
                              active
                                ? 'bg-[var(--primary)] text-white border-[var(--primary)]'
                                : 'bg-white text-ink-900 border-[var(--border)] hover:bg-[#FAF8F5]'
                            } disabled:opacity-45 disabled:cursor-not-allowed`}
                          >
                            {PROVIDER_LABELS[opt] || opt}
                          </button>
                        );

                        return (
                          <div key={opt} className="flex flex-col gap-1">
                            {missingKey ? (
                              <Tooltip content="Add a key first">
                                <span className="w-full" title="Add a key first">
                                  {btn}
                                </span>
                              </Tooltip>
                            ) : (
                              btn
                            )}
                            {opt === 'claude' && (
                              <p className="text-[11px] leading-snug text-[var(--text-2)]">
                                Claude is billed to your Anthropic account per use.
                              </p>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  </div>

                  <div className="rounded-[8px] border border-[var(--border)] bg-[#FAF8F5] p-3 space-y-1.5">
                    <div className="flex items-center justify-between">
                      <span className="text-[var(--text-2)]">Active provider</span>
                      <span className="font-semibold text-ink-900">{activeProviderName}</span>
                    </div>
                    {activeKind === 'claude' ? (
                      <div className="space-y-1">
                        <p className="font-medium text-ink-900">
                          Claude: Sonnet for design, Haiku for quick tasks
                        </p>
                        {aiInfo.claude_models && (
                          <div className="flex flex-wrap gap-2 text-[11px] font-mono text-[var(--text-2)]">
                            {aiInfo.claude_models.strong && <span>Design: {aiInfo.claude_models.strong}</span>}
                            {aiInfo.claude_models.fast && <span>Quick: {aiInfo.claude_models.fast}</span>}
                          </div>
                        )}
                      </div>
                    ) : activeKind === 'gemini' ? (
                      <div className="space-y-1">
                        <p className="font-medium text-ink-900">
                          Google Gemini ({effProfile} profile)
                        </p>
                        {modelsByTask && Object.entries(modelsByTask).map(([task, models]) => (
                          <div key={task} className="flex justify-between gap-2 text-[11px]">
                            <span className="text-[var(--text-2)]">{task}</span>
                            <span className="font-mono text-ink-900 text-right">{(models || []).join(', ')}</span>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <p className="text-[var(--text-2)]">
                        No AI key is configured. Add a Gemini or Claude key to enable live generation.
                      </p>
                    )}
                  </div>

                  {isSuperAdmin && (
                    <div className="space-y-2 pt-1 border-t border-[var(--border)]">
                      <div className="flex items-center justify-between">
                        <label htmlFor="provider-reason" className="font-semibold text-ink-900">
                          Reason (required)
                        </label>
                        <span className="font-mono text-[11px] text-[var(--text-2)]">
                          {providerReason.trim().length}/500
                        </span>
                      </div>
                      <input
                        id="provider-reason"
                        type="text"
                        maxLength={500}
                        value={providerReason}
                        onChange={(e) => setProviderReason(e.target.value)}
                        placeholder="Why are you changing the AI provider? (min 5 chars)"
                        className="w-full h-9 px-3 rounded-[8px] border border-[var(--border)] bg-white"
                      />
                      {providerError && (
                        <div role="alert" className="p-2 rounded-[6px] bg-rose-50 border border-rose-200 text-rose-800">
                          {providerError}
                        </div>
                      )}
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-[11px] text-[var(--text-2)]">
                          Current setting: <strong className="font-mono">{PROVIDER_LABELS[currentSetting]}</strong>
                        </span>
                        <Button
                          variant="primary"
                          size="sm"
                          loading={savingProvider}
                          disabled={!providerReasonValid || selectedProvider === currentSetting}
                          onClick={() => void handleSaveProvider(currentSetting)}
                        >
                          Save Provider
                        </Button>
                      </div>
                    </div>
                  )}
                </Card>

                {/* 2. Key card */}
                <Card padding="lg" className="rounded-[12px] bg-white space-y-4 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2 text-sm font-bold text-ink-900">
                      <KeyRound className="h-4 w-4 text-[var(--primary)]" aria-hidden="true" />
                      API Keys
                    </div>
                    <Badge tone={geminiConfigured || claudeConfigured ? 'success' : 'warning'}>
                      {geminiConfigured || claudeConfigured ? 'Configured' : 'Missing'}
                    </Badge>
                  </div>

                  <div className="grid sm:grid-cols-2 gap-2.5">
                    <div
                      className={`rounded-[8px] border px-3 py-2.5 flex items-center justify-between ${
                        claudeConfigured
                          ? 'bg-emerald-50/70 border-emerald-200 text-emerald-900'
                          : 'bg-[#FAF8F5] border-[var(--border)] text-[var(--text-2)]'
                      }`}
                    >
                      <span className="font-semibold">
                        {claudeConfigured ? 'Claude key set ✓' : 'Claude key not set'}
                      </span>
                    </div>
                    <div
                      className={`rounded-[8px] border px-3 py-2.5 flex items-center justify-between ${
                        geminiConfigured
                          ? 'bg-emerald-50/70 border-emerald-200 text-emerald-900'
                          : 'bg-[#FAF8F5] border-[var(--border)] text-[var(--text-2)]'
                      }`}
                    >
                      <span className="font-semibold">
                        {geminiConfigured ? 'Gemini key set ✓' : 'Gemini key not set'}
                      </span>
                    </div>
                  </div>

                  <p className="text-[11px] text-[var(--text-2)]">
                    Keys are write-only and never displayed after saving. New keys are tested before replacing the existing key.
                  </p>

                  {isSuperAdmin ? (
                    <div className="space-y-3 pt-1 border-t border-[var(--border)]">
                      <div className="space-y-1">
                        <div className="flex items-center justify-between gap-2">
                          <label htmlFor="replace-ai-key" className="font-semibold text-ink-900">
                            Replace key
                          </label>
                          {detectedKey.label && (
                            <span
                              className={`text-[11px] font-medium ${
                                detectedKey.kind === 'unknown' ? 'text-[var(--warning)]' : 'text-emerald-700'
                              }`}
                            >
                              {detectedKey.label}
                            </span>
                          )}
                        </div>
                        <input
                          id="replace-ai-key"
                          type="password"
                          autoComplete="new-password"
                          value={newKey}
                          onChange={(e) => {
                            setKeyError(null);
                            setNewKey(e.target.value);
                          }}
                          placeholder="Paste Claude (sk-ant-…) or Gemini (AIza…) key"
                          className="w-full h-9 px-3 rounded-[8px] border border-[var(--border)] bg-white font-mono"
                        />
                      </div>

                      <div className="space-y-1">
                        <div className="flex items-center justify-between">
                          <label htmlFor="replace-key-reason" className="font-semibold text-ink-900">
                            Reason (required)
                          </label>
                          <span className="font-mono text-[11px] text-[var(--text-2)]">
                            {keyReason.trim().length}/500
                          </span>
                        </div>
                        <input
                          id="replace-key-reason"
                          type="text"
                          maxLength={500}
                          value={keyReason}
                          onChange={(e) => setKeyReason(e.target.value)}
                          placeholder="Audit reason for key replacement (min 5 chars)"
                          className="w-full h-9 px-3 rounded-[8px] border border-[var(--border)] bg-white"
                        />
                      </div>

                      {keyError && (
                        <div role="alert" className="p-2 rounded-[6px] bg-rose-50 border border-rose-200 text-rose-800">
                          {keyError}
                        </div>
                      )}

                      <div className="flex justify-end">
                        <Button
                          variant="danger"
                          size="sm"
                          loading={savingKey}
                          disabled={!keyFormatValid || !keyReasonValid}
                          leftIcon={<KeyRound className="h-3.5 w-3.5" />}
                          onClick={() => void handleReplaceKey()}
                        >
                          Validate &amp; Replace Key
                        </Button>
                      </div>
                    </div>
                  ) : (
                    <p className="text-[var(--text-2)]">
                      Read-only. Super Admin permission is required to add or replace API keys.
                    </p>
                  )}
                </Card>
              </div>

              <div className="grid lg:grid-cols-2 gap-5">
                <Card padding="lg" className="rounded-[12px] bg-white space-y-3 text-xs">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2 text-sm font-bold text-ink-900">
                      <Cpu className="h-4 w-4 text-[var(--primary)]" aria-hidden="true" />
                      Provider Status ({activeProviderName})
                    </div>
                    <StatusBadge status={aiData.key_configured ? 'Active' : 'Failed'} />
                  </div>
                  <dl className="space-y-1.5">
                    <div className="flex justify-between">
                      <dt className="text-[var(--text-2)]">Active key configured</dt>
                      <dd className="font-mono font-semibold">{aiData.key_configured ? 'Yes (hidden)' : 'No'}</dd>
                    </div>
                    <div className="flex justify-between">
                      <dt className="text-[var(--text-2)]">Last success</dt>
                      <dd title={formatKarachiTime(aiData.last_ok_at as number | null | undefined)}>
                        {formatRelativeTime(aiData.last_ok_at as number | null | undefined)}
                      </dd>
                    </div>
                    <div className="flex justify-between">
                      <dt className="text-[var(--text-2)]">Offline mode</dt>
                      <dd className="font-mono">{effOffline ? 'ON (deterministic fallback)' : 'OFF'}</dd>
                    </div>
                  </dl>
                  {lastErrText && (
                    <div className="p-2.5 rounded-[8px] bg-rose-50 border border-rose-200 text-rose-800 break-words">
                      Last error: {lastErrText}
                    </div>
                  )}

                  {modelsByTask && (
                    <div className="pt-2 border-t border-[var(--border)] space-y-1.5">
                      <p className="font-semibold text-ink-900">Gemini Models by Task (Read-Only)</p>
                      {Object.entries(modelsByTask).map(([task, models]) => (
                        <div key={task} className="flex justify-between gap-2">
                          <span className="text-[var(--text-2)]">{task}</span>
                          <span className="font-mono text-ink-900 text-right">{(models || []).join(', ')}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </Card>

                <Card padding="lg" className="rounded-[12px] bg-white space-y-4 text-xs">
                  <h2 className="text-sm font-bold text-ink-900">Runtime Controls</h2>
                  {!isSuperAdmin && (
                    <p className="text-[var(--text-2)]">Read-only. Super Admin permission is required to modify AI settings.</p>
                  )}
                  <div className="grid sm:grid-cols-2 gap-3">
                    <div className="space-y-1">
                      <label htmlFor="ai-model-profile" className="font-semibold text-ink-900">
                        Model Profile
                      </label>
                      <select
                        id="ai-model-profile"
                        disabled={!isSuperAdmin}
                        value={effProfile}
                        onChange={(e) => setProfile(e.target.value)}
                        className="w-full h-9 px-3 rounded-[8px] border border-[var(--border)] bg-white"
                      >
                        {(Array.isArray(aiData.profiles) ? aiData.profiles : ['standard', 'free']).map((p) => (
                          <option key={String(p)} value={String(p)}>{String(p)}</option>
                        ))}
                      </select>
                    </div>
                    {aiData.daily_cap_supported !== false && (
                      <div className="space-y-1">
                        <label htmlFor="ai-daily-cap" className="font-semibold text-ink-900">
                          Daily LLM Call Cap
                        </label>
                        <input
                          id="ai-daily-cap"
                          type="number"
                          disabled={!isSuperAdmin}
                          value={effCap}
                          onChange={(e) => setDailyCap(e.target.value)}
                          className="w-full h-9 px-3 rounded-[8px] border border-[var(--border)]"
                        />
                      </div>
                    )}
                  </div>
                  <label className="flex items-center gap-2 font-medium text-ink-900 cursor-pointer">
                    <input
                      type="checkbox"
                      disabled={!isSuperAdmin}
                      checked={effOffline}
                      onChange={(e) => setOfflineMode(e.target.checked)}
                    />
                    Enable Offline Mode (deterministic fallback; displays user banner)
                  </label>

                  {isSuperAdmin && (
                    <div className="flex flex-wrap gap-2 pt-1">
                      <Button variant="primary" size="sm" onClick={() => setModalOpen(true)}>
                        Save AI Settings
                      </Button>
                    </div>
                  )}
                </Card>
              </div>
            </div>
          );
        }}
      </AdminStateGate>

      <ConfirmActionModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title="Save AI Settings"
        description="Profile and offline-mode changes take effect immediately without restart."
        confirmLabel="Save Settings"
        onConfirm={async (reason) => {
          await adminApi.saveAiSettings({
            profile: profile || undefined,
            offline_mode: offlineMode !== null ? offlineMode : undefined,
            daily_cap: dailyCap !== '' ? Number(dailyCap) : undefined,
            reason,
          });
          setToast({ type: 'success', msg: 'AI settings saved.' });
          await query.refetch();
        }}
      />
    </div>
  );
};
