import React, { useState } from 'react';
import { motion, useReducedMotion } from 'motion/react';
import { CheckCircle2, AlertTriangle, XCircle, Info, X } from 'lucide-react';

export const Tooltip: React.FC<{
  content: string;
  children: React.ReactNode;
}> = ({ content, children }) => {
  const [open, setOpen] = useState(false);
  return (
    <span
      className="relative inline-flex"
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
      onFocus={() => setOpen(true)}
      onBlur={() => setOpen(false)}
    >
      {children}
      {open && (
        <span
          role="tooltip"
          className="pointer-events-none absolute bottom-full left-1/2 -translate-x-1/2 mb-1.5 z-50 whitespace-nowrap rounded-[6px] bg-[var(--text)] px-2.5 py-1 text-[11px] font-medium text-[var(--bg)] shadow-md"
        >
          {content}
        </span>
      )}
    </span>
  );
};

export interface ToastProps {
  tone?: 'info' | 'success' | 'warning' | 'danger';
  title: string;
  message?: string;
  onDismiss?: () => void;
}

const toastStyles = {
  info: { box: 'bg-surface border-line text-ink-900', Icon: Info, iconColor: 'text-accent' },
  success: { box: 'bg-surface border-[color-mix(in_srgb,var(--success)_35%,transparent)] text-ink-900', Icon: CheckCircle2, iconColor: 'text-success' },
  warning: { box: 'bg-surface border-[color-mix(in_srgb,var(--warning)_35%,transparent)] text-ink-900', Icon: AlertTriangle, iconColor: 'text-warning' },
  danger: { box: 'bg-surface border-[color-mix(in_srgb,var(--danger)_35%,transparent)] text-ink-900', Icon: XCircle, iconColor: 'text-danger' },
};

export const Toast: React.FC<ToastProps> = ({ tone = 'info', title, message, onDismiss }) => {
  const { box, Icon, iconColor } = toastStyles[tone];
  const reduced = useReducedMotion();
  return (
    <motion.div
      role="status"
      initial={reduced ? undefined : { opacity: 0, y: -8, scale: 0.98 }}
      animate={reduced ? undefined : { opacity: 1, y: 0, scale: 1 }}
      exit={reduced ? undefined : { opacity: 0, y: -8, scale: 0.98 }}
      transition={{ duration: 0.18 }}
      className={`flex items-start gap-3 rounded-[10px] border p-3.5 shadow-[var(--shadow-toast)] ${box}`}
    >
      <Icon className={`h-4 w-4 mt-0.5 shrink-0 ${iconColor}`} aria-hidden="true" />
      <div className="flex-1 text-xs">
        <p className="font-semibold">{title}</p>
        {message && <p className="text-slate-500 mt-0.5">{message}</p>}
      </div>
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          aria-label="Dismiss notification"
          className="text-slate-500 hover:text-ink-900 p-0.5 rounded"
        >
          <X className="h-3.5 w-3.5" />
        </button>
      )}
    </motion.div>
  );
};
