import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Loader2,
  RefreshCw,
  Scale,
  Sparkles,
  XCircle,
} from 'lucide-react';
import { Button, Card, Badge, Tabs } from '../../design-system';
import { formatDimensionsFtIn } from '../../domain/units';
import { apiService } from '../../services/apiService';
import { CITY_GROUPS, TriedChange, getCity } from './briefText';

export interface BriefRuleItem {
  rule?: string;
  label?: string;
  value?: string;
  required?: string | number;
  unit?: string;
  source_clause?: string;
  url?: string;
  document?: string;
  clause?: string;
}

export interface BriefReading {
  prompt?: string;
  plot?: { width_ft?: number; length_ft?: number; label?: string; outline?: [number, number][]; road_side?: string | null };
  storeys?: number;
  portion?: { kind?: string; level?: number };
  setbacks?: { front_ft?: number; rear_ft?: number; side_ft?: number; front_source?: string; rear_source?: string };
  style?: string;
  read_by?: string;
  understood_as?: string;
  checklist?: string[];
  missing?: string[];
  conflicts?: any[];
  assumptions?: string[];
  not_stated?: string[];
  /** why this request is not something the system designs at all */
  refused?: string | null;
  notes?: string[];
  non_standard_note?: string;
  authority?: string | null;
  authority_name?: string | null;
  authority_city?: string | null;
  authority_assumed?: boolean;
  authority_note?: string | null;
  /** the rooms the person asked for, in plain words (the checklist is written for the engine) */
  rooms_asked?: string[];
  feasibility?: {
    max_ground_coverage_pct?: number;
    max_ground_coverage_sqft?: number;
    buildable_width_ft?: number;
    buildable_length_ft?: number;
    buildable_area_sqft?: number;
    envelope?: { x0: number; x1: number; y0: number; y1: number };
  };
  rules_applied?:
    | BriefRuleItem[]
    | {
        authority?: string;
        authority_name?: string;
        items?: BriefRuleItem[];
        note?: string;
      };
}

interface BriefReviewGateProps {
  promptText: string;
  reading: BriefReading | null;
  budgetTier: 'economy' | 'standard' | 'luxury';
  onBudgetTierChange: (tier: 'economy' | 'standard' | 'luxury') => void;
  onPromptChange: (nextPrompt: string) => void;
  onReAnalyse: () => void;
  onBack: () => void;
  onApproveAndGenerate: () => void;
  analyzing?: boolean;
  generating?: boolean;
  onAuthorityChange?: (cityId: string) => void;
  /** apply one of the engine's tested changes to the brief */
  onTryChange?: (change: TriedChange) => void;
}

