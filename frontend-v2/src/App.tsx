import React, { lazy, Suspense } from 'react';
import { BrowserRouter, Routes, Route, Navigate, useLocation, useSearchParams } from 'react-router-dom';
import { Toaster } from 'sonner';
import { UpgradePrompt } from './components/UpgradePrompt';
import { BILLING_ENABLED } from './config/billing';
import { AuthProvider } from './auth/AuthProvider';
import { PublicConfigBanner } from './components/PublicConfigBanner';
import { RouteErrorBoundary } from './components/RouteErrorBoundary';
import { SIZE_PAGES } from './seo/pages';
import { RouteMeta } from './components/RouteMeta';
import { Skeleton } from './design-system';
import { useAuth } from './auth/useAuth';
import { ProtectedRoute } from './auth/ProtectedRoute';
import { getRoleHomeRoute } from './auth/permissions';

import { PublicLayout } from './layouts/PublicLayout';
import { AuthLayout } from './layouts/AuthLayout';
import { HomeownerLayout } from './layouts/HomeownerLayout';
import { ArchitectLayout } from './layouts/ArchitectLayout';
import { ContractorLayout } from './layouts/ContractorLayout';
import { ProviderLayout } from './layouts/ProviderLayout';
import { AdminLayout } from './layouts/AdminLayout';

const HomeownerMessagesRedirect: React.FC = () => {
  const [params] = useSearchParams();
  const next = new URLSearchParams(params);
  next.set('tab', 'conversations');
  return <Navigate to={`/app/homeowner/marketplace?${next.toString()}`} replace />;
};

const SearchPages = () => import('./seo/SearchPages');
const HouseDesignIndexPage = lazy(() => SearchPages().then((m) => ({ default: m.HouseDesignIndexPage })));
const HouseSizePage = lazy(() => SearchPages().then((m) => ({ default: m.HouseSizePage })));
const FrontElevationPage = lazy(() => SearchPages().then((m) => ({ default: m.FrontElevationPage })));
const ConstructionCostPage = lazy(() => SearchPages().then((m) => ({ default: m.ConstructionCostPage })));
const BylawsPage = lazy(() => SearchPages().then((m) => ({ default: m.BylawsPage })));
const HouseMapPage = lazy(() => SearchPages().then((m) => ({ default: m.HouseMapPage })));
const House3dPage = lazy(() => SearchPages().then((m) => ({ default: m.House3dPage })));
const CornerHousePage = lazy(() => SearchPages().then((m) => ({ default: m.CornerHousePage })));
const SingleStoreyPage = lazy(() => SearchPages().then((m) => ({ default: m.SingleStoreyPage })));
const NakshaPage = lazy(() => SearchPages().then((m) => ({ default: m.NakshaPage })));
const LandingPage = lazy(() => import('./features/landing/LandingPage').then((m) => ({ default: m.LandingPage })));
const CoreFeaturesSection = lazy(() => import('./features/landing/CoreFeaturesSection').then((m) => ({ default: m.CoreFeaturesSection })));
const HowItWorksPage = lazy(() => import('./features/landing/PublicInfoPages').then((m) => ({ default: m.HowItWorksPage })));
const GalleryPage = lazy(() => import('./features/landing/PublicInfoPages').then((m) => ({ default: m.GalleryPage })));
const PublicTemplatesPage = lazy(() => import('./features/landing/PublicInfoPages').then((m) => ({ default: m.PublicTemplatesPage })));
const AboutPage = lazy(() => import('./features/landing/PublicInfoPages').then((m) => ({ default: m.AboutPage })));
const ContactPage = lazy(() => import('./features/landing/PublicInfoPages').then((m) => ({ default: m.ContactPage })));
const PrivacyPage = lazy(() => import('./features/landing/LegalPages').then((m) => ({ default: m.PrivacyPage })));
const TermsPage = lazy(() => import('./features/landing/LegalPages').then((m) => ({ default: m.TermsPage })));
const RefundPage = lazy(() => import('./features/landing/LegalPages').then((m) => ({ default: m.RefundPage })));
const AcceptableUsePage = lazy(() => import('./features/landing/LegalPages').then((m) => ({ default: m.AcceptableUsePage })));
const PublicSectionPage = lazy(() => import('./features/landing/PublicInfoPages').then((m) => ({ default: m.PublicSectionPage })));
const ProfessionalsPage = lazy(() => import('./features/landing/PublicInfoPages').then((m) => ({ default: m.ProfessionalsPage })));
const PricingPage = lazy(() => import('./features/landing/PublicInfoPages').then((m) => ({ default: m.PricingPage })));

