import React from 'react';
import { AlertTriangle, ShieldAlert } from 'lucide-react';

export const DevDataBadge: React.FC<{ label?: string }> = ({
  label = 'DEV DATA — backend endpoint not implemented',
}) => (
  <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-[color-mix(in_srgb,var(--warning)_12%,transparent)] text-warning border border-[color-mix(in_srgb,var(--warning)_35%,transparent)]">
    <AlertTriangle className="h-3 w-3 shrink-0" aria-hidden="true" />
    <span>{label}</span>
  </span>
);

export const DevAuthBadge: React.FC<{ label?: string }> = ({
  label = 'DEV AUTH — no backend authentication',
}) => (
  <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-[color-mix(in_srgb,var(--warning)_12%,transparent)] text-warning border border-[color-mix(in_srgb,var(--warning)_35%,transparent)]">
    <ShieldAlert className="h-3 w-3 shrink-0" aria-hidden="true" />
    <span>{label}</span>
  </span>
);
