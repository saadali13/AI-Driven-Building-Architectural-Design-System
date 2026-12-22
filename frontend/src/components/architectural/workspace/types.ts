export type ToolType =
  | 'select'
  | 'wall'
  | 'room'
  | 'door'
  | 'window'
  | 'measure'
  | 'text'
  | 'furniture'
  | 'stairs'
  | 'grid';

export type UnitSystem = 'imperial' | 'metric';

export interface SelectedObject {
  type: 'room' | 'door' | 'window' | 'wall';
  data: any;
}

export interface CanvasTransform {
  zoom: number;
  panX: number;
  panY: number;
}

export interface RulerPoint {
  x: number;
  y: number;
}

export interface FloorPlanWorkspaceProps {
  projectId?: string;
  layoutJson?: any;
  backendDesign?: any;
  projectTitle?: string;
  style?: string;
  plotPreset?: string;
  initialFloorIndex?: number;
  onFloorChange?: (level: number) => void;
  onSave?: () => void;
  onExportDxf?: () => void;
  onExportPng?: () => void;
  isSaving?: boolean;
  className?: string;
}

/**
 * Format decimal feet into architectural feet and inches: e.g. 14.5 -> 14'-6"
 */
export function formatFtIn(val: number): string {
  if (isNaN(val)) return '0\'-0"';
  const isNeg = val < 0;
  const absVal = Math.abs(val);
  const ft = Math.floor(absVal);
  const ins = Math.round((absVal - ft) * 12);
  if (ins === 12) {
    return `${isNeg ? '-' : ''}${ft + 1}'-0"`;
  }
  return `${isNeg ? '-' : ''}${ft}'-${ins}"`;
}

/**
 * Format decimal feet into meters: e.g. 10 ft -> 3.05 m
 */
export function formatMeters(valInFeet: number): string {
  if (isNaN(valInFeet)) return '0.00 m';
  const m = valInFeet * 0.3048;
  return `${m.toFixed(2)} m`;
}

/**
 * Format square feet into formatted sq ft and sq m: e.g. 1500 sq ft (139.35 sq m)
 */
export function formatArea(sqft: number, unit: UnitSystem = 'imperial'): string {
  if (isNaN(sqft)) return '0 sq ft';
  if (unit === 'metric') {
    const sqm = sqft * 0.092903;
    return `${sqm.toFixed(1)} m²`;
  }
  return `${Math.round(sqft).toLocaleString()} sq ft`;
}
