import React from 'react';
import { PlanViewer } from './PlanViewer';

interface FloorPlan2DViewerProps {
  design: any;
  version: number;
  projectId?: string;
  readOnly?: boolean;
  onSwitchTo3D?: () => void;
  updatingOverlay?: boolean;
  initialCommentsOpen?: boolean;
}

export const FloorPlan2DViewer: React.FC<FloorPlan2DViewerProps> = ({
  design,
  version,
  projectId,
  readOnly = false,
  onSwitchTo3D,
  updatingOverlay = false,
  initialCommentsOpen = false,
}) => {
  const pid = projectId || design?.root_project_id || design?.project_id || '';
  return (
    <PlanViewer
      projectId={pid}
      design={design}
      version={version}
      readOnly={readOnly}
      onSwitchTo3D={onSwitchTo3D}
      updatingOverlay={updatingOverlay}
      initialCommentsOpen={initialCommentsOpen}
    />
  );
};
