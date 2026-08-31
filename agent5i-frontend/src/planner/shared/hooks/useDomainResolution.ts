/**
 * useDomainResolution - chat-only domain resolver.
 *
 * The MANUAL EDITOR is intentionally domain-agnostic. The editor reads
 * `processData.domain` for display purposes only and never decides or sends
 * a domain. Domain is owned server-side (resolved from the chat conversation
 * record at first save). This hook is for the chat surface, where the user
 * actually picks a domain.
 *
 * Resolution priority (high to low):
 *   1. `chatStore.selectedDomain`  (explicit user choice)
 *   2. `DEFAULT_DOMAIN`            (last-resort fallback constant)
 *
 * NOTE: The frontend `AuthUser` does not currently surface the user's allowed
 * domains list. RBAC is enforced server-side; the chat client treats
 * `SUPPORTED_DOMAINS` as the allow-list for client-side gating only.
 */

import { useCallback } from 'react';
import { useChatStore } from '@/planner/stores/chatStore';
import { DEFAULT_DOMAIN, SUPPORTED_DOMAINS } from '@/planner/shared/constants/domains';

interface DomainResolution {
  /** Best-guess current domain. Never returns empty/null. */
  resolveDomain: () => string;
  /** True if the given domain is in the supported allow-list. */
  isAllowedFor: (domain: string) => boolean;
  /** Convenience accessor for components that prefer values over functions. */
  resolved: string;
}

export function useDomainResolution(): DomainResolution {
  const selectedDomain = useChatStore((s) => s.selectedDomain);

  const resolveDomain = useCallback((): string => {
    if (
      selectedDomain &&
      SUPPORTED_DOMAINS.includes(selectedDomain as (typeof SUPPORTED_DOMAINS)[number])
    ) {
      return selectedDomain as string;
    }
    return DEFAULT_DOMAIN;
  }, [selectedDomain]);

  const isAllowedFor = useCallback((domain: string): boolean => {
    if (!domain) return false;
    return SUPPORTED_DOMAINS.includes(domain as (typeof SUPPORTED_DOMAINS)[number]);
  }, []);

  return {
    resolveDomain,
    isAllowedFor,
    resolved: resolveDomain(),
  };
}
