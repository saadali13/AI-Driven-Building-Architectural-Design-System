import React from 'react';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter, useLocation } from 'react-router-dom';
import { stripSecrets } from '../features/admin/stripSecrets';
import { adminApi } from '../features/admin/adminApi';
import { useAdminQuery, useUrlQueryState } from '../features/admin/useAdminQuery';
import { RequireScope } from '../features/admin/scopes';
import { AdminStateGate } from '../features/admin/components/NotEnabledState';
import { ConfirmActionModal } from '../features/admin/components/ConfirmActionModal';
import { PendingApprovalBanner } from '../features/admin/components/PendingApprovalBanner';
import { ProtectedRoute } from '../auth/ProtectedRoute';
import { AuthContext, type AuthContextValue } from '../auth/authContext';
import { AdminAiPage } from '../features/admin/pages/AdminAiPage';

function makeAuthValue(role: 'customer' | 'admin', scopes?: string[]): AuthContextValue {
  return {
    user: {
      id: 'u-1',
      name: 'Test User',
      email: 'test@example.com',
      phone: '',
      role,
      status: 'active',
      scopes,
      createdAt: '2026-01-01',
    },
    isAuthenticated: true,
    authReady: true,
    login: vi.fn(),
    signup: vi.fn(),
    logout: vi.fn(),
    refreshMe: vi.fn(),
    verifyTwoFactor: vi.fn(),
    logoutEverywhere: vi.fn(),
  };
}

describe('stripSecrets', () => {
  it('recursively removes secret-like keys from objects and arrays', () => {
    const input = {
      id: 1,
      email: 'admin@example.com',
      password_hash: 'secret-hash',
      api_key: 'sk-123',
      access_token: 'tok-xyz',
      client_secret: 'sec-999',
      service_role_key: 'sr-111',
      database_url: 'postgres://user:pass@host/db',
      nested: {
        token: 'abc',
        password: 'pw',
        safe: 'ok',
      },
      items: [{ secret: 'hidden', title: 'Visible' }],
    };

    const result = stripSecrets(input);
    expect(result).toEqual({
      id: 1,
      email: 'admin@example.com',
      nested: { safe: 'ok' },
      items: [{ title: 'Visible' }],
    });
  });
});

describe('ConfirmActionModal', () => {
  it('requires a 5+ character reason, optional typed confirm, and shows audit notice', async () => {
    const onConfirm = vi.fn().mockResolvedValue(undefined);
    const onClose = vi.fn();

    render(
      <ConfirmActionModal
        open
        onClose={onClose}
        title="Suspend user"
        description="Permanent action"
        confirmLabel="Suspend Account"
        destructive
        requiredConfirmText="DELETE"
        onConfirm={onConfirm}
      />
    );

    expect(screen.getByText('This action is recorded in the audit log.')).toBeTruthy();

    const submitBtn = screen.getByRole('button', { name: 'Suspend Account' }) as HTMLButtonElement;
    expect(submitBtn.disabled).toBe(true);

    const reasonInput = screen.getByLabelText(/Audit reason/i);
    fireEvent.change(reasonInput, { target: { value: 'abc' } });
    expect(submitBtn.disabled).toBe(true);

    fireEvent.change(reasonInput, { target: { value: 'Policy violation confirmed' } });
    expect(submitBtn.disabled).toBe(true);

    const confirmInput = screen.getByPlaceholderText('DELETE');
    fireEvent.change(confirmInput, { target: { value: 'DELETE' } });
    expect(submitBtn.disabled).toBe(false);

    fireEvent.click(submitBtn);
    await waitFor(() => {
      expect(onConfirm).toHaveBeenCalledWith('Policy violation confirmed', undefined);
    });
  });
});

describe('RequireScope', () => {
  it('blocks admin lacking required scope and allows matching or super_admin', () => {
    const { rerender } = render(
      <AuthContext.Provider value={makeAuthValue('admin', ['analyst'])}>
        <RequireScope scope="verifier">
          <div>Verifier Queue</div>
        </RequireScope>
      </AuthContext.Provider>
    );

    expect(screen.queryByText('Verifier Queue')).toBeNull();
    expect(screen.getByText(/Your admin account does not have the/i)).toBeTruthy();

    rerender(
      <AuthContext.Provider value={makeAuthValue('admin', ['super_admin'])}>
        <RequireScope scope="verifier">
          <div>Verifier Queue</div>
        </RequireScope>
      </AuthContext.Provider>
    );

    expect(screen.getByText('Verifier Queue')).toBeTruthy();
  });
});

