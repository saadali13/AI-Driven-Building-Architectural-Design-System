import React from 'react';

export interface LineSeries {
  name: string;
  color: string;
  values: number[];
}

export const LineChart: React.FC<{
  labels: string[];
  series: LineSeries[];
  height?: number;
}> = ({ labels, series, height = 180 }) => {
  const w = 520;
  const h = height;
  const pad = 24;
  const allVals = series.flatMap((s) => s.values);
  const maxVal = Math.max(1, ...allVals);
  const count = Math.max(1, labels.length);

  const buildPath = (vals: number[]) =>
    vals
      .map((v, i) => {
        const x = pad + (count <= 1 ? 0 : (i / (count - 1)) * (w - pad * 2));
        const y = h - pad - (v / maxVal) * (h - pad * 2);
        return `${i === 0 ? 'M' : 'L'}${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(' ');

  return (
    <div className="space-y-2">
      <svg viewBox={`0 0 ${w} ${h}`} className="w-full overflow-visible" role="img" aria-label="Trend line chart">
        {[0, 0.5, 1].map((t) => {
          const y = h - pad - t * (h - pad * 2);
          return (
            <line
              key={t}
              x1={pad}
              y1={y}
              x2={w - pad}
              y2={y}
              stroke="#E5E1DA"
              strokeWidth="1"
              strokeDasharray="3 3"
            />
          );
        })}
        {series.map((s) => (
          <path
            key={s.name}
            d={buildPath(s.values)}
            fill="none"
            stroke={s.color}
            strokeWidth="2.2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        ))}
      </svg>
      <div className="flex flex-wrap items-center justify-between gap-2 text-[10px] text-[var(--text-2)]">
        <div className="flex items-center gap-3">
          {series.map((s) => (
            <span key={s.name} className="inline-flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full" style={{ backgroundColor: s.color }} />
              {s.name}
            </span>
          ))}
        </div>
        {labels.length > 0 && (
          <span className="font-mono">
            {labels[0]} → {labels[labels.length - 1]}
          </span>
        )}
      </div>
    </div>
  );
};

export const BarChart: React.FC<{
  items: Array<{ label: string; value: number; secondary?: number }>;
  height?: number;
}> = ({ items, height = 160 }) => {
  const w = 520;
  const h = height;
  const pad = 20;
  const maxVal = Math.max(1, ...items.map((i) => i.value));
  const barW = Math.max(6, (w - pad * 2) / Math.max(1, items.length) - 4);

  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="w-full" role="img" aria-label="Bar chart">
      {items.map((item, idx) => {
        const x = pad + idx * ((w - pad * 2) / Math.max(1, items.length));
        const barH = (item.value / maxVal) * (h - pad * 2);
        const y = h - pad - barH;
        return (
          <g key={`${item.label}-${idx}`}>
            <rect x={x} y={y} width={barW} height={barH} rx={3} fill="#0F766E" opacity={0.85} />
            <title>{`${item.label}: ${item.value}`}</title>
          </g>
        );
      })}
    </svg>
  );
};

export const StackedBarChart: React.FC<{
  items: Array<{
    label: string;
    segments: Array<{ name: string; value: number; color: string }>;
  }>;
  height?: number;
}> = ({ items, height = 170 }) => {
  const w = 520;
  const h = height;
  const pad = 20;
  const maxTotal = Math.max(1, ...items.map((i) => i.segments.reduce((a, s) => a + s.value, 0)));
  const slot = (w - pad * 2) / Math.max(1, items.length);
  const barW = Math.max(6, slot - 4);

  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="w-full" role="img" aria-label="Stacked bar chart">
      {items.map((item, idx) => {
        const x = pad + idx * slot;
        let currentY = h - pad;
        return (
          <g key={`${item.label}-${idx}`}>
            {item.segments.map((seg) => {
              const segH = (seg.value / maxTotal) * (h - pad * 2);
              currentY -= segH;
              return (
                <rect key={seg.name} x={x} y={currentY} width={barW} height={segH} fill={seg.color}>
                  <title>{`${item.label} · ${seg.name}: ${seg.value}`}</title>
                </rect>
              );
            })}
          </g>
        );
      })}
    </svg>
  );
};

export const DonutChart: React.FC<{
  slices: Array<{ label: string; value: number; color: string }>;
}> = ({ slices }) => {
  const total = Math.max(1, slices.reduce((acc, s) => acc + s.value, 0));
  const r = 42;
  const c = 2 * Math.PI * r;
  const segments = slices.reduce<Array<{ label: string; value: number; color: string; dash: string; offset: number }>>(
    (acc, s) => {
      const prevEnd = acc.length > 0 ? acc[acc.length - 1].offset + (acc[acc.length - 1].value / total) * c : 0;
      const frac = s.value / total;
      acc.push({ ...s, dash: `${frac * c} ${c}`, offset: prevEnd });
      return acc;
    },
    []
  );

  return (
    <div className="flex flex-wrap items-center gap-5">
      <svg width="112" height="112" viewBox="0 0 112 112" role="img" aria-label="Breakdown donut chart">
        <circle cx="56" cy="56" r={r} fill="none" stroke="#E5E1DA" strokeWidth="14" />
        {segments.map((s) => (
          <circle
            key={s.label}
            cx="56"
            cy="56"
            r={r}
            fill="none"
            stroke={s.color}
            strokeWidth="14"
            strokeDasharray={s.dash}
            strokeDashoffset={-s.offset}
            transform="rotate(-90 56 56)"
          />
        ))}
      </svg>
      <div className="space-y-1.5 text-xs">
        {slices.map((s) => (
          <div key={s.label} className="flex items-center gap-2">
            <span className="h-2.5 w-2.5 rounded-full shrink-0" style={{ backgroundColor: s.color }} />
            <span className="text-ink-700">{s.label}</span>
            <span className="font-mono font-semibold text-ink-900">{s.value}</span>
          </div>
        ))}
      </div>
    </div>
  );
};

export const Donut = DonutChart;

export const FunnelChart: React.FC<{
  steps: Array<{ label: string; count: number }>;
}> = ({ steps }) => {
  const max = Math.max(1, steps[0]?.count ?? 1);
  return (
    <div className="space-y-2.5" role="img" aria-label="Conversion funnel">
      {steps.map((step, idx) => {
        const pctOfTop = (step.count / max) * 100;
        const prev = idx > 0 ? steps[idx - 1].count : step.count;
        const dropPct = idx > 0 && prev > 0 ? ((prev - step.count) / prev) * 100 : 0;
        return (
          <div key={step.label} className="space-y-1 text-xs">
            <div className="flex items-center justify-between gap-2">
              <span className="font-medium text-ink-900">{step.label}</span>
              <span className="font-mono text-[var(--text-2)]">
                {step.count.toLocaleString('en-PK')}
                {idx > 0 ? ` (−${dropPct.toFixed(1)}%)` : ''}
              </span>
            </div>
            <div className="h-3 rounded-full bg-[#FAF8F5] overflow-hidden border border-[var(--border)]">
              <div
                className="h-full bg-[var(--primary)] transition-all"
                style={{ width: `${Math.max(2, pctOfTop)}%` }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
};