const LoginPage = lazy(() => import('./features/auth/AuthPages').then((m) => ({ default: m.LoginPage })));
const SignUpPage = lazy(() => import('./features/auth/AuthPages').then((m) => ({ default: m.SignUpPage })));
const ForgotPasswordPage = lazy(() => import('./features/auth/AuthPages').then((m) => ({ default: m.ForgotPasswordPage })));
const ChooseAccountPage = lazy(() => import('./features/auth/SocialSignIn').then((m) => ({ default: m.ChooseAccountPage })));
const OAuthCallbackPage = lazy(() => import('./features/auth/SocialSignIn').then((m) => ({ default: m.OAuthCallbackPage })));
const ResetPasswordPage = lazy(() => import('./features/auth/AuthPages').then((m) => ({ default: m.ResetPasswordPage })));
const VerifyEmailPage = lazy(() => import('./features/auth/AuthPages').then((m) => ({ default: m.VerifyEmailPage })));
const PendingVerificationPage = lazy(() => import('./features/auth/AuthPages').then((m) => ({ default: m.PendingVerificationPage })));
const ForbiddenPage = lazy(() => import('./features/auth/ErrorPages').then((m) => ({ default: m.ForbiddenPage })));
const NotFoundPage = lazy(() => import('./features/auth/ErrorPages').then((m) => ({ default: m.NotFoundPage })));

