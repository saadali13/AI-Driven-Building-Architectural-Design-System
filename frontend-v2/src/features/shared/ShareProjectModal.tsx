import React, { useState } from 'react';
import { Share2, CheckCircle2 } from 'lucide-react';
import { Button, Input, Modal } from '../../design-system';
import { apiService } from '../../services/apiService';

interface ShareProjectModalProps {
  open: boolean;
  onClose: () => void;
  projectId: string;
  projectTitle?: string;
}

export const ShareProjectModal: React.FC<ShareProjectModalProps> = ({
  open,
  onClose,
  projectId,
  projectTitle,
}) => {
  const [email, setEmail] = useState('');
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (busy) return;
    setError(null);
    setInfo(null);
    setSuccess(null);

    if (!email.trim() || !email.includes('@')) {
      setError('Enter a valid ArchiCraft account email.');
      return;
    }

    setBusy(true);
    try {
      const res = await apiService.createShare({
        project_id: projectId,
        email: email.trim(),
        message: message.trim() || undefined,
      });
      if (res?.already_shared) {
        setInfo(res.message || 'This project is already shared with that account.');
      } else {
        setSuccess(`Shared ${projectTitle || 'project'} with ${email.trim()} (read-only).`);
        setEmail('');
        setMessage('');
      }
    } catch (err: any) {
      if (err?.status === 404) {
        setError(
          err.message ||
            'No ArchiCraft account uses this email. Ask them to sign up first, then try sharing again.'
        );
      } else {
        setError(err?.message || 'Could not share this project.');
      }
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={`Share ${projectTitle || 'Project'}`}
      size="sm"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <p className="text-xs text-slate-500">
          Share a read-only view of this design with a homeowner, architect, or contractor. You can revoke access anytime from Shared Projects.
        </p>

        {error && (
          <div role="alert" className="p-2.5 rounded-[6px] bg-red-50 border border-red-200 text-xs text-danger">
            {error}
          </div>
        )}
        {info && (
          <div role="status" className="p-2.5 rounded-[6px] bg-teal-50 border border-teal-200 text-xs text-ink-900">
            {info}
          </div>
        )}
        {success && (
          <div role="status" className="p-2.5 rounded-[6px] bg-emerald-50 border border-emerald-200 text-xs text-success flex items-center gap-1.5">
            <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
            <span>{success}</span>
          </div>
        )}

        <Input
          label="Recipient Email"
          type="email"
          placeholder="architect@example.com"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
        />

        <div>
          <label className="block text-xs font-semibold text-ink-900 mb-1">
            Note <span className="font-normal text-slate-500">(optional)</span>
          </label>
          <textarea
            rows={3}
            value={message}
            onChange={(e) => setMessage(e.target.value)}
            placeholder="e.g. Please review the ground floor setback and kitchen layout."
            className="w-full rounded-[6px] border border-line bg-white p-2.5 text-xs text-ink-900"
          />
        </div>

        <div className="flex justify-end gap-2 pt-1">
          <Button type="button" variant="secondary" size="sm" onClick={onClose}>
            Close
          </Button>
          <Button
            type="submit"
            variant="primary"
            size="sm"
            loading={busy}
            disabled={busy}
            leftIcon={<Share2 className="h-3.5 w-3.5" />}
          >
            Share Read-Only
          </Button>
        </div>
      </form>
    </Modal>
  );
};
