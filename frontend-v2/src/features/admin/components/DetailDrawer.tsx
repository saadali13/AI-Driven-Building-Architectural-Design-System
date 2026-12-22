import React, { useEffect } from 'react';
import { createPortal } from 'react-dom';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import { MOTION_TRANSITIONS } from '../../../design-system/motion';
import { X } from 'lucide-react';

export const DetailDrawer: React.FC<{
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle?: string;
  children: React.ReactNode;
}> = ({ open, onClose, title, subtitle, children }) => {
  const reduced = useReducedMotion();

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (typeof document === 'undefined') return null;

  return createPortal(
    <AnimatePresence>
      {open && (
        <motion.div
          initial={reduced ? undefined : { opacity: 0 }}
          animate={reduced ? undefined : { opacity: 1 }}
          exit={reduced ? undefined : { opacity: 0, transition: MOTION_TRANSITIONS.mediumOut }}
          transition={MOTION_TRANSITIONS.mediumIn}
          className="fixed inset-0 z-50 flex items-center justify-center bg-ink-900/50 p-3 sm:p-6 backdrop-blur-[2px]"
          role="dialog"
          aria-modal="true"
          aria-label={title}
          onClick={(e) => {
            if (e.target === e.currentTarget) onClose();
          }}
        >
          {/* centred dialog (was a right-side drawer) */}
          <motion.div
            initial={reduced ? undefined : { opacity: 0, y: 12, scale: 0.98 }}
            animate={reduced ? undefined : { opacity: 1, y: 0, scale: 1 }}
            exit={reduced ? undefined : { opacity: 0, y: 8, scale: 0.98, transition: MOTION_TRANSITIONS.mediumOut }}
            transition={reduced ? { duration: 0 } : MOTION_TRANSITIONS.mediumIn}
            className="w-full max-w-2xl max-h-[88vh] bg-white rounded-2xl shadow-2xl border border-[var(--border)] flex flex-col overflow-hidden"
          >
            <div className="px-5 py-4 border-b border-[var(--border)] flex items-start justify-between gap-3">
              <div className="min-w-0">
                <h2 className="text-sm font-bold text-ink-900 truncate">{title}</h2>
                {subtitle && <p className="text-xs text-[var(--text-2)] mt-0.5 truncate">{subtitle}</p>}
              </div>
              <button
                type="button"
                onClick={onClose}
                aria-label="Close"
                className="p-1.5 rounded-[6px] text-[var(--text-2)] hover:text-ink-900 hover:bg-[#FAF8F5] cursor-pointer"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto p-5 space-y-4">{children}</div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>,
    document.body
  );
};
