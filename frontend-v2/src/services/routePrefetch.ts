import { apiService } from './apiService';
import { communityApi } from './communityApi';
import { release2Api } from './release2Api';

const prefetched = new Set<string>();

/**
 * Prefetches the route's lazy JS chunk and its primary GET request on hover/focus.
 * Deduplicated per route path so repeated hovers are zero-cost.
 */
export function prefetchRoute(to: string): void {
  const path = to.split('?')[0];
  if (prefetched.has(path)) return;
  prefetched.add(path);

  // 1. Chunk prefetch
  if (path === '/app/homeowner') {
    void import('../features/homeowner/HomeownerDashboardPage');
    void apiService.getProjects().catch(() => {});
  } else if (path === '/app/homeowner/new-design') {
    void import('../features/homeowner/NewDesignPage');
  } else if (path === '/app/homeowner/projects') {
    void import('../features/homeowner/MyProjectsPage');
    void apiService.getProjects().catch(() => {});
  } else if (path === '/app/homeowner/templates') {
    void import('../features/homeowner/TemplatesPage');
    void apiService.getTemplates().catch(() => {});
  } else if (path === '/app/homeowner/marketplace') {
    void import('../features/community/MarketplacePage');
    void communityApi.getMarketplaceListings().catch(() => {});
  } else if (path === '/app/homeowner/budget-planner') {
    void import('../features/homeowner/BudgetPlannerPage');
    void release2Api.getBudget(null).catch(() => {});
  } else if (path === '/app/homeowner/construction-tracker') {
    void import('../features/homeowner/ConstructionTrackerPage');
    void release2Api.getTracker().catch(() => {});
  } else if (path === '/app/homeowner/notifications' || path.endsWith('/notifications')) {
    void import('../features/community/NotificationsPage');
    void communityApi.getNotices().catch(() => {});
  } else if (path.endsWith('/messages')) {
    void import('../features/community/MessagesPage');
    void communityApi.getConversations().catch(() => {});
  } else if (path === '/app/architect' || path === '/app/contractor') {
    void import('../features/dashboards/RoleDashboards');
  } else if (path === '/admin') {
    void import('../features/admin/pages/AdminDashboardPage');
  } else if (path === '/admin/users') {
    void import('../features/admin/pages/AdminUsersPage');
  } else if (path.endsWith('/profile')) {
    void import('../features/account/ProfilePage');
  } else if (path.endsWith('/settings')) {
    void import('../features/account/SettingsPage');
  } else if (path.endsWith('/billing')) {
    void import('../features/homeowner/BillingPlansPage');
  }
}
