import React, { useState } from 'react';
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  RefreshCw,
  Scale,
  Sparkles,
  XCircle,
} from 'lucide-react';
import { Button, Card, Badge, Tabs } from '../../design-system';
import { formatDimensionsFtIn } from '../../domain/units';
import type { LayoutOptionItem } from '../../services/apiService';
import { LayoutOptionsPicker } from './LayoutOptionsPicker';

export interface BriefRuleItem {
  rule?: string;
  label?: string;
  value?: string;
  required?: string | number;
  unit?: string;
  source_clause?: string;
  document?: string;
  clause?: string;
}

export interface BriefReading {
  prompt?: string;
  plot?: { width_ft?: number; length_ft?: number; label?: string };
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
  notes?: string[];
  non_standard_note?: string;
  authority?: string | null;
  authority_name?: string | null;
  authority_city?: string | null;
  authority_assumed?: boolean;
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
  layoutOptions?: LayoutOptionItem[];
  selectedVariant?: number;
  onSelectVariant?: (variantIndex: number) => void;
  layoutOptionsLoading?: boolean;
  layoutOptionsError?: string | null;
  onRetryLayoutOptions?: () => void;
  onAuthorityChange?: (authority: string) => void;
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
  layoutOptions = [],
  selectedVariant = 0,
  onSelectVariant,
  layoutOptionsLoading = false,
  layoutOptionsError = null,
  onRetryLayoutOptions,
  onAuthorityChange,
}) => {
  const [tab, setTab] = useState<'structured' | 'prompt'>('structured');
  const [reviewedChecked, setReviewedChecked] = useState(false);

  const missing = reading?.missing || [];
  const conflicts = reading?.conflicts || [];
  const checklist = reading?.checklist || [];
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
              This is how we read it. Correct anything that is wrong, then pick a layout. Nothing is drawn until you approve.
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
                <strong>AI Interpretation:</strong> {reading.understood_as}
              </div>
            )}

            <div className="grid sm:grid-cols-2 gap-4 text-xs">
              <div className="p-3.5 rounded-[6px] border border-line space-y-2">
                <p className="font-semibold text-ink-900">Room &amp; Feature Checklist ({checklist.length})</p>
                {checklist.length > 0 ? (
                  <ul className="space-y-1 text-ink-700">
                    {checklist.map((c, i) => (
                      <li key={i} className="flex items-start gap-1.5">
                        <CheckCircle2 className="h-3.5 w-3.5 text-success shrink-0 mt-0.5" />
                        <span>{c}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-slate-500">No items listed.</p>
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

      {(layoutOptionsLoading || layoutOptions.length > 0 || layoutOptionsError) && onSelectVariant && (
        <LayoutOptionsPicker
          options={layoutOptions}
          selectedVariant={selectedVariant}
          onSelectVariant={onSelectVariant}
          loading={layoutOptionsLoading}
          error={layoutOptionsError}
          onRetry={onRetryLayoutOptions}
          disabled={generating || analyzing}
        />
      )}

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
            return { rule: ruleName, value: valStr, source_clause: srcStr };
          })
          .filter((x): x is { rule: string; value: string; source_clause: string } => Boolean(x));

        if (normalizedRules.length === 0 && reading?.feasibility?.max_ground_coverage_pct != null) {
          normalizedRules.push({
            rule: 'Ground coverage limit',
            value: `At most ${reading.feasibility.max_ground_coverage_pct}%`,
            source_clause: 'Documented building rules',
          });
          if (reading.feasibility.buildable_area_sqft != null) {
            normalizedRules.push({
              rule: 'Buildable footprint',
              value: `${Math.round(reading.feasibility.buildable_area_sqft)} sq ft`,
              source_clause: 'Derived from required setbacks',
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

        const authorityAssumed =
          reading?.authority_assumed === true ||
          (!authorityLabel && !/\b(LDA|CDA|DHA|RDA|FDA|MDA|SBCA|Bahria)\b/i.test(promptText));

        const showRulesNumbers = !authorityAssumed && normalizedRules.length > 0;

        if (!showRulesNumbers && !nonStandardNote && !authorityAssumed) return null;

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
                        <option value="LDA">LDA (Lahore)</option>
                        <option value="CDA">CDA (Islamabad)</option>
                        <option value="DHA Lahore">DHA Lahore</option>
                        <option value="DHA Islamabad">DHA Islamabad-Rawalpindi</option>
                        <option value="RDA">RDA (Rawalpindi)</option>
                        <option value="Bahria Town Rawalpindi">Bahria Town Rawalpindi/Islamabad</option>
                      </select>
                    )}
                  </span>
                )}
              </div>
            </div>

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
                      <span className="text-[11px] text-ink-600">{item.source_clause}</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Card>
        );
      })()}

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
            Generating takes about a minute. You can refine it or ask for another variant afterwards.
          </span>
          <Button
            variant="accent"
            size="lg"
            disabled={!reviewedChecked || !promptText.trim()}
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
