"use client";

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { useUserScope } from '@/planner/shared/hooks/useUserScope';
import { useWizardStatus } from './useWizardStatus';

/**
 * Hook to check if tenant admin has completed setup wizard.
 * Redirects to /planner/tenant/setup if setup is incomplete.
 * Returns true when check is complete and user can access the page.
 */
export function useSetupGuard() {
  const router = useRouter();
  const { data: userScope, isLoading: scopeLoading } = useUserScope();
  const isTenantAdmin = userScope?.is_tenant_admin ?? false;
  const {
    data: wizardStatus,
    isLoading: wizardLoading,
    isError: wizardError,
  } = useWizardStatus(isTenantAdmin);
  const [isReady, setIsReady] = useState(false);

  useEffect(() => {
    if (scopeLoading || (isTenantAdmin && wizardLoading)) return;

    if (!userScope) {
      setIsReady(true);
      return;
    }

    if (isTenantAdmin) {
      if (wizardError || (wizardStatus && !wizardStatus.is_complete)) {
        router.replace('/planner/tenant/setup');
        return;
      }
    }

    setIsReady(true);
  }, [userScope, scopeLoading, isTenantAdmin, wizardStatus, wizardLoading, wizardError, router]);

  return isReady;
}
