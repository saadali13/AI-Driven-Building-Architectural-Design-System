import React, { useMemo } from 'react';
import { BILLING_ENABLED } from '../config/billing';
import {
  LayoutDashboard,
  FolderKanban,
  FileCheck2,
  Calculator,
  Package,
  Users,
  Store,
  Bell,
  BadgeCheck,
  LifeBuoy,
  MessageSquare,
  User,
  Settings,
  CreditCard,
  Wallet,
  ClipboardList,
  HardHat,
  BarChart3,
  FileSpreadsheet,
  Briefcase,
  Gavel,
} from 'lucide-react';
import { RoleAppShell, SidebarGroup } from './RoleAppShell';
import { usePublicConfig } from '../services/publicConfig';
import { useUnreadMessagesCount } from '../services/useUnreadMessages';

export const ContractorLayout: React.FC = () => {
  const cfg = usePublicConfig();
  const unreadMessages = useUnreadMessagesCount();
  const verSoon = cfg?.feature_verification === false ? 'Soon' : undefined;
  const mkSoon = cfg?.feature_marketplace === false ? 'Soon' : undefined;
  const msgSoon = cfg?.feature_messaging === false ? 'Soon' : undefined;

  const contractorGroups: SidebarGroup[] = useMemo(
    () => [
      {
        title: 'Work & Contracts',
        items: [
          { label: 'Overview', to: '/app/contractor', icon: LayoutDashboard },
          { label: 'Find work', to: '/app/contractor/find-work', icon: Briefcase },
          { label: 'My bids', to: '/app/contractor/my-bids', icon: Gavel },
          { label: 'Quotations / BOQ', to: '/app/contractor/quotations', icon: ClipboardList },
          { label: 'Sites (contracts)', to: '/app/contractor/progress', icon: HardHat },
          { label: 'Messages', to: '/app/contractor/messages', icon: MessageSquare, badge: msgSoon ?? (unreadMessages > 0 ? unreadMessages : undefined) },
          { label: 'Site Reports', to: '/app/contractor/reports', icon: FileSpreadsheet },
        ],
      },
      {
        title: 'Account',
        collapsible: true,
        items: [
          { label: 'Profile', to: '/app/contractor/profile', icon: User },
          { label: 'Settings', to: '/app/contractor/settings', icon: Settings },
          ...(BILLING_ENABLED ? [{ label: 'Billing & Plans', to: '/app/contractor/billing', icon: CreditCard }] : []),
          { label: 'Get Verified', to: '/app/contractor/verification', icon: BadgeCheck, badge: verSoon },
        ],
      },
      {
        title: 'More',
        collapsible: true,
        items: [
          { label: 'Material prices', to: '/app/contractor/prices', icon: Wallet },
          { label: 'Team & equipment', to: '/app/contractor/team', icon: Users },
          { label: 'Portfolio', to: '/app/contractor/portfolio', icon: FolderKanban },
          { label: 'Marketplace listing', to: '/app/contractor/listings', icon: Store, badge: mkSoon },
          { label: 'Earnings', to: '/app/contractor/earnings', icon: BarChart3 },
          { label: 'Client Designs', to: '/app/contractor/projects', icon: FolderKanban },
          { label: 'Approved Drawings', to: '/app/contractor/drawings', icon: FileCheck2 },
          { label: 'Bill of Quantities', to: '/app/contractor/boq', icon: Calculator },
          { label: 'Material Estimation', to: '/app/contractor/materials', icon: Package },
          { label: 'Labour Estimation', to: '/app/contractor/labour', icon: Users },
          { label: 'Notifications', to: '/app/contractor/notifications', icon: Bell },
          { label: 'Report a Problem', to: '/app/contractor/complaints', icon: LifeBuoy },
        ],
      },
    ],
    [verSoon, mkSoon, msgSoon, unreadMessages]
  );

  return (
    <RoleAppShell
      roleLabel="Contractor"
      roleBadgeTone="ink"
      groups={contractorGroups}
      profilePath="/app/contractor/profile"
      settingsPath="/app/contractor/settings"
      notificationsPath="/app/contractor/notifications"
    />
  );
};
