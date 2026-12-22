import { describe, expect, it, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { HumanCheck, type HumanCheckFields } from '../components/security/HumanCheck';

vi.mock('../services/publicConfig', () => ({ usePublicConfig: () => ({ turnstile_site_key: '' }) }));

describe('HumanCheck', () => {
  it('shows no widget without a site key and reports the honeypot', () => {
    const seen: HumanCheckFields[] = [];
    render(<HumanCheck onChange={(f) => seen.push(f)} />);
    expect(screen.queryByTestId('human-check')).toBeNull();
    const trap = document.getElementById('company_website') as HTMLInputElement;
    expect(trap.tabIndex).toBe(-1);
    fireEvent.change(trap, { target: { value: 'bot.example' } });
    expect(seen.at(-1)).toEqual({ captcha_token: undefined, company_website: 'bot.example' });
  });
});
