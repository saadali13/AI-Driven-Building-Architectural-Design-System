import { useEffect, useState } from 'react';

export interface PublicConfig {
  maintenance_mode?: boolean;
  maintenance_message?: string;
  signups_open?: boolean;
  signup_roles?: string[];
  site_name?: string;
  support_email?: string;
  announcement_text?: string;
  announcement_start?: string;
  announcement_end?: string;
  [key: string]: unknown;
}

let cachedConfig: PublicConfig | null = null;
let inflight: Promise<PublicConfig | null> | null = null;

export async function fetchPublicConfig(): Promise<PublicConfig | null> {
  if (cachedConfig) return cachedConfig;
  if (!inflight) {
    inflight = fetch('/api/config/public')
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        cachedConfig = data;
        return data;
      })
      .catch(() => null);
  }
  return inflight;
}

export function usePublicConfig(): PublicConfig | null {
  const [config, setConfig] = useState<PublicConfig | null>(cachedConfig);

  useEffect(() => {
    let alive = true;
    void fetchPublicConfig().then((cfg) => {
      if (alive && cfg) setConfig(cfg);
    });
    return () => {
      alive = false;
    };
  }, []);

  return config;
}
