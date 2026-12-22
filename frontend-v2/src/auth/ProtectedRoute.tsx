import React from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { UserRole } from '../types';
import { Permission, hasAllPermissions } from './permissions';
import { useAuth } from './useAuth';
import { ForbiddenPage } from '../features/auth/ErrorPages';

interface ProtectedRouteProps {
  role?: UserRole | UserRole[];
  requires?: Permission[];
  allowPending?: boolean;
  children: React.ReactNode;
}

export const ProtectedRoute: React.FC<ProtectedRouteProps> = ({
  role,
  requires,
  allowPending = false,
  children,
}) => {
  const { user, isAuthenticated, authReady } = useAuth();
  const location = useLocation();

  if (!authReady) {
    return <div className="p-8 text-xs text-slate-500">Checking session...</div>;
  }

  if (!isAuthenticated || !user) {
    const returnTo = encodeURIComponent(location.pathname + location.search);
    return <Navigate to={`/login?returnTo=${returnTo}`} replace />;
  }

  if (!allowPending && user.status === 'pending') {
    return <Navigate to="/pending-verification" replace />;
  }

  if (role) {
    const allowed = Array.isArray(role) ? role : [role];
    if (!allowed.includes(user.role)) {
      return (
        <ForbiddenPage
          message={allowed.includes('admin') && allowed.length === 1 ? 'This area is for administrators' : undefined}
        />
      );
    }
  }

  if (requires && requires.length > 0 && !hasAllPermissions(user.role, requires)) {
    return <ForbiddenPage />;
  }

  return <>{children}</>;
};
