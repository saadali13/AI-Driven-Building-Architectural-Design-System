import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import * as Collapsible from '@radix-ui/react-collapsible';
import { ChevronDown, Mail, Sparkles, ArrowRight, CheckCircle2, Send } from 'lucide-react';
import { Card, PageHeader, Button, Input } from '../../design-system';

const EXAMPLE_PROMPTS = [
  { label: '5 Marla Modern', text: '5 marla house 25x45, 2 storey, 3 bedrooms, kitchen, TV lounge, car porch, CDA Islamabad' },
  { label: '10 Marla Family', text: '10 marla 35x65, 2 storey, 4 bedrooms with attached baths, drawing room, dining, dirty kitchen, servant quarter' },
  { label: '1 Kanal Villa', text: '1 kanal 50x90, 2 storey, 5 bedrooms, double-height lounge, study, lawn, 2-car porch, Bahria Town' },
  { label: 'Corner Plot', text: '7 marla corner plot 30x55, 2 storey, 4 bedrooms, side lawn, 2-car porch, LDA Lahore' },
  { label: 'Roman Urdu', text: '5 marla ghar 25x45, 2 manzil, 3 kamray, kitchen, TV lounge, car porch, Lahore' },
];

const HELP_FAQS = [
  {
    q: 'What do "Design ready", "We need one decision from you", and "This brief can\'t be built as asked" mean?',
    a: '"Design ready" means the layout passed room, circulation, and setback checks. "We need one decision from you" means two valid site or room trade-offs exist and you pick one. "This brief can\'t be built as asked" means the requested rooms exceed the plot/by-law area and the server suggests feasible alternatives.',
  },
  {
    q: 'How does the Front / Exterior picker work?',
    a: 'Every design includes an exterior front specification (gate, boundary, palette, and facade elements) shown in 3D and elevation. You can switch styles or variations without regenerating the interior floor plan.',
  },
  {
    q: 'How is the PKR construction cost calculated?',
    a: 'Quantities (brick masonry, RCC slab, plaster, tiles, doors, windows) are measured from the checked plan and multiplied by sourced material and labour rates. Front works (gate, boundary, lawn) are shown as a separate unverified allowance. This is an approximate engineering estimate, not a binding contractor quotation.',
  },
];

