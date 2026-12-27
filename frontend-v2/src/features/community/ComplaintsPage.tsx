import React, { useEffect, useState } from 'react';
import { LifeBuoy } from 'lucide-react';
import { Button, Card, EmptyState, PageHeader, Skeleton, Toast } from '../../design-system';
import { communityApi } from '../../services/communityApi';
import { DetailDrawer } from '../admin/components/DetailDrawer';
import { StatusBadge } from '../admin/components/StatusBadge';
import { Timeline } from '../admin/components/Timeline';
import { formatKarachiTime } from '../admin/components/formatters';

const CATEGORY_LABELS: Record<string, string> = {
  service_quality: 'Service Quality',
  payment: 'Payment',
  fraud: 'Fraud',
  abusive_behaviour: 'Abusive Behaviour',
  design_or_estimate: 'Design or Estimate',
  account: 'Account',
  other: 'Other',
};

function formatCategoryLabel(raw: string): string {
  if (CATEGORY_LABELS[raw]) return CATEGORY_LABELS[raw];
  return raw
    .replace(/_/g, ' ')
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

export const ComplaintsPage: React.FC = () => {
  const [items, setItems] = useState<any[]>([]);
  const [categories, setCategories] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);

  const [subject, setSubject] = useState('');
  const [category, setCategory] = useState('design_or_estimate');
  const [description, setDescription] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const [detail, setDetail] = useState<{ complaint: any; timeline: any[]; guidance?: string } | null>(null);
  const [replyText, setReplyText] = useState('');
  const [rating, setRating] = useState(5);
  const [toast, setToast] = useState<{ type: 'success' | 'error'; msg: string } | null>(null);

  const load = async () => {
    setLoading(true);
    try {
      const res = await communityApi.getMyComplaints();
      setItems(res.items || []);
      if (Array.isArray(res.categories) && res.categories.length > 0) {
        setCategories(res.categories);
      }
    } catch {
      setItems([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void Promise.resolve().then(load);
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!subject.trim() || !description.trim()) return;
    setSubmitting(true);
    try {
      await communityApi.createComplaint({
        subject: subject.trim(),
        category,
        description: description.trim(),
      });
      setSubject('');
      setDescription('');
      setToast({ type: 'success', msg: 'Complaint submitted.' });
      await load();
    } catch (err: any) {
      setToast({ type: 'error', msg: err?.message || 'Submission failed.' });
    } finally {
      setSubmitting(false);
    }
  };

  const openDetail = async (id: string | number) => {
    try {
      const res = await communityApi.getMyComplaint(id);
      setDetail(res);
    } catch (err: any) {
      setToast({ type: 'error', msg: err?.message || 'Could not open complaint.' });
    }
  };

  const handleReply = async () => {
    if (!detail?.complaint?.id || !replyText.trim()) return;
    try {
      await communityApi.replyMyComplaint(detail.complaint.id, replyText.trim());
      setReplyText('');
      setToast({ type: 'success', msg: 'Reply added.' });
      await openDetail(detail.complaint.id);
    } catch (err: any) {
      setToast({ type: 'error', msg: err?.message || 'Reply failed.' });
    }
  };

  const handleRate = async () => {
    if (!detail?.complaint?.id) return;
    try {
      await communityApi.rateMyComplaint(detail.complaint.id, rating);
      setToast({ type: 'success', msg: 'Thank you for rating support.' });
      await openDetail(detail.complaint.id);
    } catch (err: any) {
      setToast({ type: 'error', msg: err?.message || 'Rating failed.' });
    }
  };

  return (
    <div className="space-y-6 max-w-[1200px]">
      {toast && <Toast tone={toast.type === 'error' ? 'danger' : 'success'} title={toast.msg} onDismiss={() => setToast(null)} />}

      <PageHeader
        title="Report a Problem & My Complaints"
        description="Submit a support ticket or track resolution updates."
      />

      <Card padding="lg" className="rounded-[12px] bg-white">
        <form onSubmit={(e) => void handleCreate(e)} className="space-y-3 text-xs">
          <h2 className="text-sm font-bold text-ink-900">Report a Problem</h2>
          <div className="grid sm:grid-cols-2 gap-3">
            <div className="space-y-1">
              <label htmlFor="complaint-subject" className="block font-semibold text-ink-900">
                Subject
              </label>
              <input
                id="complaint-subject"
                type="text"
                required
                maxLength={160}
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                placeholder="Short summary of the issue"
                className="w-full h-9 px-3 rounded-[8px] border border-line"
              />
            </div>
            <div className="space-y-1">
              <label htmlFor="complaint-category" className="block font-semibold text-ink-900">
                Category
              </label>
              <select
                id="complaint-category"
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="w-full h-9 px-3 rounded-[8px] border border-line bg-white"
              >
                {(categories.length > 0
                  ? categories
                  : ['service_quality', 'payment', 'fraud', 'abusive_behaviour', 'design_or_estimate', 'account', 'other']
                ).map((c) => (
                  <option key={c} value={c}>{formatCategoryLabel(c)}</option>
                ))}
              </select>
            </div>
          </div>
          <div className="space-y-1">
            <div className="flex items-center justify-between">
              <label htmlFor="complaint-description" className="block font-semibold text-ink-900">
                Description
              </label>
              <span className="text-[11px] font-mono text-[var(--text-2)] tabular-nums">
                {description.length}/2000
              </span>
            </div>
            <textarea
              id="complaint-description"
              rows={4}
              required
              maxLength={2000}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Describe what happened, including any project ID or date..."
              className="w-full p-2.5 rounded-[8px] border border-line"
            />
          </div>
          <Button type="submit" variant="primary" size="sm" loading={submitting}>
            Submit Report
          </Button>
        </form>
      </Card>

      <Card padding="lg" className="rounded-[12px] space-y-3">
        <h2 className="text-sm font-bold text-ink-900">My Complaints</h2>
        {loading ? (
          <Skeleton className="h-24 w-full rounded-[8px]" />
        ) : items.length === 0 ? (
          <EmptyState
            icon={<LifeBuoy className="h-5 w-5" />}
            title="No complaints filed"
            description="Any problem reports you submit will appear here with status updates."
          />
        ) : (
          <div className="divide-y divide-line text-xs">
            {items.map((c) => (
              <button
                key={String(c.id)}
                type="button"
                onClick={() => void openDetail(c.id)}
                className="w-full text-left py-3 px-2 hover:bg-paper rounded flex items-center justify-between gap-3 cursor-pointer"
              >
                <div>
                  <p className="font-bold text-ink-900">#{c.id} · {c.subject}</p>
                  <p className="text-[11px] text-slate-500">{formatCategoryLabel(c.category)} · {formatKarachiTime(c.created_at)}</p>
                </div>
                <StatusBadge status={String(c.status || 'new')} />
              </button>
            ))}
          </div>
        )}
      </Card>

      <DetailDrawer
        open={!!detail}
        onClose={() => setDetail(null)}
        title={detail?.complaint ? `Ticket #${detail.complaint.id}: ${detail.complaint.subject}` : 'Ticket'}
        subtitle={detail?.complaint?.status}
      >
        {detail && (
          <div className="space-y-4 text-xs">
            {detail.guidance && (
              <Card padding="sm" className="rounded-[8px] bg-amber-50 border-amber-200 text-amber-900">
                {detail.guidance}
              </Card>
            )}
            <Timeline items={detail.timeline || []} emptyText="No updates yet." />
            <div className="space-y-2 pt-2 border-t border-line">
              <textarea
                rows={2}
                value={replyText}
                onChange={(e) => setReplyText(e.target.value)}
                placeholder="Add a reply..."
                className="w-full p-2 rounded-[8px] border border-line"
              />
              <Button variant="secondary" size="sm" onClick={() => void handleReply()}>
                Send Reply
              </Button>
            </div>
            {detail.complaint?.status === 'resolved' && (
              <div className="flex items-center gap-2 pt-2 border-t border-line">
                <span>Rate resolution:</span>
                <select
                  value={rating}
                  onChange={(e) => setRating(Number(e.target.value))}
                  className="h-8 px-2 rounded border border-line bg-white"
                >
                  {[5, 4, 3, 2, 1].map((n) => <option key={n} value={n}>{n}/5</option>)}
                </select>
                <Button variant="primary" size="sm" onClick={() => void handleRate()}>Submit Rating</Button>
              </div>
            )}
          </div>
        )}
      </DetailDrawer>
    </div>
  );
};
