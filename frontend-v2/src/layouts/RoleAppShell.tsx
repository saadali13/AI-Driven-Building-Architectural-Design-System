import React, { useEffect, useRef, useState } from 'react';
import { NavLink, Link, Outlet, useLocation, useNavigate } from 'react-router-dom';
import * as Popover from '@radix-ui/react-popover';
import * as DropdownMenu from '@radix-ui/react-dropdown-menu';
import * as Avatar from '@radix-ui/react-avatar';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';
import {
  Search,
  ChevronLeft,
  ChevronRight,
  ChevronDown,
  Menu,
  X,
  LogOut,
  HelpCircle,
  Lock,
  Bell,
  Moon,
  Sun,
  User,
  Settings,
  LayoutDashboard,
  PlusCircle,
  FolderKanban,
  FileCheck2,
  Calculator,
  MessageSquare,
  Wallet,
} from 'lucide-react';
import { BrandMark } from '../components/BrandMark';
import { useAuth } from '../auth/useAuth';
import { Badge, Tooltip, useTheme } from '../design-system';
import { communityApi, normalizeNoticeLink, type NoticeItem } from '../services/communityApi';
import { CommandPalette } from './CommandPalette';
import { prefetchRoute } from '../services/routePrefetch';

export interface SidebarNavItem {
  label: string;
  to: string;
  icon: React.ElementType;
  badge?: number | string;
  locked?: boolean;
  end?: boolean;
}

export interface SidebarGroup {
  title: string;
  items: SidebarNavItem[];
  comingSoon?: boolean;
  collapsible?: boolean;
  defaultOpen?: boolean;
}

const MENU_KEY = 'archicraft_menu_groups';

export interface RoleAppShellProps {
  roleLabel: string;
  roleBadgeTone?: 'accent' | 'success' | 'ink' | 'warning';
  groups: SidebarGroup[];
  profilePath: string;
  settingsPath: string;
  helpPath?: string;
  searchTargetPath?: string;
  messagesPath?: string;
  notificationsPath?: string;
}

