import React from 'react';

export const DiffView: React.FC<{
  diff?: Record<string, { old: unknown; new: unknown }> | null;
}> = ({ diff }) => {
  if (!diff || Object.keys(diff).length === 0) {
    return <p className="text-xs text-[var(--text-2)]">No field-level changes recorded.</p>;
  }

  const formatVal = (v: unknown) => {
    if (v === null || v === undefined) return '—';
    if (typeof v === 'object') return JSON.stringify(v);
    return String(v);
  };

  return (
    <div className="overflow-x-auto rounded-[8px] border border-[var(--border)] bg-white">
      <table className="w-full text-xs">
        <thead className="bg-[#FAF8F5] border-b border-[var(--border)] text-[var(--text-2)]">
          <tr>
            <th className="py-2 px-3 text-left font-semibold">Field</th>
            <th className="py-2 px-3 text-left font-semibold">Before</th>
            <th className="py-2 px-3 text-left font-semibold">After</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-[var(--border)]">
          {Object.entries(diff).map(([field, change]) => (
            <tr key={field}>
              <td className="py-2 px-3 font-mono text-ink-900 font-medium">{field}</td>
              <td className="py-2 px-3 font-mono text-rose-700 bg-rose-50/40 break-all">
                {formatVal(change.old)}
              </td>
              <td className="py-2 px-3 font-mono text-emerald-800 bg-emerald-50/40 break-all">
                {formatVal(change.new)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};
