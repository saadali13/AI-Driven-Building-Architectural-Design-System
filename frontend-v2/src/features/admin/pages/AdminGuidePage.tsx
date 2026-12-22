import React from 'react';
import { ShieldCheck, AlertTriangle, Lock } from 'lucide-react';
import { Card } from '../../../design-system';
import { AdminPageHeader } from '../components/AdminPageHeader';
import { ALL_ADMIN_SCOPES, SCOPE_META } from '../scopeUtils';

const GLOSSARY = [
  {
    term: 'PASS',
    meaning: 'The generated floor plan satisfies municipal bylaws, geometry checks, and 2D/3D consistency.',
  },
  {
    term: 'Needs your choice',
    meaning: 'The user brief has ambiguous or competing room requirements that need confirmation before finalising.',
  },
  {
    term: 'No valid design',
    meaning: 'No layout met the required setbacks, room minimums, or plot constraints.',
  },
  {
    term: 'Verified quote',
    meaning: 'A building regulation backed by an exact quoted clause, source document, and page number.',
  },
  {
    term: 'Engineering default',
    meaning: 'An unverified fallback rate or rule used until a sourced quotation or bylaw citation is approved.',
  },
];

export const AdminGuidePage: React.FC = () => (
  <div className="space-y-6 max-w-[1440px] mx-auto animate-fade-rise">
    <AdminPageHeader
      title="Admin Guide"
      purpose="Responsibilities, least-privilege scopes, two-person approval rules, privacy safeguards, and glossary."
      breadcrumbs={[{ label: 'Admin', to: '/admin' }, { label: 'Admin Guide' }]}
    />

    <Card padding="md" className="rounded-[12px] bg-[#E6F4F1] border-teal-200 flex items-start gap-3 text-xs text-teal-900">
      <ShieldCheck className="w-4 h-4 shrink-0 text-[var(--primary)] mt-0.5" aria-hidden="true" />
      <div className="space-y-1">
        <p className="font-semibold">Five Operating Principles</p>
        <p>
          1. Least privilege (scoped access) · 2. Deliberate actions (reason + confirmation) · 3. Everything is audited · 4. Privacy by design (masked emails, no private chat browsing) · 5. Truthful data (never fabricate).
        </p>
      </div>
    </Card>

    <div className="grid md:grid-cols-2 gap-4">
      <Card padding="lg" className="rounded-[12px] bg-white space-y-2">
        <h2 className="text-sm font-bold text-ink-900">Two-Person Rule</h2>
        <p className="text-xs text-[var(--text-2)] leading-relaxed">
          Granting <span className="font-mono">super_admin</span>, publishing a Cost Configuration change, publishing a Building Regulation change, anonymising an account, and deleting a published template require approval by a second administrator with the required scope. You can never approve your own request.
        </p>
      </Card>

      <Card padding="lg" className="rounded-[12px] bg-white space-y-2">
        <div className="flex items-center gap-2">
          <Lock className="h-4 w-4 text-ink-700" aria-hidden="true" />
          <h2 className="text-sm font-bold text-ink-900">Privacy & Audit Rules</h2>
        </div>
        <p className="text-xs text-[var(--text-2)] leading-relaxed">
          Passwords, tokens, and API keys are never displayed. Emails are masked in list views. Opening a user’s design read-only, viewing a verification document, or opening a reported moderation case is permanently written to the 2-year Audit Log.
        </p>
      </Card>
    </div>

    <Card padding="lg" className="rounded-[12px] bg-white space-y-3">
      <h2 className="text-sm font-bold text-ink-900">Administrator Scopes</h2>
      <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-3">
        {ALL_ADMIN_SCOPES.map((sc) => (
          <div key={sc} className="p-3 rounded-[10px] border border-[var(--border)] bg-[#FAF8F5] space-y-1 text-xs">
            <p className="font-bold text-ink-900">
              {SCOPE_META[sc].label} <span className="font-mono text-[11px] font-normal text-[var(--text-2)]">({sc})</span>
            </p>
            <p className="text-[var(--text-2)]">{SCOPE_META[sc].description}</p>
          </div>
        ))}
      </div>
    </Card>

    <Card padding="lg" className="rounded-[12px] bg-white space-y-3">
      <h2 className="text-sm font-bold text-ink-900">Glossary</h2>
      <dl className="divide-y divide-[var(--border)] text-xs">
        {GLOSSARY.map((g) => (
          <div key={g.term} className="py-2 grid sm:grid-cols-4 gap-2">
            <dt className="font-semibold text-ink-900">{g.term}</dt>
            <dd className="sm:col-span-3 text-[var(--text-2)]">{g.meaning}</dd>
          </div>
        ))}
      </dl>
    </Card>

    <Card padding="lg" className="rounded-[12px] bg-white space-y-2">
      <div className="flex items-center gap-2 text-sm font-bold text-ink-900">
        <AlertTriangle className="w-4 h-4 text-[var(--warning)]" aria-hidden="true" />
        Escalation Paths
      </div>
      <ul className="list-disc pl-5 space-y-1 text-xs text-[var(--text-2)]">
        <li>Database latency &gt; 1s, AI model outages, or repeated 5xx errors: notify engineering immediately.</li>
        <li>Repeated <span className="font-mono">NO_VALID_DESIGN</span> or consistency failures: use Project Monitoring → Quality Watch → Report to engineering.</li>
      </ul>
    </Card>
  </div>
);
