import React, { useState, useEffect, useRef, useCallback } from 'react';
import { useSearchParams, Link } from 'react-router-dom';
import {
  Sparkles,
  AlertTriangle,
  XCircle,
  CheckCircle2,
  ArrowRight,
  Trash2,
  Loader2,
  ExternalLink,
  RotateCcw,
  Wand2,
  Share2,
  ChevronDown,
} from 'lucide-react';
import { Button, Card, Badge, PageHeader, Tooltip } from '../../design-system';
import { apiService } from '../../services/apiService';
import { formatDimensionsFtIn, REFERENCE_PLOT_PRESETS } from '../../domain/units';
import { formatPKRWithUnit } from '../../domain/currency';
import { GuidedFormMethod } from './GuidedFormMethod';
import { InterviewMethod } from './InterviewMethod';
import { BriefReviewGate, BriefReading } from './BriefReviewGate';
import { PlotImageCard, PlotImageDetails } from './PlotImageCard';
import { PromptImprovePanel, ImprovePromptResult } from './PromptImprovePanel';
import { PromptImproveBox } from '../../components/ui/PromptImproveBox';
import { PlanViewer } from '../workspace/PlanViewer';
import { RefineDesignDrawer, NewVariationModal } from '../workspace/RefineDesignDrawer';
import { BriefBanner } from '../workspace/BriefBanner';
import { ShareProjectModal } from '../shared/ShareProjectModal';
import type { DesignQuestion } from '../../components/architectural/DesignAssistantPanel';

type InputMethod = 'prompt' | 'form' | 'interview';
type WorkflowStage = 'input' | 'brief_review' | 'generating' | 'result';

const ACTIVE_JOB_KEY = 'archicraft_v2_active_job';
const DRAFT_BRIEF_KEY = 'archicraft_v2_draft_brief';

const EXAMPLE_CHIPS = [
  {
    label: '5 Marla',
    text: '5 marla house 25x45, 2 storey, 3 bedrooms, kitchen, lounge, car porch',
  },
  {
    label: '10 Marla',
    text: '10 marla house 35x65, 2 storey, 4 bedrooms with attached baths, drawing room, dining, TV lounge, kitchen, dirty kitchen, 2-car porch, rooftop mumty',
  },
  {
    label: '1 Kanal',
    text: '1 kanal house 50x90, 2 storey, 5 bedrooms with attached baths, drawing room, dining, TV lounge, double kitchen, servant quarter, 3-car porch',
  },
  {
    label: 'Corner plot',
    text: '10 marla corner plot 35x65, 2 storey, dual road access, 4 bedrooms, separate guest drawing room, car porch',
  },
  {
    label: 'Joint family',
    text: '10 marla house 35x65, 2 storey for joint family, 2 ground floor bedrooms for parents, 3 first floor bedrooms, 2 kitchens, separate lounge per floor, 2-car porch',
  },
  {
    label: 'Roman Urdu',
    text: '5 marla ghar 25x45, 2 manzil, 3 kamray, kitchen, TV lounge, car porch, Lahore',
  },
];

