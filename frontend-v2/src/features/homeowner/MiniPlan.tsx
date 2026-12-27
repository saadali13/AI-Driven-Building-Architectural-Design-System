import React, { useState } from 'react';
import type { LayoutPlanFloor } from '../../services/apiService';

/** The layout's real plan at a small size: rooms at their true place and proportion, street at the bottom. */

const FILL: Record<string, string> = {
  bedroom: '#D9E4EA', lounge: '#EFE3CC', drawing: '#E9D9D2', dining: '#EFE3CC', kitchen: '#DCE8D3', bath: '#CFE0E3',
  dressing: '#E3E1EC', stair: '#C9CCCF', porch: '#D5D2CA', study: '#E3E1EC', prayer: '#E3E1EC', servant: '#DDD8CE', store: '#DDD8CE',
  laundry: '#CFE0E3',
};
const OUTSIDE = ['outdoor', 'lawn', 'open', 'void', 'ots', 'pool', 'terrace', 'garden', 'balcony'];

const short = (n: string) => {
  const u = n.toUpperCase();
  if (u.includes('LOUNGE')) return 'Lounge';
  if (u.includes('DRAWING')) return 'Drawing';
  if (u.includes('KITCHEN')) return 'Kitchen';
  if (u.includes('PORCH')) return 'Porch';
  if (u.includes('STAIR') || u.includes('MUMTY')) return 'Stairs';
  if (u.includes('DINING')) return 'Dining';
  if (u.includes('COURT')) return 'Court';
  if (u.includes('SERVANT')) return 'Servant';
  if (u.includes('STUDY')) return 'Study';
  if (u.includes('PRAYER')) return 'Prayer';
  if (u.includes('TERRACE')) return 'Terrace';
  const bed = u.match(/BEDROOM\s*(\d+)/);
  return bed ? `Bed ${bed[1]}` : '';
};

export const FLOOR_NAMES = ['Ground', 'First', 'Second', 'Third'];

export const MiniPlan: React.FC<{
  floors: LayoutPlanFloor[];
  plot: { w: number; l: number };
  className?: string;
  label?: string;
}> = ({ floors, plot, className = '', label = 'Floor plan' }) => {
  const usable = floors.filter((f) => !/roof/i.test(f.label || ''));
  const shown = usable.length ? usable : floors;
  const [lv, setLv] = useState(shown[0]?.level ?? 0);
  const floor = shown.find((f) => f.level === lv) || shown[0];
  if (!floor) return null;
  const { w, l } = plot;
  return (
    <div className={`space-y-2 ${className}`}>
      <div className="paper-card overflow-hidden rounded-[8px] bg-[#F6F3EC]">
        <svg viewBox={`-1.5 -1.5 ${w + 3} ${l + 5.5}`} className="block h-64 w-full" role="img" aria-label={`${label}, ${FLOOR_NAMES[floor.level] || 'upper'} floor`}>
          <rect x={0} y={0} width={w} height={l} fill="#E7E9DD" stroke="#9AA39A" strokeWidth={0.25} strokeDasharray="1 0.7" />
          {floor.rooms.map((r, i) => {
            const open = OUTSIDE.includes(r.c);
            const y = l - r.y - r.l;
            const green = open && /LAWN|COURT|GARDEN/i.test(r.n);
            const t = short(r.n);
            const fs = Math.min(2.3, r.w / Math.max(3.4, t.length * 0.62), r.l / 1.7);
            return (
              <g key={`${r.n}-${i}`}>
                <polygon
                  points={(r.p || [[r.x, r.y], [r.x + r.w, r.y], [r.x + r.w, r.y + r.l], [r.x, r.y + r.l]]).map(([px, py]) => `${px},${l - py}`).join(' ')}
                  fill={green ? '#C8D8B4' : open ? '#ECEBE4' : FILL[r.c] || '#E5E1D8'}
                  stroke={open ? 'none' : '#2B353C'}
                  strokeWidth={0.55}
                />
                {t && fs > 0.95 && (
                  <text x={r.x + r.w / 2} y={y + r.l / 2 + fs * 0.36} textAnchor="middle" fontSize={fs} fontWeight={600} fill="#22303A">{t}</text>
                )}
              </g>
            );
          })}
          <rect x={-1.5} y={l + 1} width={w + 3} height={3} fill="#C9CBCB" />
          <text x={w / 2} y={l + 3.1} textAnchor="middle" fontSize={1.7} fill="#55616A">Road</text>
        </svg>
      </div>
      {shown.length > 1 && (
        <div className="flex gap-1" role="group" aria-label="Floor">
          {shown.map((f) => (
            <button
              key={f.level}
              type="button"
              aria-pressed={f.level === floor.level}
              onClick={(e) => { e.stopPropagation(); setLv(f.level); }}
              className={`min-h-9 flex-1 cursor-pointer rounded-[6px] border px-2 text-xs font-medium transition-colors ${
                f.level === floor.level ? 'border-[var(--muted)] bg-[var(--surface-2)] text-ink-900' : 'border-line text-[var(--muted)] hover:text-ink-900'
              }`}
            >
              {FLOOR_NAMES[f.level] || `Floor ${f.level}`}
            </button>
          ))}
        </div>
      )}
    </div>
  );
};
