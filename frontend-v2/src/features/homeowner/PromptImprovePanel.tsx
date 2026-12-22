import React from 'react';
import { CheckCircle2, Info, Plus, Sparkles } from 'lucide-react';
import { Badge, Button } from '../../design-system';

export interface ImprovePromptClause {
  text: string;
  topics: string[];
  status: 'understood' | 'partly' | 'not_understood' | 'context';
  why?: string;
  understood_as?: string;
}

export interface ImprovePromptResult {
  success: boolean;
  original: string;
  understood: Array<{ topic: string; label: string; value: string }>;
  clauses: ImprovePromptClause[];
  summary: string;
  questions: Array<{ topic: string; label: string; question: string }>;
  assumptions: string[];
  conflicts?: any[];
  suggested_prompt: string | null;
  suggested_source?: string;
  understood_before: number;
  understood_after: number;
  ai_rewrite_rejected?: string | null;
  note?: string;
}

const STARTER_PHRASES: Record<string, string> = {
  plot: '10 marla 35x65',
  location: 'in CDA Islamabad',
  facing: 'north facing',
  storeys: '2 storey',
  bedrooms: '4 bedrooms',
  bathrooms: '3 bathrooms',
  kitchen: 'kitchen and dirty kitchen',
  parking: '2-car porch',
  style: 'Spanish style',
};

const CLAUSE_STYLES: Record<
  ImprovePromptClause['status'],
  { box: string; badge: 'success' | 'warning' | 'danger' | 'neutral'; label: string }
> = {
  understood: {
    box: 'bg-[var(--surface-2)] border-line border-l-2 border-l-emerald-500',
    badge: 'success',
    label: 'Understood',
  },
  partly: {
    box: 'bg-[var(--surface-2)] border-line border-l-2 border-l-amber-500',
    badge: 'warning',
    label: 'Partly understood',
  },
  not_understood: {
    box: 'bg-[var(--surface-2)] border-line border-l-2 border-l-red-500',
    badge: 'danger',
    label: 'Not understood',
  },
  context: {
    box: 'bg-[var(--surface-2)] border-line',
    badge: 'neutral',
    label: 'Context',
  },
};

function renderDiffHighlighted(original: string, suggested: string): React.ReactNode {
  const origWords = new Set(
    original
      .toLowerCase()
      .split(/[\s,.;:()]+/)
      .filter(Boolean)
  );
  return suggested.split(/(\s+)/).map((token, idx) => {
    const clean = token.toLowerCase().replace(/^[,.;:()]+|[,.;:()]+$/g, '');
    const isAdded = clean.length > 0 && !origWords.has(clean);
    return isAdded ? (
      <mark key={idx} className="bg-[var(--accent-soft)] text-ink-900 rounded px-0.5 font-medium">
        {token}
      </mark>
    ) : (
      <React.Fragment key={idx}>{token}</React.Fragment>
    );
  });
}

interface PromptImprovePanelProps {
  data: ImprovePromptResult;
  stale?: boolean;
  onAddPhrase: (phrase: string) => void;
  onUseSuggested: (suggested: string) => void;
  onKeepMine: () => void;
}

