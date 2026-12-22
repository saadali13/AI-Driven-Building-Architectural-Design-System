import React, { useEffect, useMemo, useState } from 'react';
import {
  AlertCircle,
  BadgeCheck,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Download,
  ExternalLink,
  Eye,
  FileText,
  ShieldAlert,
  ShieldCheck,
  XCircle,
} from 'lucide-react';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import { Button, Card, Toast } from '../../../design-system';
import { AdminApiError, adminApi, type AdminVerificationItem } from '../adminApi';
import { useAdminQuery, useUrlQueryState } from '../useAdminQuery';
import { RequireScope } from '../scopes';
import { useAuth } from '../../../auth/useAuth';
import { AdminPageHeader } from '../components/AdminPageHeader';
import { AdminStateGate } from '../components/NotEnabledState';
import { DataTable, type DataTableColumn } from '../components/DataTable';
import { FilterBar } from '../components/FilterBar';
import { StatusBadge } from '../components/StatusBadge';
import { DetailDrawer } from '../components/DetailDrawer';
import { Timeline } from '../components/Timeline';
import { formatKarachiTime, formatRelativeTime, maskEmail } from '../components/formatters';

type VerificationKind = 'architect' | 'contractor';
type DecisionKind = 'approve' | 'request_info' | 'reject' | 'revoke';
type ReviewStep = 1 | 2 | 3 | 4;

const KIND_META: Record<VerificationKind, { title: string; label: string; purpose: string; defaultRegisterUrl: string; registerLabel: string }> = {
  architect: {
    title: 'Architect Verification',
    label: 'Architect',
    purpose: 'Verify PCATP registrations before granting the Verified Architect badge.',
    defaultRegisterUrl: 'https://www.pcatp.org.pk/',
    registerLabel: 'PCATP official register',
  },
  contractor: {
    title: 'Contractor Verification',
    label: 'Contractor',
    purpose: 'Verify PEC constructor licences, company registration/NTN, and past projects.',
    defaultRegisterUrl: 'https://www.pec.org.pk/',
    registerLabel: 'PEC official register',
  },
};