export const HelpSupportPage: React.FC = () => {
  const [openIdx, setOpenIdx] = useState<number | null>(0);
  const [subject, setSubject] = useState('');
  const [message, setMessage] = useState('');
  const [ticketRef, setTicketRef] = useState<string | null>(null);

  const handleSubmitTicket = (e: React.FormEvent) => {
    e.preventDefault();
    if (!subject.trim() || !message.trim()) return;
    const refId = `SUP-${Date.now().toString().slice(-6)}`;
    setTicketRef(refId);
    setSubject('');
    setMessage('');
  };

  return (
    <div className="space-y-6 max-w-4xl">
      <PageHeader
        title="Help & Support"
        description="Guides for writing prompts, reviewing your Design Brief, understanding statuses and reading PKR cost estimates."
      />

      <Card padding="lg" className="bg-[var(--surface-1)] border-[var(--border)] space-y-4">
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-[var(--accent)]" />
          <h2 className="text-sm font-bold text-[var(--ink)]">How to write a good prompt</h2>
        </div>
        <p className="text-xs text-[var(--muted)] leading-relaxed">
          Include plot size (Marla/Kanal or feet), storeys, bedroom count, key rooms (kitchen, lounge, drawing room, car porch), and housing authority (CDA, LDA, DHA, Bahria) if known.
        </p>
        <div className="grid sm:grid-cols-2 gap-2.5">
          {EXAMPLE_PROMPTS.map((ex) => (
            <div key={ex.label} className="p-3 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] space-y-1">
              <p className="text-[11px] font-bold text-[var(--ink)]">{ex.label}</p>
              <p className="text-xs text-[var(--muted)] font-mono">{ex.text}</p>
            </div>
          ))}
        </div>
        <Link to="/app/homeowner/new-design" className="inline-block">
          <Button variant="primary" size="sm" rightIcon={<ArrowRight className="h-3.5 w-3.5" />}>
            Try in New Design
          </Button>
        </Link>
      </Card>

      <div className="grid md:grid-cols-2 gap-4">
        <Card padding="lg" className="bg-[var(--surface-1)] border-[var(--border)] space-y-2">
          <h2 className="text-sm font-bold text-[var(--ink)]">The 3 Input Methods</h2>
          <ul className="space-y-1.5 text-xs text-[var(--muted)]">
            <li>• <strong className="text-[var(--ink)]">Prompt:</strong> Free-text or Roman Urdu description.</li>
            <li>• <strong className="text-[var(--ink)]">Guided Form:</strong> 6-step form with plot presets and room counts.</li>
            <li>• <strong className="text-[var(--ink)]">AI Interview:</strong> Conversational Q&amp;A that builds your brief.</li>
          </ul>
        </Card>
        <Card padding="lg" className="bg-[var(--surface-1)] border-[var(--border)] space-y-2">
          <h2 className="text-sm font-bold text-[var(--ink)]">Reading Your Design Brief</h2>
          <p className="text-xs text-[var(--muted)] leading-relaxed">
            Before generation starts, the Design Brief Review shows extracted dimensions, assumed authority setbacks, and any missing fields so you can adjust them before spending a daily generation.
          </p>
        </Card>
      </div>

      <Card padding="lg" className="bg-[var(--surface-1)] border-[var(--border)] space-y-3">
        <h2 className="text-sm font-bold text-[var(--ink)]">Frequently Asked Questions</h2>
        <div className="space-y-2">
          {HELP_FAQS.map((item, idx) => {
            const isOpen = openIdx === idx;
            return (
              <Collapsible.Root
                key={item.q}
                open={isOpen}
                onOpenChange={(open) => setOpenIdx(open ? idx : null)}
                className="border border-[var(--border)] rounded-[8px] overflow-hidden bg-[var(--surface-2)]/40"
              >
                <Collapsible.Trigger className="w-full px-4 py-3 flex items-center justify-between text-left text-xs font-semibold text-[var(--ink)] hover:bg-[var(--surface-2)] cursor-pointer">
                  <span>{item.q}</span>
                  <ChevronDown className={`h-4 w-4 text-[var(--muted)] transition-transform ${isOpen ? 'rotate-180' : ''}`} />
                </Collapsible.Trigger>
                <Collapsible.Content className="px-4 pb-3 pt-2 border-t border-[var(--border)] text-xs text-[var(--muted)] leading-relaxed">
                  {item.a}
                </Collapsible.Content>
              </Collapsible.Root>
            );
          })}
        </div>
      </Card>

      <Card padding="lg" className="bg-[var(--surface-1)] border-[var(--border)] space-y-4">
        <div className="flex items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-bold text-[var(--ink)]">Submit a Support Request</h2>
            <p className="text-xs text-[var(--muted)]">Ask about an export, plot setback, or billing question.</p>
          </div>
          <a href="mailto:support@archicraft.pk?subject=ArchiCraft%20Support" className="inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--accent)] hover:underline">
            <Mail className="h-3.5 w-3.5" />
            support@archicraft.pk
          </a>
        </div>

        {ticketRef && (
          <div role="status" className="p-3 rounded-[8px] bg-emerald-500/10 border border-emerald-500/30 text-xs text-success flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>Support request logged ({ticketRef}). For urgent project disputes, use Complaints.</span>
          </div>
        )}

        <form onSubmit={handleSubmitTicket} className="space-y-3">
          <Input
            label="Subject"
            placeholder="e.g. DXF export scale on 10 Marla plot"
            value={subject}
            onChange={(e) => setSubject(e.target.value)}
            required
          />
          <div className="space-y-1">
            <label htmlFor="support-message" className="block text-xs font-medium text-[var(--ink)]">
              Details
            </label>
            <textarea
              id="support-message"
              rows={3}
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              placeholder="Describe what happened and include your project ID if applicable..."
              required
              className="w-full rounded-[var(--radius-sm)] border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2 text-xs text-[var(--ink)] placeholder:text-[var(--muted-2)] focus:outline-none focus:ring-2 focus:ring-[var(--accent)]"
            />
          </div>
          <div className="flex justify-end">
            <Button type="submit" variant="secondary" size="sm" leftIcon={<Send className="h-3.5 w-3.5" />}>
              Send Support Request
            </Button>
          </div>
        </form>
      </Card>
    </div>
  );
};
