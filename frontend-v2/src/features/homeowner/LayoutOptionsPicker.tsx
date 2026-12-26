import React from 'react';
import { Check, Loader2 } from 'lucide-react';
import type { LayoutOptionItem } from '../../services/apiService';
import { MiniPlan } from './MiniPlan';

const CONCEPT_LABELS: Record<string, string> = {
  classic: 'Classic band plan',
  wing: 'Bedroom wing along a gallery',
  front_court: 'Front courtyard',
  rear_court: 'Rear courtyard',
  twin_court: 'Courtyard house',
  l_shape: 'L-shaped courtyard',
  u_shape: 'U-shaped courtyard',
};

export function formatConceptLabel(
  concept: LayoutOptionItem['concept'] | string | undefined | null
): string {
  if (!concept) return 'Classic band plan';
  const rawId = typeof concept === 'string' ? concept : concept.id || '';
  const key = rawId.trim().toLowerCase();
  if (key && CONCEPT_LABELS[key]) {
    return CONCEPT_LABELS[key];
  }
  if (typeof concept === 'object' && concept.label) {
    const cleaned = concept.label.split(':')[0].split('(')[0].trim();
    if (cleaned && !cleaned.includes('_')) {
      return cleaned;
    }
  }
  if (key) {
    const spaced = key.replace(/_/g, ' ').trim();
    return spaced.charAt(0).toUpperCase() + spaced.slice(1);
  }
  return 'Custom layout';
}

function shortRoomTag(name: string): string {
  const upper = name.trim().toUpperCase();
  if (upper.includes('COURTYARD')) return 'COURT';
  if (upper.includes('REAR LAWN')) return 'R.LAWN';
  if (upper.includes('FRONT LAWN')) return 'F.LAWN';
  if (upper.includes('CAR PORCH') || upper.includes('PORCH')) return 'PORCH';
  if (upper.includes('DRIVEWAY')) return 'DRIVE';
  if (upper.includes('STAIR')) return 'STAIR';
  if (upper.includes('TV LOUNGE') || upper.includes('LOUNGE')) return 'LOUNGE';
  if (upper.includes('DRAWING')) return 'DRAW';
  if (upper.includes('KITCHEN')) return 'KITCH';
  if (upper.includes('DINING')) return 'DINING';
  if (upper.includes('SIDE PASSAGE') || upper.includes('PASSAGE')) return 'PASS';
  const bedMatch = upper.match(/BEDROOM\s*(\d+)/);
  if (bedMatch) return `BED ${bedMatch[1]}`;
  if (upper.includes('BEDROOM')) return 'BED';
  if (upper.includes('BATH')) return 'BATH';
  if (upper.includes('DRESS')) return 'DRESS';
  return upper.slice(0, 5);
}

function buildThumbnailBands(fingerprint?: string) {
  const tokens = (fingerprint || '')
    .split('->')
    .map((s) => s.trim())
    .filter(Boolean);

  // Deduplicate repeated tokens while keeping order and skipping minor service strips
  const seen = new Set<string>();
  const unique: string[] = [];
  for (const t of tokens) {
    const u = t.toUpperCase();
    if (u === 'SIDE PASSAGE' || u === 'DRIVEWAY' || u.startsWith('DRESS')) continue;
    if (!seen.has(u)) {
      seen.add(u);
      unique.push(u);
    }
  }

  const rear: string[] = [];
  const core: string[] = [];
  const front: string[] = [];

  for (const room of unique) {
    if (room.includes('REAR') || room.includes('BEDROOM') || room.includes('BATH')) {
      if (rear.length < 4) rear.push(room);
    } else if (
      room.includes('FRONT') ||
      room.includes('PORCH') ||
      room.includes('DRAWING')
    ) {
      if (front.length < 4) front.push(room);
    } else {
      if (core.length < 4) core.push(room);
    }
  }

  return [
    { name: 'rear', rooms: rear.length ? rear : unique.slice(0, 2) },
    { name: 'core', rooms: core },
    { name: 'front', rooms: front },
  ].filter((b) => b.rooms.length > 0);
}

