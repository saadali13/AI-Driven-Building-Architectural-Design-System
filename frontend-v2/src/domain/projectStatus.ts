import { UserRole } from '../types';
import { BadgeTone } from '../design-system';

export type ProjectLifecycleStatus =
  | 'draft'
  | 'brief_ready'
  | 'brief_approved'
  | 'generating'
  | 'generated'
  | 'failed'
  | 'under_architect_review'
  | 'changes_requested'
  | 'resubmitted'
  | 'approved'
  | 'rejected'
  | 'construction_assigned'
  | 'in_construction'
  | 'completed'
  | 'archived';

export interface StatusMeta {
  label: string;
  tone: BadgeTone;
  transitionsByRole: Partial<Record<UserRole, ProjectLifecycleStatus[]>>;
  nextActionByRole: Partial<Record<UserRole, string>>;
}

export const PROJECT_STATUS_META: Record<ProjectLifecycleStatus, StatusMeta> = {
  draft: {
    label: 'Draft',
    tone: 'neutral',
    transitionsByRole: { customer: ['brief_ready', 'archived'] },
    nextActionByRole: { customer: 'Complete requirements & prepare Design Brief' },
  },
  brief_ready: {
    label: 'Brief Ready',
    tone: 'warning',
    transitionsByRole: { customer: ['brief_approved', 'draft'] },
    nextActionByRole: { customer: 'Review and approve Design Brief' },
  },
  brief_approved: {
    label: 'Brief Approved',
    tone: 'accent',
    transitionsByRole: { customer: ['generating'] },
    nextActionByRole: { customer: 'Start AI architectural generation' },
  },
  generating: {
    label: 'Generating',
    tone: 'accent',
    transitionsByRole: { customer: ['generated', 'failed'] },
    nextActionByRole: { customer: 'Wait for generation job to finish' },
  },
  generated: {
    label: 'AI Generated',
    tone: 'accent',
    transitionsByRole: { customer: ['under_architect_review', 'brief_ready', 'archived'] },
    nextActionByRole: { customer: 'Inspect 2D/3D/Cost or send for Architect review' },
  },
  failed: {
    label: 'Generation Failed',
    tone: 'danger',
    transitionsByRole: { customer: ['brief_ready', 'generating'] },
    nextActionByRole: { customer: 'Adjust brief and retry generation' },
  },
  under_architect_review: {
    label: 'Under Architect Review',
    tone: 'warning',
    transitionsByRole: { architect: ['approved', 'changes_requested', 'rejected'] },
    nextActionByRole: {
      customer: 'Awaiting PCATP architect review',
      architect: 'Inspect drawings and submit review decision',
    },
  },
  changes_requested: {
    label: 'Changes Requested',
    tone: 'warning',
    transitionsByRole: { customer: ['resubmitted'], architect: ['resubmitted'] },
    nextActionByRole: { customer: 'Apply requested modifications and resubmit' },
  },
  resubmitted: {
    label: 'Resubmitted',
    tone: 'accent',
    transitionsByRole: { architect: ['approved', 'changes_requested', 'rejected'] },
    nextActionByRole: { architect: 'Re-verify revised drawings' },
  },
  approved: {
    label: 'Architect Approved',
    tone: 'success',
    transitionsByRole: { customer: ['construction_assigned', 'archived'] },
    nextActionByRole: {
      customer: 'Assign a contractor or export approved drawings',
      contractor: 'Prepare BOQ from approved drawings',
    },
  },
  rejected: {
    label: 'Rejected',
    tone: 'danger',
    transitionsByRole: { customer: ['draft', 'archived'] },
    nextActionByRole: { customer: 'Review rejection reason and revise brief' },
  },
  construction_assigned: {
    label: 'Construction Assigned',
    tone: 'ink',
    transitionsByRole: { contractor: ['in_construction'] },
    nextActionByRole: { contractor: 'Confirm BOQ and begin construction tracking' },
  },
  in_construction: {
    label: 'In Construction',
    tone: 'accent',
    transitionsByRole: { contractor: ['completed'] },
    nextActionByRole: { contractor: 'Log milestone progress & budget updates' },
  },
  completed: {
    label: 'Completed',
    tone: 'success',
    transitionsByRole: { customer: ['archived'] },
    nextActionByRole: { customer: 'Archive or leave professional review' },
  },
  archived: {
    label: 'Archived',
    tone: 'neutral',
    transitionsByRole: { customer: ['draft'] },
    nextActionByRole: {},
  },
};

export function getAllowedTransitions(status: ProjectLifecycleStatus, role: UserRole): ProjectLifecycleStatus[] {
  return PROJECT_STATUS_META[status]?.transitionsByRole[role] ?? [];
}

export function getNextAction(status: ProjectLifecycleStatus, role: UserRole): string | undefined {
  return PROJECT_STATUS_META[status]?.nextActionByRole[role];
}
