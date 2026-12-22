import React, { useEffect, useMemo, useState } from 'react';
import { X, ChevronLeft, ChevronRight, Maximize2, ZoomIn, ZoomOut } from 'lucide-react';
import { Card } from '../../design-system';
import TiltedCard from '../../components/reactbits/TiltedCard/TiltedCard';
import { GalleryItem, useGalleryManifest } from './useGalleryManifest';

export type GalleryViewKey = 'plan' | 'plan_first' | 'elevation' | '3d' | '3d_alt';

const VIEW_LABELS: Record<GalleryViewKey, string> = {
  plan: 'Ground Floor',
  plan_first: 'First Floor',
  elevation: 'Elevation',
  '3d': '3D Front-Right',
  '3d_alt': '3D Front-Left',
};

function getAvailableViews(item?: GalleryItem): GalleryViewKey[] {
  if (!item) return ['plan', 'elevation', '3d'];
  const keys: GalleryViewKey[] = ['plan'];
  if (item.plan_first) keys.push('plan_first');
  keys.push('elevation', '3d');
  if (item.view3d_alt) keys.push('3d_alt');
  return keys;
}

function getViewSrc(item: GalleryItem | undefined, view: GalleryViewKey): { src: string; fallback: string; isAi: boolean } {
  if (!item) return { src: '', fallback: '', isAi: false };
  switch (view) {
    case 'plan':
      return { src: item.plan, fallback: item.plan, isAi: false };
    case 'plan_first':
      return { src: item.plan_first || item.plan, fallback: item.plan, isAi: false };
    case 'elevation':
      return item.photo_elevation
        ? { src: item.photo_elevation, fallback: item.elevation, isAi: true }
        : { src: item.elevation, fallback: item.elevation, isAi: false };
    case '3d':
      return item.photo3d
        ? { src: item.photo3d, fallback: item.view3d, isAi: true }
        : { src: item.view3d, fallback: item.view3d, isAi: false };
    case '3d_alt':
      return { src: item.view3d_alt || item.view3d, fallback: item.view3d, isAi: false };
  }
}