const ArchitectDashboardPage = lazy(() => import('./features/dashboards/RoleDashboards').then((m) => ({ default: m.ArchitectDashboardPage })));
const ContractorDashboardPage = lazy(() => import('./features/dashboards/RoleDashboards').then((m) => ({ default: m.ContractorDashboardPage })));
const AdminDashboardPage = lazy(() => import('./features/admin/pages/AdminDashboardPage').then((m) => ({ default: m.AdminDashboardPage })));
const AdminUsersPage = lazy(() => import('./features/admin/pages/AdminUsersPage').then((m) => ({ default: m.AdminUsersPage })));
const AdminUserDetailPage = lazy(() => import('./features/admin/pages/AdminUserDetailPage').then((m) => ({ default: m.AdminUserDetailPage })));
const AdminRolesPage = lazy(() => import('./features/admin/pages/AdminRolesPage').then((m) => ({ default: m.AdminRolesPage })));
const AdminProjectsPage = lazy(() => import('./features/admin/pages/AdminProjectsPage').then((m) => ({ default: m.AdminProjectsPage })));
const AdminAuditPage = lazy(() => import('./features/admin/pages/AdminAuditPage').then((m) => ({ default: m.AdminAuditPage })));
const AdminSettingsPage = lazy(() => import('./features/admin/pages/AdminSettingsPage').then((m) => ({ default: m.AdminSettingsPage })));
const AdminSystemStatusPage = lazy(() => import('./features/admin/pages/AdminSystemStatusPage').then((m) => ({ default: m.AdminSystemStatusPage })));
const AdminGuidePage = lazy(() => import('./features/admin/pages/AdminGuidePage').then((m) => ({ default: m.AdminGuidePage })));
const AdminAnalyticsPage = lazy(() => import('./features/admin/pages/AdminAnalyticsPage').then((m) => ({ default: m.AdminAnalyticsPage })));
const AdminReportsPage = lazy(() => import('./features/admin/pages/AdminReportsPage').then((m) => ({ default: m.AdminReportsPage })));
const AdminTemplatesPage = lazy(() => import('./features/admin/pages/AdminTemplatesPage').then((m) => ({ default: m.AdminTemplatesPage })));
const AdminDatasetsPage = lazy(() => import('./features/admin/pages/AdminDatasetsPage').then((m) => ({ default: m.AdminDatasetsPage })));
const AdminRegulationsPage = lazy(() => import('./features/admin/pages/AdminRegulationsPage').then((m) => ({ default: m.AdminRegulationsPage })));
const AdminCostsPage = lazy(() => import('./features/admin/pages/AdminCostsPage').then((m) => ({ default: m.AdminCostsPage })));
const AdminAiPage = lazy(() => import('./features/admin/pages/AdminAiPage').then((m) => ({ default: m.AdminAiPage })));
const AdminVerificationPage = lazy(() => import('./features/admin/pages/AdminVerificationPage').then((m) => ({ default: m.AdminVerificationPage })));
const AdminMarketplacePage = lazy(() => import('./features/admin/pages/AdminMarketplacePage').then((m) => ({ default: m.AdminMarketplacePage })));
const AdminModerationPage = lazy(() => import('./features/admin/pages/AdminModerationPage').then((m) => ({ default: m.AdminModerationPage })));
const AdminComplaintsPage = lazy(() => import('./features/admin/pages/AdminComplaintsPage').then((m) => ({ default: m.AdminComplaintsPage })));
const NotificationsPage = lazy(() => import('./features/community/NotificationsPage').then((m) => ({ default: m.NotificationsPage })));
const VerificationPage = lazy(() => import('./features/community/VerificationPage').then((m) => ({ default: m.VerificationPage })));
const MarketplacePage = lazy(() => import('./features/community/MarketplacePage').then((m) => ({ default: m.MarketplacePage })));
const MyListingsPage = lazy(() => import('./features/community/MyListingsPage').then((m) => ({ default: m.MyListingsPage })));
const MessagesPage = lazy(() => import('./features/community/MessagesPage').then((m) => ({ default: m.MessagesPage })));
const ComplaintsPage = lazy(() => import('./features/community/ComplaintsPage').then((m) => ({ default: m.ComplaintsPage })));
const SharedProjectsPage = lazy(() => import('./features/community/SharedProjectsPage').then((m) => ({ default: m.SharedProjectsPage })));
const ProfilePage = lazy(() => import('./features/account/ProfilePage').then((m) => ({ default: m.ProfilePage })));
const OpenFromEmail = lazy(() => import('./features/auth/OpenFromEmail').then((m) => ({ default: m.OpenFromEmail })));
const SettingsPage = lazy(() => import('./features/account/SettingsPage').then((m) => ({ default: m.SettingsPage })));

