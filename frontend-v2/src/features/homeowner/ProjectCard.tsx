import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { Trash2, Pencil, Share2 } from 'lucide-react';
import { Card, Badge, Button } from '../../design-system';
import { ShareProjectModal } from '../shared/ShareProjectModal';
import { formatDimensionsFtIn, sqFtToMarla } from '../../domain/units';
import { formatPKRShort } from '../../domain/currency';
import {
  BackendProjectItem,
  getProjectId,
  getProjectTitle,
  getProjectPlanImage,
  getProject3DImage,
  getProjectDate,
  isDesignReady,
} from './projectHelpers';

interface ProjectCardProps {
  project: BackendProjectItem;
  openTo?: string;
  pinnedBadge?: string;
  onRename?: (project: BackendProjectItem) => void;
  onDelete?: (project: BackendProjectItem) => void;
  delayMs?: number;
}

export const ProjectCard: React.FC<ProjectCardProps> = ({
  project,
  openTo,
  pinnedBadge,
  onRename,
  onDelete,
  delayMs = 0,
}) => {
  const pid = getProjectId(project);
  const title = getProjectTitle(project);
  const img3d = getProject3DImage(project);
  const imgPlan = getProjectPlanImage(project);
  const w = project.plot?.width_ft || project.plot_width_ft;
  const l = project.plot?.length_ft || project.plot_length_ft;
  const marlaVal = (project.plot as any)?.marla || (w && l ? `${sqFtToMarla(w * l).toFixed(1)} Marla` : '');
  const storeys = project.storeys ?? project.floors;
  const bedrooms = (project as any).bedrooms;
  const cost = project.total_cost_pkr ?? project.design_cost?.summary?.grand_total_pkr;
  const dateStr = getProjectDate(project);
  const ready = isDesignReady(project);
  const targetUrl = openTo || `/app/homeowner/workspace/${encodeURIComponent(pid)}`;
  const [shareOpen, setShareOpen] = useState(false);

  return (
    <Card
      padding="none"
      className="overflow-hidden flex flex-col justify-between bg-white border-[var(--border)] hover:-translate-y-0.5 hover:shadow-md transition-all duration-200 animate-fade-rise"
      style={delayMs ? { animationDelay: `${delayMs}ms` } : undefined}
    >
      <div>
        <div className="relative aspect-[4/3] bg-[#FAF8F5] border-b border-[var(--border)] overflow-hidden flex items-center justify-center">
          {img3d ? (
            <>
              <img
                src={img3d}
                alt={`${title} 3D render`}
                loading="lazy"
                className="w-full h-[108%] object-cover object-[center_40%]"
              />
              {imgPlan && (
                <div className="absolute bottom-2 right-2 w-16 h-12 rounded-[6px] bg-white border border-[var(--border)] shadow-sm p-0.5 overflow-hidden">
                  <img src={imgPlan} alt={`${title} plan`} className="w-full h-full object-contain" />
                </div>
              )}
            </>
          ) : imgPlan ? (
            <img
              src={imgPlan}
              alt={`${title} floor plan`}
              loading="lazy"
              className="w-full h-full object-contain bg-white p-2"
            />
          ) : (
            <div className="flex flex-col items-center justify-center text-center p-4 space-y-2">
              <svg viewBox="0 0 120 72" className="w-24 h-14" aria-hidden="true">
                <rect x="14" y="10" width="92" height="52" rx="4" fill="#FFFFFF" stroke="#0F1B2D" strokeWidth="1.4" />
                <rect x="22" y="18" width="36" height="22" fill="#E6F4F1" stroke="#0F766E" strokeWidth="1.2" />
                <rect x="64" y="18" width="34" height="36" fill="#FAF8F5" stroke="#0F1B2D" strokeWidth="1.2" />
              </svg>
              <span className="text-[11px] text-[var(--text-2)] font-medium">Open to generate preview</span>
            </div>
          )}
        </div>

        <div className="p-4 space-y-1.5">
          <div className="flex items-start justify-between gap-2">
            <h3 className="text-sm font-semibold text-ink-900 line-clamp-1">{title}</h3>
            <div className="flex items-center gap-1 shrink-0">
              {pinnedBadge && <Badge tone="accent">{pinnedBadge}</Badge>}
              <Badge tone={ready ? 'success' : 'neutral'}>
                {ready ? 'Design ready' : project.status || 'Saved'}
              </Badge>
            </div>
          </div>
          {(w && l) || project.version || dateStr ? (
            <p className="text-xs font-mono text-[var(--text-2)] tabular-nums">
              {w && l ? `${formatDimensionsFtIn(w, l)}${marlaVal ? ` (${typeof marlaVal === 'number' ? `${Math.round(marlaVal * 10) / 10} Marla` : marlaVal})` : ''}` : ''}
              {w && l && project.version ? ' · ' : ''}
              {project.version ? `v${project.version}` : ''}
              {dateStr ? `${(w && l) || project.version ? ' · ' : ''}${dateStr}` : ''}
            </p>
          ) : null}
          {(storeys || bedrooms || project.style) && (
            <p className="text-[11px] text-[var(--text-2)]">
              {[
                storeys ? `${storeys} storey${Number(storeys) > 1 ? 's' : ''}` : '',
                bedrooms ? `${bedrooms} bed` : '',
                project.style || '',
              ]
                .filter(Boolean)
                .join(' · ')}
            </p>
          )}
          {cost ? (
            <p className="text-xs font-mono font-semibold text-[var(--accent)] tabular-nums">
              Est. {formatPKRShort(cost)}
            </p>
          ) : null}
        </div>
      </div>

      <div className="px-4 py-2.5 bg-[#FAF8F5] border-t border-[var(--border)] flex flex-wrap items-center justify-between gap-x-2 gap-y-1.5">
        <div className="flex items-center gap-1.5">
          <Link to={targetUrl}>
            <Button variant="secondary" size="sm">Open</Button>
          </Link>
          {!(project as any).read_only && (
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setShareOpen(true)}
              leftIcon={<Share2 className="h-3.5 w-3.5" />}
            >
              Share
            </Button>
          )}
        </div>
        {(onRename || onDelete) && (
          <div className="flex items-center gap-1">
            {onRename && (
              <Button
                variant="ghost"
                size="sm"
                onClick={() => onRename(project)}
                leftIcon={<Pencil className="h-3.5 w-3.5" />}
              >
                Rename
              </Button>
            )}
            {onDelete && (
              <Button
                variant="ghost"
                size="sm"
                onClick={() => onDelete(project)}
                className="text-danger hover:bg-red-50"
                leftIcon={<Trash2 className="h-3.5 w-3.5" />}
              >
                Delete
              </Button>
            )}
          </div>
        )}
      </div>

      <ShareProjectModal
        open={shareOpen}
        onClose={() => setShareOpen(false)}
        projectId={pid}
        projectTitle={title}
      />
    </Card>
  );
};
