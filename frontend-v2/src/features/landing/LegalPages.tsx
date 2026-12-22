import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import * as Collapsible from '@radix-ui/react-collapsible';
import { AlertTriangle, ChevronDown, Hash, Printer } from 'lucide-react';

interface LegalSection {
  id: string;
  heading: string;
  body: React.ReactNode;
}

interface LegalLayoutProps {
  title: string;
  lastUpdated: string;
  sections: LegalSection[];
}

const DEMO_OPERATOR = 'Saad Ali Qureshi (ArchiCraft AI final-year project, CUST Islamabad)';
const DEMO_EMAIL = 'support@archicraft.pk';

const LegalLayout: React.FC<LegalLayoutProps> = ({ title, lastUpdated, sections }) => {
  const [tocOpen, setTocOpen] = useState(false);

  return (
    <div className="max-w-[1200px] mx-auto px-4 sm:px-6 py-12 lg:py-16 space-y-8">
      {/* Yellow-outlined draft notice */}
      <div
        role="note"
        className="rounded-[10px] border border-[var(--warning)] bg-[var(--warning)]/10 px-4 py-3 flex items-center gap-3 text-sm text-[var(--warning)]"
      >
        <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
        <span className="font-medium">Demo draft — not yet reviewed by a lawyer.</span>
      </div>

      {/* Header + Print */}
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 border-b border-line pb-6">
        <div className="space-y-2">
          <h1 className="font-display text-4xl sm:text-5xl text-ink-900 leading-[1.04]">{title}</h1>
          <p className="text-sm text-slate-500">Last updated: {lastUpdated}</p>
        </div>
        <button
          type="button"
          onClick={() => window.print()}
          className="inline-flex items-center justify-center gap-2 min-h-[44px] px-4 rounded-[8px] border border-line bg-surface text-xs font-semibold text-ink-900 hover:border-[var(--muted)] hover:bg-[var(--surface-2)] cursor-pointer print:hidden self-start sm:self-auto"
        >
          <Printer className="h-3.5 w-3.5" aria-hidden="true" />
          Print
        </button>
      </div>

      {/* Mobile collapsible "On this page" TOC */}
      <div className="lg:hidden print:hidden">
        <Collapsible.Root
          open={tocOpen}
          onOpenChange={setTocOpen}
          className="rounded-[10px] border border-line bg-surface overflow-hidden"
        >
          <Collapsible.Trigger className="w-full min-h-[44px] px-4 py-3 flex items-center justify-between text-xs font-semibold text-ink-900 cursor-pointer">
            <span>On this page</span>
            <ChevronDown className={`h-4 w-4 text-slate-400 transition-transform ${tocOpen ? 'rotate-180' : ''}`} />
          </Collapsible.Trigger>
          <Collapsible.Content className="px-4 pb-3 pt-1 border-t border-line">
            <ul className="space-y-1.5 text-sm">
              {sections.map((s) => (
                <li key={s.id}>
                  <a
                    href={`#${s.id}`}
                    onClick={() => setTocOpen(false)}
                    className="block py-1 text-slate-400 hover:text-ink-900 transition-colors"
                  >
                    {s.heading}
                  </a>
                </li>
              ))}
            </ul>
          </Collapsible.Content>
        </Collapsible.Root>
      </div>

      {/* Desktop 2-column: Sticky left TOC + Readable body (max 72ch, 16px+) */}
      <div className="grid lg:grid-cols-12 gap-10 items-start">
        <aside className="hidden lg:block lg:col-span-4 lg:sticky lg:top-20 print:hidden">
          <nav aria-label="On this page" className="rounded-[12px] border border-line bg-surface p-5 space-y-3">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">On this page</p>
            <ul className="space-y-1.5 text-sm">
              {sections.map((s) => (
                <li key={s.id}>
                  <a
                    href={`#${s.id}`}
                    className="block py-1 text-slate-400 hover:text-ink-900 transition-colors"
                  >
                    {s.heading}
                  </a>
                </li>
              ))}
            </ul>
          </nav>
        </aside>

        <article className="lg:col-span-8 max-w-[72ch] space-y-10 text-base text-ink-700 leading-relaxed">
          {sections.map((s) => (
            <section key={s.id} id={s.id} className="scroll-mt-24 space-y-3">
              <h2 className="font-display text-2xl sm:text-3xl text-ink-900 flex items-center gap-2 group">
                <span>{s.heading}</span>
                <a
                  href={`#${s.id}`}
                  aria-label={`Link to ${s.heading}`}
                  className="opacity-40 group-hover:opacity-100 text-slate-400 hover:text-[var(--accent)] transition-opacity print:hidden"
                >
                  <Hash className="h-4 w-4" />
                </a>
              </h2>
              <div className="space-y-3 text-base leading-relaxed">{s.body}</div>
            </section>
          ))}
        </article>
      </div>
    </div>
  );
};

