"use client";

import { useQuery } from '@tanstack/react-query';
import { cookieUtils } from '@/lib/cookieUtils';
import type { WizardStatus } from '@/planner/shared/types/user';

export function useWizardStatus(enabled = true) {
  const accessToken = cookieUtils.get('access-token');

  return useQuery<WizardStatus>({
    queryKey: ['wizardStatus'],
    queryFn: () =>
      // Wizard status endpoint not available in merged backend
      Promise.resolve({ is_complete: true } as WizardStatus),
    enabled: enabled && !!accessToken,
    staleTime: 30_000,
    retry: false,
  });
}

/**
 * Imperatively fetch wizard status with an explicit token.
 * Used during login flow before the token is stored in state.
 */
export async function fetchWizardStatus(
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  _token: string,
): Promise<WizardStatus> {
  // Wizard status endpoint not available in merged backend
  return { is_complete: true } as WizardStatus;
}
