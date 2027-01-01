import React, { useEffect, useState } from 'react';
import * as Dialog from '@radix-ui/react-dialog';
import { Command } from 'cmdk';
import { Search, FolderKanban, ArrowRight, Sun, Moon, LogOut } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import type { SidebarGroup } from './RoleAppShell';
import { apiService } from '../services/apiService';
import { getProjectId, getProjectTitle, type BackendProjectItem } from '../features/homeowner/projectHelpers';

interface CommandPaletteProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  groups: SidebarGroup[];
  roleLabel: string;
  searchTargetPath?: string;
  themeMode: 'light' | 'dark';
  onToggleTheme: () => void;
  onLogout: () => void;
}

export const CommandPalette: React.FC<CommandPaletteProps> = ({
  open,
  onOpenChange,
  groups,
  roleLabel,
  searchTargetPath,
  themeMode,
  onToggleTheme,
  onLogout,
}) => {
  const navigate = useNavigate();
  const [projects, setProjects] = useState<BackendProjectItem[]>([]);
  const [query, setQuery] = useState('');

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        onOpenChange(!open);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [open, onOpenChange]);

  useEffect(() => {
    if (!open || !searchTargetPath) return;
    let alive = true;
    apiService
      .getProjects()
      .then((list) => {
        if (alive && Array.isArray(list)) setProjects(list.slice(0, 12));
      })
      .catch(() => {});
    return () => {
      alive = false;
    };
  }, [open, searchTargetPath]);

  const go = (to: string) => {
    onOpenChange(false);
    setQuery('');
    navigate(to);
  };

  const navItems = groups
    .filter((g) => !g.comingSoon)
    .flatMap((g) => g.items.map((it) => ({ ...it, group: g.title })));

  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-black/65 backdrop-blur-[2px]" />
        <Dialog.Content
          aria-label="Global command palette"
          className="fixed left-1/2 top-[16%] z-50 w-[calc(100%-2rem)] max-w-lg -translate-x-1/2 rounded-[12px] border border-[var(--border)] bg-[var(--surface-1)] text-[var(--text)] shadow-2xl overflow-hidden focus:outline-none"
        >
          <Dialog.Title className="sr-only">Search pages, projects, and actions</Dialog.Title>
          <Command className="w-full" shouldFilter>
            <div className="flex items-center gap-2.5 border-b border-[var(--border)] px-3.5 py-2.5">
              <Search className="h-4 w-4 text-[var(--muted)] shrink-0" aria-hidden="true" />
              <Command.Input
                value={query}
                onValueChange={setQuery}
                placeholder={`Search ${roleLabel.toLowerCase()} pages, projects, actions…`}
                className="w-full bg-transparent text-sm text-[var(--text)] placeholder:text-[var(--muted)] focus:outline-none"
              />
              <kbd className="hidden sm:inline-flex items-center rounded border border-[var(--border)] bg-[var(--surface-2)] px-1.5 py-0.5 text-[10px] font-mono text-[var(--text-2)]">
                ESC
              </kbd>
            </div>
            <Command.List className="max-h-80 overflow-y-auto p-2 space-y-2 text-xs">
              <Command.Empty className="py-8 text-center text-[var(--text-2)]">
                No matching pages or projects.
              </Command.Empty>

              <Command.Group heading="Pages" className="px-1 text-[10px] font-semibold uppercase tracking-wider text-[var(--muted)]">
                <div className="mt-1 space-y-0.5 font-normal normal-case tracking-normal">
                  {navItems.map((item) => {
                    const Icon = item.icon;
                    return (
                      <Command.Item
                        key={item.to}
                        value={`${item.label} ${item.group}`}
                        onSelect={() => go(item.to)}
                        className="flex items-center justify-between gap-2 rounded-[6px] px-2.5 py-2 text-xs text-[var(--text)] aria-selected:bg-[var(--accent)] aria-selected:text-[var(--on-accent)] cursor-pointer"
                      >
                        <span className="flex items-center gap-2.5 min-w-0">
                          <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                          <span className="truncate font-medium">{item.label}</span>
                        </span>
                        <span className="text-[10px] opacity-70 shrink-0">{item.group}</span>
                      </Command.Item>
                    );
                  })}
                </div>
              </Command.Group>

              {projects.length > 0 && (
                <Command.Group heading="Recent projects" className="px-1 pt-2 border-t border-[var(--border)] text-[10px] font-semibold uppercase tracking-wider text-[var(--muted)]">
                  <div className="mt-1 space-y-0.5 font-normal normal-case tracking-normal">
                    {projects.map((p) => {
                      const pid = getProjectId(p);
                      const title = getProjectTitle(p);
                      return (
                        <Command.Item
                          key={pid}
                          value={`project ${title} ${pid}`}
                          onSelect={() => go(`/app/homeowner/workspace/${encodeURIComponent(pid)}`)}
                          className="flex items-center justify-between gap-2 rounded-[6px] px-2.5 py-2 text-xs text-[var(--text)] aria-selected:bg-[var(--accent)] aria-selected:text-[var(--on-accent)] cursor-pointer"
                        >
                          <span className="flex items-center gap-2.5 min-w-0">
                            <FolderKanban className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                            <span className="truncate font-medium">{title}</span>
                          </span>
                          <ArrowRight className="h-3 w-3 shrink-0 opacity-70" aria-hidden="true" />
                        </Command.Item>
                      );
                    })}
                  </div>
                </Command.Group>
              )}

              <Command.Group heading="Actions" className="px-1 pt-2 border-t border-[var(--border)] text-[10px] font-semibold uppercase tracking-wider text-[var(--muted)]">
                <div className="mt-1 space-y-0.5 font-normal normal-case tracking-normal">
                  <Command.Item
                    value="toggle dark light theme appearance"
                    onSelect={() => {
                      onToggleTheme();
                      onOpenChange(false);
                    }}
                    className="flex items-center gap-2.5 rounded-[6px] px-2.5 py-2 text-xs text-[var(--text)] aria-selected:bg-[var(--accent)] aria-selected:text-[var(--on-accent)] cursor-pointer"
                  >
                    {themeMode === 'dark' ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
                    <span>Switch to {themeMode === 'dark' ? 'light' : 'dark'} theme</span>
                  </Command.Item>
                  <Command.Item
                    value="sign out log out"
                    onSelect={() => {
                      onOpenChange(false);
                      onLogout();
                    }}
                    className="flex items-center gap-2.5 rounded-[6px] px-2.5 py-2 text-xs text-[var(--danger)] aria-selected:bg-[var(--danger)] aria-selected:text-white cursor-pointer"
                  >
                    <LogOut className="h-3.5 w-3.5" />
                    <span>Sign out</span>
                  </Command.Item>
                </div>
              </Command.Group>
            </Command.List>
          </Command>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
};
