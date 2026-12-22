import React from 'react';
import { AlertTriangle, Megaphone, WifiOff } from 'lucide-react';
import { usePublicConfig } from '../services/publicConfig';
import { useServerOffline } from '../services/serverStatus';

function isAnnouncementActive(start?: string, end?: string): boolean {
  const now = Date.now();
  if (start) {
    const s = Date.parse(start);
    if (!Number.isNaN(s) && now < s) return false;
  }
  if (end) {
    const e = Date.parse(end);
    if (!Number.isNaN(e) && now > e) return false;
  }
  return true;
}

export const PublicConfigBanner: React.FC = () => {
  const config = usePublicConfig();
  const serverOffline = useServerOffline();

  const showMaintenance = Boolean(config?.maintenance_mode);
  const showAnnouncement =
    Boolean(config?.announcement_text && config.announcement_text.trim()) &&
    isAnnouncementActive(config?.announcement_start, config?.announcement_end);

  if (!serverOffline && !showMaintenance && !showAnnouncement) return null;

  return (
    <div className="space-y-0">
      {serverOffline && (
        <div
          role="status"
          aria-live="polite"
          className="bg-danger text-white px-4 py-2 text-xs font-medium flex items-center justify-center gap-2"
        >
          <WifiOff className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>
            Server offline — cannot reach the ArchiCraft server. Checking again every 5 seconds…
          </span>
        </div>
      )}
      {showMaintenance && config && (
        <div
          role="status"
          className="bg-amber-600 text-white px-4 py-2 text-xs font-medium flex items-center justify-center gap-2"
        >
          <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>
            {config.maintenance_message || 'Scheduled maintenance is in progress. Some features may be temporarily limited.'}
          </span>
        </div>
      )}
      {showAnnouncement && config && (
        <div
          role="status"
          className="bg-ink-900 text-white px-4 py-2 text-xs font-medium flex items-center justify-center gap-2"
        >
          <Megaphone className="h-3.5 w-3.5 shrink-0 text-[var(--sand)]" aria-hidden="true" />
          <span>{config.announcement_text}</span>
        </div>
      )}
    </div>
  );
};
