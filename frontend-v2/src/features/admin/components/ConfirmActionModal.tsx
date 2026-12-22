import React, { useState } from 'react';
import { createPortal } from 'react-dom';
import { AlertTriangle } from 'lucide-react';
import { Button, Input, Modal } from '../../../design-system';

export interface ConfirmActionModalProps {
  open: boolean;
  onClose: () => void;
  title: string;
  description: string;
  consequence?: string;
  confirmLabel: string;
  destructive?: boolean;
  requiredConfirmText?: string;
  requiredConfirmLabel?: string;
  notifyOption?: {
    label: string;
    defaultMessage: string;
  };
  extraContent?: React.ReactNode;
  onConfirm: (reason: string, notify?: { enabled: boolean; message: string }) => Promise<void>;
}

export const ConfirmActionModal: React.FC<ConfirmActionModalProps> = ({
  open,
  onClose,
  title,
  description,
  consequence,
  confirmLabel,
  destructive = false,
  requiredConfirmText,
  requiredConfirmLabel,
  notifyOption,
  extraContent,
  onConfirm,
}) => {
  const [reason, setReason] = useState('');
  const [typedConfirm, setTypedConfirm] = useState('');
  const [notifyEnabled, setNotifyEnabled] = useState(false);
  const [notifyMessage, setNotifyMessage] = useState(notifyOption?.defaultMessage || '');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleClose = () => {
    setReason('');
    setTypedConfirm('');
    setNotifyEnabled(false);
    setNotifyMessage(notifyOption?.defaultMessage || '');
    setError(null);
    setBusy(false);
    onClose();
  };

  const trimmedReason = reason.trim();
  const reasonValid = trimmedReason.length >= 5 && trimmedReason.length <= 500;
  const confirmValid = !requiredConfirmText || typedConfirm.trim() === requiredConfirmText;
  const canSubmit = reasonValid && confirmValid && !busy;

  const handleConfirm = async () => {
    if (!canSubmit) return;
    setBusy(true);
    setError(null);
    try {
      await onConfirm(
        trimmedReason,
        notifyOption ? { enabled: notifyEnabled, message: notifyMessage.trim() } : undefined
      );
      handleClose();
    } catch (e: any) {
      setError(e?.message || 'Action failed.');
    } finally {
      setBusy(false);
    }
  };

  if (!open || typeof document === 'undefined') return null;

  return createPortal(
    <Modal
      open={open}
      onClose={busy ? () => {} : handleClose}
      title={title}
      description={description}
      size="sm"
      footer={
        <div className="w-full space-y-2">
          <div className="flex items-center justify-end gap-2">
            <Button variant="secondary" size="sm" onClick={handleClose} disabled={busy}>
              Cancel
            </Button>
            <Button
              variant={destructive ? 'danger' : 'primary'}
              size="sm"
              loading={busy}
              disabled={!canSubmit}
              onClick={handleConfirm}
            >
              {confirmLabel}
            </Button>
          </div>
          <p className="text-[10px] text-right text-[var(--text-2)]">
            This action is recorded in the audit log.
          </p>
        </div>
      }
    >
      <div className="space-y-4">
        {consequence && (
          <div className="p-3 rounded-[8px] bg-amber-50 border border-amber-200 text-xs text-[var(--warning)] flex items-start gap-2">
            <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
            <span>{consequence}</span>
          </div>
        )}

        {extraContent}

        <div className="space-y-1.5">
          <div className="flex items-center justify-between text-xs">
            <label htmlFor="admin-action-reason" className="font-semibold text-ink-900">
              Audit reason (required)
            </label>
            <span className={`font-mono text-[11px] ${reasonValid ? 'text-[var(--text-2)]' : 'text-[var(--warning)]'}`}>
              {trimmedReason.length}/500
            </span>
          </div>
          <textarea
            id="admin-action-reason"
            rows={3}
            maxLength={500}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder="Explain why this action is being taken (5–500 characters)..."
            className="w-full rounded-[6px] border border-[var(--border)] bg-white p-2.5 text-xs text-ink-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)]"
          />
          {trimmedReason.length > 0 && trimmedReason.length < 5 && (
            <p className="text-[11px] text-[var(--danger)]">Reason must be at least 5 characters.</p>
          )}
        </div>

        {notifyOption && (
          <div className="space-y-2 rounded-[8px] border border-[var(--border)] bg-[#FAF8F5] p-3">
            <label className="flex items-center gap-2 text-xs font-medium text-ink-900 cursor-pointer">
              <input
                type="checkbox"
                checked={notifyEnabled}
                onChange={(e) => setNotifyEnabled(e.target.checked)}
              />
              {notifyOption.label}
            </label>
            {notifyEnabled && (
              <div className="space-y-1">
                <p className="text-[10px] font-semibold uppercase tracking-wide text-[var(--text-2)]">
                  Message preview
                </p>
                <textarea
                  rows={2}
                  value={notifyMessage}
                  onChange={(e) => setNotifyMessage(e.target.value)}
                  className="w-full rounded-[6px] border border-[var(--border)] bg-white p-2 text-xs text-ink-900"
                />
              </div>
            )}
          </div>
        )}

        {requiredConfirmText && (
          <div className="space-y-1.5">
            <p className="text-xs text-ink-700">
              {requiredConfirmLabel || 'Type'}{' '}
              <strong className="font-mono text-[var(--accent)]">{requiredConfirmText}</strong> to confirm:
            </p>
            <Input
              label="Confirmation"
              value={typedConfirm}
              onChange={(e) => setTypedConfirm(e.target.value)}
              placeholder={requiredConfirmText}
            />
          </div>
        )}

        <div aria-live="polite">
          {error && (
            <div role="alert" className="p-2.5 rounded-[6px] bg-red-50 border border-red-200 text-xs text-[var(--danger)]">
              {error}
            </div>
          )}
        </div>
      </div>
    </Modal>,
    document.body
  );
};
