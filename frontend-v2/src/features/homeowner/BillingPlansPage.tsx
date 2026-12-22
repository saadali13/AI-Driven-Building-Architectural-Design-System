import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { CheckCircle2, CreditCard, ExternalLink, Info, Loader2, Receipt, XCircle } from 'lucide-react';
import { Badge, Button, Card, EmptyState, ErrorBanner, PageHeader, Skeleton } from '../../design-system';
import { secureFetch } from '../../services/csrf';
import { formatLabel } from '../../utils/labels';
import { useAuth } from '../../auth/useAuth';

interface BillingProduct {
  id: string;
  plan_code: string;
  name: string;
  billing: string;
  amount_pkr: number;
  description: string;
}

interface BillingInvoice {
  id: string;
  payment_id: number;
  date: number;
  plan: string;
  amount_pkr: number;
  currency: string;
  method: string;
  status: string;
}

interface Entitlements {
  plan_code: string;
  plan_name: string;
  daily_limit: number | null;
  features: { dxf: boolean; clean_pdf: boolean; pro_badge: boolean };
}

interface BillingResponse {
  success: boolean;
  configured: boolean;
  missing_settings?: string[];
  environment?: string;
  plan?: { plan_code: string; name: string; status: string; current_period_end?: number | null };
  entitlements?: Entitlements;
  products?: BillingProduct[];
  items?: BillingInvoice[];
}

type ReturnState = 'confirming' | 'paid' | 'pending' | 'cancelled' | null;

/** Which plans each role can buy (the backend sells every product; this keeps the page relevant). */
const PLAN_CODES_BY_ROLE: Record<string, string[]> = {
  homeowner: ['plot_pass', 'homeowner_pro'],
  architect: ['professional', 'studio'],
  contractor: ['professional', 'studio'],
};

const POLL_TRIES = 5;
const POLL_MS = 3000;

const FEATURE_ROWS: { key: keyof Entitlements['features']; label: string }[] = [
  { key: 'dxf', label: 'DXF export (AutoCAD)' },
  { key: 'clean_pdf', label: 'PDF drawings without the free-plan band' },
  { key: 'pro_badge', label: 'Pro badge, listed first in the marketplace' },
];

const fmtDate = (ts?: number | null) => (ts ? new Date(ts * 1000).toLocaleDateString('en-PK') : '');

