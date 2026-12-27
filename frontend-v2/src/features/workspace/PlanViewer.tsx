import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  ZoomIn,
  ZoomOut,
  Maximize2,
  Minimize2,
  Box,
  Printer,
  Sofa,
  RefreshCw,
  Download,
  ChevronsRight,
  ChevronsLeft,
  Loader2,
  MessageSquare,
} from 'lucide-react';
import { Badge, Button, Card, Modal, Skeleton } from '../../design-system';
import { TransformWrapper, TransformComponent } from 'react-zoom-pan-pinch';
import { apiService } from '../../services/apiService';
import { communityApi } from '../../services/communityApi';
import { formatFeetInches } from './planLayoutEngine';
import { PlanCommentsPanel, PendingPin } from './PlanCommentsPanel';

export interface PlanViewerProps {
  projectId: string;
  design?: any;
  version?: number;
  readOnly?: boolean;
  updatingOverlay?: boolean;
  onSwitchTo3D?: () => void;
  technicalDrawingUrl?: string;
  initialCommentsOpen?: boolean;
}

type TextScale = 1.25 | 1.5 | 1.85;
const TEXT_SCALE_KEY = 'archicraft_v2_sheet_text_scale';

function loadSavedTextScale(): TextScale {
  try {
    const raw = localStorage.getItem(TEXT_SCALE_KEY);
    if (raw === '1.25') return 1.25;
    if (raw === '1.85') return 1.85;
  } catch {
    // ignore
  }
  return 1.5;
}

function parseInnerSvgElement(rawSvg: string): {
  svgNode: SVGSVGElement | null;
  viewBox: string;
} {
  if (!rawSvg || typeof DOMParser === 'undefined') {
    return { svgNode: null, viewBox: '0 0 917.28 1440' };
  }
  const doc = new DOMParser().parseFromString(rawSvg, 'image/svg+xml');
  const svgEl = doc.querySelector('svg');
  if (!svgEl) {
    return { svgNode: null, viewBox: '0 0 917.28 1440' };
  }
  svgEl.querySelectorAll('script, foreignObject').forEach((n) => n.remove());
  svgEl.querySelectorAll('*').forEach((el) => {
    for (const attr of Array.from(el.attributes)) {
      if (attr.name.toLowerCase().startsWith('on')) {
        el.removeAttribute(attr.name);
      }
      if (
        (attr.name === 'href' || attr.name === 'xlink:href') &&
        attr.value.trim().toLowerCase().startsWith('javascript:')
      ) {
        el.removeAttribute(attr.name);
      }
    }
  });
  svgEl.removeAttribute('width');
  svgEl.removeAttribute('height');
  const vb = svgEl.getAttribute('viewBox') || '0 0 917.28 1440';
  return { svgNode: svgEl as unknown as SVGSVGElement, viewBox: vb };
}

