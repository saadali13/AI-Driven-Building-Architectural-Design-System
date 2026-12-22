import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, fireEvent, act } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';

const secureFetchMock = vi.fn();
vi.mock('../services/csrf', () => ({ secureFetch: (...a: any[]) => secureFetchMock(...a) }));
const refreshMe = vi.fn(async () => undefined);
let role = 'homeowner';
vi.mock('../auth/useAuth', () => ({
  useAuth: () => ({ user: { id: 1, role, name: 'Test' }, designsToday: 3, refreshMe, isAuthenticated: true, authReady: true }),
}));

import { BillingPlansPage } from '../features/homeowner/BillingPlansPage';
import { UpgradePrompt } from '../components/UpgradePrompt';
import { announceUpgrade, isUpgradeError, UpgradeRequiredError } from '../services/upgrade';

const PRODUCTS = [
  { id: 'plot_pass', plan_code: 'plot_pass', name: 'Plot Pass', billing: 'one_time', amount_pkr: 2999, description: 'd1' },
  { id: 'homeowner_pro_monthly', plan_code: 'homeowner_pro', name: 'Homeowner Pro (Monthly)', billing: 'monthly', amount_pkr: 1499, description: 'd2' },
  { id: 'homeowner_pro_yearly', plan_code: 'homeowner_pro', name: 'Homeowner Pro (Yearly)', billing: 'yearly', amount_pkr: 14999, description: 'd3' },
  { id: 'professional_monthly', plan_code: 'professional', name: 'Professional Verified (Monthly)', billing: 'monthly', amount_pkr: 2499, description: 'd4' },
];
const invoices = (over: Record<string, unknown> = {}) => ({
  success: true, configured: true, missing_settings: [], environment: 'sandbox',
  plan: { plan_code: 'free', name: 'Free', status: 'active', current_period_end: null },
  entitlements: { plan_code: 'free', plan_name: 'Free', daily_limit: 20, features: { dxf: false, clean_pdf: false, pro_badge: false } },
  products: PRODUCTS, items: [], ...over,
});
const fetchMock = vi.fn();

const renderAt = (url: string) =>
  render(
    <MemoryRouter initialEntries={[url]}>
      <Routes><Route path="/app/:role/billing" element={<BillingPlansPage />} /></Routes>
    </MemoryRouter>,
  );

describe('Billing & Plans', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    role = 'homeowner';
    vi.stubGlobal('fetch', fetchMock);
  });
  afterEach(() => vi.unstubAllGlobals());

  it('shows only the role\'s plans, the plan limits, and switches monthly / yearly', async () => {
    fetchMock.mockResolvedValue(new Response(JSON.stringify(invoices()), { status: 200 }));
    renderAt('/app/homeowner/billing');
    expect(await screen.findByText('Plot Pass')).toBeTruthy();
    expect(screen.getByText('Homeowner Pro (Monthly)')).toBeTruthy();
    expect(screen.queryByText(/Professional Verified/)).toBeNull();
    expect(screen.getByText(/3 of 20 designs used today/)).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Yearly' }));
    expect(screen.getByText('Homeowner Pro (Yearly)')).toBeTruthy();
    expect(screen.queryByText('Homeowner Pro (Monthly)')).toBeNull();
  });

  it('not configured: calm notice, buttons disabled, admin sees the missing setting names', async () => {
    role = 'admin';
    fetchMock.mockResolvedValue(new Response(JSON.stringify(invoices({ configured: false, missing_settings: ['SAFEPAY_API_KEY'] })), { status: 200 }));
    renderAt('/app/admin/billing');
    expect(await screen.findByText(/Missing server settings: SAFEPAY_API_KEY/)).toBeTruthy();
    const buttons = screen.getAllByRole('button', { name: /Not available yet/ });
    expect(buttons.every((b) => (b as HTMLButtonElement).disabled)).toBe(true);
  });

  it('returned and paid: the server confirms, the page says so and refreshes the profile', async () => {
    fetchMock.mockResolvedValue(new Response(JSON.stringify(invoices()), { status: 200 }));
    secureFetchMock.mockResolvedValue(new Response(JSON.stringify({ success: true, status: 'paid', paid: true }), { status: 200 }));
    renderAt('/app/homeowner/billing?checkout=returned&ref=AC-1-ABC');
    expect(await screen.findByText(/Payment confirmed/)).toBeTruthy();
    expect(secureFetchMock).toHaveBeenCalledWith('/api/payments/verify', expect.objectContaining({ method: 'POST' }));
    expect(JSON.parse(secureFetchMock.mock.calls[0][1].body)).toEqual({ ref: 'AC-1-ABC' });
    expect(refreshMe).toHaveBeenCalled();
  });

  it('returned but not confirmed: never claims success', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    fetchMock.mockResolvedValue(new Response(JSON.stringify(invoices()), { status: 200 }));
    secureFetchMock.mockImplementation(async () => new Response(JSON.stringify({ success: true, status: 'pending', paid: false }), { status: 200 }));
    renderAt('/app/homeowner/billing?checkout=returned&ref=AC-2-XYZ');
    await act(async () => { await vi.advanceTimersByTimeAsync(20000); });
    expect(await screen.findByText(/has not confirmed this payment yet/)).toBeTruthy();
    expect(screen.queryByText(/Payment confirmed/)).toBeNull();
    expect(secureFetchMock).toHaveBeenCalledTimes(5);
    vi.useRealTimers();
  });

  it('cancelled checkout says no charge was made', async () => {
    fetchMock.mockResolvedValue(new Response(JSON.stringify(invoices()), { status: 200 }));
    renderAt('/app/homeowner/billing?checkout=cancelled&ref=AC-3');
    expect(await screen.findByText(/No charge was made/)).toBeTruthy();
    expect(secureFetchMock).not.toHaveBeenCalled();
  });
});

describe('Upgrade prompt (HTTP 402)', () => {
  it('opens one dialog with the server message and a way to the plans', async () => {
    render(<MemoryRouter><UpgradePrompt /></MemoryRouter>);
    act(() => announceUpgrade({ message: 'DXF export (AutoCAD) is part of Plot Pass.', feature: 'dxf' }));
    expect(await screen.findByText('Available on a paid plan')).toBeTruthy();
    expect(screen.getByText(/DXF export \(AutoCAD\) is part of Plot Pass/)).toBeTruthy();
    expect(screen.getByRole('button', { name: 'See plans' })).toBeTruthy();
    expect(isUpgradeError(new UpgradeRequiredError('x', 'dxf'))).toBe(true);
    expect(isUpgradeError(new Error('x'))).toBe(false);
  });
});
