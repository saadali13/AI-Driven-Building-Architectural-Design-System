export interface PlanRoom {
  id: string;
  name: string;
  category?: string;
  x_ft: number;
  y_ft: number;
  w_ft: number;
  l_ft: number;
  windows?: string[];
}

export interface PlanFurniture {
  id?: string;
  room_id?: string;
  type?: string;
  name?: string;
  x_ft: number;
  y_ft: number;
  w_ft: number;
  l_ft: number;
  rotation_deg?: number;
}

export interface PlanLabel {
  room_id: string;
  name: string;
  dimensions?: string;
  area_sqft?: number;
  pos?: [number, number];
  rotation?: number;
}

export interface DimensionSegment {
  start: [number, number];
  end: [number, number];
  text: string;
  tier?: string;
}

export interface BoundingBoxFt {
  minX: number;
  minY: number;
  maxX: number;
  maxY: number;
}

export interface PlacedRoomLabel {
  roomId: string;
  cxFt: number;
  cyFt: number;
  lines: string[];
  sizeText?: string;
  areaText?: string;
  rotated: boolean;
  badgeNumber?: number;
  fullName: string;
  fullSize?: string;
  fullArea?: string;
}

const CIRCLED_NUMS = ['①', '②', '③', '④', '⑤', '⑥', '⑦', '⑧', '⑨', '⑩', '⑪', '⑫', '⑬', '⑭', '⑮'];

const SHORT_NAMES: Array<[RegExp, string]> = [
  [/DIRTY\s*KITCHEN/i, 'D.KIT'],
  [/KITCHEN/i, 'KIT'],
  [/DRESSING/i, 'DRESS'],
  [/BATHROOM|BATH/i, 'BATH'],
  [/STAIRWELL|STAIR/i, 'STAIR'],
  [/TV\s*LOUNGE\s*\/?\s*DINING/i, 'LOUNGE'],
  [/TV\s*LOUNGE|LOUNGE/i, 'LOUNGE'],
  [/DRAWING\s*ROOM/i, 'DRAW. RM'],
  [/CAR\s*PORCH/i, 'PORCH'],
  [/REAR\s*LAWN/i, 'R.LAWN'],
  [/FRONT\s*LAWN/i, 'F.LAWN'],
  [/LAWN/i, 'LAWN'],
  [/SIDE\s*PASSAGE/i, 'PASSAGE'],
  [/DRIVEWAY/i, 'DRIVE'],
  [/BEDROOM\s*(\d+)/i, 'BED $1'],
  [/BEDROOM/i, 'BED'],
];

let measureCanvas: HTMLCanvasElement | null = null;
const widthCache = new Map<string, number>();

export function measureTextPx(text: string, font: string): number {
  const key = `${font}|${text}`;
  const cached = widthCache.get(key);
  if (cached !== undefined) return cached;

  let w = text.length * 7;
  if (typeof document !== 'undefined') {
    if (!measureCanvas) measureCanvas = document.createElement('canvas');
    const ctx = measureCanvas.getContext('2d');
    if (ctx) {
      ctx.font = font;
      w = ctx.measureText(text).width;
    }
  }
  widthCache.set(key, w);
  return w;
}

export function formatFeetInches(ft: number): string {
  const totalIn = Math.round(Math.abs(ft) * 12);
  const wholeFt = Math.floor(totalIn / 12);
  const remIn = totalIn % 12;
  return `${wholeFt}'-${remIn}"`;
}

export function getShortRoomName(name: string): string {
  for (const [rx, short] of SHORT_NAMES) {
    if (rx.test(name)) return name.replace(rx, short);
  }
  return name.length > 8 ? `${name.slice(0, 7)}.` : name;
}

function getFurnitureAabb(f: PlanFurniture): { x0: number; y0: number; x1: number; y1: number } {
  const rad = ((Number(f.rotation_deg) || 0) * Math.PI) / 180;
  const c = Math.abs(Math.cos(rad));
  const s = Math.abs(Math.sin(rad));
  const hw = (f.w_ft * c + f.l_ft * s) / 2;
  const hl = (f.w_ft * s + f.l_ft * c) / 2;
  return {
    x0: f.x_ft - hw,
    y0: f.y_ft - hl,
    x1: f.x_ft + hw,
    y1: f.y_ft + hl,
  };
}

function distToBox(px: number, py: number, b: { x0: number; y0: number; x1: number; y1: number }): number {
  const dx = Math.max(b.x0 - px, 0, px - b.x1);
  const dy = Math.max(b.y0 - py, 0, py - b.y1);
  return Math.hypot(dx, dy);
}

/**
 * Sample a 0.5 ft grid inside the room rectangle and pick the point with maximum
 * clearance from room walls AND furniture bounding boxes.
 */