/* ---------------------------------------------------------------- 2. Terms and Conditions */

const TERMS_SECTIONS: LegalSection[] = [
  {
    id: 'who-we-are',
    heading: '1. Who we are',
    body: (
      <p>
        ArchiCraft AI (&ldquo;ArchiCraft&rdquo;, &ldquo;we&rdquo;, &ldquo;us&rdquo;) is operated by {DEMO_OPERATOR}, Islamabad, Pakistan. Contact:{' '}
        <a href={`mailto:${DEMO_EMAIL}`} className="text-[var(--accent)] underline underline-offset-2">{DEMO_EMAIL}</a>.
      </p>
    ),
  },
  {
    id: 'agreement',
    heading: '2. Agreement',
    body: (
      <p>
        By creating an account or using ArchiCraft you agree to these Terms, our{' '}
        <Link to="/privacy" className="text-[var(--accent)] underline underline-offset-2">Privacy Policy</Link>, our{' '}
        <Link to="/refund" className="text-[var(--accent)] underline underline-offset-2">Refund Policy</Link> and our{' '}
        <Link to="/acceptable-use" className="text-[var(--accent)] underline underline-offset-2">Acceptable Use Policy</Link>. If you use ArchiCraft for a company, you confirm you may bind that company. You must be at least 18 years old.
      </p>
    ),
  },
  {
    id: 'what-archicraft-does',
    heading: '3. What ArchiCraft does',
    body: (
      <p>
        ArchiCraft generates concept floor plans, front elevations, 3D models, cost estimates and related documents from the information you give, using automated tools including artificial intelligence and rules taken from published building regulations. It also lets homeowners find and work with architects and contractors.
      </p>
    ),
  },
  {
    id: 'important-concept-designs-only',
    heading: '4. Important: concept designs only',
    body: (
      <>
        <p>
          4.1 Designs, drawings, 3D models and cost estimates are <strong className="text-ink-900">concept and planning aids</strong>. They are not construction drawings, structural designs or approved building plans.
        </p>
        <p>
          4.2 Before building, you must have the design checked, signed and submitted by a licensed architect (PCATP) and, where needed, a structural engineer (PEC), and get approval from the relevant authority (for example CDA, LDA, DHA, Bahria Town or a cantonment board).
        </p>
        <p>
          4.3 Bylaw checks use the rules in our database for the authority you choose. Rules change and may be incomplete. Always confirm the current rules with the authority.
        </p>
        <p>
          4.4 Cost estimates are based on rates for a date and city shown with the estimate. Real costs depend on the market, site conditions, design changes and the contractor. Treat every estimate as a range.
        </p>
      </>
    ),
  },
  {
    id: 'accounts',
    heading: '5. Accounts',
    body: (
      <p>
        Keep your login safe; you are responsible for activity on your account. Tell us at once if you think your account is misused. We may suspend accounts that break these Terms or put other users at risk.
      </p>
    ),
  },
  {
    id: 'professionals-on-archicraft',
    heading: '6. Professionals on ArchiCraft',
    body: (
      <>
        <p>
          6.1 Architects and contractors must give true licence and identity documents. A verified badge means we checked the documents at the time; it is not a guarantee of work quality.
        </p>
        <p>
          6.2 Agreements for professional services are between the homeowner and the professional. ArchiCraft is not a party to them and does not supervise construction.
        </p>
        <p>
          6.3 Professionals must not ask users to pay outside agreed milestones in a misleading way, post fake bids or reviews, or use client data for anything other than the job.
        </p>
      </>
    ),
  },
  {
    id: 'payments',
    heading: '7. Payments',
    body: (
      <>
        <p>
          7.1 Prices are in PKR and shown before you pay. Payments are processed by licensed payment providers; we do not store your card or wallet details.
        </p>
        <p>
          7.2 Subscriptions renew automatically until cancelled. You can cancel in Settings; access continues until the end of the paid period.
        </p>
        <p>
          7.3 Milestone payments between homeowners and professionals are recorded on ArchiCraft but, unless we say otherwise in writing, the money is paid directly between them and ArchiCraft does not hold it.
        </p>
        <p>
          7.4 Refunds follow our <Link to="/refund" className="text-[var(--accent)] underline underline-offset-2">Refund Policy</Link>.
        </p>
      </>
    ),
  },
  {
    id: 'your-content-and-your-designs',
    heading: '8. Your content and your designs',
    body: (
      <>
        <p>8.1 You own the briefs, sketches, photos and files you upload.</p>
        <p>8.2 Subject to payment for your plan, you may use the designs generated for you for your own project, including giving them to your architect, engineer or contractor.</p>
        <p>8.3 You give us a limited licence to store and process your content to provide the service. We will not publish your designs in the public gallery without your permission.</p>
        <p>8.4 Similar briefs can produce similar designs; you do not get exclusive rights to a layout.</p>
      </>
    ),
  },
  {
    id: 'our-intellectual-property',
    heading: '9. Our intellectual property',
    body: (
      <p>
        The software, website, design system, rule database, brand and documentation belong to ArchiCraft or its licensors. You may not copy, resell, scrape or reverse engineer them.
      </p>
    ),
  },
  {
    id: 'acceptable-use',
    heading: '10. Acceptable use',
    body: (
      <p>
        You must follow our <Link to="/acceptable-use" className="text-[var(--accent)] underline underline-offset-2">Acceptable Use Policy</Link>.
      </p>
    ),
  },
  {
    id: 'availability-and-changes',
    heading: '11. Availability and changes',
    body: (
      <p>
        We work to keep ArchiCraft available but do not promise it will be uninterrupted or error-free. We may change features. We will give notice of material changes to these Terms by email or on the site; continued use after the notice means you accept them.
      </p>
    ),
  },
  {
    id: 'liability',
    heading: '12. Liability',
    body: (
      <>
        <p>
          12.1 To the extent the law allows, ArchiCraft is not liable for loss arising from building or relying on a concept design, cost estimate or bylaw check without the professional checks and approvals in section 4, or from the work of independent professionals.
        </p>
        <p>12.2 Our total liability for any claim is limited to the amount you paid us in the 12 months before the claim.</p>
        <p>12.3 Nothing in these Terms limits liability that cannot be limited under Pakistani law.</p>
      </>
    ),
  },
  {
    id: 'termination',
    heading: '13. Termination',
    body: (
      <p>
        You may close your account at any time. We may suspend or close accounts for serious or repeated breach. On closure you can download your data for 30 days, after which we delete it, except records we must keep by law.
      </p>
    ),
  },
  {
    id: 'governing-law-and-disputes',
    heading: '14. Governing law and disputes',
    body: (
      <p>
        These Terms are governed by the laws of Pakistan. We will first try to resolve any dispute through our complaints process. Courts at Islamabad have jurisdiction.
      </p>
    ),
  },
  {
    id: 'contact',
    heading: '15. Contact',
    body: (
      <p>
        <a href={`mailto:${DEMO_EMAIL}`} className="text-[var(--accent)] underline underline-offset-2">{DEMO_EMAIL}</a> · Islamabad, Pakistan
      </p>
    ),
  },
];

