import React, { useEffect, useState } from 'react';
import { BadgeCheck, Clock, FileText, ShieldAlert, Trash2, Upload } from 'lucide-react';
import { Button, Card, EmptyState, PageHeader, Skeleton, Stepper, Toast } from '../../design-system';
import { communityApi } from '../../services/communityApi';
import { usePublicConfig } from '../../services/publicConfig';
import { Timeline } from '../admin/components/Timeline';
import { formatKarachiTime } from '../admin/components/formatters';
import { normalizeCnic, normalizePhone, trimInput } from '../../utils/postel';

const FIELD_LABELS: Record<string, string> = {
  pcatp_number: 'PCATP registration number',
  name_on_certificate: 'Name on certificate',
  registration_valid_until: 'Registration valid until',
  firm_name: 'Firm name',
  firm_address: 'Firm address',
  portfolio_url: 'Portfolio link (optional)',
  city: 'City',
  phone: 'Phone',
  pec_licence_number: 'PEC licence number',
  pec_category: 'PEC category',
  company_name: 'Company name',
  ntn: 'NTN',
  office_address: 'Office address',
  past_projects: 'Past projects (optional)',
  website: 'Website (optional)',
  service_category: 'Service category',
  business_name: 'Business name',
  address: 'Address',
  pec_registration: 'PEC registration (optional)',
  sample_work: 'Sample work (optional)',
};

function readFileAsBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const result = String(reader.result || '');
      const comma = result.indexOf(',');
      resolve(comma >= 0 ? result.slice(comma + 1) : result);
    };
    reader.onerror = () => reject(new Error('Failed to read file.'));
    reader.readAsDataURL(file);
  });
}

