import { useCallback, useEffect, useState } from 'react';
import { BadgeCheck, Clock, AlertTriangle, Stamp } from 'lucide-react';
import { reviewApi, STATUS_TEXT, pkr, type ArchitectReview, type ReviewArchitect } from '../reviews/reviewApi';

/**
 * "Get it checked by an architect": the homeowner picks an architect who offers design reviews (their own price),
 * the architect checks the design against the society / authority rules and gives back drawings stamped with
 * their own registered stamp, made in their own software. ArchiCraft takes no fee and prints no stamp.
 */
export default function ArchitectReviewCard({ rootId, version, readOnly }: { rootId: string; version: number; readOnly?: boolean }) {
  const [reviews, setReviews] = useState<ArchitectReview[] | null>(null);
  const [architects, setArchitects] = useState<ReviewArchitect[]>([]);
  const [picked, setPicked] = useState<number | null>(null);
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!rootId) return;
    try { setReviews((await reviewApi.status(rootId)).reviews); } catch { setReviews([]); }
  }, [rootId]);
  useEffect(() => { void load(); }, [load]);
  useEffect(() => {
    if (readOnly) return;
    reviewApi.architects().then(setArchitects).catch(() => setArchitects([]));
  }, [readOnly]);

  if (reviews === null) return null;
  const current = reviews.find((r) => r.version === version && r.status !== 'cancelled' && r.status !== 'declined');

  const send = async () => {
    if (picked == null) return;
    setBusy(true); setError(null);
    try { await reviewApi.request(rootId, picked, message, version); setMessage(''); await load(); }
    catch (e: any) { setError(e?.message || 'Could not send the request.'); }
    finally { setBusy(false); }
  };
  const cancel = async (id: string) => {
    setBusy(true); setError(null);
    try { await reviewApi.cancel(id); await load(); }
    catch (e: any) { setError(e?.message || 'Could not cancel.'); }
    finally { setBusy(false); }
  };

  return (
    <section aria-labelledby="arch-review-h" className="rounded-xl border border-line bg-surface p-4 space-y-3 text-xs">
      <div>
        <h3 id="arch-review-h" className="text-sm font-bold text-ink-900 inline-flex items-center gap-1.5">
          <Stamp className="h-4 w-4" aria-hidden="true" /> Get it checked and stamped by an architect
        </h3>
        <p className="text-slate-500">Choose an architect. They check this design against your society's rules, finish the drawings
          in their own software and stamp them with their registered stamp. You pay the architect their own fee directly.</p>
      </div>

      {current && (
        <div className="rounded-lg border border-line bg-surface-2 p-3 space-y-1">
          <p className="font-semibold text-ink-900 inline-flex items-center gap-1.5">
            {current.status === 'approved' ? <BadgeCheck className="h-4 w-4 text-accent" aria-hidden="true" />
              : current.status === 'changes_requested' ? <AlertTriangle className="h-4 w-4 text-warning" aria-hidden="true" />
                : <Clock className="h-4 w-4" aria-hidden="true" />}
            {STATUS_TEXT[current.status]} - {current.architect_name} ({pkr(current.price_pkr)})
          </p>
          {current.notes && <p className="text-ink-700">Architect's note: {current.notes}</p>}
          {current.status === 'changes_requested' && <p className="text-slate-500">Make the changes (a new version), then send the new version.</p>}
          {current.status === 'requested' && !readOnly && (
            <button type="button" disabled={busy} onClick={() => void cancel(current.id)}
              className="min-h-9 px-3 rounded-full border border-line text-ink-900 disabled:opacity-60">Cancel request</button>
          )}
        </div>
      )}

      {!current && !readOnly && (
        architects.length === 0 ? (
          <p className="text-slate-500">No architect offers design reviews yet. Find architects in the marketplace.</p>
        ) : (
          <div className="space-y-2">
            <fieldset className="space-y-1.5">
              <legend className="text-slate-500 mb-1">Architects offering reviews</legend>
              {architects.slice(0, 6).map((a) => (
                <label key={a.architect_id} className={`flex items-start gap-2 rounded-lg border p-2.5 cursor-pointer ${picked === a.architect_id ? 'border-accent bg-accent-soft' : 'border-line'}`}>
                  <input type="radio" name="review-architect" className="mt-0.5 accent-[var(--accent)]"
                    checked={picked === a.architect_id} onChange={() => setPicked(a.architect_id)} />
                  <span className="flex-1">
                    <span className="font-semibold text-ink-900">{a.name}</span>{a.city && <span className="text-slate-500"> - {a.city}</span>}
                    <span className="block text-ink-700">{pkr(a.price_pkr)} - about {a.turnaround_days} days</span>
                    {a.description && <span className="block text-slate-500">{a.description}</span>}
                  </span>
                </label>
              ))}
            </fieldset>
            <label className="block text-slate-500" htmlFor="review-msg">Message to the architect (optional)</label>
            <textarea id="review-msg" rows={2} value={message} onChange={(e) => setMessage(e.target.value)} maxLength={1000}
              placeholder="e.g. DHA Phase 6, please check setbacks and the basement"
              className="w-full rounded-lg border border-line bg-surface-2 p-2 text-ink-900" />
            <button type="button" disabled={busy || picked == null} onClick={() => void send()}
              className="min-h-10 px-4 rounded-full bg-accent text-on-accent font-semibold disabled:opacity-50">
              {busy ? 'Sending...' : `Send version ${version} for review`}
            </button>
          </div>
        )
      )}
      {error && <p role="alert" className="text-danger">{error}</p>}
    </section>
  );
}