function MiniPlanThumbnail({
  fingerprint,
  selected,
}: {
  fingerprint?: string;
  selected: boolean;
}) {
  const bands = buildThumbnailBands(fingerprint);
  const width = 180;
  const height = 96;
  const pad = 6;
  const innerW = width - pad * 2;
  const innerH = height - pad * 2;
  const gap = 3;

  if (bands.length === 0) {
    return (
      <div className="h-24 w-full rounded-md border border-dashed border-line bg-surface-2 flex items-center justify-center text-[11px] text-ink-500">
        Zoning preview
      </div>
    );
  }

  const rowH = (innerH - gap * (bands.length - 1)) / bands.length;

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      className="w-full h-24 rounded-md border border-line bg-surface-2"
      role="img"
      aria-label="Schematic floor plan zoning thumbnail"
    >
      <rect
        x={pad - 2}
        y={pad - 2}
        width={innerW + 4}
        height={innerH + 4}
        rx={3}
        fill="none"
        stroke={selected ? 'var(--accent)' : 'var(--line)'}
        strokeWidth={selected ? 1.5 : 1}
      />
      {bands.map((band, rowIdx) => {
        const y = pad + rowIdx * (rowH + gap);
        const cols = band.rooms.length;
        const colW = (innerW - gap * (cols - 1)) / cols;
        return band.rooms.map((room, colIdx) => {
          const x = pad + colIdx * (colW + gap);
          const isOpen = room.includes('COURTYARD') || room.includes('LAWN');
          const isCore = room.includes('STAIR') || room.includes('PORCH');
          return (
            <g key={`${band.name}-${room}-${colIdx}`}>
              <rect
                x={x}
                y={y}
                width={colW}
                height={rowH}
                rx={2}
                fill={
                  isOpen
                    ? 'var(--accent-soft, rgba(16, 185, 129, 0.14))'
                    : isCore
                      ? 'var(--surface-3, var(--surface-1))'
                      : 'var(--surface-1)'
                }
                stroke={isOpen ? 'var(--accent)' : 'var(--line)'}
                strokeDasharray={isOpen ? '2 2' : undefined}
                strokeWidth={0.8}
              />
              <text
                x={x + colW / 2}
                y={y + rowH / 2 + 2.5}
                textAnchor="middle"
                fontSize={cols >= 4 ? 6.5 : 7.5}
                fontWeight={600}
                fill="currentColor"
                className="text-ink-800"
              >
                {shortRoomTag(room)}
              </text>
            </g>
          );
        });
      })}
    </svg>
  );
}

export interface LayoutOptionsPickerProps {
  options: LayoutOptionItem[];
  selectedVariant: number;
  onSelectVariant: (variantIndex: number) => void;
  loading?: boolean;
  error?: string | null;
  onRetry?: () => void;
  compact?: boolean;
  disabled?: boolean;
  title?: string;
  subtitle?: string;
}

