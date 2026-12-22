import { useAuth } from '../../auth/useAuth';

export type AdminScope =
  | 'super_admin'
  | 'user_manager'
  | 'verifier'
  | 'moderator'
  | 'support'
  | 'data_steward'
  | 'finance'
  | 'analyst';

export const ALL_ADMIN_SCOPES: AdminScope[] = [
  'super_admin',
  'user_manager',
  'verifier',
  'moderator',
  'support',
  'data_steward',
  'finance',
  'analyst',
];

export const SCOPE_META: Record<
  AdminScope,
  { label: string; description: string; unlocks: string[] }
> = {
  super_admin: {
    label: 'Super Admin',
    description: 'Everything, including assigning scopes, System Settings, and AI Services keys. At least one must always exist.',
    unlocks: ['All admin modules', 'Role Management (edit scopes)', 'System Settings', 'AI Services keys'],
  },
  user_manager: {
    label: 'User Manager',
    description: 'Manage users: suspend/unsuspend, force logout, reset daily quota, and change non-admin roles.',
    unlocks: ['User Management'],
  },
  finance: {
    label: 'Finance',
    description: 'Payments, refunds and reconciliation; records offline payments for design verification.',
    unlocks: ['Payments', 'Design Verification (payments)'],
  },
  verifier: {
    label: 'Verifier',
    description: 'Review and decide Architect, Contractor, and Service Provider verification applications.',
    unlocks: ['Architect Verification', 'Contractor Verification', 'Provider Verification'],
  },
  moderator: {
    label: 'Moderator',
    description: 'Project Monitoring actions, Marketplace Management, and Communication Moderation.',
    unlocks: ['Project Monitoring', 'Marketplace Management', 'Communication Moderation'],
  },
  support: {
    label: 'Support',
    description: 'Investigate and resolve user disputes and platform complaints.',
    unlocks: ['Disputes & Complaints'],
  },
  data_steward: {
    label: 'Data Steward',
    description: 'Curate Templates, RAG Datasets, Building Regulations, and Cost Configuration.',
    unlocks: ['Template Management', 'Dataset Management', 'Building Regulations', 'Cost Configuration'],
  },
  analyst: {
    label: 'Analyst',
    description: 'Read-only access to platform Analytics and downloadable Reports.',
    unlocks: ['Analytics', 'Reports', 'Project Monitoring (read-only)'],
  },
};

export function useAdminScopes(): AdminScope[] {
  const { user } = useAuth();
  if (!user || user.role !== 'admin') return [];
  const raw = user.scopes;
  if (!Array.isArray(raw)) return [];
  return raw.filter((s): s is AdminScope => s in SCOPE_META);
}

export function hasScope(scopes: readonly string[], required: AdminScope | AdminScope[]): boolean {
  if (scopes.includes('super_admin')) return true;
  const list = Array.isArray(required) ? required : [required];
  return list.some((s) => scopes.includes(s));
}
