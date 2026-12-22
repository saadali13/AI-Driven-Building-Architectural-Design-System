import React from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, CheckCircle2 } from 'lucide-react';
import { Card, PageHeader } from '../../design-system';
import { useAuth } from '../../auth/useAuth';

export interface PlannedPageProps {
  title: string;
  phase?: string;
  gapId?: string;
  description: string;
  plannedItems?: string[];
}

function getWorkingLinksForRole(role?: string): Array<{ label: string; to: string }> {
  if (role === 'architect') {
    return [
      { label: 'Architect Overview', to: '/app/architect' },
      { label: 'Open Design Reviews', to: '/app/architect/reviews' },
    ];
  }
  if (role === 'contractor') {
    return [
      { label: 'Approved Drawings', to: '/app/contractor/drawings' },
      { label: 'Bill of Quantities (BOQ)', to: '/app/contractor/boq' },
      { label: 'Material Estimation', to: '/app/contractor/materials' },
      { label: 'Labour Estimation', to: '/app/contractor/labour' },
    ];
  }
  if (role === 'provider') {
    return [{ label: 'Provider Overview', to: '/app/provider' }];
  }
  if (role === 'admin') {
    return [{ label: 'Admin Overview', to: '/app/admin' }];
  }
  return [
    { label: 'Create New Design', to: '/app/homeowner/new-design' },
    { label: 'My Projects', to: '/app/homeowner/projects' },
    { label: 'Saved Designs', to: '/app/homeowner/saved' },
    { label: 'Design History', to: '/app/homeowner/history' },
    { label: 'Help & Support', to: '/app/homeowner/help' },
  ];
}

export const PlannedPage: React.FC<PlannedPageProps> = ({
  title,
  description,
  plannedItems = [],
}) => {
  const { user } = useAuth();
  const links = getWorkingLinksForRole(user?.role);

  return (
    <div className="space-y-6 animate-fade-rise">
      <PageHeader
        title={title}
        description={description}
        badge={
          <span className="px-2.5 py-0.5 rounded-full bg-[var(--accent-soft)] text-[var(--accent)] text-[11px] font-semibold">
            Coming soon
          </span>
        }
      />

      <div className="grid lg:grid-cols-12 gap-6 max-w-5xl">
        <Card padding="lg" className="lg:col-span-7 space-y-5 bg-white">
          <div className="flex flex-col sm:flex-row sm:items-center gap-5">
            <svg
              viewBox="0 0 140 100"
              className="w-32 h-24 shrink-0 rounded-[10px] border border-[var(--border)] bg-[#FAF8F5] p-2"
              aria-hidden="true"
            >
              <rect x="18" y="18" width="104" height="64" rx="4" fill="#FFFFFF" stroke="#0F1B2D" strokeWidth="1.5" />
              <rect x="26" y="26" width="42" height="28" fill="#E6F4F1" stroke="#0F766E" strokeWidth="1.3" />
              <rect x="74" y="26" width="40" height="28" fill="#FAF8F5" stroke="#0F1B2D" strokeWidth="1.2" />
              <line x1="26" y1="66" x2="114" y2="66" stroke="#B4532A" strokeWidth="2" strokeDasharray="4 3" />
            </svg>
            <div className="space-y-2">
              <h2 className="text-base font-bold text-ink-900">{title} is on the way</h2>
              <p className="text-xs text-[var(--text-2)] leading-relaxed">
                {description} We are building this workflow with real backend persistence so nothing shown here uses placeholder or simulated data.
              </p>
            </div>
          </div>

          {plannedItems.length > 0 && (
            <div className="pt-4 border-t border-[var(--border)] space-y-2">
              <p className="text-xs font-semibold text-ink-900">What this module will include:</p>
              <ul className="space-y-1.5 text-xs text-[var(--text-2)]">
                {plannedItems.map((item) => (
                  <li key={item} className="flex items-start gap-2">
                    <CheckCircle2 className="h-3.5 w-3.5 text-[var(--primary)] shrink-0 mt-0.5" />
                    <span>{item}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </Card>

        <Card padding="lg" className="lg:col-span-5 bg-[#FAF8F5] space-y-3 h-fit">
          <h2 className="text-sm font-bold text-ink-900">What you can do today</h2>
          <p className="text-xs text-[var(--text-2)]">
            Jump straight into the live tools available in your workspace right now:
          </p>
          <div className="space-y-2 pt-1">
            {links.map((l) => (
              <Link
                key={l.to}
                to={l.to}
                className="flex items-center justify-between px-3 py-2.5 rounded-[8px] bg-white border border-[var(--border)] hover:border-[var(--primary)] hover:bg-[var(--primary-soft)]/40 text-xs font-semibold text-ink-900 transition-colors"
              >
                <span>{l.label}</span>
                <ArrowRight className="h-3.5 w-3.5 text-[var(--primary)]" />
              </Link>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
};