export function findBestLabelPoint(
  room: PlanRoom,
  roomFurniture: PlanFurniture[],
  fallback?: [number, number]
): [number, number] {
  const fBoxes = roomFurniture.map(getFurnitureAabb);
  const step = 0.5;
  const marginX = Math.min(0.6, room.w_ft * 0.2);
  const marginY = Math.min(0.6, room.l_ft * 0.2);
  const startX = room.x_ft + marginX;
  const endX = room.x_ft + room.w_ft - marginX;
  const startY = room.y_ft + marginY;
  const endY = room.y_ft + room.l_ft - marginY;

  let bestScore = -1;
  let bestPt: [number, number] = fallback || [
    room.x_ft + room.w_ft / 2,
    room.y_ft + room.l_ft / 2,
  ];

  for (let x = startX; x <= endX + 0.01; x += step) {
    for (let y = startY; y <= endY + 0.01; y += step) {
      const wallDist = Math.min(
        x - room.x_ft,
        room.x_ft + room.w_ft - x,
        y - room.y_ft,
        room.y_ft + room.l_ft - y
      );
      let furnDist = 999;
      for (const fb of fBoxes) {
        const d = distToBox(x, y, fb);
        if (d < furnDist) furnDist = d;
      }
      const score = Math.min(wallDist, furnDist);
      if (score > bestScore) {
        bestScore = score;
        bestPt = [x, y];
      }
    }
  }
  return bestPt;
}

export function buildAllDimensionChains(
  plotW: number,
  plotL: number,
  rooms: PlanRoom[],
  serverDims: {
    top?: DimensionSegment[];
    bottom?: DimensionSegment[];
    left?: DimensionSegment[];
    right?: DimensionSegment[];
  }
): {
  top: DimensionSegment[];
  bottom: DimensionSegment[];
  left: DimensionSegment[];
  right: DimensionSegment[];
} {
  const buildXChain = (yPos: number, filterFn: (r: PlanRoom) => boolean): DimensionSegment[] => {
    const segs = rooms
      .filter(filterFn)
      .sort((a, b) => a.x_ft - b.x_ft);
    const cuts = new Set<number>([0, plotW]);
    for (const r of segs) {
      cuts.add(Number(r.x_ft.toFixed(3)));
      cuts.add(Number((r.x_ft + r.w_ft).toFixed(3)));
    }
    const sorted = Array.from(cuts).sort((a, b) => a - b);
    const out: DimensionSegment[] = [];
    for (let i = 0; i < sorted.length - 1; i++) {
      const a = sorted[i];
      const b = sorted[i + 1];
      if (b - a >= 0.75) {
        out.push({ start: [a, yPos], end: [b, yPos], text: formatFeetInches(b - a), tier: 'bays' });
      }
    }
    return out;
  };

  const buildYChain = (xPos: number, filterFn: (r: PlanRoom) => boolean): DimensionSegment[] => {
    const segs = rooms
      .filter(filterFn)
      .sort((a, b) => a.y_ft - b.y_ft);
    const cuts = new Set<number>([0, plotL]);
    for (const r of segs) {
      cuts.add(Number(r.y_ft.toFixed(3)));
      cuts.add(Number((r.y_ft + r.l_ft).toFixed(3)));
    }
    const sorted = Array.from(cuts).sort((a, b) => a - b);
    const out: DimensionSegment[] = [];
    for (let i = 0; i < sorted.length - 1; i++) {
      const a = sorted[i];
      const b = sorted[i + 1];
      if (b - a >= 0.75) {
        out.push({ start: [xPos, a], end: [xPos, b], text: formatFeetInches(b - a), tier: 'bays' });
      }
    }
    return out;
  };

  const bottomBays: DimensionSegment[] =
    (serverDims.bottom || []).filter((d) => d.tier !== 'overall').length > 0
      ? (serverDims.bottom || []).map((d) =>
          d.tier === 'overall' ? { ...d, start: [d.start[0], -5.0] as [number, number], end: [d.end[0], -5.0] as [number, number] } : { ...d, start: [d.start[0], -2.5] as [number, number], end: [d.end[0], -2.5] as [number, number] }
        )
      : [
          ...buildXChain(-2.5, (r) => r.y_ft <= 12),
          { start: [0, -5.0], end: [plotW, -5.0], text: formatFeetInches(plotW), tier: 'overall' },
        ];
  if (!bottomBays.some((d) => d.tier === 'overall')) {
    bottomBays.push({ start: [0, -5.0], end: [plotW, -5.0], text: formatFeetInches(plotW), tier: 'overall' });
  }

  const topBays: DimensionSegment[] = [
    ...buildXChain(plotL + 2.5, (r) => r.y_ft + r.l_ft >= plotL - 16),
    { start: [0, plotL + 5.0], end: [plotW, plotL + 5.0], text: formatFeetInches(plotW), tier: 'overall' },
  ];

  const leftBays: DimensionSegment[] = [
    ...buildYChain(-2.5, (r) => r.x_ft <= 8),
    { start: [-5.0, 0], end: [-5.0, plotL], text: formatFeetInches(plotL), tier: 'overall' },
  ];

  const rightBays: DimensionSegment[] = [
    ...buildYChain(plotW + 2.5, (r) => r.x_ft + r.w_ft >= plotW - 12),
    { start: [plotW + 5.0, 0], end: [plotW + 5.0, plotL], text: formatFeetInches(plotL), tier: 'overall' },
  ];

  return { top: topBays, bottom: bottomBays, left: leftBays, right: rightBays };
}