const STATUS_FILTERS: Array<{ id: string; label: string; pillClass: string }> = [
  { id: 'all', label: 'All', pillClass: 'bg-slate-100 text-slate-700 border-slate-200' },
  { id: 'submitted', label: 'Submitted', pillClass: 'bg-blue-50 text-blue-700 border-blue-200' },
  { id: 'in_review', label: 'In review', pillClass: 'bg-amber-50 text-amber-800 border-amber-200' },
  { id: 'needs_info', label: 'Needs info', pillClass: 'bg-orange-50 text-orange-800 border-orange-200' },
  { id: 'approved', label: 'Approved', pillClass: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  { id: 'rejected', label: 'Rejected', pillClass: 'bg-red-50 text-red-700 border-red-200' },
  { id: 'revoked', label: 'Revoked', pillClass: 'bg-red-50 text-red-700 border-red-200' },
];

const FIELD_LABELS: Record<string, string> = {
  pcatp_no: 'PCATP Registration No.',
  pec_no: 'PEC Licence No.',
  pec_category: 'PEC Category',
  ntn: 'NTN / Tax ID',
  company_name: 'Firm / Company Name',
  full_name: 'Full Name',
  city: 'City',
  years_experience: 'Years of Experience',
  experience_years: 'Years of Experience',
  service_category: 'Service Category',
  portfolio_url: 'Portfolio URL',
  phone: 'Contact Phone',
  cnic: 'CNIC',
};

function humanizeField(key: string): string {
  if (FIELD_LABELS[key]) return FIELD_LABELS[key];
  return key
    .replace(/_/g, ' ')
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

function defaultFutureDate(): string {
  const d = new Date();
  d.setFullYear(d.getFullYear() + 1);
  return d.toISOString().slice(0, 10);
}

function tomorrowIsoDate(): string {
  const d = new Date();
  d.setDate(d.getDate() + 1);
  return d.toISOString().slice(0, 10);
}

const STEPS: Array<{ id: ReviewStep; label: string }> = [
  { id: 1, label: 'Applicant' },
  { id: 2, label: 'Documents' },
  { id: 3, label: 'Checklist' },
  { id: 4, label: 'Decision' },
];

const AdminVerificationContent: React.FC<{ kind: VerificationKind }> = ({ kind }) => {
  const { user } = useAuth();
  const reducedMotion = useReducedMotion();
  const [selectedKind, setSelectedKind] = useState<VerificationKind>(kind);

  useEffect(() => {
    setSelectedKind(kind);
  }, [kind]);

  const meta = KIND_META[selectedKind];
  const { values, setValues, resetAll } = useUrlQueryState({
    status: 'submitted',
    assignee: 'all',
    q: '',
    page: '1',
  });
  const pageNum = Math.max(1, Number(values.page) || 1);

  const query = useAdminQuery(
    () =>
      adminApi.getVerifications({
        kind: selectedKind,
        status: values.status === 'all' ? undefined : values.status,
        assignee: values.assignee === 'me' ? 'me' : undefined,
        expiring_days: values.status === 'expiring' ? 30 : undefined,
        q: values.q,
        page: pageNum,
        page_size: 25,
      }),
    '/api/admin/verifications',
    [selectedKind, values.status, values.assignee, values.q, pageNum]
  );

  // Fetch all statuses for this kind to compute accurate counts per status pill
  const countsQuery = useAdminQuery(
    () =>
      adminApi.getVerifications({
        kind: selectedKind,
        page: 1,
        page_size: 200,
      }),
    '/api/admin/verifications',
    [selectedKind, 'counts']
  );

  const statusCounts = useMemo(() => {
    const counts: Record<string, number> = {
      all: 0,
      submitted: 0,
      in_review: 0,
      needs_info: 0,
      approved: 0,
      rejected: 0,
      revoked: 0,
    };
    const allItems = countsQuery.data?.items || [];
    counts.all = allItems.length;
    for (const item of allItems) {
      const st = String(item.status || '').toLowerCase();
      counts[st] = (counts[st] || 0) + 1;
    }
    return counts;
  }, [countsQuery.data]);

  const [detail, setDetail] = useState<Record<string, any> | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [step, setStep] = useState<ReviewStep>(1);
  const [checklistState, setChecklistState] = useState<Record<string, { ok: boolean; note?: string }>>({});
  const [highlightedChecklist, setHighlightedChecklist] = useState<string[]>([]);
  const [docView, setDocView] = useState<{ id: string | number; title: string; url: string; mime?: string; expiresAt?: string | number } | null>(null);
  const [docLoadingId, setDocLoadingId] = useState<string | null>(null);

  const [decision, setDecision] = useState<DecisionKind>('approve');
  const [validUntil, setValidUntil] = useState<string>(() => defaultFutureDate());
  const [validUntilError, setValidUntilError] = useState<string | null>(null);
  const [decisionMessage, setDecisionMessage] = useState('');
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [toast, setToast] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);

  const openDetail = async (item: AdminVerificationItem) => {
    setDocView(null);
    setStep(1);
    setHighlightedChecklist([]);
    setValidUntilError(null);
    setSubmitError(null);
    setDecision('approve');
    setDecisionMessage('');
    setDetailLoading(true);
    try {
      const full: any = await adminApi.getVerification(item.id);
      setDetail(full);
      const vals = full?.checklist?.values || {};
      setChecklistState(vals);
      if (full?.application?.valid_until) {
        const num = Number(full.application.valid_until);
        if (Number.isFinite(num) && num > 0) {
          setValidUntil(new Date(num < 1e12 ? num * 1000 : num).toISOString().slice(0, 10));
        }
      } else {
        setValidUntil(defaultFutureDate());
      }
    } catch (err: any) {
      setToast({ type: 'error', msg: err?.message || 'Unable to load verification details.' });
      setDetail({ application: item, documents: [], checklist: { items: [], values: {} }, notes: [], timeline: [] });
      setChecklistState({});
    } finally {
      setDetailLoading(false);
    }
  };

  const openDocument = async (doc: { id: string | number; name: string; mime?: string }) => {
    setDocLoadingId(String(doc.id));
    setSubmitError(null);
    try {
      const res = await adminApi.getVerificationDocument(doc.id);
      setDocView({
        id: doc.id,
        title: res.name || doc.name,
        url: res.url,
        mime: res.mime || doc.mime,
        expiresAt: res.expires_at,
      });
    } catch (err: any) {
      const msg = err?.message || 'Unable to open document.';
      setSubmitError(msg);
      setToast({ type: 'error', msg });
    } finally {
      setDocLoadingId(null);
    }
  };

  const handleSubmitDecision = async () => {
    const appId = detail?.application?.id ?? detail?.id;
    if (!appId || submitting) return;

    setSubmitError(null);
    setValidUntilError(null);
    setHighlightedChecklist([]);

    if (decision === 'approve') {
      if (!/^\d{4}-\d{2}-\d{2}$/.test(validUntil)) {
        setValidUntilError('Please select a valid-until date (YYYY-MM-DD).');
        setSubmitError('Valid-until date is required when approving.');
        return;
      }
      if (validUntil <= new Date().toISOString().slice(0, 10)) {
        setValidUntilError('The valid-until date must be in the future.');
        setSubmitError('The valid-until date must be in the future.');
        return;
      }
    } else {
      if (decisionMessage.trim().length < 5) {
        setSubmitError('Please write a message to the applicant (at least 5 characters).');
        return;
      }
    }

    setSubmitting(true);
    try {
      const res = await adminApi.decideVerification({
        id: appId,
        decision,
        valid_until: decision === 'approve' ? validUntil : undefined,
        message: decisionMessage.trim(),
        checklist: checklistState,
      });

      const newStatus =
        res?.status ||
        (decision === 'approve'
          ? 'approved'
          : decision === 'request_info'
          ? 'needs_info'
          : decision === 'reject'
          ? 'rejected'
          : 'revoked');

      setDetail((prev) =>
        prev
          ? {
              ...prev,
              status: newStatus,
              application: prev.application ? { ...prev.application, status: newStatus } : prev.application,
            }
          : prev
      );

      setToast({
        type: 'success',
        msg:
          decision === 'approve'
            ? 'Approved - verified badge is live'
            : `Application marked as ${newStatus.replace('_', ' ')}.`,
      });

      await Promise.all([query.refetch(), countsQuery.refetch()]);
    } catch (err: any) {
      const apiMsg = err?.message || 'Unable to submit verification decision.';
      setSubmitError(apiMsg);

      if (err instanceof AdminApiError) {
        if (err.status === 409 && Array.isArray(err.fieldErrors?.checklist)) {
          const unticked = err.fieldErrors.checklist.map(String);
          setHighlightedChecklist(unticked);
          setStep(3);
        } else if (err.status === 422 && err.fieldErrors?.valid_until) {
          setValidUntilError(
            typeof err.fieldErrors.valid_until === 'string'
              ? err.fieldErrors.valid_until
              : 'Invalid valid-until date.'
          );
          setStep(4);
        }
      }
    } finally {
      setSubmitting(false);
    }
  };

  const columns: DataTableColumn<AdminVerificationItem & { age_hours?: number; applicant?: { name?: string; email?: string }; fields?: Record<string, unknown> }>[] = [
    {
      key: 'applicant_name',
      header: 'Applicant',
      render: (v) => {
        const name = v.applicant_name || v.applicant?.name || 'Applicant';
        const email = v.applicant_email || v.applicant?.email || '';
        return (
          <div>
            <p className="font-semibold text-ink-900">{name}</p>
            <p className="font-mono text-[11px] text-[var(--text-2)]">{email ? maskEmail(email) : '—'}</p>
          </div>
        );
      },
    },
    {
      key: 'registration_masked',
      header: 'Registration ID',
      render: (v) => {
        const reg =
          v.registration_masked ||
          v.fields?.pcatp_no ||
          v.fields?.pec_no ||
          v.fields?.ntn ||
          '—';
        return <span className="font-mono text-xs">{String(reg)}</span>;
      },
    },
    {
      key: 'status',
      header: 'Status',
      render: (v) => <StatusBadge status={v.status} />,
    },
    {
      key: 'submitted_at',
      header: 'Age (Oldest first)',
      render: (v) => (
        <span
          className={`text-xs tabular-nums ${v.sla_breached ? 'text-[var(--danger)] font-semibold' : 'text-[var(--text-2)]'}`}
          title={formatKarachiTime(v.submitted_at)}
        >
          {typeof v.age_hours === 'number' ? `${v.age_hours.toFixed(1)}h` : formatRelativeTime(v.submitted_at)}
          {v.sla_breached ? ' · SLA breached' : ''}
        </span>
      ),
    },
    {
      key: 'assignee',
      header: 'Assignee',
      render: (v) => <span className="text-xs text-[var(--text-2)]">{v.assignee?.name || 'Unassigned'}</span>,
    },
  ];

  const app = detail?.application || {};
  const appStatus = String(app.status || detail?.status || 'submitted');
  const fieldsObj: Record<string, unknown> = (app.fields || detail?.fields || {}) as Record<string, unknown>;
  const requiredFields: string[] = Array.isArray(app.required_fields) ? app.required_fields : [];
  const optionalFields: string[] = Array.isArray(app.optional_fields) ? app.optional_fields : [];
  const allFieldKeys = Array.from(new Set([...requiredFields, ...optionalFields, ...Object.keys(fieldsObj)]));

  const checklistItems: string[] = Array.isArray(detail?.checklist?.items) ? detail.checklist.items : [];
  const checkedCount = checklistItems.filter((item) => Boolean(checklistState[item]?.ok)).length;

  const registerUrl: string =
    typeof detail?.register_links === 'string' && detail.register_links
      ? detail.register_links
      : meta.defaultRegisterUrl;

  const docs: Array<{ id: string | number; name: string; mime?: string; size?: number }> = Array.isArray(detail?.documents)
    ? detail.documents
    : [];

  return (
    <div className="space-y-6 max-w-[1440px] mx-auto animate-fade-rise">
      {toast && (
        <Toast
          tone={toast.type === 'error' ? 'danger' : 'success'}
          title={toast.msg}
          onDismiss={() => setToast(null)}
        />
      )}

      <AdminPageHeader
        title={meta.title}
        purpose={meta.purpose}
        breadcrumbs={[{ label: 'Admin', to: '/admin' }, { label: meta.title }]}
        actions={
          <a
            href={meta.defaultRegisterUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-[6px] border border-[var(--border)] bg-white text-xs font-medium text-ink-900 hover:bg-[#FAF8F5]"
          >
            {meta.registerLabel}
            <ExternalLink className="h-3.5 w-3.5" />
          </a>
        }
      />

      {/* Kind Switcher */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div
          role="tablist"
          aria-label="Verification kind"
          className="inline-flex rounded-[8px] border border-[var(--border)] bg-white p-1 gap-1"
        >
          {(['architect', 'contractor'] as VerificationKind[]).map((k) => {
            const active = selectedKind === k;
            return (
              <button
                key={k}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => {
                  setSelectedKind(k);
                  setValues({ page: '1' });
                }}
                className={`px-3 py-1.5 rounded-[6px] text-xs font-semibold transition-colors cursor-pointer ${
                  active ? 'bg-ink-900 text-white' : 'text-[var(--text-2)] hover:text-ink-900 hover:bg-[#FAF8F5]'
                }`}
              >
                {KIND_META[k].label}
              </button>
            );
          })}
        </div>
        <span className="text-[11px] font-mono text-[var(--text-2)]">
          Sorted oldest first · 48h SLA target
        </span>
      </div>

      {/* Status Filter Pills with Counts */}
      <div className="flex flex-wrap gap-2" role="group" aria-label="Filter by verification status">
        {STATUS_FILTERS.map((sf) => {
          const active = values.status === sf.id;
          const count = statusCounts[sf.id] ?? 0;
          return (
            <button
              key={sf.id}
              type="button"
              onClick={() => setValues({ status: sf.id, page: '1' })}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full border text-xs font-semibold transition-all cursor-pointer ${
                active
                  ? 'ring-2 ring-ink-900 ring-offset-1 ' + sf.pillClass
                  : sf.pillClass + ' opacity-80 hover:opacity-100'
              }`}
            >
              <span>{sf.label}</span>
              <span className="px-1.5 py-0.2 rounded-full bg-white/80 text-[10px] font-mono tabular-nums">
                {count}
              </span>
            </button>
          );
        })}
      </div>

      <FilterBar
        search={values.q}
        onSearchChange={(q) => setValues({ q })}
        searchPlaceholder="Search applicant name..."
        onClearAll={resetAll}
      >
        <select
          aria-label="Filter by assignee"
          value={values.assignee}
          onChange={(e) => setValues({ assignee: e.target.value })}
          className="h-9 px-3 rounded-[8px] border border-[var(--border)] text-xs bg-white"
        >
          <option value="all">All assignees</option>
          <option value="me">Assigned to me</option>
        </select>
      </FilterBar>

      <AdminStateGate query={query} skeletonRows={4}>
        {(data) => {
          const sortedOldest = [...data.items].sort(
            (a, b) => Number(a.submitted_at || 0) - Number(b.submitted_at || 0)
          );
          return (
            <DataTable
              columns={columns}
              rows={sortedOldest}
              rowKey={(v) => String(v.id)}
              page={data.page}
              pageSize={data.page_size}
              total={data.total}
              onPageChange={(p) => setValues({ page: String(p) }, false)}
              onRowClick={(v) => void openDetail(v)}
              emptyText="No verification applications in this queue."
            />
          );
        }}
      </AdminStateGate>

      <DetailDrawer
        open={!!detail}
        onClose={() => setDetail(null)}
        title={app.applicant_name || detail?.applicant?.name || 'Verification Review'}
        subtitle={`${KIND_META[(app.kind as VerificationKind) || selectedKind]?.label || 'Applicant'}${
          detail?.applicant?.email ? ` · ${maskEmail(detail.applicant.email)}` : ''
        }`}
      >
        {detail && (
          <div className="space-y-4 text-xs">
            {/* Status Header + 4-Step Stepper */}
            <div className="flex items-center justify-between gap-2 pb-2 border-b border-[var(--border)]">
              <div className="flex items-center gap-2">
                <span className="text-[11px] font-mono text-[var(--text-2)]">#{String(app.id || detail.id)}</span>
                <StatusBadge status={appStatus} />
              </div>
              {detailLoading && <span className="text-[11px] text-[var(--text-2)]">Loading…</span>}
            </div>

            <nav aria-label="Verification review steps" className="grid grid-cols-4 gap-1.5">
              {STEPS.map((s) => {
                const isActive = step === s.id;
                const isDone = step > s.id;
                return (
                  <button
                    key={s.id}
                    type="button"
                    onClick={() => setStep(s.id)}
                    className={`px-2 py-2 rounded-[8px] border text-left transition-colors cursor-pointer ${
                      isActive
                        ? 'bg-ink-900 text-white border-ink-900'
                        : isDone
                        ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                        : 'bg-[#FAF8F5] text-[var(--text-2)] border-[var(--border)] hover:text-ink-900'
                    }`}
                  >
                    <div className="text-[10px] font-mono opacity-80">Step {s.id}</div>
                    <div className="font-semibold truncate">{s.label}</div>
                  </button>
                );
              })}
            </nav>

            {submitError && (
              <div
                role="alert"
                className="p-3 rounded-[8px] bg-red-50 border border-red-200 text-red-800 flex items-start gap-2"
              >
                <AlertCircle className="h-4 w-4 shrink-0 mt-0.5 text-red-600" />
                <span className="leading-relaxed font-medium">{submitError}</span>
              </div>
            )}

            <AnimatePresence mode="wait">
              <motion.div
                key={step}
                initial={reducedMotion ? undefined : { opacity: 0, y: 6 }}
                animate={reducedMotion ? undefined : { opacity: 1, y: 0 }}
                exit={reducedMotion ? undefined : { opacity: 0, y: -4 }}
                transition={{ duration: 0.14 }}
                className="space-y-4"
              >
                {/* STEP 1: APPLICANT */}
                {step === 1 && (
                  <div className="space-y-3">
                    <div className="flex items-center justify-between gap-2">
                      <p className="font-bold text-ink-900">Applicant & Submitted Fields</p>
                      <a
                        href={registerUrl}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-[6px] border border-[var(--border)] bg-white text-[11px] font-semibold text-[var(--primary)] hover:bg-[#FAF8F5]"
                      >
                        Check on official register
                        <ExternalLink className="h-3.5 w-3.5" />
                      </a>
                    </div>

                    <div className="rounded-[8px] border border-[var(--border)] overflow-hidden bg-white">
                      <table className="w-full text-left border-collapse">
                        <thead className="bg-[#FAF8F5] border-b border-[var(--border)] text-[10px] uppercase tracking-wider text-[var(--text-2)]">
                          <tr>
                            <th className="py-2 px-3">Field</th>
                            <th className="py-2 px-3">Value</th>
                            <th className="py-2 px-3 text-right">Rule</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-[var(--border)]">
                          {allFieldKeys.length === 0 ? (
                            <tr>
                              <td colSpan={3} className="py-4 px-3 text-center text-[var(--text-2)]">
                                No submitted fields recorded.
                              </td>
                            </tr>
                          ) : (
                            allFieldKeys.map((k) => {
                              const rawVal = fieldsObj[k];
                              const isMissing = rawVal === undefined || rawVal === null || String(rawVal).trim() === '';
                              const isRequired = requiredFields.includes(k);
                              return (
                                <tr key={k}>
                                  <td className="py-2 px-3 font-medium text-ink-900">{humanizeField(k)}</td>
                                  <td className="py-2 px-3 font-mono">
                                    {isMissing ? (
                                      <span className={isRequired ? 'text-red-600 font-semibold' : 'text-[var(--text-2)]'}>
                                        {isRequired ? 'Missing required value' : '—'}
                                      </span>
                                    ) : (
                                      <span className="text-ink-900 break-all">{String(rawVal)}</span>
                                    )}
                                  </td>
                                  <td className="py-2 px-3 text-right">
                                    {isRequired ? (
                                      <span className="inline-flex items-center px-1.5 py-0.5 rounded bg-amber-50 text-amber-800 border border-amber-200 text-[10px] font-semibold">
                                        Required
                                      </span>
                                    ) : (
                                      <span className="text-[10px] text-[var(--text-2)]">Optional</span>
                                    )}
                                  </td>
                                </tr>
                              );
                            })
                          )}
                        </tbody>
                      </table>
                    </div>

                    <div className="space-y-1.5 pt-2">
                      <p className="font-bold text-ink-900">Timeline</p>
                      <Timeline items={detail.timeline || []} />
                    </div>
                  </div>
                )}

                {/* STEP 2: DOCUMENTS */}
                {step === 2 && (
                  <div className="space-y-3">
                    <p className="font-bold text-ink-900">Uploaded Documents ({docs.length})</p>
                    {docs.length === 0 ? (
                      <Card padding="md" className="rounded-[8px] bg-[#FAF8F5] text-center text-[var(--text-2)]">
                        No documents uploaded with this application.
                      </Card>
                    ) : (
                      <div className="space-y-2">
                        {docs.map((doc) => (
                          <div
                            key={String(doc.id)}
                            className="p-3 rounded-[8px] border border-[var(--border)] bg-white flex items-center justify-between gap-2"
                          >
                            <div className="min-w-0 flex items-center gap-2">
                              <FileText className="h-4 w-4 text-[var(--primary)] shrink-0" />
                              <div className="min-w-0">
                                <p className="font-mono font-semibold text-ink-900 truncate">{doc.name}</p>
                                {doc.mime && <p className="text-[10px] text-[var(--text-2)]">{doc.mime}</p>}
                              </div>
                            </div>
                            <div className="flex items-center gap-1.5 shrink-0">
                              <Button
                                variant="secondary"
                                size="sm"
                                loading={docLoadingId === String(doc.id)}
                                leftIcon={<Eye className="h-3.5 w-3.5" />}
                                onClick={() => void openDocument(doc)}
                              >
                                Preview
                              </Button>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}

                    {docView && (
                      <Card padding="md" className="rounded-[10px] border-[var(--border)] bg-[#FAF8F5] space-y-2.5">
                        <div className="flex items-center justify-between gap-2">
                          <p className="font-semibold text-ink-900 truncate">{docView.title}</p>
                          <div className="flex items-center gap-2 shrink-0">
                            <a
                              href={docView.url}
                              download={docView.title}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-[6px] border border-[var(--border)] bg-white text-[11px] font-semibold text-[var(--primary)] hover:bg-paper"
                            >
                              <Download className="h-3.5 w-3.5" />
                              Download
                            </a>
                            <Button variant="secondary" size="sm" onClick={() => setDocView(null)}>
                              Close
                            </Button>
                          </div>
                        </div>

                        {docView.mime?.startsWith('image/') ? (
                          <img
                            src={docView.url}
                            alt={docView.title}
                            className="w-full max-h-72 object-contain rounded-[8px] border border-[var(--border)] bg-white"
                          />
                        ) : docView.mime === 'application/pdf' || docView.title.toLowerCase().endsWith('.pdf') ? (
                          <iframe
                            src={docView.url}
                            title={docView.title}
                            className="w-full h-72 rounded-[8px] border border-[var(--border)] bg-white"
                          />
                        ) : (
                          <div className="p-4 rounded-[8px] border border-[var(--border)] bg-white text-center text-[var(--text-2)]">
                            Preview not supported for this file type. Use Download to inspect it.
                          </div>
                        )}

                        <p className="text-[10px] font-mono text-[var(--text-2)]">
                          Audited access by {user?.email || 'admin'}
                          {docView.expiresAt ? ` · Link expires ${formatKarachiTime(docView.expiresAt)}` : ''}
                        </p>
                      </Card>
                    )}
                  </div>
                )}

                {/* STEP 3: CHECKLIST */}
                {step === 3 && (
                  <div className="space-y-3">
                    <div className="flex items-center justify-between gap-2">
                      <p className="font-bold text-ink-900">Verification Checklist</p>
                      <span className="font-mono text-[11px] font-semibold text-ink-900 tabular-nums">
                        {checkedCount} of {checklistItems.length} checked
                      </span>
                    </div>

                    <div className="h-1.5 w-full rounded-full bg-slate-100 overflow-hidden">
                      <div
                        className="h-full bg-[var(--primary)] transition-all duration-200"
                        style={{
                          width: `${checklistItems.length > 0 ? Math.round((checkedCount / checklistItems.length) * 100) : 0}%`,
                        }}
                      />
                    </div>

                    <div className="space-y-2">
                      {checklistItems.map((label) => {
                        const entry = checklistState[label] || { ok: false, note: '' };
                        const isHighlighted = highlightedChecklist.includes(label) && !entry.ok;
                        return (
                          <div
                            key={label}
                            className={`p-3 rounded-[8px] border space-y-2 transition-colors ${
                              isHighlighted
                                ? 'border-red-400 bg-red-50/70'
                                : entry.ok
                                ? 'border-emerald-200 bg-emerald-50/40'
                                : 'border-[var(--border)] bg-white'
                            }`}
                          >
                            <label className="flex items-start gap-2.5 cursor-pointer">
                              <input
                                type="checkbox"
                                checked={Boolean(entry.ok)}
                                onChange={(e) => {
                                  const checked = e.target.checked;
                                  setChecklistState((prev) => ({
                                    ...prev,
                                    [label]: { ...entry, ok: checked },
                                  }));
                                  if (checked) {
                                    setHighlightedChecklist((prev) => prev.filter((x) => x !== label));
                                  }
                                }}
                                className="mt-0.5 h-4 w-4 accent-[var(--primary)]"
                              />
                              <span className={`font-medium ${isHighlighted ? 'text-red-800' : 'text-ink-900'}`}>
                                {label}
                              </span>
                            </label>
                            <input
                              type="text"
                              value={entry.note || ''}
                              onChange={(e) =>
                                setChecklistState((prev) => ({
                                  ...prev,
                                  [label]: { ...entry, note: e.target.value },
                                }))
                              }
                              placeholder="Optional note..."
                              aria-label={`Note for ${label}`}
                              className="w-full h-8 px-2.5 rounded-[6px] border border-[var(--border)] bg-white text-[11px] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                            />
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}

                {/* STEP 4: DECISION */}
                {step === 4 && (
                  <div className="space-y-4">
                    <p className="font-bold text-ink-900">Final Decision</p>

                    <div className="grid grid-cols-2 gap-2">
                      {(
                        [
                          { id: 'approve', label: 'Approve', icon: BadgeCheck, tone: 'border-emerald-300 bg-emerald-50 text-emerald-900' },
                          { id: 'request_info', label: 'Request info', icon: ShieldAlert, tone: 'border-orange-300 bg-orange-50 text-orange-900' },
                          { id: 'reject', label: 'Reject', icon: XCircle, tone: 'border-red-300 bg-red-50 text-red-900' },
                          { id: 'revoke', label: 'Revoke', icon: ShieldCheck, tone: 'border-red-300 bg-red-50 text-red-900' },
                        ] as const
                      ).map((opt) => {
                        const Icon = opt.icon;
                        const active = decision === opt.id;
                        return (
                          <button
                            key={opt.id}
                            type="button"
                            onClick={() => {
                              setDecision(opt.id);
                              setSubmitError(null);
                              setValidUntilError(null);
                            }}
                            className={`p-2.5 rounded-[8px] border text-left flex items-center gap-2 font-semibold transition-all cursor-pointer ${
                              active
                                ? `${opt.tone} ring-2 ring-ink-900`
                                : 'border-[var(--border)] bg-white text-ink-700 hover:bg-[#FAF8F5]'
                            }`}
                          >
                            <Icon className="h-4 w-4 shrink-0" />
                            <span>{opt.label}</span>
                          </button>
                        );
                      })}
                    </div>

                    {decision === 'approve' && (
                      <div className="space-y-1.5">
                        <label htmlFor="verif-valid-until" className="block font-semibold text-ink-900">
                          Valid until (YYYY-MM-DD)
                        </label>
                        <input
                          id="verif-valid-until"
                          type="date"
                          min={tomorrowIsoDate()}
                          value={validUntil}
                          onChange={(e) => {
                            setValidUntil(e.target.value);
                            setValidUntilError(null);
                          }}
                          className={`w-full h-9 px-3 rounded-[6px] border bg-white text-xs font-mono ${
                            validUntilError ? 'border-red-500 ring-2 ring-red-200' : 'border-[var(--border)]'
                          }`}
                        />
                        {validUntilError && (
                          <p className="text-[11px] text-red-600 font-medium">{validUntilError}</p>
                        )}
                      </div>
                    )}

                    <div className="space-y-1.5">
                      <label htmlFor="verif-decision-msg" className="block font-semibold text-ink-900">
                        {decision === 'approve' ? 'Approval note (optional)' : 'Message to applicant (min 5 characters)'}
                      </label>
                      <textarea
                        id="verif-decision-msg"
                        rows={3}
                        value={decisionMessage}
                        onChange={(e) => setDecisionMessage(e.target.value)}
                        placeholder={
                          decision === 'approve'
                            ? 'Optional note recorded with approval...'
                            : 'Explain clearly what needs to be fixed or why it was declined...'
                        }
                        className="w-full p-2.5 rounded-[6px] border border-[var(--border)] bg-white text-xs focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                      />
                    </div>

                    <div className="p-3 rounded-[8px] bg-[#FAF8F5] border border-[var(--border)] flex items-center justify-between text-[11px] text-[var(--text-2)]">
                      <span>Checklist progress</span>
                      <span className="font-mono font-semibold text-ink-900">
                        {checkedCount} of {checklistItems.length} checked
                      </span>
                    </div>

                    <Button
                      variant={decision === 'reject' || decision === 'revoke' ? 'danger' : 'primary'}
                      size="md"
                      className="w-full"
                      loading={submitting}
                      leftIcon={<CheckCircle2 className="h-4 w-4" />}
                      onClick={() => void handleSubmitDecision()}
                    >
                      {decision === 'approve'
                        ? 'Approve & Issue Verified Badge'
                        : decision === 'request_info'
                        ? 'Request More Information'
                        : decision === 'reject'
                        ? 'Reject Application'
                        : 'Revoke Verification'}
                    </Button>
                  </div>
                )}
              </motion.div>
            </AnimatePresence>

            {/* Stepper Footer Navigation */}
            <div className="flex items-center justify-between pt-3 border-t border-[var(--border)]">
              <Button
                variant="secondary"
                size="sm"
                disabled={step === 1}
                leftIcon={<ChevronLeft className="h-3.5 w-3.5" />}
                onClick={() => setStep((s) => (s > 1 ? ((s - 1) as ReviewStep) : s))}
              >
                Back
              </Button>
              {step < 4 && (
                <Button
                  variant="primary"
                  size="sm"
                  rightIcon={<ChevronRight className="h-3.5 w-3.5" />}
                  onClick={() => setStep((s) => (s < 4 ? ((s + 1) as ReviewStep) : s))}
                >
                  Next: {STEPS[step].label}
                </Button>
              )}
            </div>
          </div>
        )}
      </DetailDrawer>
    </div>
  );
};

export const AdminVerificationPage: React.FC<{ kind: VerificationKind }> = ({ kind }) => (
  <RequireScope scope="verifier">
    <AdminVerificationContent kind={kind} />
  </RequireScope>
);
