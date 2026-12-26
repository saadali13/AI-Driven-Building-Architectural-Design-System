import React, { useEffect, useState, lazy, Suspense } from 'react';
import { useParams, useSearchParams, Link } from 'react-router-dom';
import { WorkspaceLayout, WorkspaceVersionEntry } from '../../layouts/WorkspaceLayout';
import { Card, Badge, Button, EmptyState, Skeleton, useTheme } from '../../design-system';
import PillNav from '../../components/reactbits/PillNav/PillNav';
import { FloorPlan2DViewer } from './FloorPlan2DViewer';
import { ElevationWorkspacePanel } from './ElevationWorkspacePanel';
import { AiVisualisationCard } from './AiVisualisationCard';
import { BuilderRates } from '../../components/architectural/BuilderRates';
import DesignCostPanel from '../../components/architectural/DesignCostPanel';
import ArchitectReviewCard from './ArchitectReviewCard';
import RagTracePanel from '../../components/architectural/RagTracePanel';
import DesignAssistantPanel, {
  AssistantReply,
  DesignQuestion,
} from '../../components/architectural/DesignAssistantPanel';
import { apiService } from '../../services/apiService';
import { isUpgradeError } from '../../services/upgrade';
import { setLastProjectId } from '../homeowner/projectHelpers';
import { useAuth } from '../../auth/useAuth';
import { ShareProjectModal } from '../shared/ShareProjectModal';
import { WorkspaceBottomDrawer } from './WorkspaceBottomDrawer';
import { RefineDesignDrawer, NewVariationModal } from './RefineDesignDrawer';
import { BriefBanner } from './BriefBanner';
import { RulesAppliedPanel, type RulesAppliedReport } from './RulesAppliedPanel';
import { MessageSquare } from 'lucide-react';
import { ThreadPanel } from '../community/ThreadPanel';

const House3DViewer = lazy(() => import('../../components/architectural/House3DViewer'));

export type WorkspaceTabId = '2d' | 'elevation' | '3d' | 'cost' | 'rag' | 'assistant';

interface DesignWorkspacePageProps {
  initialTab?: WorkspaceTabId;
}

/** the brief a picked layout was planned for: the design's own brief and what the client asked to be different */
const withNote = (brief: string, note?: string) => (note ? `${brief.trim().replace(/[.\s]+$/, '')}. ${note}` : brief);

const SOURCE_LABELS: Record<string, string> = {
  generate: 'Original',
  edit_in_place: 'Edited',
  fix_error: 'Error fixed',
  site_choice: 'Your choice applied',
  alternative: 'New layout',
  regenerate_variant: 'New layout',
  refine_requirements: 'Requirements refined',
  redesign_with_change: 'Edited',
  front_change: 'Front changed',
};

function formatVersionLabel(v: { version?: number; source?: string }): string {
  const num = Number(v.version) || 1;
  const src = v.source ? SOURCE_LABELS[v.source] || 'Updated' : 'Saved';
  return `v${num} (${src})`;
}

