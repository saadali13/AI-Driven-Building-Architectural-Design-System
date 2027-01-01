import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowLeft, Download, History, ChevronDown, Share2, RotateCcw, Wand2, MoreHorizontal, FolderKanban } from 'lucide-react';
import { Badge, Button } from '../design-system';
import { apiService } from '../services/apiService';
import { getProjectId, getProjectTitle } from '../features/homeowner/projectHelpers';
import { useAuth } from '../auth/useAuth';

/** Where "back" goes from a design: each role returns to its own list (a homeowner-only page would show 403). */
export function workspaceBackLink(role?: string): { to: string; label: string } {
  if (role === 'architect') return { to: '/app/architect/reviews', label: 'Client Designs' };
  if (role === 'contractor' || role === 'provider') return { to: `/app/${role}/projects`, label: 'Client Designs' };
  if (role === 'admin') return { to: '/admin/projects', label: 'Projects' };
  return { to: '/app/homeowner/projects', label: 'Projects' };
}

export interface WorkspaceVersionEntry {
  version: number;
  label: string;
  design?: any;
}

interface WorkspaceLayoutProps {
  projectId: string;
  projectTitle: string;
  activeTab?: string;
  status?: string;
  version: number;
  versions: WorkspaceVersionEntry[];
  onSelectVersion: (version: number) => void;
  onExport: (format: 'png' | 'pdf' | 'svg' | 'dxf' | 'obj' | 'blend') => void;
  exportingFormat?: string | null;
  sideElevationUrl?: string;
  readOnly?: boolean;
  onShare?: () => void;
  onRefine?: () => void;
  onNewVariation?: () => void;
  refineBusy?: boolean;
  children: React.ReactNode;
}

const EXPORT_FORMATS: Array<{ id: 'png' | 'pdf' | 'svg' | 'dxf' | 'obj' | 'blend'; label: string }> = [
  { id: 'pdf', label: 'Drawing set (PDF)' },
  { id: 'png', label: 'Plan sheet (PNG)' },
  { id: 'svg', label: 'Vector plans (SVG)' },
  { id: 'dxf', label: 'AutoCAD plans + front elevation (DXF)' },
  { id: 'obj', label: '3D model (OBJ, zip)' },
  { id: 'blend', label: '3D model for Blender (zip)' },
];

