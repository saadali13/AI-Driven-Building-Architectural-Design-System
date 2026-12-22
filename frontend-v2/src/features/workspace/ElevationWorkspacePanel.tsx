import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import { Check, Layers, RefreshCw, Sparkles, ZoomIn, ZoomOut, RotateCcw } from 'lucide-react';
import { TransformWrapper, TransformComponent } from 'react-zoom-pan-pinch';
import { Card, Badge, Button, Skeleton } from '../../design-system';
import { apiService } from '../../services/apiService';
import { AiVisualisationCard } from './AiVisualisationCard';

/**
 * Front elevation + front style picker.
 * Backend: GET /api/fronts?project_id=..  -> 20 styles drawn on THIS house (one thumbnail each)
 *          GET /api/fronts?project_id=..&style=<key> -> that style's 5 variations
 *          POST /api/design/front {project_id, recipe_key, variation} -> elevation, 3D and cost redone together,
 *          kept as the project's next version.
 */

interface FrontOption {
  recipe_key: string;
  style_name: string;
  family: string;
  variation: string;
  label: string;
  description: string;
  gate: string;
  wicket_gate?: boolean;
  balcony?: string;
  colours: { ground: string; upper: string; accent: string; accent_name?: string };
  thumb_url: string;
}

interface ElevationWorkspacePanelProps {
  design: any;
  version: number;
  readOnly?: boolean;
  /** kept for compatibility with older callers (image-only updates) */
  onElevationUpdated?: (nextImages: Record<string, any>) => void;
  /** a new front was applied: the server returns the next version of the design */
  onFrontApplied?: (nextDesign: any) => void;
}

const FAMILIES: { id: string; label: string }[] = [
  { id: 'all', label: 'All' },
  { id: 'modern', label: 'Modern' },
  { id: 'spanish', label: 'Spanish' },
  { id: 'classical', label: 'Classical' },
  { id: 'traditional', label: 'Traditional' },
];

const familyOf = (o: FrontOption) => {
  const f = String(o.family || o.recipe_key.split('_')[0] || '').toLowerCase();
  return FAMILIES.some((x) => x.id === f) ? f : 'modern';
};

const Swatch: React.FC<{ color: string; label: string }> = ({ color, label }) => (
  <span className="inline-flex items-center gap-1.5 text-[11px] text-ink-700">
    <span className="h-3.5 w-3.5 rounded-full border border-black/10 shadow-inner" style={{ background: color }} aria-hidden />
    {label}
  </span>
);

