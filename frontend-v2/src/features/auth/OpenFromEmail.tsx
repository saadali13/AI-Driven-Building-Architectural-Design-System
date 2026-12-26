import React from 'react';
import { Navigate, useSearchParams } from 'react-router-dom';
import { useAuth } from '../../auth/useAuth';
import { normalizeNoticeLink } from '../../services/communityApi';

/** Links in our emails: /open?to=/shared goes to this person's own page for it. Only addresses inside the site. */
export const OpenFromEmail: React.FC = () => {
  const [params] = useSearchParams();
  const { user } = useAuth();
  const to = params.get('to') || '';
  const inside = to.startsWith('/') && !to.startsWith('//') && !to.includes('\\');
  return <Navigate to={(inside && normalizeNoticeLink(to, user?.role)) || '/app'} replace />;
};
