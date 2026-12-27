import React, { useEffect, useState } from 'react';
import { SETBACK_SIDES, Setbacks } from './briefText';

const NAMES = { front: 'Front', rear: 'Back', left: 'Left', right: 'Right' } as const;
const num = (v: string) => (v.trim() === '' ? null : Number(v));

/** Four small boxes in feet. What is half typed ("5.") stays in the box; only real numbers go out. */
export const SetbackInputs: React.FC<{ value: Setbacks; onChange: (v: Setbacks) => void }> = ({ value, onChange }) => {
  const [typed, setTyped] = useState<Setbacks>(value);
  useEffect(() => {
    setTyped((t) => (SETBACK_SIDES.every((k) => num(t[k]) === num(value[k])) ? t : value));
  }, [value.front, value.rear, value.left, value.right]); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
      {SETBACK_SIDES.map((k) => (
        <label key={k} className="block text-xs font-medium text-[var(--muted)]">
          {NAMES[k]} (ft)
          <input
            type="number"
            inputMode="decimal"
            min={0}
            max={60}
            step={0.5}
            value={typed[k]}
            onChange={(e) => {
              const next = { ...typed, [k]: e.target.value };
              setTyped(next);
              onChange(next);
            }}
            placeholder="By rule"
            className="mt-1 h-11 w-full rounded-[10px] border border-[var(--border)] bg-[var(--surface-2)] px-3 text-sm text-[var(--ink)] placeholder:text-[var(--muted-2)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent)]"
          />
        </label>
      ))}
    </div>
  );
};
