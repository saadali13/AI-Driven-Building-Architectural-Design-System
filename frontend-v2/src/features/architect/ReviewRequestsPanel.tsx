import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { reviewApi, STATUS_TEXT, pkr, type ArchitectReview, type ReviewOffer } from '../reviews/reviewApi';

/**
 * Architect side of design reviews: set your own review price, then accept requests, open the design, export the
 * PDF / AutoCAD (DXF) set, finish and stamp it in your own software, and tell the homeowner the result.
 */
export function ReviewRequestsPanel() {
  const [offer, setOffer] = useState<ReviewOffer>({ price_pkr: 0, turnaround_days: 7, description: '', active: true });
  const [hasOffer, setHasOffer] = useState(false);
  const [rows, setRows] = useState<ArchitectReview[]>([]);
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try { setRows(await reviewApi.inbox('open')); } catch { setRows([]); }
  }, []);
  useEffect(() => {
    void load();
    reviewApi.offer().then((o) => { if (o) { setOffer(o); setHasOffer(true); } }).catch(() => undefined);
  }, [load]);

  const save = async () => {
    setBusy(true); setMsg(null);
    try { setOffer(await reviewApi.saveOffer(offer)); setHasOffer(true); setMsg('Your review service is saved and listed in the marketplace.'); }
    catch (e: any) { setMsg(e?.message || 'Could not save.'); }
    finally { setBusy(false); }
  };
  const act = async (id: string, action: 'accept' | 'decline' | 'approve' | 'changes') => {
    setBusy(true); setMsg(null);
    try { const r = await reviewApi.respond(id, action, notes[id] || ''); setMsg(`${r.project_title || 'Design'}: ${STATUS_TEXT[r.status]}.`); await load(); }
    catch (e: any) { setMsg(e?.message || 'Could not update the request.'); }
    finally { setBusy(false); }
  };

  return (
    <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)] text-sm">
      <section aria-labelledby="offer-h" className="rounded-xl border border-line bg-surface p-4 space-y-3">
        <h2 id="offer-h" className="font-bold text-ink-900">My design review service</h2>
        <p className="text-xs text-slate-500">Your price, shown to homeowners in the marketplace and in their design workspace.
          They pay you directly; ArchiCraft takes no fee.</p>
        <div className="grid grid-cols-2 gap-2">
          <label className="text-xs text-slate-500">Price (PKR)
            <input type="number" min={1} value={offer.price_pkr || ''} onChange={(e) => setOffer({ ...offer, price_pkr: Number(e.target.value) })}
              className="mt-1 w-full min-h-10 rounded-lg border border-line bg-surface-2 px-2 text-ink-900" />
          </label>
          <label className="text-xs text-slate-500">Turnaround (days)
            <input type="number" min={1} max={90} value={offer.turnaround_days} onChange={(e) => setOffer({ ...offer, turnaround_days: Number(e.target.value) })}
              className="mt-1 w-full min-h-10 rounded-lg border border-line bg-surface-2 px-2 text-ink-900" />
          </label>
        </div>
        <label className="block text-xs text-slate-500">What is included
          <textarea rows={3} maxLength={1000} value={offer.description} onChange={(e) => setOffer({ ...offer, description: e.target.value })}
            placeholder="e.g. Check against DHA / LDA bylaws, corrections in AutoCAD, stamped and signed set (PCATP reg. no.)"
            className="mt-1 w-full rounded-lg border border-line bg-surface-2 p-2 text-ink-900" />
        </label>
        <label className="inline-flex items-center gap-2 text-xs text-ink-900">
          <input type="checkbox" checked={offer.active} onChange={(e) => setOffer({ ...offer, active: e.target.checked })} className="accent-[var(--accent)]" />
          Accepting new review requests
        </label>
        <button type="button" disabled={busy || !offer.price_pkr} onClick={() => void save()}
          className="min-h-10 px-4 rounded-full bg-accent text-on-accent font-semibold disabled:opacity-50">{hasOffer ? 'Update service' : 'Offer design reviews'}</button>
      </section>

      <section aria-labelledby="req-h" className="rounded-xl border border-line bg-surface p-4 space-y-3">
        <h2 id="req-h" className="font-bold text-ink-900">Review requests ({rows.length})</h2>
        {msg && <p role="status" className="text-xs text-ink-900">{msg}</p>}
        {rows.length === 0 && <p className="text-xs text-slate-500">No open requests.</p>}
        <ul className="space-y-3">
          {rows.map((r) => (
            <li key={r.id} className="rounded-lg border border-line bg-surface-2 p-3 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="font-semibold text-ink-900">{r.project_title} <span className="font-normal text-slate-500">v{r.version} - {r.owner_name}</span></p>
                <span className="text-xs text-slate-500">{STATUS_TEXT[r.status]} - {pkr(r.price_pkr)}</span>
              </div>
              {r.message && <p className="text-xs text-ink-700">"{r.message}"</p>}
              <Link to={`/app/workspace?project_id=${encodeURIComponent(r.root_id)}&version=${r.version}`}
                className="text-xs underline underline-offset-2 hover:text-accent">Open the design (export PDF / AutoCAD from its Export menu)</Link>
              {r.status === 'requested' && (
                <div className="flex gap-2">
                  <button type="button" disabled={busy} onClick={() => void act(r.id, 'accept')} className="min-h-9 px-3 rounded-full bg-accent text-on-accent text-xs font-semibold">Accept</button>
                  <button type="button" disabled={busy} onClick={() => void act(r.id, 'decline')} className="min-h-9 px-3 rounded-full border border-line text-xs text-ink-900">Decline</button>
                </div>
              )}
              {r.status === 'accepted' && (
                <div className="space-y-2">
                  <textarea aria-label="Note for the homeowner" rows={2} value={notes[r.id] || ''} onChange={(e) => setNotes({ ...notes, [r.id]: e.target.value })}
                    placeholder="e.g. Stamped set sent by email / changes needed in the kitchen"
                    className="w-full rounded-lg border border-line bg-surface p-2 text-xs text-ink-900" />
                  <div className="flex flex-wrap gap-2">
                    <button type="button" disabled={busy} onClick={() => void act(r.id, 'approve')} className="min-h-9 px-3 rounded-full bg-accent text-on-accent text-xs font-semibold">Approved (I stamped it)</button>
                    <button type="button" disabled={busy} onClick={() => void act(r.id, 'changes')} className="min-h-9 px-3 rounded-full border border-line text-xs text-ink-900">Ask for changes</button>
                  </div>
                </div>
              )}
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
