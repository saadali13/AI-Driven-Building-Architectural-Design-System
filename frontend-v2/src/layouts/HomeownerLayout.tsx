import React, { useMemo } from 'react';
import { BILLING_ENABLED } from '../config/billing';
import {
  LayoutDashboard,
  PlusCircle,
  FolderKanban,
  PenTool,
  Box,
  Layers,
  Calculator,
  Sparkles,
  LayoutGrid,
  Bookmark,
  History,
  Share2,
  Store,
  Bell,
  LifeBuoy,
  User,
  Settings,
  HelpCircle,
  Wallet,
  HardHat,
  FileText,
  CreditCard,
} from 'lucide-react';
import { RoleAppShell, SidebarGroup } from './RoleAppShell';
import { usePublicConfig } from '../services/publicConfig';
import { useUnreadMessagesCount } from '../services/useUnreadMessages';

export const HomeownerLayout: React.FC = () => {
  const cfg = usePublicConfig();
  const unreadMessages = useUnreadMessagesCount();
  const mkSoon = cfg?.feature_marketplace === false ? 'Soon' : undefined;

  const homeownerGroups: SidebarGroup[] = useMemo(
    () => [
      {
        title: 'Design',
        items: [
          { label: 'Overview', to: '/app/homeowner', icon: LayoutDashboard },
          { label: 'New Design', to: '/app/homeowner/new-design', icon: PlusCircle },
          { label: 'My Projects', to: '/app/homeowner/projects', icon: FolderKanban },
          { label: '2D Floor Planner', to: '/app/homeowner/planner-2d', icon: PenTool },
          { label: '3D House Viewer', to: '/app/homeowner/viewer-3d', icon: Box },
          { label: 'Front Elevation', to: '/app/homeowner/elevation', icon: Layers },
          { label: 'Cost Estimation', to: '/app/homeowner/cost', icon: Calculator },
        ],
      },
      {
        title: 'Account',
        collapsible: true,
        items: [
          { label: 'Profile', to: '/app/homeowner/profile', icon: User },
          { label: 'Settings', to: '/app/homeowner/settings', icon: Settings },
          ...(BILLING_ENABLED ? [{ label: 'Billing & Plans', to: '/app/homeowner/billing', icon: CreditCard }] : []),
          { label: 'Help & Support', to: '/app/homeowner/help', icon: HelpCircle },
        ],
      },
      {
        title: 'More',
        collapsible: true,
        items: [
          { label: 'AI Design Assistant', to: '/app/homeowner/assistant', icon: Sparkles },
          { label: 'Templates', to: '/app/homeowner/templates', icon: LayoutGrid },
          { label: 'Saved Designs', to: '/app/homeowner/saved', icon: Bookmark },
          { label: 'Design History', to: '/app/homeowner/history', icon: History },
          { label: 'Shared Projects', to: '/app/homeowner/shared', icon: Share2 },
          { label: 'Jobs & Bids', to: '/app/homeowner/jobs', icon: HardHat },
          { label: 'Marketplace', to: '/app/homeowner/marketplace', icon: Store, badge: mkSoon ?? (unreadMessages > 0 ? unreadMessages : undefined) },
          { label: 'Budget Planner', to: '/app/homeowner/budget-planner', icon: Wallet },
          { label: 'Construction Tracker', to: '/app/homeowner/construction-tracker', icon: HardHat },
          { label: 'Document Vault', to: '/app/homeowner/documents', icon: FileText },
          { label: 'Notifications', to: '/app/homeowner/notifications', icon: Bell },
          { label: 'Report a Problem', to: '/app/homeowner/complaints', icon: LifeBuoy },
        ],
      },
    ],
    [mkSoon, unreadMessages]
  );

  return (
    <RoleAppShell
      roleLabel="Homeowner"
      roleBadgeTone="accent"
      groups={homeownerGroups}
      profilePath="/app/homeowner/profile"
      settingsPath="/app/homeowner/settings"
      helpPath="/app/homeowner/help"
      notificationsPath="/app/homeowner/notifications"
      searchTargetPath="/app/homeowner/projects"
    />
  );
};
