import React, { useEffect, useRef } from 'react';
import { createPortal } from 'react-dom';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import { MOTION_TRANSITIONS } from './motion';
import { X } from 'lucide-react';
import { Button } from './Button';

export interface ModalProps {
  open: boolean;
  onClose: () => void;
  title: string;
  description?: string;
  children: React.ReactNode;
  footer?: React.ReactNode;
  size?: 'sm' | 'md' | 'lg' | 'xl';
}

const sizeMap = {
  sm: 'max-w-md',
  md: 'max-w-lg',
  lg: 'max-w-2xl',
  xl: 'max-w-5xl',
};

export const Modal: React.FC<ModalProps> = ({
  open,
  onClose,
  title,
  description,
  children,
  footer,
  size = 'md',
}) => {
  const panelRef = useRef<HTMLDivElement>(null);
  const reduced = useReducedMotion();

  // Keep the latest onClose without re-running the effect: pages often pass a new arrow function on every
  // render (every keystroke), and re-running it moved focus back to the panel, out of the field being typed in.
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  useEffect(() => {
    if (!open) return;
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onCloseRef.current();
    };
    window.addEventListener('keydown', handleKey);
    // focus the dialog once when it opens, unless something inside it already has focus
    if (!panelRef.current?.contains(document.activeElement)) panelRef.current?.focus();
    return () => window.removeEventListener('keydown', handleKey);
  }, [open]);

  // drawn on the page itself: inside a card that lifts on hover, "fixed" is measured from the card, not the screen
  return createPortal(
    <AnimatePresence>
      {open && (
        <motion.div
          initial={reduced ? undefined : { opacity: 0 }}
          animate={reduced ? undefined : { opacity: 1 }}
          exit={reduced ? undefined : { opacity: 0, transition: MOTION_TRANSITIONS.mediumOut }}
          transition={MOTION_TRANSITIONS.mediumIn}
          className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-[var(--overlay)] p-0 sm:p-4"
          role="dialog"
          aria-modal="true"
          aria-labelledby="modal-title"
          onClick={(e) => {
            e.stopPropagation();   // React still passes clicks to the card that opened the dialog
            if (e.target === e.currentTarget) onClose();
          }}
        >
          <motion.div
            ref={panelRef}
            tabIndex={-1}
            initial={reduced ? undefined : { opacity: 0, scale: 0.97, y: 8 }}
            animate={reduced ? undefined : { opacity: 1, scale: 1, y: 0 }}
            exit={reduced ? undefined : { opacity: 0, scale: 0.97, y: 8, transition: MOTION_TRANSITIONS.mediumOut }}
            transition={reduced ? { duration: 0 } : MOTION_TRANSITIONS.mediumIn}
            className={`w-full h-full sm:h-auto max-h-screen sm:max-h-[90vh] flex flex-col ${sizeMap[size]} bg-surface border border-line rounded-none sm:rounded-[12px] shadow-[var(--shadow-panel)] overflow-hidden focus:outline-none`}
          >
            <div className="flex items-start justify-between gap-4 px-6 py-4 border-b border-line">
              <div>
                <h2 id="modal-title" className="text-base font-semibold text-ink-900">
                  {title}
                </h2>
                {description && <p className="text-xs text-slate-500 mt-0.5">{description}</p>}
              </div>
              <button
                type="button"
                onClick={onClose}
                aria-label="Close modal"
                className="p-1 rounded-[6px] text-slate-500 hover:text-ink-900 hover:bg-paper focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="min-h-0 overflow-y-auto px-6 py-4 text-sm text-ink-900">{children}</div>
            {footer && (
              <div className="px-6 py-3 bg-paper border-t border-line flex items-center justify-end gap-2">
                {footer}
              </div>
            )}
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>,
    document.body
  );
};

export interface ConfirmDialogProps {
  open: boolean;
  onClose: () => void;
  onConfirm: () => void;
  title: string;
  message: string;
  confirmLabel?: string;
  cancelLabel?: string;
  destructive?: boolean;
  loading?: boolean;
}

export const ConfirmDialog: React.FC<ConfirmDialogProps> = ({
  open,
  onClose,
  onConfirm,
  title,
  message,
  confirmLabel = 'Confirm',
  cancelLabel = 'Cancel',
  destructive = false,
  loading = false,
}) => (
  <Modal
    open={open}
    onClose={onClose}
    title={title}
    size="sm"
    footer={
      <>
        <Button variant="secondary" size="sm" onClick={onClose} disabled={loading}>
          {cancelLabel}
        </Button>
        <Button
          variant={destructive ? 'danger' : 'primary'}
          size="sm"
          onClick={onConfirm}
          loading={loading}
        >
          {confirmLabel}
        </Button>
      </>
    }
  >
    <p className="text-sm text-ink-700 leading-relaxed">{message}</p>
  </Modal>
);
