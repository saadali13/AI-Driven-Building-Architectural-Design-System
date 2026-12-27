import React from 'react';
import type { BriefReading } from './BriefReviewGate';
import { getPlot } from './briefText';

const ft = (v: number) => {
  const n = Math.round(v * 12);
  return n % 12 ? `${Math.floor(n / 12)}'-${n % 12}"` : `${n / 12}'`;
};

/** The plot to scale with the road, the by-law setbacks and the area left to build on. Setbacks are the server's. */
export const PlotPreview: React.FC<{ prompt: string; reading: BriefReading | null; waiting?: string }> = ({ prompt, reading, waiting }) => {
  const typed = getPlot(prompt);
  const fresh = reading?.plot?.width_ft && reading?.plot?.length_ft &&
    (!typed || (Math.abs(typed.w - reading.plot.width_ft) < 0.5 && Math.abs(typed.l - reading.plot.length_ft) < 0.5))
    ? reading : null;
  const w = typed?.w ?? fresh?.plot?.width_ft;
  const l = typed?.l ?? fresh?.plot?.length_ft;
  if (!w || !l) {
    return (
      <div className="flex aspect-[4/3] items-center justify-center rounded-[12px] border border-dashed border-[var(--border)] bg-[var(--surface-2)] p-6 text-center text-sm text-[var(--muted)]">
        Pick a plot size and it is drawn here with its setbacks.
      </div>
    );
  }
  // where one may build, from the server (by-laws, corner strip, the person's own setbacks); y runs from the road
  const sb = fresh?.feasibility?.envelope;
  const front = sb?.y0 ?? 0, rear = sb ? l - sb.y1 : 0, left = sb?.x0 ?? 0, right = sb ? w - sb.x1 : 0;
  const bw = sb ? sb.x1 - sb.x0 : 0, bl = sb ? sb.y1 - sb.y0 : 0;
  const S = 208 / Math.max(l, w * 0.9); // px per foot
  const PW = w * S, PL = l * S, ox = 180 - PW / 2, oy = 30;
  const area = fresh?.feasibility?.buildable_area_sqft ?? null;
  // an uneven plot is drawn with its real edges; a corner plot with its second road
  const outline = fresh?.plot?.outline?.length ? fresh.plot.outline : null;
  const pts = outline?.map(([x, y]) => `${ox + x * S},${oy + PL - y * S}`).join(' ');
  const edges = outline?.map((a, i) => {
    const b = outline[(i + 1) % outline.length];
    return { mx: ox + ((a[0] + b[0]) / 2) * S, my: oy + PL - ((a[1] + b[1]) / 2) * S, d: Math.hypot(a[0] - b[0], a[1] - b[1]) };
  });
  const link = fresh?.plot?.road_side;
  return (
    <figure className="overflow-hidden rounded-[12px] bg-[var(--paper)] text-[var(--on-paper)]">
      <svg viewBox="0 0 360 288" className="block w-full" role="img" aria-label={`Plot ${ft(w)} wide and ${ft(l)} deep${sb ? `, front setback ${ft(front)}, rear ${ft(rear)}, left ${ft(left)}, right ${ft(right)}` : ''}`}>
        <defs>
          <pattern id="nd-build" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
            <line x1="0" y1="0" x2="0" y2="7" stroke="#0C1115" strokeOpacity="0.16" strokeWidth="1.2" />
          </pattern>
        </defs>
        <rect x="0" y={oy + PL + 8} width="360" height="30" fill="#8F8F8A" />
        <line x1="0" x2="360" y1={oy + PL + 23} y2={oy + PL + 23} stroke="#EFEBE3" strokeWidth="1.5" strokeDasharray="14 10" />
        <text x="14" y={oy + PL + 19} fontSize="9.5" fill="#fff" dominantBaseline="middle">ROAD</text>
        {link && (
          <>
            <rect x={link === 'left' ? ox - 34 : ox + PW + 8} y="0" width="26" height={oy + PL + 10} fill="#8F8F8A" />
            <text fontSize="9" fill="#fff" textAnchor="middle" dominantBaseline="middle" transform={`translate(${link === 'left' ? ox - 21 : ox + PW + 21} ${oy + PL / 2}) rotate(-90)`}>LINK ROAD</text>
          </>
        )}
        {pts
          ? <polygon points={pts} fill="#C9D2AE" stroke="#0C1115" strokeWidth="1.8" strokeLinejoin="round" />
          : <rect x={ox} y={oy} width={PW} height={PL} fill="#C9D2AE" stroke="#0C1115" strokeWidth="1.8" />}
        {sb && (
          <>
            <rect x={ox + left * S} y={oy + rear * S} width={bw * S} height={bl * S} fill="#F7F4EC" />
            <rect x={ox + left * S} y={oy + rear * S} width={bw * S} height={bl * S} fill="url(#nd-build)" stroke="#A25A3E" strokeWidth="1.3" strokeDasharray="5 3" />
            {!outline && front * S > 10 && <text x={180} y={oy + PL - (front * S) / 2} fontSize="10" textAnchor="middle" dominantBaseline="middle">{ft(front)} front</text>}
            {!outline && rear * S > 10 && <text x={180} y={oy + (rear * S) / 2} fontSize="10" textAnchor="middle" dominantBaseline="middle">{ft(rear)} rear</text>}
            {[{ v: left, x: ox + (left * S) / 2 }, { v: right, x: ox + PW - (right * S) / 2 }].map((q, i) => (!outline && q.v * S > 7 ? (
              <text key={i} x={q.x} y={oy + PL / 2} fontSize="9" textAnchor="middle" dominantBaseline="middle" transform={`rotate(-90 ${q.x} ${oy + PL / 2})`}>{ft(q.v)}</text>
            ) : null))}
            <text x={ox + (left + bw / 2) * S} y={oy + (rear + bl / 2) * S - 6} fontSize="11" fontWeight="600" textAnchor="middle">Buildable</text>
            <text x={ox + (left + bw / 2) * S} y={oy + (rear + bl / 2) * S + 9} fontSize="10.5" textAnchor="middle">{ft(bw)} x {ft(bl)}</text>
          </>
        )}
        {edges?.map((e, i) => (e.d * S > 14 ? (
          <text key={i} x={e.mx} y={e.my} fontSize="10.5" fontWeight="600" textAnchor="middle" dominantBaseline="middle" paintOrder="stroke" stroke="#EFEBE3" strokeWidth="4">{ft(e.d)}</text>
        ) : null))}
        {!outline && <><g stroke="#0C1115" strokeWidth="1">
          <line x1={ox} x2={ox + PW} y1={oy - 9} y2={oy - 9} />
          <line x1={ox} x2={ox} y1={oy - 13} y2={oy - 5} />
          <line x1={ox + PW} x2={ox + PW} y1={oy - 13} y2={oy - 5} />
          {link !== 'right' && (
            <>
              <line x1={ox + PW + 11} x2={ox + PW + 11} y1={oy} y2={oy + PL} />
              <line x1={ox + PW + 7} x2={ox + PW + 15} y1={oy} y2={oy} />
              <line x1={ox + PW + 7} x2={ox + PW + 15} y1={oy + PL} y2={oy + PL} />
            </>
          )}
        </g>
        <text x={180} y={oy - 13} fontSize="11" fontWeight="600" textAnchor="middle" paintOrder="stroke" stroke="#EFEBE3" strokeWidth="4">{ft(w)}</text>
        <text x={link === 'right' ? ox + PW + 40 : ox + PW + 18} y={oy + PL / 2} fontSize="11" fontWeight="600" dominantBaseline="middle">{ft(l)}</text></>}
      </svg>
      <figcaption className="border-t border-black/10 px-3.5 py-2 text-xs">
        {sb
          ? `${fresh?.authority_name || 'By-law'} setbacks${fresh?.authority_assumed ? ' (assumed until you pick a city)' : ''}${area ? `. About ${Math.round(area).toLocaleString('en-PK')} sq ft to build on.` : '.'}`
          : fresh
            ? 'Choose your city or society above to see the setbacks on this plot.'
            : waiting || 'Reading the by-law setbacks...'}
      </figcaption>
    </figure>
  );
};