export const NewDesignPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const presetParam = searchParams.get('preset');
  const projectIdParam = searchParams.get('projectId');
  const templatePromptParam = searchParams.get('templatePrompt') || searchParams.get('prompt');

  const [method, setMethod] = useState<InputMethod>('prompt');
  const [stage, setStage] = useState<WorkflowStage>('input');

  const [promptText, setPromptText] = useState<string>(() => {
    if (templatePromptParam) return templatePromptParam;
    const p = REFERENCE_PLOT_PRESETS.find((item) => item.id === presetParam);
    if (p) {
      return `${p.label} house ${p.widthFt}x${p.lengthFt}, 2 storey, 3 bedrooms, kitchen, lounge, car porch`;
    }
    try {
      const savedDraft = localStorage.getItem(DRAFT_BRIEF_KEY);
      if (savedDraft) return savedDraft;
    } catch {
      // ignore
    }
    return '';
  });
  const [budgetTier, setBudgetTier] = useState<'economy' | 'standard' | 'luxury'>('standard');

  // Extraction / Brief reading & Improve prompt
  const [analyzing, setAnalyzing] = useState(false);
  const [analyzeError, setAnalyzeError] = useState<string | null>(null);
  const [briefReading, setBriefReading] = useState<BriefReading | null>(null);
  const [improving, setImproving] = useState(false);
  const [improveResult, setImproveResult] = useState<ImprovePromptResult | null>(null);
  const [rightPanelMode, setRightPanelMode] = useState<'analyse' | 'improve'>('analyse');
  const [appliedPlotForForm, setAppliedPlotForForm] = useState<{
    details: PlotImageDetails;
    seq: number;
  } | null>(null);
  const [interviewSeedMsg, setInterviewSeedMsg] = useState<{
    text: string;
    seq: number;
  } | null>(null);

  // Generation progress
  const [jobStage, setJobStage] = useState('Submitting your approved brief...');
  const [jobProgress, setJobProgress] = useState(5);
  const [queuePosition, setQueuePosition] = useState<number>(0);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [genError, setGenError] = useState<{
    kind: 'offline' | 'bad_request' | 'failed';
    title: string;
    detail: string;
  } | null>(null);
  const timerRef = useRef<number | null>(null);
  const pollingRef = useRef<boolean>(false);

  // Result state
  const [designResult, setDesignResult] = useState<any>(null);
  const [choosingOption, setChoosingOption] = useState(false);
  const [shareOpen, setShareOpen] = useState(false);
  const [notesOpen, setNotesOpen] = useState(false);
  const [refineOpen, setRefineOpen] = useState(false);
  const [newVarOpen, setNewVarOpen] = useState(false);
  const [refineBusy, setRefineBusy] = useState(false);
  const [refineError, setRefineError] = useState<string | null>(null);
  const [refineQuestions, setRefineQuestions] = useState<DesignQuestion[] | null>(null);
  const [refineToast, setRefineToast] = useState<{
    kind: 'success' | 'error';
    message: string;
    undoVersion?: number;
  } | null>(null);

  // Keep brief text preserved across offline errors or refreshes
  useEffect(() => {
    if (promptText.trim()) {
      try {
        localStorage.setItem(DRAFT_BRIEF_KEY, promptText);
      } catch {
        // ignore
      }
    }
  }, [promptText]);

  const stopTimer = useCallback(() => {
    if (timerRef.current) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
  }, []);

  const startTimerFrom = useCallback(
    (startedAtMs: number) => {
      stopTimer();
      setElapsedSeconds(Math.max(0, Math.floor((Date.now() - startedAtMs) / 1000)));
      timerRef.current = window.setInterval(() => {
        setElapsedSeconds(Math.max(0, Math.floor((Date.now() - startedAtMs) / 1000)));
      }, 1000);
    },
    [stopTimer]
  );

  const pollJobUntilDone = useCallback(
    async (jobId: string, startedAtMs: number) => {
      if (pollingRef.current) return;
      pollingRef.current = true;
      setStage('generating');
      setGenError(null);
      startTimerFrom(startedAtMs);

      try {
        let res: any = null;
        while (true) {
          const st = await apiService.getGenerateStatus(jobId);
          if (st.status === 'completed') {
            setJobProgress(100);
            setQueuePosition(0);
            setJobStage('Design ready.');
            res = st.result;
            break;
          } else if (st.status === 'failed') {
            throw new Error(st.error || 'Design generation failed.');
          } else {
            if (typeof st.progress === 'number') setJobProgress(st.progress);
            setQueuePosition(typeof st.queue_position === 'number' ? st.queue_position : 0);
            if (st.stage) setJobStage(st.stage);
          }
          await new Promise((r) => setTimeout(r, 1500));
        }

        try {
          localStorage.removeItem(ACTIVE_JOB_KEY);
        } catch {
          // ignore
        }
        stopTimer();
        setDesignResult(res);
        setStage('result');
      } catch (err: any) {
        stopTimer();
        try {
          localStorage.removeItem(ACTIVE_JOB_KEY);
        } catch {
          // ignore
        }
        const msg = String(err?.message || 'Generation failed.');
        const isLost404 = msg.includes('JOB_NOT_FOUND_404');
        const isOffline =
          msg.includes('Failed to fetch') ||
          msg.includes('NetworkError') ||
          msg.includes('HTTP 502') ||
          msg.includes('HTTP 503') ||
          msg.includes('HTTP 504');
        if (isLost404) {
          setGenError({
            kind: 'offline',
            title: 'The design server restarted and this design was interrupted',
            detail: 'Your brief text has been kept safe. Click Retry Generation to start again.',
          });
        } else if (isOffline) {
          setGenError({
            kind: 'offline',
            title: 'Design server is temporarily unreachable',
            detail: 'Your brief text has been kept safe. Check that the server is running and retry.',
          });
        } else if (msg.includes('HTTP 400')) {
          setGenError({
            kind: 'bad_request',
            title: 'Your brief needs one more detail',
            detail: msg.replace(/^.*HTTP 400\):\s*/i, ''),
          });
        } else {
          setGenError({
            kind: 'failed',
            title: 'Could not complete this design',
            detail: msg,
          });
        }
        setStage('result');
      } finally {
        pollingRef.current = false;
      }
    },
    [startTimerFrom, stopTimer]
  );

  // Resume active job on page refresh OR load templatePrompt / projectId
  useEffect(() => {
    let savedJob: any = null;
    try {
      const savedJobRaw = localStorage.getItem(ACTIVE_JOB_KEY);
      if (savedJobRaw) savedJob = JSON.parse(savedJobRaw);
    } catch {
      // ignore
    }

    if (savedJob?.jobId) {
      Promise.resolve().then(() => {
        if (savedJob.prompt) setPromptText(savedJob.prompt);
        if (savedJob.budgetTier) setBudgetTier(savedJob.budgetTier);
        setJobStage('Resuming design generation...');
        pollJobUntilDone(
          savedJob.jobId,
          savedJob.startedAt || Date.now()
        );
      });
      return;
    }

    if (templatePromptParam) {
      apiService
        .readBrief(templatePromptParam)
        .then((reading) => {
          setBriefReading(reading);
          setStage('brief_review');
        })
        .catch(() => {
          setStage('brief_review');
        });
      return;
    }

    if (!projectIdParam) return;
    apiService
      .getProjects()
      .then((list) => {
        const match = (list || []).find(
          (p: any) => (p.project_id || p.id) === projectIdParam
        );
        if (match) {
          setDesignResult(match);
          if (match.prompt) setPromptText(match.prompt);
          setStage('result');
        }
      })
      .catch(() => {});
  }, [projectIdParam, templatePromptParam, pollJobUntilDone]);

  useEffect(() => {
    return () => stopTimer();
  }, [stopTimer]);

  const runBriefRead = async (textToRead: string): Promise<BriefReading | null> => {
    const trimmed = textToRead.trim();
    if (!trimmed) return null;
    setAnalyzing(true);
    setAnalyzeError(null);
    try {
      const reading = await apiService.readBrief(trimmed);
      setBriefReading(reading);
      setRightPanelMode('analyse');
      return reading;
    } catch (e: any) {
      const msg = String(e?.message || '');
      if (msg.includes('Failed to fetch') || msg.includes('NetworkError')) {
        setAnalyzeError('The design server is currently offline. Your brief text is kept safe — please retry once the server is running.');
      } else {
        setAnalyzeError(msg || 'Could not analyse your brief. Please check your text and try again.');
      }
      return null;
    } finally {
      setAnalyzing(false);
    }
  };

  const runImprovePrompt = async (textToImprove: string) => {
    const trimmed = textToImprove.trim();
    if (!trimmed) return;
    setImproving(true);
    setAnalyzeError(null);
    try {
      const res = await apiService.improvePrompt(trimmed, { mode: 'new' });
      setImproveResult(res);
      setRightPanelMode('improve');
    } catch (e: any) {
      const msg = String(e?.message || '');
      if (msg.includes('Failed to fetch') || msg.includes('NetworkError')) {
        setAnalyzeError('The design server is currently offline. Your brief text is kept safe — please retry once the server is running.');
      } else {
        setAnalyzeError(msg || 'Could not improve your prompt. Please check your text and try again.');
      }
    } finally {
      setImproving(false);
    }
  };

  const handleCompileAndOpenReview = async (
    compiledPrompt: string,
    tier?: 'economy' | 'standard' | 'luxury'
  ) => {
    if (tier) setBudgetTier(tier);
    setPromptText(compiledPrompt);
    const reading = await runBriefRead(compiledPrompt);
    if (reading) {
      setStage('brief_review');
    }
  };

  const handleApproveAndGenerate = async () => {
    const activePrompt = promptText.trim();
    if (!activePrompt) return;

    setStage('generating');
    setGenError(null);
    setJobProgress(8);
    setJobStage('Submitting your approved brief...');
    const startedAt = Date.now();
    startTimerFrom(startedAt);

    const payload = {
      prompt: activePrompt,
      prompt_only: true,
      reading: briefReading && (briefReading.prompt || '').trim() === activePrompt ? briefReading : undefined,
      budget_tier: budgetTier,
      currency: 'PKR',
    };

    try {
      const jobRes = await apiService.startGenerateJob(payload);
      if (!jobRes?.job_id) {
        throw new Error('Could not start design generation.');
      }
      try {
        localStorage.setItem(
          ACTIVE_JOB_KEY,
          JSON.stringify({ jobId: jobRes.job_id, prompt: activePrompt, budgetTier, startedAt })
        );
      } catch {
        // ignore
      }
      await pollJobUntilDone(jobRes.job_id, startedAt);
    } catch (err: any) {
      stopTimer();
      const msg = String(err?.message || 'Could not start generation.');
      const isOffline = msg.includes('Failed to fetch') || msg.includes('NetworkError');
      if (msg.startsWith('QUOTA_429:')) {
        setGenError({
          kind: 'bad_request',
          title: 'Daily design limit reached',
          detail: msg.slice('QUOTA_429:'.length),
        });
      } else if (isOffline) {
        setGenError({
          kind: 'offline',
          title: 'Design server is offline',
          detail: 'Your brief text has been kept safe. Start the server and click Retry.',
        });
      } else if (msg.includes('HTTP 400')) {
        setGenError({
          kind: 'bad_request',
          title: 'Your brief needs one more detail',
          detail: msg.replace(/^.*HTTP 400\):\s*/i, ''),
        });
      } else {
        setGenError({
          kind: 'failed',
          title: 'Could not start design generation',
          detail: msg,
        });
      }
      setStage('result');
    }
  };

  const handleAnswerChoice = async (questionId: string, optionId: string) => {
    if (!designResult) return;
    setChoosingOption(true);
    setGenError(null);
    try {
      const res = await apiService.regenerateWithImprovement({
        plan_id: designResult.project_id,
        improvement_text: '',
        choice: { question_id: questionId, option_id: optionId },
        base_version: designResult.version || 1,
        mode: 'EDIT_CURRENT',
        prompt: promptText,
      });
      setDesignResult(res);
    } catch (err: any) {
      setGenError({
        kind: 'failed',
        title: 'Could not apply your choice',
        detail: err?.message || 'Please try again or edit your brief.',
      });
    } finally {
      setChoosingOption(false);
    }
  };

  const formatElapsed = (sec: number) => {
    const m = String(Math.floor(sec / 60)).padStart(2, '0');
    const s = String(sec % 60).padStart(2, '0');
    return `${m}:${s}`;
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="New Design"
        description="Describe your Pakistani home via Prompt, Guided Form, or AI Interview → Review & Approve Brief → Generate."
        badge={
          <Badge tone="accent">
            {stage === 'input'
              ? '1. Requirements'
              : stage === 'brief_review'
              ? '2. Brief Approval'
              : stage === 'generating'
              ? '3. Generating'
              : '4. Result'}
          </Badge>
        }
      />

      {/* STAGE 1: 3 INPUT METHODS */}
      {stage === 'input' && (
        <div className="space-y-5">
          <div
            role="tablist"
            aria-label="Design input method"
            className="grid grid-cols-1 sm:grid-cols-3 p-1 rounded-[10px] bg-surface border border-line gap-1 max-w-2xl mx-auto w-full"
          >
            {[
              { id: 'prompt', label: 'Method 1: Prompt' },
              { id: 'form', label: 'Method 2: Guided Form' },
              { id: 'interview', label: 'Method 3: AI Interview' },
            ].map((tab) => (
              <button
                key={tab.id}
                role="tab"
                type="button"
                aria-selected={method === tab.id}
                onClick={() => setMethod(tab.id as InputMethod)}
                className={`w-full px-3.5 py-2 rounded-[6px] text-xs font-semibold text-center transition-colors cursor-pointer ${
                  method === tab.id ? 'bg-ink-900 text-white' : 'text-ink-700 hover:bg-paper'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          <PlotImageCard
            methodLabel={
              method === 'prompt'
                ? 'Prompt'
                : method === 'form'
                ? 'Guided Form (Step 1)'
                : 'AI Interview'
            }
            onAddToBrief={(details, briefSentence) => {
              if (method === 'prompt') {
                if (briefSentence) {
                  setPromptText((prev) =>
                    prev.trim() ? `${briefSentence}\n${prev.trim()}` : briefSentence
                  );
                }
              } else if (method === 'form') {
                setAppliedPlotForForm({ details, seq: Date.now() });
              } else {
                if (briefSentence) {
                  setInterviewSeedMsg({ text: briefSentence, seq: Date.now() });
                }
              }
            }}
          />

          {method === 'prompt' && (
            <div className="grid lg:grid-cols-12 gap-5 items-start">
              <Card padding="lg" className="lg:col-span-7 space-y-4">
                <div className="flex items-center justify-between">
                  <label htmlFor="design-prompt-input" className="text-xs font-bold text-ink-900">
                    Natural-Language Architectural Prompt
                  </label>
                  <div className="flex items-center gap-3 text-[11px] text-slate-500">
                    <span className="tabular-nums">{promptText.length} chars</span>
                    {promptText && (
                      <button
                        type="button"
                        onClick={() => {
                          setPromptText('');
                          setBriefReading(null);
                          setAnalyzeError(null);
                          localStorage.removeItem(DRAFT_BRIEF_KEY);
                        }}
                        className="text-danger hover:underline inline-flex items-center gap-1 cursor-pointer"
                      >
                        <Trash2 className="h-3 w-3" /> Clear
                      </button>
                    )}
                  </div>
                </div>

                <div className="relative rounded-[6px] border border-line bg-surface focus-within:ring-2 focus-within:ring-accent">
                  <textarea
                    id="design-prompt-input"
                    rows={8}
                    value={promptText}
                    onChange={(e) => setPromptText(e.target.value)}
                    placeholder="Describe your dream Pakistani house. For example: 5 marla house 25x45, 2 storey, 3 bedrooms, kitchen, lounge, car porch"
                    className="w-full bg-transparent p-3.5 pb-12 text-sm text-ink-900 leading-relaxed focus:outline-none resize-y"
                  />
                  <div className="absolute right-2.5 bottom-2.5 flex items-center gap-2">
                    <Button
                      type="button"
                      variant="secondary"
                      size="sm"
                      loading={improving}
                      disabled={!promptText.trim() || analyzing}
                      onClick={() => runImprovePrompt(promptText)}
                      leftIcon={<Sparkles className="h-3.5 w-3.5 text-accent" />}
                    >
                      Improve with AI
                    </Button>
                  </div>
                </div>

                {improveResult && (
                  <PromptImproveBox
                    data={improveResult as any}
                    onSelect={(txt) => {
                      setPromptText(txt);
                      setImproveResult(null);
                    }}
                    onDismiss={() => setImproveResult(null)}
                  />
                )}

                <div className="space-y-2">
                  <p className="text-[11px] font-semibold text-slate-500">Example prompts:</p>
                  <div className="flex flex-wrap gap-1.5">
                    {EXAMPLE_CHIPS.map((chip) => (
                      <button
                        key={chip.label}
                        type="button"
                        onClick={() => setPromptText(chip.text)}
                        className="px-2.5 py-1 rounded-[6px] border border-line bg-paper hover:border-accent hover:bg-accent-soft/50 text-xs font-medium text-ink-900 cursor-pointer"
                      >
                        {chip.label}
                      </button>
                    ))}
                  </div>
                </div>

                {analyzeError && (
                  <div role="alert" className="p-3 rounded-[6px] bg-red-50 border border-red-200 text-xs text-danger space-y-2">
                    <p>{analyzeError}</p>
                    <Button variant="secondary" size="sm" onClick={() => runBriefRead(promptText)}>
                      Retry Analysis
                    </Button>
                  </div>
                )}

                <div className="pt-3 border-t border-line flex flex-wrap items-center justify-between gap-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <Button
                      variant="secondary"
                      loading={analyzing}
                      disabled={!promptText.trim() || improving}
                      onClick={() => runBriefRead(promptText)}
                      leftIcon={<Sparkles className="h-4 w-4" />}
                    >
                      Analyse
                    </Button>
                  </div>
                  <Button
                    variant="primary"
                    loading={analyzing}
                    disabled={!promptText.trim()}
                    onClick={() => handleCompileAndOpenReview(promptText)}
                    rightIcon={<ArrowRight className="h-4 w-4" />}
                  >
                    Prepare Design Brief
                  </Button>
                </div>
              </Card>

              <Card padding="lg" className="lg:col-span-5 space-y-4">
                <div className="flex items-center justify-between border-b border-line pb-3 gap-2 flex-wrap">
                  <h2 className="text-sm font-bold text-ink-900">
                    {rightPanelMode === 'improve' && improveResult
                      ? 'Prompt Improvement'
                      : 'Requirement Extraction'}
                  </h2>
                  <div className="flex items-center gap-1.5">
                    {briefReading && improveResult && (
                      <div className="inline-flex rounded-[6px] border border-line bg-paper p-0.5 text-[11px]">
                        <button
                          type="button"
                          onClick={() => setRightPanelMode('improve')}
                          className={`px-2 py-0.5 rounded-[4px] cursor-pointer ${
                            rightPanelMode === 'improve'
                              ? 'bg-ink-900 text-white font-semibold'
                              : 'text-ink-700'
                          }`}
                        >
                          Improve
                        </button>
                        <button
                          type="button"
                          onClick={() => setRightPanelMode('analyse')}
                          className={`px-2 py-0.5 rounded-[4px] cursor-pointer ${
                            rightPanelMode === 'analyse'
                              ? 'bg-ink-900 text-white font-semibold'
                              : 'text-ink-700'
                          }`}
                        >
                          Analyse
                        </button>
                      </div>
                    )}
                    <Badge tone={briefReading || improveResult ? 'accent' : 'neutral'}>
                      {rightPanelMode === 'improve' && improveResult
                        ? 'Reviewed'
                        : briefReading
                        ? 'Extracted'
                        : 'Click Analyse or Improve'}
                    </Badge>
                  </div>
                </div>

                {rightPanelMode === 'improve' && improveResult ? (
                  <PromptImprovePanel
                    data={improveResult}
                    onAddPhrase={(phrase) =>
                      setPromptText((prev) =>
                        prev.trim()
                          ? `${prev.trim().replace(/[,\s]+$/, '')}, ${phrase}`
                          : phrase
                      )
                    }
                    onUseSuggested={(suggested) => {
                      setPromptText(suggested);
                    }}
                    onKeepMine={() => {
                      setImproveResult((prev) =>
                        prev ? { ...prev, suggested_prompt: null } : null
                      );
                    }}
                  />
                ) : !briefReading ? (
                  <p className="text-xs text-slate-500 leading-relaxed">
                    Click <strong>Analyse</strong> to inspect extracted plot size, storeys, rooms, missing fields (amber) and conflicts (red), or click <strong>Improve prompt</strong> for clause-by-clause feedback and a clearer rewrite.
                  </p>
                ) : (
                  <div className="space-y-3 text-xs animate-fade-rise">
                    <div className="grid grid-cols-2 gap-2">
                      <div className="p-2.5 rounded-[6px] bg-paper border border-line">
                        <span className="text-[11px] text-slate-500 block">Plot</span>
                        <strong className="font-mono text-ink-900">
                          {briefReading.plot?.width_ft && briefReading.plot?.length_ft
                            ? formatDimensionsFtIn(briefReading.plot.width_ft, briefReading.plot.length_ft)
                            : 'Not stated'}
                        </strong>
                      </div>
                      <div className="p-2.5 rounded-[6px] bg-paper border border-line">
                        <span className="text-[11px] text-slate-500 block">Storeys</span>
                        <strong className="text-ink-900">
                          {briefReading.storeys ? `${briefReading.storeys} Storey` : 'Not stated'}
                        </strong>
                      </div>
                    </div>

                    {(briefReading.conflicts || []).length > 0 && (
                      <div className="p-2.5 rounded-[6px] bg-red-50 border border-red-200 text-danger space-y-1">
                        <p className="font-bold flex items-center gap-1.5">
                          <XCircle className="h-3.5 w-3.5" /> Conflicts
                        </p>
                        {(briefReading.conflicts || []).map((c: any, idx: number) => (
                          <p key={idx}>• {typeof c === 'string' ? c : c.reason || JSON.stringify(c)}</p>
                        ))}
                      </div>
                    )}

                    {(briefReading.missing || []).length > 0 && (
                      <div className="p-2.5 rounded-[6px] bg-amber-50 border border-amber-200 text-warning space-y-1">
                        <p className="font-bold flex items-center gap-1.5">
                          <AlertTriangle className="h-3.5 w-3.5" /> Missing Items
                        </p>
                        {(briefReading.missing || []).map((m, idx) => (
                          <p key={idx}>• {m}</p>
                        ))}
                      </div>
                    )}

                    {(briefReading.checklist || []).length > 0 && (
                      <div className="space-y-1">
                        <p className="font-semibold text-ink-700">Extracted Rooms &amp; Items:</p>
                        <div className="flex flex-wrap gap-1.5">
                          {(briefReading.checklist || []).map((item, idx) => (
                            <Badge key={idx} tone="neutral">{item}</Badge>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </Card>
            </div>
          )}

          {method === 'form' && (
            <GuidedFormMethod
              key={appliedPlotForForm ? `form-plot-${appliedPlotForForm.seq}` : 'form-default'}
              initialPreset={presetParam}
              busy={analyzing}
              appliedPlot={appliedPlotForForm}
              onCompilePrompt={(compiled, tier) => handleCompileAndOpenReview(compiled, tier)}
            />
          )}

          {method === 'interview' && (
            <InterviewMethod
              key={interviewSeedMsg ? `interview-plot-${interviewSeedMsg.seq}` : 'interview-default'}
              busy={analyzing}
              externalMessage={interviewSeedMsg}
              onComplete={(compiled) => handleCompileAndOpenReview(compiled)}
            />
          )}
        </div>
      )}

      {/* STAGE 2: MANDATORY DESIGN BRIEF REVIEW & APPROVAL GATE */}
      {stage === 'brief_review' && (
        <BriefReviewGate
          promptText={promptText}
          reading={briefReading}
          budgetTier={budgetTier}
          onBudgetTierChange={setBudgetTier}
          onPromptChange={setPromptText}
          onReAnalyse={() => runBriefRead(promptText)}
          onBack={() => setStage('input')}
          onApproveAndGenerate={handleApproveAndGenerate}
          analyzing={analyzing}
          generating={false}
        />
      )}

      {/* STAGE 3: REFRESH-SAFE GENERATION PROGRESS */}
      {stage === 'generating' && (
        <Card padding="lg" className="max-w-2xl mx-auto space-y-5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <Loader2 className="h-5 w-5 text-accent animate-spin" />
              <h2 className="text-base font-bold text-ink-900">Designing Your House</h2>
            </div>
            <span className="font-mono text-xs font-semibold text-slate-500 tabular-nums">
              Elapsed {formatElapsed(elapsedSeconds)}
            </span>
          </div>

          <div className="space-y-2">
            <div className="flex items-center justify-between text-xs">
              <span className="font-medium text-ink-700">
                {queuePosition > 0 ? `Queue position #${queuePosition} — ${jobStage}` : jobStage}
              </span>
              <span className="font-mono font-bold text-accent tabular-nums">{jobProgress}%</span>
            </div>
            <div className="h-2 w-full bg-paper border border-line rounded-full overflow-hidden">
              <div
                className="h-full bg-accent transition-all duration-300"
                style={{ width: `${Math.min(100, Math.max(5, jobProgress))}%` }}
              />
            </div>
          </div>

          <div className="pt-2 border-t border-line flex items-center justify-between gap-2">
            <span className="text-[11px] text-slate-500">
              Safe to refresh — your design progress will automatically resume.
            </span>
            <Tooltip content="Cancelling a running design is not available yet">
              <Button variant="secondary" size="sm" disabled>
                Cancel
              </Button>
            </Tooltip>
          </div>
        </Card>
      )}

      {/* STAGE 4: RESULT / DECISION / NO VALID DESIGN / ERROR */}
      {stage === 'result' && (
        <div className="space-y-5">
          {genError && (
            <Card padding="lg" className="border-danger/40 bg-red-50/50 space-y-3">
              <h2 className="text-base font-bold text-danger">{genError.title}</h2>
              <p className="text-xs text-ink-700">{genError.detail}</p>
              <div className="flex flex-wrap gap-2">
                {(genError.kind === 'offline' || genError.kind === 'failed') && (
                  <Button variant="primary" size="sm" onClick={handleApproveAndGenerate}>
                    Retry Generation
                  </Button>
                )}
                <Button variant="secondary" size="sm" onClick={() => setStage('brief_review')}>
                  Edit Brief
                </Button>
              </div>
            </Card>
          )}

          {designResult?.status === 'NEEDS_USER_CHOICE' && Array.isArray(designResult.questions) && (
            <Card padding="lg" className="border-amber-300 bg-amber-50/40 space-y-4">
              <div className="space-y-1">
                <Badge tone="warning">Decision needed</Badge>
                <h2 className="text-base font-bold text-ink-900 pt-1">
                  We need one decision from you
                </h2>
              </div>
              {designResult.questions.map((q: any) => (
                <div key={q.id} className="space-y-3 p-4 rounded-[10px] bg-surface border border-line">
                  <p className="text-sm font-semibold text-ink-900">{q.question}</p>
                  {Array.isArray(q.options) && q.options.length > 0 ? (
                    <div className="flex flex-wrap gap-2">
                      {q.options.map((opt: any) => (
                        <Button
                          key={opt.id}
                          variant="primary"
                          size="sm"
                          loading={choosingOption}
                          onClick={() => handleAnswerChoice(q.id, opt.id)}
                        >
                          {opt.label}
                        </Button>
                      ))}
                    </div>
                  ) : (
                    <p className="text-xs text-slate-500">
                      No option fits automatically. Please adjust your brief below.
                    </p>
                  )}
                </div>
              ))}
              <Button variant="secondary" size="sm" onClick={() => setStage('brief_review')}>
                Edit Design Brief
              </Button>
            </Card>
          )}

          {designResult?.status === 'NO_VALID_DESIGN' && (
            <Card padding="lg" className="border-danger/40 bg-red-50/40 space-y-4">
              <Badge tone="danger">Cannot build brief as asked</Badge>
              <h2 className="text-base font-bold text-ink-900">
                This brief can&apos;t be built as asked — here are options that fit
              </h2>
              {Array.isArray(designResult.problems) && designResult.problems.length > 0 && (
                <div className="text-xs space-y-1">
                  <p className="font-bold text-danger">Why it could not fit:</p>
                  <ul className="list-disc pl-5 text-ink-700">
                    {designResult.problems.map((p: string, i: number) => <li key={i}>{p}</li>)}
                  </ul>
                </div>
              )}
              {Array.isArray(designResult.suggestions) && designResult.suggestions.length > 0 && (
                <div className="text-xs space-y-1">
                  <p className="font-bold text-ink-900">Options that fit:</p>
                  <ul className="list-disc pl-5 text-ink-700">
                    {designResult.suggestions.map((s: string, i: number) => <li key={i}>{s}</li>)}
                  </ul>
                </div>
              )}
              <Button variant="primary" size="sm" onClick={() => setStage('brief_review')}>
                Edit Brief
              </Button>
            </Card>
          )}

          {refineToast && (
            <div
              role="status"
              className={`p-2.5 rounded-[6px] border text-xs flex items-center justify-between gap-3 ${
                refineToast.kind === 'error'
                  ? 'bg-red-50 border-red-200 text-red-900'
                  : 'bg-emerald-50 border-emerald-200 text-emerald-900'
              }`}
            >
              <span>{refineToast.message}</span>
              <div className="flex items-center gap-3 shrink-0">
                {refineToast.undoVersion != null && (
                  <button
                    type="button"
                    onClick={async () => {
                      const targetVer = refineToast.undoVersion!;
                      const pid = designResult?.root_project_id || designResult?.project_id;
                      setRefineToast(null);
                      if (pid) {
                        try {
                          const prevPayload = await apiService.getProject(pid, targetVer);
                          setDesignResult(prevPayload?.design ?? prevPayload);
                        } catch {
                          // ignore
                        }
                      }
                    }}
                    className="font-semibold underline hover:no-underline cursor-pointer"
                  >
                    Undo / back to v{refineToast.undoVersion}
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => setRefineToast(null)}
                  className="underline hover:no-underline cursor-pointer"
                >
                  Dismiss
                </button>
              </div>
            </div>
          )}

          {designResult &&
            designResult.status !== 'NEEDS_USER_CHOICE' &&
            designResult.status !== 'NO_VALID_DESIGN' && (() => {
              const pid = designResult.root_project_id || designResult.project_id || 'active';
              const isReadOnly = Boolean(designResult.read_only);
              const plotW = designResult.plot?.width_ft || designResult.plot_width_ft;
              const plotL = designResult.plot?.length_ft || designResult.plot_length_ft;
              const marlaLabel = designResult.plot?.marla ? `${designResult.plot.marla} Marla` : '';
              const costTotal = designResult.design_cost?.summary?.grand_total_pkr;
              const img3d = designResult.images?.view3d || designResult.images?.perspective_3d;
              const imgElev = designResult.images?.elevation || designResult.front_elevation;
              const designNotes: string[] = [
                'Concept design for discussion. Approval and construction drawings must be prepared and signed by a PCATP-registered architect/engineer.',
                ...(designResult.exterior_summary ? [String(designResult.exterior_summary)] : []),
                ...(Array.isArray(designResult.notices) ? designResult.notices.map(String) : []),
                ...(Array.isArray(designResult.quality_gate?.warnings)
                  ? designResult.quality_gate.warnings.map((w: any) => (typeof w === 'string' ? w : w?.message || '')).filter(Boolean)
                  : []),
              ];
              const authorityNote =
                designResult.authority_assumed ||
                designResult.authority_note ||
                (designResult.bylaws_authority ? `Authority assumed: ${designResult.bylaws_authority}` : null);

              return (
                <div className="space-y-4">
                  {/* The client's brief, above the plans and 3D */}
                  <BriefBanner
                    brief={designResult.brief || designResult.prompt || promptText}
                    latestRequest={designResult.change_request}
                    version={designResult.version || 1}
                    onEditBrief={isReadOnly ? undefined : () => setStage('input')}
                  />
                  {/* Top Summary Card */}
                  <Card padding="md" className="space-y-3 bg-white">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <h2 className="text-base font-bold text-ink-900">
                            {designResult.title || designResult.name || `${designResult.style || 'Residential'} Design`}
                          </h2>
                          <Badge tone={designResult.status === 'PASS' ? 'success' : 'warning'}>
                            <CheckCircle2 className="h-3 w-3" />
                            {designResult.status === 'PASS' ? 'Design ready' : designResult.status || 'Design ready'}
                          </Badge>
                          <Badge tone="ink">Version {designResult.version || 1}</Badge>
                          {isReadOnly && <Badge tone="warning">Shared with you — view only</Badge>}
                        </div>
                        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-500">
                          {(marlaLabel || (plotW && plotL)) && (
                            <span className="font-mono text-ink-700">
                              {[marlaLabel, plotW && plotL ? formatDimensionsFtIn(plotW, plotL) : ''].filter(Boolean).join(' · ')}
                            </span>
                          )}
                          {(designResult.storeys || designResult.floors) && (
                            <span>
                              {(() => {
                                // "floors" counts the roof level too; storeys are the built levels below it
                                const s = Number(designResult.storeys || designResult.layout_json?.storeys) || Math.max(1, Number(designResult.floors) - 1);
                                return `${s} ${s === 1 ? 'storey' : 'storeys'} + roof`;
                              })()}
                            </span>
                          )}
                          {(designResult.bedrooms || designResult.bathrooms) && (
                            <span>
                              {designResult.bedrooms || 0} Bed · {designResult.bathrooms || 0} Bath
                            </span>
                          )}
                          {designResult.style && <span>{designResult.style}</span>}
                          {costTotal && (
                            <Link
                              to={`/app/homeowner/workspace/${encodeURIComponent(pid)}?tab=cost`}
                              className="font-mono font-semibold text-accent hover:underline"
                            >
                              Est. {formatPKRWithUnit(costTotal)} →
                            </Link>
                          )}
                        </div>
                        {authorityNote && (
                          <p className="text-[11px] text-slate-500">{authorityNote}</p>
                        )}
                      </div>

                      <div className="flex flex-wrap items-center gap-2">
                        {!isReadOnly && (
                          <>
                            <Button
                              variant="primary"
                              size="sm"
                              disabled={refineBusy}
                              onClick={() => {
                                setRefineError(null);
                                setRefineOpen(true);
                              }}
                              leftIcon={<Wand2 className="h-3.5 w-3.5" />}
                            >
                              {refineBusy ? 'Updating…' : 'Refine design'}
                            </Button>
                            <Button
                              variant="secondary"
                              size="sm"
                              disabled={refineBusy}
                              onClick={() => setNewVarOpen(true)}
                              leftIcon={<RotateCcw className="h-3.5 w-3.5" />}
                            >
                              New variation
                            </Button>
                            <Button
                              variant="secondary"
                              size="sm"
                              onClick={() => setShareOpen(true)}
                              leftIcon={<Share2 className="h-3.5 w-3.5" />}
                            >
                              Share
                            </Button>
                          </>
                        )}
                        <Link to={`/app/homeowner/workspace/${encodeURIComponent(pid)}`}>
                          <Button variant="secondary" size="sm" rightIcon={<ExternalLink className="h-3.5 w-3.5" />}>
                            Open full workspace
                          </Button>
                        </Link>
                      </div>
                    </div>

                    {/* Collapsible Design Notes */}
                    <div className="pt-2 border-t border-line">
                      <button
                        type="button"
                        onClick={() => setNotesOpen((o) => !o)}
                        aria-expanded={notesOpen}
                        className="text-xs font-medium text-ink-700 hover:text-ink-900 inline-flex items-center gap-1.5 cursor-pointer"
                      >
                        <ChevronDown
                          className={`h-3.5 w-3.5 transition-transform duration-200 ${notesOpen ? 'rotate-180' : ''}`}
                        />
                        <span>Design notes ({designNotes.length})</span>
                      </button>
                      {notesOpen && (
                        <ul className="mt-2 space-y-1 text-xs text-slate-600 pl-4 list-disc">
                          {designNotes.map((n, i) => (
                            <li key={i}>{n}</li>
                          ))}
                        </ul>
                      )}
                    </div>
                  </Card>

                  {/* Main: PlanViewer (~70%) + Right Thumbnails & Cost */}
                  <div className="grid lg:grid-cols-12 gap-4 items-start">
                    <div className="lg:col-span-8">
                      <PlanViewer
                        projectId={pid}
                        design={designResult}
                        version={designResult.version || 1}
                        readOnly={isReadOnly}
                        updatingOverlay={refineBusy}
                      />
                    </div>

                    <div className="lg:col-span-4 space-y-4">
                      <Card padding="md" className="space-y-3 bg-white">
                        <h3 className="text-xs font-bold text-ink-900">Synchronised Views</h3>
                        <div className="grid grid-cols-2 lg:grid-cols-1 gap-3">
                          <Link
                            to={`/app/homeowner/workspace/${encodeURIComponent(pid)}?tab=3d`}
                            className="block rounded-[8px] border border-line overflow-hidden hover:border-accent transition-colors"
                          >
                            {img3d ? (
                              <img src={img3d} alt="3D View" className="w-full h-36 object-cover bg-ink-900" />
                            ) : (
                              <div className="h-24 bg-[#FAF8F5] flex items-center justify-center text-xs text-accent font-semibold">
                                Open 3D Model &amp; Walk →
                              </div>
                            )}
                            <div className="px-2.5 py-1.5 bg-[#FAF8F5] text-[11px] font-semibold text-ink-900">
                              3D View →
                            </div>
                          </Link>

                          <Link
                            to={`/app/homeowner/workspace/${encodeURIComponent(pid)}?tab=elevation`}
                            className="block rounded-[8px] border border-line overflow-hidden hover:border-accent transition-colors"
                          >
                            {imgElev ? (
                              <img src={imgElev} alt="Front Elevation" className="w-full h-36 object-cover bg-white" />
                            ) : (
                              <div className="h-24 bg-[#FAF8F5] flex items-center justify-center text-xs text-accent font-semibold">
                                Open Front Elevation →
                              </div>
                            )}
                            <div className="px-2.5 py-1.5 bg-[#FAF8F5] text-[11px] font-semibold text-ink-900">
                              Front Elevation →
                            </div>
                          </Link>
                        </div>
                      </Card>

                      <Card padding="md" className="space-y-3 bg-white">
                        <div className="flex items-center justify-between">
                          <h3 className="text-xs font-bold text-ink-900">Design Cost Summary</h3>
                          <Link
                            to={`/app/homeowner/workspace/${encodeURIComponent(pid)}?tab=cost`}
                            className="text-[11px] font-semibold text-accent hover:underline"
                          >
                            Breakdown →
                          </Link>
                        </div>
                        {designResult.design_cost?.summary ? (
                          <div className="space-y-2 text-xs">
                            <div className="p-2.5 rounded-[6px] bg-paper border border-line">
                              <span className="text-slate-500 block text-[11px]">Grand Total Estimate</span>
                              <strong className="text-base font-mono text-accent tabular-nums">
                                {formatPKRWithUnit(designResult.design_cost.summary.grand_total_pkr)}
                              </strong>
                            </div>
                            <div className="flex justify-between">
                              <span className="text-slate-500">Covered Area</span>
                              <span className="font-mono font-semibold tabular-nums">
                                {designResult.design_cost.summary.covered_sqft} sq ft
                              </span>
                            </div>
                            <div className="flex justify-between">
                              <span className="text-slate-500">Per sq ft</span>
                              <span className="font-mono font-semibold tabular-nums">
                                Rs {designResult.design_cost.summary.per_sqft_pkr?.toLocaleString('en-IN') || '—'}
                              </span>
                            </div>
                          </div>
                        ) : (
                          <p className="text-xs text-slate-500">Cost summary not included.</p>
                        )}
                      </Card>
                    </div>
                  </div>

                  <ShareProjectModal
                    open={shareOpen}
                    onClose={() => setShareOpen(false)}
                    projectId={pid}
                    projectTitle={designResult.title || designResult.name}
                  />

                  <RefineDesignDrawer
                    open={refineOpen}
                    onClose={() => setRefineOpen(false)}
                    currentVersion={designResult.version || 1}
                    projectId={pid}
                    onOpenVariation={() => {
                      setRefineOpen(false);
                      setNewVarOpen(true);
                    }}
                    busy={refineBusy}
                    error={refineError}
                    questions={refineQuestions}
                    onSubmit={async (text) => {
                      const prevVer = designResult.version || 1;
                      setRefineBusy(true);
                      setRefineError(null);
                      try {
                        const res = await apiService.regenerateWithImprovement({
                          plan_id: designResult.project_id || pid,
                          improvement_text: text,
                          base_version: prevVer,
                          mode: 'EDIT_CURRENT',
                          prompt: designResult.brief || designResult.prompt || promptText,
                        });
                        if (res?.status === 'NEEDS_USER_CHOICE' && Array.isArray(res?.questions)) {
                          setRefineQuestions(res.questions);
                          return;
                        }
                        if (res?.change_applied === false) {
                          setRefineQuestions(null);
                          setRefineError(String(res?.assistant_message || res?.error || 'Change not applied.'));
                          return;
                        }
                        setRefineQuestions(null);
                        const nextVer = Number(res?.version) || prevVer + 1;
                        try {
                          const latest = await apiService.getProject(pid, nextVer);
                          setDesignResult(latest?.design ?? latest);
                        } catch {
                          setDesignResult(res?.design ?? res);
                        }
                        setRefineOpen(false);
                        setRefineToast({
                          kind: 'success',
                          message: `Version ${nextVer} created — ${String(res?.assistant_message || text || 'Design updated')}`,
                          undoVersion: prevVer,
                        });
                      } catch (e: any) {
                        setRefineError(e?.message || 'Could not apply change.');
                      } finally {
                        setRefineBusy(false);
                      }
                    }}
                    onAnswerChoice={async (questionId, optionId, label) => {
                      const prevVer = designResult.version || 1;
                      setRefineBusy(true);
                      setRefineError(null);
                      try {
                        const res = await apiService.regenerateWithImprovement({
                          plan_id: designResult.project_id || pid,
                          improvement_text: '',
                          choice: { question_id: questionId, option_id: optionId },
                          base_version: prevVer,
                          mode: 'EDIT_CURRENT',
                          prompt: designResult.brief || designResult.prompt || promptText,
                        });
                        if (res?.change_applied === false) {
                          setRefineQuestions(null);
                          setRefineError(String(res?.assistant_message || res?.error || 'Could not apply option.'));
                          return;
                        }
                        setRefineQuestions(null);
                        const nextVer = Number(res?.version) || prevVer + 1;
                        try {
                          const latest = await apiService.getProject(pid, nextVer);
                          setDesignResult(latest?.design ?? latest);
                        } catch {
                          setDesignResult(res?.design ?? res);
                        }
                        setRefineOpen(false);
                        setRefineToast({
                          kind: 'success',
                          message: `Version ${nextVer} created — Applied: ${label}`,
                          undoVersion: prevVer,
                        });
                      } catch (e: any) {
                        setRefineError(e?.message || 'Could not apply option.');
                      } finally {
                        setRefineBusy(false);
                      }
                    }}
                  />

                  <NewVariationModal
                    open={newVarOpen}
                    onClose={() => setNewVarOpen(false)}
                    projectId={pid}
                    currentVersion={designResult.version || 1}
                    onOpenRefine={() => {
                      setNewVarOpen(false);
                      setRefineError(null);
                      setRefineOpen(true);
                    }}
                    busy={refineBusy}
                    onConfirm={async () => {
                      const prevVer = designResult.version || 1;
                      setRefineBusy(true);
                      try {
                        const res = await apiService.regenerateWithImprovement({
                          plan_id: designResult.project_id || pid,
                          improvement_text: '',
                          base_version: prevVer,
                          mode: 'REGENERATE_COMPLETE',
                          prompt: designResult.brief || designResult.prompt || promptText,
                        });
                        if (res?.change_applied === false) {
                          setNewVarOpen(false);
                          setRefineToast({
                            kind: 'error',
                            message: String(res?.assistant_message || res?.error || 'Could not create new variation.'),
                          });
                          return;
                        }
                        const nextVer = Number(res?.version) || prevVer + 1;
                        try {
                          const latest = await apiService.getProject(pid, nextVer);
                          setDesignResult(latest?.design ?? latest);
                        } catch {
                          setDesignResult(res?.design ?? res);
                        }
                        setNewVarOpen(false);
                        setRefineToast({
                          kind: 'success',
                          message: `Version ${nextVer} created — ${String(res?.assistant_message || 'New layout variation generated')}`,
                          undoVersion: prevVer,
                        });
                      } catch (e: any) {
                        setNewVarOpen(false);
                        setRefineToast({
                          kind: 'error',
                          message: e?.message || 'Could not create new variation.',
                        });
                      } finally {
                        setRefineBusy(false);
                      }
                    }}
                  />
                </div>
              );
            })()}
        </div>
      )}
    </div>
  );
};