const HomeownerDashboardPage = lazy(() => import('./features/homeowner/HomeownerDashboardPage').then((m) => ({ default: m.HomeownerDashboardPage })));
const MyProjectsPage = lazy(() => import('./features/homeowner/MyProjectsPage').then((m) => ({ default: m.MyProjectsPage })));
const SavedDesignsPage = lazy(() => import('./features/homeowner/SavedDesignsPage').then((m) => ({ default: m.SavedDesignsPage })));
const DesignHistoryPage = lazy(() => import('./features/homeowner/DesignHistoryPage').then((m) => ({ default: m.DesignHistoryPage })));
const HelpSupportPage = lazy(() => import('./features/homeowner/HelpSupportPage').then((m) => ({ default: m.HelpSupportPage })));
const ProjectPickerPage = lazy(() => import('./features/homeowner/ProjectPickerPage').then((m) => ({ default: m.ProjectPickerPage })));
const CostEstimationPage = lazy(() => import('./features/homeowner/CostEstimationPage').then((m) => ({ default: m.CostEstimationPage })));
const NewDesignPage = lazy(() => import('./features/homeowner/NewDesignPage').then((m) => ({ default: m.NewDesignPage })));
const TemplatesPage = lazy(() => import('./features/homeowner/TemplatesPage').then((m) => ({ default: m.TemplatesPage })));
const DesignWorkspacePage = lazy(() => import('./features/workspace/DesignWorkspacePage').then((m) => ({ default: m.DesignWorkspacePage })));
const ArchitectReviewsPage = lazy(() => import('./features/architect/ArchitectReviewsPage').then((m) => ({ default: m.ArchitectReviewsPage })));
const ContractorDrawingsPage = lazy(() => import('./features/contractor/ContractorPages').then((m) => ({ default: m.ContractorDrawingsPage })));
const ContractorBoqPage = lazy(() => import('./features/contractor/ContractorPages').then((m) => ({ default: m.ContractorBoqPage })));
const ContractorMaterialsPage = lazy(() => import('./features/contractor/ContractorPages').then((m) => ({ default: m.ContractorMaterialsPage })));
const ContractorLabourPage = lazy(() => import('./features/contractor/ContractorPages').then((m) => ({ default: m.ContractorLabourPage })));
const ContractorPricesPage = lazy(() => import('./features/contractor/ContractorPricesPage').then((m) => ({ default: m.ContractorPricesPage })));
const BudgetPlannerPage = lazy(() => import('./features/homeowner/HomeownerModulePages').then((m) => ({ default: m.BudgetPlannerPage })));
const ConstructionTrackerPage = lazy(() => import('./features/homeowner/HomeownerModulePages').then((m) => ({ default: m.ConstructionTrackerPage })));
const DocumentVaultPage = lazy(() => import('./features/homeowner/HomeownerModulePages').then((m) => ({ default: m.DocumentVaultPage })));
const BillingPlansPage = lazy(() => import('./features/homeowner/HomeownerModulePages').then((m) => ({ default: m.BillingPlansPage })));
const ArchitectClientsPage = lazy(() => import('./features/architect/ArchitectModulePages').then((m) => ({ default: m.ArchitectClientsPage })));
const ArchitectConsultationsPage = lazy(() => import('./features/architect/ArchitectModulePages').then((m) => ({ default: m.ArchitectConsultationsPage })));
const ArchitectValidationPage = lazy(() => import('./features/architect/ArchitectModulePages').then((m) => ({ default: m.ArchitectValidationPage })));
const ArchitectRegulationsPage = lazy(() => import('./features/architect/ArchitectModulePages').then((m) => ({ default: m.ArchitectRegulationsPage })));
const ArchitectDocumentsPage = lazy(() => import('./features/architect/ArchitectModulePages').then((m) => ({ default: m.ArchitectDocumentsPage })));
const ArchitectSavedDesignsPage = lazy(() => import('./features/architect/ArchitectModulePages').then((m) => ({ default: m.ArchitectSavedDesignsPage })));
const ArchitectHistoryPage = lazy(() => import('./features/architect/ArchitectModulePages').then((m) => ({ default: m.ArchitectHistoryPage })));
const ArchitectFindWorkPage = lazy(() => import('./features/architect/ArchitectModulePages').then((m) => ({ default: m.ArchitectFindWorkPage })));
const ArchitectMyBidsPage = lazy(() => import('./features/architect/ArchitectModulePages').then((m) => ({ default: m.ArchitectMyBidsPage })));
const ArchitectEarningsPage = lazy(() => import('./features/architect/ArchitectModulePages').then((m) => ({ default: m.ArchitectEarningsPage })));
const ArchitectPortfolioPage = lazy(() => import('./features/architect/ArchitectModulePages').then((m) => ({ default: m.ArchitectPortfolioPage })));
const HomeownerJobsPage = lazy(() => import('./features/homeowner/HomeownerJobsPage').then((m) => ({ default: m.HomeownerJobsPage })));
const ContractorProgressPage = lazy(() => import('./features/contractor/ContractorModulePages').then((m) => ({ default: m.ContractorProgressPage })));
const ContractorBudgetPage = lazy(() => import('./features/contractor/ContractorModulePages').then((m) => ({ default: m.ContractorBudgetPage })));
const ContractorQuotationsPage = lazy(() => import('./features/contractor/ContractorModulePages').then((m) => ({ default: m.ContractorQuotationsPage })));
const ContractorFindWorkPage = lazy(() => import('./features/contractor/ContractorModulePages').then((m) => ({ default: m.ContractorFindWorkPage })));
const ContractorMyBidsPage = lazy(() => import('./features/contractor/ContractorModulePages').then((m) => ({ default: m.ContractorMyBidsPage })));
const ContractorSavedDesignsPage = lazy(() => import('./features/contractor/ContractorModulePages').then((m) => ({ default: m.ContractorSavedDesignsPage })));
const ContractorDocumentsPage = lazy(() => import('./features/contractor/ContractorModulePages').then((m) => ({ default: m.ContractorDocumentsPage })));
const ContractorReportsPage = lazy(() => import('./features/contractor/ContractorModulePages').then((m) => ({ default: m.ContractorReportsPage })));
const ContractorTeamPage = lazy(() => import('./features/contractor/ContractorModulePages').then((m) => ({ default: m.ContractorTeamPage })));

