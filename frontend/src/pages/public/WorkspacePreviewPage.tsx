import React, { useEffect, useState } from 'react';
import { FloorPlanWorkspace } from '../../components/architectural/workspace/FloorPlanWorkspace';

export const WorkspacePreviewPage: React.FC = () => {
  if (!import.meta.env.DEV) {
    return (
      <div className="w-full min-h-screen bg-slate-100 p-12 text-center text-slate-500 font-sans">
        Workspace Preview is only available in development mode.
      </div>
    );
  }

  const [layout, setLayout] = useState<any>(null);

  useEffect(() => {
    fetch('/api/drawing_model?project_id=archi_35x65_modern_con_e0f863&floor=0')
      .then((r) => r.json())
      .then((d) => {
        if (d.success && d.drawing_model) {
          // Wrap drawing model or layout for workspace
          setLayout({
            plot_width_ft: d.drawing_model.metadata?.plot_w || 35.0,
            plot_length_ft: d.drawing_model.metadata?.plot_l || 65.0,
            front_setback_ft: 5.0,
            rear_setback_ft: 5.0,
            side_setback_ft: 0.0,
            floors: [
              {
                level: 0,
                name: 'Ground Floor',
                rooms: d.drawing_model.rooms || [],
                doors: d.drawing_model.doors || [],
                windows: d.drawing_model.windows || [],
              },
            ],
          });
        }
      })
      .catch((err) => console.error(err));
  }, []);

  if (!layout) {
    return <div className="p-12 text-center text-slate-500">Loading CAD Drawing Model...</div>;
  }

  return (
    <div className="w-full min-h-screen bg-slate-100 p-6 flex flex-col items-center">
      <div className="w-full max-w-[1400px]">
        <FloorPlanWorkspace
          layoutJson={layout}
          projectTitle="10 Marla Modern Residence (e0f863)"
          plotPreset="10_marla"
          initialFloorIndex={0}
        />
      </div>
    </div>
  );
};
