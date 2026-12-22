import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter, Routes, Route } from 'react-router-dom';

const refreshMe = vi.fn(async () => {});
vi.mock('../auth/useAuth', () => ({ useAuth: () => ({ refreshMe }) }));

import { SocialSignIn, OAuthCallbackPage } from '../features/auth/SocialSignIn';
import { authService } from '../auth/authService';

describe('Continue with Google / GitHub / Facebook', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('shows only the providers the server set up and starts sign-in with the chosen role', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({ providers: [{ id: 'google', label: 'Google' }, { id: 'github', label: 'GitHub' }] }), { status: 200 })
    );
    const assign = vi.fn();
    Object.defineProperty(window, 'location', { value: { ...window.location, assign }, writable: true });
    render(<SocialSignIn role="architect" />);
    fireEvent.click(await screen.findByRole('button', { name: 'Continue with Google' }));
    expect(screen.getByRole('button', { name: 'Continue with GitHub' })).toBeTruthy();
    expect(screen.queryByText(/Facebook/)).toBeNull();
    expect(assign).toHaveBeenCalledWith('/api/auth/oauth/start?provider=google&role=architect');
  });
});

describe('Sign-in callback page', () => {
  it('reads the account from the session cookie, never a token, and opens the dashboard', async () => {
    Object.defineProperty(window, 'location', {
      value: { ...window.location, hash: '#signed_in=1&new=1', pathname: '/auth/callback' }, writable: true,
    });
    const replace = vi.spyOn(window.history, 'replaceState');
    vi.spyOn(authService, 'fetchMe').mockResolvedValue({ user: { id: '1', role: 'architect' } as any });
    render(
      <MemoryRouter initialEntries={['/auth/callback']}>
        <Routes>
          <Route path="/auth/callback" element={<OAuthCallbackPage />} />
          <Route path="/app/architect" element={<p>Architect home</p>} />
        </Routes>
      </MemoryRouter>
    );
    expect(await screen.findByText('Architect home')).toBeTruthy();
    expect(replace).toHaveBeenCalledWith(null, '', '/auth/callback');
    await waitFor(() => expect(refreshMe).toHaveBeenCalled());
    expect(localStorage.getItem('archicraft_v2_token')).toBeNull();
  });
});

import { ChooseAccountPage } from '../features/auth/SocialSignIn';

describe('First Google sign-in from the login page', () => {
  it('asks for the account type, then creates that account and opens its dashboard', async () => {
    Object.defineProperty(window, 'location', {
      value: { ...window.location, hash: '#pending=pend1', pathname: '/auth/choose-account' }, writable: true,
    });
    const calls: any[] = [];
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (url: any, init: any) => {
      calls.push([String(url), init?.body]);
      if (String(url).endsWith('/pending')) {
        return new Response(JSON.stringify({ provider: 'Google', email: 'bilal@gmail.com', name: 'Bilal',
          roles: ['homeowner', 'architect', 'contractor'] }), { status: 200 });
      }
      return new Response(JSON.stringify({ success: true, user: { id: 5, role: 'contractor' } }), { status: 201 });
    });
    vi.spyOn(authService, 'fetchMe').mockResolvedValue({ user: { id: '5', role: 'contractor' } as any });
    render(
      <MemoryRouter initialEntries={['/auth/choose-account']}>
        <Routes>
          <Route path="/auth/choose-account" element={<ChooseAccountPage />} />
          <Route path="/app/contractor" element={<p>Contractor home</p>} />
        </Routes>
      </MemoryRouter>
    );
    expect(await screen.findByText(/signing up with Google as bilal@gmail.com/)).toBeTruthy();
    fireEvent.click(screen.getByRole('radio', { name: /Contractor/ }));
    fireEvent.click(screen.getByRole('button', { name: /Create my Contractor account/ }));
    expect(await screen.findByText('Contractor home')).toBeTruthy();
    const complete = calls.find((c) => c[0].endsWith('/complete'));
    expect(JSON.parse(complete[1])).toEqual({ pending: 'pend1', role: 'contractor' });
  });
});