export const BriefReviewGate: React.FC<BriefReviewGateProps> = ({
  promptText,
  reading,
  budgetTier,
  onBudgetTierChange,
  onPromptChange,
  onReAnalyse,
  onBack,
  onApproveAndGenerate,
  analyzing = false,
  generating = false,
  onAuthorityChange,
  onTryChange,
}) => {
  const [tab, setTab] = useState<'structured' | 'prompt'>('structured');
  const [reviewedChecked, setReviewedChecked] = useState(false);

  const missing = reading?.missing || [];
  const rooms = reading?.rooms_asked || [];
  const ruleSet = Array.isArray(reading?.rules_applied) ? undefined : reading?.rules_applied;
  // null = the server read the brief and found no authority in it; the client has to choose one
  const authority = reading?.authority || ruleSet?.authority || (reading && reading.authority === undefined ? getCity(promptText)?.label : null) || null;
  const noAuthority = Boolean(reading) && (!authority || reading?.authority_assumed === true);

  // The same engine that draws the house tries the brief once before anything is counted, so a brief that cannot be
  // built says so here, with changes that were tried and do work.
  const [fit, setFit] = useState<{ prompt: string; ok: boolean; options: TriedChange[]; notes: string[]; message?: string } | null>(null);
  const ready = Boolean(!noAuthority && reading?.plot?.width_ft && reading?.plot?.length_ft);
  const settled = (reading?.prompt || '').trim() || promptText.trim();
  useEffect(() => {
    if (!ready || !settled) return;
    let alive = true;
    apiService
      .checkBriefFit(settled)
      .then((r) => alive && setFit({ prompt: settled, ok: r?.ok !== false, options: r?.changes || [], notes: r?.notes || [], message: r?.message }))
      .catch(() => alive && setFit({ prompt: settled, ok: true, options: [], notes: [] }));
    return () => {
      alive = false;
    };
  }, [settled, ready]);
  const tried = fit?.prompt === settled ? fit : null;
  const textChanged = promptText.trim() !== settled;
  // the quick arithmetic check is only a warning: once the engine has really drawn it and it fits, it has no say
  const conflicts = tried?.ok ? (reading?.conflicts || []).filter((c) => !/Impossible|Deficit/.test(typeof c === 'string' ? c : c?.reason || '')) : reading?.conflicts || [];
  const blocked = !reading
    ? 'We could not read your brief yet. Open "Edit the text" and press Re-Analyse.'
    : reading.refused
      ? reading.refused
    : textChanged
      ? 'You changed the text. Press Re-Analyse first, so you approve what we read.'
      : !reading.plot?.width_ft || !reading.plot?.length_ft
        ? 'Add your plot size first, for example 35x65.'
        : noAuthority
          ? 'Choose your city or society under "Rules applied" first. It sets how much of the plot you may build on.'
          : tried && !tried.ok
            ? 'Change the brief first: it does not fit this plot as written.'
            : null;
  const assumptions = reading?.assumptions || [];

  return (
    <div className="space-y-6">
      {/* Header Card */}
      <Card padding="lg" className="border-ink-900/20 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="space-y-1">
            <Badge tone="warning">Check before we design</Badge>
            <h2 className="text-lg font-bold text-ink-900 pt-1">Check your brief</h2>
            <p className="text-xs text-slate-500">
              This is how we read it. Correct anything that is wrong, then approve it. Nothing is drawn before that.
            </p>
          </div>
          <Button variant="secondary" size="sm" onClick={onBack} leftIcon={<ArrowLeft className="h-4 w-4" />}>
            Back to Input
          </Button>
        </div>

        {/* Validation Summary */}
        {(missing.length > 0 || conflicts.length > 0) && (
          <div className="space-y-2">
            {conflicts.map((c, idx) => (
              <div key={idx} className="p-3 rounded-[6px] bg-red-50 border border-red-200 flex items-start gap-2 text-xs text-danger">
                <XCircle className="h-4 w-4 shrink-0 mt-0.5" />
                <span><strong>Conflict:</strong> {typeof c === 'string' ? c : c.reason || JSON.stringify(c)}</span>
              </div>
            ))}
            {missing.length > 0 && (
              <div className="p-3 rounded-[6px] bg-amber-50 border border-amber-200 flex items-start gap-2 text-xs text-warning">
                <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />
                <div>
                  <strong>Missing details ({missing.length}):</strong>{' '}
                  {missing.join(' · ')}
                </div>
              </div>
            )}
          </div>
        )}

        <Tabs
          items={[
            { id: 'structured', label: 'What we understood' },
            { id: 'prompt', label: 'Edit the text' },
          ]}
          activeId={tab}
          onChange={(id) => setTab(id as 'structured' | 'prompt')}
        />

        {tab === 'structured' ? (
          <div className="space-y-4 pt-2">
            <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
              <div className="p-3 rounded-[6px] bg-paper border border-line">
                <p className="text-slate-500">Plot Dimensions</p>
                <p className="font-mono font-bold text-ink-900 mt-0.5">
                  {reading?.plot?.width_ft && reading?.plot?.length_ft
                    ? formatDimensionsFtIn(reading.plot.width_ft, reading.plot.length_ft)
                    : 'Not parsed'}
                </p>
              </div>
              <div className="p-3 rounded-[6px] bg-paper border border-line">
                <p className="text-slate-500">Building Storeys</p>
                <p className="font-bold text-ink-900 mt-0.5">
                  {reading?.portion?.kind === 'upper'
                    ? `Level ${reading.portion.level} portion`
                    : reading?.storeys
                    ? `${reading.storeys} Storey${reading.storeys > 1 ? 's' : ''}`
                    : 'Not stated'}
                </p>
              </div>
              <div className="p-3 rounded-[6px] bg-paper border border-line">
                <p className="text-slate-500">Setbacks</p>
                <p className="font-mono text-ink-900 mt-0.5">
                  {(() => {
                    const sb = reading?.setbacks;
                    const e = reading?.feasibility?.envelope, w = reading?.plot?.width_ft, l = reading?.plot?.length_ft;
                    if (e && w && l && !reading?.plot?.outline?.length) {
                      const f = (v: number) => `${Math.round(v * 100) / 100} ft`;
                      return `Front ${f(e.y0)}, back ${f(l - e.y1)}, left ${f(e.x0)}, right ${f(w - e.x1)}`;
                    }
                    // a side the brief does not state is set by the by-law minimum, not 0 ft
                    const side = (ft?: number, src?: string) =>
                      ft != null && (src === 'prompt' || (src == null && ft > 0)) ? `${ft}'` : 'by-law minimum';
                    return sb && (sb.front_ft != null || sb.rear_ft != null)
                      ? `Front ${side(sb.front_ft, sb.front_source)} · Rear ${side(sb.rear_ft, sb.rear_source)}`
                      : 'By-law minimum';
                  })()}
                </p>
              </div>
              <div className="p-3 rounded-[6px] bg-paper border border-line">
                <p className="text-slate-500">Style</p>
                <p className="font-bold text-ink-900 mt-0.5">{reading?.style || 'Standard'}</p>
              </div>
            </div>

            {reading?.understood_as && (
              <div className="p-3.5 rounded-[6px] bg-accent-soft/50 border border-accent/20 text-xs text-ink-900">
                <strong>In short:</strong> {reading.understood_as}
              </div>
            )}

            <div className="grid sm:grid-cols-2 gap-4 text-xs">
              <div className="p-3.5 rounded-[6px] border border-line space-y-2">
                <p className="font-semibold text-ink-900">Rooms you asked for</p>
                {rooms.length > 0 ? (
                  <ul className="space-y-1 text-ink-700">
                    {rooms.map((c, i) => (
                      <li key={i} className="flex items-start gap-1.5">
                        <CheckCircle2 className="h-3.5 w-3.5 text-success shrink-0 mt-0.5" />
                        <span>{c}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-slate-500">You named no rooms, so we choose the usual ones for this plot.</p>
                )}
              </div>

              <div className="p-3.5 rounded-[6px] border border-line space-y-2">
                <p className="font-semibold text-ink-900">Assumptions &amp; Budget Tier</p>
                {assumptions.length > 0 && (
                  <ul className="list-disc pl-4 text-slate-500 space-y-1">
                    {assumptions.map((a, i) => <li key={i}>{a}</li>)}
                  </ul>
                )}
                <div className="pt-2">
                  <label htmlFor="brief-budget-tier" className="block text-[11px] font-semibold text-ink-700 mb-1">
                    Finishing Quality / Budget Tier
                  </label>
                  <select
                    id="brief-budget-tier"
                    value={budgetTier}
                    onChange={(e) => onBudgetTierChange(e.target.value as 'economy' | 'standard' | 'luxury')}
                    className="w-full rounded-[6px] border border-line bg-surface px-2.5 py-1.5 text-xs"
                  >
                    <option value="economy">Economy</option>
                    <option value="standard">Standard (B-Grade)</option>
                    <option value="luxury">Luxury (A+)</option>
                  </select>
                </div>
              </div>
            </div>
          </div>
        ) : (
          <div className="space-y-3 pt-2">
            <textarea
              rows={6}
              value={promptText}
              onChange={(e) => onPromptChange(e.target.value)}
              className="w-full rounded-[6px] border border-line bg-surface p-3 text-xs font-mono text-ink-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            />
            <div className="flex justify-end">
              <Button
                variant="secondary"
                size="sm"
                loading={analyzing}
                onClick={onReAnalyse}
                leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
              >
                Re-Analyse Edited Prompt
              </Button>
            </div>
          </div>
        )}
      </Card>

      {/* Rules Applied Card */}
      {(() => {
        const ra = reading?.rules_applied;
        const rawItems: BriefRuleItem[] = Array.isArray(ra)
          ? ra
          : Array.isArray(ra?.items)
            ? ra.items
            : [];
        const normalizedRules = rawItems
          .map((item) => {
            const ruleName = (item.rule || item.label || '').trim();
            const valStr =
              (item.value || '').trim() ||
              (item.required != null
                ? `${item.required}${item.unit ? ` ${item.unit}` : ''}`.trim()
                : '');
            const srcStr =
              (item.source_clause || '').trim() ||
              [item.document, item.clause].filter(Boolean).join(', ') ||
              'Documented building rules';
            if (!ruleName || !valStr) return null;
            return { rule: ruleName, value: valStr, source_clause: srcStr, url: item.url || '' };
          })
          .filter((x): x is { rule: string; value: string; source_clause: string; url: string } => Boolean(x));

        if (normalizedRules.length === 0 && reading?.feasibility?.max_ground_coverage_pct != null) {
          normalizedRules.push({
            rule: 'Ground coverage limit',
            value: `At most ${reading.feasibility.max_ground_coverage_pct}%`,
            source_clause: 'Documented building rules',
            url: '',
          });
          if (reading.feasibility.buildable_area_sqft != null) {
            normalizedRules.push({
              rule: 'Buildable footprint',
              value: `${Math.round(reading.feasibility.buildable_area_sqft)} sq ft`,
              source_clause: 'Derived from required setbacks',
              url: '',
            });
          }
        }

        const nonStandardNote =
          reading?.non_standard_note ||
          assumptions.find((a) => /non-standard plot/i.test(a)) ||
          null;

        const authorityLabel =
          (!Array.isArray(ra) && (ra?.authority_name || ra?.authority)) ||
          reading?.authority_name ||
          reading?.authority ||
          null;

        const authorityAssumed = noAuthority;

        const showRulesNumbers = !authorityAssumed && normalizedRules.length > 0;

        if (!showRulesNumbers && !nonStandardNote && !authorityAssumed && !reading?.authority_note) return null;

        return (
          <Card padding="lg" className="space-y-3" data-testid="brief-rules-applied-card">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <Scale className="h-4 w-4 text-accent shrink-0" />
                <h3 className="text-sm font-semibold text-ink-900">Rules applied</h3>
                {authorityLabel && !authorityAssumed && <Badge tone="ink">{authorityLabel}</Badge>}
                {authorityAssumed && (
                  <span
                    data-testid="authority-assumed-note"
                    className="inline-flex flex-wrap items-center gap-1.5 px-2.5 py-1 rounded-md border border-amber-500/40 bg-amber-500/15 text-amber-800 dark:text-amber-200 text-[11px] font-medium"
                  >
                    <span>{authorityLabel ? `Authority assumed: ${authorityLabel}. Please confirm.` : 'No authority given. Please choose one.'}</span>
                    {onAuthorityChange && (
                      <select
                        aria-label="Confirm building authority"
                        defaultValue=""
                        onChange={(e) => {
                          if (e.target.value) onAuthorityChange(e.target.value);
                        }}
                        className="rounded border border-amber-500/40 bg-surface px-1.5 py-0.5 text-[11px] font-semibold text-ink-900 cursor-pointer"
                      >
                        <option value="" disabled>
                          Select…
                        </option>
                        {CITY_GROUPS.map((g) => (
                <optgroup key={g.area} label={g.area}>
                  {g.items.map((c) => (
                    <option key={c.id} value={c.id}>{c.label}</option>
                  ))}
                </optgroup>
              ))}
                        <option value="lda">My city is not listed: use LDA Lahore rules</option>
                      </select>
                    )}
                  </span>
                )}
              </div>
            </div>

            {reading?.authority_note && !authorityAssumed && (
              <p className="flex items-start gap-2 rounded-lg border border-amber-500/40 bg-amber-500/10 p-3 text-xs leading-relaxed text-ink-900" data-testid="authority-note">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-warning" />
                <span>{reading.authority_note}</span>
              </p>
            )}

            {nonStandardNote && (
              <div
                data-testid="non-standard-plot-note"
                className="p-3 rounded-lg border border-accent/30 bg-accent-soft/20 text-xs text-ink-900 leading-relaxed"
              >
                <strong className="font-semibold">Non-standard plot:</strong>{' '}
                {nonStandardNote.replace(/^Non-standard plot\s*/i, '')}
              </div>
            )}

            {showRulesNumbers && (
              <div className="divide-y divide-line rounded-lg border border-line bg-surface-2/40">
                {normalizedRules.map((item, idx) => (
                  <div
                    key={`${item.rule}-${idx}`}
                    className="p-3 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-1.5 text-xs"
                  >
                    <div className="font-semibold text-ink-900">{item.rule}</div>
                    <div className="flex flex-col sm:items-end gap-0.5">
                      <span className="font-mono font-semibold text-ink-900">{item.value}</span>
                      {item.url ? (
                        <a href={item.url} target="_blank" rel="noopener noreferrer" className="text-[11px] text-ink-600 underline sm:max-w-md sm:text-right">{item.source_clause}</a>
                      ) : (
                        <span className="text-[11px] text-ink-600 sm:max-w-md sm:text-right">{item.source_clause}</span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Card>
        );
      })()}

      {ready && !textChanged && (
        <Card padding="lg" className="space-y-3" data-testid="brief-fit" aria-live="polite">
          {!tried ? (
            <p className="flex items-center gap-2 text-xs text-slate-500">
              <Loader2 className="h-4 w-4 animate-spin text-accent" /> Trying your rooms on this plot. This can take half a minute.
            </p>
          ) : tried.ok ? (
            <div className="space-y-1.5 text-xs text-ink-900">
              <p className="flex items-center gap-2 font-semibold">
                <CheckCircle2 className="h-4 w-4 text-success" /> These rooms fit your plot.
              </p>
              {tried.notes.map((n) => <p key={n} className="pl-6 text-ink-700">{n}</p>)}
            </div>
          ) : (
            <div className="space-y-2.5 text-xs text-ink-900">
              <p className="flex items-start gap-2 font-semibold">
                <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" />
                <span>
                  {tried.message || 'This does not fit the plot as written.'}
                  {tried.message ? '' : tried.options.length ? ' Each of these changes was tried and works:' : ' Ask for fewer bedrooms, cars or rooms, or a bigger plot.'}
                </span>
              </p>
              <div className="flex flex-wrap gap-2 pl-6">
                {tried.options.slice(0, 4).map((o) => (
                  <Button key={o.label} variant="secondary" size="sm" disabled={analyzing} className="!h-auto min-h-9 whitespace-normal py-1.5 text-left" onClick={() => onTryChange?.(o)}>{o.label}</Button>
                ))}
                <Button variant="ghost" size="sm" onClick={() => setTab('prompt')}>Edit the text</Button>
              </div>
            </div>
          )}
        </Card>
      )}

      {/* Explicit Approval Gate */}
      <Card padding="lg" className="bg-surface border-2 border-ink-900 space-y-4">
        <label className="flex items-start gap-3 cursor-pointer">
          <input
            type="checkbox"
            checked={reviewedChecked}
            onChange={(e) => setReviewedChecked(e.target.checked)}
            className="mt-0.5 h-4 w-4 rounded border-line text-accent focus:ring-accent"
          />
          <span className="text-xs text-ink-900 leading-relaxed">
            <strong className="block text-sm">I have reviewed this brief</strong>
            The plot, floors, rooms and setbacks above are what I want.
          </span>
        </label>

        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-2 border-t border-line">
          <span className="text-xs text-slate-500">
            {blocked ?? 'Generating takes about a minute. You can refine it or ask for another variant afterwards.'}
          </span>
          <Button
            variant="accent"
            size="lg"
            disabled={!reviewedChecked || !promptText.trim() || analyzing || blocked !== null}
            loading={generating}
            onClick={onApproveAndGenerate}
            leftIcon={<Sparkles className="h-4 w-4" />}
          >
            Approve &amp; Generate
          </Button>
        </div>
      </Card>
    </div>
  );
};
