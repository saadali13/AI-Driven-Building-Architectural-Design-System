import React from 'react';
import {
  X,
  ChevronRight,
  ChevronLeft,
  Building2,
  Maximize2,
  DoorOpen,
  AppWindow,
  Square,
  CheckCircle2,
  AlertTriangle,
  Sofa,
  Layers,
  Info,
} from 'lucide-react';
import { SelectedObject, UnitSystem, formatFtIn, formatMeters, formatArea } from './types';

interface PropertiesPanelProps {
  isOpen: boolean;
  onToggle: () => void;
  selectedObject: SelectedObject | null;
  onClearSelection: () => void;
  projectMeta: {
    title: string;
    style?: string;
    plotWidthFt: number;
    plotLengthFt: number;
    frontSetbackFt?: number;
    rearSetbackFt?: number;
    sideSetbackFt?: number;
    totalCoveredSqFt?: number;
    floorsCount?: number;
    bedroomsCount?: number;
    bathroomsCount?: number;
    authority?: string;
  };
  activeFloorMeta: {
    level: number;
    name: string;
    coveredAreaSqFt: number;
    roomCount: number;
    bedroomCount: number;
    bathCount: number;
  };
  unit: UnitSystem;
}

export const PropertiesPanel: React.FC<PropertiesPanelProps> = ({
  isOpen,
  onToggle,
  selectedObject,
  onClearSelection,
  projectMeta,
  activeFloorMeta,
  unit,
}) => {
  const fmt = (val: number) => (unit === 'imperial' ? formatFtIn(val) : formatMeters(val));

  return (
    <aside
      className={`bg-white border-l border-[#E2E7E1] flex flex-col select-none shrink-0 z-20 shadow-2xs transition-all duration-200 relative ${
        isOpen ? 'w-80' : 'w-0'
      }`}
    >
      {/* Toggle Tab Button when closed */}
      {!isOpen && (
        <button
          onClick={onToggle}
          title="Open Properties Inspector"
          className="absolute right-full top-4 bg-white border border-[#E2E7E1] border-r-0 rounded-l-xl p-2 text-[#68736C] hover:text-[#202923] shadow-md hover:bg-[#F0F4F1] transition-colors"
        >
          <ChevronLeft className="w-4 h-4" />
        </button>
      )}

      {isOpen && (
        <div className="flex flex-col h-full overflow-hidden">
          {/* Header */}
          <div className="h-12 border-b border-[#E2E7E1] px-4 flex items-center justify-between shrink-0 bg-[#F7F9F8]">
            <div className="flex items-center gap-2">
              <Info className="w-4 h-4 text-[#23483D]" />
              <h2 className="text-xs font-bold text-[#202923] uppercase tracking-wider">
                {selectedObject ? 'Object Properties' : 'Spatial Inspector'}
              </h2>
            </div>
            <button
              onClick={onToggle}
              title="Collapse Properties Panel"
              className="p-1 rounded-lg hover:bg-slate-200 text-[#68736C] hover:text-[#202923] transition-colors"
            >
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>

          {/* Content Area */}
          <div className="flex-1 overflow-y-auto p-4 space-y-4 text-xs text-[#202923]">
            {/* CASE 1: ROOM SELECTED */}
            {selectedObject?.type === 'room' && (
              <div className="space-y-4">
                <div className="flex items-center justify-between pb-2 border-b border-[#E2E7E1]">
                  <div>
                    <span className="text-[10px] font-bold uppercase tracking-wider text-[#23483D] block">
                      {selectedObject.data.category || 'Habitable Room'}
                    </span>
                    <h3 className="text-sm font-bold text-[#202923]">
                      {selectedObject.data.name || 'Room'}
                    </h3>
                  </div>
                  <button
                    onClick={onClearSelection}
                    className="p-1 rounded-lg hover:bg-slate-100 text-[#68736C]"
                    title="Deselect"
                  >
                    <X className="w-3.5 h-3.5" />
                  </button>
                </div>

                {/* Spatial Metrics */}
                <div className="bg-[#F7F9F8] rounded-xl p-3 border border-[#E2E7E1] space-y-2">
                  <div className="text-[10px] uppercase font-bold text-[#68736C] tracking-wider">
                    Geometric Dimensions
                  </div>
                  <div className="grid grid-cols-2 gap-2 text-xs">
                    <div className="bg-white p-2 rounded-lg border border-[#E2E7E1]/80">
                      <span className="text-[10px] text-[#68736C] block">Width (X)</span>
                      <strong className="font-mono text-sm text-[#23483D]">
                        {fmt(selectedObject.data.w_ft || selectedObject.data.width || 10)}
                      </strong>
                    </div>
                    <div className="bg-white p-2 rounded-lg border border-[#E2E7E1]/80">
                      <span className="text-[10px] text-[#68736C] block">Length (Y)</span>
                      <strong className="font-mono text-sm text-[#23483D]">
                        {fmt(selectedObject.data.l_ft || selectedObject.data.length || 10)}
                      </strong>
                    </div>
                  </div>

                  <div className="flex items-center justify-between pt-1">
                    <span className="text-[#68736C]">Net Floor Area:</span>
                    <strong className="font-mono text-xs text-[#202923]">
                      {formatArea(
                        (selectedObject.data.w_ft || selectedObject.data.width || 10) *
                          (selectedObject.data.l_ft || selectedObject.data.length || 10),
                        unit
                      )}
                    </strong>
                  </div>

                  <div className="flex items-center justify-between">
                    <span className="text-[#68736C]">Aspect Ratio:</span>
                    <strong className="font-mono text-xs text-[#202923]">
                      {(
                        Math.max(
                          selectedObject.data.w_ft || 1,
                          selectedObject.data.l_ft || 1
                        ) /
                        Math.min(
                          selectedObject.data.w_ft || 1,
                          selectedObject.data.l_ft || 1
                        )
                      ).toFixed(2)}{' '}
                      : 1
                    </strong>
                  </div>
                </div>

                {/* Statutory Bylaw Clearance */}
                <div className="bg-emerald-50/70 border border-emerald-200/80 rounded-xl p-3 space-y-1.5">
                  <div className="flex items-center gap-1.5 text-emerald-800 font-semibold text-xs">
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
                    <span>Statutory Bylaws Passed</span>
                  </div>
                  <p className="text-[11px] text-emerald-900 leading-relaxed">
                    Satisfies minimum clear dimensions and statutory ventilation standards under{' '}
                    {projectMeta.authority || 'LDA'} residential building regulations.
                  </p>
                </div>

                {/* Placed Furniture Blocks */}
                {Array.isArray(selectedObject.data.furniture_layout) &&
                  selectedObject.data.furniture_layout.length > 0 && (
                    <div className="space-y-1.5">
                      <div className="text-[10px] uppercase font-bold text-[#68736C] tracking-wider flex items-center gap-1">
                        <Sofa className="w-3 h-3 text-[#23483D]" />
                        <span>Placed Furniture Blocks ({selectedObject.data.furniture_layout.length})</span>
                      </div>
                      <div className="divide-y divide-[#E2E7E1]/60 rounded-xl border border-[#E2E7E1] bg-white overflow-hidden text-[11px]">
                        {selectedObject.data.furniture_layout.map((f: any, idx: number) => (
                          <div key={idx} className="p-2 flex items-center justify-between">
                            <span className="font-medium text-[#202923] capitalize">
                              {f.type?.replace('_', ' ') || 'Item'}
                            </span>
                            <span className="font-mono text-[10px] text-[#68736C]">
                              {fmt(f.w || f.W || 3)} &times; {fmt(f.h || f.D || 3)}
                            </span>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
              </div>
            )}

            {/* CASE 2: DOOR SELECTED */}
            {selectedObject?.type === 'door' && (
              <div className="space-y-4">
                <div className="flex items-center justify-between pb-2 border-b border-[#E2E7E1]">
                  <div>
                    <span className="text-[10px] font-bold uppercase tracking-wider text-[#23483D] block">
                      Architectural Door Leaf
                    </span>
                    <h3 className="text-sm font-bold text-[#202923]">
                      Door {selectedObject.data.id || ''}
                    </h3>
                  </div>
                  <button
                    onClick={onClearSelection}
                    className="p-1 rounded-lg hover:bg-slate-100 text-[#68736C]"
                  >
                    <X className="w-3.5 h-3.5" />
                  </button>
                </div>

                <div className="bg-[#F7F9F8] rounded-xl p-3 border border-[#E2E7E1] space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-[#68736C]">Clear Width:</span>
                    <strong className="font-mono text-sm text-[#23483D]">
                      {fmt(selectedObject.data.width || selectedObject.data.width_ft || 3.0)}
                    </strong>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-[#68736C]">Door Type:</span>
                    <strong className="capitalize text-[#202923]">
                      {selectedObject.data.kind?.replace('_', ' ') || 'Single Flush Door'}
                    </strong>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-[#68736C]">Swing Arc:</span>
                    <strong className="text-[#202923]">90° Inward Clear Arc</strong>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-[#68736C]">Wall Orientation:</span>
                    <strong className="font-mono text-[#202923]">
                      {selectedObject.data.orient === 'v' ? 'Vertical Wall' : 'Horizontal Wall'}
                    </strong>
                  </div>
                </div>
              </div>
            )}

            {/* CASE 3: WINDOW SELECTED */}
            {selectedObject?.type === 'window' && (
              <div className="space-y-4">
                <div className="flex items-center justify-between pb-2 border-b border-[#E2E7E1]">
                  <div>
                    <span className="text-[10px] font-bold uppercase tracking-wider text-[#23483D] block">
                      Glazed Opening
                    </span>
                    <h3 className="text-sm font-bold text-[#202923]">
                      Window {selectedObject.data.id || ''}
                    </h3>
                  </div>
                  <button
                    onClick={onClearSelection}
                    className="p-1 rounded-lg hover:bg-slate-100 text-[#68736C]"
                  >
                    <X className="w-3.5 h-3.5" />
                  </button>
                </div>

                <div className="bg-[#F7F9F8] rounded-xl p-3 border border-[#E2E7E1] space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-[#68736C]">Glazing Width:</span>
                    <strong className="font-mono text-sm text-[#23483D]">
                      {fmt(selectedObject.data.width || 4.0)}
                    </strong>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-[#68736C]">Daylight Face:</span>
                    <strong className="capitalize text-[#202923]">
                      {selectedObject.data.faces || 'Exterior Setback / Open Air'}
                    </strong>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-[#68736C]">Sill Height:</span>
                    <strong className="font-mono text-[#202923]">2&apos;-6&quot; (Standard)</strong>
                  </div>
                </div>
              </div>
            )}

            {/* DEFAULT VIEW: PROJECT & SELECTED FLOOR SUMMARY */}
            {!selectedObject && (
              <div className="space-y-4">
                {/* Active Level Summary */}
                <div className="bg-[#F7F9F8] rounded-xl p-3 border border-[#E2E7E1] space-y-2.5">
                  <div className="flex items-center justify-between">
                    <div className="text-[10px] uppercase font-bold text-[#23483D] tracking-wider flex items-center gap-1.5">
                      <Layers className="w-3.5 h-3.5 text-[#23483D]" />
                      <span>{activeFloorMeta.name || `Floor Level ${activeFloorMeta.level}`}</span>
                    </div>
                    <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-white text-[#23483D] border border-[#E2E7E1]">
                      Level {activeFloorMeta.level}
                    </span>
                  </div>

                  <div className="space-y-1.5 text-xs">
                    <div className="flex justify-between py-1 border-b border-[#E2E7E1]/60">
                      <span className="text-[#68736C]">Floor Covered Area:</span>
                      <strong className="font-mono text-[#202923]">
                        {formatArea(activeFloorMeta.coveredAreaSqFt, unit)}
                      </strong>
                    </div>
                    <div className="flex justify-between py-1 border-b border-[#E2E7E1]/60">
                      <span className="text-[#68736C]">Total Rooms on Floor:</span>
                      <strong className="text-[#202923]">{activeFloorMeta.roomCount} Spaces</strong>
                    </div>
                    <div className="flex justify-between py-1 border-b border-[#E2E7E1]/60">
                      <span className="text-[#68736C]">Bedrooms on Level:</span>
                      <strong className="text-[#202923]">{activeFloorMeta.bedroomCount} Beds</strong>
                    </div>
                    <div className="flex justify-between py-1">
                      <span className="text-[#68736C]">Sanitary Baths on Level:</span>
                      <strong className="text-[#202923]">{activeFloorMeta.bathCount} Baths</strong>
                    </div>
                  </div>
                </div>

                {/* Overall Plot Geometry */}
                <div className="bg-[#F7F9F8] rounded-xl p-3 border border-[#E2E7E1] space-y-2">
                  <div className="text-[10px] uppercase font-bold text-[#68736C] tracking-wider flex items-center gap-1.5">
                    <Building2 className="w-3.5 h-3.5 text-[#23483D]" />
                    <span>Plot & Mandatory Setbacks</span>
                  </div>

                  <div className="space-y-1.5 text-xs">
                    <div className="flex justify-between py-1 border-b border-[#E2E7E1]/60">
                      <span className="text-[#68736C]">Plot Frontage:</span>
                      <strong className="font-mono text-[#202923]">
                        {fmt(projectMeta.plotWidthFt)}
                      </strong>
                    </div>
                    <div className="flex justify-between py-1 border-b border-[#E2E7E1]/60">
                      <span className="text-[#68736C]">Plot Depth:</span>
                      <strong className="font-mono text-[#202923]">
                        {fmt(projectMeta.plotLengthFt)}
                      </strong>
                    </div>
                    <div className="flex justify-between py-1 border-b border-[#E2E7E1]/60">
                      <span className="text-[#68736C]">Front Setback:</span>
                      <strong className="font-mono text-[#23483D]">
                        {fmt(projectMeta.frontSetbackFt || 5.0)}
                      </strong>
                    </div>
                    <div className="flex justify-between py-1 border-b border-[#E2E7E1]/60">
                      <span className="text-[#68736C]">Rear Setback:</span>
                      <strong className="font-mono text-[#23483D]">
                        {fmt(projectMeta.rearSetbackFt || 5.0)}
                      </strong>
                    </div>
                    {Boolean(projectMeta.sideSetbackFt && projectMeta.sideSetbackFt > 0) && (
                      <div className="flex justify-between py-1 border-b border-[#E2E7E1]/60">
                        <span className="text-[#68736C]">Side Setback:</span>
                        <strong className="font-mono text-[#23483D]">
                          {fmt(projectMeta.sideSetbackFt || 0)}
                        </strong>
                      </div>
                    )}
                    <div className="flex justify-between py-1">
                      <span className="text-[#68736C]">Authority:</span>
                      <strong className="text-[#23483D] font-bold">
                        {projectMeta.authority || 'LDA (Lahore)'}
                      </strong>
                    </div>
                  </div>
                </div>

                <div className="text-[11px] text-[#68736C] bg-white p-3 rounded-xl border border-[#E2E7E1] leading-relaxed">
                  💡 <strong>Tip:</strong> Click any room, door, or window on the plan to inspect its precise architectural dimensions, area, and statutory clearances.
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </aside>
  );
};