export const LayoutOptionsPicker: React.FC<LayoutOptionsPickerProps> = ({
  options,
  selectedVariant,
  onSelectVariant,
  loading = false,
  error = null,
  onRetry,
  compact = false,
  disabled = false,
  title = 'Choose your layout',
  subtitle = 'Each is a finished plan that passed the setback and room checks. We build the one you pick.',
}) => {
  if (loading && options.length === 0) {
    return (
      <div className="rounded-[12px] border border-line bg-surface p-5 space-y-4" aria-busy="true">
        <p className="flex items-center gap-2 text-sm text-ink-900">
          <Loader2 className="h-4 w-4 animate-spin text-accent" />
          Planning different layouts for your plot. This takes about 20 seconds.
        </p>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {[0, 1, 2].map((idx) => (
            <div key={idx} className="h-80 animate-pulse rounded-[10px] border border-line bg-[var(--surface-2)]" />
          ))}
        </div>
      </div>
    );
  }

  if (error && options.length === 0) {
    return (
      <div
        data-testid="layout-options-error"
        className="rounded-xl border border-line bg-surface p-3.5 flex flex-wrap items-center justify-between gap-2 text-xs text-ink-700"
      >
        <span>{error}</span>
        {onRetry && (
          <button
            type="button"
            onClick={onRetry}
            disabled={disabled}
            className="px-2.5 py-1 rounded-md border border-line bg-surface-2 hover:border-ink-500 font-semibold text-ink-900 cursor-pointer"
          >
            Retry
          </button>
        )}
      </div>
    );
  }

  if (options.length === 0) return null;

  return (
    <section className="rounded-[12px] border border-line bg-surface p-4 sm:p-5 space-y-4" data-testid="layout-options-picker" aria-label={title}>
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div className="space-y-1">
          <h3 className="text-lg font-semibold text-ink-900">{title}</h3>
          {!compact && <p className="max-w-[60ch] text-sm text-[var(--text-2)]">{subtitle}</p>}
        </div>
        {loading && (
          <span className="inline-flex items-center gap-1.5 text-sm text-[var(--muted)]">
            <Loader2 className="h-4 w-4 animate-spin" />
            Planning more
          </span>
        )}
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {options.map((opt) => {
          const on = opt.variant_index === selectedVariant;
          return (
            <article
              key={opt.option_id || opt.variant_index}
              className={`flex flex-col gap-3 rounded-[10px] border p-3 transition-colors ${on ? 'border-accent bg-accent-soft' : 'border-line bg-[var(--surface-2)] hover:border-[var(--muted)]'}`}
            >
              <header className="flex items-start justify-between gap-2">
                <div>
                  <p className="text-base font-semibold text-ink-900">{opt.label || `Layout ${String.fromCharCode(65 + opt.variant_index)}`}</p>
                  <p className="text-sm text-[var(--text-2)]">{formatConceptLabel(opt.concept)}</p>
                </div>
                {opt.front && (
                  <span className="flex shrink-0 overflow-hidden rounded-full border border-line" title={`Front: ${opt.front.label}`} aria-label={`Front colours: ${opt.front.label}`}>
                    {[opt.front.wall, opt.front.base, opt.front.accent].map((c, i) => (
                      <span key={i} className="h-5 w-5" style={{ background: c }} />
                    ))}
                  </span>
                )}
              </header>

              {opt.plan?.length && opt.plot ? (
                <MiniPlan floors={opt.plan} plot={opt.plot} label={opt.label} />
              ) : (
                <MiniPlanThumbnail fingerprint={opt.rooms_fingerprint} selected={on} />
              )}

              {opt.points && opt.points.length > 0 && (
                <ul className="space-y-1 text-sm text-ink-900">
                  {opt.points.map((t) => <li key={t}>{t}</li>)}
                </ul>
              )}
              {opt.facts && (
                <dl className="grid grid-cols-2 gap-x-3 gap-y-1 border-t border-line pt-2 text-sm">
                  <dt className="text-[var(--muted)]">Covered area</dt>
                  <dd className="text-right tabular-nums text-ink-900">{opt.facts.covered_sqft.toLocaleString('en-PK')} sq ft</dd>
                  {opt.facts.lounge && (<><dt className="text-[var(--muted)]">Lounge</dt><dd className="text-right tabular-nums text-ink-900">{opt.facts.lounge}</dd></>)}
                  {opt.facts.largest_bedroom && (<><dt className="text-[var(--muted)]">Main bedroom</dt><dd className="text-right tabular-nums text-ink-900">{opt.facts.largest_bedroom}</dd></>)}
                </dl>
              )}
              <button
                type="button"
                disabled={disabled}
                aria-pressed={on}
                data-testid={`layout-option-${opt.variant_index}`}
                onClick={() => onSelectVariant(opt.variant_index)}
                className={`mt-auto inline-flex min-h-11 w-full cursor-pointer items-center justify-center gap-2 rounded-[8px] border text-sm font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-60 ${
                  on ? 'border-transparent bg-accent text-[var(--on-accent)]' : 'border-line text-ink-900 hover:border-accent'
                }`}
              >
                {on && <Check className="h-4 w-4" />}
                {on ? 'Selected' : 'Choose this layout'}
              </button>
            </article>
          );
        })}
      </div>
    </section>
  );
};
