import React from 'react';
import { Check, Loader2 } from 'lucide-react';
import type { LayoutOptionItem } from '../../services/apiService';

const CONCEPT_LABELS: Record<string, string> = {
  classic: 'Classic band plan',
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
  title = 'Choose a layout concept',
  subtitle = 'Select Layout A, B, or C to preview a distinct room arrangement for your brief.',
}) => {
  if (loading && options.length === 0) {
    return (
      <div className="rounded-xl border border-line bg-surface p-4 space-y-3">
        <div className="flex items-center gap-2 text-xs font-medium text-ink-700">
          <Loader2 className="h-3.5 w-3.5 animate-spin text-accent" />
          Preparing Layout A / B / C options...
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          {[0, 1, 2].map((idx) => (
            <div
              key={idx}
              className="h-36 rounded-lg border border-line bg-surface-2 animate-pulse"
            />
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
    <div
      className={
        compact
          ? 'rounded-xl border border-line bg-surface p-3 space-y-2.5'
          : 'rounded-xl border border-line bg-surface p-4 space-y-3'
      }
      data-testid="layout-options-picker"
    >
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-1">
        <div>
          <h3 className="text-sm font-semibold text-ink-900">{title}</h3>
          {!compact && <p className="text-xs text-ink-600">{subtitle}</p>}
        </div>
        {loading && (
          <span className="inline-flex items-center gap-1.5 text-[11px] text-ink-500">
            <Loader2 className="h-3 w-3 animate-spin" />
            Refreshing...
          </span>
        )}
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        {options.map((opt) => {
          const isSelected = opt.variant_index === selectedVariant;
          const conceptTitle = formatConceptLabel(opt.concept);
          return (
            <button
              key={opt.variant_index}
              type="button"
              disabled={disabled}
              aria-pressed={isSelected}
              data-testid={`layout-option-${opt.variant_index}`}
              onClick={() => onSelectVariant(opt.variant_index)}
              className={[
                'text-left rounded-lg border p-3 transition-all flex flex-col gap-2',
                'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
                isSelected
                  ? 'border-accent bg-accent-soft/20 ring-1 ring-accent'
                  : 'border-line bg-surface-2/50 hover:border-ink-500 hover:bg-surface-2',
                disabled ? 'opacity-60 cursor-not-allowed' : 'cursor-pointer',
              ].join(' ')}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="inline-flex items-center rounded-md bg-surface-2 border border-line px-2 py-0.5 text-[11px] font-semibold text-ink-800">
                  {opt.label || `Layout ${String.fromCharCode(65 + opt.variant_index)}`}
                </span>
                {isSelected && (
                  <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-accent">
                    <Check className="h-3.5 w-3.5" />
                    Selected
                  </span>
                )}
              </div>

              <div className="text-sm font-semibold text-ink-900 leading-snug">
                {conceptTitle}
              </div>

              <MiniPlanThumbnail
                fingerprint={opt.rooms_fingerprint}
                selected={isSelected}
              />

              <div className="flex flex-wrap items-center justify-between gap-x-2 gap-y-1 text-[11px] text-ink-600">
                <span>
                  {typeof opt.room_count === 'number'
                    ? `${opt.room_count} spaces`
                    : 'Validated plan'}
                </span>
                {opt.porch && (
                  <span className="truncate">Porch: {opt.porch}</span>
                )}
              </div>
              {opt.corridor_fallback && (
                <div className="text-[10px] text-ink-500">
                  Uses compact corridor access
                </div>
              )}
            </button>
          );
        })}
      </div>
    </div>
  );
};
