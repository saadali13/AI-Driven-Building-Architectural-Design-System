import React from 'react';
import { Info, CheckCircle2, AlertTriangle } from 'lucide-react';
import { Badge, Card } from '../../design-system';

export const DesignHighlightsBar: React.FC<{ design: any }> = ({ design }) => {
  const notices: string[] = Array.isArray(design?.notices) ? design.notices : [];
  const consistency = design?.consistency;
  const front = design?.front;

  const failedChecks: any[] = Array.isArray(consistency?.checks)
    ? consistency.checks.filter((c: any) => (typeof c === 'object' ? c.passed === false : false))
    : [];

  if (notices.length === 0 && !consistency && !front) return null;

  return (
    <div className="space-y-3">
      {notices.length > 0 && (
        <div className="p-3 rounded-[10px] bg-accent-soft border border-accent/25 text-xs text-ink-900 flex items-start gap-2">
          <Info className="h-4 w-4 text-accent shrink-0 mt-0.5" />
          <div className="space-y-1">
            {notices.map((n, i) => (
              <p key={i}>{n}</p>
            ))}
          </div>
        </div>
      )}

      {consistency && (
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <Badge tone={consistency.passed ? 'success' : 'warning'}>
            {consistency.passed ? (
              <CheckCircle2 className="h-3 w-3" />
            ) : (
              <AlertTriangle className="h-3 w-3" />
            )}
            Plan, elevation and 3D match
          </Badge>
          {failedChecks.map((fc: any, idx: number) => (
            <span key={idx} className="text-warning font-medium">
              • {fc.name || fc.check || 'Check'}: {fc.message || fc.detail || 'Mismatch detected'}
            </span>
          ))}
        </div>
      )}

      {front && (
        <Card padding="md" className="space-y-2 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="font-bold text-ink-900">
              Exterior &amp; Front Summary
              {front.style ? ` — ${front.style}` : ''}
              {front.variation_label ? ` (${front.variation_label})` : ''}
            </p>
            {front.gate && <Badge tone="neutral">Gate: {String(front.gate)}</Badge>}
          </div>
          {front.colours && (
            <p className="text-ink-700">
              <strong>Palette:</strong>{' '}
              {typeof front.colours === 'string'
                ? front.colours
                : Object.entries(front.colours).map(([k, v]) => `${k}: ${v}`).join(' · ')}
            </p>
          )}
          {Array.isArray(front.features) && front.features.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {front.features.map((f: string, idx: number) => (
                <Badge key={idx} tone="neutral">{f}</Badge>
              ))}
            </div>
          )}
          {Array.isArray(front.why) && front.why.length > 0 && (
            <ul className="list-disc pl-4 text-slate-500 space-y-0.5">
              {front.why.map((w: string, i: number) => <li key={i}>{w}</li>)}
            </ul>
          )}
          {Array.isArray(front.not_possible) && front.not_possible.length > 0 && (
            <div className="p-2 rounded bg-amber-50 border border-amber-200 text-warning">
              <strong>Not possible on this plot:</strong> {front.not_possible.join('; ')}
            </div>
          )}
        </Card>
      )}
    </div>
  );
};
