import React from 'react';
import { Link } from 'react-router-dom';
import { AlertCircle, LogOut } from 'lucide-react';
import { Button, Card } from '../design-system';
import { useAuth } from '../auth/useAuth';

export const ProviderLayout: React.FC = () => {
  const { user, logout } = useAuth();

  return (
    <div className="min-h-screen bg-[#FAF8F5] flex items-center justify-center p-4">
      <Card padding="lg" className="max-w-md w-full bg-white space-y-4 text-center">
        <div className="h-12 w-12 rounded-full bg-amber-50 text-amber-700 flex items-center justify-center mx-auto">
          <AlertCircle className="h-6 w-6" aria-hidden="true" />
        </div>
        <div className="space-y-1.5">
          <h1 className="text-base font-bold text-ink-900">
            This account type has been retired — contact support
          </h1>
          <p className="text-xs text-[var(--text-2)] leading-relaxed">
            {user?.email ? `Signed in as ${user.email}. ` : ''}
            The Marketplace Provider role is no longer active on ArchiCraft AI. Please contact support if you need your
            account migrated to Architect or Contractor.
          </p>
        </div>
        <div className="flex flex-wrap items-center justify-center gap-2 pt-1">
          <Link to="/contact">
            <Button variant="primary" size="sm">
              Contact support
            </Button>
          </Link>
          <Button
            variant="secondary"
            size="sm"
            leftIcon={<LogOut className="h-3.5 w-3.5" />}
            onClick={() => void logout()}
          >
            Sign out
          </Button>
        </div>
      </Card>
    </div>
  );
};