export const PlanViewer: React.FC<PlanViewerProps> = ({
  projectId,
  design,
  version,
  readOnly: _readOnly = false,
  updatingOverlay = false,
  onSwitchTo3D,
  technicalDrawingUrl,
  initialCommentsOpen = false,
}) => {
  const [floorIdx, setFloorIdx] = useState(0);
  const [furnished, setFurnished] = useState(true);
  const [textScale, setTextScale] = useState<TextScale>(() => loadSavedTextScale());

  const [sheet, setSheet] = useState<any>(null);
  const [planModel, setPlanModel] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [panelCollapsed, setPanelCollapsed] = useState<boolean>(() =>
    initialCommentsOpen ? false : typeof window !== 'undefined' ? window.innerWidth < 1600 : true
  );
  const [panelTab, setPanelTab] = useState<'rooms' | 'comments'>(() =>
    initialCommentsOpen ? 'comments' : 'rooms'
  );
  const [commentsData, setCommentsData] = useState<{
    my_role: 'owner' | 'reviewer';
    items: any[];
    open: number;
  } | null>(null);
  const [commentsLoading, setCommentsLoading] = useState(false);
  const [commentsError, setCommentsError] = useState<string | null>(null);
  const [pinMode, setPinMode] = useState(false);
  const [pendingPin, setPendingPin] = useState<PendingPin | null>(null);
  const [hoveredCommentId, setHoveredCommentId] = useState<string | null>(null);
  const [selectedCommentId, setSelectedCommentId] = useState<string | null>(null);

  const [isFullscreen, setIsFullscreen] = useState(false);
  const [techModalOpen, setTechModalOpen] = useState(false);
  const [svgDownloading, setSvgDownloading] = useState(false);

  const loadComments = useCallback(async () => {
    if (!projectId) return;
    setCommentsLoading(true);
    setCommentsError(null);
    try {
      const res = await communityApi.getReviewComments(projectId, 'all');
      setCommentsData({
        my_role: res.my_role,
        items: Array.isArray(res.items) ? res.items : [],
        open: Number(res.open || 0),
      });
    } catch (e: any) {
      if (e?.status === 404) {
        setCommentsError('This project is no longer shared with you.');
      } else {
        setCommentsError(e?.message || 'Could not load comments.');
      }
    } finally {
      setCommentsLoading(false);
    }
  }, [projectId]);

  useEffect(() => {
    const t = window.setTimeout(() => void loadComments(), 0);
    return () => window.clearTimeout(t);
  }, [loadComments]);

  const [hoveredRoomId, setHoveredRoomId] = useState<string | null>(null);
  const [selectedRoomId, setSelectedRoomId] = useState<string | null>(null);

  const sheetCacheRef = useRef<Map<string, any>>(new Map());
  const workspaceRef = useRef<HTMLDivElement | null>(null);
  const canvasHostRef = useRef<HTMLDivElement | null>(null);
  const svgRef = useRef<SVGSVGElement | null>(null);
  const innerSvgHostRef = useRef<SVGSVGElement | null>(null);
  const animRafRef = useRef<number | null>(null);

  const [canvasSize, setCanvasSize] = useState<{ w: number; h: number }>({ w: 0, h: 0 });
  const [transform, setTransform] = useState<{ tx: number; ty: number; k: number }>({
    tx: 16,
    ty: 16,
    k: 1,
  });
  const userZoomedRef = useRef<boolean>(false);
  const lastFloorSigRef = useRef<string>('');

  const cacheKey = useCallback(
    (fl: number, furn: boolean, txt: TextScale) =>
      `${projectId}:${version ?? 'latest'}:${fl}:${furn ? 1 : 0}:${txt}`,
    [projectId, version]
  );

  const loadSheet = useCallback(
    async (fl: number, furn: boolean, txt: TextScale) => {
      if (!projectId) return;
      const key = cacheKey(fl, furn, txt);
      const cached = sheetCacheRef.current.get(key);
      if (cached) {
        setSheet(cached);
        setLoading(false);
        setError(null);
        return;
      }
      setLoading(true);
      setError(null);
      try {
        const data = await apiService.getPlanSheet(projectId, {
          floor: fl,
          furnished: furn,
          text: txt,
          version,
        });
        sheetCacheRef.current.set(key, data);
        setSheet(data);

        // Prefetch other floors in background
        const floorsList: any[] = Array.isArray(data?.floors) ? data.floors : [];
        for (const fItem of floorsList) {
          const idx = Number(fItem.index ?? fItem.level ?? 0);
          if (idx === fl) continue;
          const pKey = cacheKey(idx, furn, txt);
          if (!sheetCacheRef.current.has(pKey)) {
            apiService
              .getPlanSheet(projectId, { floor: idx, furnished: furn, text: txt, version })
              .then((pref) => sheetCacheRef.current.set(pKey, pref))
              .catch(() => { });
          }
        }
      } catch (e: any) {
        setError(e?.message || 'Could not load technical drawing sheet.');
      } finally {
        setLoading(false);
      }
    },
    [cacheKey, projectId, version]
  );

  useEffect(() => {
    const t = window.setTimeout(() => {
      void loadSheet(floorIdx, furnished, textScale);
    }, 0);
    return () => window.clearTimeout(t);
  }, [floorIdx, furnished, textScale, loadSheet]);

  useEffect(() => {
    if (!projectId) return;
    apiService
      .getPlanModel(projectId, version)
      .then((pm) => setPlanModel(pm))
      .catch(() => { });
  }, [projectId, version]);

  useEffect(() => {
    const el = canvasHostRef.current;
    if (!el || typeof ResizeObserver === 'undefined') return;
    const ro = new ResizeObserver((entries) => {
      const rect = entries[0]?.contentRect;
      if (rect && rect.width > 0 && rect.height > 0) {
        setCanvasSize({ w: rect.width, h: rect.height });
      }
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, [loading, sheet, panelCollapsed]);

  useEffect(() => {
    const onFsChange = () => setIsFullscreen(Boolean(document.fullscreenElement));
    document.addEventListener('fullscreenchange', onFsChange);
    return () => document.removeEventListener('fullscreenchange', onFsChange);
  }, []);

  const sheetW = Number(sheet?.width) || 917.28;
  const sheetH = Number(sheet?.height) || 1440;

  const fitWidthTransform = useCallback(() => {
    const cw = Math.max(200, canvasSize.w || 900);
    const pad = 16;
    const k = Math.max(0.05, (cw - pad * 2) / sheetW);
    return { tx: pad, ty: pad, k };
  }, [canvasSize.w, sheetW]);

  const fitPageTransform = useCallback(() => {
    const cw = Math.max(200, canvasSize.w || 900);
    const ch = Math.max(200, canvasSize.h || 560);
    const pad = 16;
    const k = Math.max(0.05, Math.min((cw - pad * 2) / sheetW, (ch - pad * 2) / sheetH));
    return {
      tx: (cw - sheetW * k) / 2,
      ty: (ch - sheetH * k) / 2,
      k,
    };
  }, [canvasSize.h, canvasSize.w, sheetH, sheetW]);

  const animateToTransform = useCallback(
    (target: { tx: number; ty: number; k: number }) => {
      if (animRafRef.current) {
        window.cancelAnimationFrame(animRafRef.current);
        animRafRef.current = null;
      }
      const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
      if (reduced) {
        setTransform(target);
        return;
      }
      const start = performance.now();
      const duration = 220;
      setTransform((from) => {
        const tick = (now: number) => {
          const p = Math.min(1, (now - start) / duration);
          const eased = 1 - Math.pow(1 - p, 3);
          setTransform({
            tx: from.tx + (target.tx - from.tx) * eased,
            ty: from.ty + (target.ty - from.ty) * eased,
            k: from.k + (target.k - from.k) * eased,
          });
          if (p < 1) {
            animRafRef.current = window.requestAnimationFrame(tick);
          } else {
            animRafRef.current = null;
          }
        };
        animRafRef.current = window.requestAnimationFrame(tick);
        return from;
      });
    },
    []
  );

  // Default "Fit page" on load, floor change, and resize (unless user zoomed/panned)
  useEffect(() => {
    if (!sheet || canvasSize.w <= 0 || canvasSize.h <= 0) return;
    const sig = `${projectId}:${version ?? 'latest'}:${floorIdx}:${sheetW}:${sheetH}`;
    if (lastFloorSigRef.current !== sig) {
      lastFloorSigRef.current = sig;
      userZoomedRef.current = false;
    }
    if (!userZoomedRef.current) {
      const t = window.setTimeout(() => setTransform(fitPageTransform()), 0);
      return () => window.clearTimeout(t);
    }
  }, [sheet, canvasSize.w, canvasSize.h, projectId, version, floorIdx, sheetW, sheetH, fitPageTransform]);

  const fitPageZoom = fitPageTransform().k;
  const relativePct = Math.round((transform.k / Math.max(0.01, fitPageZoom)) * 100);

  const zoomAtPoint = useCallback(
    (factor: number, clientX?: number, clientY?: number) => {
      userZoomedRef.current = true;
      setTransform((prev) => {
        const minK = fitPageZoom * 0.25;
        const maxK = fitPageZoom * 8;
        const nextK = Math.min(maxK, Math.max(minK, prev.k * factor));
        const ratio = nextK / prev.k;
        let mx = (canvasSize.w || 800) / 2;
        let my = (canvasSize.h || 560) / 2;
        if (clientX !== undefined && clientY !== undefined && svgRef.current) {
          const rect = svgRef.current.getBoundingClientRect();
          mx = clientX - rect.left;
          my = clientY - rect.top;
        }
        return {
          k: nextK,
          tx: mx - (mx - prev.tx) * ratio,
          ty: my - (my - prev.ty) * ratio,
        };
      });
    },
    [canvasSize.h, canvasSize.w, fitPageZoom]
  );

  const floors: any[] = useMemo(
    () =>
      Array.isArray(sheet?.floors)
        ? sheet.floors
        : [{ index: 0, level: 0, label: sheet?.label || 'GROUND FLOOR' }],
    [sheet]
  );
  const sheetRooms: any[] = Array.isArray(sheet?.rooms) ? sheet.rooms : [];

  const handleSelectRoom = useCallback(
    (room: any) => {
      setSelectedRoomId(room.id);
      setPanelCollapsed(false);
      userZoomedRef.current = true;
      if (Array.isArray(room.box) && room.box.length === 4 && canvasSize.w > 0 && canvasSize.h > 0) {
        const [rx, ry, rw, rh] = room.box.map(Number);
        if (rw > 0 && rh > 0) {
          const targetK = Math.min(
            fitPageZoom * 6,
            Math.max(fitPageZoom, Math.min((canvasSize.w * 0.6) / rw, (canvasSize.h * 0.6) / rh))
          );
          const cx = rx + rw / 2;
          const cy = ry + rh / 2;
          animateToTransform({
            k: targetK,
            tx: canvasSize.w / 2 - cx * targetK,
            ty: canvasSize.h / 2 - cy * targetK,
          });
        }
      }
    },
    [animateToTransform, canvasSize.h, canvasSize.w, fitPageZoom]
  );

  // Keyboard shortcuts: F fit page, W fit width, +/- zoom, 1/2/3 floors, Esc fit width
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement)?.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
      if (e.key === 'Escape' || e.key === 'f' || e.key === 'F') {
        e.preventDefault();
        setSelectedRoomId(null);
        userZoomedRef.current = false;
        animateToTransform(fitPageTransform());
      } else if (e.key === 'w' || e.key === 'W') {
        e.preventDefault();
        setSelectedRoomId(null);
        userZoomedRef.current = true;
        animateToTransform(fitWidthTransform());
      } else if (e.key === '+' || e.key === '=') {
        e.preventDefault();
        zoomAtPoint(1.25);
      } else if (e.key === '-' || e.key === '_') {
        e.preventDefault();
        zoomAtPoint(0.8);
      } else if (['1', '2', '3'].includes(e.key)) {
        const idx = Number(e.key) - 1;
        if (idx < floors.length) {
          setFloorIdx(Number(floors[idx].index ?? idx));
          setSelectedRoomId(null);
        }
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [animateToTransform, fitPageTransform, fitWidthTransform, floors, zoomAtPoint]);

  // Pointer drag pan & touch pinch
  const dragRef = useRef<{ x: number; y: number; tx: number; ty: number } | null>(null);
  const pointerDownPosRef = useRef<{ x: number; y: number } | null>(null);
  const pointersRef = useRef<Map<number, { x: number; y: number }>>(new Map());
  const pinchDistRef = useRef<number | null>(null);

  const handlePointerDown = (e: React.PointerEvent<SVGSVGElement>) => {
    pointersRef.current.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pointersRef.current.size === 1) {
      pointerDownPosRef.current = { x: e.clientX, y: e.clientY };
      dragRef.current = { x: e.clientX, y: e.clientY, tx: transform.tx, ty: transform.ty };
      // a drag that ends outside the drawing still ends
      try { e.currentTarget.setPointerCapture?.(e.pointerId); } catch { /* the pointer is already gone */ }
    } else if (pointersRef.current.size === 2) {
      dragRef.current = null;
      pointerDownPosRef.current = null;
      const pts = Array.from(pointersRef.current.values());
      pinchDistRef.current = Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y);
    }
  };

  const handlePointerMove = (e: React.PointerEvent<SVGSVGElement>) => {
    if (!pointersRef.current.has(e.pointerId)) return;
    pointersRef.current.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pointersRef.current.size === 2 && pinchDistRef.current) {
      const pts = Array.from(pointersRef.current.values());
      const dist = Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y);
      if (dist > 0 && pinchDistRef.current > 0) {
        const factor = dist / pinchDistRef.current;
        if (Math.abs(factor - 1) > 0.02) {
          zoomAtPoint(factor, (pts[0].x + pts[1].x) / 2, (pts[0].y + pts[1].y) / 2);
          pinchDistRef.current = dist;
        }
      }
      return;
    }
    const from = dragRef.current;
    if (from) {
      userZoomedRef.current = true;
      // worked out now: React may run the update after the finger is lifted, when the start point is already cleared
      const tx = from.tx + (e.clientX - from.x);
      const ty = from.ty + (e.clientY - from.y);
      setTransform((prev) => ({ ...prev, tx, ty }));
    }
  };

  const handlePointerUp = (e: React.PointerEvent<SVGSVGElement>) => {
    if (
      pinMode &&
      pointerDownPosRef.current &&
      Math.hypot(e.clientX - pointerDownPosRef.current.x, e.clientY - pointerDownPosRef.current.y) < 6 &&
      svgRef.current &&
      Array.isArray(sheet?.plot_box) &&
      sheet.plot_box.length >= 4 &&
      Number(sheet?.units_per_ft) > 0
    ) {
      const rect = svgRef.current.getBoundingClientRect();
      const localX = e.clientX - rect.left;
      const localY = e.clientY - rect.top;
      const svgX = (localX - transform.tx) / transform.k;
      const svgY = (localY - transform.ty) / transform.k;
      const [px, py, , ph] = sheet.plot_box.map(Number);
      const upf = Number(sheet.units_per_ft);
      const x_ft = Number(((svgX - px) / upf).toFixed(2));
      const y_ft = Number(((py + ph - svgY) / upf).toFixed(2));
      const hitRoom = sheetRooms.find((r) => {
        if (!Array.isArray(r.box) || r.box.length < 4) return false;
        const [rx, ry, rw, rh] = r.box.map(Number);
        return svgX >= rx && svgX <= rx + rw && svgY >= ry && svgY <= ry + rh;
      });
      setPendingPin({
        x_ft,
        y_ft,
        room_id: hitRoom?.id,
        room_name: hitRoom?.name,
      });
      setPinMode(false);
      setPanelCollapsed(false);
      setPanelTab('comments');
    }
    pointerDownPosRef.current = null;
    pointersRef.current.delete(e.pointerId);
    if (pointersRef.current.size < 2) pinchDistRef.current = null;
    if (pointersRef.current.size === 0) dragRef.current = null;
  };

  const handleWheel = (e: React.WheelEvent<SVGSVGElement>) => {
    if (e.ctrlKey || e.metaKey) {
      e.preventDefault();
      zoomAtPoint(e.deltaY < 0 ? 1.15 : 0.87, e.clientX, e.clientY);
    } else {
      // Plain wheel = vertical scroll (shift = horizontal)
      setTransform((prev) => {
        const ch = canvasSize.h || 560;
        const minTy = Math.min(12, ch - sheetH * prev.k - 12);
        const nextTy = Math.min(12, Math.max(minTy, prev.ty - (e.shiftKey ? 0 : e.deltaY)));
        const nextTx = e.shiftKey ? prev.tx - e.deltaY : prev.tx;
        return { ...prev, tx: nextTx, ty: nextTy };
      });
    }
  };

  const toggleFullscreen = async () => {
    if (!workspaceRef.current) return;
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else await workspaceRef.current.requestFullscreen();
    } catch {
      // ignore
    }
  };

  const handleTextScaleChange = (next: TextScale) => {
    setTextScale(next);
    try {
      localStorage.setItem(TEXT_SCALE_KEY, String(next));
    } catch {
      // ignore
    }
  };

  const handleDownloadSvg = async () => {
    if (!projectId || svgDownloading) return;
    setSvgDownloading(true);
    try {
      const blob = await apiService.downloadPlanSheetSvg(projectId, {
        floor: floorIdx,
        furnished,
        text: textScale,
        version,
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      const floorSlug = String(sheet?.label || 'floor')
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, '_');
      a.href = url;
      a.download = `${projectId}_${floorSlug}.svg`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } finally {
      setSvgDownloading(false);
    }
  };

  const parsedSvg = useMemo(() => parseInnerSvgElement(sheet?.svg || ''), [sheet?.svg]);

  useEffect(() => {
    const host = innerSvgHostRef.current;
    if (!host) return;
    host.replaceChildren();
    if (!parsedSvg.svgNode) return;
    for (const child of Array.from(parsedSvg.svgNode.childNodes)) {
      host.appendChild(document.importNode(child, true));
    }
  }, [parsedSvg]);

  // Match room details from planModel for Room Inspector
  const modelFloor = useMemo(() => {
    const mFloors: any[] = Array.isArray(planModel?.floors) ? planModel.floors : [];
    return mFloors[floorIdx] || mFloors[0] || null;
  }, [planModel, floorIdx]);

  const selectedRoom = sheetRooms.find((r) => r.id === selectedRoomId) || null;
  const hoveredRoom = sheetRooms.find((r) => r.id === hoveredRoomId) || null;

  const selectedModelRoom = useMemo(() => {
    if (!selectedRoom || !modelFloor) return null;
    return (modelFloor.rooms || []).find((r: any) => r.id === selectedRoom.id) || null;
  }, [modelFloor, selectedRoom]);

  const selectedRoomDoors = useMemo(() => {
    if (!selectedRoom || !modelFloor) return [];
    return (modelFloor.doors || []).filter(
      (d: any) => d.room_id === selectedRoom.id || d.from_id === selectedRoom.id
    );
  }, [modelFloor, selectedRoom]);

  const selectedRoomWindows = useMemo(() => {
    if (!selectedRoom || !modelFloor) return [];
    const tags = Array.isArray(selectedModelRoom?.windows) ? selectedModelRoom.windows : [];
    return (modelFloor.windows || []).filter(
      (w: any) => tags.includes(w.tag) || w.room_id === selectedRoom.id
    );
  }, [modelFloor, selectedModelRoom, selectedRoom]);

  const selectedRoomFurniture = useMemo(() => {
    if (!selectedRoom || !modelFloor) return [];
    return (modelFloor.furniture || []).filter((f: any) => f.room_id === selectedRoom.id);
  }, [modelFloor, selectedRoom]);

  const techImg =
    technicalDrawingUrl ||
    design?.images?.ground_furnishing ||
    design?.images?.ground ||
    design?.images?.composite;

  if (loading && !sheet) {
    return (
      <Card padding="md" className="space-y-3 bg-white">
        <div className="flex items-center gap-2 text-xs text-slate-500">
          <Loader2 className="h-4 w-4 text-accent animate-spin" />
          <span>Preparing technical drawing…</span>
        </div>
        <Skeleton className="h-[520px] w-full" />
      </Card>
    );
  }

  if (error && !sheet) {
    return (
      <Card padding="lg" className="space-y-3 bg-white">
        <p className="text-xs text-danger">{error}</p>
        <Button
          variant="secondary"
          size="sm"
          onClick={() => void loadSheet(floorIdx, furnished, textScale)}
          leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
        >
          Retry
        </Button>
      </Card>
    );
  }

  return (
    <div
      ref={workspaceRef}
      className="flex flex-col bg-[#EEF0F3] border border-line rounded-[12px] overflow-hidden"
    >
      {/* One-row 44px Toolbar */}
      <div className="h-11 px-3 glass-panel bg-white border-b border-line flex items-center justify-between gap-2 overflow-x-auto shrink-0">
        {/* Floor tabs */}
        <div className="flex items-center gap-1 bg-[#FAF8F5] p-0.5 rounded-[7px] border border-line shrink-0">
          {floors.map((fl, idx) => {
            const fIndex = Number(fl.index ?? idx);
            return (
              <button
                key={fIndex}
                type="button"
                onClick={() => {
                  setFloorIdx(fIndex);
                  setSelectedRoomId(null);
                }}
                className={`px-2.5 py-1 rounded-[5px] text-[11px] font-semibold cursor-pointer transition-colors whitespace-nowrap ${fIndex === floorIdx ? 'bg-ink-900 text-white' : 'text-ink-700 hover:bg-white'
                  }`}
              >
                {fl.label || `Floor ${fIndex + 1}`}
              </button>
            );
          })}
        </div>

        {/* Text size + Furniture toggle */}
        <div className="flex items-center gap-1.5 shrink-0">
          <div className="inline-flex items-center rounded-[6px] border border-line bg-[#FAF8F5] p-0.5 text-[11px]">
            {(
              [
                { val: 1.25, label: 'A−' },
                { val: 1.5, label: 'A' },
                { val: 1.85, label: 'A+' },
              ] as Array<{ val: TextScale; label: string }>
            ).map((item) => (
              <button
                key={item.val}
                type="button"
                onClick={() => handleTextScaleChange(item.val)}
                aria-pressed={textScale === item.val}
                title={`Sheet text size ${item.val}x`}
                className={`px-2 py-0.5 rounded-[4px] font-semibold cursor-pointer transition-colors ${textScale === item.val
                  ? 'bg-ink-900 text-white'
                  : 'text-ink-700 hover:bg-white'
                  }`}
              >
                {item.label}
              </button>
            ))}
          </div>

          <button
            type="button"
            onClick={() => setFurnished((v) => !v)}
            aria-pressed={furnished}
            className={`px-2 py-1 rounded-[6px] text-[11px] font-medium inline-flex items-center gap-1 border cursor-pointer whitespace-nowrap ${furnished
              ? 'bg-accent-soft border-accent/40 text-accent'
              : 'bg-white border-line text-slate-500 hover:text-ink-900'
              }`}
          >
            <Sofa className="h-3 w-3" />
            <span>Furniture</span>
          </button>
        </div>

        {/* View / Zoom / Downloads / Collapse */}
        <div className="flex items-center gap-1 shrink-0">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setSelectedRoomId(null);
              userZoomedRef.current = true;
              animateToTransform(fitWidthTransform());
            }}
            title="Fit width (W)"
          >
            Fit width
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setSelectedRoomId(null);
              userZoomedRef.current = false;
              animateToTransform(fitPageTransform());
            }}
            title="Fit page (F)"
          >
            Fit page
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setSelectedRoomId(null);
              userZoomedRef.current = false;
              animateToTransform(fitPageTransform());
            }}
            title="Reset to 100%"
          >
            100%
          </Button>
          <Button variant="ghost" size="sm" onClick={() => zoomAtPoint(0.8)} aria-label="Zoom out">
            <ZoomOut className="h-3.5 w-3.5" />
          </Button>
          <span className="font-mono text-[11px] w-11 text-center tabular-nums text-ink-700">
            {relativePct}%
          </span>
          <Button variant="ghost" size="sm" onClick={() => zoomAtPoint(1.25)} aria-label="Zoom in">
            <ZoomIn className="h-3.5 w-3.5" />
          </Button>
          <Button variant="ghost" size="sm" onClick={toggleFullscreen} aria-label="Fullscreen">
            {isFullscreen ? <Minimize2 className="h-3.5 w-3.5" /> : <Maximize2 className="h-3.5 w-3.5" />}
          </Button>

          {onSwitchTo3D && (
            <Button variant="secondary" size="sm" onClick={onSwitchTo3D} leftIcon={<Box className="h-3.5 w-3.5" />}>
              2D ⇄ 3D
            </Button>
          )}
          <Button
            variant="secondary"
            size="sm"
            loading={svgDownloading}
            onClick={() => void handleDownloadSvg()}
            leftIcon={<Download className="h-3.5 w-3.5" />}
          >
            SVG
          </Button>
          {techImg && (
            <Button
              variant="secondary"
              size="sm"
              onClick={() => setTechModalOpen(true)}
              leftIcon={<Printer className="h-3.5 w-3.5" />}
            >
              PNG / Print
            </Button>
          )}
          <Button
            variant={panelTab === 'comments' && !panelCollapsed ? 'primary' : 'secondary'}
            size="sm"
            onClick={() => {
              if (!panelCollapsed && panelTab === 'comments') {
                setPanelCollapsed(true);
              } else {
                setPanelCollapsed(false);
                setPanelTab('comments');
              }
            }}
            leftIcon={<MessageSquare className="h-3.5 w-3.5" />}
          >
            Comments ({commentsData?.open ?? 0} open)
          </Button>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => setPanelCollapsed((c) => !c)}
            aria-label={panelCollapsed ? 'Show room panel' : 'Collapse room panel'}
          >
            {panelCollapsed ? <ChevronsLeft className="h-4 w-4" /> : <ChevronsRight className="h-4 w-4" />}
          </Button>
        </div>
      </div>

      {/* Main Split: Technical Sheet Canvas + Collapsible 320px Right Panel */}
      <div className="flex flex-col md:flex-row flex-1 min-h-0">
        {/* Canvas */}
        <div
          ref={canvasHostRef}
          className="paper-sheet-preserve relative w-full h-[calc(100vh-240px)] min-h-[380px] md:h-[calc(100vh-204px)] md:min-h-[540px] md:flex-1 bg-[#EEF0F3] select-none touch-none overflow-hidden shrink-0"
        >
          <svg
            ref={svgRef}
            width="100%"
            height="100%"
            className="block w-full h-full cursor-grab active:cursor-grabbing"
            onWheel={handleWheel}
            onPointerDown={handlePointerDown}
            onPointerMove={handlePointerMove}
            onPointerUp={handlePointerUp}
            onPointerCancel={handlePointerUp}
            onDoubleClick={() => {
              setSelectedRoomId(null);
              userZoomedRef.current = false;
              animateToTransform(fitPageTransform());
            }}
          >
            <defs>
              <filter id="tech-sheet-shadow" x="-8%" y="-8%" width="116%" height="116%">
                <feDropShadow dx="0" dy="3" stdDeviation="6" floodColor="#0F1B2D" floodOpacity="0.14" />
              </filter>
            </defs>

            <g
              transform={`translate(${transform.tx}, ${transform.ty}) scale(${transform.k})`}
              style={{ willChange: 'transform' }}
            >
              {/* White sheet with soft shadow */}
              <rect
                x={0}
                y={0}
                width={sheetW}
                height={sheetH}
                fill="#FFFFFF"
                filter="url(#tech-sheet-shadow)"
              />

              {/* Original Technical Drawing Sheet SVG */}
              <svg
                ref={innerSvgHostRef}
                x={0}
                y={0}
                width={sheetW}
                height={sheetH}
                viewBox={parsedSvg.viewBox}
              />

              {/* Room interactive overlay rects */}
              {sheetRooms.map((room) => {
                if (!Array.isArray(room.box) || room.box.length < 4) return null;
                const [rx, ry, rw, rh] = room.box;
                const isSelected = selectedRoomId === room.id;
                const isHovered = hoveredRoomId === room.id;
                return (
                  <rect
                    key={room.id}
                    x={rx}
                    y={ry}
                    width={rw}
                    height={rh}
                    fill={
                      isSelected
                        ? 'rgba(37, 99, 235, 0.10)'
                        : isHovered
                          ? 'rgba(37, 99, 235, 0.08)'
                          : 'transparent'
                    }
                    stroke={isSelected || isHovered ? '#2563EB' : 'transparent'}
                    strokeWidth={(isSelected ? 2.5 : 2) / Math.max(0.1, transform.k)}
                    className={pinMode ? 'cursor-crosshair' : 'cursor-pointer'}
                    onMouseEnter={() => setHoveredRoomId(room.id)}
                    onMouseLeave={() => setHoveredRoomId((cur) => (cur === room.id ? null : cur))}
                    onClick={(e) => {
                      if (pinMode) return;
                      e.stopPropagation();
                      handleSelectRoom(room);
                    }}
                  />
                );
              })}

              {/* Review Comment Pins (current floor) */}
              {Array.isArray(sheet?.plot_box) &&
                sheet.plot_box.length >= 4 &&
                Number(sheet?.units_per_ft) > 0 &&
                (() => {
                  const [px, py, , ph] = sheet.plot_box.map(Number);
                  const upf = Number(sheet.units_per_ft);
                  const tops = (commentsData?.items || []).filter((c) => !c.parent_id && c.pin);
                  const pinScale = 1 / Math.max(0.2, transform.k);
                  return (
                    <>
                      {tops.map((c, idx) => {
                        if (Number(c.floor ?? 0) !== Number(floorIdx)) return null;
                        const cx = px + Number(c.pin.x_ft) * upf;
                        const cy = py + ph - Number(c.pin.y_ft) * upf;
                        const isResolved = c.status === 'resolved';
                        const isHighlighted = hoveredCommentId === c.id || selectedCommentId === c.id;
                        const fill = isResolved ? '#94A3B8' : isHighlighted ? '#C88A3B' : '#0F766E';
                        return (
                          <g
                            key={c.id}
                            transform={`translate(${cx}, ${cy}) scale(${pinScale})`}
                            className="cursor-pointer"
                            onMouseEnter={() => setHoveredCommentId(c.id)}
                            onMouseLeave={() => setHoveredCommentId((cur) => (cur === c.id ? null : cur))}
                            onClick={(e) => {
                              e.stopPropagation();
                              setSelectedCommentId(c.id);
                              setPanelCollapsed(false);
                              setPanelTab('comments');
                            }}
                          >
                            <circle
                              r={isHighlighted ? 13 : 11}
                              fill={fill}
                              stroke="#FFFFFF"
                              strokeWidth={2}
                            />
                            <text
                              textAnchor="middle"
                              dominantBaseline="central"
                              fill="#FFFFFF"
                              fontSize={10}
                              fontWeight={700}
                            >
                              {idx + 1}
                            </text>
                          </g>
                        );
                      })}
                      {pendingPin && (
                        <g
                          transform={`translate(${px + pendingPin.x_ft * upf}, ${py + ph - pendingPin.y_ft * upf}) scale(${pinScale})`}
                        >
                          <circle r={12} fill="#C88A3B" stroke="#FFFFFF" strokeWidth={2} />
                          <text
                            textAnchor="middle"
                            dominantBaseline="central"
                            fill="#FFFFFF"
                            fontSize={11}
                            fontWeight={700}
                          >
                            +
                          </text>
                        </g>
                      )}
                    </>
                  );
                })()}
            </g>
          </svg>

          {/* Hover Tooltip */}
          {hoveredRoom && (
            <div className="pointer-events-none absolute top-3 left-3 px-2.5 py-1.5 rounded-[6px] bg-ink-900/90 text-white text-[11px] shadow-sm">
              {hoveredRoom.name} · {formatFeetInches(hoveredRoom.w_ft)} × {formatFeetInches(hoveredRoom.l_ft)} ·{' '}
              {Math.round(hoveredRoom.area_sqft)} sq ft
            </div>
          )}

          {/* Loading / Updating Overlays */}
          {(loading || updatingOverlay) && (
            <div className="absolute inset-0 bg-white/75 backdrop-blur-[1px] flex items-center justify-center z-20">
              <div className="px-4 py-2.5 rounded-[10px] bg-white border border-line shadow-md flex items-center gap-2.5 text-xs font-semibold text-ink-900">
                <Loader2 className="h-4 w-4 text-accent animate-spin" />
                <span>{updatingOverlay ? 'Updating your design…' : 'Preparing technical drawing…'}</span>
              </div>
            </div>
          )}
        </div>

        {/* Right Panel (320px desktop, collapsible, bottom sheet on mobile) */}
        {!panelCollapsed && (
          <aside className="w-full md:w-[320px] shrink-0 bg-white border-t md:border-t-0 md:border-l border-line flex flex-col max-h-[380px] md:max-h-[calc(100vh-225px)] overflow-y-auto p-3.5 space-y-3">
            <div className="grid grid-cols-2 gap-1 p-0.5 rounded-[8px] bg-paper border border-line text-xs shrink-0">
              <button
                type="button"
                onClick={() => setPanelTab('rooms')}
                className={`py-1.5 rounded-[6px] font-semibold cursor-pointer ${
                  panelTab === 'rooms' ? 'bg-ink-900 text-white' : 'text-ink-700 hover:text-ink-900'
                }`}
              >
                Rooms ({sheetRooms.length})
              </button>
              <button
                type="button"
                onClick={() => setPanelTab('comments')}
                className={`py-1.5 rounded-[6px] font-semibold cursor-pointer ${
                  panelTab === 'comments' ? 'bg-ink-900 text-white' : 'text-ink-700 hover:text-ink-900'
                }`}
              >
                Comments ({commentsData?.open ?? 0})
              </button>
            </div>

            {panelTab === 'comments' ? (
              <PlanCommentsPanel
                projectId={projectId}
                floorIdx={floorIdx}
                currentVersion={version}
                comments={commentsData?.items || []}
                myRole={commentsData?.my_role || 'reviewer'}
                loading={commentsLoading}
                error={commentsError}
                pinMode={pinMode}
                onTogglePinMode={() => setPinMode((v) => !v)}
                pendingPin={pendingPin}
                onClearPin={() => setPendingPin(null)}
                hoveredCommentId={hoveredCommentId}
                selectedCommentId={selectedCommentId}
                onHoverComment={setHoveredCommentId}
                onSelectComment={(c) => {
                  setSelectedCommentId(c.id);
                  if (c.floor !== null && c.floor !== undefined && Number(c.floor) !== floorIdx) {
                    setFloorIdx(Number(c.floor));
                  }
                }}
                onRefresh={loadComments}
              />
            ) : (
            <>
            {/* Room Inspector */}
            <div className="space-y-2.5">
              <div className="flex items-center justify-between border-b border-line pb-2">
                <h3 className="text-xs font-bold text-ink-900">
                  {selectedRoom ? selectedRoom.name : 'Room Inspector'}
                </h3>
                {selectedRoom && (
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedRoomId(null);
                      animateToTransform(fitWidthTransform());
                    }}
                    className="text-[11px] text-accent hover:underline cursor-pointer"
                  >
                    Fit width
                  </button>
                )}
              </div>

              {!selectedRoom ? (
                <p className="text-xs text-slate-500">
                  Click any room on the technical sheet or in the list below to zoom in and inspect its dimensions, doors, windows, and furniture.
                </p>
              ) : (
                <div className="space-y-2.5 text-xs">
                  <div className="grid grid-cols-2 gap-2">
                    <div className="p-2 rounded bg-[#FAF8F5] border border-line">
                      <span className="text-[10px] text-slate-500 block">Size</span>
                      <strong className="font-mono text-ink-900">
                        {formatFeetInches(selectedRoom.w_ft)} × {formatFeetInches(selectedRoom.l_ft)}
                      </strong>
                    </div>
                    <div className="p-2 rounded bg-[#FAF8F5] border border-line">
                      <span className="text-[10px] text-slate-500 block">Area</span>
                      <strong className="font-mono text-ink-900">
                        {Math.round(selectedRoom.area_sqft)} sq ft
                      </strong>
                    </div>
                  </div>
                  <div>
                    <p className="font-semibold text-ink-700 mb-0.5">Doors ({selectedRoomDoors.length})</p>
                    {selectedRoomDoors.length === 0 ? (
                      <p className="text-[11px] text-slate-500">None</p>
                    ) : (
                      selectedRoomDoors.map((d: any, i: number) => (
                        <p key={i} className="text-[11px] text-slate-600">
                          • {d.tag || 'Door'} — {d.width_ft}&apos; {d.door_type ? `(${d.door_type})` : ''}
                        </p>
                      ))
                    )}
                  </div>
                  <div>
                    <p className="font-semibold text-ink-700 mb-0.5">Windows ({selectedRoomWindows.length})</p>
                    {selectedRoomWindows.length === 0 ? (
                      <p className="text-[11px] text-slate-500">None</p>
                    ) : (
                      selectedRoomWindows.map((w: any, i: number) => (
                        <p key={i} className="text-[11px] text-slate-600">
                          • {w.tag || 'Window'} — {w.width_ft}&apos; {w.window_type ? `(${w.window_type})` : ''}
                        </p>
                      ))
                    )}
                  </div>
                  <div>
                    <p className="font-semibold text-ink-700 mb-1">Furniture ({selectedRoomFurniture.length})</p>
                    {selectedRoomFurniture.length === 0 ? (
                      <p className="text-[11px] text-slate-500">None</p>
                    ) : (
                      <div className="flex flex-wrap gap-1">
                        {selectedRoomFurniture.map((f: any, i: number) => (
                          <Badge key={i} tone="neutral">
                            {f.name || f.type}
                          </Badge>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>

            {/* Room List (plain names) */}
            <div className="space-y-2 pt-2 border-t border-line">
              <div className="flex items-center justify-between">
                <h3 className="text-xs font-bold text-ink-900">Rooms ({sheetRooms.length})</h3>
              </div>
              <div className="space-y-1">
                {sheetRooms.map((r) => {
                  const active = selectedRoomId === r.id;
                  return (
                    <button
                      key={r.id}
                      type="button"
                      onMouseEnter={() => setHoveredRoomId(r.id)}
                      onMouseLeave={() => setHoveredRoomId((cur) => (cur === r.id ? null : cur))}
                      onClick={() => handleSelectRoom(r)}
                      className={`w-full px-2.5 py-1.5 rounded-[6px] text-left text-xs flex items-center justify-between gap-2 transition-colors cursor-pointer ${active
                        ? 'bg-ink-900 text-white'
                        : hoveredRoomId === r.id
                          ? 'bg-accent-soft text-ink-900'
                          : 'bg-[#FAF8F5] hover:bg-paper text-ink-900'
                        }`}
                    >
                      <span className="truncate font-medium">{r.name}</span>
                      <span
                        className={`font-mono text-[10px] shrink-0 tabular-nums ${active ? 'text-slate-200' : 'text-slate-500'
                          }`}
                      >
                        {formatFeetInches(r.w_ft)}×{formatFeetInches(r.l_ft)}
                      </span>
                    </button>
                  );
                })}
              </div>
            </div>
            </>
            )}
          </aside>
        )}
      </div>

      {/* PNG / Print CAD Sheet Modal */}
      {techImg && (
        <Modal
          open={techModalOpen}
          onClose={() => setTechModalOpen(false)}
          title="Technical CAD Drawing Sheet (PNG / Print)"
          size="lg"
        >
          <div className="space-y-3">
            <TransformWrapper initialScale={1} minScale={0.5} maxScale={4} centerOnInit>
              {({ zoomIn, zoomOut, resetTransform }) => (
                <>
                  <div className="flex items-center justify-end gap-1.5">
                    <Button variant="ghost" size="sm" onClick={() => zoomOut()} aria-label="Zoom out PNG">
                      <ZoomOut className="h-3.5 w-3.5" />
                    </Button>
                    <Button variant="ghost" size="sm" onClick={() => resetTransform()}>
                      100%
                    </Button>
                    <Button variant="ghost" size="sm" onClick={() => zoomIn()} aria-label="Zoom in PNG">
                      <ZoomIn className="h-3.5 w-3.5" />
                    </Button>
                  </div>
                  <div className="paper-sheet-preserve bg-white border border-line rounded-[8px] p-2 max-h-[68vh] overflow-hidden flex justify-center">
                    <TransformComponent wrapperClass="!w-full !h-full" contentClass="flex justify-center">
                      <img src={techImg} alt="Technical CAD floor plan" className="max-w-full h-auto select-none" />
                    </TransformComponent>
                  </div>
                </>
              )}
            </TransformWrapper>
            <div className="flex justify-end gap-2">
              <a href={techImg} target="_blank" rel="noopener noreferrer">
                <Button variant="secondary" size="sm">
                  Open in new tab
                </Button>
              </a>
              <Button variant="primary" size="sm" onClick={() => window.print()}>
                Print
              </Button>
            </div>
          </div>
        </Modal>
      )}
    </div>
  );
};
