import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';

const loginMock = vi.fn();
const signupMock = vi.fn();
const verifyTwoFactorMock = vi.fn();

vi.mock('../auth/useAuth', () => ({
  useAuth: () => ({
    login: loginMock,
    signup: signupMock,
    verifyTwoFactor: verifyTwoFactorMock,
    isAuthenticated: false,
    authReady: true,
    refreshMe: vi.fn(async () => {}),
    logout: vi.fn(async () => {}),
  }),
}));

vi.mock('../services/publicConfig', () => ({
  usePublicConfig: () => ({
    signups_open: true,
    signup_roles: ['homeowner', 'architect', 'contractor'],
    password_min_length: 8,
  }),
}));

import {
  evaluatePasswordStrength,
  SignUpPage,
  TwoFactorCodeBoxes,
} from '../features/auth/AuthPages';
import { resolveAuthPicture } from '../layouts/AuthLayout';

describe('Password strength meter', () => {
  it('classifies weak, ok, and strong passwords and detects common passwords', () => {
    expect(evaluatePasswordStrength('abc').level).toBe('weak');
    expect(evaluatePasswordStrength('password').rules.notCommon).toBe(false);
    expect(evaluatePasswordStrength('password').level).toBe('weak');
    expect(evaluatePasswordStrength('myhouse9').level).toBe('ok');
    const strong = evaluatePasswordStrength('ArchiCraft2026!');
    expect(strong.level).toBe('strong');
    expect(strong.rules).toEqual({ minLength: true, hasNumber: true, notCommon: true });
  });
});

describe('SignUpPage confirm-match and terms required', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({ providers: [] }), { status: 200 })
    );
  });

  it('shows live confirm-match tick and requires Terms acceptance before submitting', async () => {
    render(
      <MemoryRouter initialEntries={['/signup']}>
        <SignUpPage />
      </MemoryRouter>
    );

    // Step 1 -> Continue
    fireEvent.click(screen.getByRole('button', { name: /continue/i }));

    fireEvent.change(screen.getByLabelText(/first name/i), { target: { value: 'Ali' } });
    fireEvent.change(screen.getByLabelText(/last name/i), { target: { value: 'Raza' } });
    fireEvent.change(screen.getByLabelText(/email address/i), { target: { value: 'ali@example.com' } });
    fireEvent.change(screen.getByLabelText(/^password/i), { target: { value: 'ArchiCraft2026!' } });
    fireEvent.change(screen.getByLabelText(/^confirm password/i), { target: { value: 'ArchiCraft2026!' } });

    expect(screen.getByLabelText('Passwords match')).toBeTruthy();

    // Submit without ticking Terms
    fireEvent.click(screen.getByRole('button', { name: /create homeowner account/i }));
    const alert = await screen.findByRole('alert');
    expect(alert.textContent).toMatch(/accept the terms/i);
    expect(signupMock).not.toHaveBeenCalled();
  });
});

describe('TwoFactorCodeBoxes paste support', () => {
  it('distributes a 6-digit pasted code across all 6 boxes', () => {
    let latest = '';
    const onChange = vi.fn((val: string) => {
      latest = val;
    });
    render(<TwoFactorCodeBoxes value="" onChange={onChange} />);
    const digit1 = screen.getByLabelText('Digit 1');
    fireEvent.paste(digit1, {
      clipboardData: {
        getData: () => '482910',
      },
    });
    expect(onChange).toHaveBeenCalledWith('482910');
    expect(latest).toBe('482910');
  });
});

describe('Auth picture manifest fallback', () => {
  it('uses photo3d when present and falls back to view3d / 3d_front_right.webp when missing', () => {
    const withPhoto = resolveAuthPicture(
      [
        {
          id: '7_marla',
          plot: '7 Marla',
          size: "30' x 55'",
          style: 'Spanish Revival Villa',
          plan: '/gallery/7m/plan.webp',
          elevation: '/gallery/7m/elevation.webp',
          view3d: '/gallery/7m/3d_front_right.webp',
          photo3d: '/gallery/7m/photo_3d.webp',
        },
      ],
      '/login'
    );
    expect(withPhoto.src).toBe('/gallery/7m/photo_3d.webp');
    expect(withPhoto.fallbackSrc).toBe('/gallery/7m/3d_front_right.webp');

    const withoutPhoto = resolveAuthPicture([], '/signup');
    expect(withoutPhoto.src).toBe('/gallery/1k/3d_front_right.webp');
    expect(withoutPhoto.fallbackSrc).toBe('/gallery/1k/3d_front_right.webp');
  });
});