export const WorkspaceLayout: React.FC<WorkspaceLayoutProps> = ({
  projectId,
  projectTitle,
  activeTab = '2d',
  status,
  version,
  versions,
  onSelectVersion,
  onExport,
  exportingFormat,
  sideElevationUrl,
  readOnly = false,
  onShare,
  onRefine,
  onNewVariation,
  refineBusy = false,
  children,
}) => {
  const navigate = useNavigate();
  const { user, plan } = useAuth();
  // free plan: the PDF carries a preview band and DXF needs a paid plan (the server decides; this only labels it)
  const exportFormats = EXPORT_FORMATS.map((f) =>
    plan && !plan.features.clean_pdf && f.id === 'pdf'
      ? { ...f, label: 'Drawing set (PDF, free plan preview)' }
      : plan && !plan.features.dxf && f.id === 'dxf'
      ? { ...f, label: 'AutoCAD plans (DXF) - paid plans' }
      : f,
  );
  const back = workspaceBackLink(user?.role);
  const isHomeowner = back.to === '/app/homeowner/projects';
  const [exportOpen, setExportOpen] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [switchOpen, setSwitchOpen] = useState(false);
  const [recentProjects, setRecentProjects] = useState<Array<{ id: string; title: string }>>([]);

  useEffect(() => {
    let alive = true;
    if (!isHomeowner) return; // reviewers switch between client designs on their own list, not their own projects
    apiService
      .getProjects()
      .then((list) => {
        if (!alive || !Array.isArray(list)) return;
        const mapped = list.slice(0, 10).map((p) => ({
          id: getProjectId(p),
          title: getProjectTitle(p),
        }));
        setRecentProjects(mapped.filter((m) => m.id));
      })
      .catch(() => {});
    return () => {
      alive = false;
    };
  }, [projectId, isHomeowner]);

  return (
    <div className="min-h-screen flex flex-col bg-paper text-ink-900 overflow-x-hidden">
      {/* Full-Screen Workspace Top Bar */}
      <header className="sticky top-0 z-40 h-14 bg-ink-900 text-white px-3 sm:px-6 flex items-center justify-between gap-2 sm:gap-3 border-b border-ink-700">
        <div className="flex items-center gap-2 sm:gap-3 min-w-0 flex-1">
          <Link
            to={back.to}
            aria-label={`Back to ${back.label}`}
            className="inline-flex items-center gap-1.5 text-xs text-slate-300 hover:text-white p-2 sm:px-2 sm:py-1 rounded hover:bg-white/10 shrink-0"
          >
            <ArrowLeft className="h-4 w-4" />
            <span className="hidden sm:inline">{back.label}</span>
          </Link>
          <div className="h-4 w-px bg-white/15 hidden sm:block" />
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-2 min-w-0">
              <h1 className="text-xs sm:text-sm font-bold truncate">{projectTitle}</h1>
              <Badge tone="ink" className="hidden sm:inline-flex bg-accent text-white border-accent shrink-0">
                Version {version}
              </Badge>
              {status && (
                <Badge tone={status === 'PASS' ? 'success' : 'warning'} className="hidden md:inline-flex shrink-0">
                  {status === 'PASS' ? 'Design ready' : status}
                </Badge>
              )}
            </div>
            <p className="text-[10px] font-mono text-slate-400 truncate hidden sm:block">{projectId}</p>
          </div>
          {recentProjects.length > 0 && (
            <div className="relative hidden md:block shrink-0">
              <button
                type="button"
                onClick={() => setSwitchOpen((v) => !v)}
                aria-expanded={switchOpen}
                className="inline-flex items-center gap-1.5 text-xs text-slate-200 hover:text-white bg-ink-700/80 border border-white/15 rounded-[6px] px-2.5 py-1 cursor-pointer"
              >
                <FolderKanban className="h-3.5 w-3.5 text-slate-300" />
                <span>Switch project</span>
                <ChevronDown className="h-3.5 w-3.5 text-slate-300" />
              </button>
              {switchOpen && (
                <div
                  role="menu"
                  className="absolute left-0 mt-1.5 w-64 bg-surface text-ink-900 border border-line rounded-[10px] shadow-lg py-1 z-50 text-xs"
                >
                  <p className="px-3 py-1 text-[10px] font-semibold uppercase tracking-wide text-slate-500">
                    Recent projects
                  </p>
                  {recentProjects.map((rp) => (
                    <button
                      key={rp.id}
                      type="button"
                      role="menuitem"
                      onClick={() => {
                        setSwitchOpen(false);
                        navigate(`/app/homeowner/workspace/${encodeURIComponent(rp.id)}?tab=${encodeURIComponent(activeTab)}`);
                      }}
                      className={`w-full text-left px-3 py-2 hover:bg-paper flex items-center justify-between gap-2 cursor-pointer ${
                        rp.id === projectId ? 'font-semibold text-accent bg-paper/60' : ''
                      }`}
                    >
                      <span className="truncate">{rp.title}</span>
                      {rp.id === projectId && <span className="text-[10px] font-mono shrink-0">Active</span>}
                    </button>
                  ))}
                  <div className="border-t border-line mt-1 pt-1">
                    <Link
                      to={back.to}
                      onClick={() => setSwitchOpen(false)}
                      className="block px-3 py-2 text-accent font-semibold hover:bg-paper"
                    >
                      All projects…
                    </Link>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Mobile "⋯" Menu */}
        <div className="relative xl:hidden shrink-0">
          <button
            type="button"
            onClick={() => setMobileMenuOpen((v) => !v)}
            aria-label="Workspace actions"
            aria-expanded={mobileMenuOpen}
            className="inline-flex items-center justify-center h-10 w-10 rounded-[6px] bg-ink-700/80 border border-white/15 text-white hover:bg-ink-700 cursor-pointer"
          >
            <MoreHorizontal className="h-5 w-5" />
          </button>
          {mobileMenuOpen && (
            <div
              role="menu"
              className="absolute right-0 mt-1.5 w-60 bg-surface text-ink-900 border border-line rounded-[10px] shadow-lg py-1.5 z-50 text-xs"
            >
              {!readOnly && onRefine && (
                <button
                  type="button"
                  role="menuitem"
                  disabled={refineBusy}
                  onClick={() => {
                    setMobileMenuOpen(false);
                    onRefine();
                  }}
                  className="w-full text-left px-3 py-2.5 hover:bg-paper flex items-center gap-2 font-semibold cursor-pointer"
                >
                  <Wand2 className="h-3.5 w-3.5 text-accent" />
                  <span>{refineBusy ? 'Updating…' : 'Refine design'}</span>
                </button>
              )}
              {!readOnly && onNewVariation && (
                <button
                  type="button"
                  role="menuitem"
                  disabled={refineBusy}
                  onClick={() => {
                    setMobileMenuOpen(false);
                    onNewVariation();
                  }}
                  className="w-full text-left px-3 py-2.5 hover:bg-paper flex items-center gap-2 cursor-pointer"
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  <span>New variation</span>
                </button>
              )}
              {!readOnly && onShare && (
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setMobileMenuOpen(false);
                    onShare();
                  }}
                  className="w-full text-left px-3 py-2.5 hover:bg-paper flex items-center gap-2 cursor-pointer"
                >
                  <Share2 className="h-3.5 w-3.5" />
                  <span>Share</span>
                </button>
              )}
              {versions.length > 0 && (
                <div className="px-3 py-2 border-t border-line space-y-1">
                  <label htmlFor="mobile-version-select" className="block text-[10px] font-semibold uppercase text-slate-500">
                    Version
                  </label>
                  <select
                    id="mobile-version-select"
                    value={version}
                    onChange={(e) => {
                      setMobileMenuOpen(false);
                      onSelectVersion(Number(e.target.value));
                    }}
                    className="w-full rounded border border-line bg-paper px-2 py-1.5 text-xs text-ink-900"
                  >
                    {versions.map((v) => (
                      <option key={v.version} value={v.version}>
                        {v.label}
                      </option>
                    ))}
                  </select>
                </div>
              )}
              <div className="border-t border-line pt-1">
                <p className="px-3 py-1 text-[10px] font-semibold uppercase text-slate-500">Export</p>
                {exportFormats.map((fmt) => (
                  <button
                    key={fmt.id}
                    type="button"
                    role="menuitem"
                    onClick={() => {
                      setMobileMenuOpen(false);
                      onExport(fmt.id);
                    }}
                    className="w-full text-left px-3 py-2 hover:bg-paper flex items-center justify-between cursor-pointer"
                  >
                    <span>{fmt.label}</span>
                    <span className="font-mono text-[10px] text-slate-500 uppercase">{fmt.id}</span>
                  </button>
                ))}
                {sideElevationUrl && (
                  <a
                    href={sideElevationUrl}
                    download={`side-elevation-${projectId || 'design'}.png`}
                    role="menuitem"
                    onClick={() => setMobileMenuOpen(false)}
                    className="w-full text-left px-3 py-2 hover:bg-paper flex items-center justify-between cursor-pointer"
                  >
                    <span>Side elevation (PNG)</span>
                    <span className="font-mono text-[10px] text-slate-500 uppercase">png</span>
                  </a>
                )}
              </div>
            </div>
          )}
        </div>

        {/* Desktop Actions */}
        <div className="hidden xl:flex items-center gap-2 shrink-0">
          {readOnly ? (
            <Badge tone="warning">Shared with you — view only</Badge>
          ) : (
            <>
              {onRefine && (
                <Button
                  variant="primary"
                  size="sm"
                  onClick={onRefine}
                  disabled={refineBusy}
                  leftIcon={<Wand2 className="h-3.5 w-3.5" />}
                >
                  {refineBusy ? 'Updating…' : 'Refine design'}
                </Button>
              )}
              {onNewVariation && (
                <Button
                  variant="secondary"
                  className="!text-white !border-white/25 hover:!bg-white/10"
                  size="sm"
                  onClick={onNewVariation}
                  disabled={refineBusy}
                  leftIcon={<RotateCcw className="h-3.5 w-3.5" />}
                >
                  New variation
                </Button>
              )}
              {onShare && (
                <Button
                  variant="secondary"
                  className="!text-white !border-white/25 hover:!bg-white/10"
                  size="sm"
                  onClick={onShare}
                  leftIcon={<Share2 className="h-3.5 w-3.5" />}
                >
                  Share
                </Button>
              )}
            </>
          )}
          {/* Version Switcher */}
          {versions.length > 0 && (
            <div className="flex items-center gap-1.5 bg-ink-700/80 border border-white/15 rounded-[6px] px-2 py-1">
              <History className="h-3.5 w-3.5 text-slate-300" />
              <select
                aria-label="Select design version"
                value={version}
                onChange={(e) => onSelectVersion(Number(e.target.value))}
                className="bg-transparent text-xs text-white focus:outline-none cursor-pointer"
              >
                {versions.map((v) => (
                  <option key={v.version} value={v.version} className="text-ink-900">
                    {v.label}
                  </option>
                ))}
              </select>
            </div>
          )}

          {/* Export Menu */}
          <div className="relative">
            <Button
              variant="accent"
              size="sm"
              loading={!!exportingFormat}
              onClick={() => setExportOpen(!exportOpen)}
              leftIcon={<Download className="h-3.5 w-3.5" />}
              rightIcon={<ChevronDown className="h-3.5 w-3.5" />}
            >
              Export
            </Button>
            {exportOpen && (
              <div
                role="menu"
                className="absolute right-0 mt-1.5 w-72 bg-surface text-ink-900 border border-line rounded-[10px] shadow-lg py-1 z-50 text-xs"
              >
                {exportFormats.map((fmt) => (
                  <button
                    key={fmt.id}
                    type="button"
                    role="menuitem"
                    onClick={() => {
                      setExportOpen(false);
                      onExport(fmt.id);
                    }}
                    className="w-full text-left px-3 py-2 hover:bg-paper flex items-center justify-between cursor-pointer"
                  >
                    <span>{fmt.label}</span>
                    <span className="font-mono text-[10px] text-slate-500 uppercase">{fmt.id}</span>
                  </button>
                ))}
                {sideElevationUrl && (
                  <a
                    href={sideElevationUrl}
                    download={`side-elevation-${projectId || 'design'}.png`}
                    role="menuitem"
                    onClick={() => setExportOpen(false)}
                    className="w-full text-left px-3 py-2 hover:bg-paper flex items-center justify-between cursor-pointer"
                  >
                    <span>Side elevation (PNG)</span>
                    <span className="font-mono text-[10px] text-slate-500 uppercase">png</span>
                  </a>
                )}
                <div className="px-3 py-2 border-t border-line bg-paper text-[10px] text-slate-500 leading-snug">
                  Before construction, a PCATP-registered architect and a structural engineer must check, complete and stamp these drawings.
                </div>
              </div>
            )}
          </div>
        </div>
      </header>

      {/* Main Full-Width Content */}
      <main className="flex-1 p-3 sm:px-4 sm:py-2.5 max-w-[1800px] w-full mx-auto">
        {children}
      </main>
    </div>
  );
};