export const BillingPlansPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const checkoutState = searchParams.get('checkout');
  const orderRef = searchParams.get('ref') || '';
  const signature = searchParams.get('sig') || searchParams.get('signature') || '';
  const { user, designsToday, refreshMe } = useAuth();
  const role = String(user?.role || 'homeowner');

  const [data, setData] = useState<BillingResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyProductId, setBusyProductId] = useState<string | null>(null);
  const [cycle, setCycle] = useState<'monthly' | 'yearly'>('monthly');
  const [returnState, setReturnState] = useState<ReturnState>(
    checkoutState === 'cancelled' ? 'cancelled' : checkoutState === 'returned' && orderRef ? 'confirming' : null,
  );
  const verifyStarted = useRef(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch('/api/billing/invoices', { credentials: 'include' });
      const json = (await res.json().catch(() => ({}))) as BillingResponse & { error?: string };
      if (!res.ok || !json.success) throw new Error(json.error || 'Could not load billing information.');
      setData(json);
    } catch (err: any) {
      setError(err?.message || 'Could not load billing information.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  // Back from Safepay: the SERVER asks Safepay whether the payment finished. Never claim success ourselves.
  useEffect(() => {
    if (checkoutState !== 'returned' || !orderRef || verifyStarted.current) return;
    verifyStarted.current = true;
    let alive = true;
    const run = async () => {
      for (let i = 0; i < POLL_TRIES && alive; i += 1) {
        try {
          const res = await secureFetch('/api/payments/verify', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
            body: JSON.stringify(signature ? { ref: orderRef, sig: signature } : { ref: orderRef }),
          });
          const json = await res.json().catch(() => ({}));
          if (res.ok && json.success && json.paid !== false && json.status === 'paid') {
            if (!alive) return;
            setReturnState('paid');
            await Promise.all([load(), refreshMe().catch(() => undefined)]);
            return;
          }
          if (!res.ok && res.status !== 200) {
            if (alive) {
              setReturnState('pending');
              setError(json.error || 'Could not confirm the payment with Safepay.');
            }
            return;
          }
        } catch {
          /* network blip: try again */
        }
        if (i < POLL_TRIES - 1) await new Promise((r) => setTimeout(r, POLL_MS));
      }
      if (alive) setReturnState('pending');
    };
    void run();
    return () => {
      alive = false;
    };
  }, [checkoutState, orderRef, signature, load, refreshMe]);

  const startCheckout = async (productId: string) => {
    setBusyProductId(productId);
    setError(null);
    try {
      const res = await secureFetch('/api/payments/checkout', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify({ product_id: productId }),
      });
      const json = await res.json().catch(() => ({}));
      if (!res.ok || !json.success) {
        throw new Error(
          json.not_configured ? 'Payments are not set up on this server yet.' : json.error || 'Could not start checkout.',
        );
      }
      if (json.checkout_url) window.location.assign(String(json.checkout_url));
    } catch (err: any) {
      setError(err?.message || 'Could not start Safepay checkout.');
    } finally {
      setBusyProductId(null);
    }
  };

  const configured = Boolean(data?.configured);
  const activePlan = data?.plan || { plan_code: 'free', name: 'Free', status: 'active', current_period_end: null };
  const ent = data?.entitlements;
  const allowedCodes = PLAN_CODES_BY_ROLE[role];
  const products = (data?.products || [])
    .filter((p) => !allowedCodes || allowedCodes.includes(p.plan_code))
    .filter((p) => p.billing === 'one_time' || p.billing === cycle);
  const hasYearly = (data?.products || []).some(
    (p) => p.billing === 'yearly' && (!allowedCodes || allowedCodes.includes(p.plan_code)),
  );
  const invoices = data?.items || [];

  return (
    <div className="space-y-6 max-w-[1200px]">
      <PageHeader
        title="Billing & Plans"
        description="Your plan, what it unlocks, and your Safepay receipts."
        actions={
          <Link to="/pricing">
            <Button variant="secondary" size="sm">Compare all plans</Button>
          </Link>
        }
      />

      {returnState === 'confirming' && (
        <Card padding="md" className="flex items-center gap-2 text-xs text-[var(--ink)]" role="status">
          <Loader2 className="h-4 w-4 animate-spin text-[var(--accent)] shrink-0" />
          <span>Confirming your payment with Safepay...</span>
        </Card>
      )}
      {returnState === 'paid' && (
        <Card padding="md" className="border-[var(--accent)]/40 flex items-center gap-2 text-xs text-[var(--ink)]" role="status">
          <CheckCircle2 className="h-4 w-4 text-[var(--accent)] shrink-0" />
          <span>
            Payment confirmed. Your {activePlan.name} plan is active
            {activePlan.current_period_end ? ` until ${fmtDate(activePlan.current_period_end)}` : ''}.
          </span>
        </Card>
      )}
      {returnState === 'pending' && (
        <Card padding="md" className="flex items-center gap-2 text-xs text-[var(--muted)]" role="status">
          <Info className="h-4 w-4 shrink-0" />
          <span>
            Safepay has not confirmed this payment yet. Your plan unlocks as soon as it does; refresh this page in a
            minute. Order {orderRef}.
          </span>
        </Card>
      )}
      {returnState === 'cancelled' && (
        <Card padding="md" className="flex items-center gap-2 text-xs text-[var(--muted)]" role="status">
          <XCircle className="h-4 w-4 shrink-0" />
          <span>Checkout was cancelled. No charge was made.</span>
        </Card>
      )}

      <ErrorBanner message={error} onRetry={load} />

      {loading ? (
        <div className="space-y-4">
          <Skeleton className="h-32 w-full rounded-[12px]" />
          <Skeleton className="h-48 w-full rounded-[12px]" />
        </div>
      ) : (
        <>
          <div className="grid md:grid-cols-2 gap-4">
            <Card padding="lg" className="space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-bold text-[var(--ink)]">Current plan</h2>
                <Badge tone="accent">{ent?.plan_name || activePlan.name}</Badge>
              </div>
              <p className="text-xs text-[var(--muted)]">
                {activePlan.current_period_end
                  ? `${formatLabel(activePlan.status, 'Active')} until ${fmtDate(activePlan.current_period_end)}`
                  : 'Free plan'}
                {ent?.daily_limit ? ` · ${designsToday ?? 0} of ${ent.daily_limit} designs used today` : ''}
              </p>
              <ul className="space-y-1.5">
                {FEATURE_ROWS.filter((f) => f.key !== 'pro_badge' || role !== 'homeowner').map((f) => {
                  const on = Boolean(ent?.features?.[f.key]);
                  return (
                    <li key={f.key} className={`flex items-center gap-2 text-xs ${on ? 'text-[var(--ink)]' : 'text-[var(--muted)]'}`}>
                      {on ? (
                        <CheckCircle2 className="h-3.5 w-3.5 text-[var(--accent)]" aria-label="included" />
                      ) : (
                        <XCircle className="h-3.5 w-3.5" aria-label="not included" />
                      )}
                      {f.label}
                    </li>
                  );
                })}
              </ul>
            </Card>

            <Card padding="lg" className="space-y-2">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-bold text-[var(--ink)]">Payments</h2>
                <Badge tone={configured ? 'success' : 'warning'}>{configured ? 'Safepay sandbox' : 'Not set up'}</Badge>
              </div>
              {configured ? (
                <p className="text-xs text-[var(--muted)]">
                  Safepay sandbox - test cards only, no real money. Card and wallet numbers are never stored by
                  ArchiCraft.
                </p>
              ) : (
                <p className="text-xs text-[var(--muted)]">
                  Payments are not set up on this server yet, so plans cannot be bought right now.
                  {role === 'admin' && (data?.missing_settings?.length ?? 0) > 0
                    ? ` Missing server settings: ${data?.missing_settings?.join(', ')}.`
                    : ''}
                </p>
              )}
            </Card>
          </div>

          {products.length > 0 && (
            <div className="space-y-3">
              <div className="flex items-center justify-between gap-3">
                <h2 className="text-sm font-bold text-[var(--ink)]">Plans</h2>
                {hasYearly && (
                  <div role="group" aria-label="Billing period" className="inline-flex rounded-full border border-[var(--border)] p-0.5">
                    {(['monthly', 'yearly'] as const).map((c) => (
                      <button
                        key={c}
                        type="button"
                        aria-pressed={cycle === c}
                        onClick={() => setCycle(c)}
                        className={`px-3 py-1 text-xs rounded-full ${
                          cycle === c ? 'bg-[var(--surface-2)] text-[var(--ink)] font-semibold ring-1 ring-[var(--accent)]' : 'text-[var(--muted)]'
                        }`}
                      >
                        {c === 'monthly' ? 'Monthly' : 'Yearly'}
                      </button>
                    ))}
                  </div>
                )}
              </div>
              <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
                {products.map((prod) => {
                  const isCurrent = activePlan.plan_code === prod.plan_code;
                  return (
                    <Card key={prod.id} padding="md" className="flex flex-col justify-between gap-3">
                      <div className="space-y-1.5">
                        <div className="flex items-center justify-between gap-2">
                          <h3 className="text-sm font-bold text-[var(--ink)]">{prod.name}</h3>
                          <Badge tone={isCurrent ? 'accent' : 'neutral'}>
                            {isCurrent ? 'Current plan' : formatLabel(prod.billing === 'one_time' ? 'one-time' : prod.billing)}
                          </Badge>
                        </div>
                        <p className="text-lg font-bold font-mono text-[var(--ink)]">
                          Rs {prod.amount_pkr.toLocaleString('en-PK')}
                        </p>
                        <p className="text-xs text-[var(--muted)]">{prod.description}</p>
                      </div>
                      <Button
                        type="button"
                        variant={!configured || isCurrent ? 'secondary' : 'primary'}
                        size="sm"
                        disabled={!configured || busyProductId !== null}
                        title={configured ? 'Pay on Safepay sandbox' : 'Payments are not set up on this server yet'}
                        rightIcon={configured ? <ExternalLink className="h-3.5 w-3.5" /> : undefined}
                        onClick={() => void startCheckout(prod.id)}
                      >
                        {!configured
                          ? 'Not available yet'
                          : busyProductId === prod.id
                          ? 'Opening Safepay...'
                          : isCurrent
                          ? 'Extend plan'
                          : 'Pay with Safepay'}
                      </Button>
                    </Card>
                  );
                })}
              </div>
            </div>
          )}

          <Card padding="lg" className="space-y-3">
            <div className="flex items-center gap-2">
              <Receipt className="h-4 w-4 text-[var(--accent)]" />
              <h2 className="text-sm font-bold text-[var(--ink)]">Invoices & receipts</h2>
            </div>
            {invoices.length === 0 ? (
              <EmptyState
                icon={<CreditCard className="h-5 w-5" />}
                title="No invoices yet"
                description="Receipts appear here after Safepay confirms a payment."
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs border-collapse">
                  <thead>
                    <tr className="border-b border-[var(--border)] text-[var(--muted)]">
                      <th className="py-2 pr-3 font-semibold">Order</th>
                      <th className="py-2 pr-3 font-semibold">Plan</th>
                      <th className="py-2 pr-3 font-semibold">Date</th>
                      <th className="py-2 pr-3 font-semibold">Method</th>
                      <th className="py-2 pr-3 font-semibold">Amount</th>
                      <th className="py-2 font-semibold">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border)]">
                    {invoices.map((inv) => (
                      <tr key={inv.id}>
                        <td className="py-2.5 pr-3 font-mono text-[var(--ink)]">{inv.id}</td>
                        <td className="py-2.5 pr-3 text-[var(--ink)] font-medium">{inv.plan}</td>
                        <td className="py-2.5 pr-3 text-[var(--muted)]">{fmtDate(inv.date)}</td>
                        <td className="py-2.5 pr-3 text-[var(--muted)]">{formatLabel(inv.method, 'Safepay')}</td>
                        <td className="py-2.5 pr-3 font-mono text-[var(--ink)]">Rs {inv.amount_pkr.toLocaleString('en-PK')}</td>
                        <td className="py-2.5">
                          <Badge tone={inv.status === 'paid' ? 'success' : 'neutral'}>{formatLabel(inv.status, 'Paid')}</Badge>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </>
      )}
    </div>
  );
};

export default BillingPlansPage;
