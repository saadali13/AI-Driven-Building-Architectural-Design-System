import React, { useState } from 'react';
import { Quote, Copy, Check, ChevronDown, Wand2 } from 'lucide-react';

interface BriefBannerProps {
  brief?: string | null;
  /** the request behind the version on screen (refine / variation), when it is not the first design */
  latestRequest?: string | null;
  version?: number;
  onEditBrief?: () => void;
}

/** The client's own brief, shown above the plans and 3D so every view is read against what was asked. */
export const BriefBanner: React.FC<BriefBannerProps> = ({ brief, latestRequest, version, onEditBrief }) => {
  const [expanded, setExpanded] = useState(false);
  const [copied, setCopied] = useState(false);
  const text = String(brief || '').trim();
  if (!text) return null;
  const long = text.length > 220;

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      // clipboard blocked: nothing to do
    }
  };

  return (
    <section
      aria-label="Your brief"
      className="rounded-xl border border-[rgba(255,255,255,0.08)] border-l-[3px] border-l-[#C6F35E] bg-[#14181C] p-4 sm:p-5 shadow-sm"
    >
      <div className="flex items-start gap-3">
        <span className="h-8 w-8 shrink-0 rounded-lg bg-[#C6F35E]/15 text-[#C6F35E] grid place-items-center" aria-hidden="true">
          <Quote className="h-4 w-4" />
        </span>
        <div className="min-w-0 flex-1 space-y-1.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-[11px] font-bold uppercase tracking-wider text-[#8A949C]">YOUR BRIEF</p>
            <div className="flex items-center gap-1">
              {onEditBrief && (
                <button type="button" onClick={onEditBrief}
                  className="px-2 py-1 rounded-md text-[11px] font-semibold text-[#8A949C] hover:bg-white/5 hover:text-[#E8ECEF] cursor-pointer">
                  Edit brief
                </button>
              )}
              <button type="button" onClick={copy} aria-label="Copy brief"
                className="inline-flex items-center gap-1 px-2 py-1 rounded-md text-[11px] font-semibold text-[#8A949C] hover:bg-white/5 hover:text-[#E8ECEF] cursor-pointer">
                {copied ? <Check className="h-3.5 w-3.5 text-[#C6F35E]" /> : <Copy className="h-3.5 w-3.5" />}
                {copied ? 'Copied' : 'Copy'}
              </button>
            </div>
          </div>
          <p className={`text-sm leading-relaxed text-[#E8ECEF] whitespace-pre-wrap break-words ${long && !expanded ? 'line-clamp-3' : ''}`}>
            {text}
          </p>
          {long && (
            <button type="button" onClick={() => setExpanded((e) => !e)} aria-expanded={expanded}
              className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#C6F35E] hover:underline cursor-pointer">
              <ChevronDown className={`h-3.5 w-3.5 transition-transform ${expanded ? 'rotate-180' : ''}`} />
              {expanded ? 'Show less' : 'Show full brief'}
            </button>
          )}
          {latestRequest && String(latestRequest).trim() && (
            <p className="flex items-start gap-1.5 pt-1 text-xs text-[#8A949C]">
              <Wand2 className="h-3.5 w-3.5 mt-0.5 shrink-0 text-[#C6F35E]" aria-hidden="true" />
              <span><span className="font-semibold text-[#E8ECEF]">Version {version || ''} change:</span> {String(latestRequest).trim()}</span>
            </p>
          )}
        </div>
      </div>
    </section>
  );
};

export default BriefBanner;