const RoleRedirect: React.FC<{ suffix?: string }> = ({ suffix = '' }) => {
  const { user, isAuthenticated } = useAuth();
  if (!isAuthenticated || !user) return <Navigate to="/login" replace />;
  return <Navigate to={`${getRoleHomeRoute(user.role)}${suffix}`} replace />;
};

const PageFallback = () => (
  <div className="max-w-[1200px] mx-auto p-6 space-y-5" aria-busy="true" aria-label="Loading view">
    <div className="space-y-2">
      <Skeleton className="h-7 w-64 rounded-[8px]" />
      <Skeleton className="h-4 w-96 max-w-full rounded-[6px]" />
    </div>
    <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
      <Skeleton className="h-24 rounded-[12px]" />
      <Skeleton className="h-24 rounded-[12px]" />
      <Skeleton className="h-24 rounded-[12px]" />
      <Skeleton className="h-24 rounded-[12px]" />
    </div>
    <Skeleton className="h-64 w-full rounded-[12px]" />
  </div>
);

const AppRoutes: React.FC = () => {
  const { pathname } = useLocation();
  return (
    <RouteErrorBoundary key={pathname}>
      <Suspense fallback={<PageFallback />}>
        <Routes>
            {/* Public Site */}
            <Route element={<PublicLayout />}>
              <Route path="/" element={<LandingPage />} />
              <Route path="/features" element={<CoreFeaturesSection headingAsPageTitle />} />
              <Route path="/how-it-works" element={<HowItWorksPage />} />
              <Route path="/gallery" element={<GalleryPage />} />
              <Route path="/house-design" element={<HouseDesignIndexPage />} />
              {SIZE_PAGES.map((p) => (
                <Route key={p.slug} path={p.path} element={<HouseSizePage slug={p.slug} />} />
              ))}
              <Route path="/front-elevation-design" element={<FrontElevationPage />} />
              <Route path="/house-construction-cost" element={<ConstructionCostPage />} />
              <Route path="/building-bylaws" element={<BylawsPage />} />
              <Route path="/ghar-ka-naksha" element={<NakshaPage />} />
              <Route path="/house-map" element={<HouseMapPage />} />
              <Route path="/3d-house-design" element={<House3dPage />} />
              <Route path="/corner-house-design" element={<CornerHousePage />} />
              <Route path="/single-storey-house-design" element={<SingleStoreyPage />} />
              <Route path="/templates" element={<PublicTemplatesPage />} />
              <Route path="/professionals" element={<ProfessionalsPage />} />
              <Route path="/pricing" element={BILLING_ENABLED ? <PricingPage /> : <Navigate to="/" replace />} />
              <Route path="/marketplace" element={<MarketplacePage publicView />} />
              <Route path="/about" element={<AboutPage />} />
              <Route path="/contact" element={<ContactPage />} />
              <Route path="/privacy" element={<PrivacyPage />} />
              <Route path="/terms" element={<TermsPage />} />
              <Route path="/refund" element={<RefundPage />} />
              <Route path="/acceptable-use" element={<AcceptableUsePage />} />
              <Route path="/support" element={<PublicSectionPage title="Help and support" description="Help with your account, brief or exports." body="Signed in? Open a support request from your dashboard. Otherwise, write to us from the contact page." />} />
            </Route>

            {/* Auth Routes */}
            <Route element={<AuthLayout />}>
              <Route path="/login" element={<LoginPage />} />
              <Route path="/signup" element={<SignUpPage />} />
              <Route path="/register" element={<SignUpPage />} />
              <Route path="/auth/callback" element={<OAuthCallbackPage />} />
              <Route path="/auth/choose-account" element={<ChooseAccountPage />} />
              <Route path="/forgot-password" element={<ForgotPasswordPage />} />
              <Route path="/reset-password" element={<ResetPasswordPage />} />
              <Route path="/verify-email" element={<VerifyEmailPage />} />
              <Route
                path="/pending-verification"
                element={
                  <ProtectedRoute allowPending>
                    <PendingVerificationPage />
                  </ProtectedRoute>
                }
              />
            </Route>

            <Route path="/403" element={<ForbiddenPage />} />

            {/* 1. FULL-SCREEN DESIGN WORKSPACE (Homeowner + Shared Reviewers) */}
            <Route
              path="/app/homeowner/workspace/:projectId"
              element={
                <ProtectedRoute role={['customer', 'architect', 'contractor', 'provider', 'admin']}>
                  <DesignWorkspacePage key="ws-id" initialTab="2d" />
                </ProtectedRoute>
              }
            />
            <Route
              path="/app/homeowner/workspace"
              element={
                <ProtectedRoute role={['customer', 'admin']}>
                  <DesignWorkspacePage key="ws" initialTab="2d" />
                </ProtectedRoute>
              }
            />
            <Route
              path="/app/workspace"
              element={
                <ProtectedRoute role={['customer', 'admin']}>
                  <DesignWorkspacePage key="ws-direct" initialTab="2d" />
                </ProtectedRoute>
              }
            />

            {/* 1. HOMEOWNER APP */}
            <Route
              path="/app/homeowner"
              element={
                <ProtectedRoute role="customer">
                  <HomeownerLayout />
                </ProtectedRoute>
              }
            >
              <Route index element={<HomeownerDashboardPage />} />
              <Route path="new-design" element={<NewDesignPage />} />
              <Route path="projects" element={<MyProjectsPage />} />
              <Route path="planner-2d" element={<ProjectPickerPage initialTab="2d" />} />
              <Route path="viewer-3d" element={<ProjectPickerPage initialTab="3d" />} />
              <Route path="elevation" element={<ProjectPickerPage initialTab="elevation" />} />
              <Route path="cost" element={<CostEstimationPage />} />
              <Route path="assistant" element={<ProjectPickerPage initialTab="assistant" />} />
              <Route path="templates" element={<TemplatesPage />} />
              <Route path="saved" element={<SavedDesignsPage />} />
              <Route path="history" element={<DesignHistoryPage />} />
              <Route path="shared" element={<SharedProjectsPage />} />
              {/* Find an Architect / Find a Contractor are now filters of the one Marketplace page */}
              <Route path="find-architect" element={<Navigate to="/app/homeowner/marketplace?category=architects" replace />} />
              <Route path="find-contractor" element={<Navigate to="/app/homeowner/marketplace?category=contractors" replace />} />
              <Route path="marketplace" element={<MarketplacePage key="mk-all" />} />
              <Route path="jobs" element={<HomeownerJobsPage />} />
              <Route path="requests" element={<HomeownerMessagesRedirect />} />
              <Route path="messages" element={<HomeownerMessagesRedirect />} />
              <Route path="notifications" element={<NotificationsPage />} />
              <Route path="complaints" element={<ComplaintsPage />} />
              <Route path="profile" element={<ProfilePage />} />
              <Route path="settings" element={<SettingsPage />} />
              <Route path="help" element={<HelpSupportPage />} />
              <Route path="budget-planner" element={<BudgetPlannerPage />} />
              <Route path="construction-tracker" element={<ConstructionTrackerPage />} />
              <Route path="documents" element={<DocumentVaultPage />} />
              <Route path="billing" element={BILLING_ENABLED ? <BillingPlansPage /> : <Navigate to=".." replace />} />
            </Route>

            {/* 2. ARCHITECT APP */}
            <Route
              path="/app/architect"
              element={
                <ProtectedRoute role="architect">
                  <ArchitectLayout />
                </ProtectedRoute>
              }
            >
              <Route index element={<ArchitectDashboardPage />} />
              <Route path="find-work" element={<ArchitectFindWorkPage />} />
              <Route path="my-bids" element={<ArchitectMyBidsPage />} />
              <Route path="earnings" element={<ArchitectEarningsPage />} />
              <Route path="proposals" element={<ContractorQuotationsPage />} />
              <Route path="clients" element={<ArchitectClientsPage />} />
              <Route path="projects" element={<Navigate to="../reviews" replace />} />
              <Route path="reviews" element={<ArchitectReviewsPage />} />
              <Route path="consultations" element={<ArchitectConsultationsPage />} />
              <Route path="requests" element={<Navigate to="../messages" replace />} />
              <Route path="workspace" element={<Navigate to="../cad-2d" replace />} />
              <Route path="cad-2d" element={<ProjectPickerPage initialTab="2d" sharedMode />} />
              <Route path="viewer-3d" element={<ProjectPickerPage initialTab="3d" sharedMode />} />
              <Route path="elevation" element={<ProjectPickerPage initialTab="elevation" sharedMode />} />
              <Route path="validation" element={<ArchitectValidationPage />} />
              <Route path="regulations" element={<ArchitectRegulationsPage />} />
              <Route path="documents" element={<ArchitectDocumentsPage />} />
              <Route path="verification" element={<VerificationPage />} />
              <Route path="listings" element={<MyListingsPage />} />
              <Route path="portfolio" element={<ArchitectPortfolioPage />} />
              <Route path="earnings" element={<ArchitectEarningsPage />} />
              <Route path="marketplace-profile" element={<MyListingsPage />} />
              <Route path="messages" element={<MessagesPage />} />
              <Route path="saved" element={<ArchitectSavedDesignsPage />} />
              <Route path="history" element={<ArchitectHistoryPage />} />
              <Route path="notifications" element={<NotificationsPage />} />
              <Route path="complaints" element={<ComplaintsPage />} />
              <Route path="profile" element={<ProfilePage />} />
              <Route path="settings" element={<SettingsPage />} />
              <Route path="billing" element={BILLING_ENABLED ? <BillingPlansPage /> : <Navigate to=".." replace />} />
            </Route>

            {/* 3. CONTRACTOR APP */}
            <Route
              path="/app/contractor"
              element={
                <ProtectedRoute role="contractor">
                  <ContractorLayout />
                </ProtectedRoute>
              }
            >
              <Route index element={<ContractorDashboardPage />} />
              <Route path="projects" element={<SharedProjectsPage assignedOnly />} />
              <Route path="drawings" element={<ContractorDrawingsPage />} />
              <Route path="progress" element={<ContractorProgressPage />} />
              <Route path="budget" element={<ContractorBudgetPage />} />
              <Route path="boq" element={<ContractorBoqPage />} />
              <Route path="materials" element={<ContractorMaterialsPage />} />
              <Route path="labour" element={<ContractorLabourPage />} />
              <Route path="prices" element={<ContractorPricesPage />} />
              <Route path="quotations" element={<ContractorQuotationsPage />} />
              <Route path="find-work" element={<ContractorFindWorkPage />} />
              <Route path="my-bids" element={<ContractorMyBidsPage />} />
              <Route path="team" element={<ContractorTeamPage />} />
              <Route path="verification" element={<VerificationPage />} />
              <Route path="listings" element={<MyListingsPage />} />
              <Route path="portfolio" element={<ArchitectPortfolioPage />} />
              <Route path="earnings" element={<ArchitectEarningsPage />} />
              <Route path="marketplace-profile" element={<MyListingsPage />} />
              <Route path="messages" element={<MessagesPage />} />
              <Route path="requests" element={<Navigate to="../messages" replace />} />
              <Route path="saved" element={<ContractorSavedDesignsPage />} />
              <Route path="documents" element={<ContractorDocumentsPage />} />
              <Route path="reports" element={<ContractorReportsPage />} />
              <Route path="notifications" element={<NotificationsPage />} />
              <Route path="complaints" element={<ComplaintsPage />} />
              <Route path="profile" element={<ProfilePage />} />
              <Route path="settings" element={<SettingsPage />} />
              <Route path="billing" element={BILLING_ENABLED ? <BillingPlansPage /> : <Navigate to=".." replace />} />
            </Route>

            {/* 4. RETIRED PROVIDER PORTAL — shows retired notice without crashing */}
            <Route
              path="/app/provider/*"
              element={
                <ProtectedRoute role="provider">
                  <ProviderLayout />
                </ProtectedRoute>
              }
            />
            <Route
              path="/app/provider"
              element={
                <ProtectedRoute role="provider">
                  <ProviderLayout />
                </ProtectedRoute>
              }
            />

            {/* 5. ADMINISTRATOR APP */}
            <Route
              path="/admin"
              element={
                <ProtectedRoute role="admin">
                  <AdminLayout />
                </ProtectedRoute>
              }
            >
              <Route index element={<AdminDashboardPage />} />
              <Route path="users" element={<AdminUsersPage />} />
              <Route path="users/:id" element={<AdminUserDetailPage />} />
              <Route path="roles" element={<AdminRolesPage />} />
              <Route path="projects" element={<AdminProjectsPage />} />
              <Route path="audit" element={<AdminAuditPage />} />
              <Route path="settings" element={<AdminSettingsPage />} />
              <Route path="security" element={<SettingsPage defaultTab="security" />} />
              {/* the admin's own account: password, two-step sign-in (required for admin pages), sessions */}
              <Route path="account" element={<SettingsPage />} />
              <Route path="system-status" element={<AdminSystemStatusPage />} />
              <Route path="help" element={<AdminGuidePage />} />

              {/* Batch 2 modules */}
              <Route path="analytics" element={<AdminAnalyticsPage />} />
              <Route path="reports" element={<AdminReportsPage />} />
              <Route path="templates" element={<AdminTemplatesPage />} />
              <Route path="datasets" element={<AdminDatasetsPage />} />
              <Route path="regulations" element={<AdminRegulationsPage />} />
              <Route path="costs" element={<AdminCostsPage />} />
              <Route path="ai" element={<AdminAiPage />} />

              {/* Batch 3 modules */}
              <Route path="verification/architects" element={<AdminVerificationPage kind="architect" />} />
              <Route path="verification/contractors" element={<AdminVerificationPage kind="contractor" />} />
              <Route path="verification/providers" element={<Navigate to="/admin/verification/architects" replace />} />
              <Route path="marketplace" element={<AdminMarketplacePage />} />
              <Route path="moderation" element={<AdminModerationPage />} />
              <Route path="complaints" element={<AdminComplaintsPage />} />
            </Route>
            <Route path="/app/admin" element={<Navigate to="/admin" replace />} />
            <Route path="/app/admin/*" element={<Navigate to="/admin" replace />} />

            {/* Legacy /app/* Redirects */}
            <Route path="/open" element={<ProtectedRoute><OpenFromEmail /></ProtectedRoute>} />
            <Route path="/app" element={<RoleRedirect />} />
            <Route path="/app/dashboard" element={<RoleRedirect />} />
            <Route path="/app/designs/new" element={<Navigate to="/app/homeowner/new-design" replace />} />
            <Route path="/app/designs" element={<RoleRedirect suffix="/projects" />} />
            <Route path="/app/templates" element={<Navigate to="/app/homeowner/templates" replace />} />
            <Route path="/app/cost-estimation" element={<Navigate to="/app/homeowner/cost" replace />} />

            {/* 404 Catch-All */}
            <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </Suspense>
    </RouteErrorBoundary>
  );
};

export function App() {
  return (
    <BrowserRouter>
      <RouteMeta />
      <AuthProvider>
        <Toaster position="bottom-right" richColors />
        {BILLING_ENABLED && <UpgradePrompt />}
        <PublicConfigBanner />
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;
