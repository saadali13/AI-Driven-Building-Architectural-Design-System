import { UserRole } from '../types';

export const PERMISSIONS = {
  PROJECT_CREATE: 'project:create',
  PROJECT_READ_OWN: 'project:read:own',
  PROJECT_READ_ASSIGNED: 'project:read:assigned',
  PROJECT_UPDATE_OWN: 'project:update:own',
  PROJECT_DELETE_OWN: 'project:delete:own',
  PROJECT_SHARE: 'project:share',
  DESIGN_GENERATE: 'design:generate',
  DESIGN_BRIEF_APPROVE: 'design:brief:approve',
  DESIGN_EDIT_TECHNICAL: 'design:edit:technical',
  DESIGN_REVIEW: 'design:review',
  DESIGN_APPROVE: 'design:approve',
  DESIGN_PROPOSE_CHANGE: 'design:propose-change',
  COST_VIEW: 'cost:view',
  BOQ_GENERATE: 'boq:generate',
  CONSTRUCTION_TRACK: 'construction:track',
  RATES_MANAGE: 'rates:manage',
  TEMPLATES_USE: 'templates:use',
  TEMPLATES_MANAGE: 'templates:manage',
  MARKETPLACE_BROWSE: 'marketplace:browse',
  MARKETPLACE_LIST_SERVICES: 'marketplace:list',
  QUOTATION_SUBMIT: 'quotation:submit',
  MESSAGES_USE: 'messages:use',
  USERS_MANAGE: 'users:manage',
  VERIFICATION_MANAGE: 'verification:manage',
  DATASETS_MANAGE: 'datasets:manage',
  REGULATIONS_MANAGE: 'regulations:manage',
  AI_SERVICES_MANAGE: 'ai:manage',
  AUDIT_VIEW: 'audit:view',
  MODERATION_MANAGE: 'moderation:manage',
} as const;

export type Permission = (typeof PERMISSIONS)[keyof typeof PERMISSIONS];

export const ROLE_PERMISSIONS: Record<UserRole, Permission[]> = {
  customer: [
    PERMISSIONS.PROJECT_CREATE,
    PERMISSIONS.PROJECT_READ_OWN,
    PERMISSIONS.PROJECT_UPDATE_OWN,
    PERMISSIONS.PROJECT_DELETE_OWN,
    PERMISSIONS.PROJECT_SHARE,
    PERMISSIONS.DESIGN_GENERATE,
    PERMISSIONS.DESIGN_BRIEF_APPROVE,
    PERMISSIONS.COST_VIEW,
    PERMISSIONS.TEMPLATES_USE,
    PERMISSIONS.MARKETPLACE_BROWSE,
    PERMISSIONS.MESSAGES_USE,
  ],
  architect: [
    PERMISSIONS.PROJECT_CREATE,
    PERMISSIONS.PROJECT_READ_ASSIGNED,
    PERMISSIONS.DESIGN_EDIT_TECHNICAL,
    PERMISSIONS.DESIGN_REVIEW,
    PERMISSIONS.DESIGN_APPROVE,
    PERMISSIONS.COST_VIEW,
    PERMISSIONS.TEMPLATES_USE,
    PERMISSIONS.MARKETPLACE_LIST_SERVICES,
    PERMISSIONS.QUOTATION_SUBMIT,
    PERMISSIONS.MESSAGES_USE,
  ],
  contractor: [
    PERMISSIONS.PROJECT_READ_ASSIGNED,
    PERMISSIONS.DESIGN_PROPOSE_CHANGE,
    PERMISSIONS.COST_VIEW,
    PERMISSIONS.BOQ_GENERATE,
    PERMISSIONS.CONSTRUCTION_TRACK,
    PERMISSIONS.MARKETPLACE_LIST_SERVICES,
    PERMISSIONS.QUOTATION_SUBMIT,
    PERMISSIONS.MESSAGES_USE,
  ],
  provider: [
    PERMISSIONS.PROJECT_READ_ASSIGNED,
    PERMISSIONS.COST_VIEW,
    PERMISSIONS.MARKETPLACE_LIST_SERVICES,
    PERMISSIONS.QUOTATION_SUBMIT,
    PERMISSIONS.MESSAGES_USE,
  ],
  admin: [
    PERMISSIONS.PROJECT_READ_ASSIGNED,
    PERMISSIONS.COST_VIEW,
    PERMISSIONS.RATES_MANAGE,
    PERMISSIONS.TEMPLATES_MANAGE,
    PERMISSIONS.USERS_MANAGE,
    PERMISSIONS.VERIFICATION_MANAGE,
    PERMISSIONS.DATASETS_MANAGE,
    PERMISSIONS.REGULATIONS_MANAGE,
    PERMISSIONS.AI_SERVICES_MANAGE,
    PERMISSIONS.AUDIT_VIEW,
    PERMISSIONS.MODERATION_MANAGE,
  ],
};

export function hasPermission(role: UserRole | undefined | null, permission: Permission): boolean {
  if (!role) return false;
  return ROLE_PERMISSIONS[role]?.includes(permission) ?? false;
}

export function hasAllPermissions(role: UserRole | undefined | null, required: Permission[]): boolean {
  if (!role) return false;
  return required.every((p) => hasPermission(role, p));
}

export function getRoleHomeRoute(role: UserRole): string {
  switch (role) {
    case 'customer':
      return '/app/homeowner';
    case 'architect':
      return '/app/architect';
    case 'contractor':
      return '/app/contractor';
    case 'provider':
      return '/app/provider';
    case 'admin':
      return '/app/admin';
  }
}

export const ROLE_LABELS: Record<UserRole, string> = {
  customer: 'Homeowner',
  architect: 'Architect',
  contractor: 'Contractor',
  provider: 'Service Provider',
  admin: 'Administrator',
};
