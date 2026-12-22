// Copied from frontend/src/components/architectural/DesignAssistantPanel.tsx (unchanged baseline)
import { useState } from 'react';
import PromptBar, { type PromptBarCommand } from '../reactbits/PromptBar/PromptBar';

const ASSISTANT_COMMANDS: PromptBarCommand[] = [
  { name: '/refine', description: 'Refine room size or layout', insert: 'Make the drawing room bigger ' },
  { name: '/style', description: 'Change architectural style', insert: 'Change the architectural style to ' },
  { name: '/society', description: 'Apply society bylaws', insert: 'Apply bylaws for ' },
  { name: '/setbacks', description: 'Adjust plot setbacks', insert: 'Adjust the setbacks to ' },
  { name: '/rooms', description: 'Add, remove, or swap rooms', insert: 'Swap bedroom 1 with ' },
];

/**
 * "Change this design" panel on the result page.
 * - The server's questions (conflicts, edits that need a decision, error fixes with a trade-off) are shown as
 *   option buttons; a click sends { question_id, option_id } and the chosen, already-checked option is applied.
 * - A change or an error report is typed (or picked from the quick edits) and sent to /api/regenerate:
 *   the server checks the claim, edits the plan in place, asks, or refines the brief.
 * - "New layout" asks for the next valid design of the same brief (regenerate).
 * Every applied change is a new version (the plan, front elevation, 3D model and cost all follow it).
 */
export interface DesignQuestion {
  id: string;
  question: string;
  options: { id: string; label: string; result?: string; verified?: boolean }[];
}
export interface AssistantReply { kind: 'applied' | 'info' | 'not_applied'; text: string }

const QUICK_EDITS = [
  'Remove the dirty kitchen',
  'Make the kitchen open to the lounge',
  'Make bedroom 1 bigger',
  'Swap bedroom 1 with the drawing room',
];
const ERROR_HINTS = [
  'Bedroom 2 has no window',
  'The door hits the wardrobe in bedroom 1',
  'The bath opens into the kitchen',
];

export default function DesignAssistantPanel(props: {
  busy: boolean;
  version: number;
  questions: DesignQuestion[] | null;
  reply: AssistantReply | null;
  onSend: (text: string) => void;
  onChoose: (questionId: string, optionId: string, label: string) => void;
  onRegenerate: () => void;
  onDismissQuestions: () => void;
}) {
  const { busy, version, questions, reply } = props;
  const [text, setText] = useState('');
  const [errorMode, setErrorMode] = useState(false);
  const send = (t: string) => {
    const v = t.trim();
    if (!v || busy) return;
    props.onSend(v);
    setText('');
    setErrorMode(false);
  };
  const tone = reply?.kind === 'applied' ? 'bg-emerald-50 border-emerald-300 text-emerald-900'
    : reply?.kind === 'info' ? 'bg-sky-50 border-sky-300 text-sky-900' : 'bg-amber-50 border-amber-300 text-amber-900';
  const hasOptions = !!questions && questions.some((q) => q.options.length > 0);
  return (
    <div className="bg-white border border-[#E2E7E1] rounded-2xl p-4 space-y-3 shadow-sm" data-testid="design-assistant">
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="text-sm font-bold text-[#202923]">Change this design</h3>
        <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-[#23483D] text-white">Version {version}</span>
        <span className="text-[10px] text-[#8C9890]">Plan, front elevation, 3D model and cost all follow each change.</span>
        <button type="button" disabled={busy} onClick={props.onRegenerate}
          className="ml-auto px-3 py-1.5 rounded-lg bg-[#23483D] text-white text-[11px] font-bold hover:bg-[#1A372E] disabled:opacity-50">
          New layout (regenerate)
        </button>
      </div>

      {questions && questions.length > 0 && (
        <div className="p-3 rounded-xl border-2 border-[#C9A227] bg-[#FFFBEB] space-y-2" data-testid="design-questions">
          {questions.map((q) => (
            <div key={q.id} className="space-y-1.5">
              <p className="text-xs font-bold text-[#3F3A1E] whitespace-pre-line">{q.question}</p>
              <div className="flex flex-col gap-1.5">
                {q.options.map((o, i) => (
                  <button key={`${q.id}-${o.id}`} type="button" disabled={busy}
                    onClick={() => props.onChoose(q.id, o.id, o.label)}
                    className="text-left px-3 py-2 rounded-lg border border-[#E6D9A8] bg-white hover:border-[#23483D] hover:bg-[#EEF4F0] disabled:opacity-50">
                    <span className="text-[11px] font-bold text-[#23483D]">{i + 1}. {o.label}</span>
                    {o.result && <span className="block text-[10px] text-[#68736C]">{o.result}</span>}
                  </button>
                ))}
              </div>
            </div>
          ))}
          <div className="flex items-center gap-2 pt-1">
            {!hasOptions && <span className="text-[11px] text-[#6B6338]">There is no valid way to do this here. You can ask for something else.</span>}
            <button type="button" onClick={props.onDismissQuestions}
              className="ml-auto px-2.5 py-1 rounded-lg border border-[#E6D9A8] text-[11px] text-[#6B6338] hover:bg-white">
              {hasOptions ? 'None of these - keep the design' : 'OK'}
            </button>
          </div>
        </div>
      )}

      {reply && !questions && (
        <div className={`p-3 rounded-xl border text-xs whitespace-pre-line ${tone}`} data-testid="design-reply">
          <span className="font-bold block text-[10px] uppercase tracking-wider mb-0.5">
            {reply.kind === 'applied' ? `Done - version ${version}` : reply.kind === 'info' ? 'Checked - nothing to change' : 'Not changed - the design is kept'}
          </span>
          {reply.text}
        </div>
      )}

      <PromptBar
        value={text}
        onChange={setText}
        busy={busy}
        width="100%"
        models={[]}
        efforts={[]}
        sources={[]}
        commands={ASSISTANT_COMMANDS}
        placeholder={
          errorMode
            ? 'Describe the error, e.g. "bedroom 2 has no window"'
            : 'Ask for a change, e.g. "make the drawing room bigger" (or type /)'
        }
        onSend={({ text: msg }) => send(msg)}
      />
      <div className="flex flex-wrap items-center gap-1.5">
        <span className="text-[10px] font-semibold text-[var(--muted)]">Quick changes:</span>
        {QUICK_EDITS.map((c) => (
          <button key={c} type="button" disabled={busy} onClick={() => send(c)}
            className="px-2.5 py-1 rounded-lg border border-[var(--border)] bg-[var(--surface-2)] text-[var(--ink)] text-[11px] hover:border-[var(--accent)] disabled:opacity-50">
            {c}
          </button>
        ))}
        <button type="button" disabled={busy} onClick={() => setErrorMode((v) => !v)}
          className={`px-2.5 py-1 rounded-lg border text-[11px] font-semibold ${errorMode ? 'bg-rose-600 text-white border-rose-600' : 'border-rose-300 text-rose-700 hover:bg-rose-50'}`}>
          Report a design error
        </button>
      </div>
      {errorMode && (
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-[10px] text-[#68736C]">For example:</span>
          {ERROR_HINTS.map((h) => (
            <button key={h} type="button" onClick={() => setText(h)}
              className="px-2 py-0.5 rounded border border-rose-200 text-[10px] text-rose-800 hover:bg-rose-50">{h}</button>
          ))}
          <span className="text-[10px] text-[#8C9890]">The claim is checked against the plan first; only a real error is changed.</span>
        </div>
      )}
    </div>
  );
}
