import React, { useState, useMemo, useCallback, useEffect } from 'react';
import {
  FloorPlanWorkspaceProps,
  ToolType,
  SelectedObject,
  UnitSystem,
} from './types';
import { WorkspaceToolbar } from './WorkspaceToolbar';
import { LeftToolPanel } from './LeftToolPanel';
import { FloorSelector } from './FloorSelector';
import { ArchitecturalCanvas } from './ArchitecturalCanvas';
import { PropertiesPanel } from './PropertiesPanel';
import { StatusBar } from './StatusBar';

export const FloorPlanWorkspace: React.FC<FloorPlanWorkspaceProps> = ({
  projectId,
  layoutJson,
  backendDesign,
  projectTitle = '5 Marla Modern Residence',
  style = 'Modern Contemporary',
  plotPreset = '5_marla',
  initialFloorIndex = 0,
  onFloorChange,
  onSave,
  onExportDxf,
  onExportPng,
  isSaving = false,
  className = '',
}) => {
  // Storey / Floor selection state
  const [activeLevel, setActiveLevel] = useState<number>(initialFloorIndex);

  // Tools & Selection state
  const [activeTool, setActiveTool] = useState<ToolType>('select');
  const [selectedObject, setSelectedObject] = useState<SelectedObject | null>(null);

  // View & Layer toggles
  const [zoom, setZoom] = useState<number>(1.0);
  const [showGrid, setShowGrid] = useState<boolean>(true);
  const [showDimensions, setShowDimensions] = useState<boolean>(true);
  const [showFurniture, setShowFurniture] = useState<boolean>(true);
  const [unit, setUnit] = useState<UnitSystem>('imperial');
  const [isPropertiesOpen, setIsPropertiesOpen] = useState<boolean>(true);
  const [isFullscreen, setIsFullscreen] = useState<boolean>(false);

  // Live cursor coordinates from canvas
  const [cursorCoords, setCursorCoords] = useState<{ x: number; y: number } | null>(null);

  // Canonical DrawingModel loaded from backend
  const [drawingModel, setDrawingModel] = useState<any>(null);

  useEffect(() => {
    let isMounted = true;
    async function loadDrawingModel() {
      try {
        if (projectId) {
          const res = await fetch(`/api/drawing_model?project_id=${encodeURIComponent(projectId)}&floor=${activeLevel}`);
          if (res.ok) {
            const data = await res.json();
            if (isMounted && data.success) {
              setDrawingModel(data.drawing_model);
              return;
            }
          }
        }
        const payload = {
          layout: layoutJson || backendDesign,
          floor: activeLevel,
        };
        const res = await fetch('/api/drawing_model', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });
        if (res.ok) {
          const data = await res.json();
          if (isMounted && data.success) {
            setDrawingModel(data.drawing_model);
          }
        }
      } catch (err) {
        // Fallback to client-side geometric rendering
      }
    }
    loadDrawingModel();
    return () => {
      isMounted = false;
    };
  }, [projectId, layoutJson, backendDesign, activeLevel]);

  // Resolve Canonical Architectural Floors Array
  const floorsList = useMemo(() => {
    // 1. Primary: layout_json.floors
    if (Array.isArray(layoutJson?.floors) && layoutJson.floors.length > 0) {
      return layoutJson.floors.map((fl: any, idx: number) => {
        const lvl = typeof fl.level === 'number' ? fl.level : idx;
        const defaultName =
          lvl === 0
            ? 'Ground Floor'
            : lvl === 1
            ? 'First Floor'
            : lvl === 2
            ? 'Second Floor'
            : 'Rooftop';
        return {
          level: lvl,
          label: lvl === 0 ? 'GF' : lvl === 1 ? 'FF' : lvl === 2 ? 'SF' : 'RF',
          name: fl.name || defaultName,
          coveredAreaSqFt:
            Array.isArray(fl.rooms)
              ? fl.rooms.reduce(
                  (acc: number, r: any) =>
                    acc + (Number(r.w_ft || r.width || 0) * Number(r.l_ft || r.length || 0)),
                  0
                )
              : 0,
          roomCount: Array.isArray(fl.rooms) ? fl.rooms.length : 0,
          data: fl,
        };
      });
    }

    // 2. Secondary: backendDesign.floors_detail
    if (Array.isArray(backendDesign?.floors_detail) && backendDesign.floors_detail.length > 0) {
      return backendDesign.floors_detail.map((fd: any, idx: number) => ({
        level: idx,
        label: idx === 0 ? 'GF' : idx === 1 ? 'FF' : 'RF',
        name: fd.name || (idx === 0 ? 'Ground Floor' : 'First Floor'),
        coveredAreaSqFt: fd.covered_area_sqft || 0,
        roomCount: fd.rooms_count || 0,
        data: { level: idx, rooms: [] },
      }));
    }

    // 3. Fallback: single ground floor with drawingModel fallback
    const fallbackRooms = Array.isArray(drawingModel?.rooms) && drawingModel.rooms.length > 0
      ? drawingModel.rooms
      : (Array.isArray(backendDesign?.room_schedule) ? backendDesign.room_schedule : []);

    const computedArea = fallbackRooms.reduce(
      (acc: number, r: any) =>
        acc + (Number(r.w_ft || r.width || 0) * Number(r.l_ft || r.length || 0)),
      0
    );

    return [
      {
        level: 0,
        label: 'GF',
        name: 'Ground Floor',
        coveredAreaSqFt: computedArea || backendDesign?.covered_area_sqft || 1125,
        roomCount: fallbackRooms.length || (Array.isArray(backendDesign?.room_schedule) ? backendDesign.room_schedule.length : 6),
        data: {
          level: 0,
          rooms: fallbackRooms,
          doors: Array.isArray(drawingModel?.doors) ? drawingModel.doors : [],
          windows: Array.isArray(drawingModel?.windows) ? drawingModel.windows : [],
          furniture: Array.isArray(drawingModel?.furniture) ? drawingModel.furniture : [],
        },
      },
    ];
  }, [layoutJson, backendDesign, drawingModel]);

  // Active Floor Object
  const currentFloor = useMemo(() => {
    const found = floorsList.find((f: any) => f.level === activeLevel);
    return found || floorsList[0] || { level: 0, name: 'Ground Floor', data: { rooms: [] } };
  }, [floorsList, activeLevel]);

  // Extract plot geometry
  const plotWidthFt = Number(
    layoutJson?.plot_width_ft ||
      drawingModel?.metadata?.plot_w ||
      backendDesign?.plot?.width_ft ||
      (plotPreset === '1_kanal' ? 50 : plotPreset === '10_marla' ? 35 : plotPreset === '7_marla' ? 30 : 25)
  );

  const plotLengthFt = Number(
    layoutJson?.plot_length_ft ||
      drawingModel?.metadata?.plot_l ||
      backendDesign?.plot?.length_ft ||
      (plotPreset === '1_kanal' ? 90 : plotPreset === '10_marla' ? 65 : plotPreset === '7_marla' ? 52.5 : 45)
  );

  const frontSetbackFt = Number(
    layoutJson?.front_setback_ft || drawingModel?.metadata?.front_setback || backendDesign?.plot?.front_setback_ft || 5.0
  );
  const rearSetbackFt = Number(
    layoutJson?.rear_setback_ft || drawingModel?.metadata?.rear_setback || backendDesign?.plot?.rear_setback_ft || 5.0
  );
  const sideSetbackFt = Number(
    layoutJson?.side_setback_ft || drawingModel?.metadata?.side_setback || backendDesign?.plot?.side_setback_ft || 0.0
  );

  // Floor stats for properties inspector
  const activeFloorMeta = useMemo(() => {
    const rms: any[] = (Array.isArray(currentFloor?.data?.rooms) && currentFloor.data.rooms.length > 0)
      ? currentFloor.data.rooms
      : (Array.isArray(drawingModel?.rooms) ? drawingModel.rooms : []);

    const beds = rms.filter(
      (r: any) =>
        String(r.category || r.type || '').toLowerCase() === 'bedroom' ||
        String(r.name || '').toLowerCase().includes('bed')
    ).length;
    const baths = rms.filter(
      (r: any) =>
        String(r.category || r.type || '').toLowerCase() === 'bath' ||
        String(r.name || '').toLowerCase().includes('bath')
    ).length;

    const coveredArea = currentFloor.coveredAreaSqFt || rms.reduce(
      (acc: number, r: any) =>
        acc + (Number(r.w_ft || r.width || 0) * Number(r.l_ft || r.length || 0)),
      0
    );

    return {
      level: currentFloor.level,
      name: currentFloor.name,
      coveredAreaSqFt: coveredArea,
      roomCount: rms.length,
      bedroomCount: beds,
      bathCount: baths,
    };
  }, [currentFloor, drawingModel]);

  const handleLevelChange = useCallback(
    (lvl: number) => {
      setActiveLevel(lvl);
      setSelectedObject(null);
      if (onFloorChange) onFloorChange(lvl);
    },
    [onFloorChange]
  );

  return (
    <div
      className={`flex flex-col bg-white border border-[#E2E7E1] rounded-2xl overflow-hidden shadow-xs relative transition-all ${
        isFullscreen ? 'fixed inset-0 z-50 rounded-none border-none' : 'w-full h-[760px]'
      } ${className}`}
    >
      {/* 1. TOP TOOLBAR */}
      <WorkspaceToolbar
        projectTitle={projectTitle}
        plotDimensionsText={`${plotWidthFt}' × ${plotLengthFt}' (${plotPreset.replace('_', ' ')})`}
        zoom={zoom}
        onZoomIn={() => setZoom((prev) => Math.min(12.0, +(prev * 1.25).toFixed(2)))}
        onZoomOut={() => setZoom((prev) => Math.max(0.25, +(prev / 1.25).toFixed(2)))}
        onFitScreen={() => setZoom(1.0)}
        showGrid={showGrid}
        onToggleGrid={() => setShowGrid((prev) => !prev)}
        showDimensions={showDimensions}
        onToggleDimensions={() => setShowDimensions((prev) => !prev)}
        showFurniture={showFurniture}
        onToggleFurniture={() => setShowFurniture((prev) => !prev)}
        unit={unit}
        onToggleUnit={() => setUnit((prev) => (prev === 'imperial' ? 'metric' : 'imperial'))}
        isFullscreen={isFullscreen}
        onToggleFullscreen={() => setIsFullscreen((prev) => !prev)}
        onSave={onSave}
        onExportDxf={onExportDxf}
        onExportPng={onExportPng}
        isSaving={isSaving}
      />

      {/* 2. MAIN WORKSPACE BODY (Left Toolbox + Central Canvas + Right Properties) */}
      <div className="flex-1 flex min-h-0 relative overflow-hidden">
        {/* Left Vertical Architectural Toolbox */}
        <LeftToolPanel
          activeTool={activeTool}
          onSelectTool={(t) => setActiveTool(t)}
          showFurniture={showFurniture}
          onToggleFurniture={() => setShowFurniture((prev) => !prev)}
          showGrid={showGrid}
          onToggleGrid={() => setShowGrid((prev) => !prev)}
          showDimensions={showDimensions}
          onToggleDimensions={() => setShowDimensions((prev) => !prev)}
        />

        {/* Central Workspace with Floor Selector & Precision CAD Canvas */}
        <div className="flex-1 flex flex-col min-w-0 relative h-full">
          {/* Floating Floor Selector */}
          <FloorSelector
            floors={floorsList}
            activeLevel={activeLevel}
            onSelectLevel={handleLevelChange}
          />

          {/* Central 2D Architectural CAD Canvas */}
          <ArchitecturalCanvas
            drawingModel={drawingModel}
            floorData={currentFloor.data}
            plotWidthFt={plotWidthFt}
            plotLengthFt={plotLengthFt}
            frontSetbackFt={frontSetbackFt}
            rearSetbackFt={rearSetbackFt}
            sideSetbackFt={sideSetbackFt}
            activeTool={activeTool}
            selectedObject={selectedObject}
            onSelectObject={setSelectedObject}
            showGrid={showGrid}
            showDimensions={showDimensions}
            showFurniture={showFurniture}
            unit={unit}
            zoom={zoom}
            onZoomChange={setZoom}
            onCursorMove={setCursorCoords}
          />
        </div>

        {/* Right Collapsible Properties Inspector */}
        <PropertiesPanel
          isOpen={isPropertiesOpen}
          onToggle={() => setIsPropertiesOpen((prev) => !prev)}
          selectedObject={selectedObject}
          onClearSelection={() => setSelectedObject(null)}
          projectMeta={{
            title: projectTitle,
            style: style,
            plotWidthFt: plotWidthFt,
            plotLengthFt: plotLengthFt,
            frontSetbackFt: frontSetbackFt,
            rearSetbackFt: rearSetbackFt,
            sideSetbackFt: sideSetbackFt,
            totalCoveredSqFt: backendDesign?.covered_area_sqft,
            floorsCount: floorsList.length,
            bedroomsCount: backendDesign?.requirements?.parsed?.bedrooms,
            bathroomsCount: backendDesign?.requirements?.parsed?.bathrooms,
            authority: backendDesign?.bylaw_context?.authority || 'LDA',
          }}
          activeFloorMeta={activeFloorMeta}
          unit={unit}
        />
      </div>

      {/* 3. BOTTOM MEASUREMENT & STATUS BAR */}
      <StatusBar
        cursorCoords={cursorCoords}
        zoom={zoom}
        activeTool={activeTool}
        unit={unit}
        showGrid={showGrid}
        selectedObjectName={
          selectedObject
            ? selectedObject.type === 'room'
              ? `${selectedObject.data.name} (${selectedObject.data.w_ft || selectedObject.data.width || 10}' × ${
                  selectedObject.data.l_ft || selectedObject.data.length || 10
                }')`
              : selectedObject.type === 'door'
              ? `Door ${selectedObject.data.id || ''}`
              : `Window ${selectedObject.data.id || ''}`
            : null
        }
      />
    </div>
  );
};
