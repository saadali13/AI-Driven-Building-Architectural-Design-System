// Copied from frontend/src/components/architectural/RagTracePanel.tsx (unchanged baseline)
/**
 * "How this design was made" - the RAG trace of one design (backend: generation/layout_intent.py).
 * Shows what was retrieved (rules, real Pakistani reference plans, norms), by which retriever (vector / BM25,
 * fused by RRF), and the layout plan (LLM or the reference layouts when no LLM is available) the solver followed.
 */
interface Trace {
  intent: any;
  context: any;
  llmRag?: any;
}

const via = (v: string[] = []) => v.map((x) => x.replace('#', ' #')).join(' + ');

export default function RagTracePanel({ intent, context, llmRag }: Trace) {
  if (!intent) return null;
  const rules: any[] = context?.rules || [];
  const plans: any[] = context?.reference_layouts || [];
  const norms: any[] = context?.norms || [];
  const per = intent.bedrooms_per_floor || {};
  const floorName = (k: string) => ['Ground floor', 'First floor', 'Second floor'][Number(k)] || `Floor ${k}`;
  return (
    <div className="p-4 rounded-xl border border-[#E2E7E1] bg-white space-y-3 text-xs" data-testid="rag-trace">
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="font-bold text-[#202923] text-sm">How this design was made</h3>
        <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-[#EEF4F0] text-[#23483D] border border-[#DCE7DE]">
          Layout plan: {intent.source || 'rules'}
        </span>
        <span className="px-2 py-0.5 rounded-full text-[10px] bg-[#F7F7F2] text-[#68736C] border border-[#E2E7E1]">
          Retrieval: {llmRag?.rag_mode || 'hybrid (vector + BM25)'} - embeddings {context?.embedding_backend || '-'}
        </span>
      </div>
      <ol className="list-decimal pl-5 space-y-1 text-[#4A5D50]">
        <li>Your brief was read into a structured programme (rooms, storeys, plot).</li>
        <li>Rules, design norms and real Pakistani plans were retrieved for this plot (vector search + keyword search, fused).</li>
        <li>The layout plan below was made from them; the solver then drew the plan and checked every rule.</li>
        <li>The front elevation, 3D model and cost were made from that checked plan.</li>
      </ol>
      <div className="grid sm:grid-cols-3 gap-2">
        <div className="p-2 rounded-lg bg-[#F7F7F2] border border-[#E2E7E1]">
          <span className="text-[10px] text-[#68736C] block">Storeys</span><b>{intent.storeys}</b>
        </div>
        <div className="p-2 rounded-lg bg-[#F7F7F2] border border-[#E2E7E1]">
          <span className="text-[10px] text-[#68736C] block">Bedrooms per floor</span>
          <b>{Object.keys(per).length ? Object.entries(per).map(([k, v]) => `${floorName(k)} ${v}`).join(', ') : 'solver decides'}</b>
        </div>
        <div className="p-2 rounded-lg bg-[#F7F7F2] border border-[#E2E7E1]">
          <span className="text-[10px] text-[#68736C] block">Porch / stair side</span>
          <b>{intent.porch_side || '-'} / {intent.stair_side || '-'}</b>
        </div>
      </div>
      {Array.isArray(intent.pakistani_practice) && intent.pakistani_practice.length > 0 && (
        <ul className="list-disc pl-5 text-[#4A5D50]">{intent.pakistani_practice.map((p: string) => <li key={p}>{p}</li>)}</ul>
      )}
      {intent.rationale && <p className="text-[#68736C]">{intent.rationale}</p>}
      {intent.fallback && <p className="text-[#B45309]">Note: {intent.fallback}.</p>}
      <div className="grid md:grid-cols-2 gap-3">
        <div>
          <p className="font-bold text-[#202923] mb-1">Rules retrieved</p>
          <table className="w-full text-[11px]">
            <tbody>
              {rules.map((r: any) => (
                <tr key={r.id} className="border-t border-[#EEF0EC]">
                  <td className="py-1 font-mono">{r.id}</td>
                  <td className="py-1">{r.citable ? `clause ${r.clause ?? '-'}, p.${r.page ?? '-'}` : 'context only (not a verified quote)'}</td>
                  <td className="py-1 text-[#8C9890]">{via(r.via)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div>
          <p className="font-bold text-[#202923] mb-1">Pakistani reference plans retrieved</p>
          <table className="w-full text-[11px]">
            <tbody>
              {plans.map((p: any) => (
                <tr key={p.card_id} className="border-t border-[#EEF0EC]">
                  <td className="py-1 font-mono">{p.card_id}</td>
                  <td className="py-1">{p.plot} ({p.floor})</td>
                  <td className="py-1 text-[#8C9890]">{via(p.via)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="font-bold text-[#202923] mt-2 mb-1">Design norms retrieved</p>
          <p className="text-[11px] text-[#68736C]">{norms.map((n: any) => n.id).join(', ') || '-'}</p>
        </div>
      </div>
      {intent.rules_used?.length > 0 && (
        <p className="text-[10px] text-[#68736C]">Rules the layout plan relied on: {intent.rules_used.join(', ')} (only retrieved, verified rules can be cited).</p>
      )}
    </div>
  );
}