export function computeDrawingBounds(
  plotW: number,
  plotL: number,
  dims: { top: DimensionSegment[]; bottom: DimensionSegment[]; left: DimensionSegment[]; right: DimensionSegment[] }
): BoundingBoxFt {
  let minX = 0;
  let minY = 0;
  let maxX = plotW;
  let maxY = plotL;

  const all = [...dims.top, ...dims.bottom, ...dims.left, ...dims.right];
  for (const d of all) {
    minX = Math.min(minX, d.start[0], d.end[0]);
    maxX = Math.max(maxX, d.start[0], d.end[0]);
    minY = Math.min(minY, d.start[1], d.end[1]);
    maxY = Math.max(maxY, d.start[1], d.end[1]);
  }

  // Extra space for dimension labels outside tier 2 + gate label below y=0
  minX -= 2.2;
  maxX += 2.2;
  minY -= 2.2;
  maxY += 2.2;

  const spanX = maxX - minX;
  const spanY = maxY - minY;
  return {
    minX: minX - spanX * 0.04,
    maxX: maxX + spanX * 0.04,
    minY: minY - spanY * 0.04,
    maxY: maxY + spanY * 0.04,
  };
}

interface RectBox {
  x0: number;
  y0: number;
  x1: number;
  y1: number;
}

function overlaps(a: RectBox, b: RectBox): boolean {
  return a.x0 < b.x1 && a.x1 > b.x0 && a.y0 < b.y1 && a.y1 > b.y0;
}

