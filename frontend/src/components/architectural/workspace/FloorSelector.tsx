import React from 'react';
import { Layers } from 'lucide-react';

interface FloorItem {
  level: number;
  label: string;
  name: string;
  coveredAreaSqFt?: number;
  roomCount?: number;
}

interface FloorSelectorProps {
  floors: FloorItem[];
  activeLevel: number;
  onSelectLevel: (level: number) => void;
}

export const FloorSelector: React.FC<FloorSelectorProps> = ({
  floors,
  activeLevel,
  onSelectLevel,
}) => {
  if (!floors || floors.length <= 1) {
    return null;
  }

  return (
    <div className="absolute top-4 left-4 z-20 flex items-center gap-1.5 bg-white/95 backdrop-blur-md p-1.5 rounded-2xl border border-[#E2E7E1] shadow-md select-none">
      <div className="flex items-center gap-1.5 px-2.5 py-1 text-xs font-semibold text-[#68736C] border-r border-[#E2E7E1]/80 pr-3">
        <Layers className="w-3.5 h-3.5 text-[#23483D]" />
        <span className="hidden sm:inline">Storey:</span>
      </div>

      <div className="flex items-center gap-1">
        {floors.map((fl) => {
          const isActive = fl.level === activeLevel;
          return (
            <button
              key={fl.level}
              onClick={() => onSelectLevel(fl.level)}
              className={`px-3 py-1.5 rounded-xl text-xs font-semibold transition-all flex items-center gap-1.5 ${
                isActive
                  ? 'bg-[#23483D] text-white shadow-xs'
                  : 'text-[#68736C] hover:text-[#202923] hover:bg-[#F0F4F1]'
              }`}
            >
              <span>{fl.label}</span>
              {typeof fl.roomCount === 'number' && fl.roomCount > 0 && (
                <span
                  className={`text-[10px] font-mono px-1.5 py-0.2 rounded-full ${
                    isActive
                      ? 'bg-white/20 text-white'
                      : 'bg-[#E2E7E1] text-[#68736C]'
                  }`}
                >
                  {fl.roomCount}
                </span>
              )}
            </button>
          );
        })}
      </div>
    </div>
  );
};
