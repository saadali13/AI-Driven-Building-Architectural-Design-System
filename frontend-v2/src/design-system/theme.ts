import { useEffect, useState } from 'react';

export type ThemePreference = 'system' | 'light' | 'dark';
export type ResolvedTheme = 'light' | 'dark';

const THEME_KEY = 'archicraft_v2_theme';
// Night Studio is dark by default (Website 1). 'system' and 'light' stay available in Settings.
const DEFAULT_PREFERENCE: ThemePreference = 'dark';

export function getThemePreference(): ThemePreference {
  try {
    const raw = localStorage.getItem(THEME_KEY);
    if (raw === 'light' || raw === 'dark' || raw === 'system') return raw;
  } catch {
    // ignore
  }
  return DEFAULT_PREFERENCE;
}

export function resolveTheme(pref: ThemePreference): ResolvedTheme {
  if (pref === 'light' || pref === 'dark') return pref;
  if (typeof window !== 'undefined' && window.matchMedia?.('(prefers-color-scheme: dark)').matches) {
    return 'dark';
  }
  return 'light';
}

export function applyTheme(pref: ThemePreference): ResolvedTheme {
  const resolved = resolveTheme(pref);
  if (typeof document !== 'undefined') {
    document.documentElement.setAttribute('data-theme', resolved);
  }
  return resolved;
}

export function setThemePreference(pref: ThemePreference): ResolvedTheme {
  try {
    localStorage.setItem(THEME_KEY, pref);
  } catch {
    // ignore
  }
  const resolved = applyTheme(pref);
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent('archicraft-theme-change', { detail: { pref, resolved } }));
  }
  return resolved;
}

export function useTheme() {
  const [pref, setPref] = useState<ThemePreference>(() => getThemePreference());
  const [resolved, setResolved] = useState<ResolvedTheme>(() => applyTheme(getThemePreference()));

  useEffect(() => {
    const onCustom = (e: Event) => {
      const detail = (e as CustomEvent<{ pref: ThemePreference; resolved: ResolvedTheme }>).detail;
      if (detail) {
        setPref(detail.pref);
        setResolved(detail.resolved);
      }
    };
    const mq = window.matchMedia?.('(prefers-color-scheme: dark)');
    const onSystem = () => {
      if (getThemePreference() === 'system') {
        setResolved(applyTheme('system'));
      }
    };
    window.addEventListener('archicraft-theme-change', onCustom);
    mq?.addEventListener?.('change', onSystem);
    return () => {
      window.removeEventListener('archicraft-theme-change', onCustom);
      mq?.removeEventListener?.('change', onSystem);
    };
  }, []);

  const updatePreference = (next: ThemePreference) => {
    setPref(next);
    setResolved(setThemePreference(next));
  };

  const toggleDark = () => {
    updatePreference(resolved === 'dark' ? 'light' : 'dark');
  };

  return { preference: pref, resolved, setPreference: updatePreference, toggleDark };
}
