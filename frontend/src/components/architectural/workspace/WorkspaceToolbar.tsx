import React, { useState, useRef, useEffect } from 'react';
import {
  Compass,
  Undo2,
  Redo2,
  Save,
  Download,
  ZoomIn,
  ZoomOut,
  Maximize2,
  Minimize2,
  Grid,
  Ruler,
  Sofa,
  FileCode,
  FileImage,
  Printer,
  ChevronDown,
  Layers,
  Sparkles,
} from 'lucide-react';
import { UnitSystem } from './types';

interface WorkspaceToolbarProps {
  projectTitle: string;
  plotDimensionsText: string;
  zoom: number;
  onZoomIn: () => void;
  onZoomOut: () => void;
  onFitScreen: () => void;
  showGrid: boolean;
  onToggleGrid: () => void;
  showDimensions: boolean;
  onToggleDimensions: () => void;
  showFurniture: boolean;
  onToggleFurniture: () => void;
  unit: UnitSystem;
  onToggleUnit: () => void;
  isFullscreen: boolean;
  onToggleFullscreen: () => void;
  onSave?: () => void;
  onExportDxf?: () => void;
  onExportPng?: () => void;
  onExportSvg?: () => void;
  isSaving?: boolean;
}

export const WorkspaceToolbar: React.FC<WorkspaceToolbarProps> = ({
  projectTitle,
  plotDimensionsText,
  zoom,
  onZoomIn,
  onZoomOut,
  onFitScreen,
  showGrid,
  onToggleGrid,
  showDimensions,
  onToggleDimensions,
  showFurniture,
  onToggleFurniture,
  unit,
  onToggleUnit,
  isFullscreen,
  onToggleFullscreen,
  onSave,
  onExportDxf,
  onExportPng,
  onExportSvg,
  isSaving = false,
}) => {
  const [exportOpen, setExportOpen] = useState(false);
  const exportRef = useRef<HTMLDivElement>(null);

  // Close dropdown when clicking outside
  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (exportRef.current && !exportRef.current.contains(e.target as Node)) {
        setExportOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  return (
    <header className="h-14 bg-white border-b border-[#E2E7E1] px-4 flex items-center justify-between gap-3 select-none shrink-0 shadow-2xs z-30">
      {/* Left: Branding & Project Title */}
      <div className="flex items-center gap-3 min-w-0">
        <div className="flex items-center gap-2">
          <div className="w-8 h-8 rounded-lg bg-[#23483D] flex items-center justify-center text-white shadow-xs">
            <Compass className="w-4 h-4 text-emerald-300" />
          </div>
          <div className="hidden sm:block">
            <div className="flex items-center gap-1.5">
              <span className="font-bold text-xs tracking-tight text-[#202923]">ArchiCraft</span>
              <span className="text-[10px] uppercase font-bold tracking-wider px-1.5 py-0.2 rounded bg-[#EEF4F0] text-[#23483D] border border-[#DCE7DE]">
                Studio 2D
              </span>
            </div>
          </div>
        </div>

        <div className="h-4 w-px bg-[#E2E7E1] hidden sm:block" />

        {/* Project Name & Plot Badge */}
        <div className="min-w-0">
          <div className="flex items-center gap-2 truncate">
            <h1 className="text-xs font-semibold text-[#202923] truncate max-w-[180px] md:max-w-[280px]">
              {projectTitle || 'Architectural Floor Plan'}
            </h1>
            <span className="text-[10px] font-mono font-medium text-[#68736C] bg-[#F7F9F8] px-2 py-0.5 rounded border border-[#E2E7E1] shrink-0">
              {plotDimensionsText}
            </span>
          </div>
        </div>
      </div>

      {/* Center: Layer Toggles & Unit Control */}
      <div className="hidden lg:flex items-center gap-1.5 bg-[#F7F9F8] p-1 rounded-xl border border-[#E2E7E1]">
        {/* 2D Plan Indicator */}
        <div className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-white shadow-2xs border border-[#E2E7E1] text-[11px] font-semibold text-[#23483D]">
          <Layers className="w-3.5 h-3.5 text-[#23483D]" />
          <span>2D CAD Plan</span>
        </div>

        {/* Grid Toggle */}
        <button
          onClick={onToggleGrid}
          title="Toggle Drafting Grid (G)"
          className={`px-2 py-1 rounded-lg text-[11px] font-medium flex items-center gap-1.5 transition-colors ${
            showGrid
              ? 'bg-[#23483D] text-white shadow-2xs'
              : 'text-[#68736C] hover:text-[#202923] hover:bg-white/80'
          }`}
        >
          <Grid className="w-3.5 h-3.5" />
          <span className="hidden xl:inline">Grid</span>
        </button>

        {/* Dimensions Toggle */}
        <button
          onClick={onToggleDimensions}
          title="Toggle Dimension Strings (D)"
          className={`px-2 py-1 rounded-lg text-[11px] font-medium flex items-center gap-1.5 transition-colors ${
            showDimensions
              ? 'bg-[#23483D] text-white shadow-2xs'
              : 'text-[#68736C] hover:text-[#202923] hover:bg-white/80'
          }`}
        >
          <Ruler className="w-3.5 h-3.5" />
          <span className="hidden xl:inline">Dimensions</span>
        </button>

        {/* Furniture Layer Toggle */}
        <button
          onClick={onToggleFurniture}
          title="Toggle Furniture CAD Blocks (F)"
          className={`px-2 py-1 rounded-lg text-[11px] font-medium flex items-center gap-1.5 transition-colors ${
            showFurniture
              ? 'bg-[#23483D] text-white shadow-2xs'
              : 'text-[#68736C] hover:text-[#202923] hover:bg-white/80'
          }`}
        >
          <Sofa className="w-3.5 h-3.5" />
          <span className="hidden xl:inline">Furniture</span>
        </button>

        {/* Unit Selector */}
        <button
          onClick={onToggleUnit}
          title="Switch Unit (Imperial: ft-in / Metric: m)"
          className="px-2 py-1 rounded-lg text-[11px] font-mono font-semibold text-[#23483D] hover:bg-white transition-colors border border-transparent hover:border-[#E2E7E1]"
        >
          {unit === 'imperial' ? 'FT-IN' : 'METRIC (M)'}
        </button>
      </div>

      {/* Right: Actions, Zoom, Export & Fullscreen */}
      <div className="flex items-center gap-2">
        {/* Undo / Redo (Planner 5D-style) */}
        <div className="hidden md:flex items-center gap-0.5 border border-[#E2E7E1] rounded-lg p-0.5 bg-[#F7F9F8]">
          <button
            disabled
            title="Undo (Ctrl+Z) - coming in Phase 2"
            className="p-1 rounded text-[#9CA3AF] cursor-not-allowed hover:bg-transparent"
          >
            <Undo2 className="w-3.5 h-3.5" />
          </button>
          <button
            disabled
            title="Redo (Ctrl+Y) - coming in Phase 2"
            className="p-1 rounded text-[#9CA3AF] cursor-not-allowed hover:bg-transparent"
          >
            <Redo2 className="w-3.5 h-3.5" />
          </button>
        </div>

        {/* Zoom Controls */}
        <div className="flex items-center border border-[#E2E7E1] rounded-lg p-0.5 bg-[#F7F9F8]">
          <button
            onClick={onZoomOut}
            title="Zoom Out (-)"
            className="p-1.5 rounded hover:bg-white text-[#68736C] hover:text-[#202923] transition-colors"
          >
            <ZoomOut className="w-3.5 h-3.5" />
          </button>
          <button
            onClick={onFitScreen}
            title="Fit Floor Plan to Screen (0)"
            className="px-2 py-1 text-[11px] font-mono font-bold text-[#202923] hover:bg-white rounded transition-colors"
          >
            {Math.round(zoom * 100)}%
          </button>
          <button
            onClick={onZoomIn}
            title="Zoom In (+)"
            className="p-1.5 rounded hover:bg-white text-[#68736C] hover:text-[#202923] transition-colors"
          >
            <ZoomIn className="w-3.5 h-3.5" />
          </button>
        </div>

        {/* Fit to Screen */}
        <button
          onClick={onFitScreen}
          title="Fit Drawing to Screen (0)"
          className="p-1.5 rounded-lg border border-[#E2E7E1] text-[#68736C] hover:text-[#202923] hover:bg-[#F7F9F8] transition-colors"
        >
          <Maximize2 className="w-3.5 h-3.5" />
        </button>

        {/* Save Button */}
        {onSave && (
          <button
            onClick={onSave}
            disabled={isSaving}
            title="Save Project Design"
            className="px-3 py-1.5 rounded-lg bg-[#23483D] text-white text-xs font-semibold flex items-center gap-1.5 hover:bg-[#1A382F] transition-colors shadow-2xs disabled:opacity-50"
          >
            <Save className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">{isSaving ? 'Saving...' : 'Save'}</span>
          </button>
        )}

        {/* Export Menu Dropdown */}
        <div className="relative" ref={exportRef}>
          <button
            onClick={() => setExportOpen(!exportOpen)}
            className="px-2.5 py-1.5 rounded-lg border border-[#E2E7E1] bg-white hover:bg-[#F7F9F8] text-xs font-semibold text-[#202923] flex items-center gap-1.5 transition-colors shadow-2xs"
          >
            <Download className="w-3.5 h-3.5 text-[#23483D]" />
            <span className="hidden sm:inline">Export</span>
            <ChevronDown className="w-3 h-3 text-[#68736C]" />
          </button>

          {exportOpen && (
            <div className="absolute right-0 top-full mt-1.5 w-56 bg-white border border-[#E2E7E1] rounded-xl shadow-lg p-1.5 z-50 text-xs">
              <div className="px-2 py-1 text-[10px] uppercase font-bold text-[#68736C] tracking-wider border-b border-[#E2E7E1]/60">
                Architectural CAD Exports
              </div>

              {onExportDxf && (
                <button
                  onClick={() => {
                    setExportOpen(false);
                    onExportDxf();
                  }}
                  className="w-full text-left px-2 py-2 rounded-lg hover:bg-[#F0F4F1] text-[#202923] flex items-center gap-2.5 transition-colors"
                >
                  <FileCode className="w-4 h-4 text-[#23483D]" />
                  <div>
                    <div className="font-semibold text-xs">AutoCAD DXF</div>
                    <div className="text-[10px] text-[#68736C]">Layers, true dimensions & CAD blocks</div>
                  </div>
                </button>
              )}

              {onExportSvg && (
                <button
                  onClick={() => {
                    setExportOpen(false);
                    onExportSvg();
                  }}
                  className="w-full text-left px-2 py-2 rounded-lg hover:bg-[#F0F4F1] text-[#202923] flex items-center gap-2.5 transition-colors"
                >
                  <Layers className="w-4 h-4 text-[#23483D]" />
                  <div>
                    <div className="font-semibold text-xs">Vector SVG Plan</div>
                    <div className="text-[10px] text-[#68736C]">High-precision scalable drawing</div>
                  </div>
                </button>
              )}

              {onExportPng && (
                <button
                  onClick={() => {
                    setExportOpen(false);
                    onExportPng();
                  }}
                  className="w-full text-left px-2 py-2 rounded-lg hover:bg-[#F0F4F1] text-[#202923] flex items-center gap-2.5 transition-colors"
                >
                  <FileImage className="w-4 h-4 text-[#23483D]" />
                  <div>
                    <div className="font-semibold text-xs">Architectural Blueprint PNG</div>
                    <div className="text-[10px] text-[#68736C]">Standard 300 DPI sheet layout</div>
                  </div>
                </button>
              )}

              <button
                onClick={() => {
                  setExportOpen(false);
                  window.print();
                }}
                className="w-full text-left px-2 py-2 rounded-lg hover:bg-[#F0F4F1] text-[#202923] flex items-center gap-2.5 transition-colors border-t border-[#E2E7E1]/60 mt-1"
              >
                <Printer className="w-4 h-4 text-[#23483D]" />
                <div>
                  <div className="font-semibold text-xs">Print Sheet</div>
                  <div className="text-[10px] text-[#68736C]">Scale 1:100 architectural presentation</div>
                </div>
              </button>
            </div>
          )}
        </div>

        {/* Fullscreen Toggle */}
        <button
          onClick={onToggleFullscreen}
          title={isFullscreen ? 'Exit Fullscreen (Esc)' : 'Expand Fullscreen Workspace'}
          className="p-1.5 rounded-lg border border-[#E2E7E1] text-[#68736C] hover:text-[#202923] hover:bg-[#F7F9F8] transition-colors"
        >
          {isFullscreen ? <Minimize2 className="w-3.5 h-3.5" /> : <Maximize2 className="w-3.5 h-3.5" />}
        </button>
      </div>
    </header>
  );
};
