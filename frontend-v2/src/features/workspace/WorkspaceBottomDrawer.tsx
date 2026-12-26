import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  ChevronUp,
  Info,
  X,
} from 'lucide-react';
import { Badge, Button, Card } from '../../design-system';
import { formatPKRWithUnit } from '../../domain/currency';

export type BottomDrawerTab = 'notes' | 'exterior' | 'schedule' | 'cost' | null;

interface WorkspaceBottomDrawerProps {
  design: any;
  authorityText?: string;
  onOpenCostTab?: () => void;
}

export const WorkspaceBottomDrawer: React.FC<WorkspaceBottomDrawerProps> = ({
  design,
  authorityText,
  onOpenCostTab,
}) => {
  const [openTab, setOpenTab] = useState<BottomDrawerTab>(null);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpenTab(null);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const rawNotices: string[] = Array.isArray(design?.notices) ? design.notices : [];
  const consistency = design?.consistency;
  const front = design?.front;
  const failedChecks: any[] = Array.isArray(consistency?.checks)
    ? consistency.checks.filter((c: any) => (typeof c === 'object' ? c.passed === false : false))
    : [];
  const notPossible: string[] = Array.isArray(front?.not_possible) ? front.not_possible : [];
  const hasWarning =
    failedChecks.length > 0 ||
    notPossible.length > 0 ||
    consistency?.passed === false;

  const notesCount =
    rawNotices.length +
    (consistency ? 1 : 0) +
    (notPossible.length > 0 ? 1 : 0);

  const floorsDetail: any[] = Array.isArray(design?.floors_detail)
    ? design.floors_detail
    : Array.isArray(design?.floors)
    ? design.floors
    : [];

  const costSummary = design?.design_cost?.summary;

  const toggle = (tab: Exclude<BottomDrawerTab, null>) => {
    setOpenTab((cur) => (cur === tab ? null : tab));
  };

  return (
    <div className="sticky bottom-0 z-30 bg-white border-t border-line shadow-[0_-4px_16px_rgba(15,27,45,0.06)]">
      {openTab && (
        <div
          role="dialog"
          aria-label="Design summary drawer"
          className="border-b border-line bg-[#FAF8F5] max-h-[45vh] overflow-y-auto px-4 py-3 animate-fade-rise"
        >
          <div className="flex items-center justify-between border-b border-line pb-2 mb-3">
            <h3 className="text-xs font-bold text-ink-900 uppercase tracking-wider">
              {openTab === 'notes'
                ? `Design notes (${notesCount})`
                : openTab === 'exterior'
                ? 'Exterior & front summary'
                : openTab === 'schedule'
                ? 'Room schedule'
                : 'Cost summary'}
            </h3>
            <button
              type="button"
              onClick={() => setOpenTab(null)}
              aria-label="Close drawer"
              className="p-1 rounded hover:bg-white text-slate-500 hover:text-ink-900 cursor-pointer"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          {openTab === 'notes' && (
            <div className="space-y-2.5 text-xs">
              {authorityText && (
                <div className="md:hidden">
                  <Badge tone="neutral">Authority: {authorityText}</Badge>
                </div>
              )}
              <div className="p-2.5 rounded-[8px] bg-amber-50 border border-amber-200 text-ink-900 flex items-start gap-2">
                <Info className="h-4 w-4 text-amber-700 shrink-0 mt-0.5" />
                <span>
                  Before construction, a PCATP-registered architect and a structural engineer must check, complete and stamp these drawings.
                </span>
              </div>

              {rawNotices.map((n, i) => (
                <div key={i} className="p-2.5 rounded-[8px] bg-accent-soft border border-accent/25 text-ink-900 flex items-start gap-2">
                  <Info className="h-4 w-4 text-accent shrink-0 mt-0.5" />
                  <span>{n}</span>
                </div>
              ))}

              {consistency && (
                <div className="flex flex-wrap items-center gap-2">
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

              {notPossible.length > 0 && (
                <div className="p-2.5 rounded-[8px] bg-amber-50 border border-amber-200 text-warning">
                  <strong>Not possible on this plot:</strong> {notPossible.join('; ')}
                </div>
              )}
            </div>
          )}

          {openTab === 'exterior' && (
            <div className="space-y-2.5 text-xs">
              {!front ? (
                <p className="text-slate-500">No exterior summary recorded for this design.</p>
              ) : (
                <Card padding="md" className="space-y-2 bg-white">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="font-bold text-ink-900">
                      {front.style || 'Exterior'}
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
                    <ul className="list-disc pl-4 text-slate-600 space-y-0.5">
                      {front.why.map((w: string, i: number) => (
                        <li key={i}>{w}</li>
                      ))}
                    </ul>
                  )}
                  {notPossible.length > 0 && (
                    <div className="p-2 rounded bg-amber-50 border border-amber-200 text-warning">
                      <strong>Not possible on this plot:</strong> {notPossible.join('; ')}
                    </div>
                  )}
                </Card>
              )}
            </div>
          )}

          {openTab === 'schedule' && (
            <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-2 text-xs">
              {floorsDetail.length === 0 ? (
                <p className="text-slate-500">Open the 2D Floor Plan to inspect rooms by floor.</p>
              ) : (
                floorsDetail.map((fl: any, idx: number) => (
                  <Card key={idx} padding="sm" className="bg-white space-y-1.5">
                    <p className="font-bold text-ink-900">{fl.label || `Floor ${idx + 1}`}</p>
                    {(fl.rooms || []).map((r: any, rIdx: number) => (
                      <div key={rIdx} className="flex justify-between text-[11px] border-t border-line/60 pt-1">
                        <span className="text-ink-700 truncate mr-2">{r.name || r.type}</span>
                        <span className="font-mono text-slate-500 shrink-0">
                          {r.w_ft || r.width_ft}&apos;×{r.l_ft || r.length_ft}&apos;
                        </span>
                      </div>
                    ))}
                  </Card>
                ))
              )}
            </div>
          )}

          {openTab === 'cost' && (
            <div className="flex flex-wrap items-center justify-between gap-4 text-xs">
              {costSummary ? (
                <>
                  <div className="flex flex-wrap items-center gap-6">
                    <div>
                      <span className="text-slate-500 block text-[11px]">Grand Total Estimate</span>
                      <strong className="text-base font-mono text-accent tabular-nums">
                        {formatPKRWithUnit(costSummary.grand_total_pkr)}
                      </strong>
                    </div>
                    <div>
                      <span className="text-slate-500 block text-[11px]">Covered Area</span>
                      <strong className="font-mono text-ink-900">{costSummary.covered_sqft} sq ft</strong>
                    </div>
                    <div>
                      <span className="text-slate-500 block text-[11px]">Per sq ft</span>
                      <strong className="font-mono text-ink-900">
                        Rs {costSummary.per_sqft_pkr?.toLocaleString('en-IN') || '—'}
                      </strong>
                    </div>
                  </div>
                  {onOpenCostTab && (
                    <Button variant="primary" size="sm" onClick={() => { setOpenTab(null); onOpenCostTab(); }}>
                      Open Full Cost &amp; BOQ →
                    </Button>
                  )}
                </>
              ) : (
                <p className="text-slate-500">Cost summary not included for this version.</p>
              )}
            </div>
          )}
        </div>
      )}

      {/* 48px Sticky Bottom Bar */}
      <div className="h-12 px-2 sm:px-4 flex items-center justify-between gap-2 overflow-x-auto max-w-full text-xs">
        <div className="flex items-center gap-1.5 shrink-0">
          <BottomTabButton
            active={openTab === 'notes'}
            onClick={() => toggle('notes')}
            label={`Notes (${notesCount})`}
            desktopLabel={`Design notes (${notesCount})`}
            dot={hasWarning}
          />
          <BottomTabButton
            active={openTab === 'exterior'}
            onClick={() => toggle('exterior')}
            label="Exterior"
            desktopLabel="Exterior & front"
          />
          <BottomTabButton
            active={openTab === 'schedule'}
            onClick={() => toggle('schedule')}
            label="Rooms"
            desktopLabel="Room schedule"
          />
          <BottomTabButton
            active={openTab === 'cost'}
            onClick={() => toggle('cost')}
            label="Cost"
            desktopLabel="Cost summary"
          />
        </div>
        <button
          type="button"
          onClick={() => toggle('notes')}
          className="text-[11px] text-slate-500 hover:text-ink-900 shrink-0 hidden md:inline-flex items-center gap-1 cursor-pointer"
        >
          <Info className="h-3.5 w-3.5" />
          <span>For your architect and engineer to check and stamp before construction</span>
        </button>
      </div>
    </div>
  );
};

const BottomTabButton: React.FC<{
  active: boolean;
  onClick: () => void;
  label: string;
  desktopLabel?: string;
  dot?: boolean;
}> = ({ active, onClick, label, desktopLabel, dot }) => (
  <button
    type="button"
    onClick={onClick}
    aria-expanded={active}
    className={`px-2.5 py-1.5 rounded-[6px] text-xs font-semibold inline-flex items-center gap-1.5 border cursor-pointer transition-colors whitespace-nowrap shrink-0 ${
      active
        ? 'bg-ink-900 text-white border-ink-900'
        : 'bg-[#FAF8F5] border-line text-ink-800 hover:bg-paper'
    }`}
  >
    {dot && <span className="h-2 w-2 rounded-full bg-danger shrink-0" aria-label="Has warning" />}
    {desktopLabel ? (
      <>
        <span className="sm:hidden">{label}</span>
        <span className="hidden sm:inline">{desktopLabel}</span>
      </>
    ) : (
      <span>{label}</span>
    )}
    <ChevronUp className={`h-3 w-3 transition-transform duration-150 ${active ? 'rotate-180' : ''}`} />
  </button>
);