function formatFileSize(bytes?: number | null): string {
  const n = Number(bytes || 0);
  if (!Number.isFinite(n) || n <= 0) return '';
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / (1024 * 1024)).toFixed(2)} MB`;
}

export const VerificationPage: React.FC = () => {
  const publicConfig = usePublicConfig();
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [formFields, setFormFields] = useState<Record<string, string>>({});
  const [resubmitNote, setResubmitNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [toast, setToast] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);

  const load = async () => {
    setLoading(true);
    try {
      const res = await communityApi.getMyVerification();
      setData(res);
      const latest = res.applications?.[0];
      if (latest?.fields) {
        setFormFields(latest.fields);
      }
    } catch {
      setData({ enabled: false });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void Promise.resolve().then(load);
  }, []);

  if (loading) {
    return (
      <div className="max-w-[1200px]">
        <Skeleton className="h-48 w-full rounded-[12px]" />
      </div>
    );
  }

  if (publicConfig?.feature_verification === false || data?.enabled === false) {
    return (
      <div className="space-y-6 max-w-[1200px]">
        <PageHeader title="Get Verified" description="Professional credential verification for architects, contractors, and providers." />
        <Card padding="lg" className="rounded-[12px]">
          <EmptyState
            icon={<Clock className="h-5 w-5" />}
            title="Verification unavailable"
            description="Professional verification applications are not open right now."
          />
        </Card>
      </div>
    );
  }

  const latestApp = data?.applications?.[0] || null;
  const reqFields: string[] = (data?.fields?.required || []).filter((f: string) => !/cnic/i.test(f));
  const optFields: string[] = (data?.fields?.optional || []).filter((f: string) => !/cnic/i.test(f));
  const docs: any[] = latestApp?.documents || [];
  const status = String(latestApp?.status || 'draft');
  const isApproved = Boolean(data?.badge || status === 'approved');
  const isSubmitted = status === 'submitted' || status === 'in_review' || status === 'under_review';
  const isRejected = status === 'rejected' || status === 'needs_info';

  const allRequiredFilled = reqFields.every((f) => Boolean(String(formFields[f] || '').trim()));
  const hasDoc = docs.length > 0;
  const canSubmit = Boolean(latestApp?.id) && allRequiredFilled && hasDoc && !isSubmitted && !isApproved;

  const currentStep = isApproved ? 4 : isSubmitted ? 3 : allRequiredFilled && hasDoc ? 2 : allRequiredFilled ? 1 : 0;

  const submitDisabledReason = isApproved
    ? 'Your account is already verified.'
    : isSubmitted
    ? 'Your application is currently under review.'
    : !allRequiredFilled
    ? 'Fill in all required fields and save your draft first.'
    : !hasDoc
    ? 'Upload at least 1 supporting document before submitting.'
    : !latestApp?.id
    ? 'Save your draft first.'
    : '';

  const handleSave = async () => {
    const cleanedFields: Record<string, string> = {};
    for (const [k, v] of Object.entries(formFields)) {
      cleanedFields[k] = typeof v === 'string' ? trimInput(v) : v;
    }
    if (cleanedFields.phone) {
      const phoneCheck = normalizePhone(cleanedFields.phone);
      if (!phoneCheck.ok) {
        setToast({ type: 'error', msg: phoneCheck.error || 'Check phone format.' });
        return;
      }
      cleanedFields.phone = phoneCheck.display || phoneCheck.value || cleanedFields.phone;
    }
    if (cleanedFields.cnic) {
      const cnicCheck = normalizeCnic(cleanedFields.cnic);
      if (!cnicCheck.ok) {
        setToast({ type: 'error', msg: cnicCheck.error || 'Check CNIC format.' });
        return;
      }
      cleanedFields.cnic = cnicCheck.value || cleanedFields.cnic;
    }
    setBusy(true);
    try {
      await communityApi.saveVerification({ id: latestApp?.id, fields: cleanedFields });
      setToast({ type: 'success', msg: 'Draft saved.' });
      await load();
    } catch (err: any) {
      setToast({ type: 'error', msg: err?.message || 'Save failed.' });
    } finally {
      setBusy(false);
    }
  };

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    // the server takes licences as PDF only (store/community.py, v_document)
    if (file.type !== 'application/pdf' && !/\.pdf$/i.test(file.name)) {
      setToast({ type: 'error', msg: 'Upload your licence as a PDF. A photo can be saved as a PDF on your phone first.' });
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      setToast({ type: 'error', msg: 'File must be 5 MB or smaller.' });
      return;
    }
    setBusy(true);
    try {
      let verId = latestApp?.id;
      if (!verId) {
        const saved = await communityApi.saveVerification({ fields: formFields });
        verId = saved.id;
      }
      const b64 = await readFileAsBase64(file);
      await communityApi.uploadVerificationDocument({
        verification_id: verId,
        name: file.name,
        mime: file.type || 'application/octet-stream',
        data_base64: b64,
      });
      setToast({ type: 'success', msg: `${file.name} uploaded.` });
      await load();
    } catch (err: any) {
      setToast({ type: 'error', msg: err?.message || 'Upload failed.' });
    } finally {
      setBusy(false);
    }
  };

  const handleSubmit = async () => {
    if (!latestApp?.id || !canSubmit) return;
    setBusy(true);
    try {
      await communityApi.saveVerification({ id: latestApp.id, fields: formFields });
      await communityApi.submitVerification(latestApp.id, resubmitNote || undefined);
      setResubmitNote('');
      setToast({ type: 'success', msg: 'Verification application submitted.' });
      await load();
    } catch (err: any) {
      setToast({ type: 'error', msg: err?.message || 'Submit failed.' });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6 max-w-[1200px]">
      {toast && <Toast tone={toast.type === 'error' ? 'danger' : 'success'} title={toast.msg} onDismiss={() => setToast(null)} />}

      <PageHeader
        title="Get Verified"
        description="Submit your professional registration details and supporting documents (never CNIC)."
      />

      <Card padding="md" className="rounded-[12px] bg-white">
        <Stepper
          steps={['Details', 'Documents', 'Submit', 'Under review', 'Verified']}
          currentStep={currentStep}
        />
      </Card>

      {data?.badge && (
        <Card padding="md" className="rounded-[12px] bg-emerald-50 border-emerald-200 flex items-center gap-3 text-xs text-emerald-900">
          <BadgeCheck className="h-5 w-5 text-emerald-700 shrink-0" />
          <div>
            <p className="font-bold">{data.badge.label}</p>
            {data.badge.valid_until && <p>Valid until: {formatKarachiTime(data.badge.valid_until)}</p>}
          </div>
        </Card>
      )}

      {isSubmitted && (
        <Card padding="md" className="rounded-[12px] bg-amber-50 border-amber-200 flex items-center gap-3 text-xs text-amber-900">
          <Clock className="h-5 w-5 text-amber-700 shrink-0" />
          <div>
            <p className="font-bold">Application under review</p>
            <p>Our verification team is checking your registration details and documents.</p>
          </div>
        </Card>
      )}

      {isRejected && (
        <Card padding="md" className="rounded-[12px] bg-red-50 border-red-200 flex items-start gap-3 text-xs text-red-900">
          <ShieldAlert className="h-5 w-5 text-danger shrink-0 mt-0.5" />
          <div className="space-y-1">
            <p className="font-bold">
              {status === 'rejected' ? 'Application rejected' : 'More information requested'}
            </p>
            {latestApp?.admin_message && <p>Reason: {latestApp.admin_message}</p>}
          </div>
        </Card>
      )}

      <Card padding="lg" className="rounded-[12px] space-y-4 text-xs bg-white">
        <h2 className="text-sm font-bold text-ink-900">Registration Details</h2>
        <div className="grid sm:grid-cols-2 gap-4">
          {reqFields.map((f) => {
            const label = FIELD_LABELS[f] || f.replace(/_/g, ' ');
            const inputType = f === 'registration_valid_until' ? 'date' : 'text';
            const inputId = `ver-${f}`;
            return (
              <div key={f} className="space-y-1">
                <label htmlFor={inputId} className="block font-semibold text-ink-900">
                  {label} <span className="text-danger">*</span>
                </label>
                <input
                  id={inputId}
                  type={inputType}
                  value={formFields[f] || ''}
                  onChange={(e) => setFormFields({ ...formFields, [f]: e.target.value })}
                  className="w-full h-9 px-3 rounded-[8px] border border-line bg-white"
                />
                {f === 'pcatp_number' && (
                  <p className="text-[11px] text-[var(--text-2)]">
                    Required to verify your active listing on the Pakistan Council of Architects &amp; Town Planners register.
                  </p>
                )}
              </div>
            );
          })}
          {optFields.map((f) => {
            const label = FIELD_LABELS[f] || f.replace(/_/g, ' ');
            const inputId = `ver-${f}`;
            return (
              <div key={f} className="space-y-1">
                <label htmlFor={inputId} className="block font-semibold text-ink-900">
                  {label}
                </label>
                <input
                  id={inputId}
                  type="text"
                  value={formFields[f] || ''}
                  onChange={(e) => setFormFields({ ...formFields, [f]: e.target.value })}
                  className="w-full h-9 px-3 rounded-[8px] border border-line bg-white"
                />
              </div>
            );
          })}
        </div>

        <div className="space-y-2.5 pt-3 border-t border-line">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <p className="font-semibold text-ink-900">Documents (PDF, max 5 MB)</p>
              <p className="text-[11px] text-[var(--text-2)]">Upload at least 1 registration certificate or licence.</p>
            </div>
            <label className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-[6px] border border-line bg-white hover:bg-paper cursor-pointer font-medium">
              <Upload className="h-3.5 w-3.5" />
              Upload Document
              <input type="file" accept=".pdf,application/pdf" onChange={(e) => void handleUpload(e)} className="hidden" />
            </label>
          </div>
          {docs.map((d) => {
            const sizeStr = formatFileSize(d.size_bytes ?? d.size);
            return (
              <div key={String(d.id)} className="flex items-center justify-between p-2.5 rounded-[8px] bg-paper border border-line">
                <div className="flex items-center gap-2 min-w-0">
                  <FileText className="h-4 w-4 text-accent shrink-0" />
                  <span className="font-mono truncate">{d.name}</span>
                  {sizeStr && <span className="text-[11px] text-[var(--text-2)] shrink-0">({sizeStr})</span>}
                </div>
                <button
                  type="button"
                  onClick={() => void communityApi.deleteVerificationDocument(d.id).then(load)}
                  className="text-danger hover:underline inline-flex items-center gap-1 cursor-pointer shrink-0"
                >
                  <Trash2 className="h-3.5 w-3.5" /> Remove
                </button>
              </div>
            );
          })}
        </div>

        {isRejected && (
          <div className="space-y-1">
            <label htmlFor="ver-resubmit-note" className="block font-semibold text-ink-900">
              Note for reviewer
            </label>
            <textarea
              id="ver-resubmit-note"
              rows={2}
              value={resubmitNote}
              onChange={(e) => setResubmitNote(e.target.value)}
              placeholder="Explain what you updated before resubmitting..."
              className="w-full p-2.5 rounded-[8px] border border-line"
            />
          </div>
        )}

        <div className="flex flex-wrap items-center gap-3 pt-1">
          <Button variant="secondary" size="sm" disabled={busy} onClick={() => void handleSave()}>
            Save Draft
          </Button>
          <Button variant="primary" size="sm" disabled={busy || !canSubmit} onClick={() => void handleSubmit()}>
            Submit for Verification
          </Button>
          {!canSubmit && submitDisabledReason && (
            <span className="text-[11px] text-[var(--text-2)]">{submitDisabledReason}</span>
          )}
        </div>
      </Card>

      {latestApp?.timeline && (
        <Card padding="lg" className="rounded-[12px] space-y-3 bg-white">
          <h2 className="text-sm font-bold text-ink-900">Application Timeline</h2>
          <Timeline items={latestApp.timeline} />
        </Card>
      )}
    </div>
  );
};
