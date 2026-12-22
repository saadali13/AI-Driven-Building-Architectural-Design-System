import React from 'react';
import { Link } from 'react-router-dom';
import { ChevronRight } from 'lucide-react';

export interface BreadcrumbItem {
  label: string;
  to?: string;
}

export const AdminPageHeader: React.FC<{
  title: string;
  purpose: string;
  breadcrumbs?: BreadcrumbItem[];
  actions?: React.ReactNode;
}> = ({ title, purpose, breadcrumbs, actions }) => (
  <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-3 pb-4 border-b border-[var(--border)]">
    <div className="space-y-1">
      {breadcrumbs && breadcrumbs.length > 0 && (
        <nav aria-label="Breadcrumb" className="flex items-center gap-1 text-[11px] text-[var(--text-2)]">
          {breadcrumbs.map((b, idx) => (
            <React.Fragment key={b.label}>
              {idx > 0 && <ChevronRight className="h-3 w-3 opacity-60" aria-hidden="true" />}
              {b.to ? (
                <Link to={b.to} className="hover:text-ink-900 hover:underline">
                  {b.label}
                </Link>
              ) : (
                <span className="text-ink-900 font-medium">{b.label}</span>
              )}
            </React.Fragment>
          ))}
        </nav>
      )}
      <h1 className="text-xl font-bold tracking-tight text-ink-900">{title}</h1>
      <p className="text-xs text-[var(--text-2)]">{purpose}</p>
    </div>
    {actions && <div className="flex flex-wrap items-center gap-2 shrink-0">{actions}</div>}
  </div>
);
