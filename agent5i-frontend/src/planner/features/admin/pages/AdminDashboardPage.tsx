"use client";

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';

import { Button } from '@/planner/shared/components/ui/Button';
import { LoadingSpinner } from '@/planner/shared/components/ui/LoadingSpinner';
import { cookieUtils } from '@/lib/cookieUtils';
import { useWizardStatus } from '@/planner/features/tenant-admin/hooks/useWizardStatus';

import TenantWizardView from '@/planner/features/admin/components/TenantWizardView';
import TenantConfigView from '@/planner/features/admin/components/TenantConfigView';

export default function AdminDashboard() {
  const router = useRouter();
  const accessToken = cookieUtils.get('access-token');

  const isTenantAdmin = false; // TODO: derive from agenthub permissions if needed
  const { data: wizardStatus, isLoading: wizardLoading } = useWizardStatus(isTenantAdmin);

  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!accessToken) {
      setError('Please log in to access this page');
      return;
    }
  }, [accessToken, router]);

  if (!accessToken) {
    return (
      <div className="min-h-[calc(100vh-56px)] flex items-center justify-center bg-gray-50">
        <div className="max-w-md bg-white border border-error-500/20 rounded-xl shadow-sm p-6">
          <h2 className="text-lg font-semibold text-error-500 mb-2">Access Denied</h2>
          <p className="text-sm text-gray-600 mb-4">{error ?? 'Please log in to access this page'}</p>
          <Button onClick={() => router.push('/planner/dashboard')}>Go to Dashboard</Button>
        </div>
      </div>
    );
  }

  if (isTenantAdmin) {
    if (wizardLoading) {
      return <LoadingSpinner fullPage />;
    }

    if (!wizardStatus || !wizardStatus.is_complete) {
      return <TenantWizardView />;
    }

    return <TenantConfigView />;
  }

  // Default: redirect non-admin users
  router.push('/planner/dashboard');
  return null;
}