describe('NotEnabledState on 404/501 and two-person pending flow', () => {
  const originalFetch = globalThis.fetch;

  beforeEach(() => {
    globalThis.fetch = vi.fn();
  });

  afterEach(() => {
    globalThis.fetch = originalFetch;
  });

  it('renders NotEnabledState when admin endpoint returns 501', async () => {
    vi.mocked(globalThis.fetch).mockResolvedValueOnce(
      new Response(JSON.stringify({ error: 'Not implemented' }), {
        status: 501,
        headers: { 'Content-Type': 'application/json' },
      })
    );

    const Probe: React.FC = () => {
      const query = useAdminQuery(() => adminApi.getOverview(), '/api/admin/overview', []);
      return <AdminStateGate query={query}>{() => <div>Loaded</div>}</AdminStateGate>;
    };

    render(<Probe />);

    await waitFor(() => {
      expect(screen.getByText('Not enabled on the server yet')).toBeTruthy();
      expect(screen.getByText('/api/admin/overview')).toBeTruthy();
    });
  });

  it('supports two-person pending approval response and banner', async () => {
    vi.mocked(globalThis.fetch).mockResolvedValueOnce(
      new Response(JSON.stringify({ pending_change_id: 'pc-99', status: 'pending_approval' }), {
        status: 202,
        headers: { 'Content-Type': 'application/json' },
      })
    );

    const res = await adminApi.setAdminScopes(10, ['super_admin'], 'Adding backup super admin');
    expect(res).toEqual({ pending_change_id: 'pc-99', status: 'pending_approval' });

    render(<PendingApprovalBanner pendingChangeId="pc-99" />);
    expect(screen.getByText(/Submitted for two-person approval/i)).toBeTruthy();
    expect(screen.getByText('#pc-99')).toBeTruthy();
  });
});

describe('URL-synced filters and pagination', () => {
  it('syncs filter and page updates into the URL query string', () => {
    const Probe: React.FC = () => {
      const { values, setValues } = useUrlQueryState({ q: '', role: '', page: '1' });
      const loc = useLocation();
      return (
        <div>
          <span data-testid="search">{loc.search}</span>
          <span data-testid="qval">{values.q}</span>
          <button type="button" onClick={() => setValues({ q: 'lahore', role: 'architect' })}>
            Apply
          </button>
          <button type="button" onClick={() => setValues({ page: '2' }, false)}>
            Page2
          </button>
        </div>
      );
    };

    render(
      <MemoryRouter initialEntries={['/admin/users?page=3']}>
        <Probe />
      </MemoryRouter>
    );

    fireEvent.click(screen.getByText('Apply'));
    expect(screen.getByTestId('search').textContent).toBe('?q=lahore&role=architect');
    expect(screen.getByTestId('qval').textContent).toBe('lahore');

    fireEvent.click(screen.getByText('Page2'));
    expect(screen.getByTestId('search').textContent).toContain('page=2');
  });
});

describe('ProtectedRoute role="admin"', () => {
  it('renders ForbiddenPage for non-admin users', () => {
    render(
      <MemoryRouter>
        <AuthContext.Provider value={makeAuthValue('customer')}>
          <ProtectedRoute role="admin">
            <div>Secret Admin Console</div>
          </ProtectedRoute>
        </AuthContext.Provider>
      </MemoryRouter>
    );

    expect(screen.queryByText('Secret Admin Console')).toBeNull();
    expect(screen.getByText('This area is for administrators')).toBeTruthy();
  });
});