export const ElevationWorkspacePanel: React.FC<ElevationWorkspacePanelProps> = ({
  design,
  version,
  readOnly = false,
  onFrontApplied,
}) => {
  const reduce = useReducedMotion();
  const projectId: string = design?.root_project_id || design?.project_id || '';
  const current = design?.front || null;
  const elevationUrl: string | undefined =
    design?.images?.elevation || design?.front_elevation?.image_url || undefined;
  const sideElevationUrl: string | undefined = design?.images?.elevation_side || undefined;
  const [viewSide, setViewSide] = useState<'front' | 'side'>('front');
  const activeSide: 'front' | 'side' = sideElevationUrl && viewSide === 'side' ? 'side' : 'front';
  const displayedElevationUrl = activeSide === 'side' ? sideElevationUrl : elevationUrl;

  const [styles, setStyles] = useState<FrontOption[] | null>(null);
  const [stylesError, setStylesError] = useState<string | null>(null);
  const [family, setFamily] = useState('all');
  const [showAllStyles, setShowAllStyles] = useState(false);
  const [pickedStyle, setPickedStyle] = useState<string | null>(null);
  const [variations, setVariations] = useState<FrontOption[] | null>(null);
  const [varError, setVarError] = useState<string | null>(null);
  const [pickedVar, setPickedVar] = useState<FrontOption | null>(null);
  const [applying, setApplying] = useState(false);
  const [applyError, setApplyError] = useState<string | null>(null);
  const [applied, setApplied] = useState<string | null>(null);

  const loadStyles = useCallback(async () => {
    if (!projectId) return;
    setStylesError(null);
    setStyles(null);
    try {
      const res = await apiService.getFronts(projectId);
      setStyles(Array.isArray(res?.options) ? res.options : []);
    } catch (e: any) {
      setStylesError(e?.message || 'Could not load front styles.');
    }
  }, [projectId]);

  useEffect(() => {
    if (!readOnly) loadStyles();
  }, [loadStyles, readOnly]);

  const chooseStyle = async (key: string) => {
    setPickedStyle(key);
    setPickedVar(null);
    setVariations(null);
    setVarError(null);
    setApplyError(null);
    try {
      const res = await apiService.getFronts(projectId, key);
      const opts: FrontOption[] = Array.isArray(res?.options) ? res.options : [];
      setVariations(opts);
      setPickedVar(opts[0] || null);
    } catch (e: any) {
      setVarError(e?.message || 'Could not load the variations of this style.');
    }
  };

  const apply = async () => {
    if (!pickedVar || !projectId) return;
    setApplying(true);
    setApplyError(null);
    try {
      const next = await apiService.applyFront({
        project_id: projectId,
        recipe_key: pickedVar.recipe_key,
        variation: pickedVar.variation,
      });
      setApplied(`${pickedVar.style_name} · ${pickedVar.label}`);
      onFrontApplied?.(next);
    } catch (e: any) {
      setApplyError(e?.message || 'Could not apply the front style.');
    } finally {
      setApplying(false);
    }
  };

  const shown = useMemo(() => {
    const filtered = (styles || []).filter((o) => family === 'all' || familyOf(o) === family);
    const curFamily = current?.recipe_key ? String(current.recipe_key).split('_')[0].toLowerCase() : '';
    return [...filtered].sort((a, b) => {
      const aCur = current?.recipe_key === a.recipe_key ? 2 : familyOf(a) === curFamily ? 1 : 0;
      const bCur = current?.recipe_key === b.recipe_key ? 2 : familyOf(b) === curFamily ? 1 : 0;
      return bCur - aCur;
    });
  }, [styles, family, current?.recipe_key]);
  const visibleStyles = useMemo(
    () => (family === 'all' && !showAllStyles && shown.length > 5 ? shown.slice(0, 5) : shown),
    [family, showAllStyles, shown]
  );
  const isCurrent = (o: FrontOption) =>
    current && current.recipe_key === o.recipe_key && (!o.variation || current.variation === o.variation);

  const fade = reduce
    ? {}
    : { initial: { opacity: 0, y: 6 }, animate: { opacity: 1, y: 0 }, exit: { opacity: 0 }, transition: { duration: 0.2 } };

  return (
    <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_400px]">
      {/* current elevation */}
      <Card padding="lg" className="space-y-4 min-w-0">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-3">
          <div className="flex items-center gap-2">
            <Layers className="h-4 w-4 text-accent" aria-hidden />
            <h2 className="text-sm font-bold text-ink-900">
              {activeSide === 'side' ? 'Side elevation (link road)' : 'Front elevation'}
            </h2>
            <Badge tone="ink">Version {version}</Badge>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {sideElevationUrl && (
              <div
                role="tablist"
                aria-label="Elevation view"
                className="inline-flex items-center rounded-full border border-[var(--border)] bg-[var(--surface-2)] p-0.5 text-xs"
              >
                <button
                  type="button"
                  role="tab"
                  aria-selected={activeSide === 'front'}
                  onClick={() => setViewSide('front')}
                  className={`px-3 py-1 rounded-full font-semibold transition-colors cursor-pointer ${
                    activeSide === 'front'
                      ? 'bg-[#C6F35E] text-[#11150C]'
                      : 'text-[var(--muted)] hover:text-[var(--ink)]'
                  }`}
                >
                  Front (main road)
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={activeSide === 'side'}
                  onClick={() => setViewSide('side')}
                  className={`px-3 py-1 rounded-full font-semibold transition-colors cursor-pointer ${
                    activeSide === 'side'
                      ? 'bg-[#C6F35E] text-[#11150C]'
                      : 'text-[var(--muted)] hover:text-[var(--ink)]'
                  }`}
                >
                  Side (link road)
                </button>
              </div>
            )}
            {current?.style && (
              <Badge tone="accent">
                {current.style}
                {current.variation_label ? ` · ${current.variation_label}` : ''}
              </Badge>
            )}
          </div>
        </div>

        <div className="paper-sheet-preserve bg-white border border-line rounded-[10px] p-3 min-h-[360px] overflow-hidden">
          {displayedElevationUrl ? (
            <TransformWrapper initialScale={1} minScale={0.75} maxScale={4} centerOnInit>
              {({ zoomIn, zoomOut, resetTransform }) => (
                <div className="space-y-2">
                  <div className="flex items-center justify-end gap-1">
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => zoomOut()}
                      aria-label="Zoom out elevation"
                    >
                      <ZoomOut className="h-3.5 w-3.5" />
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => resetTransform()}
                      aria-label="Reset elevation zoom"
                    >
                      <RotateCcw className="h-3.5 w-3.5" />
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => zoomIn()}
                      aria-label="Zoom in elevation"
                    >
                      <ZoomIn className="h-3.5 w-3.5" />
                    </Button>
                  </div>
                  <div className="flex items-center justify-center overflow-hidden min-h-[320px]">
                    <TransformComponent wrapperClass="!w-full !h-full" contentClass="flex justify-center">
                      <img
                        key={displayedElevationUrl}
                        src={displayedElevationUrl}
                        alt={`${activeSide === 'side' ? 'Side elevation (link road)' : 'Front elevation'}${current?.style ? ` in ${current.style} style` : ''}`}
                        className="max-h-[540px] w-auto max-w-full object-contain select-none"
                      />
                    </TransformComponent>
                  </div>
                </div>
              )}
            </TransformWrapper>
          ) : (
            <div className="min-h-[320px] flex items-center justify-center">
              <p className="text-xs text-slate-500">No front elevation image for this version.</p>
            </div>
          )}
        </div>

        {projectId && (
          <AiVisualisationCard projectId={projectId} kind="elevation" beforeImageUrl={elevationUrl} />
        )}

        {current && (
          <dl className="grid gap-3 sm:grid-cols-2 text-xs">
            <div>
              <dt className="font-semibold text-ink-900">Gate</dt>
              <dd className="text-ink-700">{current.gate || '—'}</dd>
            </div>
            <div>
              <dt className="font-semibold text-ink-900">Colours</dt>
              <dd className="flex flex-wrap gap-3 pt-1">
                {current.colours?.ground && <Swatch color={current.colours.ground} label="Ground" />}
                {current.colours?.upper && <Swatch color={current.colours.upper} label="Upper" />}
                {current.colours?.accent && <Swatch color={current.colours.accent} label="Accent" />}
              </dd>
            </div>
            {Array.isArray(current.why) && current.why.length > 0 && (
              <div className="sm:col-span-2">
                <dt className="font-semibold text-ink-900">Why this front</dt>
                <dd>
                  <ul className="list-disc pl-4 text-ink-700 space-y-0.5">
                    {current.why.slice(0, 4).map((w: string, i: number) => (
                      <li key={i}>{w}</li>
                    ))}
                  </ul>
                </dd>
              </div>
            )}
          </dl>
        )}
      </Card>

      {/* style picker */}
      {!readOnly && (
        <Card padding="lg" className="space-y-4 min-w-0">
          <div className="space-y-1">
            <h3 className="text-sm font-bold text-ink-900 flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-accent" aria-hidden />
              Try another front
            </h3>
            <p className="text-xs text-slate-500">
              Each style is drawn on this house. Changing the front keeps your floor plan and updates the
              elevation, 3D view and cost together as a new version.
            </p>
          </div>

          <div role="tablist" aria-label="Style family" className="flex flex-wrap gap-1.5">
            {FAMILIES.map((f) => (
              <button
                key={f.id}
                role="tab"
                aria-selected={family === f.id}
                onClick={() => setFamily(f.id)}
                className={`px-3 py-1.5 rounded-full text-xs font-semibold border transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent ${
                  family === f.id
                    ? 'bg-ink-900 text-white border-ink-900'
                    : 'bg-surface text-ink-700 border-line hover:border-ink-700'
                }`}
              >
                {f.label}
              </button>
            ))}
          </div>

          {stylesError ? (
            <div role="alert" className="p-3 rounded-[8px] bg-red-50 border border-red-200 text-xs text-danger flex items-center justify-between gap-2">
              <span>{stylesError}</span>
              <Button variant="ghost" size="sm" onClick={loadStyles} leftIcon={<RefreshCw className="h-3.5 w-3.5" />}>
                Retry
              </Button>
            </div>
          ) : styles === null ? (
            <div className="grid grid-cols-2 gap-2" aria-busy="true" aria-label="Drawing the styles on your house">
              {Array.from({ length: 6 }).map((_, i) => (
                <Skeleton key={i} className="h-28 w-full rounded-[8px]" />
              ))}
              <p className="col-span-2 text-[11px] text-slate-500">Drawing each style on your house — the first time takes a moment.</p>
            </div>
          ) : shown.length === 0 ? (
            <p className="text-xs text-slate-500">No styles in this family.</p>
          ) : (
            <div className="space-y-2.5">
              <ul className="grid grid-cols-2 gap-2 max-h-[420px] overflow-y-auto pr-1">
                {visibleStyles.map((o) => {
                  const active = pickedStyle === o.recipe_key;
                  return (
                    <li key={o.recipe_key}>
                      <button
                        onClick={() => chooseStyle(o.recipe_key)}
                        aria-pressed={active}
                        className={`group w-full text-left rounded-[8px] border bg-white overflow-hidden transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent ${
                          active ? 'border-accent ring-1 ring-accent' : 'border-line hover:border-ink-700'
                        }`}
                      >
                        <img src={o.thumb_url} alt="" loading="lazy" className="h-24 w-full object-contain bg-[#f6f5f1]" />
                        <span className="flex items-center justify-between gap-1 px-2 py-1.5">
                          <span className="text-[11px] font-semibold text-ink-900 leading-tight">{o.style_name}</span>
                          {current?.recipe_key === o.recipe_key && (
                            <Check className="h-3.5 w-3.5 text-accent shrink-0" aria-label="current style" />
                          )}
                        </span>
                      </button>
                    </li>
                  );
                })}
              </ul>
              {family === 'all' && shown.length > 5 && (
                <button
                  type="button"
                  onClick={() => setShowAllStyles((s) => !s)}
                  className="w-full py-2 px-3 rounded-[8px] border border-line text-xs font-semibold text-ink-700 hover:border-ink-700 hover:bg-surface transition-colors cursor-pointer"
                >
                  {showAllStyles ? 'Show top 5 styles' : `Show all ${shown.length} styles`}
                </button>
              )}
            </div>
          )}

          <AnimatePresence>
            {pickedStyle && (
              <motion.section key={pickedStyle} {...fade} className="space-y-3 border-t border-line pt-4" aria-label="Variations">
                <h4 className="text-xs font-bold text-ink-900">Variations</h4>
                {varError ? (
                  <p role="alert" className="text-xs text-danger">{varError}</p>
                ) : variations === null ? (
                  <div className="flex gap-2">
                    {Array.from({ length: 5 }).map((_, i) => (
                      <Skeleton key={i} className="h-16 w-16 rounded-[6px]" />
                    ))}
                  </div>
                ) : (
                  <div className="flex gap-2 overflow-x-auto pb-1">
                    {variations.map((v) => (
                      <button
                        key={v.variation}
                        onClick={() => setPickedVar(v)}
                        aria-pressed={pickedVar?.variation === v.variation}
                        title={v.label}
                        className={`shrink-0 w-20 rounded-[6px] border bg-white overflow-hidden focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent ${
                          pickedVar?.variation === v.variation ? 'border-accent ring-1 ring-accent' : 'border-line'
                        }`}
                      >
                        <img src={v.thumb_url} alt="" loading="lazy" className="h-14 w-full object-contain bg-[#f6f5f1]" />
                        <span className="block px-1 py-0.5 text-[10px] font-semibold text-ink-900 truncate">{v.label}</span>
                      </button>
                    ))}
                  </div>
                )}

                {pickedVar && (
                  <div className="rounded-[8px] bg-surface border border-line p-3 space-y-2 text-xs">
                    <p className="font-semibold text-ink-900">
                      {pickedVar.style_name} · {pickedVar.label}
                    </p>
                    {pickedVar.description && <p className="text-ink-700">{pickedVar.description}</p>}
                    <p className="text-ink-700">
                      <span className="font-semibold">Gate:</span> {pickedVar.gate}
                      {pickedVar.wicket_gate ? ' + wicket gate' : ''}
                    </p>
                    <div className="flex flex-wrap gap-3">
                      <Swatch color={pickedVar.colours.ground} label="Ground" />
                      <Swatch color={pickedVar.colours.upper} label="Upper" />
                      <Swatch color={pickedVar.colours.accent} label={pickedVar.colours.accent_name || 'Accent'} />
                    </div>
                  </div>
                )}

                {applyError && <p role="alert" className="text-xs text-danger">{applyError}</p>}
                {applied && !applying && (
                  <p role="status" className="text-xs text-emerald-700">
                    Applied {applied}: elevation, 3D and cost were updated as a new version.
                  </p>
                )}
                <Button
                  variant="primary"
                  size="sm"
                  className="w-full"
                  disabled={!pickedVar || (pickedVar && isCurrent(pickedVar))}
                  loading={applying}
                  onClick={apply}
                >
                  {pickedVar && isCurrent(pickedVar) ? 'This is the current front' : 'Apply this front'}
                </Button>
              </motion.section>
            )}
          </AnimatePresence>
        </Card>
      )}
    </div>
  );
};

export default ElevationWorkspacePanel;
