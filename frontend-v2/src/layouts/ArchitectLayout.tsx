import React, { useMemo } from 'react';
import { BILLING_ENABLED } from '../config/billing';
import {
  LayoutDashboard,
  FileCheck2,
  MessageSquare,
  Store,
  Bell,
  BadgeCheck,
  LifeBuoy,
  User,
  Settings,
  CreditCard,
  CalendarClock,
  ShieldCheck,
  BookOpen,
  FileText,
  Briefcase,
  Gavel,
  Users,
  ClipboardList,
  Wallet,
} from 'lucide-react';
import { RoleAppShell, SidebarGroup } from './RoleAppShell';
import { usePublicConfig } from '../services/publicConfig';
import { useUnreadMessagesCount } from '../services/useUnreadMessages';

export const ArchitectLayout: React.FC = () => {
  const cfg = usePublicConfig();
  const unreadMessages = useUnreadMessagesCount();
  const verSoon = cfg?.feature_verification === false ? 'Soon' : undefined;
  const mkSoon = cfg?.feature_marketplace === false ? 'Soon' : undefined;
  const msgSoon = cfg?.feature_messaging === false ? 'Soon' : undefined;

  const architectGroups: SidebarGroup[] = useMemo(
    () => [
      {
        title: 'Work',
        items: [
          { label: 'Overview', to: '/app/architect', icon: LayoutDashboard },
          { label: 'Find work', to: '/app/architect/find-work', icon: Briefcase },
          { label: 'My bids', to: '/app/architect/my-bids', icon: Gavel },
          { label: 'Clients & contracts', to: '/app/architect/clients', icon: Users },
          { label: 'Design reviews', to: '/app/architect/reviews', icon: FileCheck2 },
          { label: 'Proposals & quotations', to: '/app/architect/proposals', icon: ClipboardList },
          { label: 'Messages', to: '/app/architect/messages', icon: MessageSquare, badge: msgSoon ?? (unreadMessages > 0 ? unreadMessages : undefined) },
        ],
      },
      {
        title: 'Account',
        collapsible: true,
        items: [
          { label: 'Profile', to: '/app/architect/profile', icon: User },
          { label: 'Settings', to: '/app/architect/settings', icon: Settings },
          ...(BILLING_ENABLED ? [{ label: 'Billing & Plans', to: '/app/architect/billing', icon: CreditCard }] : []),
          { label: 'Get Verified', to: '/app/architect/verification', icon: BadgeCheck, badge: verSoon },
        ],
      },
      {
        title: 'More',
        collapsible: true,
        items: [
          { label: 'Consultations', to: '/app/architect/consultations', icon: CalendarClock },
          { label: 'Portfolio', to: '/app/architect/portfolio', icon: Store, badge: mkSoon },
          { label: 'Bylaw tools', to: '/app/architect/regulations', icon: BookOpen },
          { label: 'Earnings', to: '/app/architect/earnings', icon: Wallet },
          { label: 'Validation Reports', to: '/app/architect/validation', icon: ShieldCheck },
          { label: 'Technical Documents', to: '/app/architect/documents', icon: FileText },
          { label: 'Notifications', to: '/app/architect/notifications', icon: Bell },
          { label: 'Report a Problem', to: '/app/architect/complaints', icon: LifeBuoy },
        ],
      },
    ],
    [verSoon, mkSoon, msgSoon, unreadMessages]
  );

  return (
    <RoleAppShell
      roleLabel="Architect"
      roleBadgeTone="accent"
      groups={architectGroups}
      profilePath="/app/architect/profile"
      settingsPath="/app/architect/settings"
      notificationsPath="/app/architect/notifications"
    />
  );
};