export const TermsPage: React.FC = () => (
  <LegalLayout title="Terms and Conditions" lastUpdated="7 December 2026" sections={TERMS_SECTIONS} />
);

/* ---------------------------------------------------------------- 3. Privacy Policy */

const PRIVACY_SECTIONS: LegalSection[] = [
  {
    id: 'what-we-collect',
    heading: '1. What we collect',
    body: (
      <p>
        <strong className="text-ink-900">What we collect:</strong> name, email, phone, role; plot details, briefs and designs; for professionals, licence and CNIC documents; payment records from the gateway (not card numbers); usage and security logs (IP, device, login times).
      </p>
    ),
  },
  {
    id: 'why-we-use-it',
    heading: '2. Why',
    body: (
      <p>
        <strong className="text-ink-900">Why:</strong> to create your designs, run the marketplace, verify professionals, process payments, keep accounts secure, and improve the service.
      </p>
    ),
  },
  {
    id: 'ai-processing',
    heading: '3. AI processing',
    body: (
      <p>
        <strong className="text-ink-900">AI processing:</strong> briefs are sent to our AI provider to read requirements and plan layouts. We do not send your CNIC, licence documents or payment details to AI providers.
      </p>
    ),
  },
  {
    id: 'sharing',
    heading: '4. Sharing',
    body: (
      <p>
        <strong className="text-ink-900">Sharing:</strong> with professionals you choose to hire or share a project with; with payment providers; with hosting and email providers who process data for us; with authorities only when the law requires it. We do not sell personal data.
      </p>
    ),
  },
  {
    id: 'security',
    heading: '5. Security',
    body: (
      <p>
        <strong className="text-ink-900">Security:</strong> encrypted connections, hashed passwords, role-based access, audit logs, private storage for documents.
      </p>
    ),
  },
  {
    id: 'retention',
    heading: '6. Retention',
    body: (
      <p>
        <strong className="text-ink-900">Retention:</strong> account data while your account is open; deleted within 30 days of closure except records we must keep (for example payment records).
      </p>
    ),
  },
  {
    id: 'your-choices',
    heading: '7. Your choices',
    body: (
      <p>
        <strong className="text-ink-900">Your choices:</strong> download your data, correct it, delete your account, and unsubscribe from marketing emails in Settings.
      </p>
    ),
  },
  {
    id: 'privacy-contact',
    heading: '8. Contact',
    body: (
      <p>
        <strong className="text-ink-900">Contact:</strong>{' '}
        <a href={`mailto:${DEMO_EMAIL}`} className="text-[var(--accent)] underline underline-offset-2">{DEMO_EMAIL}</a>.
      </p>
    ),
  },
];

