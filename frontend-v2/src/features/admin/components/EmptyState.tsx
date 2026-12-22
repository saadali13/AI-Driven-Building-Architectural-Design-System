import React from 'react';
import { Inbox } from 'lucide-react';
import { Card } from '../../../design-system';

export const EmptyState: React.FC<{
  title: string;
  description: string;
  action?: React.ReactNode;
}> = ({ title, description, action }) => (
  <Card padding="lg" className="rounded-[12px] border-[var(--border)] bg-white text-center space-y-3 py-10">
    <div className="mx-auto h-11 w-11 rounded-full bg-[#FAF8F5] border border-[var(--border)] flex items-center justify-center text-[var(--text-2)]">
      <Inbox className="h-5 w-5" aria-hidden="true" />
    </div>
    <div className="space-y-1 max-w-md mx-auto">
      <h3 className="text-sm font-bold text-ink-900">{title}</h3>
      <p className="text-xs text-[var(--text-2)] leading-relaxed">{description}</p>
    </div>
    {action && <div className="pt-1">{action}</div>}
  </Card>
);
