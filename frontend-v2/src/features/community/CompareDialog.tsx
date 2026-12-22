import React from 'react';
import { Modal, Button } from '../../design-system';
import { Avatar, RatingLine, VerifiedBadge, firstSentence, formatDate, ownerName } from './proUi';

/** Side-by-side view of 2-3 professionals the homeowner picked, so the choice is made on the same facts. */
export const CompareDialog: React.FC<{
  items: any[];
  open: boolean;
  onClose: () => void;
  onChoose: (id: string | number) => void;
}> = ({ items, open, onClose, onChoose }) => {
  const rows: Array<{ label: string; render: (l: any) => React.ReactNode }> = [
    {
      label: 'Verified',
      render: (l) =>
        l.verified ? (
          <div className="space-y-1">
            <VerifiedBadge verified={l.verified} />
            {l.verified?.valid_until && (
              <p className="text-[11px] text-[var(--text-2)]">until {formatDate(l.verified.valid_until)}</p>
            )}
          </div>
        ) : (
          <span className="text-xs text-[var(--text-2)]">Not verified</span>
        ),
    },
    { label: 'Rating', render: (l) => <RatingLine listing={l} /> },
    { label: 'City', render: (l) => <span className="text-sm text-ink-900">{l.city || 'Pakistan'}</span> },
    {
      label: 'Fees',
      render: (l) => <span className="text-sm text-ink-900">{l.price_text || <span className="text-[var(--text-2)]">Ask them</span>}</span>,
    },
    {
      label: 'On ArchiCraft since',
      render: (l) => <span className="text-sm text-ink-900">{formatDate(l.created_at) || '-'}</span>,
    },
    {
      label: 'About',
      render: (l) => <p className="text-xs text-ink-900/80 leading-relaxed">{firstSentence(l.description, 180)}</p>,
    },
  ];

  return (
    <Modal open={open} onClose={onClose} title="Compare professionals" description="The same facts for each, side by side." size="lg">
      <div className="overflow-x-auto -mx-1">
        <table className="w-full min-w-[560px] border-separate border-spacing-0 text-left">
          <caption className="sr-only">Comparison of the selected professionals</caption>
          <thead>
            <tr>
              <th scope="col" className="w-32" />
              {items.map((l) => (
                <th key={String(l.id)} scope="col" className="px-3 pb-4 align-bottom font-normal">
                  <div className="flex items-center gap-2.5">
                    <Avatar name={ownerName(l)} size={36} />
                    <div className="min-w-0">
                      <p className="text-sm font-bold text-ink-900 leading-tight break-words">{l.title}</p>
                      <p className="text-[11px] text-[var(--text-2)] truncate">{ownerName(l)}</p>
                    </div>
                  </div>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.label}>
                <th scope="row" className="py-3 pr-3 align-top text-[11px] font-semibold uppercase tracking-wide text-[var(--text-2)] border-t border-[var(--border)]">
                  {r.label}
                </th>
                {items.map((l) => (
                  <td key={String(l.id)} className="px-3 py-3 align-top border-t border-[var(--border)]">
                    {r.render(l)}
                  </td>
                ))}
              </tr>
            ))}
            <tr>
              <td />
              {items.map((l) => (
                <td key={String(l.id)} className="px-3 pt-4">
                  <Button variant="primary" size="sm" className="w-full" onClick={() => onChoose(l.id)}>
                    Choose {ownerName(l).split(' ')[0]}
                  </Button>
                </td>
              ))}
            </tr>
          </tbody>
        </table>
      </div>
    </Modal>
  );
};
