import { useEffect } from 'react';
import { useQuery } from '@tanstack/react-query';
import { cookieUtils } from '@/lib/cookieUtils';
import { getUserData } from '@/app/services/profile';
import { useChatStore } from '@/planner/stores/chatStore';
import {
  SUPPORTED_DOMAINS,
  DEFAULT_DOMAIN,
} from '@/planner/shared/constants/domains';
import type { Domain } from '@/planner/shared/types/chat';
import type { UserScope } from '@/planner/shared/types/user';

/**
 * Fetch the current user's scope. The planner domain is derived server-side
 * from the user's group (authoritative) and surfaced on `user_data.domain`.
 * Non-domain scope fields are placeholders until a full scope API exists.
 */
async function fetchUserScope(): Promise<UserScope> {
  const res = await getUserData();
  const data = res?.data ?? {};
  const domain: string | undefined = data.domain;

  return {
    id: String(data.id ?? ''),
    email: data.email ?? '',
    // Admin flags stay placeholders (as before) — RBAC is enforced server-side.
    is_c5i_admin: false,
    is_tenant_admin: false,
    tenant_id: null,
    scope: {
      tenant_id: null,
      brands: [],
      countries: [],
      departments: [],
      processes: ['All'],
      dashboards: ['All'],
      domains: domain ? [domain] : [],
      default_domain: domain ?? null,
    },
  };
}

export function useUserScope() {
  const accessToken = typeof window !== 'undefined'
    ? cookieUtils.get('access-token')
    : null;

  const query = useQuery<UserScope>({
    queryKey: ['userScope'],
    queryFn: fetchUserScope,
    enabled: !!accessToken,
    staleTime: 60_000,
    retry: false,
  });

  // Sync the group-derived domain into the chat store so every surface that
  // reads `selectedDomain` reflects the user's group (not the hardcoded default).
  const scope = query.data?.scope;
  useEffect(() => {
    if (!scope) return;
    const supported = SUPPORTED_DOMAINS as readonly string[];
    const validDomain =
      scope.default_domain && supported.includes(scope.default_domain)
        ? scope.default_domain
        : scope.domains?.find((d) => supported.includes(d)) ?? DEFAULT_DOMAIN;
    useChatStore.getState().setSelectedDomain(validDomain as Domain);
  }, [scope]);

  return query;
}