export const PromptImprovePanel: React.FC<PromptImprovePanelProps> = ({
  data,
  stale = false,
  onAddPhrase,
  onUseSuggested,
  onKeepMine,
}) => {
  return (
    <div className="space-y-4 text-xs">
      {stale && (
        <p role="status" className="text-[11px] font-medium text-ink-900 bg-[var(--tint-warning)] border border-[var(--edge-warning)] rounded-[6px] px-2.5 py-1.5">
          Brief changed — press Improve again
        </p>
      )}
      <p className="text-ink-900 font-medium leading-relaxed">{data.summary}</p>

      {data.understood.length > 0 && (
        <div className="space-y-1.5">
          <p className="font-semibold text-ink-700">Understood:</p>
          <div className="flex flex-wrap gap-1.5">
            {data.understood.map((u) => (
              <span
                key={`${u.topic}-${u.value}`}
                className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-[var(--surface-2)] border border-line border-l-2 border-l-emerald-500 text-ink-900 text-[11px] font-medium"
              >
                <CheckCircle2 className="h-3 w-3 shrink-0 text-emerald-500" />
                <span>
                  {u.label}: {u.value}
                </span>
              </span>
            ))}
          </div>
        </div>
      )}

      {data.clauses.length > 0 && (
        <div className="space-y-1.5">
          <p className="font-semibold text-ink-700">Clause-by-clause check:</p>
          <div className="space-y-1.5 max-h-56 overflow-y-auto pr-1">
            {data.clauses.map((c, idx) => {
              const st = CLAUSE_STYLES[c.status] || CLAUSE_STYLES.context;
              return (
                <div key={idx} className={`p-2 rounded-[6px] border ${st.box} space-y-1`}>
                  <div className="flex items-start justify-between gap-2">
                    <span className="font-medium text-ink-900">&ldquo;{c.text}&rdquo;</span>
                    <Badge tone={st.badge}>{st.label}</Badge>
                  </div>
                  {(c.why || c.understood_as) && (
                    <p className="text-[11px] text-slate-500">{c.why || c.understood_as}</p>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}

      {data.questions.length > 0 && (
        <div className="space-y-1.5">
          <p className="font-semibold text-ink-700">Missing details you can add:</p>
          <div className="space-y-1.5">
            {data.questions.map((q) => {
              const starter = STARTER_PHRASES[q.topic] || q.label.toLowerCase();
              return (
                <div
                  key={q.topic}
                  className="p-2.5 rounded-[6px] border border-line bg-[var(--surface-2)] flex items-start justify-between gap-2"
                >
                  <div className="space-y-0.5">
                    <p className="font-semibold text-ink-900">{q.label}</p>
                    <p className="text-[11px] text-slate-500">{q.question}</p>
                  </div>
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => onAddPhrase(starter)}
                    leftIcon={<Plus className="h-3 w-3" />}
                    className="shrink-0"
                  >
                    Add
                  </Button>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {data.assumptions.length > 0 && (
        <div className="p-2.5 rounded-[6px] bg-[var(--surface-2)] border border-line border-l-2 border-l-emerald-500 text-ink-900 space-y-1">
          <p className="font-semibold flex items-center gap-1.5 text-[11px]">
            <Info className="h-3.5 w-3.5 text-accent shrink-0" /> Defaults &amp; assumptions
          </p>
          {data.assumptions.map((a, i) => (
            <p key={i} className="text-[11px] text-ink-700">
              • {a}
            </p>
          ))}
        </div>
      )}

      {data.suggested_prompt && (
        <div className="p-3 rounded-[8px] border border-line bg-[var(--surface-1)] space-y-2.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-bold text-ink-900 inline-flex items-center gap-1.5">
              <Sparkles className="h-3.5 w-3.5 text-accent" /> Suggested clearer version
            </span>
            <Badge tone="accent">
              understood {data.understood_before} → {data.understood_after} topics
            </Badge>
          </div>

          <div className="grid sm:grid-cols-2 gap-2">
            <div className="p-2 rounded bg-[var(--surface-2)] border border-line space-y-1">
              <span className="text-[10px] font-mono uppercase text-[var(--muted)]">Original</span>
              <p className="text-[11px] text-ink-700 whitespace-pre-wrap leading-relaxed">
                {data.original}
              </p>
            </div>
            <div className="p-2 rounded bg-[var(--surface-2)] border border-line border-l-2 border-l-emerald-500 space-y-1">
              <span className="text-[10px] font-mono uppercase text-accent">Suggested</span>
              <p className="text-[11px] text-ink-900 whitespace-pre-wrap leading-relaxed">
                {renderDiffHighlighted(data.original, data.suggested_prompt)}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="primary"
              size="sm"
              onClick={() => onUseSuggested(data.suggested_prompt!)}
            >
              Use this version
            </Button>
            <Button variant="secondary" size="sm" onClick={onKeepMine}>
              Keep mine
            </Button>
          </div>
        </div>
      )}

      {data.ai_rewrite_rejected && (
        <p className="text-[11px] text-slate-500 italic">{data.ai_rewrite_rejected}</p>
      )}
    </div>
  );
};
