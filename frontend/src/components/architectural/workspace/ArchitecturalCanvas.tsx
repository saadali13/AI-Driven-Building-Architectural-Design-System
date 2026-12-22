import React, { useState, useRef, useEffect, useCallback, useMemo } from 'react';
import {
  SelectedObject,
  UnitSystem,
  ToolType,
  RulerPoint,
  formatFtIn,
  formatMeters,
  formatArea,
} from './types';

interface ArchitecturalCanvasProps {
  drawingModel?: any;
  floorData: any;
  plotWidthFt: number;
  plotLengthFt: number;
  frontSetbackFt?: number;
  rearSetbackFt?: number;
  sideSetbackFt?: number;
  activeTool: ToolType;
  selectedObject: SelectedObject | null;
  onSelectObject: (obj: SelectedObject | null) => void;
  showGrid: boolean;
  showDimensions: boolean;
  showFurniture: boolean;
  unit: UnitSystem;
  zoom: number;
  onZoomChange: (zoom: number) => void;
  onCursorMove: (coords: { x: number; y: number } | null) => void;
}

const MIN_ZOOM = 0.25;
const MAX_ZOOM = 12.0;
const BASE_CANVAS_WIDTH = 1200;
const BASE_CANVAS_HEIGHT = 1600;

export const ArchitecturalCanvas: React.FC<ArchitecturalCanvasProps> = ({
  drawingModel,
  floorData,
  plotWidthFt = 25,
  plotLengthFt = 45,
  frontSetbackFt = 5,
  rearSetbackFt = 5,
  sideSetbackFt = 0,
  activeTool,
  selectedObject,
  onSelectObject,
  showGrid,
  showDimensions,
  showFurniture,
  unit,
  zoom,
  onZoomChange,
  onCursorMove,
}) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const svgRef = useRef<SVGSVGElement>(null);

  // Pan offsets in pixels
  const [pan, setPan] = useState<{ x: number; y: number }>({ x: 0, y: 0 });
  const [isPanning, setIsPanning] = useState(false);
  const panStartRef = useRef<{ x: number; y: number }>({ x: 0, y: 0 });
  const isSpacePressedRef = useRef(false);

  // Interactive Caliper / Measure tool state
  const [measurePoints, setMeasurePoints] = useState<RulerPoint[]>([]);
  const [measureHoverPoint, setMeasureHoverPoint] = useState<RulerPoint | null>(null);

  const rooms: any[] = useMemo(() => {
    if (Array.isArray(floorData?.rooms) && floorData.rooms.length > 0) {
      return floorData.rooms;
    }
    return Array.isArray(drawingModel?.rooms) ? drawingModel.rooms : [];
  }, [floorData, drawingModel]);

  const doors: any[] = useMemo(() => {
    const raw = (Array.isArray(floorData?.doors) && floorData.doors.length > 0)
      ? floorData.doors
      : (Array.isArray(drawingModel?.doors) ? drawingModel.doors : []);
    return raw.map((d: any) => {
      if (d.orient) return d;
      const wall = String(d.wall || 'south').toLowerCase();
      const isH = wall.includes('north') || wall.includes('south');
      const x = Number(d.x_ft ?? d.x ?? 0);
      const y = Number(d.y_ft ?? d.y ?? 0);
      const w = Number(d.width_ft ?? d.width ?? d.w_ft ?? 3.0);
      return {
        ...d,
        orient: isH ? 'h' : 'v',
        coord: isH ? y : x,
        s: isH ? x : y,
        e: isH ? x + w : y + w,
        width: w,
        into: 1,
        hinge: 's',
      };
    });
  }, [floorData, drawingModel]);

  const windows: any[] = useMemo(() => {
    const raw = (Array.isArray(floorData?.windows) && floorData.windows.length > 0)
      ? floorData.windows
      : (Array.isArray(drawingModel?.windows) ? drawingModel.windows : []);
    return raw.map((w: any) => {
      if (w.orient) return w;
      const wall = String(w.wall || 'south').toLowerCase();
      const isH = wall.includes('north') || wall.includes('south');
      const x = Number(w.x_ft ?? w.x ?? 0);
      const y = Number(w.y_ft ?? w.y ?? 0);
      const width = Number(w.width_ft ?? w.width ?? w.w_ft ?? 4.0);
      return {
        ...w,
        orient: isH ? 'h' : 'v',
        coord: isH ? y : x,
        s: isH ? x : y,
        e: isH ? x + width : y + width,
        width,
      };
    });
  }, [floorData, drawingModel]);

  const furnitureList: any[] = useMemo(() => {
    if (Array.isArray(floorData?.furniture) && floorData.furniture.length > 0) {
      return floorData.furniture;
    }
    return Array.isArray(drawingModel?.furniture) ? drawingModel.furniture : [];
  }, [floorData, drawingModel]);

  // CAD to SVG Geometry calculations:
  // We place the plot centered inside a virtual drawing box
  const marginX = 140;
  const marginY = 160;
  const availW = BASE_CANVAS_WIDTH - marginX * 2;
  const availH = BASE_CANVAS_HEIGHT - marginY * 2;

  const scale = useMemo(() => {
    const pw = Math.max(10, plotWidthFt);
    const pl = Math.max(15, plotLengthFt);
    return Math.min(availW / pw, availH / pl);
  }, [plotWidthFt, plotLengthFt, availW, availH]);

  const drawW = plotWidthFt * scale;
  const drawH = plotLengthFt * scale;
  const originX = (BASE_CANVAS_WIDTH - drawW) / 2;
  const originY = (BASE_CANVAS_HEIGHT - drawH) / 2;

  // Transform CAD feet coords (South-West origin) to SVG pixel coords (Top-Left origin)
  const cadToSvgX = useCallback(
    (cadX: number) => originX + cadX * scale,
    [originX, scale]
  );

  const cadToSvgY = useCallback(
    (cadY: number, cadL: number = 0) =>
      originY + (plotLengthFt - (cadY + cadL)) * scale,
    [originY, plotLengthFt, scale]
  );

  // Inverse: Transform SVG pixel coords back to CAD feet coords
  const svgToCadCoords = useCallback(
    (svgX: number, svgY: number): { x: number; y: number } | null => {
      const relX = (svgX - originX) / scale;
      const relY = plotLengthFt - (svgY - originY) / scale;
      if (relX < -2 || relX > plotWidthFt + 2 || relY < -2 || relY > plotLengthFt + 2) {
        return null;
      }
      return {
        x: Math.max(0, Math.min(plotWidthFt, Math.round(relX * 10) / 10)),
        y: Math.max(0, Math.min(plotLengthFt, Math.round(relY * 10) / 10)),
      };
    },
    [originX, originY, scale, plotLengthFt, plotWidthFt]
  );

  // Reset / Center to Viewport
  const fitToScreen = useCallback(() => {
    onZoomChange(1.0);
    setPan({ x: 0, y: 0 });
  }, [onZoomChange]);

  // Keybindings for Spacebar Pan, Zoom hotkeys
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;
      if (e.code === 'Space') {
        isSpacePressedRef.current = true;
      }
      if (e.key === '0') {
        e.preventDefault();
        fitToScreen();
      }
      if (e.key === '+' || e.key === '=') {
        e.preventDefault();
        onZoomChange(Math.min(MAX_ZOOM, +(zoom * 1.25).toFixed(2)));
      }
      if (e.key === '-' || e.key === '_') {
        e.preventDefault();
        onZoomChange(Math.max(MIN_ZOOM, +(zoom / 1.25).toFixed(2)));
      }
      if (e.key === 'Escape') {
        setMeasurePoints([]);
        onSelectObject(null);
      }
    };

    const handleKeyUp = (e: KeyboardEvent) => {
      if (e.code === 'Space') {
        isSpacePressedRef.current = false;
        setIsPanning(false);
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    window.addEventListener('keyup', handleKeyUp);
    return () => {
      window.removeEventListener('keydown', handleKeyDown);
      window.removeEventListener('keyup', handleKeyUp);
    };
  }, [zoom, onZoomChange, fitToScreen, onSelectObject]);

  // Mouse Wheel Zoom centered on cursor
  const handleWheel = (e: React.WheelEvent) => {
    e.preventDefault();
    const container = containerRef.current;
    if (!container) return;

    const rect = container.getBoundingClientRect();
    const mouseX = e.clientX - rect.left - rect.width / 2;
    const mouseY = e.clientY - rect.top - rect.height / 2;

    const factor = e.deltaY < 0 ? 1.15 : 1 / 1.15;
    const nextZoom = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, +(zoom * factor).toFixed(3)));
    if (nextZoom === zoom) return;

    const ratio = nextZoom / zoom;
    setPan((prev) => ({
      x: mouseX - (mouseX - prev.x) * ratio,
      y: mouseY - (mouseY - prev.y) * ratio,
    }));
    onZoomChange(nextZoom);
  };

  // Mouse Pan Handlers
  const handleMouseDown = (e: React.MouseEvent) => {
    if (e.button === 1 || isSpacePressedRef.current || activeTool === 'wall') {
      e.preventDefault();
      setIsPanning(true);
      panStartRef.current = { x: e.clientX - pan.x, y: e.clientY - pan.y };
      return;
    }

    // Measure tool click handler
    if (activeTool === 'measure') {
      const svg = svgRef.current;
      if (!svg) return;
      const pt = svg.createSVGPoint();
      pt.x = e.clientX;
      pt.y = e.clientY;
      const ctm = svg.getScreenCTM();
      if (!ctm) return;
      const svgP = pt.matrixTransform(ctm.inverse());
      const cad = svgToCadCoords(svgP.x, svgP.y);
      if (cad) {
        if (measurePoints.length >= 2) {
          setMeasurePoints([cad]);
        } else {
          setMeasurePoints((prev) => [...prev, cad]);
        }
      }
    }
  };

  const handleMouseMove = (e: React.MouseEvent) => {
    if (isPanning) {
      setPan({
        x: e.clientX - panStartRef.current.x,
        y: e.clientY - panStartRef.current.y,
      });
      return;
    }

    // Convert mouse position to CAD coordinates for live status bar
    const svg = svgRef.current;
    if (!svg) return;
    const pt = svg.createSVGPoint();
    pt.x = e.clientX;
    pt.y = e.clientY;
    const ctm = svg.getScreenCTM();
    if (!ctm) return;
    const svgP = pt.matrixTransform(ctm.inverse());
    const cad = svgToCadCoords(svgP.x, svgP.y);
    onCursorMove(cad);

    if (activeTool === 'measure' && measurePoints.length === 1 && cad) {
      setMeasureHoverPoint(cad);
    }
  };

  const handleMouseUp = () => {
    setIsPanning(false);
  };

  const fmtDim = (val: number) => {
    return unit === 'imperial' ? formatFtIn(val) : formatMeters(val);
  };

  // Calculate clear wall thicknesses (9" exterior = 0.75ft, 4.5" interior = 0.375ft)
  const extWallThickPx = Math.max(3, 0.75 * scale);
  const intWallThickPx = Math.max(2, 0.375 * scale);

  return (
    <div
      ref={containerRef}
      onWheel={handleWheel}
      onMouseDown={handleMouseDown}
      onMouseMove={handleMouseMove}
      onMouseUp={handleMouseUp}
      onMouseLeave={() => {
        setIsPanning(false);
        onCursorMove(null);
      }}
      className={`relative w-full h-full flex-1 overflow-hidden bg-[#F1F5F3] select-none ${
        isPanning || isSpacePressedRef.current ? 'cursor-grab active:cursor-grabbing' : 'cursor-default'
      }`}
    >
      <div
        className="w-full h-full flex items-center justify-center transition-transform duration-75 ease-out origin-center"
        style={{
          transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
        }}
      >
        <svg
          ref={svgRef}
          viewBox={`0 0 ${BASE_CANVAS_WIDTH} ${BASE_CANVAS_HEIGHT}`}
          className="w-[1200px] h-[1600px] shadow-2xl bg-white rounded-lg border border-[#DCE7DE]"
          style={{ imageRendering: 'crisp-edges' }}
        >
          <defs>
            {/* Architectural 1ft Minor and 5ft Major Drafting Grid */}
            <pattern
              id="gridMinor"
              width={Math.max(4, 1.0 * scale)}
              height={Math.max(4, 1.0 * scale)}
              patternUnits="userSpaceOnUse"
            >
              <rect
                width={Math.max(4, 1.0 * scale)}
                height={Math.max(4, 1.0 * scale)}
                fill="none"
                stroke="#F1F5F3"
                strokeWidth="0.8"
              />
            </pattern>
            <pattern
              id="gridMajor"
              width={Math.max(20, 5.0 * scale)}
              height={Math.max(20, 5.0 * scale)}
              patternUnits="userSpaceOnUse"
            >
              <rect
                width={Math.max(20, 5.0 * scale)}
                height={Math.max(20, 5.0 * scale)}
                fill="url(#gridMinor)"
              />
              <path
                d={`M ${Math.max(20, 5.0 * scale)} 0 L 0 0 0 ${Math.max(20, 5.0 * scale)}`}
                fill="none"
                stroke="#E2E8F0"
                strokeWidth="1.2"
              />
            </pattern>

            {/* Masonry 45-degree Hatching Pattern for Solid Brick Walls */}
            <pattern
              id="wallHatch"
              width="8"
              height="8"
              patternTransform="rotate(45 0 0)"
              patternUnits="userSpaceOnUse"
            >
              <line x1="0" y1="0" x2="0" y2="8" stroke="#334155" strokeWidth="1.2" />
            </pattern>

            {/* Open-To-Sky (OTS) & Ventilation Void Cross-Hatch */}
            <pattern
              id="otsCrossHatch"
              width="14"
              height="14"
              patternUnits="userSpaceOnUse"
            >
              <path d="M 0 0 L 14 14 M 14 0 L 0 14" stroke="#94A3B8" strokeWidth="0.8" />
            </pattern>
          </defs>

          {/* LAYER 1: ARCHITECTURAL DRAFTING BACKGROUND */}
          <rect
            width={BASE_CANVAS_WIDTH}
            height={BASE_CANVAS_HEIGHT}
            fill="#FFFFFF"
          />
          {showGrid && (
            <rect
              width={BASE_CANVAS_WIDTH}
              height={BASE_CANVAS_HEIGHT}
              fill="url(#gridMajor)"
            />
          )}

          {/* LAYER 2: PLOT BOUNDARIES & MANDATORY SETBACK LINES */}
          <g id="plot_envelope">
            {/* Outer Plot Boundary */}
            <rect
              x={originX}
              y={originY}
              width={drawW}
              height={drawH}
              fill="none"
              stroke="#0F172A"
              strokeWidth="2.8"
            />

            {/* Front Mandatory Setback Line (South) */}
            {frontSetbackFt > 0 && (
              <g>
                <line
                  x1={originX}
                  y1={originY + drawH - frontSetbackFt * scale}
                  x2={originX + drawW}
                  y2={originY + drawH - frontSetbackFt * scale}
                  stroke="#E11D48"
                  strokeWidth="1.4"
                  strokeDasharray="6 3"
                />
                <text
                  x={originX + 12}
                  y={originY + drawH - frontSetbackFt * scale - 4}
                  fill="#E11D48"
                  fontSize="9.5"
                  fontWeight="bold"
                  fontFamily="JetBrains Mono, monospace"
                >
                  FRONT SETBACK LINE ({fmtDim(frontSetbackFt)})
                </text>
              </g>
            )}

            {/* Rear Mandatory Setback Line (North) */}
            {rearSetbackFt > 0 && (
              <g>
                <line
                  x1={originX}
                  y1={originY + rearSetbackFt * scale}
                  x2={originX + drawW}
                  y2={originY + rearSetbackFt * scale}
                  stroke="#E11D48"
                  strokeWidth="1.4"
                  strokeDasharray="6 3"
                />
                <text
                  x={originX + 12}
                  y={originY + rearSetbackFt * scale + 12}
                  fill="#E11D48"
                  fontSize="9.5"
                  fontWeight="bold"
                  fontFamily="JetBrains Mono, monospace"
                >
                  REAR SETBACK LINE ({fmtDim(rearSetbackFt)})
                </text>
              </g>
            )}

            {/* Side Setback Lines (East/West) */}
            {sideSetbackFt > 0 && (
              <>
                <line
                  x1={originX + sideSetbackFt * scale}
                  y1={originY}
                  x2={originX + sideSetbackFt * scale}
                  y2={originY + drawH}
                  stroke="#E11D48"
                  strokeWidth="1.4"
                  strokeDasharray="6 3"
                />
                <line
                  x1={originX + drawW - sideSetbackFt * scale}
                  y1={originY}
                  x2={originX + drawW - sideSetbackFt * scale}
                  y2={originY + drawH}
                  stroke="#E11D48"
                  strokeWidth="1.4"
                  strokeDasharray="6 3"
                />
              </>
            )}
          </g>

          {/* LAYER 3: ROOMS, BOUNDARIES, FILLS & INTERACTION */}
          <g id="rooms_layer">
            {rooms.map((r: any, idx: number) => {
              const rx = Number(r.x_ft || r.x || 0);
              const ry = Number(r.y_ft || r.y || 0);
              const rw = Number(r.w_ft || r.width || 10);
              const rl = Number(r.l_ft || r.length || 10);

              const svgX = cadToSvgX(rx);
              const svgY = cadToSvgY(ry, rl);
              const svgW = rw * scale;
              const svgH = rl * scale;

              const cat = String(r.category || r.type || '').toLowerCase();
              const nameUpper = String(r.name || 'ROOM').toUpperCase();

              const isOts = cat === 'ots' || nameUpper.includes('OTS') || nameUpper.includes('SHAFT');
              const isLawn = cat === 'outdoor' || nameUpper.includes('LAWN') || nameUpper.includes('GARDEN');
              const isPorch = cat === 'porch' || nameUpper.includes('PORCH') || nameUpper.includes('GARAGE');
              const isStair = cat === 'stair' || nameUpper.includes('STAIR') || nameUpper.includes('MUMTY');
              const isBath = cat === 'bath' || nameUpper.includes('BATH') || nameUpper.includes('POWDER');
              const isKitchen = cat === 'kitchen' || nameUpper.includes('KITCHEN');
              const isBed = cat === 'bedroom' || nameUpper.includes('BED');

              const isSelected = selectedObject?.type === 'room' && selectedObject.data?.id === r.id;

              // Color Fills
              let fillColor = '#FFFFFF';
              if (isOts) fillColor = 'url(#otsCrossHatch)';
              else if (isLawn) fillColor = '#F4F8F4';
              else if (isPorch) fillColor = '#F8FAFB';
              else if (isBath) fillColor = '#F5F9FC';
              else if (isKitchen) fillColor = '#FDFCF7';
              else if (isBed) fillColor = '#FEFDF8';

              return (
                <g
                  key={r.id || idx}
                  onClick={(e) => {
                    e.stopPropagation();
                    onSelectObject({ type: 'room', data: r });
                  }}
                  className="cursor-pointer group"
                >
                  {/* Room Base Polygon */}
                  <rect
                    x={svgX}
                    y={svgY}
                    width={svgW}
                    height={svgH}
                    fill={fillColor}
                    stroke={isSelected ? '#2563EB' : '#0F172A'}
                    strokeWidth={isSelected ? '3.5' : isLawn || isPorch ? '1.2' : '2.0'}
                    strokeDasharray={isLawn || isPorch ? '6 4' : undefined}
                    className="transition-colors group-hover:fill-emerald-50/40"
                  />

                  {/* Double-Line Walls for Enclosed Rooms */}
                  {!isLawn && !isPorch && !isOts && svgW > extWallThickPx * 2.5 && svgH > extWallThickPx * 2.5 && (
                    <g>
                      {/* Outer Masonry Solid Wall Band */}
                      <rect
                        x={svgX}
                        y={svgY}
                        width={svgW}
                        height={svgH}
                        fill="url(#wallHatch)"
                        stroke="#0F172A"
                        strokeWidth="1.8"
                      />
                      {/* Inner Clear Room Cutout */}
                      <rect
                        x={svgX + extWallThickPx}
                        y={svgY + extWallThickPx}
                        width={svgW - extWallThickPx * 2}
                        height={svgH - extWallThickPx * 2}
                        fill={fillColor}
                        stroke="#0F172A"
                        strokeWidth="1.2"
                      />

                      {/* Structural Corner RCC Columns (9" x 9" minimum) */}
                      <rect x={svgX} y={svgY} width={extWallThickPx} height={extWallThickPx} fill="#0F172A" />
                      <rect x={svgX + svgW - extWallThickPx} y={svgY} width={extWallThickPx} height={extWallThickPx} fill="#0F172A" />
                      <rect x={svgX} y={svgY + svgH - extWallThickPx} width={extWallThickPx} height={extWallThickPx} fill="#0F172A" />
                      <rect x={svgX + svgW - extWallThickPx} y={svgY + svgH - extWallThickPx} width={extWallThickPx} height={extWallThickPx} fill="#0F172A" />
                    </g>
                  )}

                  {/* Staircase Step Treads & Circulation Arrow */}
                  {isStair && (
                    <g>
                      {[1, 2, 3, 4, 5, 6, 7, 8, 9].map((step) => {
                        const stepY = svgY + extWallThickPx + (step * (svgH - extWallThickPx * 2)) / 10;
                        return (
                          <line
                            key={step}
                            x1={svgX + extWallThickPx}
                            y1={stepY}
                            x2={svgX + svgW - extWallThickPx}
                            y2={stepY}
                            stroke="#475569"
                            strokeWidth="1.2"
                          />
                        );
                      })}
                      {/* Central Walking Line with Arrow */}
                      <line
                        x1={svgX + svgW / 2}
                        y1={svgY + svgH - extWallThickPx - 8}
                        x2={svgX + svgW / 2}
                        y2={svgY + extWallThickPx + 8}
                        stroke="#2563EB"
                        strokeWidth="1.5"
                      />
                      <polygon
                        points={`${svgX + svgW / 2},${svgY + extWallThickPx + 4} ${svgX + svgW / 2 - 4},${svgY + extWallThickPx + 12} ${svgX + svgW / 2 + 4},${svgY + extWallThickPx + 12}`}
                        fill="#2563EB"
                      />
                      <text
                        x={svgX + svgW / 2 + 8}
                        y={svgY + svgH / 2}
                        fill="#2563EB"
                        fontSize="9"
                        fontWeight="bold"
                        fontFamily="JetBrains Mono, monospace"
                      >
                        UP
                      </text>
                    </g>
                  )}

                  {/* LAYER 4: FURNITURE CAD BLOCKS (Wall-Hugging & Collision-Checked) */}
                  {showFurniture && (!furnitureList || furnitureList.length === 0) && (
                    <g opacity="0.85">
                      {/* Bed Blocks */}
                      {isBed && svgW > 45 && svgH > 45 && (
                        <g>
                          <rect
                            x={svgX + svgW * 0.22}
                            y={svgY + extWallThickPx + 4}
                            width={svgW * 0.56}
                            height={Math.min(svgH * 0.52, 6.5 * scale)}
                            fill="#FFFFFF"
                            stroke="#1E293B"
                            strokeWidth="1.2"
                            rx="2"
                          />
                          {/* Pillows */}
                          <rect
                            x={svgX + svgW * 0.26}
                            y={svgY + extWallThickPx + 6}
                            width={svgW * 0.2}
                            height={1.5 * scale}
                            fill="#E2E8F0"
                            stroke="#334155"
                            strokeWidth="0.8"
                            rx="1"
                          />
                          <rect
                            x={svgX + svgW * 0.54}
                            y={svgY + extWallThickPx + 6}
                            width={svgW * 0.2}
                            height={1.5 * scale}
                            fill="#E2E8F0"
                            stroke="#334155"
                            strokeWidth="0.8"
                            rx="1"
                          />
                          {/* Wardrobe */}
                          <rect
                            x={svgX + extWallThickPx + 2}
                            y={svgY + svgH - extWallThickPx - 2.2 * scale}
                            width={svgW * 0.45}
                            height={1.8 * scale}
                            fill="#F8FAFC"
                            stroke="#1E293B"
                            strokeWidth="1.0"
                          />
                        </g>
                      )}

                      {/* Kitchen Counters & Hob */}
                      {isKitchen && (
                        <g>
                          <rect
                            x={svgX + extWallThickPx}
                            y={svgY + extWallThickPx}
                            width={svgW - extWallThickPx * 2}
                            height={2.0 * scale}
                            fill="#F8FAFC"
                            stroke="#1E293B"
                            strokeWidth="1.1"
                          />
                          {/* 2-Burner Gas Hob */}
                          <circle cx={svgX + extWallThickPx + 1.2 * scale} cy={svgY + extWallThickPx + 1.0 * scale} r={0.35 * scale} fill="none" stroke="#0F172A" strokeWidth="1" />
                          <circle cx={svgX + extWallThickPx + 2.2 * scale} cy={svgY + extWallThickPx + 1.0 * scale} r={0.35 * scale} fill="none" stroke="#0F172A" strokeWidth="1" />
                        </g>
                      )}

                      {/* Car in Porch */}
                      {isPorch && svgW > 40 && svgH > 60 && (
                        <rect
                          x={svgX + svgW * 0.22}
                          y={svgY + svgH * 0.15}
                          width={svgW * 0.56}
                          height={svgH * 0.7}
                          rx="10"
                          fill="#F1F5F9"
                          stroke="#0F172A"
                          strokeWidth="1.4"
                        />
                      )}
                    </g>
                  )}

                  {/* ROOM BADGE & DIMENSIONS WITH ARCHITECTURAL TEXT HALO (NO OPAQUE WHITE BOXES) */}
                  <g transform={`translate(${svgX + svgW / 2}, ${svgY + svgH / 2})`}>
                    {/* Enforce minimum on-screen pixel height holding across zoom levels (TASK L5) */}
                    {(() => {
                      const minPxOnScreen = 10.5;
                      const zoomAdj = Math.max(0.35, zoom);
                      const baseNameFs = Math.max(minPxOnScreen / zoomAdj, 9.5);
                      const maxFitName = Math.min(svgW * 0.16, svgH * 0.24);
                      const nameFs = Math.min(maxFitName, Math.max(baseNameFs, 8.5));

                      const baseDimFs = Math.max((minPxOnScreen * 0.8) / zoomAdj, 8.0);
                      const maxFitDim = Math.min(svgW * 0.13, svgH * 0.20);
                      const dimFs = Math.min(maxFitDim, Math.max(baseDimFs, 7.0));

                      return (
                        <>
                          <text
                            y={-3}
                            textAnchor="middle"
                            fill="#0F172A"
                            stroke="#FFFFFF"
                            strokeWidth="3.5"
                            strokeLinejoin="round"
                            style={{ paintOrder: 'stroke fill' }}
                            fontSize={nameFs}
                            fontWeight="bold"
                            fontFamily="JetBrains Mono, monospace"
                          >
                            {nameUpper}
                          </text>
                          <text
                            y={11}
                            textAnchor="middle"
                            fill="#334155"
                            stroke="#FFFFFF"
                            strokeWidth="2.8"
                            strokeLinejoin="round"
                            style={{ paintOrder: 'stroke fill' }}
                            fontSize={dimFs}
                            fontFamily="JetBrains Mono, monospace"
                          >
                            {fmtDim(rw)} &times; {fmtDim(rl)}
                          </text>
                        </>
                      );
                    })()}
                  </g>
                </g>
              );
            })}
          </g>

          {/* LAYER 4.2: CATALOG FURNITURE BLOCKS FROM CANONICAL DRAWING MODEL */}
          {showFurniture && furnitureList && furnitureList.length > 0 && (
            <g id="catalog_furniture_layer" opacity="0.9">
              {furnitureList.map((it: any, idx: number) => {
                const fx = Number(it.x_ft ?? it.x ?? 0);
                const fy = Number(it.y_ft ?? it.y ?? 0);
                const fw = Number(it.w_ft ?? it.width ?? 0);
                const fl = Number(it.l_ft ?? it.length ?? 0);
                const svgFX = cadToSvgX(fx);
                const svgFY = cadToSvgY(fy, fl);
                const svgFW = fw * scale;
                const svgFL = fl * scale;
                const cx = svgFX + svgFW / 2;
                const cy = svgFY + svgFL / 2;
                const prims = it.primitives || {};
                return (
                  <g key={it.id || idx} className="catalog-furniture-item">
                    <rect
                      x={svgFX}
                      y={svgFY}
                      width={svgFW}
                      height={svgFL}
                      fill="#F8FAFC"
                      stroke="#334155"
                      strokeWidth="1.0"
                      rx="2"
                    />
                    {Array.isArray(prims.detail_rects) &&
                      prims.detail_rects.map((dr: number[], dIdx: number) => (
                        <rect
                          key={dIdx}
                          x={cx + dr[0] * scale}
                          y={cy - dr[3] * scale}
                          width={(dr[2] - dr[0]) * scale}
                          height={(dr[3] - dr[1]) * scale}
                          fill="#FFFFFF"
                          stroke="#475569"
                          strokeWidth="0.8"
                          rx="1"
                        />
                      ))}
                    {Array.isArray(prims.detail_circles) &&
                      prims.detail_circles.map((dc: number[], cIdx: number) => (
                        <circle
                          key={cIdx}
                          cx={cx + dc[0] * scale}
                          cy={cy - dc[1] * scale}
                          r={dc[2] * scale}
                          fill="#FFFFFF"
                          stroke="#475569"
                          strokeWidth="0.8"
                        />
                      ))}
                    {Array.isArray(prims.detail_lines) &&
                      prims.detail_lines.map((dl: any[], lIdx: number) => (
                        <line
                          key={lIdx}
                          x1={cx + dl[0][0] * scale}
                          y1={cy - dl[0][1] * scale}
                          x2={cx + dl[1][0] * scale}
                          y2={cy - dl[1][1] * scale}
                          stroke="#475569"
                          strokeWidth="0.8"
                        />
                      ))}
                  </g>
                );
              })}
            </g>
          )}

          {/* LAYER 4.5: CANONICAL WALL POCHE (HOLES PRESERVED VIA EVENODD) */}
          {drawingModel?.walls && drawingModel.walls.length > 0 && (
            <g id="canonical_wall_poche_layer">
              {drawingModel.walls.map((w: any, idx: number) => {
                const ext = w.exterior || w.polygon || [];
                const ints = w.interiors || [];
                if (!ext || ext.length < 3) return null;
                let dStr = `M ${ext.map((pt: [number, number]) => `${cadToSvgX(pt[0])} ${cadToSvgY(pt[1])}`).join(' L ')} Z`;
                for (const ring of ints) {
                  if (ring.length >= 3) {
                    dStr += ` M ${ring.map((pt: [number, number]) => `${cadToSvgX(pt[0])} ${cadToSvgY(pt[1])}`).join(' L ')} Z`;
                  }
                }
                return (
                  <path
                    key={idx}
                    d={dStr}
                    fill={w.fill || '#1E293B'}
                    stroke="#0F172A"
                    strokeWidth="1.2"
                    fillRule="evenodd"
                  />
                );
              })}
            </g>
          )}

          {/* LAYER 5: ARCHITECTURAL DOORS WITH ACCURATE SWEPT ARCS */}
          <g id="doors_layer">
            {doors.map((door: any, idx: number) => {
              const orient = String(door.orient || 'h').toLowerCase();
              const coord = Number(door.coord || 0);
              const s = Number(door.s || 0);
              const e = Number(door.e || s + 3.0);
              const w = Number(door.width || e - s || 3.0);
              const into = Number(door.into || 1);
              const hinge = String(door.hinge || 's').toLowerCase();
              const isDouble = door.kind === 'main_double';

              const dW = w * scale;
              const isSelected = selectedObject?.type === 'door' && selectedObject.data?.id === door.id;

              if (orient === 'h') {
                const wallX = cadToSvgX(s);
                const wallY = cadToSvgY(coord);
                const hingeX = hinge === 's' ? wallX : wallX + dW;
                const leafEndY = wallY - into * dW;

                return (
                  <g
                    key={door.id || idx}
                    onClick={(ev) => {
                      ev.stopPropagation();
                      onSelectObject({ type: 'door', data: door });
                    }}
                    className="cursor-pointer"
                  >
                    {/* Clear Wall Cutout */}
                    <rect
                      x={wallX}
                      y={wallY - extWallThickPx / 2}
                      width={dW}
                      height={extWallThickPx}
                      fill="#FFFFFF"
                    />

                    {/* Door Leaf (Straight Line) */}
                    <line
                      x1={hingeX}
                      y1={wallY}
                      x2={hingeX}
                      y2={leafEndY}
                      stroke={isSelected ? '#2563EB' : '#0F172A'}
                      strokeWidth={isSelected ? '2.5' : '1.8'}
                    />

                    {/* Swept Arc (Dashed Quarter Circle) */}
                    <path
                      d={`M ${hingeX} ${leafEndY} A ${dW} ${dW} 0 0 ${into > 0 ? (hinge === 's' ? 1 : 0) : hinge === 's' ? 0 : 1} ${
                        hinge === 's' ? wallX + dW : wallX
                      } ${wallY}`}
                      fill="none"
                      stroke={isSelected ? '#2563EB' : '#475569'}
                      strokeWidth="1.2"
                      strokeDasharray="4 3"
                    />

                    {/* Hinge Anchor Dot */}
                    <circle cx={hingeX} cy={wallY} r="2.5" fill="#0F172A" />
                  </g>
                );
              } else {
                // Vertical Door along X = coord
                const wallX = cadToSvgX(coord);
                const wallY = cadToSvgY(e);
                const hingeY = hinge === 's' ? wallY + dW : wallY;
                const leafEndX = wallX + into * dW;

                return (
                  <g
                    key={door.id || idx}
                    onClick={(ev) => {
                      ev.stopPropagation();
                      onSelectObject({ type: 'door', data: door });
                    }}
                    className="cursor-pointer"
                  >
                    {/* Clear Wall Cutout */}
                    <rect
                      x={wallX - extWallThickPx / 2}
                      y={wallY}
                      width={extWallThickPx}
                      height={dW}
                      fill="#FFFFFF"
                    />

                    {/* Door Leaf */}
                    <line
                      x1={wallX}
                      y1={hingeY}
                      x2={leafEndX}
                      y2={hingeY}
                      stroke={isSelected ? '#2563EB' : '#0F172A'}
                      strokeWidth={isSelected ? '2.5' : '1.8'}
                    />

                    {/* Swept Arc */}
                    <path
                      d={`M ${leafEndX} ${hingeY} A ${dW} ${dW} 0 0 ${into > 0 ? (hinge === 's' ? 0 : 1) : hinge === 's' ? 1 : 0} ${wallX} ${
                        hinge === 's' ? wallY : wallY + dW
                      }`}
                      fill="none"
                      stroke={isSelected ? '#2563EB' : '#475569'}
                      strokeWidth="1.2"
                      strokeDasharray="4 3"
                    />

                    <circle cx={wallX} cy={hingeY} r="2.5" fill="#0F172A" />
                  </g>
                );
              }
            })}
          </g>

          {/* LAYER 6: ARCHITECTURAL WINDOWS (3-Line Glazing Blocks) */}
          <g id="windows_layer">
            {windows.map((win: any, idx: number) => {
              const orient = String(win.orient || 'h').toLowerCase();
              const coord = Number(win.coord || 0);
              const s = Number(win.s || 0);
              const e = Number(win.e || s + 4.0);
              const w = Number(win.width || e - s || 4.0);
              const wPx = w * scale;

              const isSelected = selectedObject?.type === 'window' && selectedObject.data?.id === win.id;

              if (orient === 'h') {
                const wx = cadToSvgX(s);
                const wy = cadToSvgY(coord);
                return (
                  <g
                    key={win.id || idx}
                    onClick={(ev) => {
                      ev.stopPropagation();
                      onSelectObject({ type: 'window', data: win });
                    }}
                    className="cursor-pointer"
                  >
                    {/* Clear Wall Opening */}
                    <rect
                      x={wx}
                      y={wy - extWallThickPx / 2}
                      width={wPx}
                      height={extWallThickPx}
                      fill="#FFFFFF"
                      stroke={isSelected ? '#2563EB' : '#0F172A'}
                      strokeWidth="1"
                    />
                    {/* Outer Sill Line */}
                    <line x1={wx} y1={wy - extWallThickPx / 2} x2={wx + wPx} y2={wy - extWallThickPx / 2} stroke="#0F172A" strokeWidth="1.6" />
                    {/* Inner Sill Line */}
                    <line x1={wx} y1={wy + extWallThickPx / 2} x2={wx + wPx} y2={wy + extWallThickPx / 2} stroke="#0F172A" strokeWidth="1.6" />
                    {/* Central Glazing Glass Pane */}
                    <line x1={wx} y1={wy} x2={wx + wPx} y2={wy} stroke="#0284C7" strokeWidth="1.8" />
                  </g>
                );
              } else {
                const wx = cadToSvgX(coord);
                const wy = cadToSvgY(e);
                return (
                  <g
                    key={win.id || idx}
                    onClick={(ev) => {
                      ev.stopPropagation();
                      onSelectObject({ type: 'window', data: win });
                    }}
                    className="cursor-pointer"
                  >
                    <rect
                      x={wx - extWallThickPx / 2}
                      y={wy}
                      width={extWallThickPx}
                      height={wPx}
                      fill="#FFFFFF"
                      stroke={isSelected ? '#2563EB' : '#0F172A'}
                      strokeWidth="1"
                    />
                    <line x1={wx - extWallThickPx / 2} y1={wy} x2={wx - extWallThickPx / 2} y2={wy + wPx} stroke="#0F172A" strokeWidth="1.6" />
                    <line x1={wx + extWallThickPx / 2} y1={wy} x2={wx + extWallThickPx / 2} y2={wy + wPx} stroke="#0F172A" strokeWidth="1.6" />
                    <line x1={wx} y1={wy} x2={wx} y2={wy + wPx} stroke="#0284C7" strokeWidth="1.8" />
                  </g>
                );
              }
            })}
          </g>

          {/* LAYER 7: ARCHITECTURAL DIMENSION STRINGS */}
          {showDimensions && (
            <g id="dimension_strings" fontFamily="JetBrains Mono, monospace">
              {/* Overall Plot Width (Bottom / Street Frontage) */}
              <g transform={`translate(0, ${originY + drawH + 34})`}>
                <line x1={originX} y1={0} x2={originX + drawW} y2={0} stroke="#0F172A" strokeWidth="1.4" />
                {/* 45-degree Architectural Ticks */}
                <line x1={originX - 4} y1={-4} x2={originX + 4} y2={4} stroke="#0F172A" strokeWidth="1.8" />
                <line x1={originX + drawW - 4} y1={-4} x2={originX + drawW + 4} y2={4} stroke="#0F172A" strokeWidth="1.8" />
                {/* Witness Extension Lines */}
                <line x1={originX} y1={-34} x2={originX} y2={8} stroke="#94A3B8" strokeWidth="0.8" />
                <line x1={originX + drawW} y1={-34} x2={originX + drawW} y2={8} stroke="#94A3B8" strokeWidth="0.8" />
                <text x={originX + drawW / 2} y={16} textAnchor="middle" fill="#0F172A" fontSize="12" fontWeight="bold">
                  OVERALL WIDTH: {fmtDim(plotWidthFt)} (FRONTAGE)
                </text>
              </g>

              {/* Overall Plot Length (Right side) */}
              <g transform={`translate(${originX + drawW + 34}, 0)`}>
                <line x1={0} y1={originY} x2={0} y2={originY + drawH} stroke="#0F172A" strokeWidth="1.4" />
                <line x1={-4} y1={originY - 4} x2={4} y2={originY + 4} stroke="#0F172A" strokeWidth="1.8" />
                <line x1={-4} y1={originY + drawH - 4} x2={4} y2={originY + drawH + 4} stroke="#0F172A" strokeWidth="1.8" />
                {/* Witness lines */}
                <line x1={-34} y1={originY} x2={8} y2={originY} stroke="#94A3B8" strokeWidth="0.8" />
                <line x1={-34} y1={originY + drawH} x2={8} y2={originY + drawH} stroke="#94A3B8" strokeWidth="0.8" />
                <text
                  x={16}
                  y={originY + drawH / 2}
                  textAnchor="middle"
                  fill="#0F172A"
                  fontSize="12"
                  fontWeight="bold"
                  transform={`rotate(90 ${16} ${originY + drawH / 2})`}
                >
                  OVERALL DEPTH: {fmtDim(plotLengthFt)}
                </text>
              </g>

              {/* Front Setback Marker */}
              {frontSetbackFt > 0 && (
                <g transform={`translate(${originX - 28}, 0)`}>
                  <line
                    x1={0}
                    y1={originY + drawH - frontSetbackFt * scale}
                    x2={0}
                    y2={originY + drawH}
                    stroke="#E11D48"
                    strokeWidth="1.2"
                  />
                  <line x1={-3} y1={originY + drawH - frontSetbackFt * scale} x2={3} y2={originY + drawH - frontSetbackFt * scale} stroke="#E11D48" strokeWidth="1.2" />
                  <line x1={-3} y1={originY + drawH} x2={3} y2={originY + drawH} stroke="#E11D48" strokeWidth="1.2" />
                  <text
                    x={-8}
                    y={originY + drawH - (frontSetbackFt * scale) / 2 + 4}
                    textAnchor="end"
                    fill="#E11D48"
                    fontSize="9.5"
                    fontWeight="bold"
                  >
                    {fmtDim(frontSetbackFt)}
                  </text>
                </g>
              )}

              {/* Rear Setback Marker */}
              {rearSetbackFt > 0 && (
                <g transform={`translate(${originX - 28}, 0)`}>
                  <line
                    x1={0}
                    y1={originY}
                    x2={0}
                    y2={originY + rearSetbackFt * scale}
                    stroke="#E11D48"
                    strokeWidth="1.2"
                  />
                  <line x1={-3} y1={originY} x2={3} y2={originY} stroke="#E11D48" strokeWidth="1.2" />
                  <line x1={-3} y1={originY + rearSetbackFt * scale} x2={3} y2={originY + rearSetbackFt * scale} stroke="#E11D48" strokeWidth="1.2" />
                  <text
                    x={-8}
                    y={originY + (rearSetbackFt * scale) / 2 + 4}
                    textAnchor="end"
                    fill="#E11D48"
                    fontSize="9.5"
                    fontWeight="bold"
                  >
                    {fmtDim(rearSetbackFt)}
                  </text>
                </g>
              )}
            </g>
          )}

          {/* LAYER 8: INTERACTIVE CALIPER / MEASUREMENT OVERLAY */}
          {activeTool === 'measure' && (
            <g id="caliper_measure_overlay">
              {measurePoints.map((pt, idx) => (
                <circle
                  key={idx}
                  cx={cadToSvgX(pt.x)}
                  cy={cadToSvgY(pt.y)}
                  r="5"
                  fill="#E11D48"
                  stroke="#FFFFFF"
                  strokeWidth="2"
                />
              ))}

              {/* Line between Point A and Hover / Point B */}
              {measurePoints.length === 1 && measureHoverPoint && (
                <g>
                  <line
                    x1={cadToSvgX(measurePoints[0].x)}
                    y1={cadToSvgY(measurePoints[0].y)}
                    x2={cadToSvgX(measureHoverPoint.x)}
                    y2={cadToSvgY(measureHoverPoint.y)}
                    stroke="#E11D48"
                    strokeWidth="2"
                    strokeDasharray="4 2"
                  />
                  {/* Realtime Measured Distance Badge */}
                  {(() => {
                    const dx = measureHoverPoint.x - measurePoints[0].x;
                    const dy = measureHoverPoint.y - measurePoints[0].y;
                    const distFt = Math.hypot(dx, dy);
                    const midX = (cadToSvgX(measurePoints[0].x) + cadToSvgX(measureHoverPoint.x)) / 2;
                    const midY = (cadToSvgY(measurePoints[0].y) + cadToSvgY(measureHoverPoint.y)) / 2;

                    return (
                      <g transform={`translate(${midX}, ${midY - 12})`}>
                        <rect x="-45" y="-12" width="90" height="24" rx="4" fill="#E11D48" />
                        <text y="4" textAnchor="middle" fill="#FFFFFF" fontSize="10.5" fontWeight="bold" fontFamily="JetBrains Mono, monospace">
                          {fmtDim(distFt)}
                        </text>
                      </g>
                    );
                  })()}
                </g>
              )}

              {measurePoints.length === 2 && (
                <g>
                  <line
                    x1={cadToSvgX(measurePoints[0].x)}
                    y1={cadToSvgY(measurePoints[0].y)}
                    x2={cadToSvgX(measurePoints[1].x)}
                    y2={cadToSvgY(measurePoints[1].y)}
                    stroke="#E11D48"
                    strokeWidth="2.5"
                  />
                  {(() => {
                    const dx = measurePoints[1].x - measurePoints[0].x;
                    const dy = measurePoints[1].y - measurePoints[0].y;
                    const distFt = Math.hypot(dx, dy);
                    const midX = (cadToSvgX(measurePoints[0].x) + cadToSvgX(measurePoints[1].x)) / 2;
                    const midY = (cadToSvgY(measurePoints[0].y) + cadToSvgY(measurePoints[1].y)) / 2;

                    return (
                      <g transform={`translate(${midX}, ${midY - 14})`}>
                        <rect x="-50" y="-14" width="100" height="28" rx="4" fill="#1E293B" stroke="#E11D48" strokeWidth="1.5" />
                        <text y="4" textAnchor="middle" fill="#FFFFFF" fontSize="11" fontWeight="bold" fontFamily="JetBrains Mono, monospace">
                          {fmtDim(distFt)}
                        </text>
                      </g>
                    );
                  })()}
                </g>
              )}
            </g>
          )}

          {/* North Direction Symbol */}
          <g transform={`translate(${BASE_CANVAS_WIDTH - 80}, 60)`}>
            <circle cx="0" cy="0" r="22" fill="#FFFFFF" stroke="#0F172A" strokeWidth="1.4" />
            <polygon points="0,-16 -6,4 0,0 6,4" fill="#0F172A" />
            <text x="0" y="-22" textAnchor="middle" fill="#0F172A" fontSize="12" fontWeight="bold" fontFamily="JetBrains Mono, monospace">
              N
            </text>
          </g>

          {/* Scale Legend (1:100 Graphical Bar) */}
          <g transform={`translate(${originX}, ${BASE_CANVAS_HEIGHT - 40})`} fontFamily="JetBrains Mono, monospace">
            <text x="0" y="-8" fill="#475569" fontSize="10" fontWeight="bold">
              SCALE: 1/8&quot; = 1&apos;-0&quot; (1:100 METRIC EQUIVALENT)
            </text>
            <rect x="0" y="0" width={10 * scale} height="6" fill="#0F172A" />
            <rect x={10 * scale} y="0" width={10 * scale} height="6" fill="#FFFFFF" stroke="#0F172A" strokeWidth="1" />
            <text x="0" y="16" fill="#475569" fontSize="9">0</text>
            <text x={10 * scale} y="16" fill="#475569" fontSize="9">10&apos;</text>
            <text x={20 * scale} y="16" fill="#475569" fontSize="9">20&apos; FT</text>
          </g>
        </svg>
      </div>
    </div>
  );
};