export const DesignWorkspacePage: React.FC<DesignWorkspacePageProps> = ({
  initialTab = '2d',
}) => {
  const { projectId } = useParams<{ projectId?: string }>();
  const [searchParams, setSearchParams] = useSearchParams();
  const { user } = useAuth();
  const { resolved: themeMode } = useTheme();
  const isAdminReadOnly = searchParams.get('admin') === '1' && user?.role === 'admin';
  const queryTab = searchParams.get('tab') as WorkspaceTabId | null;
  const initialCommentsOpen = searchParams.get('comments') === '1';
  const queryVersionRaw = searchParams.get('version');
  const queryVersion = queryVersionRaw ? Number(queryVersionRaw) : undefined;
  const activeTab: WorkspaceTabId = queryTab || initialTab;
  const setActiveTab = (tab: WorkspaceTabId) => {
    setSearchParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        next.set('tab', tab);
        return next;
      },
      { replace: true }
    );
  };
  const [loading, setLoading] = useState<boolean>(true);
  const [versionLoading, setVersionLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const [rootProjectId, setRootProjectId] = useState<string>('');
  const [isSharedReadOnly, setIsSharedReadOnly] = useState<boolean>(false);
  const [shareInfo, setShareInfo] = useState<{
    owner: { id: number; name: string; role: string };
    share_message: string;
    conversation_id: string | number | null;
  } | null>(null);
  const [shareOpen, setShareOpen] = useState<boolean>(false);
  const [versions, setVersions] = useState<WorkspaceVersionEntry[]>([]);
  const [versionCache, setVersionCache] = useState<Record<number, any>>({});
  const [currentVersion, setCurrentVersion] = useState<number>(1);
  const [exportingFormat, setExportingFormat] = useState<string | null>(null);
  const [exportNotice, setExportNotice] = useState<string | null>(null);
  const [exportError, setExportError] = useState<string | null>(null);

  // Assistant state
  const [assistantBusy, setAssistantBusy] = useState(false);
  const [pendingQuestions, setPendingQuestions] = useState<DesignQuestion[] | null>(null);
  const [assistantReply, setAssistantReply] = useState<AssistantReply | null>(null);

  // Refine drawer & New variation modal state
  const [refineOpen, setRefineOpen] = useState(false);
  const [newVarOpen, setNewVarOpen] = useState(false);
  const [refineBusy, setRefineBusy] = useState(false);
  const [refineError, setRefineError] = useState<string | null>(null);
  const [refineQuestions, setRefineQuestions] = useState<DesignQuestion[] | null>(null);
  const [lastRefineText, setLastRefineText] = useState<string>('');
  const [refineToast, setRefineToast] = useState<{ message: string; undoVersion: number } | null>(null);
  const [rulesReport, setRulesReport] = useState<RulesAppliedReport | null>(null);

  const applyServerProject = (payload: any, targetId: string) => {
    const designObj = payload?.design ?? payload;
    const ver = Number(payload?.version ?? designObj?.version) || 1;
    const rootId = payload?.project?.project_id || designObj?.root_project_id || designObj?.project_id || targetId;
    setRootProjectId(rootId);
    setIsSharedReadOnly(Boolean(payload?.read_only || payload?.project?.read_only || designObj?.read_only));
    setShareInfo(payload?.share_info || null);
    setLastProjectId(rootId);
    const serverVersions: Array<{ version: number; source?: string }> = Array.isArray(payload?.versions)
      ? payload.versions
      : [{ version: ver, source: 'generate' }];
    setVersions(
      serverVersions.map((sv) => ({
        version: Number(sv.version),
        label: formatVersionLabel(sv),
      }))
    );
    setVersionCache((prev) => ({ ...prev, [ver]: designObj }));
    setCurrentVersion(ver);
  };

  useEffect(() => {
    let alive = true;
    const loadDesign = async () => {
      setLoading(true);
      setError(null);
      try {
        let targetId = projectId;
        if (!targetId) {
          const projects = await apiService.getProjects();
          const first = Array.isArray(projects) ? projects[0] : null;
          targetId = first?.project_id || first?.id;
        }
        if (!targetId) {
          if (alive) {
            setVersions([]);
            setVersionCache({});
          }
          return;
        }
        const payload = await apiService.getProject(
          targetId,
          Number.isFinite(queryVersion) ? queryVersion : undefined
        );
        if (!alive) return;
        applyServerProject(payload, targetId);
      } catch (e: any) {
        if (alive) setError(e?.message || 'Failed to load workspace project.');
      } finally {
        if (alive) setLoading(false);
      }
    };
    loadDesign();
    return () => {
      alive = false;
    };
  }, [projectId, queryVersion]);

  const design = versionCache[currentVersion];

  useEffect(() => {
    const pid = design?.project_id || projectId;
    if (!pid) return;
    if (design?.rules_applied) {
      setRulesReport(design.rules_applied);
      return;
    }
    let alive = true;
    apiService
      .getDesignRules(pid)
      .then((res) => {
        if (alive && res?.rules) setRulesReport(res.rules);
      })
      .catch(() => {
        if (alive) setRulesReport(null);
      });
    return () => {
      alive = false;
    };
  }, [design, projectId]);

  const handleSelectVersion = async (targetVer: number) => {
    if (versionCache[targetVer]) {
      setCurrentVersion(targetVer);
      return;
    }
    const targetId = rootProjectId || projectId;
    if (!targetId) return;
    setVersionLoading(true);
    setError(null);
    try {
      const payload = await apiService.getProject(targetId, targetVer);
      const designObj = payload?.design ?? payload;
      setVersionCache((prev) => ({ ...prev, [targetVer]: designObj }));
      setCurrentVersion(targetVer);
    } catch (e: any) {
      setError(e?.message || `Could not load version ${targetVer}.`);
    } finally {
      setVersionLoading(false);
    }
  };

  const refreshFromServerAfterEdit = async (nextDesign: any, fallbackSource: string) => {
    const targetId = nextDesign?.root_project_id || rootProjectId || nextDesign?.project_id || projectId || '';
    const nextVer = Number(nextDesign?.version) || currentVersion + 1;
    setVersionCache((prev) => ({ ...prev, [nextVer]: nextDesign }));
    setCurrentVersion(nextVer);
    if (targetId) {
      try {
        const latest = await apiService.getProject(targetId);
        applyServerProject(latest, targetId);
        return;
      } catch {
        // Fallback to appending locally if getProject fails
      }
    }
    setVersions((prev) => {
      const withoutDup = prev.filter((v) => v.version !== nextVer);
      return [...withoutDup, { version: nextVer, label: `v${nextVer} (${fallbackSource})` }];
    });
  };

  const handleAssistantSend = async (text: string) => {
    if (!design) return;
    setAssistantBusy(true);
    setAssistantReply(null);
    try {
      const res = await apiService.regenerateWithImprovement({
        plan_id: design.project_id || projectId || '',
        improvement_text: text,
        base_version: currentVersion,
        mode: 'EDIT_CURRENT',
        prompt: design.brief || design.prompt,
      });

      if (res?.status === 'NEEDS_USER_CHOICE' && Array.isArray(res?.questions)) {
        setPendingQuestions(res.questions);
        return;
      }
      if (res?.change_applied === false) {
        setPendingQuestions(null);
        setAssistantReply({
          kind: res?.status === 'INFO' ? 'info' : 'not_applied',
          text: String(res?.assistant_message || res?.error || 'Change not applied.'),
        });
        return;
      }

      setPendingQuestions(null);
      setAssistantReply({
        kind: 'applied',
        text: String(res?.assistant_message || 'Design updated.'),
      });
      await refreshFromServerAfterEdit(res, 'Edited');
    } catch (e: any) {
      setAssistantReply({
        kind: 'not_applied',
        text: e?.message || 'Could not apply change.',
      });
    } finally {
      setAssistantBusy(false);
    }
  };

  const handleAssistantChoice = async (questionId: string, optionId: string, label: string) => {
    if (!design) return;
    setAssistantBusy(true);
    try {
      const res = await apiService.regenerateWithImprovement({
        plan_id: design.project_id || projectId || '',
        improvement_text: '',
        choice: { question_id: questionId, option_id: optionId },
        base_version: currentVersion,
        mode: 'EDIT_CURRENT',
        prompt: design.brief || design.prompt,
      });
      setPendingQuestions(null);
      setAssistantReply({ kind: 'applied', text: `Applied option: ${label}` });
      await refreshFromServerAfterEdit(res, 'Your choice applied');
    } catch (e: any) {
      setAssistantReply({ kind: 'not_applied', text: e?.message || 'Could not apply option.' });
    } finally {
      setAssistantBusy(false);
    }
  };

  const handleRegenerateLayout = async () => {
    if (!design) return;
    setAssistantBusy(true);
    setAssistantReply(null);
    try {
      const res = await apiService.regenerateWithImprovement({
        plan_id: design.project_id || projectId || '',
        improvement_text: '',
        base_version: currentVersion,
        mode: 'REGENERATE_COMPLETE',
        prompt: design.brief || design.prompt,
      });
      setPendingQuestions(null);
      setAssistantReply({ kind: 'applied', text: 'Generated new layout variation.' });
      await refreshFromServerAfterEdit(res, 'New layout');
    } catch (e: any) {
      setAssistantReply({ kind: 'not_applied', text: e?.message || 'Regeneration failed.' });
    } finally {
      setAssistantBusy(false);
    }
  };

  const handleRefineSubmit = async (text: string) => {
    if (!design) return;
    const prevVer = currentVersion;
    setLastRefineText(text);
    setRefineBusy(true);
    setRefineError(null);
    setExportError(null);
    try {
      const res = await apiService.regenerateWithImprovement({
        plan_id: design.project_id || projectId || '',
        improvement_text: text,
        base_version: prevVer,
        mode: 'EDIT_CURRENT',
        prompt: design.brief || design.prompt,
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
      setRefineError(null);
      await refreshFromServerAfterEdit(res, 'Edited');
      const nextVer = Number(res?.version) || prevVer + 1;
      const summary = String(res?.summary || res?.assistant_message || text || 'Design updated');
      setRefineOpen(false);
      setRefineToast({ message: `Version ${nextVer} created — ${summary}`, undoVersion: prevVer });
    } catch (e: any) {
      setRefineError(e?.message || 'Could not apply change.');
    } finally {
      setRefineBusy(false);
    }
  };

  const handleRefineChoice = async (questionId: string, optionId: string, label: string) => {
    if (!design) return;
    const prevVer = currentVersion;
    setRefineBusy(true);
    setRefineError(null);
    try {
      const res = await apiService.regenerateWithImprovement({
        plan_id: design.project_id || projectId || '',
        improvement_text: lastRefineText,
        choice: { question_id: questionId, option_id: optionId },
        base_version: prevVer,
        mode: 'EDIT_CURRENT',
        prompt: design.brief || design.prompt,
      });
      if (res?.change_applied === false) {
        setRefineQuestions(null);
        setRefineError(String(res?.assistant_message || res?.error || 'Could not apply option.'));
        return;
      }
      setRefineQuestions(null);
      await refreshFromServerAfterEdit(res, 'Your choice applied');
      const nextVer = Number(res?.version) || prevVer + 1;
      setRefineOpen(false);
      setRefineToast({ message: `Version ${nextVer} created — Applied: ${label}`, undoVersion: prevVer });
    } catch (e: any) {
      setRefineError(e?.message || 'Could not apply option.');
    } finally {
      setRefineBusy(false);
    }
  };

  const handleNewVariationConfirm = async (note?: string, layoutOptionId?: string) => {
    if (!design) return;
    const prevVer = currentVersion;
    setRefineBusy(true);
    setExportError(null);
    try {
      const res = await apiService.regenerateWithImprovement({
        plan_id: design.project_id || projectId || '',
        improvement_text: note || '',
        base_version: prevVer,
        mode: 'REGENERATE_COMPLETE',
        prompt: withNote(design.brief || design.prompt || '', layoutOptionId ? note : undefined),
        layout_option_id: layoutOptionId,
      });
      if (res?.change_applied === false) {
        setNewVarOpen(false);
        setExportError(String(res?.assistant_message || res?.error || 'Could not create new variation.'));
        return;
      }
      await refreshFromServerAfterEdit(res, 'New layout');
      const nextVer = Number(res?.version) || prevVer + 1;
      const summary = String(res?.summary || res?.assistant_message || 'New layout variation generated');
      setNewVarOpen(false);
      setRefineToast({ message: `Version ${nextVer} created — ${summary}`, undoVersion: prevVer });
    } catch (e: any) {
      setNewVarOpen(false);
      setExportError(e?.message || 'Could not create new variation.');
    } finally {
      setRefineBusy(false);
    }
  };

  const handleExport = async (format: 'png' | 'pdf' | 'svg' | 'dxf' | 'obj' | 'blend') => {
    if (!design) return;
    setExportingFormat(format);
    setExportNotice(null);
    setExportError(null);
    try {
      // every export is built on the server from the saved design; only its id is sent
      const exportBody = { project_id: design.project_id || projectId };
      const { blob, filename } = await apiService.exportFile(format, exportBody);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      setExportNotice(`Exported ${filename} (${blob.size.toLocaleString()} bytes)`);
    } catch (e: any) {
      if (isUpgradeError(e)) return;          // the upgrade dialog explains it
      setExportError(e?.message || `Export failed for ${format.toUpperCase()}`);
    } finally {
      setExportingFormat(null);
    }
  };

  if (loading) {
    return (
      <div className="p-8 max-w-6xl mx-auto space-y-4">
        <Skeleton className="h-12 w-full" />
        <Skeleton className="h-[480px] w-full" />
      </div>
    );
  }

  if (error || !design) {
    return (
      <div className="min-h-screen bg-paper flex items-center justify-center p-6">
        <Card padding="lg" className="max-w-md w-full">
          <EmptyState
            title={error ? 'Could not open workspace' : 'No design loaded yet'}
            description={
              error ||
              'Generate a design from New Design or select a saved project in My Projects first.'
            }
            action={
              <Link to="/app/homeowner/new-design">
                <Button variant="primary" size="sm">Create New Design</Button>
              </Link>
            }
          />
        </Card>
      </div>
    );
  }

  const title =
    design.title ||
    design.name ||
    (design.plot?.width_ft
      ? `${design.plot.width_ft}${design.plot.length_ft ? `×${design.plot.length_ft}` : ' ft wide'} ${design.style || 'Residence'}`
      : 'Architectural Workspace');

  const isReadOnly = isAdminReadOnly || isSharedReadOnly;
  const assumedNotice =
    Array.isArray(design.notices) &&
    design.notices.find((n: string) => /authority assumed/i.test(String(n)));
  // the checked design's own bylaw report is the source of truth (the engine's first guess can differ)
  const rawAuthority =
    rulesReport?.authority_name ||
    design.rules_applied?.authority_name ||
    design.authority_name ||
    rulesReport?.authority ||
    design.site_plan?.bylaw?.authority ||
    design.authority ||
    design.bylaws_authority ||
    '';
  const authorityText = rawAuthority
    ? assumedNotice && !/assumed/i.test(String(rawAuthority))
      ? `${rawAuthority} (assumed)`
      : String(rawAuthority)
    : assumedNotice || 'LDA (assumed)';

  return (
    <WorkspaceLayout
      projectId={rootProjectId || design.project_id || projectId || 'active'}
      projectTitle={title}
      activeTab={activeTab}
      status={design.status}
      version={currentVersion}
      versions={versions}
      onSelectVersion={handleSelectVersion}
      onExport={handleExport}
      exportingFormat={exportingFormat}
      sideElevationUrl={design.images?.elevation_side || undefined}
      readOnly={isReadOnly}
      onShare={() => setShareOpen(true)}
      onRefine={() => {
        setRefineError(null);
        setRefineOpen(true);
      }}
      onNewVariation={() => setNewVarOpen(true)}
      refineBusy={refineBusy || assistantBusy}
    >
      <div className="space-y-3">
        {refineToast && (
          <div
            role="status"
            className="p-2.5 rounded-[6px] bg-emerald-50 border border-emerald-200 text-xs text-emerald-900 flex items-center justify-between gap-3"
          >
            <span>{refineToast.message}</span>
            <div className="flex items-center gap-3 shrink-0">
              <button
                type="button"
                onClick={() => {
                  const targetVer = refineToast.undoVersion;
                  setRefineToast(null);
                  handleSelectVersion(targetVer);
                }}
                className="font-semibold text-emerald-800 underline hover:no-underline cursor-pointer"
              >
                Undo / back to v{refineToast.undoVersion}
              </button>
              <button
                type="button"
                onClick={() => setRefineToast(null)}
                className="text-emerald-700 hover:text-emerald-900 cursor-pointer"
              >
                Dismiss
              </button>
            </div>
          </div>
        )}
        {isAdminReadOnly && (
          <div
            role="status"
            className="px-3 py-2 rounded-[8px] bg-ink-900 text-white text-xs font-medium flex items-center justify-between gap-2"
          >
            <span>Viewing as administrator — read-only</span>
            <Link to="/admin/projects" className="text-[var(--sand)] font-semibold hover:underline">
              Back to Project Monitoring
            </Link>
          </div>
        )}
        {!isAdminReadOnly && isSharedReadOnly && (
          <div
            role="status"
            className="px-3 py-2 rounded-[8px] bg-amber-50 border border-amber-200 text-ink-900 text-xs font-medium flex items-center justify-between gap-2"
          >
            <span>Shared with you — view only. Editing, variations, and front changes are disabled.</span>
          </div>
        )}
        <BriefBanner brief={design.brief || design.prompt} latestRequest={design.change_request} version={currentVersion} />
        {versionLoading && (
          <div className="p-2 rounded-[6px] bg-paper border border-line text-xs text-slate-500">
            Loading version {currentVersion}...
          </div>
        )}
        {exportError && (
          <div role="alert" className="p-2.5 rounded-[6px] bg-red-50 border border-red-200 text-xs text-danger flex items-center justify-between">
            <span>{exportError}</span>
            <button type="button" onClick={() => setExportError(null)} className="text-danger underline">
              Dismiss
            </button>
          </div>
        )}
        {exportNotice && (
          <div className="p-2.5 rounded-[6px] bg-emerald-50 border border-emerald-200 text-xs text-success flex items-center justify-between">
            <span>{exportNotice}</span>
            <button type="button" onClick={() => setExportNotice(null)} className="text-success underline">
              Dismiss
            </button>
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-2 min-w-0">
          <div className="min-w-0 w-full 2xl:w-auto 2xl:flex-1 relative">
            <PillNav
              items={[
                { label: '2D Floor Plan', href: '#2d' },
                { label: 'Front Elevation', href: '#elevation' },
                { label: '3D Model & Walk', href: '#3d' },
                { label: 'Cost & BOQ (PKR)', href: '#cost' },
                { label: 'How This Design Was Made', href: '#rag' },
                ...(!isReadOnly ? [{ label: 'AI Design Assistant', href: '#assistant' }] : []),
              ]}
              activeHref={`#${activeTab}`}
              onItemClick={(item, _idx, e) => {
                e.preventDefault();
                setActiveTab(String(item.href).slice(1) as WorkspaceTabId);
              }}
              layout="joined"
              itemStyle="plain"
              hoverEffect="glide"
              indicator="pill"
              highlightColor="#C2E76B"
              collapse="auto"
              theme={themeMode === 'light' ? 'light' : 'dark'}
              aria-label="Workspace sections"
            />
          </div>
          <div className="hidden md:flex items-center gap-2 shrink-0">
            <span title={String(authorityText)}>
              <Badge tone="neutral">
                Authority: {String(authorityText).replace(/^Authority assumed as\s*/i, '').slice(0, 28)}
              </Badge>
            </span>
            {rulesReport && rulesReport.items?.length > 0 && (() => {
              const verifiedN = rulesReport.items.filter((i) => i.verified || i.status === 'verified').length;
              return (
                <button
                  type="button"
                  onClick={() => setActiveTab('rag')}
                  className="px-2.5 py-1 rounded-full text-[11px] font-semibold bg-[#1B2127] text-[#C2E76B] border border-[#C2E76B]/35 hover:bg-[#262E36] cursor-pointer"
                  title="Open Rules applied in How This Design Was Made"
                >
                  {rulesReport.authority_name || rulesReport.authority || 'Bylaw'} rules - {verifiedN} of {rulesReport.items.length} verified
                </button>
              );
            })()}
            <Badge tone="neutral">Version {currentVersion}</Badge>
          </div>
        </div>

        {activeTab === '2d' && (
          <FloorPlan2DViewer
            design={design}
            version={currentVersion}
            projectId={rootProjectId || design.project_id || projectId}
            readOnly={isReadOnly}
            onSwitchTo3D={() => setActiveTab('3d')}
            updatingOverlay={refineBusy || assistantBusy}
            initialCommentsOpen={initialCommentsOpen}
          />
        )}

        {activeTab === 'elevation' && (
          <ElevationWorkspacePanel
            design={design}
            version={currentVersion}
            readOnly={isReadOnly}
            onFrontApplied={(next) => refreshFromServerAfterEdit(next, 'front style')}
            onElevationUpdated={(nextImages) => {
              setVersionCache((prev) => ({
                ...prev,
                [currentVersion]: { ...prev[currentVersion], images: nextImages },
              }));
            }}
          />
        )}

        {activeTab === '3d' && (
          <Card padding="lg" className="space-y-4">
            <div className="flex items-center justify-between border-b border-line pb-3">
              <h2 className="text-sm font-bold text-ink-900">3D Model &amp; Walkthrough</h2>
              <Badge tone="ink">Version {currentVersion}</Badge>
            </div>
            {design.scene3d_url ? (
              <Suspense fallback={<Skeleton className="h-[500px] w-full" />}>
                <House3DViewer sceneUrl={design.scene3d_url} brief={design.brief || design.prompt} />
              </Suspense>
            ) : (
              <p className="text-xs text-slate-500">
                No <code className="font-mono">scene3d_url</code> returned for this version.
              </p>
            )}
            <AiVisualisationCard projectId={design.root_project_id || design.project_id || ''} kind="3d" />
          </Card>
        )}

        {activeTab === 'cost' && (
          <Card padding="lg" className="space-y-4">
            <div className="flex items-center justify-between border-b border-line pb-3">
              <h2 className="text-sm font-bold text-ink-900">Construction Cost &amp; BOQ (PKR)</h2>
              <Badge tone="ink">Version {currentVersion}</Badge>
            </div>
            <ArchitectReviewCard rootId={rootProjectId || design.root_project_id || ''} version={currentVersion} readOnly={isReadOnly} />
            {design.design_cost ? (
              <>
              <BuilderRates
                city={design.design_cost.city || 'Lahore'}
                sqft={Number(design.design_cost.summary?.covered_sqft || 0)}
                marla={Number(design.plot_width) * Number(design.plot_length) > 0 ? Math.round((Number(design.plot_width) * Number(design.plot_length)) / 22.5) / 10 : undefined}
                tier={design.design_cost.tier}
              />
              <DesignCostPanel cost={design.design_cost} />
              </>
            ) : (
              <p className="text-xs text-slate-500">No <code className="font-mono">design_cost</code> payload available.</p>
            )}
          </Card>
        )}

        {activeTab === 'rag' && (
          <div className="space-y-4">
            <Card padding="lg" className="space-y-4">
              <RulesAppliedPanel
                projectId={design.project_id || projectId}
                initialReport={rulesReport}
                isAdmin={user?.role === 'admin'}
                onLoaded={setRulesReport}
              />
            </Card>
            <Card padding="lg" className="space-y-4">
              <div className="flex items-center justify-between border-b border-line pb-3">
                <h2 className="text-sm font-bold text-ink-900">How This Design Was Made</h2>
                <Badge tone="ink">Version {currentVersion}</Badge>
              </div>
              {design.layout_intent ? (
                <RagTracePanel
                  intent={design.layout_intent}
                  context={design.rag_context}
                  llmRag={design.llm_rag}
                />
              ) : (
                <p className="text-xs text-slate-500">No RAG trace (<code className="font-mono">layout_intent</code>) recorded for this saved item.</p>
              )}
            </Card>
          </div>
        )}

        {!isReadOnly && activeTab === 'assistant' && (
          <div className="space-y-4">
            <DesignAssistantPanel
              busy={assistantBusy}
              version={currentVersion}
              questions={pendingQuestions}
              reply={assistantReply}
              onSend={handleAssistantSend}
              onChoose={handleAssistantChoice}
              onRegenerate={handleRegenerateLayout}
              onDismissQuestions={() => setPendingQuestions(null)}
            />
          </div>
        )}

        {isSharedReadOnly && !isAdminReadOnly && shareInfo?.owner && (
          <Card padding="md" className="rounded-[12px] bg-white space-y-3 border border-[var(--border)]">
            <div className="flex items-center justify-between gap-2 border-b border-line pb-2.5">
              <div className="flex items-center gap-2 min-w-0">
                <MessageSquare className="h-4 w-4 text-[var(--primary)] shrink-0" aria-hidden="true" />
                <h2 className="text-sm font-bold text-ink-900 truncate">
                  Message {shareInfo.owner.name || 'Homeowner'}
                </h2>
              </div>
              <Badge tone="neutral">Client thread</Badge>
            </div>
            {shareInfo.share_message && (
              <div className="rounded-lg bg-amber-50/70 border border-amber-200 px-3 py-2 text-xs text-ink-900">
                <span className="font-semibold">Homeowner&apos;s note:</span> {shareInfo.share_message}
              </div>
            )}
            <ThreadPanel
              conversationId={shareInfo.conversation_id}
              projectId={rootProjectId || design.project_id || projectId}
              peerName={shareInfo.owner.name || 'Homeowner'}
              allowDesignAttach={false}
              compact
              placeholder={`Reply to ${shareInfo.owner.name || 'the homeowner'} about this design…`}
              onConversationCreated={(cid) =>
                setShareInfo((prev) => (prev ? { ...prev, conversation_id: cid } : prev))
              }
            />
          </Card>
        )}
      </div>

      <WorkspaceBottomDrawer
        design={design}
        authorityText={String(authorityText).replace(/^Authority assumed as\s*/i, '')}
        onOpenCostTab={() => setActiveTab('cost')}
      />

      <ShareProjectModal
        open={shareOpen}
        onClose={() => setShareOpen(false)}
        projectId={rootProjectId || design.project_id || projectId || ''}
        projectTitle={title}
      />

      <RefineDesignDrawer
        open={refineOpen}
        onClose={() => setRefineOpen(false)}
        currentVersion={currentVersion}
        projectId={rootProjectId || design.project_id || projectId || ''}
        onOpenVariation={() => {
          setRefineOpen(false);
          setNewVarOpen(true);
        }}
        busy={refineBusy || assistantBusy}
        error={refineError}
        questions={refineQuestions}
        onSubmit={handleRefineSubmit}
        onAnswerChoice={handleRefineChoice}
        brief={design.brief || design.prompt}
      />

      <NewVariationModal
        open={newVarOpen}
        onClose={() => setNewVarOpen(false)}
        projectId={rootProjectId || design.project_id || projectId || ''}
        currentVersion={currentVersion}
        onOpenRefine={() => {
          setNewVarOpen(false);
          setRefineError(null);
          setRefineOpen(true);
        }}
        busy={refineBusy || assistantBusy}
        onConfirm={handleNewVariationConfirm}
        brief={design.brief || design.prompt}
      />
    </WorkspaceLayout>
  );
};
