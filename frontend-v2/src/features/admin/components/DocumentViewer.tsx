import React from 'react';
import { ExternalLink, FileText } from 'lucide-react';
import { Button, Card } from '../../../design-system';
import { formatKarachiTime } from './formatters';

export const DocumentViewer: React.FC<{
  title: string;
  url: string | null;
  expiresAt?: string;
  viewerEmail: string;
  onClose?: () => void;
}> = ({ title, url, expiresAt, viewerEmail, onClose }) => {
  const [viewedAt] = React.useState(() => Date.now());
  if (!url) return null;

  return (
    <Card padding="md" className="rounded-[12px] border-[var(--border)] bg-[#FAF8F5] space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-xs font-semibold text-ink-900">
          <FileText className="h-4 w-4 text-[var(--primary)]" aria-hidden="true" />
          <span>{title}</span>
        </div>
        <div className="flex items-center gap-2">
          <a
            href={url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 text-xs font-semibold text-[var(--primary)] hover:underline"
          >
            Open in new tab
            <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
          </a>
          {onClose && (
            <Button variant="secondary" size="sm" onClick={onClose}>
              Close
            </Button>
          )}
        </div>
      </div>
      <div className="relative rounded-[8px] border border-[var(--border)] bg-white p-4 text-center space-y-2 overflow-hidden">
        <p className="text-[11px] font-mono text-[var(--text-2)]">
          Watermark: Viewed by {viewerEmail} · {formatKarachiTime(viewedAt)}
        </p>
        {expiresAt && (
          <p className="text-[10px] text-[var(--text-2)]">
            Short-lived access link expires: {formatKarachiTime(expiresAt)}
          </p>
        )}
      </div>
    </Card>
  );
};
