import React from 'react';
import { CheckCircle2, AlertTriangle, XCircle, Clock, Loader2, EyeOff } from 'lucide-react';

export const StatusBadge: React.FC<{ status: string }> = ({ status }) => {
  const s = String(status || '').toUpperCase();
  if (s === 'SUBMITTED') {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-blue-50 text-blue-700 border border-blue-200 text-[11px] font-semibold">
        <Clock className="h-3 w-3 shrink-0" />
        Submitted
      </span>
    );
  }
  if (s === 'IN_REVIEW') {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-amber-50 text-amber-800 border border-amber-200 text-[11px] font-semibold">
        <Clock className="h-3 w-3 shrink-0" />
        In review
      </span>
    );
  }
  if (s === 'NEEDS_INFO') {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-orange-50 text-orange-800 border border-orange-200 text-[11px] font-semibold">
        <AlertTriangle className="h-3 w-3 shrink-0" />
        Needs info
      </span>
    );
  }
  if (s === 'PASS' || s === 'ACTIVE' || s === 'OPEN' || s === 'AWARDED' || s === 'DONE' || s === 'VERIFIED' || s === 'APPROVED' || s === 'OK' || s === 'SOURCED' || s === 'PUBLISHED' || s === 'READY' || s === 'INDEXED') {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-emerald-50 text-[var(--success)] border border-emerald-200 text-[11px] font-semibold">
        <CheckCircle2 className="h-3 w-3 shrink-0" />
        {s === 'PASS' ? 'PASS' : s === 'APPROVED' ? 'Approved' : status}
      </span>
    );
  }
  if (s === 'REJECTED' || s === 'REVOKED' || s === 'EXPIRED') {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-red-50 text-[var(--danger)] border border-red-200 text-[11px] font-semibold">
        <XCircle className="h-3 w-3 shrink-0" />
        {s === 'REJECTED' ? 'Rejected' : s === 'REVOKED' ? 'Revoked' : 'Expired'}
      </span>
    );
  }
  if (s === 'NEEDS_USER_CHOICE' || s === 'QUEUED' || s === 'UNVERIFIED') {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-amber-50 text-[var(--warning)] border border-amber-200 text-[11px] font-semibold">
        {s === 'QUEUED' ? <Clock className="h-3 w-3 shrink-0" /> : <AlertTriangle className="h-3 w-3 shrink-0" />}
        {s === 'NEEDS_USER_CHOICE' ? 'Needs choice' : status}
      </span>
    );
  }
  if (s === 'RUNNING') {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-[var(--primary-soft)] text-[var(--primary)] border border-teal-200 text-[11px] font-semibold">
        <Loader2 className="h-3 w-3 shrink-0 animate-spin" />
        Running
      </span>
    );
  }
  if (s === 'HIDDEN') {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-slate-100 text-[var(--text-2)] border border-[var(--border)] text-[11px] font-semibold">
        <EyeOff className="h-3 w-3 shrink-0" />
        Hidden
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-red-50 text-[var(--danger)] border border-red-200 text-[11px] font-semibold">
      <XCircle className="h-3 w-3 shrink-0" />
      {s === 'NO_VALID_DESIGN' ? 'No valid design' : status}
    </span>
  );
};