describe('AdminAiPage provider switch and unified key card', () => {
  const originalFetch = globalThis.fetch;
  const originalIntersectionObserver = globalThis.IntersectionObserver;

  beforeEach(() => {
    globalThis.fetch = vi.fn();
    globalThis.IntersectionObserver = class IntersectionObserver {
      observe() {}
      unobserve() {}
      disconnect() {}
    } as unknown as typeof globalThis.IntersectionObserver;
  });

  afterEach(() => {
    globalThis.fetch = originalFetch;
    globalThis.IntersectionObserver = originalIntersectionObserver;
  });

  const makeAiPayload = (overrides: Record<string, unknown> = {}) => ({
    provider: 'Anthropic Claude',
    ai_provider: 'claude',
    ai_providers: ['auto', 'gemini', 'claude'],
    ai: {
      provider_setting: 'claude',
      active: 'claude',
      gemini_configured: false,
      claude_configured: true,
      claude_models: {
        strong: 'claude-sonnet-4-20250514',
        fast: 'claude-3-5-haiku-20241022',
      },
    },
    key_configured: true,
    profile: 'standard',
    profiles: ['standard', 'free'],
    models_by_task: {
      brief_reading: ['gemini-3.1-flash-lite'],
      design_script: ['gemini-3.6-flash'],
    },
    offline_mode: false,
    daily_cap: null,
    daily_cap_supported: false,
    last_ok_at: 1730000000,
    last_error: null,
    stats_7d: { calls: 12, errors: 0, error_rate: 0, avg_latency_ms: 420 },
    can_edit: true,
    ...overrides,
  });

  it('renders AI provider switch, disables missing-key option with tooltip, shows Claude models and cost note', async () => {
    vi.mocked(globalThis.fetch).mockResolvedValueOnce(
      new Response(JSON.stringify(makeAiPayload()), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      })
    );

    render(
      <MemoryRouter>
        <AuthContext.Provider value={makeAuthValue('admin', ['super_admin'])}>
          <AdminAiPage />
        </AuthContext.Provider>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('AI provider')).toBeTruthy();
    });

    // Cost note under Claude
    expect(screen.getByText('Claude is billed to your Anthropic account per use.')).toBeTruthy();
    // Active provider + models
    expect(screen.getByText('Anthropic Claude')).toBeTruthy();
    expect(screen.getByText('Claude: Sonnet for design, Haiku for quick tasks')).toBeTruthy();
    // Masked status only
    expect(screen.getByText('Claude key set ✓')).toBeTruthy();
    expect(screen.getByText('Gemini key not set')).toBeTruthy();

    // Gemini option disabled because gemini_configured is false, with tooltip "Add a key first"
    const geminiBtn = screen.getByRole('radio', { name: 'Gemini' }) as HTMLButtonElement;
    const claudeBtn = screen.getByRole('radio', { name: 'Claude' }) as HTMLButtonElement;
    const autoBtn = screen.getByRole('radio', { name: 'Auto' }) as HTMLButtonElement;

    expect(geminiBtn.disabled).toBe(true);
    expect(claudeBtn.disabled).toBe(false);
    expect(autoBtn.disabled).toBe(false);
    expect(geminiBtn.closest('[title="Add a key first"]')).toBeTruthy();

    // Switching to Auto requires a reason
    fireEvent.click(autoBtn);
    const saveProviderBtn = screen.getByRole('button', { name: 'Save Provider' }) as HTMLButtonElement;
    expect(saveProviderBtn.disabled).toBe(true);

    const reasonInput = screen.getByPlaceholderText(/Why are you changing the AI provider/i);
    fireEvent.change(reasonInput, { target: { value: 'Switch to auto fallback mode' } });
    expect(saveProviderBtn.disabled).toBe(false);

    vi.mocked(globalThis.fetch)
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ success: true, applied: { ai_provider: 'auto' } }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        })
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify(makeAiPayload({ ai_provider: 'auto' })), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        })
      );

    fireEvent.click(saveProviderBtn);
    await waitFor(() => {
      expect(globalThis.fetch).toHaveBeenCalledWith(
        '/api/admin/ai/settings',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ ai_provider: 'auto', reason: 'Switch to auto fallback mode' }),
        })
      );
    });
  });

  it('detects key prefix, clears input on save, and handles test connection latency + model or error', async () => {
    vi.mocked(globalThis.fetch).mockResolvedValueOnce(
      new Response(JSON.stringify(makeAiPayload()), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      })
    );

    render(
      <MemoryRouter>
        <AuthContext.Provider value={makeAuthValue('admin', ['super_admin'])}>
          <AdminAiPage />
        </AuthContext.Provider>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByLabelText('Replace key')).toBeTruthy();
    });

    const keyInput = screen.getByLabelText('Replace key') as HTMLInputElement;
    fireEvent.change(keyInput, { target: { value: 'sk-ant-' + 'api03-abcdefghijklmnopqrstuvwxyz123456' } });
    expect(screen.getByText('Detected: Anthropic Claude key (sk-ant-…)')).toBeTruthy();

    fireEvent.change(keyInput, { target: { value: 'AIza' + 'SyDummyGoogleKey12345678901234567890' } });
    expect(screen.getByText('Detected: Google Gemini key (AIza…)')).toBeTruthy();

    const keyReasonInput = screen.getByPlaceholderText(/Audit reason for key replacement/i);
    fireEvent.change(keyReasonInput, { target: { value: 'Rotating Gemini API key for testing' } });

    vi.mocked(globalThis.fetch)
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ ok: true, tested_at: 1730000100 }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        })
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify(
            makeAiPayload({
              ai: {
                provider_setting: 'claude',
                active: 'claude',
                gemini_configured: true,
                claude_configured: true,
                claude_models: { strong: 'claude-sonnet-4-20250514', fast: 'claude-3-5-haiku-20241022' },
              },
            })
          ),
          { status: 200, headers: { 'Content-Type': 'application/json' } }
        )
      );

    fireEvent.click(screen.getByRole('button', { name: /Validate & Replace Key/i }));
    await waitFor(() => {
      expect(keyInput.value).toBe('');
      expect(screen.getByText('Gemini key set ✓')).toBeTruthy();
    });

    // Test connection success (latency + model)
    vi.mocked(globalThis.fetch).mockResolvedValueOnce(
      new Response(JSON.stringify({ ok: true, latency_ms: 142, model: 'claude-3-5-haiku-20241022' }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      })
    );
    fireEvent.click(screen.getByRole('button', { name: /Test connection/i }));
    await waitFor(() => {
      expect(screen.getAllByText(/claude-3-5-haiku-20241022/i).length).toBeGreaterThan(0);
      expect(screen.getAllByText(/142 ms/i).length).toBeGreaterThan(0);
    });

    // Test connection error
    vi.mocked(globalThis.fetch).mockResolvedValueOnce(
      new Response(JSON.stringify({ ok: false, error: 'AuthenticationError: invalid x-api-key' }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      })
    );
    fireEvent.click(screen.getByRole('button', { name: /Test connection/i }));
    await waitFor(() => {
      expect(screen.getAllByText('AuthenticationError: invalid x-api-key').length).toBeGreaterThan(0);
    });
  });
});
