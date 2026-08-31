"use client";

/**
 * useChatSession
 * 
 * Contract:
 * - Reads: searchParams / sessionStorage (navigation state)
 * - Writes: All chat store state (initialization/clearing via store actions)
 * - Side effects: Checks for editor return and resume flags, clears navigation state
 * - Returns: { handleBack: () => void, isFromEditor: boolean }
 * 
 * Responsibilities:
 * - Handle session restoration (fromEditor flag via query params or sessionStorage)
 * - Handle resume from recent projects (conversationId)
 * - Clear/restore logic based on navigation source
 * - Provide back navigation handler that clears session
 * 
 * NOTE: Adapted from react-router-dom (useLocation/useNavigate) to
 * next/navigation (useRouter/usePathname/useSearchParams). Since Next.js
 * doesn't support arbitrary navigation state objects, we pass lightweight
 * flags via query params and persist heavier payloads in sessionStorage.
 */

import { useEffect, useCallback, useRef, useState } from 'react';
import { useRouter } from 'next/navigation';
import { useChatStore } from '@/planner/features/chat/store/chatStore';
import type { ChatProcessData, Domain, ViewMode } from '@/planner/shared/types/chat';

// Keys used to pass navigation state through sessionStorage
const NAV_STATE_KEY = 'planner_chat_nav_state';

export interface ChatNavState {
  fromEditor?: boolean;
  updatedProcess?: ChatProcessData;
  conversationId?: string;
  conversationTitle?: string;
  resumeMessages?: any[];
  resumeBlueprint?: ChatProcessData;
  resumeConversationState?: any;
  resumeDomain?: string;
  resumeViewMode?: ViewMode;
}

/**
 * Helper to write navigation state into sessionStorage before navigating.
 * Call this from the source page before router.push('/planner/chat').
 */
export function setChatNavState(state: ChatNavState): void {
  if (typeof window !== 'undefined') {
    sessionStorage.setItem(NAV_STATE_KEY, JSON.stringify(state));
  }
}

/**
 * Read and consume (clear) the navigation state from sessionStorage.
 */
function consumeChatNavState(): ChatNavState | null {
  if (typeof window === 'undefined') return null;
  const raw = sessionStorage.getItem(NAV_STATE_KEY);
  if (!raw) return null;
  sessionStorage.removeItem(NAV_STATE_KEY);
  try {
    return JSON.parse(raw) as ChatNavState;
  } catch {
    return null;
  }
}

interface UseChatSessionOptions {
  onBack?: () => void;
}

interface UseChatSessionReturn {
  handleBack: () => void;
  isFromEditor: boolean;
}

export function useChatSession(options: UseChatSessionOptions = {}): UseChatSessionReturn {
  const router = useRouter();
  const clearSession = useChatStore((state) => state.clearSession);
  const restoreFromEditor = useChatStore((state) => state.restoreFromEditor);
  const setMessages = useChatStore((state) => state.setMessages);
  const setCurrentProcess = useChatStore((state) => state.setCurrentProcess);
  const setConversationState = useChatStore((state) => state.setConversationState);
  const setConversationId = useChatStore((state) => state.setConversationId);
  const setConversationTitle = useChatStore((state) => state.setConversationTitle);
  const setViewMode = useChatStore((state) => state.setViewMode);
  const setSelectedDomain = useChatStore((state) => state.setSelectedDomain);

  const hasProcessedNavState = useRef(false);
  // Consume nav state exactly once for this mount, before effects run.
  const [navState] = useState<ChatNavState | null>(() => consumeChatNavState());
  const isFromEditor = navState?.fromEditor === true;
  const updatedProcess = navState?.updatedProcess;
  const resumeConversationId = navState?.conversationId;
  const resumeViewMode = navState?.resumeViewMode;

  useEffect(() => {
    if (hasProcessedNavState.current) return;

    if (isFromEditor && updatedProcess) {
      // Returning from the visual editor with an updated process
      hasProcessedNavState.current = true;
      restoreFromEditor(updatedProcess);

    } else if (resumeConversationId) {
      // Resuming an existing conversation from the dashboard / recent-projects
      hasProcessedNavState.current = true;

      setConversationId(resumeConversationId);
      setConversationTitle(navState?.conversationTitle || null);

      if (navState?.resumeMessages) {
        setMessages(navState.resumeMessages);
      }
      if (navState?.resumeBlueprint) {
        setCurrentProcess(navState.resumeBlueprint);
      }
      if (navState?.resumeConversationState) {
        setConversationState(navState.resumeConversationState);
      }
      if (navState?.resumeDomain) {
        setSelectedDomain(navState.resumeDomain as Domain);
      }
      if (resumeViewMode) {
        setViewMode(resumeViewMode);
      }

    } else if (resumeViewMode) {
      // Returning from /enhance -- just restore the requested view mode
      hasProcessedNavState.current = true;
      setViewMode(resumeViewMode);

    } else if (!isFromEditor) {
      hasProcessedNavState.current = true;
    }
  }, [
    isFromEditor,
    updatedProcess,
    resumeConversationId,
    resumeViewMode,
    navState,
    restoreFromEditor,
    setMessages,
    setCurrentProcess,
    setConversationState,
    setConversationId,
    setConversationTitle,
    setViewMode,
    setSelectedDomain,
  ]);

  const handleBack = useCallback(() => {
    clearSession();
    if (options.onBack) {
      options.onBack();
    } else {
      router.push('/planner/dashboard');
    }
  }, [clearSession, options.onBack, router]);

  return {
    handleBack,
    isFromEditor,
  };
}

/**
 * Hook to check if we should clear session on mount.
 * Used when navigating TO chat from dashboard (not from editor, not resuming).
 */
export function useClearSessionOnFreshNavigation(): void {
  const clearSession = useChatStore((state) => state.clearSession);
  const hasCleared = useRef(false);

  useEffect(() => {
    if (hasCleared.current) return;

    const navState = consumeChatNavState();
    const isFromEditor = navState?.fromEditor === true;
    const isResume = !!navState?.conversationId;
    const hasViewMode = !!navState?.resumeViewMode;

    if (!isFromEditor && !isResume && !hasViewMode) {
      hasCleared.current = true;
      clearSession();
    } else if (navState) {
      // Put it back since we only peeked
      sessionStorage.setItem(NAV_STATE_KEY, JSON.stringify(navState));
    }
  }, [clearSession]);
}

export default useChatSession;