export function computeFittedRoomLabels(
  rooms: PlanRoom[],
  labels: PlanLabel[],
  furniture: PlanFurniture[],
  pxPerFt: number,
  zoomRatio: number,
  plotL: number,
  tx: number,
  ty: number
): PlacedRoomLabel[] {
  const fontFamily = "Inter, system-ui, -apple-system, sans-serif";
  const nameFont = `600 13px ${fontFamily}`;
  const sizeFont = `500 11.5px ${fontFamily}`;
  const areaFont = `400 11px ${fontFamily}`;

  const placed: PlacedRoomLabel[] = [];
  const occupiedBoxes: RectBox[] = [];
  let badgeCounter = 0;

  // Include unified/outdoor labels that don't have a matching room rect (e.g. SIDE PASSAGE)
  const roomMap = new Map(rooms.map((r) => [r.id, r]));
  const items: Array<{ room: PlanRoom; label?: PlanLabel }> = rooms.map((r) => ({
    room: r,
    label: labels.find((l) => l.room_id === r.id),
  }));
  for (const l of labels) {
    if (!roomMap.has(l.room_id) && Array.isArray(l.pos)) {
      const isVertical = l.rotation === 90 || /PASSAGE/i.test(l.name);
      const synthRoom: PlanRoom = {
        id: l.room_id,
        name: l.name,
        category: 'outdoor',
        x_ft: isVertical ? l.pos[0] - 2.5 : l.pos[0] - 5,
        y_ft: isVertical ? l.pos[1] - 20 : l.pos[1] - 3,
        w_ft: isVertical ? 5 : 10,
        l_ft: isVertical ? 40 : 6,
      };
      items.push({ room: synthRoom, label: l });
    }
  }

  for (const { room, label } of items) {
    const roomFurn = furniture.filter((f) => f.room_id === room.id);
    const [wx, wy] = findBestLabelPoint(room, roomFurn, label?.pos);
    const sx = wx * pxPerFt + tx;
    const sy = (plotL - wy) * pxPerFt + ty;

    const availW = Math.max(12, (room.w_ft - 0.8) * pxPerFt);
    const availH = Math.max(12, (room.l_ft - 0.8) * pxPerFt);

    const fullName = label?.name || room.name;
    const fullSize = label?.dimensions || `${formatFeetInches(room.w_ft)} × ${formatFeetInches(room.l_ft)}`;
    const areaVal = label?.area_sqft ?? room.w_ft * room.l_ft;
    const fullArea = `${Math.round(areaVal)} sq ft`;

    const nameW = measureTextPx(fullName, nameFont);
    const sizeW = measureTextPx(fullSize, sizeFont);
    const areaW = measureTextPx(fullArea, areaFont);

    const isNarrowStrip =
      (room.category === 'outdoor' || /PASSAGE|DRIVEWAY/i.test(fullName)) &&
      nameW > availW &&
      availH > availW * 1.4;

    if (isNarrowStrip) {
      const showSize = sizeW <= availH && availW >= 26;
      const boxW = showSize ? 28 : 16;
      const boxH = Math.min(availH, Math.max(nameW, showSize ? sizeW : 0) + 6);
      const rect: RectBox = {
        x0: sx - boxW / 2,
        y0: sy - boxH / 2,
        x1: sx + boxW / 2,
        y1: sy + boxH / 2,
      };
      if (!occupiedBoxes.some((b) => overlaps(b, rect))) {
        occupiedBoxes.push(rect);
        placed.push({
          roomId: room.id,
          cxFt: wx,
          cyFt: wy,
          lines: [fullName],
          sizeText: showSize ? fullSize : undefined,
          rotated: true,
          fullName,
          fullSize,
          fullArea,
        });
      }
      continue;
    }

    let lines: string[] = [fullName];
    let usedW = nameW;
    let lineCount = 1;

    if (nameW > availW) {
      const words = fullName.split(/\s+/);
      if (words.length >= 2) {
        const mid = Math.ceil(words.length / 2);
        const l1 = words.slice(0, mid).join(' ');
        const l2 = words.slice(mid).join(' ');
        const w2 = Math.max(measureTextPx(l1, nameFont), measureTextPx(l2, nameFont));
        if (w2 <= availW && availH >= 32) {
          lines = [l1, l2];
          usedW = w2;
          lineCount = 2;
        }
      }
      if (usedW > availW) {
        const short = getShortRoomName(fullName);
        const shortW = measureTextPx(short, nameFont);
        if (shortW <= availW) {
          lines = [short];
          usedW = shortW;
          lineCount = 1;
        } else {
          // Badge fallback
          const num = ++badgeCounter;
          const circ = CIRCLED_NUMS[num - 1] || String(num);
          const rect: RectBox = { x0: sx - 10, y0: sy - 10, x1: sx + 10, y1: sy + 10 };
          occupiedBoxes.push(rect);
          placed.push({
            roomId: room.id,
            cxFt: wx,
            cyFt: wy,
            lines: [circ],
            rotated: false,
            badgeNumber: num,
            fullName,
            fullSize,
            fullArea,
          });
          continue;
        }
      }
    }

    const nameH = lineCount * 15;
    const canShowSize = sizeW <= availW && nameH + 14 <= availH;
    const canShowArea = zoomRatio >= 1.2 && canShowSize && areaW <= availW && nameH + 28 <= availH;

    const totalW = Math.max(usedW, canShowSize ? sizeW : 0, canShowArea ? areaW : 0);
    const totalH = nameH + (canShowSize ? 14 : 0) + (canShowArea ? 13 : 0);

    const rect: RectBox = {
      x0: sx - totalW / 2 - 2,
      y0: sy - totalH / 2 - 2,
      x1: sx + totalW / 2 + 2,
      y1: sy + totalH / 2 + 2,
    };

    if (occupiedBoxes.some((b) => overlaps(b, rect))) {
      // Collision fallback: try without size/area or badge
      const compactRect: RectBox = {
        x0: sx - usedW / 2 - 1,
        y0: sy - nameH / 2 - 1,
        x1: sx + usedW / 2 + 1,
        y1: sy + nameH / 2 + 1,
      };
      if (!occupiedBoxes.some((b) => overlaps(b, compactRect))) {
        occupiedBoxes.push(compactRect);
        placed.push({
          roomId: room.id,
          cxFt: wx,
          cyFt: wy,
          lines,
          rotated: false,
          fullName,
          fullSize,
          fullArea,
        });
      } else {
        const num = ++badgeCounter;
        const circ = CIRCLED_NUMS[num - 1] || String(num);
        placed.push({
          roomId: room.id,
          cxFt: wx,
          cyFt: wy,
          lines: [circ],
          rotated: false,
          badgeNumber: num,
          fullName,
          fullSize,
          fullArea,
        });
      }
      continue;
    }

    occupiedBoxes.push(rect);
    placed.push({
      roomId: room.id,
      cxFt: wx,
      cyFt: wy,
      lines,
      sizeText: canShowSize ? fullSize : undefined,
      areaText: canShowArea ? fullArea : undefined,
      rotated: false,
      fullName,
      fullSize,
      fullArea,
    });
  }

  return placed;
}
