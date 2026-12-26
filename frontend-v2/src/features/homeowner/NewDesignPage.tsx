import React, { useState, useEffect, useRef, useCallback } from 'react';
import { BILLING_ENABLED } from '../../config/billing';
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
  ImagePlus,
  Plus,
  Check,
} from 'lucide-react';
import { Button, Card, Badge, PageHeader, Skeleton } from '../../design-system';
import { useAuth } from '../../auth/useAuth';
import { buildLiveBriefChips } from './liveBriefChips';
import { apiService, LayoutOptionItem } from '../../services/apiService';
import { formatDimensionsFtIn, REFERENCE_PLOT_PRESETS } from '../../domain/units';
import { formatPKRWithUnit } from '../../domain/currency';
import { parsePlotInput, trimInput } from '../../utils/postel';
import { GuidedFormMethod } from './GuidedFormMethod';
import { InterviewMethod } from './InterviewMethod';
import { BriefReviewGate, BriefReading } from './BriefReviewGate';
import { LayoutOptionsPicker, formatConceptLabel } from './LayoutOptionsPicker';
import { GenerationProgressCard, resolveGenerationStageIndex } from './GenerationProgressCard';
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
    label: '3 Marla',
    text: '3 marla house 20x35, 2 storey, 2 bedrooms, kitchen, lounge, modern style',
  },
  {
    label: '5 Marla',
    text: '5 marla house 25x45, 2 storey, 1 ground bedroom, 2 first floor bedrooms, kitchen, car porch',
  },
  {
    label: '7 Marla',
    text: '7 marla house 30x55, 2 storey, 3 bedrooms, drawing room, TV lounge, kitchen, car porch',
  },
  {
    label: '10 Marla',
    text: '10 marla house 35x65, 2 storey, 4 bedrooms, drawing room, TV lounge, kitchen, car porch, modern style',
  },
  {
    label: '1 Kanal',
    text: '1 kanal house 50x90, 2 storey, 5 bedrooms with attached baths, drawing room, dining, TV lounge, double kitchen, servant quarter, 3-car porch',
  },
  {
    label: 'Corner plot',
    text: '10 marla corner plot 35x65, 2 storey, dual road access, 4 bedrooms, separate guest drawing room, car porch',
  },
];

