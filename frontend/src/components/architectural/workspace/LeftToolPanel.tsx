import React from 'react';
import {
  MousePointer,
  Square,
  LayoutGrid,
  DoorOpen,
  AppWindow,
  Ruler,
  Type,
  Armchair,
  Footprints,
  Grid,
  Lock,
} from 'lucide-react';
import { ToolType } from './types';

interface LeftToolPanelProps {
  activeTool: ToolType;
  onSelectTool: (tool: ToolType) => void;
  showFurniture: boolean;
  onToggleFurniture: () => void;
  showGrid: boolean;
  onToggleGrid: () => void;
  showDimensions: boolean;
  onToggleDimensions: () => void;
}

interface ToolDefinition {
  id: ToolType;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  hotkey?: string;
  implemented: boolean;
  badge?: string;
  description: string;
}

const TOOLS: ToolDefinition[] = [
  {
    id: 'select',
    label: 'Select & Inspect',
    icon: MousePointer,
    hotkey: 'V',
    implemented: true,
    description: 'Click any room, door, or wall to inspect architectural properties',
  },
  {
    id: 'measure',
    label: 'Dimension Caliper',
    icon: Ruler,
    hotkey: 'M',
    implemented: true,
    badge: 'Active',
    description: 'Click two points on the plan to measure clear architectural distance',
  },
  {
    id: 'room',
    label: 'Room Zoning',
    icon: LayoutGrid,
    hotkey: 'R',
    implemented: true,
    description: 'Inspect room boundaries, areas, and bylaws clearance',
  },
  {
    id: 'door',
    label: 'Door Swings',
    icon: DoorOpen,
    hotkey: 'D',
    implemented: true,
    description: 'Inspect door clearances, swept arcs, and wall cutouts',
  },
  {
    id: 'window',
    label: 'Window Glazing',
    icon: AppWindow,
    hotkey: 'W',
    implemented: true,
    description: 'Inspect window openings, orientations, and daylight ventilation',
  },
  {
    id: 'furniture',
    label: 'Furniture Blocks',
    icon: Armchair,
    hotkey: 'F',
    implemented: true,
    description: 'Toggle interior CAD furniture blocks and spatial clearance',
  },
  {
    id: 'stairs',
    label: 'Stairs & Circulation',
    icon: Footprints,
    hotkey: 'S',
    implemented: true,
    description: 'Inspect stair flights, riser/tread count, and vertical stacking',
  },
  {
    id: 'wall',
    label: 'Wall Tool',
    icon: Square,
    hotkey: 'L',
    implemented: false,
    badge: 'Phase 2',
    description: 'Interactive wall drafting & thickness modifications (Phase 2)',
  },
  {
    id: 'text',
    label: 'Text Callout',
    icon: Type,
    hotkey: 'T',
    implemented: false,
    badge: 'Phase 2',
    description: 'Custom architectural text annotations & notes (Phase 2)',
  },
  {
    id: 'grid',
    label: 'Grid Settings',
    icon: Grid,
    hotkey: 'G',
    implemented: true,
    description: 'Toggle 1ft and 5ft drafting grid snapping',
  },
];

export const LeftToolPanel: React.FC<LeftToolPanelProps> = ({
  activeTool,
  onSelectTool,
  showFurniture,
  onToggleFurniture,
  showGrid,
  onToggleGrid,
  showDimensions,
  onToggleDimensions,
}) => {
  const handleToolClick = (tool: ToolDefinition) => {
    if (!tool.implemented) {
      // Don't set fake interaction
      return;
    }
    if (tool.id === 'furniture') {
      onToggleFurniture();
      return;
    }
    if (tool.id === 'grid') {
      onToggleGrid();
      return;
    }
    onSelectTool(tool.id);
  };

  return (
    <aside className="w-14 bg-white border-r border-[#E2E7E1] flex flex-col items-center py-3 select-none shrink-0 z-20 shadow-2xs">
      <div className="flex flex-col gap-1.5 w-full px-2">
        {TOOLS.map((tool) => {
          const Icon = tool.icon;
          const isActive =
            activeTool === tool.id ||
            (tool.id === 'furniture' && showFurniture) ||
            (tool.id === 'grid' && showGrid);

          return (
            <div key={tool.id} className="relative group flex justify-center">
              <button
                onClick={() => handleToolClick(tool)}
                disabled={!tool.implemented}
                title={tool.label}
                className={`w-10 h-10 rounded-xl flex items-center justify-center transition-all relative ${
                  isActive
                    ? 'bg-[#23483D] text-white shadow-xs'
                    : tool.implemented
                    ? 'text-[#68736C] hover:text-[#202923] hover:bg-[#F0F4F1]'
                    : 'text-[#CBD5E1] cursor-not-allowed opacity-60'
                }`}
              >
                <Icon className="w-4 h-4" />
                {!tool.implemented && (
                  <span className="absolute bottom-1 right-1 text-[8px] bg-slate-200 text-slate-600 rounded-full p-0.5">
                    <Lock className="w-2 h-2" />
                  </span>
                )}
                {tool.id === 'furniture' && showFurniture && (
                  <span className="absolute top-1 right-1 w-1.5 h-1.5 rounded-full bg-emerald-400" />
                )}
                {tool.id === 'grid' && showGrid && (
                  <span className="absolute top-1 right-1 w-1.5 h-1.5 rounded-full bg-emerald-400" />
                )}
              </button>

              {/* Planner 5D-style Floating Tooltip */}
              <div className="absolute left-full top-1/2 -translate-y-1/2 ml-2.5 hidden group-hover:flex flex-col z-50 pointer-events-none w-52 bg-[#1E293B] text-white p-2.5 rounded-xl shadow-xl border border-slate-700/60 text-xs">
                <div className="flex items-center justify-between gap-1.5 mb-1">
                  <span className="font-semibold text-slate-100">{tool.label}</span>
                  {tool.hotkey && (
                    <span className="font-mono text-[9px] px-1.5 py-0.5 rounded bg-slate-800 text-slate-300 border border-slate-700">
                      {tool.hotkey}
                    </span>
                  )}
                </div>
                <p className="text-[10px] text-slate-300 leading-tight">
                  {tool.description}
                </p>
                {tool.badge && (
                  <div className="mt-1.5">
                    <span
                      className={`text-[9px] font-bold uppercase tracking-wider px-1.5 py-0.5 rounded ${
                        tool.implemented
                          ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30'
                          : 'bg-amber-500/20 text-amber-300 border border-amber-500/30'
                      }`}
                    >
                      {tool.badge}
                    </span>
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>

      <div className="mt-auto flex flex-col items-center gap-2 pt-3 border-t border-[#E2E7E1]/80 w-full px-2">
        <div className="text-[9px] font-mono font-bold text-[#68736C] uppercase tracking-wider">
          CAD
        </div>
      </div>
    </aside>
  );
};
