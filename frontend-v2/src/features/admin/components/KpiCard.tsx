import React, { useEffect, useState } from 'react';
import { useTheme } from '../../../design-system';
import Counter from '../../../components/reactbits/Counter/Counter';
import SpotlightCard from '../../../components/reactbits/SpotlightCard/SpotlightCard';
import { formatNumber } from './formatters';

export const KpiCard: React.FC<{
  label: string;
  value: number | null | undefined;
  suffix?: string;
  decimals?: number;
  sublabel?: string;
  delta?: number;
  sparkline?: number[];
  tone?: 'default' | 'success' | 'warning' | 'danger';
}> = ({ label, value, suffix = '', decimals = 0, sublabel, delta, sparkline, tone = 'default' }) => {
  const isNullish = value === null || value === undefined || !Number.isFinite(value);
  const numericVal = isNullish ? 0 : (value as number);
  const [display, setDisplay] = useState(numericVal);

  useEffect(() => {
    if (isNullish) return;
    const reduced =
      typeof window !== 'undefined' &&
      window.matchMedia &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    let frame = 0;
    const duration = reduced ? 0 : 350;
    const start = performance.now();
    const tick = (now: number) => {
      const t = duration === 0 ? 1 : Math.min(1, (now - start) / duration);
      setDisplay(numericVal * t);
      if (t < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [numericVal, isNullish]);

  const toneClass =
    tone === 'success'
      ? 'text-[var(--success)]'
      : tone === 'warning'
        ? 'text-[var(--warning)]'
        : tone === 'danger'
          ? 'text-[var(--danger)]'
          : 'text-ink-900';

  const sparkPath = (() => {
    if (!sparkline || sparkline.length < 2) return null;
    const max = Math.max(1, ...sparkline);
    const min = Math.min(0, ...sparkline);
    const span = Math.max(1, max - min);
    return sparkline
      .map((v, i) => {
        const x = (i / (sparkline.length - 1)) * 72;
        const y = 20 - ((v - min) / span) * 18;
        return `${i === 0 ? 'M' : 'L'}${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(' ');
  })();

  const { resolved: themeMode } = useTheme();
  return (
    <SpotlightCard
      theme={themeMode}
      spotlightColor="rgba(15, 118, 110, 0.14)"
      intensity={0.14}
      borderGlow={0.4}
      className="!rounded-[12px] !p-4 bg-white border border-[var(--border)] space-y-1.5 transition-transform duration-200 hover:-translate-y-0.5"
    >
      <div className="flex items-center justify-between gap-2">
        <p className="text-[11px] font-semibold uppercase tracking-wide text-[var(--text-2)]">{label}</p>
        {typeof delta === 'number' && Number.isFinite(delta) && (
          <span
            className={`text-[11px] font-mono font-semibold ${
              delta >= 0 ? 'text-[var(--success)]' : 'text-[var(--danger)]'
            }`}
          >
            {delta >= 0 ? `+${delta.toFixed(1)}%` : `${delta.toFixed(1)}%`}
          </span>
        )}
      </div>
      <div className="flex items-end justify-between gap-2">
        <div className={`text-2xl font-bold tabular-nums ${toneClass}`}>
          {isNullish ? (
            '—'
          ) : decimals === 0 && !suffix ? (
            <Counter value={Math.round(numericVal)} fontSize={24} fontWeight={700} />
          ) : (
            `${formatNumber(display, decimals)}${suffix}`
          )}
        </div>
        {sparkPath && (
          <svg width="72" height="22" viewBox="0 0 72 22" className="shrink-0" aria-hidden="true">
            <path d={sparkPath} fill="none" stroke="#0F766E" strokeWidth="1.75" strokeLinecap="round" />
          </svg>
        )}
      </div>
      {sublabel && <p className="text-[11px] text-[var(--text-2)]">{sublabel}</p>}
    </SpotlightCard>
  );
};
