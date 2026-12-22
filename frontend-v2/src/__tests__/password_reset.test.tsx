import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';

const secureFetchMock = vi.fn();
vi.mock('../services/csrf', () => ({
  secureFetch: (...args: any[]) => secureFetchMock(...args),
}));

vi.mock('../auth/useAuth', () => ({
  useAuth: () => ({
    login: vi.fn(),
    verifyTwoFactor: vi.fn(),
    signup: vi.fn(),
    user: null,
    isAuthenticated: false,
    authReady: true,
    refreshMe: vi.fn(),
  }),
  TwoFactorRequiredError: class extends Error {},
  RateLimitError: class extends Error {},
}));

vi.mock('../services/usePublicConfig', () => ({
  usePublicConfig: () => ({ min_password_length: 8, signups_open: true }),
}));

import { ForgotPasswordPage, LoginPage, ResetPasswordPage } from '../features/auth/AuthPages';

describe('R6b ForgotPasswordPage & ResetPasswordPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.history.replaceState(null, '', '/');
  });

  it('ForgotPasswordPage submits email, shows generic success message, and shows 429 inline', async () => {
    secureFetchMock.mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          success: true,
          message: 'If an account uses this email, a reset link has been sent. It works once, for 30 minutes.',
        }),
        { status: 200 }
      )
    );

    render(
      <MemoryRouter initialEntries={['/forgot-password']}>
        <ForgotPasswordPage />
      </MemoryRouter>
    );

    fireEvent.change(screen.getByLabelText(/email/i), { target: { value: 'ayesha@home.pk' } });
    fireEvent.click(screen.getByRole('button', { name: /send reset link/i }));

    await waitFor(() =>
      expect(secureFetchMock).toHaveBeenCalledWith(
        '/api/auth/password/forgot',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ email: 'ayesha@home.pk' }),
        })
      )
    );
    expect(await screen.findByText(/if an account uses this email, a reset link has been sent/i)).toBeTruthy();

    secureFetchMock.mockResolvedValueOnce(
      new Response(
        JSON.stringify({ success: false, error: 'Too many requests. Please try again in 5 minute(s).' }),
        { status: 429 }
      )
    );
    fireEvent.click(screen.getByRole('button', { name: /send reset link/i }));
    const alert = await screen.findByRole('alert');
    expect(alert.textContent).toContain('Too many requests');
  });

  it('ResetPasswordPage ignores query string token and shows link back to forgot-password', () => {
    window.history.replaceState(null, '', '/reset-password?token=query-should-not-work');
    render(
      <MemoryRouter initialEntries={['/reset-password?token=query-should-not-work']}>
        <ResetPasswordPage />
      </MemoryRouter>
    );
    expect(screen.getByRole('alert').textContent).toMatch(/invalid or expired/i);
    expect(screen.getByRole('link', { name: /request a new reset link/i }).getAttribute('href')).toBe('/forgot-password');
  });

  it('ResetPasswordPage reads token from hash, clears address bar, handles 400 and 200 redirect to /login', async () => {
    window.history.replaceState(null, '', '/reset-password#token=abc123');

    render(
      <MemoryRouter initialEntries={['/reset-password']}>
        <Routes>
          <Route path="/reset-password" element={<ResetPasswordPage />} />
          <Route path="/login" element={<LoginPage />} />
        </Routes>
      </MemoryRouter>
    );

    expect(window.location.hash).toBe('');

    fireEvent.change(screen.getByLabelText(/^new password/i), { target: { value: 'Archicraft2026!' } });
    fireEvent.change(screen.getByLabelText(/confirm new password/i), { target: { value: 'Archicraft2026!' } });

    secureFetchMock.mockResolvedValueOnce(
      new Response(JSON.stringify({ success: false, error: 'This reset link is invalid or has expired.' }), { status: 400 })
    );
    fireEvent.click(screen.getByRole('button', { name: /update password/i }));
    const errAlert = await screen.findByRole('alert');
    expect(errAlert.textContent).toContain('invalid or has expired');
    expect(screen.getByRole('link', { name: /request a new reset link/i })).toBeTruthy();

    secureFetchMock.mockResolvedValueOnce(
      new Response(JSON.stringify({ success: true }), { status: 200 })
    );
    fireEvent.click(screen.getByRole('button', { name: /update password/i }));

    await waitFor(() =>
      expect(secureFetchMock).toHaveBeenLastCalledWith(
        '/api/auth/password/reset',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ token: 'abc123', password: 'Archicraft2026!' }),
        })
      )
    );
    expect(await screen.findByText(/password changed, please log in/i)).toBeTruthy();
  });
});
