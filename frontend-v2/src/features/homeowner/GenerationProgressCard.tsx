import React from 'react';
import { Check } from 'lucide-react';
import { Button, Card, Tooltip } from '../../design-system';

export const GENERATION_STAGES = [
  { id: 'reading_brief', label: 'Reading brief' },
  { id: 'checking_bylaws', label: 'Checking bylaws' },
  { id: 'planning_layouts', label: 'Planning layouts' },
  { id: 'drawing_plans', label: 'Drawing plans' },
  { id: 'elevation_3d', label: 'Elevation and 3D' },
  { id: 'cost', label: 'Cost' },
] as const;

export interface GenerateStatusLike {
  status?: string;
  stage?: string;
  progress?: number;
  events?: Array<{ stage?: string; message?: string }>;
}

/**
 * Maps `/api/generate_status` fields (`status`, `events`, `stage`, `progress`)
 * to the 0-based index of the 6 ordered user-facing stages (`6` when completed).
 */
export function resolveGenerationStageIndex(st: GenerateStatusLike): number {
  if (st.status === 'completed') return GENERATION_STAGES.length;

  const events = Array.isArray(st.events) ? st.events : [];
  const lastEvent = events.length > 0 ? events[events.length - 1] : undefined;
  const evStage = String(lastEvent?.stage || '').toLowerCase();
  const msg = String(st.stage || lastEvent?.message || '').toLowerCase();
  const pct = typeof st.progress === 'number' ? st.progress : 0;

  if (evStage === 'complete' || evStage === 'cost') return 5;
  if (evStage === 'elevation' || evStage === 'model_3d') return 4;
  if (evStage === 'drawing_plans' || evStage === 'cad') return 3;
  if (evStage === 'room_zoning' || evStage === 'planning') return 2;
  if (evStage === 'setback_envelope') return 1;

  if (/cost|boq|budget|estimat/.test(msg) || pct >= 98) {
    return 5;
  }
  if (/elevation|3d|massing/.test(msg) || pct >= 82) {
    return 4;
  }
  if (/draw|dxf|cad|blueprint|sheet/.test(msg) || pct >= 60) {
    return 3;
  }
  if (/synthesiz|layout|room_zoning|gemini|floor/.test(msg) || pct >= 25) {
    return 2;
  }
  if (/bylaw|setback|envelope|zoning rules/.test(msg) || pct >= 12) {
    return 1;
  }
  return 0;
}

interface GenerationProgressCardProps {
  activeStageIndex: number;
  jobStage: string;
  jobProgress: number;
  queuePosition: number;
  elapsedText: string;
}

export const GenerationProgressCard: React.FC<GenerationProgressCardProps> = ({
  activeStageIndex,
  jobStage,
  jobProgress,
  queuePosition,
  elapsedText,
}) => {
  const clampedPct = Math.min(100, Math.max(5, jobProgress));

  return (
    <Card padding="lg" className="max-w-2xl mx-auto space-y-5">
      <div className="flex items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-bold text-ink-900">Designing Your House</h2>
          {queuePosition > 0 && (
            <p className="text-xs text-amber-400 mt-0.5">Queue position #{queuePosition}</p>
          )}
        </div>
        <span className="font-mono text-xs font-semibold text-slate-400 tabular-nums">
          Elapsed {elapsedText}
        </span>
      </div>

      <ol className="space-y-2" aria-label="Generation stages">
        {GENERATION_STAGES.map((step, idx) => {
          const isDone = idx < activeStageIndex;
          const isCurrent = idx === activeStageIndex;

          return (
            <li
              key={step.id}
              data-stage-id={step.id}
              data-stage-state={isDone ? 'done' : isCurrent ? 'active' : 'pending'}
              className={`flex items-start gap-3 rounded-lg border px-3 py-2.5 transition-colors ${
                isCurrent
                  ? 'border-accent/40 bg-accent/10'
                  : isDone
                    ? 'border-line/70 bg-paper/60'
                    : 'border-line/40 bg-paper/20 opacity-65'
              }`}
            >
              <span
                className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[11px] font-bold ${
                  isDone
                    ? 'bg-accent text-slate-950'
                    : isCurrent
                      ? 'border border-accent bg-accent/20 text-accent'
                      : 'border border-line text-slate-500'
                }`}
              >
                {isDone ? (
                  <Check className="h-3.5 w-3.5 stroke-[2.5]" />
                ) : isCurrent ? (
                  <span className="h-2 w-2 rounded-full bg-accent animate-pulse" />
                ) : (
                  idx + 1
                )}
              </span>

              <div className="min-w-0 flex-1">
                <div className="flex items-center justify-between gap-2">
                  <span
                    className={`text-sm ${
                      isCurrent
                        ? 'font-semibold text-ink-900'
                        : isDone
                          ? 'font-medium text-ink-900'
                          : 'font-medium text-slate-400'
                    }`}
                  >
                    {step.label}
                  </span>
                  <span className="text-[11px] font-mono tabular-nums text-slate-400">
                    {isDone ? 'Done' : isCurrent ? 'In progress' : 'Pending'}
                  </span>
                </div>
                {isCurrent && jobStage && (
                  <p className="mt-0.5 text-xs text-slate-400 truncate">{jobStage}</p>
                )}
              </div>
            </li>
          );
        })}
      </ol>

      <div className="space-y-1.5">
        <div className="flex items-center justify-between text-xs">
          <span className="text-slate-400">Overall progress</span>
          <span className="font-mono font-bold text-accent tabular-nums">{jobProgress}%</span>
        </div>
        <div className="h-2 w-full bg-paper border border-line rounded-full overflow-hidden">
          <div
            className="h-full bg-accent transition-all duration-300"
            style={{ width: `${clampedPct}%` }}
          />
        </div>
      </div>

      <div className="pt-2 border-t border-line flex items-center justify-between gap-2">
        <span className="text-[11px] text-slate-400">
          Safe to refresh — your design progress will automatically resume.
        </span>
        <Tooltip content="Cancelling a running design is not available yet">
          <Button variant="secondary" size="sm" disabled>
            Cancel
          </Button>
        </Tooltip>
      </div>
    </Card>
  );
};