export const DesignGallerySection: React.FC = () => {
  const { items } = useGalleryManifest();
  const [selectedId, setSelectedId] = useState<string>('5_marla');
  const [view, setView] = useState<GalleryViewKey>('plan');
  const [brokenUrls, setBrokenUrls] = useState<Record<string, boolean>>({});
  const [lightboxOpen, setLightboxOpen] = useState(false);
  const [zoom, setZoom] = useState(1);

  const activeIndex = useMemo(() => {
    const idx = items.findIndex((i) => i.id === selectedId);
    return idx >= 0 ? idx : 0;
  }, [items, selectedId]);

  const activeItem = items[activeIndex] || items[0];
  const availableViews = useMemo(() => getAvailableViews(activeItem), [activeItem]);
  const activeView = availableViews.includes(view) ? view : availableViews[0];
  const activeMedia = getViewSrc(activeItem, activeView);
  const activeSrc = brokenUrls[activeMedia.src] ? activeMedia.fallback : activeMedia.src;
  const activeIsAi = activeMedia.isAi && activeSrc === activeMedia.src;
  const isBroken = !activeSrc || !!brokenUrls[activeSrc];

  const markBroken = (src: string) => {
    if (!src) return;
    setBrokenUrls((prev) => (prev[src] ? prev : { ...prev, [src]: true }));
  };

  const stepView = (dir: 1 | -1) => {
    const idx = availableViews.indexOf(activeView);
    const next = (idx + dir + availableViews.length) % availableViews.length;
    setView(availableViews[next]);
    setZoom(1);
  };

  useEffect(() => {
    if (!lightboxOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setLightboxOpen(false);
        setZoom(1);
      } else if (e.key === 'ArrowRight') {
        const idx = availableViews.indexOf(activeView);
        setView(availableViews[(idx + 1) % availableViews.length]);
        setZoom(1);
      } else if (e.key === 'ArrowLeft') {
        const idx = availableViews.indexOf(activeView);
        setView(availableViews[(idx - 1 + availableViews.length) % availableViews.length]);
        setZoom(1);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [lightboxOpen, availableViews, activeView]);

  return (
    <section id="gallery" className="max-w-[1200px] mx-auto px-4 sm:px-6 py-14 lg:py-24 space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div className="space-y-1">
          <h2 className="text-[clamp(1.6rem,2.6vw,2.4rem)] font-bold text-ink-900 leading-tight">
            Pakistani residential typologies
          </h2>
        </div>

        {/* Plot tabs with sliding indicator */}
        <div
          role="tablist"
          aria-label="Plot size gallery tabs"
          className="relative inline-grid bg-surface border border-line rounded-[8px] p-1"
          style={{ gridTemplateColumns: `repeat(${items.length}, minmax(0, 1fr))` }}
        >
          <span
            aria-hidden="true"
            className="absolute bottom-1 top-1 rounded-[6px] bg-ink-900 transition-transform duration-300 ease-out"
            style={{
              width: `calc((100% - 8px) / ${items.length})`,
              left: '4px',
              transform: `translateX(${activeIndex * 100}%)`,
            }}
          />
          {items.map((item) => {
            const active = item.id === activeItem?.id;
            return (
              <button
                key={item.id}
                role="tab"
                type="button"
                aria-selected={active}
                onClick={() => setSelectedId(item.id)}
                className={`relative z-10 px-3 py-1.5 rounded-[6px] text-xs font-medium transition-colors cursor-pointer whitespace-nowrap ${
                  active ? 'text-white' : 'text-ink-700 hover:text-ink-900'
                }`}
              >
                {item.plot}
              </button>
            );
          })}
        </div>
      </div>

      {/* Interactive Typology Showcase Cards (TiltedCard, max 6 deg, hover crossfade plan -> 3D) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {items.map((item) => {
          const isSelected = item.id === activeItem?.id;
          return (
            <TiltedCard
              key={item.id}
              containerHeight="210px"
              containerWidth="100%"
              imageHeight="210px"
              imageWidth="100%"
              rotateAmplitude={6}
              scaleOnHover={1.02}
              glare={0.14}
              shadow={0.28}
              parallax={14}
              radius={12}
              captionText={`${item.plot} (${item.size})`}
              showTooltip={false}
              onClick={() => setSelectedId(item.id)}
              className={`rounded-[12px] ${isSelected ? 'ring-2 ring-accent ring-offset-2' : ''}`}
            >
              <div className="relative w-full h-full bg-white border border-line rounded-[12px] overflow-hidden group/card">
                <img
                  src={item.plan}
                  alt={`${item.plot} floor plan`}
                  loading="lazy"
                  className="w-full h-full object-contain p-2 bg-white transition-opacity duration-300 group-hover/card:opacity-0"
                />
                <img
                  src={item.photo3d || item.view3d}
                  alt={`${item.plot} 3D render`}
                  loading="lazy"
                  onError={(e) => {
                    if (item.photo3d && e.currentTarget.src !== item.view3d) e.currentTarget.src = item.view3d;
                  }}
                  className="absolute inset-0 w-full h-[108%] object-cover object-[center_40%] opacity-0 transition-opacity duration-300 group-hover/card:opacity-100"
                />
                <div
                  aria-hidden="true"
                  className="pointer-events-none absolute inset-x-0 bottom-0 h-16 bg-gradient-to-t from-ink-900/85 via-ink-900/40 to-transparent"
                />
                <div className="absolute inset-x-2.5 bottom-2.5 flex items-end justify-between gap-2 text-white">
                  <div className="min-w-0">
                    <p className="text-xs font-bold leading-tight truncate">{item.plot}</p>
                    <p className="text-[10px] font-mono text-white/80 truncate">{item.size}</p>
                  </div>
                  <span className="px-1.5 py-0.5 rounded bg-white/20 backdrop-blur-xs text-[10px] font-medium shrink-0">
                    {isSelected ? 'Selected' : '3D on hover'}
                  </span>
                </div>
              </div>
            </TiltedCard>
          );
        })}
      </div>

      <Card padding="lg" className="space-y-4 bg-white">
        <div className="flex items-start sm:items-center justify-between flex-wrap gap-3">
          <div className="space-y-0.5">
            <span className="text-sm font-semibold text-ink-900 block">
              {activeItem?.plot} ({activeItem?.size}): {VIEW_LABELS[activeView]}
            </span>
            <span className="text-xs text-slate-500 block">
              {activeItem?.style}
              {activeItem?.summary ? ` · ${activeItem.summary}` : ''}
              {' · Generated by ArchiCraft AI'}
            </span>
          </div>

          <div className="flex items-center gap-2 flex-wrap">
            <div className="flex flex-wrap gap-1 bg-[var(--bg)] p-1 rounded-[6px] border border-line">
              {availableViews.map((v) => (
                <button
                  key={v}
                  type="button"
                  onClick={() => setView(v)}
                  className={`px-2.5 py-1 rounded text-xs font-medium cursor-pointer transition-colors ${
                    activeView === v ? 'bg-white text-ink-900 shadow-xs' : 'text-slate-500 hover:text-ink-900'
                  }`}
                >
                  {VIEW_LABELS[v]}
                </button>
              ))}
            </div>
            {!isBroken && (
              <button
                type="button"
                onClick={() => {
                  setZoom(1);
                  setLightboxOpen(true);
                }}
                aria-label="Zoom image in lightbox"
                className="p-2 rounded-[6px] border border-line bg-white text-ink-700 hover:text-accent hover:border-accent transition-colors cursor-pointer"
              >
                <Maximize2 className="h-3.5 w-3.5" />
              </button>
            )}
          </div>
        </div>

        {/* Consistent 12px frame, 1px #E5E1DA border; full-bleed cropped for 3D/elevation, contain on white for plans */}
        <div
          className={`relative mx-auto w-full rounded-[12px] border border-[var(--border)] shadow-xs overflow-hidden flex items-center justify-center ${
            activeView === 'elevation'
              ? 'aspect-video max-w-4xl bg-[var(--ink)]'
              : activeView === '3d' || activeView === '3d_alt'
                ? 'aspect-[4/3] max-w-3xl bg-[var(--ink)]'
                : 'aspect-[4/3] max-w-3xl bg-white p-2'
          }`}
        >
          {!isBroken ? (
            <button
              type="button"
              onClick={() => {
                setZoom(1);
                setLightboxOpen(true);
              }}
              className="w-full h-full flex items-center justify-center cursor-zoom-in focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)]"
              aria-label={`Open ${activeItem?.plot} ${VIEW_LABELS[activeView]} in lightbox`}
            >
              <img
                key={activeSrc}
                src={activeSrc}
                alt={`${activeItem?.plot} ${activeItem?.size} ${VIEW_LABELS[activeView]} — ${activeItem?.style}`}
                width={1200}
                height={800}
                loading="lazy"
                onError={() => markBroken(activeSrc)}
                className={
                  activeView === 'plan' || activeView === 'plan_first'
                    ? 'max-h-full max-w-full object-contain transition-opacity duration-300'
                    : 'w-full h-[108%] object-cover object-[center_40%] transition-opacity duration-300'
                }
              />
              {activeIsAi && (
                <span className="absolute top-3 left-3 rounded-full bg-[#0E1113]/80 border border-white/20 px-2.5 py-0.5 text-[10px] font-medium text-white">
                  AI visualisation
                </span>
              )}
            </button>
          ) : (
            <div className="flex flex-col items-center justify-center text-center p-6 space-y-2 max-w-md">
              <p className="text-sm font-semibold text-ink-900">Render unavailable</p>
              <p className="text-xs text-slate-500">
                Could not load <code className="font-mono">{activeSrc}</code>.
              </p>
            </div>
          )}
        </div>
      </Card>

      {/* Lightbox Modal with Zoom & Arrow Keys */}
      {lightboxOpen && !isBroken && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={`${activeItem?.plot} ${VIEW_LABELS[activeView]} preview`}
          className="fixed inset-0 z-50 bg-ink-900/85 backdrop-blur-xs flex items-center justify-center p-4"
          onClick={() => {
            setLightboxOpen(false);
            setZoom(1);
          }}
        >
          <div
            className="relative max-w-6xl w-full bg-white rounded-[12px] border border-line overflow-hidden shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="px-4 py-3 border-b border-line flex items-center justify-between gap-3">
              <div className="text-xs">
                <span className="font-semibold text-ink-900">
                  {activeItem?.plot} ({activeItem?.size}): {VIEW_LABELS[activeView]}
                </span>
                <span className="text-slate-500 ml-2">
                  {activeItem?.style} · Generated by ArchiCraft AI
                </span>
              </div>
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => setZoom((z) => Math.max(1, Number((z - 0.25).toFixed(2))))}
                  aria-label="Zoom out"
                  className="p-1.5 rounded-[6px] text-slate-500 hover:text-ink-900 hover:bg-[var(--bg)] cursor-pointer"
                >
                  <ZoomOut className="h-4 w-4" />
                </button>
                <span className="text-[11px] font-mono text-ink-700 w-10 text-center">{Math.round(zoom * 100)}%</span>
                <button
                  type="button"
                  onClick={() => setZoom((z) => Math.min(3, Number((z + 0.25).toFixed(2))))}
                  aria-label="Zoom in"
                  className="p-1.5 rounded-[6px] text-slate-500 hover:text-ink-900 hover:bg-[var(--bg)] cursor-pointer"
                >
                  <ZoomIn className="h-4 w-4" />
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setLightboxOpen(false);
                    setZoom(1);
                  }}
                  aria-label="Close lightbox"
                  className="p-1.5 rounded-[6px] text-slate-500 hover:text-ink-900 hover:bg-[var(--bg)] cursor-pointer ml-1"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
            </div>
            <div
              className="relative bg-white h-[74vh] overflow-auto flex items-center justify-center p-4"
              onWheel={(e) => {
                if (e.deltaY < 0) setZoom((z) => Math.min(3, Number((z + 0.15).toFixed(2))));
                else setZoom((z) => Math.max(1, Number((z - 0.15).toFixed(2))));
              }}
            >
              <img
                src={activeSrc}
                alt={`${activeItem?.plot} ${VIEW_LABELS[activeView]}`}
                style={{ transform: `scale(${zoom})`, transformOrigin: 'center center' }}
                className="max-h-full max-w-full object-contain transition-transform duration-150"
              />
              <button
                type="button"
                aria-label="Previous view"
                onClick={() => stepView(-1)}
                className="fixed left-6 top-1/2 -translate-y-1/2 p-2 rounded-full bg-white/95 border border-line text-ink-900 hover:bg-white shadow-sm cursor-pointer"
              >
                <ChevronLeft className="h-5 w-5" />
              </button>
              <button
                type="button"
                aria-label="Next view"
                onClick={() => stepView(1)}
                className="fixed right-6 top-1/2 -translate-y-1/2 p-2 rounded-full bg-white/95 border border-line text-ink-900 hover:bg-white shadow-sm cursor-pointer"
              >
                <ChevronRight className="h-5 w-5" />
              </button>
            </div>
          </div>
        </div>
      )}
    </section>
  );
};