export const NewDesignPage: React.FC = () => {
  const { designsToday, dailyLimit } = useAuth();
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
  const [variantIndex, setVariantIndex] = useState<number>(0);
  const [layoutOptions, setLayoutOptions] = useState<LayoutOptionItem[]>([]);
  const [layoutOptionsLoading, setLayoutOptionsLoading] = useState(false);
  const [layoutOptionsError, setLayoutOptionsError] = useState<string | null>(null);
  const [allConceptsShown, setAllConceptsShown] = useState(false);
  const layoutOptionsPromptRef = useRef<string>('');
  const shownConceptsRef = useRef<string[]>([]);

  // Extraction / Brief reading & Improve prompt
  const [analyzing, setAnalyzing] = useState(false);
  const [analyzeError, setAnalyzeError] = useState<string | null>(null);
  const [briefReading, setBriefReading] = useState<BriefReading | null>(null);
  const briefReadingRef = useRef<BriefReading | null>(null);
  briefReadingRef.current = briefReading;
  const [liveReadingLoading, setLiveReadingLoading] = useState(false);
  const [liveReadingError, setLiveReadingError] = useState<string | null>(null);
  const [showPlotDropzone, setShowPlotDropzone] = useState(false);
  const [plotQuickInput, setPlotQuickInput] = useState('');
  const [moreOptionsOpen, setMoreOptionsOpen] = useState(false);
  const [authorityOverride, setAuthorityOverride] = useState('');
  const [facingOverride, setFacingOverride] = useState('');
  const [setbackOverride, setSetbackOverride] = useState('');
  const [activeChipInput, setActiveChipInput] = useState<string | null>(null);
  const [chipInputValue, setChipInputValue] = useState('');
  const [prepareValidationMsg, setPrepareValidationMsg] = useState<string | null>(null);
  const liveReadSeqRef = useRef(0);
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
  const [jobStage, setJobStage] = useState('Submitting your approved prompt...');
  const [jobStageIndex, setJobStageIndex] = useState(0);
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
            setJobStageIndex(6);
            res = st.result;
            break;
          } else if (st.status === 'failed') {
            throw new Error(st.error || 'Design generation failed.');
          } else {
            if (typeof st.progress === 'number') setJobProgress(st.progress);
            setQueuePosition(typeof st.queue_position === 'number' ? st.queue_position : 0);
            if (st.stage) setJobStage(st.stage);
            setJobStageIndex((prev) => Math.max(prev, resolveGenerationStageIndex(st)));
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
            detail: 'Your prompt text has been kept safe. Click Retry Generation to start again.',
          });
        } else if (isOffline) {
          setGenError({
            kind: 'offline',
            title: 'Design server is temporarily unreachable',
            detail: 'Your prompt text has been kept safe. Check that the server is running and retry.',
          });
        } else if (msg.includes('HTTP 400')) {
          setGenError({
            kind: 'bad_request',
            title: 'Your prompt needs one more detail',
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
        setJobStageIndex(0);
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

  // Debounced 800ms live brief extraction while typing in Prompt mode
  useEffect(() => {
    if (stage !== 'input' || method !== 'prompt') return;
    const trimmed = promptText.trim();
    if (trimmed.length < 20) {
      liveReadSeqRef.current += 1;
      setLiveReadingLoading(false);
      setLiveReadingError(null);
      if (!trimmed) setBriefReading(null);
      return;
    }
    setPrepareValidationMsg(null);
    const seq = ++liveReadSeqRef.current;
    const timer = window.setTimeout(async () => {
      setLiveReadingLoading(true);
      setLiveReadingError(null);
      try {
        const reading = await apiService.readBrief(trimmed);
        if (seq !== liveReadSeqRef.current) return;
        setBriefReading(reading);
      } catch (e: any) {
        if (seq !== liveReadSeqRef.current) return;
        const msg = String(e?.message || '');
        setLiveReadingError(
          msg.includes('Failed to fetch') || msg.includes('NetworkError')
            ? 'Design server unreachable. Your prompt is kept safe.'
            : msg || 'Could not read prompt automatically.'
        );
      } finally {
        if (seq === liveReadSeqRef.current) {
          setLiveReadingLoading(false);
        }
      }
    }, 800);
    return () => window.clearTimeout(timer);
  }, [promptText, stage, method]);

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
        setAnalyzeError('The design server is currently offline. Your prompt text is kept safe — please retry once the server is running.');
      } else {
        setAnalyzeError(msg || 'Could not analyse your prompt. Please check your text and try again.');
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
        setAnalyzeError('The design server is currently offline. Your prompt text is kept safe — please retry once the server is running.');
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
    const extras = [
      authorityOverride ? `${authorityOverride} bylaws` : '',
      facingOverride ? `${facingOverride} facing` : '',
      setbackOverride.trim() ? `setbacks: ${setbackOverride.trim()}` : '',
    ].filter(Boolean);
    const finalPrompt = extras.length > 0 ? `${trimInput(compiledPrompt)}, ${extras.join(', ')}` : trimInput(compiledPrompt);
    setPromptText(finalPrompt);
    const reading = await runBriefRead(compiledPrompt);
    if (reading) {
      setStage('brief_review');
    }
  };

  const fetchLayoutOptionsForPrompt = useCallback(
    async (
      rawPrompt: string,
      readingOverride?: BriefReading | null,
      opts?: { excludeConcepts?: string[]; append?: boolean; maxOptions?: number }
    ) => {
      const trimmed = rawPrompt.trim();
      if (!trimmed) return;
      const isExpand = Boolean(opts?.append && opts?.excludeConcepts?.length);
      if (!isExpand && layoutOptionsPromptRef.current === trimmed && layoutOptions.length > 0) return;
      layoutOptionsPromptRef.current = trimmed;
      setLayoutOptionsLoading(true);
      setLayoutOptionsError(null);
      if (!isExpand) {
        setAllConceptsShown(false);
        shownConceptsRef.current = [];
      }
      let timedOut = false;
      const timeoutId = window.setTimeout(() => {
        timedOut = true;
        setLayoutOptionsLoading(false);
        setLayoutOptionsError('Layout options are taking longer than usual');
      }, 45000);
      try {
        const r = readingOverride ?? briefReadingRef.current;
        const excludeList = opts?.excludeConcepts?.length ? opts.excludeConcepts : undefined;
        const res = await apiService.getLayoutOptions({
          prompt: trimmed,
          plot_width: r?.plot?.width_ft,
          plot_length: r?.plot?.length_ft,
          floors: r?.storeys || undefined,
          authority: r?.authority || undefined,
          style: r?.style,
          max_options: opts?.maxOptions ?? 1,
          ...(excludeList ? { exclude_concepts: excludeList } : {}),
        });
        if (timedOut) return;
        const incoming = Array.isArray(res?.options) ? res.options : [];
        const extractCid = (o: LayoutOptionItem) =>
          (typeof o.concept === 'string' ? o.concept : o.concept?.id || '').trim().toLowerCase();
        if (incoming.length > 0) {
          if (isExpand) {
            setLayoutOptions((prev) => {
              const seen = new Set(prev.map(extractCid).filter(Boolean));
              const fresh = incoming.filter((o) => {
                const cid = extractCid(o);
                return cid && !seen.has(cid);
              });
              const merged = [...prev, ...fresh].map((item, idx) => ({
                ...item,
                variant_index: item.variant_index ?? idx,
              }));
              shownConceptsRef.current = Array.from(new Set(merged.map(extractCid).filter(Boolean)));
              if (fresh.length === 0 || shownConceptsRef.current.length >= 4) {
                setAllConceptsShown(true);
              }
              return merged;
            });
          } else {
            shownConceptsRef.current = Array.from(new Set(incoming.map(extractCid).filter(Boolean)));
            setLayoutOptions(incoming);
            setAllConceptsShown(shownConceptsRef.current.length >= 4);
          }
        } else if (isExpand) {
          setAllConceptsShown(true);
        } else {
          setLayoutOptionsError('No layout variations found; you can still approve and generate.');
        }
      } catch {
        if (!timedOut) {
          setLayoutOptionsError('Layout options are taking longer than usual');
        }
      } finally {
        window.clearTimeout(timeoutId);
        if (!timedOut) {
          setLayoutOptionsLoading(false);
        }
      }
    },
    [layoutOptions.length]
  );

  useEffect(() => {
    if (stage === 'brief_review' || stage === 'result') {
      const active = (designResult?.brief || designResult?.prompt || promptText || '').trim();
      if (active) {
        fetchLayoutOptionsForPrompt(active);
      }
    }
  }, [stage, promptText, designResult?.brief, designResult?.prompt, fetchLayoutOptionsForPrompt]);

  const handleApproveAndGenerate = async (overrideVariantIndex?: unknown) => {
    const activePrompt = promptText.trim();
    if (!activePrompt) return;

    const chosenVariant =
      typeof overrideVariantIndex === 'number' && Number.isInteger(overrideVariantIndex)
        ? overrideVariantIndex
        : variantIndex;
    if (typeof overrideVariantIndex === 'number' && Number.isInteger(overrideVariantIndex)) {
      setVariantIndex(overrideVariantIndex);
    }

    setStage('generating');
    setGenError(null);
    setJobProgress(8);
    setJobStage('Submitting your approved brief...');
    setJobStageIndex(0);
    const startedAt = Date.now();
    startTimerFrom(startedAt);

    const payload = {
      prompt: activePrompt,
      prompt_only: true,
      reading: briefReading && (briefReading.prompt || '').trim() === activePrompt ? briefReading : undefined,
      budget_tier: budgetTier,
      currency: 'PKR',
      variant_index: chosenVariant,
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
          detail: `${msg.slice('QUOTA_429:'.length)}${BILLING_ENABLED ? ' Paid plans (Plot Pass, Homeowner Pro) give at least 100 designs a day: see Billing & Plans.' : ' Try again tomorrow.'}`,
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

  const needsDecisionOrFix =
    stage === 'result' &&
    (Boolean(genError) ||
      designResult?.status === 'NEEDS_USER_CHOICE' ||
      designResult?.status === 'NO_VALID_DESIGN');
  const activeStep = stage === 'input' ? 1 : stage === 'brief_review' || needsDecisionOrFix ? 2 : 3;
  const { chips: liveChips, authority: detectedAuthority } = buildLiveBriefChips(promptText, briefReading);

  const appendPhraseToPrompt = (phrase: string) => {
    const clean = phrase.trim();
    if (!clean) return;
    setPromptText((prev) =>
      prev.trim() ? `${prev.trim().replace(/[,\s]+$/, '')}, ${clean}` : clean
    );
    setActiveChipInput(null);
    setChipInputValue('');
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4 border-b border-[var(--border)] pb-4">
        <div>
          <h1 className="font-display text-2xl sm:text-3xl text-[var(--ink)] tracking-tight">New Design</h1>
          <p className="text-xs text-[var(--muted)] mt-1">
            Describe your house, review the extracted brief, then generate synchronised 2D, 3D, elevation, and PKR cost outputs.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {/* Origin UI horizontal stepper */}
          <ol aria-label="Design workflow steps" className="flex items-center gap-2 text-xs">
            {[
              { num: 1, label: 'Describe' },
              { num: 2, label: 'Review brief' },
              { num: 3, label: 'Generate' },
            ].map((s, i) => {
              const isCurrent = activeStep === s.num;
              const isDone = activeStep > s.num || (stage === 'result' && !needsDecisionOrFix);
              return (
                <React.Fragment key={s.num}>
                  {i > 0 && <span aria-hidden className="h-px w-4 sm:w-6 bg-[var(--border)]" />}
                  <li className="inline-flex items-center gap-1.5">
                    <span
                      className={`h-5 w-5 rounded-full inline-flex items-center justify-center text-[11px] font-bold transition-colors ${
                        isDone
                          ? 'bg-[var(--accent)] text-[var(--on-accent)]'
                          : isCurrent
                          ? 'bg-[var(--accent)] text-[var(--on-accent)] ring-2 ring-[var(--accent)]/30'
                          : 'bg-[var(--surface-2)] text-[var(--muted)] border border-[var(--border)]'
                      }`}
                    >
                      {isDone ? <Check className="h-3 w-3" /> : s.num}
                    </span>
                    <span
                      className={`font-medium ${
                        isCurrent || isDone ? 'text-[var(--ink)]' : 'text-[var(--muted)]'
                      }`}
                    >
                      {s.label}
                    </span>
                  </li>
                </React.Fragment>
              );
            })}
          </ol>

          {typeof designsToday === 'number' && typeof dailyLimit === 'number' && (
            <span className="px-2.5 py-1 rounded-full text-[11px] font-mono bg-[var(--surface-2)] border border-[var(--border)] text-[var(--muted)]">
              {designsToday}/{dailyLimit} today
            </span>
          )}
        </div>
      </div>

      {/* STAGE 1: 3 INPUT METHODS */}
      {stage === 'input' && (
        <div className="space-y-4">
          {method === 'prompt' ? (
            <div className="grid lg:grid-cols-12 gap-5 items-start">
              {/* LEFT COLUMN: Method tabs -> Prompt box -> Plot image toggle -> Examples -> Primary CTA */}
              <div className="lg:col-span-7 space-y-4">
                <div
                  role="tablist"
                  aria-label="Design input method"
                  className="grid grid-cols-3 p-1 rounded-[10px] bg-[var(--surface-1)] border border-[var(--border)] gap-1"
                >
                  {[
                    { id: 'prompt', label: 'Write brief', recommended: true },
                    { id: 'form', label: 'Guided form', recommended: false },
                    { id: 'interview', label: 'AI interview', recommended: false },
                  ].map((tab) => (
                    <button
                      key={tab.id}
                      role="tab"
                      type="button"
                      aria-selected={method === tab.id}
                      onClick={() => setMethod(tab.id as InputMethod)}
                      className={`w-full px-3 py-2 rounded-[6px] text-xs font-semibold text-center inline-flex items-center justify-center gap-1.5 transition-colors cursor-pointer ${
                        method === tab.id
                          ? 'bg-[var(--surface-2)] text-[var(--ink)] border border-[var(--border)]'
                          : 'text-[var(--muted)] hover:text-[var(--ink)]'
                      }`}
                    >
                      <span>{tab.label}</span>
                      {tab.recommended && (
                        <span className="px-1.5 py-0.5 rounded-full text-[9px] font-bold uppercase tracking-wide bg-[var(--accent-soft)] text-[var(--accent)]">
                          Recommended
                        </span>
                      )}
                    </button>
                  ))}
                </div>

                <Card padding="lg" className="space-y-3.5 bg-[var(--surface-1)] border-[var(--border)]">
                  <div className="flex items-center justify-between gap-2">
                    <label htmlFor="design-prompt-input" className="text-xs font-bold text-[var(--ink)]">
                      Describe your home
                    </label>
                    <div className="flex items-center gap-3 text-[11px] text-[var(--muted)]">
                      <span className="hidden sm:inline font-mono">Ctrl+Enter to prepare</span>
                      <span className="tabular-nums">{promptText.length} chars</span>
                      {promptText && (
                        <button
                          type="button"
                          onClick={() => {
                            setPromptText('');
                            setBriefReading(null);
                            setAnalyzeError(null);
                            setLiveReadingError(null);
                            setPrepareValidationMsg(null);
                            localStorage.removeItem(DRAFT_BRIEF_KEY);
                          }}
                          className="text-danger hover:underline inline-flex items-center gap-1 cursor-pointer"
                        >
                          <Trash2 className="h-3 w-3" /> Clear
                        </button>
                      )}
                    </div>
                  </div>

                  <div className="relative rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)] focus-within:ring-2 focus-within:ring-[var(--accent)]">
                    <textarea
                      id="design-prompt-input"
                      rows={6}
                      value={promptText}
                      onChange={(e) => setPromptText(e.target.value)}
                      onBlur={() => {
                        const trimmed = trimInput(promptText);
                        if (trimmed !== promptText) setPromptText(trimmed);
                      }}
                      onKeyDown={(e) => {
                        if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
                          e.preventDefault();
                          if (promptText.trim().length < 20) {
                            setPrepareValidationMsg('Enter at least 20 characters (e.g. plot size, storeys, bedrooms) so we can prepare your brief.');
                            return;
                          }
                          void handleCompileAndOpenReview(promptText);
                        }
                      }}
                      placeholder="e.g. 10 marla house 35x65, CDA Islamabad, 2 storey, 4 bedrooms, drawing, dining, TV lounge, 2-car porch, modern style"
                      className="w-full bg-transparent p-3.5 pb-12 text-sm text-[var(--ink)] placeholder:text-[var(--muted-2)] leading-relaxed focus:outline-none resize-y min-h-[144px]"
                    />
                    <div className="absolute right-2.5 bottom-2.5 flex items-center gap-2">
                      <Button
                        type="button"
                        variant="secondary"
                        size="sm"
                        loading={improving}
                        disabled={!promptText.trim() || analyzing}
                        onClick={() => runImprovePrompt(promptText)}
                        leftIcon={<Sparkles className="h-3.5 w-3.5 text-[var(--accent)]" />}
                      >
                        Improve with AI
                      </Button>
                    </div>
                  </div>

                  <p className="text-[11px] text-[var(--muted)]">
                    English or Roman Urdu. Mention plot size, city/society, storeys, bedrooms, cars, style.
                  </p>

                  {improveResult && (
                    <PromptImproveBox
                      data={improveResult as any}
                      stale={improveResult.original.trim() !== promptText.trim()}
                      onSelect={(txt) => {
                        setPromptText(txt);
                        setImproveResult(null);
                      }}
                      onDismiss={() => setImproveResult(null)}
                    />
                  )}

                  <div className="space-y-1.5 pt-1">
                    <label htmlFor="postel-plot-input" className="block text-xs font-semibold text-[var(--ink)]">
                      Plot size <span className="font-normal text-[var(--muted)]">(any format: 40x68, 40 by 68, 12 marla, 1 kanal)</span>
                    </label>
                    <div className="flex items-center gap-2">
                      <input
                        id="postel-plot-input"
                        type="text"
                        value={plotQuickInput}
                        onChange={(e) => setPlotQuickInput(e.target.value)}
                        onBlur={() => setPlotQuickInput((v) => trimInput(v))}
                        placeholder="e.g. 40x68, 40'x68', 12 marla, 1 kanal"
                        className="flex-1 rounded-[6px] border border-[var(--border)] bg-[var(--surface-2)] px-3 py-1.5 text-xs text-[var(--ink)] placeholder:text-[var(--muted-2)] focus:outline-none focus:ring-2 focus:ring-[var(--accent)]"
                      />
                      {plotQuickInput.trim() && parsePlotInput(plotQuickInput).ok && (
                        <Button
                          type="button"
                          variant="secondary"
                          size="sm"
                          onClick={() => {
                            const parsed = parsePlotInput(plotQuickInput);
                            if (parsed.ok && parsed.normalized) {
                              appendPhraseToPrompt(`${parsed.normalized} plot`);
                            }
                          }}
                        >
                          Use in brief
                        </Button>
                      )}
                    </div>
                    {plotQuickInput.trim() && (() => {
                      const parsed = parsePlotInput(plotQuickInput);
                      return parsed.ok ? (
                        <p className="text-[11px] text-emerald-400" data-testid="plot-understood">
                          Understood: {parsed.summary}
                        </p>
                      ) : (
                        <p className="text-[11px] text-amber-300" role="alert">
                          {parsed.error}
                        </p>
                      );
                    })()}
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <Button
                        type="button"
                        variant="secondary"
                        size="sm"
                        onClick={() => setShowPlotDropzone((v) => !v)}
                        leftIcon={<ImagePlus className="h-3.5 w-3.5" />}
                      >
                        {showPlotDropzone ? 'Hide plot image' : 'Add plot image (optional)'}
                      </Button>
                      <button
                        type="button"
                        onClick={() => setMoreOptionsOpen((o) => !o)}
                        aria-expanded={moreOptionsOpen}
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-[6px] text-xs font-medium text-[var(--muted)] hover:text-[var(--ink)] hover:bg-[var(--surface-2)] cursor-pointer"
                      >
                        <span>More options</span>
                        <ChevronDown className={`h-3.5 w-3.5 transition-transform ${moreOptionsOpen ? 'rotate-180' : ''}`} />
                      </button>
                    </div>
                  </div>

                  {moreOptionsOpen && (
                    <div className="p-3 rounded-[8px] border border-[var(--border)] bg-[var(--surface-2)]/60 grid sm:grid-cols-3 gap-2.5">
                      <div>
                        <label htmlFor="adv-authority" className="block text-[11px] font-semibold text-[var(--muted)] mb-1">
                          Authority override
                        </label>
                        <select
                          id="adv-authority"
                          value={authorityOverride}
                          onChange={(e) => setAuthorityOverride(e.target.value)}
                          className="w-full rounded-[6px] border border-[var(--border)] bg-[var(--surface-1)] px-2.5 py-1.5 text-xs text-[var(--ink)]"
                        >
                          <option value="">Auto-detect from brief</option>
                          <option value="CDA">CDA (Islamabad)</option>
                          <option value="LDA">LDA (Lahore)</option>
                          <option value="DHA">DHA</option>
                          <option value="RDA">RDA (Rawalpindi)</option>
                          <option value="Bahria Town">Bahria Town</option>
                        </select>
                      </div>
                      <div>
                        <label htmlFor="adv-facing" className="block text-[11px] font-semibold text-[var(--muted)] mb-1">
                          Plot facing
                        </label>
                        <select
                          id="adv-facing"
                          value={facingOverride}
                          onChange={(e) => setFacingOverride(e.target.value)}
                          className="w-full rounded-[6px] border border-[var(--border)] bg-[var(--surface-1)] px-2.5 py-1.5 text-xs text-[var(--ink)]"
                        >
                          <option value="">Any / not specified</option>
                          <option value="North">North</option>
                          <option value="South">South</option>
                          <option value="East">East</option>
                          <option value="West">West</option>
                        </select>
                      </div>
                      <div>
                        <label htmlFor="adv-setback" className="block text-[11px] font-semibold text-[var(--muted)] mb-1">
                          Setbacks
                        </label>
                        <input
                          id="adv-setback"
                          type="text"
                          value={setbackOverride}
                          onChange={(e) => setSetbackOverride(e.target.value)}
                          placeholder="e.g. 5ft front, 5ft rear"
                          className="w-full rounded-[6px] border border-[var(--border)] bg-[var(--surface-1)] px-2.5 py-1.5 text-xs text-[var(--ink)] placeholder:text-[var(--muted-2)]"
                        />
                      </div>
                    </div>
                  )}

                  {showPlotDropzone && (
                    <div className="pt-2">
                      <PlotImageCard
                        methodLabel="Prompt"
                        onAddToBrief={(_details, briefSentence) => {
                          if (briefSentence) {
                            setPromptText((prev) =>
                              prev.trim() ? `${briefSentence}\n${prev.trim()}` : briefSentence
                            );
                          }
                        }}
                      />
                    </div>
                  )}

                  {analyzeError && (
                    <div role="alert" className="p-3 rounded-[6px] bg-red-500/10 border border-red-500/30 text-xs text-danger">
                      {analyzeError}
                    </div>
                  )}

                  <div className="pt-3 border-t border-[var(--border)] space-y-2">
                    <div className="flex items-center justify-between gap-3">
                      <Button
                        variant="primary"
                        loading={analyzing}
                        onClick={() => {
                          if (promptText.trim().length < 20) {
                            setPrepareValidationMsg('Add a few more details first (at least 20 characters: plot size, storeys, and rooms).');
                            return;
                          }
                          void handleCompileAndOpenReview(promptText);
                        }}
                        rightIcon={<ArrowRight className="h-4 w-4" />}
                      >
                        Prepare design brief
                      </Button>
                    </div>
                    <p className="text-[11px] text-[var(--muted)]">
                      Takes about a minute. The floor plan appears first.
                    </p>
                  </div>
                </Card>

                {/* Example prompt cards */}
                <div className="space-y-2">
                  <p className="text-xs font-semibold text-[var(--muted)]">Example prompts</p>
                  <div className="grid sm:grid-cols-2 gap-2">
                    {EXAMPLE_CHIPS.map((chip) => (
                      <button
                        key={chip.label}
                        type="button"
                        onClick={() => {
                          setPromptText(chip.text);
                          setPrepareValidationMsg(null);
                        }}
                        className="text-left p-3 rounded-[8px] border border-[var(--border)] bg-[var(--surface-1)] hover:border-[var(--accent)]/60 hover:bg-[var(--surface-2)] transition-colors cursor-pointer space-y-1"
                      >
                        <span className="block text-xs font-bold text-[var(--ink)]">{chip.label}</span>
                        <span className="block text-[11px] text-[var(--muted)] line-clamp-1">{chip.text}</span>
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              {/* RIGHT COLUMN: Live "What we understood" panel */}
              <Card
                padding="lg"
                aria-live="polite"
                className="lg:col-span-5 space-y-4 bg-[var(--surface-1)] border-[var(--border)] lg:sticky lg:top-6"
              >
                <div className="flex items-center justify-between border-b border-[var(--border)] pb-3 gap-2 flex-wrap">
                  <div className="flex items-center gap-2">
                    <h2 className="text-sm font-bold text-[var(--ink)]">
                      {rightPanelMode === 'improve' && improveResult
                        ? 'Prompt Improvement'
                        : 'What we understood'}
                    </h2>
                    {liveReadingLoading && <Loader2 className="h-3.5 w-3.5 animate-spin text-[var(--accent)]" />}
                  </div>
                  <div className="flex items-center gap-1.5">
                    {improveResult && (
                      <div className="inline-flex rounded-[6px] border border-[var(--border)] bg-[var(--surface-2)] p-0.5 text-[11px]">
                        <button
                          type="button"
                          onClick={() => setRightPanelMode('improve')}
                          className={`px-2 py-0.5 rounded-[4px] cursor-pointer ${
                            rightPanelMode === 'improve'
                              ? 'bg-[var(--surface-1)] text-[var(--ink)] font-semibold'
                              : 'text-[var(--muted)]'
                          }`}
                        >
                          Improve
                        </button>
                        <button
                          type="button"
                          onClick={() => setRightPanelMode('analyse')}
                          className={`px-2 py-0.5 rounded-[4px] cursor-pointer ${
                            rightPanelMode === 'analyse'
                              ? 'bg-[var(--surface-1)] text-[var(--ink)] font-semibold'
                              : 'text-[var(--muted)]'
                          }`}
                        >
                          Understood
                        </button>
                      </div>
                    )}
                    <Badge tone={briefReading ? 'accent' : 'neutral'}>
                      {liveReadingLoading ? 'Reading…' : briefReading ? 'Live' : 'Waiting'}
                    </Badge>
                  </div>
                </div>

                {rightPanelMode === 'improve' && improveResult ? (
                  <PromptImprovePanel
                    data={improveResult}
                    stale={improveResult.original.trim() !== promptText.trim()}
                    onAddPhrase={(phrase) => appendPhraseToPrompt(phrase)}
                    onUseSuggested={(suggested) => setPromptText(suggested)}
                    onKeepMine={() =>
                      setImproveResult((prev) =>
                        prev ? { ...prev, suggested_prompt: null } : null
                      )
                    }
                  />
                ) : (
                  <div className="space-y-3.5 text-xs">
                    {prepareValidationMsg && (
                      <div role="alert" className="p-2.5 rounded-[8px] bg-amber-500/10 border border-amber-500/30 text-amber-300">
                        {prepareValidationMsg}
                      </div>
                    )}

                    {liveReadingError && (
                      <div role="alert" className="p-2.5 rounded-[8px] bg-red-500/10 border border-red-500/30 text-danger flex items-center justify-between gap-2">
                        <span>{liveReadingError}</span>
                        <Button variant="ghost" size="sm" onClick={() => void runBriefRead(promptText)}>
                          Retry
                        </Button>
                      </div>
                    )}

                    {promptText.trim().length < 20 ? (
                      <div className="p-3 rounded-[8px] bg-[var(--surface-2)]/60 border border-[var(--border)] text-[var(--muted)] leading-relaxed">
                        Start typing (20+ characters) or click an example prompt. We automatically read plot size, authority bylaws, storeys, rooms, and conflicts as you type.
                      </div>
                    ) : liveReadingLoading && !briefReading ? (
                      <div className="space-y-2" aria-busy="true">
                        <Skeleton className="h-8 w-full rounded-[6px]" />
                        <Skeleton className="h-8 w-5/6 rounded-[6px]" />
                        <Skeleton className="h-8 w-4/6 rounded-[6px]" />
                      </div>
                    ) : (
                      <>
                        {detectedAuthority && (
                          <div className="p-2.5 rounded-[8px] bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 flex items-center gap-2">
                            <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
                            <span>Bylaws: {detectedAuthority} - setbacks will be checked</span>
                          </div>
                        )}

                        <div className="space-y-2">
                          {liveChips.map((chip) => {
                            const isEditing = activeChipInput === chip.id;
                            const badgeStyle =
                              chip.status === 'found'
                                ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-300'
                                : chip.status === 'conflict'
                                ? 'bg-red-500/10 border-red-500/30 text-danger'
                                : 'bg-amber-500/10 border-amber-500/30 text-amber-300';

                            const conflictLabel =
                              chip.status === 'conflict' && /coverage|ground floor/i.test(chip.reason || '')
                                ? 'Too much on the ground floor'
                                : 'Conflict detected';

                            return (
                              <div
                                key={chip.id}
                                className={`p-2.5 rounded-[8px] border ${badgeStyle} space-y-1.5`}
                              >
                                <div className="flex items-center justify-between gap-2">
                                  <div className="flex items-center gap-1.5 min-w-0">
                                    {chip.status === 'found' ? (
                                      <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
                                    ) : chip.status === 'conflict' ? (
                                      <XCircle className="h-3.5 w-3.5 shrink-0" />
                                    ) : (
                                      <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                                    )}
                                    <span className="font-semibold">{chip.label}:</span>
                                    <span className="min-w-0 break-words">
                                      {chip.status === 'found'
                                        ? chip.value
                                        : chip.status === 'conflict'
                                        ? conflictLabel
                                        : 'Missing'}
                                    </span>
                                  </div>
                                  {chip.status === 'missing' && (
                                    <button
                                      type="button"
                                      onClick={() => {
                                        setActiveChipInput(isEditing ? null : chip.id);
                                        setChipInputValue('');
                                      }}
                                      className="inline-flex items-center gap-0.5 text-[11px] font-semibold underline shrink-0 cursor-pointer"
                                    >
                                      <Plus className="h-3 w-3" /> add it
                                    </button>
                                  )}
                                </div>
                                {chip.status === 'conflict' && chip.reason && (
                                  <p className="text-[11px] opacity-90 leading-snug break-words">
                                    {chip.reason}
                                  </p>
                                )}

                                {isEditing && (
                                  <form
                                    onSubmit={(e) => {
                                      e.preventDefault();
                                      appendPhraseToPrompt(chipInputValue);
                                    }}
                                    className="flex items-center gap-1.5 pt-1"
                                  >
                                    <input
                                      type="text"
                                      value={chipInputValue}
                                      onChange={(e) => setChipInputValue(e.target.value)}
                                      placeholder={chip.placeholder}
                                      autoFocus
                                      className="flex-1 rounded-[6px] border border-[var(--border)] bg-[var(--surface-1)] px-2.5 py-1 text-xs text-[var(--ink)] placeholder:text-[var(--muted-2)] focus:outline-none focus:ring-1 focus:ring-[var(--accent)]"
                                    />
                                    <Button type="submit" variant="secondary" size="sm">
                                      Add
                                    </Button>
                                  </form>
                                )}
                              </div>
                            );
                          })}
                        </div>
                      </>
                    )}
                  </div>
                )}
              </Card>
            </div>
          ) : (
            <div className="space-y-4">
              <div
                role="tablist"
                aria-label="Design input method"
                className="grid grid-cols-3 p-1 rounded-[10px] bg-[var(--surface-1)] border border-[var(--border)] gap-1 max-w-2xl"
              >
                {[
                  { id: 'prompt', label: 'Write brief', recommended: true },
                  { id: 'form', label: 'Guided form', recommended: false },
                  { id: 'interview', label: 'AI interview', recommended: false },
                ].map((tab) => (
                  <button
                    key={tab.id}
                    role="tab"
                    type="button"
                    aria-selected={method === tab.id}
                    onClick={() => setMethod(tab.id as InputMethod)}
                    className={`w-full px-3 py-2 rounded-[6px] text-xs font-semibold text-center inline-flex items-center justify-center gap-1.5 transition-colors cursor-pointer ${
                      method === tab.id
                        ? 'bg-[var(--surface-2)] text-[var(--ink)] border border-[var(--border)]'
                        : 'text-[var(--muted)] hover:text-[var(--ink)]'
                    }`}
                  >
                    <span>{tab.label}</span>
                    {tab.recommended && (
                      <span className="px-1.5 py-0.5 rounded-full text-[9px] font-bold uppercase tracking-wide bg-[var(--accent-soft)] text-[var(--accent)]">
                        Recommended
                      </span>
                    )}
                  </button>
                ))}
              </div>

              <div>
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  onClick={() => setShowPlotDropzone((v) => !v)}
                  leftIcon={<ImagePlus className="h-3.5 w-3.5" />}
                >
                  {showPlotDropzone ? 'Hide plot image' : 'Add plot image (optional)'}
                </Button>
              </div>

              {showPlotDropzone && (
                <PlotImageCard
                  methodLabel={method === 'form' ? 'Guided Form (Step 1)' : 'AI Interview'}
                  onAddToBrief={(details, briefSentence) => {
                    if (method === 'form') {
                      setAppliedPlotForForm({ details, seq: Date.now() });
                    } else if (briefSentence) {
                      setInterviewSeedMsg({ text: briefSentence, seq: Date.now() });
                    }
                  }}
                />
              )}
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
          layoutOptions={layoutOptions}
          selectedVariant={variantIndex}
          onSelectVariant={setVariantIndex}
          layoutOptionsLoading={layoutOptionsLoading}
          layoutOptionsError={layoutOptionsError}
          onRetryLayoutOptions={() => {
            layoutOptionsPromptRef.current = '';
            void fetchLayoutOptionsForPrompt(promptText);
          }}
          onAuthorityChange={(nextAuth) => {
            setAuthorityOverride(nextAuth);
            const updatedPrompt = `${trimInput(promptText)}, ${nextAuth} bylaws`;
            setPromptText(updatedPrompt);
            layoutOptionsPromptRef.current = '';
            void runBriefRead(updatedPrompt);
            void fetchLayoutOptionsForPrompt(updatedPrompt);
          }}
        />
      )}

      {/* STAGE 3: REFRESH-SAFE GENERATION PROGRESS */}
      {stage === 'generating' && (
        <GenerationProgressCard
          activeStageIndex={jobStageIndex}
          jobStage={jobStage}
          jobProgress={jobProgress}
          queuePosition={queuePosition}
          elapsedText={formatElapsed(elapsedSeconds)}
        />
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
            <Card padding="lg" className="border-[var(--edge-warning)] bg-[var(--tint-warning)] space-y-4">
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
                    <div className="space-y-2">
                      <p className="text-xs text-[var(--muted)]">
                        No option fits automatically. Please adjust your brief below.
                      </p>
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => {
                          setStage('input');
                          setMethod('prompt');
                          window.setTimeout(() => {
                            const el = document.getElementById('design-prompt-input') as HTMLTextAreaElement | null;
                            if (el) {
                              el.scrollIntoView({ behavior: 'smooth', block: 'center' });
                              el.focus();
                              const m = el.value.match(/\b\d+\s*(?:marla|kanal|x\d+)\b/i);
                              if (m && typeof m.index === 'number') {
                                el.setSelectionRange(m.index, m.index + m[0].length);
                              }
                            }
                          }, 50);
                        }}
                      >
                        Edit brief
                      </Button>
                    </div>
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
                          {designResult.concept && (
                            <Badge tone="ink" data-testid="result-concept-badge">
                              {formatConceptLabel(designResult.concept)}
                            </Badge>
                          )}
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

                    {!isReadOnly && (layoutOptionsLoading || layoutOptions.length > 0 || layoutOptionsError) && (() => {
                      const activeConceptId =
                        typeof designResult.concept === 'string'
                          ? designResult.concept
                          : designResult.concept?.id;
                      const matchedByConcept = activeConceptId
                        ? layoutOptions.find((o) => {
                            const oId = typeof o.concept === 'string' ? o.concept : o.concept?.id;
                            return oId === activeConceptId;
                          })
                        : undefined;
                      const activeVariant = matchedByConcept
                        ? matchedByConcept.variant_index
                        : typeof designResult.variant_index === 'number'
                          ? designResult.variant_index
                          : variantIndex;
                      return (
                        <div className="space-y-2">
                          <LayoutOptionsPicker
                            compact
                            title="Layout concepts"
                            subtitle="Each card shows a distinct room arrangement labelled by type."
                            options={layoutOptions}
                            selectedVariant={activeVariant}
                            onSelectVariant={(idx) => {
                              if (idx !== activeVariant) {
                                handleApproveAndGenerate(idx);
                              }
                            }}
                            loading={layoutOptionsLoading}
                            error={layoutOptionsError}
                            onRetry={() => {
                              layoutOptionsPromptRef.current = '';
                              void fetchLayoutOptionsForPrompt(
                                (designResult?.brief || designResult?.prompt || promptText || '').trim()
                              );
                            }}
                            disabled={refineBusy}
                          />
                          {allConceptsShown ? (
                            <p className="text-[11px] text-ink-500">
                              All 4 layout concepts have been shown (Classic, Front courtyard, Rear courtyard, Twin courtyard).
                            </p>
                          ) : (
                            <button
                              type="button"
                              disabled={layoutOptionsLoading || refineBusy}
                              onClick={() => {
                                const active = (designResult?.brief || designResult?.prompt || promptText || '').trim();
                                void fetchLayoutOptionsForPrompt(active, undefined, {
                                  excludeConcepts: shownConceptsRef.current,
                                  append: true,
                                  maxOptions: 3,
                                });
                              }}
                              className="text-xs font-medium text-accent hover:underline cursor-pointer disabled:opacity-50"
                            >
                              Show more layout concepts
                            </button>
                          )}
                        </div>
                      );
                    })()}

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
                      if (!allConceptsShown && shownConceptsRef.current.length > 0) {
                        const active = (designResult?.brief || designResult?.prompt || promptText || '').trim();
                        void fetchLayoutOptionsForPrompt(active, undefined, {
                          excludeConcepts: shownConceptsRef.current,
                          append: true,
                          maxOptions: 3,
                        });
                      }
                    }}
                    busy={refineBusy}
                    onConfirm={async () => {
                      const prevVer = designResult.version || 1;
                      const active = (designResult?.brief || designResult?.prompt || promptText || '').trim();
                      if (!allConceptsShown && shownConceptsRef.current.length > 0) {
                        void fetchLayoutOptionsForPrompt(active, undefined, {
                          excludeConcepts: shownConceptsRef.current,
                          append: true,
                          maxOptions: 3,
                        });
                      }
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