export const RoleAppShell: React.FC<RoleAppShellProps> = ({
  roleLabel,
  roleBadgeTone = 'accent',
  groups,
  profilePath,
  settingsPath,
  helpPath,
  searchTargetPath,
  notificationsPath,
}) => {
  const { user, designsToday, dailyLimit, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const reducedMotion = useReducedMotion();
  const { resolved: themeMode, toggleDark } = useTheme();

  const [collapsed, setCollapsed] = useState(false);
  const [isTabletRail, setIsTabletRail] = useState(() =>
    typeof window !== 'undefined' ? window.innerWidth >= 768 && window.innerWidth < 1280 : false
  );
  const [mobileOpen, setMobileOpen] = useState(false);
  const drawerRef = useRef<HTMLDivElement>(null);
  const touchStartXRef = useRef<number | null>(null);
  const [cmdOpen, setCmdOpen] = useState(false);
  const [bellOpen, setBellOpen] = useState(false);
  const [notices, setNotices] = useState<NoticeItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [comingSoonOpen, setComingSoonOpen] = useState(false);
  const [openGroups, setOpenGroups] = useState<Record<string, boolean>>(() => {
    try {
      return JSON.parse(localStorage.getItem(MENU_KEY) || '{}') || {};
    } catch {
      return {};
    }
  });

  useEffect(() => {
    const mq = window.matchMedia('(min-width: 768px) and (max-width: 1279px)');
    const update = () => setIsTabletRail(mq.matches);
    update();
    mq.addEventListener('change', update);
    return () => mq.removeEventListener('change', update);
  }, []);

  useEffect(() => {
    if (!mobileOpen) return;
    drawerRef.current?.focus();
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setMobileOpen(false);
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [mobileOpen]);

  const effectiveCollapsed = collapsed || isTabletRail;

  useEffect(() => {
    if (!user) return;
    let alive = true;
    communityApi
      .getNotices()
      .then((res) => {
        if (!alive) return;
        setNotices(res.items || []);
        setUnreadCount(res.unread || 0);
      })
      .catch(() => {});
    return () => {
      alive = false;
    };
  }, [user]);

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const breadcrumbs = location.pathname
    .split('/')
    .filter(Boolean)
    .slice(1)
    .map((s) => s.replace(/-/g, ' '));

  const mainGroups = groups.filter((g) => !g.comingSoon);
  const soonGroups = groups.filter((g) => g.comingSoon);

  const renderNavItem = (item: SidebarNavItem, isMobile: boolean) => {
    const Icon = item.icon;
    const pillId = isMobile ? 'sidebar-pill-mobile' : 'sidebar-pill-desktop';
    const linkEl = (
      <NavLink
        key={item.to}
        to={item.to}
        end={item.end ?? item.to.split('/').length <= 3}
        onMouseEnter={() => prefetchRoute(item.to)}
        onFocus={() => prefetchRoute(item.to)}
        onClick={() => isMobile && setMobileOpen(false)}
        className={({ isActive }) =>
          `relative flex items-center gap-2.5 px-2.5 py-2 rounded-[6px] text-xs font-medium transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent)] ${
            item.locked ? 'opacity-55 ' : ''
          }${isActive ? 'text-[var(--on-accent)] font-semibold' : 'text-[var(--text-2)] hover:bg-[var(--surface-2)] hover:text-[var(--text)]'}`
        }
        title={effectiveCollapsed && !isMobile ? item.label : undefined}
      >
        {({ isActive }) => (
          <>
            {isActive && (
              <motion.span
                layoutId={pillId}
                transition={reducedMotion ? { duration: 0 } : { type: 'spring', stiffness: 400, damping: 32 }}
                className="absolute inset-0 rounded-[6px] bg-[var(--accent)] shadow-xs"
                aria-hidden="true"
              />
            )}
            <Icon className="h-4 w-4 shrink-0 relative z-10" aria-hidden="true" />
            {(!effectiveCollapsed || isMobile) && (
              <span className="relative z-10 flex-1 flex items-center justify-between gap-2 min-w-0">
                <span className="truncate">{item.label}</span>
                <span className="flex items-center gap-1 shrink-0">
                  {((typeof item.badge === 'number' && item.badge > 0) ||
                    (typeof item.badge === 'string' && item.badge.length > 0)) && (
                    <span className={`px-1.5 py-0.5 rounded-full text-[10px] font-mono leading-none ${isActive ? 'bg-black/15 text-[var(--on-accent)]' : 'bg-[var(--surface-2)] text-[var(--text-2)]'}`}>
                      {item.badge}
                    </span>
                  )}
                  {item.locked && <Lock className="h-3 w-3 opacity-70" aria-label="Scope required" />}
                </span>
              </span>
            )}
          </>
        )}
      </NavLink>
    );
    if (effectiveCollapsed && !isMobile) {
      return (
        <Tooltip key={item.to} content={item.label}>
          {linkEl}
        </Tooltip>
      );
    }
    return linkEl;
  };

  const renderSidebarContent = (isMobile: boolean) => (
    <div className="flex flex-col h-full min-h-0 bg-[var(--surface-1)] text-[var(--text)] select-none">
      {/* Brand Header */}
      <div className="h-14 px-4 flex items-center justify-between border-b border-[var(--border)] shrink-0">
        <Link to="/" className="flex items-center gap-2.5 min-w-0">
          <BrandMark size={32} />
          {(!effectiveCollapsed || isMobile) && (
            <div className="truncate">
              <p className="text-sm font-bold tracking-tight leading-none text-[var(--text)]">ArchiCraft</p>
              <p className="text-[10px] text-[var(--text-2)] mt-0.5">AI Studio</p>
            </div>
          )}
        </Link>
        {isMobile ? (
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            aria-label="Close navigation"
            className="p-1 text-slate-400 hover:text-white cursor-pointer"
          >
            <X className="h-5 w-5" />
          </button>
        ) : (
          <button
            type="button"
            onClick={() => setCollapsed(!collapsed)}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            className="hidden xl:inline-flex p-1 rounded text-slate-400 hover:text-white hover:bg-white/10 cursor-pointer"
          >
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
        )}
      </div>

      {/* Nav Groups */}
      <nav aria-label={`${roleLabel} navigation`} className="flex-1 min-h-0 overflow-y-auto px-2.5 py-4 space-y-4">
        {mainGroups.map((group) => {
          // the same menu on every page: a group closes only when the person closes it, and stays closed
          const isOpen = !group.collapsible || (openGroups[group.title] ?? true);
          const toggleGroup = () =>
            setOpenGroups((prev) => {
              const next = { ...prev, [group.title]: !isOpen };
              try {
                localStorage.setItem(MENU_KEY, JSON.stringify(next));
              } catch {
                // the menu still works, it is only not remembered
              }
              return next;
            });

          return (
            <div key={group.title} className="space-y-1">
              {(!effectiveCollapsed || isMobile) &&
                (group.collapsible ? (
                  <button
                    type="button"
                    onClick={toggleGroup}
                    aria-expanded={isOpen}
                    className="w-full flex items-center justify-between px-2.5 py-1.5 rounded-[6px] text-[11px] font-semibold uppercase tracking-wider text-slate-400 hover:text-[var(--text)] hover:bg-[var(--surface-2)] cursor-pointer"
                  >
                    <span className="inline-flex items-center gap-1.5">
                      <span>{group.title}</span>
                      <span className="text-[10px] font-mono text-[var(--text-3)]">({group.items.length})</span>
                    </span>
                    <ChevronDown
                      className={`h-3.5 w-3.5 transition-transform duration-[120ms] ease-out ${
                        isOpen ? 'rotate-180' : ''
                      }`}
                    />
                  </button>
                ) : (
                  <p className="px-2.5 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                    {group.title}
                  </p>
                ))}
              {isOpen && (
                <div className="space-y-0.5">{group.items.map((item) => renderNavItem(item, isMobile))}</div>
              )}
            </div>
          );
        })}

        {soonGroups.length > 0 && (!effectiveCollapsed || isMobile) && (
          <div className="pt-2 border-t border-white/10 space-y-1.5">
            <button
              type="button"
              onClick={() => setComingSoonOpen((o) => !o)}
              aria-expanded={comingSoonOpen}
              className="w-full flex items-center justify-between px-2.5 py-1.5 rounded-[6px] text-[11px] font-semibold text-slate-300 hover:bg-white/10 cursor-pointer"
            >
              <span className="inline-flex items-center gap-2">
                <span>Coming soon</span>
                <span className="px-1.5 py-0.5 rounded-full bg-[var(--accent-soft)] text-[var(--accent)] text-[9px] font-bold">
                  {soonGroups.reduce((acc, g) => acc + g.items.length, 0)}
                </span>
              </span>
              <ChevronDown
                className={`h-3.5 w-3.5 transition-transform duration-[120ms] ease-out ${
                  comingSoonOpen ? 'rotate-180' : ''
                }`}
              />
            </button>
            {comingSoonOpen && (
              <div className="space-y-0.5 pl-1 opacity-85">
                {soonGroups.flatMap((g) => g.items).map((item) => renderNavItem(item, isMobile))}
              </div>
            )}
          </div>
        )}
      </nav>

      {/* Bottom Role Badge */}
      <div className="p-3 border-t border-white/10 shrink-0">
        {!effectiveCollapsed || isMobile ? (
          <div className="flex items-center justify-between gap-2">
            <Badge tone={roleBadgeTone}>{roleLabel}</Badge>
            <button
              type="button"
              onClick={handleLogout}
              title="Sign out"
              aria-label="Sign out"
              className="p-1.5 rounded text-slate-400 hover:text-white hover:bg-white/10 cursor-pointer"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        ) : (
          <button
            type="button"
            onClick={handleLogout}
            title="Sign out"
            aria-label="Sign out"
            className="w-full flex justify-center p-1.5 rounded text-slate-400 hover:text-white hover:bg-white/10 cursor-pointer"
          >
            <LogOut className="h-4 w-4" />
          </button>
        )}
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-[var(--bg)] text-[var(--ink)]">
      {/* Desktop & Tablet Rail Sidebar (>= 768px) */}
      <aside
        className={`hidden md:block shrink-0 overflow-hidden border-r border-ink-700 sticky top-0 h-screen ${
          effectiveCollapsed ? 'w-16' : 'w-60'
        }`}
      >
        {renderSidebarContent(false)}
      </aside>

      {/* Mobile Drawer (<768px) */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-50 md:hidden flex"
          role="dialog"
          aria-modal="true"
          aria-label="Navigation menu"
        >
          <div
            ref={drawerRef}
            tabIndex={-1}
            onTouchStart={(e) => {
              touchStartXRef.current = e.touches[0]?.clientX ?? null;
            }}
            onTouchEnd={(e) => {
              const startX = touchStartXRef.current;
              const endX = e.changedTouches[0]?.clientX ?? null;
              if (startX !== null && endX !== null && endX - startX < -50) {
                setMobileOpen(false);
              }
              touchStartXRef.current = null;
            }}
            className="w-72 max-w-[85vw] h-full shadow-2xl animate-slide-in-right focus:outline-none"
          >
            {renderSidebarContent(true)}
          </div>
          <div
            className="flex-1 bg-ink-900/50"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-14 bg-[var(--surface-1)] border-b border-[var(--border)] px-3 sm:px-6 flex items-center justify-between gap-2 sm:gap-4 sticky top-0 z-30">
          <div className="flex items-center gap-2 sm:gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation"
              className="md:hidden min-h-[44px] min-w-[44px] inline-flex items-center justify-center rounded-[6px] text-[var(--text)] hover:bg-[var(--surface-2)] cursor-pointer"
            >
              <Menu className="h-5 w-5" />
            </button>
            <nav aria-label="Breadcrumb" className="flex items-center gap-1.5 text-xs text-slate-500 truncate">
              {breadcrumbs.map((crumb, i) => (
                <React.Fragment key={`${crumb}-${i}`}>
                  {i > 0 && <span aria-hidden="true" className="hidden sm:inline">/</span>}
                  <span
                    className={`capitalize truncate ${i < breadcrumbs.length - 1 ? 'hidden sm:inline' : 'text-sm sm:text-xs'} ${
                      i === breadcrumbs.length - 1 ? 'text-ink-900 font-semibold' : ''
                    }`}
                  >
                    {crumb}
                  </span>
                </React.Fragment>
              ))}
            </nav>
            {typeof designsToday === 'number' && typeof dailyLimit === 'number' && (
              <span className="hidden whitespace-nowrap lg:inline-flex">
                <Badge tone="neutral">{designsToday} of {dailyLimit} designs today</Badge>
              </span>
            )}
          </div>

          <div className="flex items-center gap-1.5 sm:gap-2.5 shrink-0">
            {/* Global Command Palette Trigger (Ctrl+K) - icon-only on phone */}
            <button
              type="button"
              onClick={() => setCmdOpen(true)}
              aria-label="Open command palette"
              className="inline-flex items-center justify-center gap-2 min-h-[44px] min-w-[44px] sm:min-h-0 sm:min-w-0 sm:px-2.5 sm:py-1.5 rounded-[6px] border border-[var(--border)] bg-[var(--surface-2)] hover:border-[var(--muted)] text-xs text-[var(--text-2)] cursor-pointer transition-colors"
            >
              <Search className="h-4 w-4 sm:h-3.5 sm:w-3.5" aria-hidden="true" />
              <span className="hidden md:inline">Search or jump…</span>
              <kbd className="hidden sm:inline rounded border border-[var(--border)] bg-[var(--surface-1)] px-1.5 py-0.5 text-[10px] font-mono text-[var(--text-2)]">
                Ctrl K
              </kbd>
            </button>

            {/* Dark Mode Toggle */}
            <button
              type="button"
              onClick={toggleDark}
              aria-label={themeMode === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'}
              title={themeMode === 'dark' ? 'Light mode' : 'Dark mode'}
              className="p-2 rounded-[6px] border border-[var(--border)] bg-[var(--surface-1)] hover:bg-[var(--surface-2)] text-[var(--text-2)] hover:text-[var(--text)] cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent)]"
            >
              {themeMode === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>

            {/* Notifications Bell (Radix Popover) */}
            {notificationsPath && (
              <Popover.Root open={bellOpen} onOpenChange={setBellOpen}>
                <Popover.Trigger asChild>
                  <button
                    type="button"
                    aria-label="Notifications"
                    className="relative p-2 rounded-[6px] border border-[var(--border)] bg-[var(--surface-1)] hover:bg-[var(--surface-2)] text-[var(--text-2)] hover:text-[var(--text)] cursor-pointer"
                  >
                    <Bell className="h-4 w-4" />
                    {unreadCount > 0 && (
                      <span className="absolute -top-1 -right-1 h-4 min-w-[16px] px-1 rounded-full bg-[var(--accent)] text-[var(--on-accent)] font-bold text-[10px] font-mono flex items-center justify-center">
                        {unreadCount}
                      </span>
                    )}
                  </button>
                </Popover.Trigger>
                <Popover.Portal>
                  <Popover.Content
                    align="end"
                    sideOffset={6}
                    className="w-80 bg-[var(--surface-1)] border border-[var(--border)] rounded-[10px] shadow-2xl z-50 text-xs overflow-hidden text-[var(--text)]"
                  >
                    <div className="px-3.5 py-2.5 border-b border-[var(--border)] flex items-center justify-between">
                      <span className="font-semibold text-[var(--text)]">Notifications</span>
                      {unreadCount > 0 && (
                        <button
                          type="button"
                          onClick={async () => {
                            await communityApi.markNoticesRead({ all: true }).catch(() => {});
                            setUnreadCount(0);
                            setNotices((prev) => prev.map((n) => ({ ...n, read: true })));
                          }}
                          className="text-[11px] font-semibold text-[var(--accent)] hover:underline cursor-pointer"
                        >
                          Mark all read
                        </button>
                      )}
                    </div>
                    <div className="max-h-64 overflow-y-auto divide-y divide-[var(--border)]">
                      {notices.length === 0 ? (
                        <p className="p-4 text-[var(--text-2)] text-center">No notifications yet.</p>
                      ) : (
                        notices.slice(0, 6).map((n) => (
                          <button
                            key={String(n.id)}
                            type="button"
                            onClick={async () => {
                              setBellOpen(false);
                              if (!n.read) {
                                await communityApi.markNoticesRead({ ids: [n.id] }).catch(() => {});
                                setUnreadCount((c) => Math.max(0, c - 1));
                                setNotices((prev) => prev.map((item) => (item.id === n.id ? { ...item, read: true } : item)));
                              }
                              navigate(normalizeNoticeLink(n.link, user?.role) || notificationsPath);
                            }}
                            className={`w-full text-left px-3.5 py-2.5 hover:bg-[var(--surface-2)] cursor-pointer transition-colors ${n.read ? '' : 'bg-[var(--surface-2)]/70'}`}
                          >
                            <div className="flex items-center gap-2">
                              {!n.read && <span className="h-1.5 w-1.5 rounded-full bg-[var(--accent)] shrink-0" />}
                              <p className="font-medium text-[var(--text)] truncate">{n.title}</p>
                            </div>
                            {n.body && <p className="text-[11px] text-[var(--text-2)] truncate mt-0.5">{n.body}</p>}
                          </button>
                        ))
                      )}
                    </div>
                    <Link
                      to={notificationsPath}
                      onClick={() => setBellOpen(false)}
                      className="block text-center py-2.5 border-t border-[var(--border)] font-semibold text-[var(--accent)] hover:bg-[var(--surface-2)]"
                    >
                      View all notifications
                    </Link>
                  </Popover.Content>
                </Popover.Portal>
              </Popover.Root>
            )}

            {/* Profile Menu (Radix DropdownMenu + Avatar) */}
            <DropdownMenu.Root>
              <DropdownMenu.Trigger asChild>
                <button
                  type="button"
                  aria-label="Account menu"
                  className="flex items-center gap-2 pl-1.5 pr-2.5 py-1 rounded-[6px] border border-[var(--border)] bg-[var(--surface-1)] hover:bg-[var(--surface-2)] text-xs font-medium text-[var(--text)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent)] cursor-pointer"
                >
                  <Avatar.Root className="h-6 w-6 rounded-full bg-[var(--accent)] text-[var(--on-accent)] text-[11px] font-bold flex items-center justify-center overflow-hidden">
                    <Avatar.Fallback delayMs={0}>
                      {user?.name?.charAt(0).toUpperCase() || 'U'}
                    </Avatar.Fallback>
                  </Avatar.Root>
                  <span className="hidden sm:inline max-w-[120px] truncate">{user?.name}</span>
                  <ChevronDown className="h-3.5 w-3.5 text-[var(--text-2)]" aria-hidden="true" />
                </button>
              </DropdownMenu.Trigger>
              <DropdownMenu.Portal>
                <DropdownMenu.Content
                  align="end"
                  sideOffset={6}
                  className="w-52 bg-[var(--surface-1)] border border-[var(--border)] rounded-[10px] shadow-2xl py-1 z-50 text-xs text-[var(--text)]"
                >
                  <div className="px-3 py-2 border-b border-[var(--border)]">
                    <p className="font-semibold text-[var(--text)] truncate">{user?.name}</p>
                    <p className="text-[11px] text-[var(--text-2)] truncate">{user?.email}</p>
                  </div>
                  <DropdownMenu.Item
                    onSelect={() => navigate(profilePath)}
                    className="flex items-center gap-2 px-3 py-2 hover:bg-[var(--surface-2)] cursor-pointer outline-none"
                  >
                    <User className="h-3.5 w-3.5 text-[var(--text-2)]" />
                    Profile
                  </DropdownMenu.Item>
                  <DropdownMenu.Item
                    onSelect={() => navigate(settingsPath)}
                    className="flex items-center gap-2 px-3 py-2 hover:bg-[var(--surface-2)] cursor-pointer outline-none"
                  >
                    <Settings className="h-3.5 w-3.5 text-[var(--text-2)]" />
                    Settings
                  </DropdownMenu.Item>
                  {helpPath && (
                    <DropdownMenu.Item
                      onSelect={() => navigate(helpPath)}
                      className="flex items-center gap-2 px-3 py-2 hover:bg-[var(--surface-2)] cursor-pointer outline-none"
                    >
                      <HelpCircle className="h-3.5 w-3.5 text-[var(--text-2)]" />
                      Help & Support
                    </DropdownMenu.Item>
                  )}
                  <DropdownMenu.Separator className="my-1 h-px bg-[var(--border)]" />
                  <DropdownMenu.Item
                    onSelect={handleLogout}
                    className="flex items-center gap-2 px-3 py-2 text-[var(--danger)] hover:bg-[var(--surface-2)] cursor-pointer outline-none"
                  >
                    <LogOut className="h-3.5 w-3.5" />
                    Sign out
                  </DropdownMenu.Item>
                </DropdownMenu.Content>
              </DropdownMenu.Portal>
            </DropdownMenu.Root>
          </div>
          <CommandPalette
            open={cmdOpen}
            onOpenChange={setCmdOpen}
            groups={groups}
            roleLabel={roleLabel}
            searchTargetPath={searchTargetPath}
            themeMode={themeMode}
            onToggleTheme={toggleDark}
            onLogout={handleLogout}
          />
        </header>

        {/* Main Workspace Container — high-frequency route switch: no entrance animation */}
        <main className="flex-1 p-4 sm:p-6 pb-24 md:pb-6 max-w-[1440px] w-full mx-auto">
          <Outlet />
        </main>

        {/* Phone Bottom Tab Bar (<768px) for 4 main role actions */}
        {(user?.role === 'customer' || user?.role === 'architect' || user?.role === 'contractor') && (
          <nav
            aria-label="Mobile quick navigation"
            className="md:hidden fixed bottom-0 inset-x-0 z-30 border-t border-[var(--border)] bg-[var(--surface-1)]/95 backdrop-blur-md grid grid-cols-4 h-16 px-1"
          >
            {(user.role === 'architect'
              ? [
                  { label: 'Overview', to: '/app/architect', Icon: LayoutDashboard, end: true },
                  { label: 'Reviews', to: '/app/architect/reviews', Icon: FileCheck2 },
                  { label: 'Messages', to: '/app/architect/messages', Icon: MessageSquare },
                  { label: 'Profile', to: '/app/architect/profile', Icon: User },
                ]
              : user.role === 'contractor'
              ? [
                  { label: 'Overview', to: '/app/contractor', Icon: LayoutDashboard, end: true },
                  { label: 'Designs', to: '/app/contractor/projects', Icon: FolderKanban },
                  { label: 'BOQ', to: '/app/contractor/boq', Icon: Calculator },
                  { label: 'Prices', to: '/app/contractor/prices', Icon: Wallet },
                ]
              : [
                  { label: 'Overview', to: '/app/homeowner', Icon: LayoutDashboard, end: true },
                  { label: 'New design', to: '/app/homeowner/new-design', Icon: PlusCircle },
                  { label: 'Projects', to: '/app/homeowner/projects', Icon: FolderKanban },
                  { label: 'Profile', to: '/app/homeowner/profile', Icon: User },
                ]
            ).map(({ label, to, Icon, end }) => (
              <NavLink
                key={to}
                to={to}
                end={end}
                className={({ isActive }) =>
                  `flex flex-col items-center justify-center gap-0.5 min-h-[44px] text-[10px] font-medium transition-colors ${
                    isActive ? 'text-[var(--accent)]' : 'text-[var(--muted)] hover:text-[var(--ink)]'
                  }`
                }
              >
                <Icon className="h-4 w-4" aria-hidden="true" />
                <span className="truncate">{label}</span>
              </NavLink>
            ))}
          </nav>
        )}
      </div>
    </div>
  );
};
