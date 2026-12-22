import React, { useEffect, useRef, useState } from 'react';
import { usePublicConfig } from '../../services/publicConfig';

/** What a public form sends with its request: the Turnstile token (when the server has keys) and the honeypot. */
export interface HumanCheckFields {
  captcha_token?: string;
  company_website?: string;
}

interface TurnstileApi {
  render: (el: HTMLElement, opts: Record<string, unknown>) => string;
  remove: (id: string) => void;
  reset: (id?: string) => void;
}

declare global {
  interface Window {
    turnstile?: TurnstileApi;
  }
}

const SCRIPT_SRC = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit';
let scriptPromise: Promise<void> | null = null;

function loadTurnstile(): Promise<void> {
  if (window.turnstile) return Promise.resolve();
  if (!scriptPromise) {
    scriptPromise = new Promise((resolve, reject) => {
      const s = document.createElement('script');
      s.src = SCRIPT_SRC;
      s.async = true;
      s.defer = true;
      s.onload = () => resolve();
      s.onerror = () => {
        scriptPromise = null;
        reject(new Error('Turnstile could not load'));
      };
      document.head.appendChild(s);
    });
  }
  return scriptPromise;
}

/**
 * Bot check for sign-up and password reset. Shows Cloudflare Turnstile only when the server publishes a site key
 * (/api/config/public -> turnstile_site_key); always adds a hidden honeypot field that people never see or fill.
 */
export const HumanCheck: React.FC<{ onChange: (fields: HumanCheckFields) => void }> = ({ onChange }) => {
  const config = usePublicConfig();
  const siteKey = typeof config?.turnstile_site_key === 'string' ? config.turnstile_site_key : '';
  const boxRef = useRef<HTMLDivElement | null>(null);
  const [trap, setTrap] = useState('');
  const [token, setToken] = useState('');
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    onChange({ captcha_token: token || undefined, company_website: trap || undefined });
  }, [token, trap, onChange]);

  useEffect(() => {
    if (!siteKey || !boxRef.current) return;
    let widgetId: string | null = null;
    let alive = true;
    loadTurnstile()
      .then(() => {
        if (!alive || !boxRef.current || !window.turnstile) return;
        widgetId = window.turnstile.render(boxRef.current, {
          sitekey: siteKey,
          theme: 'dark',
          callback: (t: string) => setToken(t),
          'expired-callback': () => setToken(''),
          'error-callback': () => setToken(''),
        });
      })
      .catch(() => setFailed(true));
    return () => {
      alive = false;
      if (widgetId && window.turnstile) window.turnstile.remove(widgetId);
    };
  }, [siteKey]);

  return (
    <>
      {/* honeypot: off-screen, not focusable, ignored by screen readers */}
      <div aria-hidden="true" style={{ position: 'absolute', left: '-10000px', width: 1, height: 1, overflow: 'hidden' }}>
        <label htmlFor="company_website">Company website</label>
        <input
          id="company_website"
          name="company_website"
          type="text"
          tabIndex={-1}
          autoComplete="off"
          value={trap}
          onChange={(e) => setTrap(e.target.value)}
        />
      </div>
      {siteKey && (
        <div className="min-h-[65px]" data-testid="human-check">
          <div ref={boxRef} />
          {failed && (
            <p className="text-xs text-amber-300 mt-1">
              The "I am human" check could not load. Check your connection and reload the page.
            </p>
          )}
        </div>
      )}
    </>
  );
};

export default HumanCheck;
