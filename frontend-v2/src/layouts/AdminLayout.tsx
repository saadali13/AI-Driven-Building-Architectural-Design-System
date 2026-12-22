import React, { useMemo } from 'react';
import {
  LayoutDashboard,
  BarChart3,
  Users,
  Shield,
  BadgeCheck,
  FolderKanban,
  LayoutGrid,
  Database,
  BookOpen,
  Calculator,
  Cpu,
  Store,
  MessageSquareWarning,
  AlertTriangle,
  FileText,
  ScrollText,
  Settings,
  HelpCircle,
} from 'lucide-react';
import { RoleAppShell, SidebarGroup } from './RoleAppShell';
import { hasScope, useAdminScopes } from '../features/admin/scopeUtils';

export const AdminLayout: React.FC = () => {
  const scopes = useAdminScopes();

  const adminGroups: SidebarGroup[] = useMemo(
    () => [
      {
        title: 'Overview',
        items: [
          { label: 'Dashboard', to: '/admin', icon: LayoutDashboard, end: true },
          {
            label: 'Analytics',
            to: '/admin/analytics',
            icon: BarChart3,
            locked: !hasScope(scopes, 'analyst'),
          },
        ],
      },
      {
        title: 'People',
        collapsible: true,
        defaultOpen: true,
        items: [
          {
            label: 'User Management',
            to: '/admin/users',
            icon: Users,
            locked: !hasScope(scopes, 'user_manager'),
            end: false,
          },
          { label: 'Role Management', to: '/admin/roles', icon: Shield },
          {
            label: 'Architect Verification',
            to: '/admin/verification/architects',
            icon: BadgeCheck,
            locked: !hasScope(scopes, 'verifier'),
          },
          {
            label: 'Contractor Verification',
            to: '/admin/verification/contractors',
            icon: BadgeCheck,
            locked: !hasScope(scopes, 'verifier'),
          },
        ],
      },
      {
        title: 'Content',
        collapsible: true,
        items: [
          {
            label: 'Project Monitoring',
            to: '/admin/projects',
            icon: FolderKanban,
            locked: !hasScope(scopes, ['moderator', 'analyst']),
          },
          {
            label: 'Template Management',
            to: '/admin/templates',
            icon: LayoutGrid,
            locked: !hasScope(scopes, 'data_steward'),
          },
          {
            label: 'Dataset Management',
            to: '/admin/datasets',
            icon: Database,
            locked: !hasScope(scopes, 'data_steward'),
          },
          {
            label: 'Building Regulations',
            to: '/admin/regulations',
            icon: BookOpen,
            locked: !hasScope(scopes, 'data_steward'),
          },
          {
            label: 'Marketplace Management',
            to: '/admin/marketplace',
            icon: Store,
            locked: !hasScope(scopes, 'moderator'),
          },
          {
            label: 'Communication Moderation',
            to: '/admin/moderation',
            icon: MessageSquareWarning,
            locked: !hasScope(scopes, 'moderator'),
          },
          {
            label: 'Disputes & Complaints',
            to: '/admin/complaints',
            icon: AlertTriangle,
            locked: !hasScope(scopes, 'support'),
          },
        ],
      },
      {
        title: 'Money',
        collapsible: true,
        items: [
          {
            label: 'Cost Configuration',
            to: '/admin/costs',
            icon: Calculator,
            locked: !hasScope(scopes, 'data_steward'),
          },
          {
            label: 'Reports',
            to: '/admin/reports',
            icon: FileText,
            locked: !hasScope(scopes, 'analyst'),
          },
        ],
      },
      {
        title: 'System',
        collapsible: true,
        items: [
          {
            label: 'AI Services',
            to: '/admin/ai',
            icon: Cpu,
          },
          { label: 'Audit Logs', to: '/admin/audit', icon: ScrollText },
          {
            label: 'System Settings',
            to: '/admin/settings',
            icon: Settings,
            locked: !hasScope(scopes, 'super_admin'),
          },
          {
            label: 'Database & knowledge base',
            to: '/admin/system-status',
            icon: Database,
            locked: !(
              hasScope(scopes, 'data_steward') ||
              hasScope(scopes, 'analyst') ||
              hasScope(scopes, 'super_admin')
            ),
          },
          { label: 'Admin Guide', to: '/admin/help', icon: HelpCircle },
        ],
      },
    ],
    [scopes]
  );

  return (
    <RoleAppShell
      roleLabel="Administrator"
      roleBadgeTone="ink"
      groups={adminGroups}
      profilePath="/admin/roles"
      settingsPath="/admin/settings"
      helpPath="/admin/help"
      searchTargetPath="/admin/users"
    />
  );
};
