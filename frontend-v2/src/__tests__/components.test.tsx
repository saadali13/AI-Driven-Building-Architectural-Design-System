import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter, Routes, Route } from 'react-router-dom';
import { AuthProvider } from '../auth/AuthProvider';
import { ProtectedRoute } from '../auth/ProtectedRoute';
import { BriefReviewGate } from '../features/homeowner/BriefReviewGate';

describe('ProtectedRoute', () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it('redirects unauthenticated users to /login', async () => {
    // no session cookie: the server answers /api/auth/me with 401
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(JSON.stringify({ success: false }), { status: 401 }));
    render(
      <MemoryRouter initialEntries={['/app/homeowner']}>
        <AuthProvider>
          <Routes>
            <Route path="/login" element={<div>Login Page</div>} />
            <Route
              path="/app/homeowner"
              element={
                <ProtectedRoute role="customer">
                  <div>Homeowner Area</div>
                </ProtectedRoute>
              }
            />
          </Routes>
        </AuthProvider>
      </MemoryRouter>
    );
    expect(await screen.findByText('Login Page')).toBeTruthy();
  });

  it('shows 403 Not Authorised when homeowner opens /app/admin', async () => {
    localStorage.setItem('archicraft_v2_token', 'test-token-123');
    localStorage.setItem(
      'archicraft_v2_user',
      JSON.stringify({
        id: 'u1',
        name: 'Homeowner',
        email: 'h@archicraft.pk',
        phone: '',
        role: 'customer',
        status: 'active',
        createdAt: '2026-01-01',
      })
    );
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => ({
          success: true,
          user: { id: 'u1', email: 'h@archicraft.pk', name: 'Homeowner', role: 'homeowner' },
        }),
      })
    );

    render(
      <MemoryRouter initialEntries={['/app/admin']}>
        <AuthProvider>
          <Routes>
            <Route
              path="/app/admin"
              element={
                <ProtectedRoute role="admin">
                  <div>Admin Console</div>
                </ProtectedRoute>
              }
            />
          </Routes>
        </AuthProvider>
      </MemoryRouter>
    );
    expect(await screen.findByText(/Error 403: not authorised/i)).toBeTruthy();
    expect(screen.queryByText('Admin Console')).toBeNull();
    vi.unstubAllGlobals();
  });
});

describe('BriefReviewGate', () => {
  it('blocks Approve & Generate until "I have reviewed this brief" is checked', () => {
    const onApprove = vi.fn();
    render(
      <BriefReviewGate
        promptText="5 marla house 25x45, 2 storey, 3 bedrooms"
        reading={{
          plot: { width_ft: 25, length_ft: 45 },
          storeys: 2,
          authority: 'LDA',
          checklist: ['3 bedrooms'],
          missing: [],
        }}
        budgetTier="standard"
        onBudgetTierChange={vi.fn()}
        onPromptChange={vi.fn()}
        onReAnalyse={vi.fn()}
        onBack={vi.fn()}
        onApproveAndGenerate={onApprove}
      />
    );

    const btn = screen.getByRole('button', { name: /Approve & Generate/i });
    expect((btn as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(btn);
    expect(onApprove).not.toHaveBeenCalled();

    const checkbox = screen.getByLabelText(/I have reviewed this brief/i);
    fireEvent.click(checkbox);
    expect((btn as HTMLButtonElement).disabled).toBe(false);
    fireEvent.click(btn);
    expect(onApprove).toHaveBeenCalledTimes(1);
  });
});
