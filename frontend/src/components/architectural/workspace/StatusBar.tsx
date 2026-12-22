import React from 'react';
import { Crosshair, Ruler, Grid, Cpu, MousePointer } from 'lucide-react';
import { UnitSystem, ToolType, formatFtIn, formatMeters } from './types';

interface StatusBarProps {
  cursorCoords: { x: number; y: number } | null;
  zoom: number;
  activeTool: ToolType;
  unit: UnitSystem;
  showGrid: boolean;
  renderingStatus?: string;
  selectedObjectName?: string | null;
}

export const StatusBar: React.FC<StatusBarProps> = ({
  cursorCoords,
  zoom,
  activeTool,
  unit,
  showGrid,
  renderingStatus = 'Ready',
  selectedObjectName,
}) => {
  const formatCoord = (val: number) => {
    return unit === 'imperial' ? formatFtIn(val) : formatMeters(val);
  };

  return (
    <footer className="h-8 bg-white border-t border-[#E2E7E1] px-4 flex items-center justify-between gap-4 text-[11px] text-[#68736C] font-mono select-none shrink-0 z-30">
      {/* Left: Cursor Realtime Coordinates & Selected Object */}
      <div className="flex items-center gap-4 min-w-0">
        <div className="flex items-center gap-1.5 shrink-0 text-[#202923]">
          <Crosshair className="w-3.5 h-3.5 text-[#23483D]" />
          <span>
            {cursorCoords ? (
              <>
                X: <strong className="text-[#23483D]">{formatCoord(cursorCoords.x)}</strong> &nbsp;
                Y: <strong className="text-[#23483D]">{formatCoord(cursorCoords.y)}</strong>
              </>
            ) : (
              <span className="text-[#9CA3AF]">Pointer outside plot</span>
            )}
          </span>
        </div>

        {selectedObjectName && (
          <div className="hidden sm:flex items-center gap-1.5 truncate border-l border-[#E2E7E1] pl-3">
            <span className="text-[10px] uppercase font-bold text-[#68736C]">Selected:</span>
            <span className="font-semibold text-[#202923] truncate max-w-[200px]">
              {selectedObjectName}
            </span>
          </div>
        )}
      </div>

      {/* Right: Engine Status, Grid, Active Tool, Zoom */}
      <div className="flex items-center gap-4 shrink-0">
        <div className="hidden md:flex items-center gap-1.5">
          <Grid className="w-3 h-3 text-[#23483D]" />
          <span>Grid: {showGrid ? '1\'-0" / 5\'-0"' : 'OFF'}</span>
        </div>

        <div className="hidden sm:flex items-center gap-1.5">
          <MousePointer className="w-3 h-3 text-[#23483D]" />
          <span className="capitalize">Tool: {activeTool}</span>
        </div>

        <div className="hidden lg:flex items-center gap-1.5">
          <Cpu className="w-3 h-3 text-emerald-600" />
          <span>ArchiCraft CAD Engine</span>
        </div>

        <div className="flex items-center gap-1 font-semibold text-[#202923]">
          <span>{Math.round(zoom * 100)}%</span>
        </div>
      </div>
    </footer>
  );
};