export const PrivacyPage: React.FC = () => (
  <LegalLayout title="Privacy Policy" lastUpdated="7 December 2026" sections={PRIVACY_SECTIONS} />
);

/* ---------------------------------------------------------------- 4. Refund Policy */

const REFUND_SECTIONS: LegalSection[] = [
  {
    id: 'plot-pass',
    heading: '1. Plot Pass',
    body: (
      <p>
        <strong className="text-ink-900">Plot Pass:</strong> full refund within 7 days if you have not downloaded a clean PDF, DXF or GLB export.
      </p>
    ),
  },
  {
    id: 'subscriptions',
    heading: '2. Subscriptions',
    body: (
      <p>
        <strong className="text-ink-900">Subscriptions:</strong> cancel any time; no refund for the current period except where required by law or if a fault on our side stopped you using the service for more than 72 hours.
      </p>
    ),
  },
  {
    id: 'duplicate-or-failed-charges',
    heading: '3. Duplicate or failed charges',
    body: (
      <p>
        <strong className="text-ink-900">Duplicate or failed charges:</strong> refunded in full once confirmed with the payment provider.
      </p>
    ),
  },
  {
    id: 'how-to-request',
    heading: '4. How to request a refund',
    body: (
      <p>
        <strong className="text-ink-900">How:</strong> Settings → Billing → Request refund, or email{' '}
        <a href={`mailto:${DEMO_EMAIL}`} className="text-[var(--accent)] underline underline-offset-2">{DEMO_EMAIL}</a>. Refunds return to the original payment method in 7–14 working days.
      </p>
    ),
  },
];

export const RefundPage: React.FC = () => (
  <LegalLayout title="Refund Policy" lastUpdated="7 December 2026" sections={REFUND_SECTIONS} />
);

/* ---------------------------------------------------------------- 5. Acceptable Use Policy */

const AUP_SECTIONS: LegalSection[] = [
  {
    id: 'prohibited-conduct',
    heading: '1. Prohibited conduct',
    body: (
      <p>
        You must not: upload someone else&apos;s documents or designs without permission; give false licence or identity documents; post fake jobs, bids or reviews; harass users; try to access other users&apos; data; probe, scan or attack the service; scrape or bulk-download content; use ArchiCraft to break any law, including the Prevention of Electronic Crimes Act 2016.
      </p>
    ),
  },
  {
    id: 'enforcement',
    heading: '2. Enforcement',
    body: (
      <p>We may remove content and suspend accounts that break this policy.</p>
    ),
  },
];

export const AcceptableUsePage: React.FC = () => (
  <LegalLayout title="Acceptable Use Policy" lastUpdated="7 December 2026" sections={AUP_SECTIONS} />
);
