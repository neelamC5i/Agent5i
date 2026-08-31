/**
 * Chat Store
 * 
 * Centralized state management for the chat feature using Zustand.
 * Uses persist middleware for sessionStorage persistence.
 * 
 * Contract:
 * - State: All chat-related state (messages, process, agents, etc.)
 * - Actions: State mutations with clear naming
 * - Selectors: Derived state computations
 * - Persistence: Automatic sessionStorage sync
 */

import { create } from 'zustand';
import { persist, createJSONStorage } from 'zustand/middleware';
import {
  ChatMessage,
  ChatProcessData,
  ConversationState,
  AgentLog,
  ViewMode,
  Domain,
  BucketProgress,
  CHAT_STORAGE_KEYS,
} from '@/planner/shared/types/chat';
import { SUPPORTED_DOMAINS, DEFAULT_DOMAIN } from '@/planner/shared/constants/domains';

// =============================================================================
// STATE INTERFACE
// =============================================================================

interface ChatState {
  // Core chat state
  messages: ChatMessage[];
  inputValue: string;
  isLoading: boolean;

  // Active conversation ID (for resume flow)
  conversationId: string | null;

  // Conversation title from the database (for rename dialog)
  conversationTitle: string | null;

  // Configuration
  selectedDomain: Domain;

  // Process state
  currentProcess: ChatProcessData | null;
  viewMode: ViewMode;
  layoutReady: boolean;
  forceGenerate: boolean;

  // Agent logs
  agentLogs: AgentLog[];

  // Analytics state
  conversationState: ConversationState | null;

  // Persisted bucket progress (preserved across Process Map generation)
  persistedBucketProgress: BucketProgress | null;

  // Cached reimagined process (keyed by source process ID to avoid redundant LLM calls)
  reimaginedProcess: { sourceId: string; data: any } | null;

  // Whether the active conversation has a persisted reimagined_blueprint on
  // the backend. Distinct from `reimaginedProcess` (a client-side LLM-call
  // cache); this answers "does the server have an enhancement to show?" and
  // survives cache busts.
  hasReimaginedBlueprint: boolean;
  // ISO timestamps from the conversation row, used to compute whether the
  // as-is process has been edited since the most recent enhancement.
  lastEditedAt: string | null;
  lastReimaginedAt: string | null;

  // Post-generation refinement chat state
  refinementFeedbackCount: number;
  lastRefinementClass: 'acknowledged' | 'clarify' | 'off_topic' | null;
}

// =============================================================================
// ACTIONS INTERFACE
// =============================================================================

interface ChatActions {
  // Message actions
  setMessages: (messages: ChatMessage[]) => void;
  addMessage: (message: ChatMessage) => void;
  setInputValue: (value: string) => void;
  setIsLoading: (loading: boolean) => void;

  // Conversation ID and title (resume / rename)
  setConversationId: (id: string | null) => void;
  setConversationTitle: (title: string | null) => void;

  // Configuration actions
  setSelectedDomain: (domain: Domain) => void;

  // Process actions
  setCurrentProcess: (process: ChatProcessData | null) => void;
  setViewMode: (mode: ViewMode) => void;
  setLayoutReady: (ready: boolean) => void;
  setForceGenerate: (force: boolean) => void;

  // Agent log actions
  setAgentLogs: (logs: AgentLog[]) => void;

  // Analytics actions
  setConversationState: (state: ConversationState | null) => void;

  // Bucket progress actions
  setPersistedBucketProgress: (progress: BucketProgress | null) => void;

  // Reimagined process cache actions
  setReimaginedProcess: (result: { sourceId: string; data: any } | null) => void;

  // Server-side reimagine state (durable; populated from ConversationDetail)
  setHasReimaginedBlueprint: (has: boolean) => void;
  setReimagineTimestamps: (timestamps: {
    lastEditedAt: string | null;
    lastReimaginedAt: string | null;
  }) => void;

  // Refinement chat actions
  setRefinementFeedbackCount: (count: number) => void;
  setLastRefinementClass: (
    cls: 'acknowledged' | 'clarify' | 'off_topic' | null
  ) => void;

  // Bulk actions
  clearSession: () => void;
  restoreFromEditor: (updatedProcess: ChatProcessData) => void;
}

// =============================================================================
// INITIAL STATE
// =============================================================================

const initialState: ChatState = {
  messages: [],
  inputValue: '',
  isLoading: false,
  conversationId: null,
  conversationTitle: null,
  selectedDomain: null as unknown as Domain,
  currentProcess: null,
  viewMode: 'chat',
  layoutReady: false,
  forceGenerate: false,
  agentLogs: [],
  conversationState: null,
  persistedBucketProgress: null,
  reimaginedProcess: null,
  hasReimaginedBlueprint: false,
  lastEditedAt: null,
  lastReimaginedAt: null,
  refinementFeedbackCount: 0,
  lastRefinementClass: null,
};

// =============================================================================
// STORE CREATION
// =============================================================================

export const useChatStore = create<ChatState & ChatActions>()(
  persist(
    (set, get) => ({
      // Initial state
      ...initialState,

      // =======================================================================
      // MESSAGE ACTIONS
      // =======================================================================

      setMessages: (messages: ChatMessage[]) => set({ messages }),

      addMessage: (message: ChatMessage) => set((state: ChatState & ChatActions) => ({
        messages: [...state.messages, message],
      })),

      setInputValue: (inputValue: string) => set({ inputValue }),

      setIsLoading: (isLoading: boolean) => set({ isLoading }),

      setConversationId: (conversationId: string | null) => set({ conversationId }),

      setConversationTitle: (conversationTitle: string | null) => set({ conversationTitle }),

      // =======================================================================
      // CONFIGURATION ACTIONS
      // =======================================================================

      setSelectedDomain: (selectedDomain: Domain) => set({ selectedDomain }),

      // =======================================================================
      // PROCESS ACTIONS
      // =======================================================================

      setCurrentProcess: (currentProcess: ChatProcessData | null) => set({ currentProcess }),

      setViewMode: (viewMode: ViewMode) => set({ viewMode }),

      setLayoutReady: (layoutReady: boolean) => set({ layoutReady }),

      setForceGenerate: (forceGenerate: boolean) => set({ forceGenerate }),

      // =======================================================================
      // AGENT LOG ACTIONS
      // =======================================================================

      setAgentLogs: (agentLogs: AgentLog[]) => set({ agentLogs }),

      // =======================================================================
      // ANALYTICS ACTIONS
      // =======================================================================

      setConversationState: (conversationState: ConversationState | null) => set({ conversationState }),

      // =======================================================================
      // BUCKET PROGRESS ACTIONS
      // =======================================================================

      setPersistedBucketProgress: (persistedBucketProgress: BucketProgress | null) => set({ persistedBucketProgress }),

      // =======================================================================
      // REIMAGINED PROCESS CACHE ACTIONS
      // =======================================================================

      setReimaginedProcess: (reimaginedProcess: { sourceId: string; data: any } | null) => set({ reimaginedProcess }),

      setHasReimaginedBlueprint: (hasReimaginedBlueprint: boolean) =>
        set({ hasReimaginedBlueprint }),

      setReimagineTimestamps: ({ lastEditedAt, lastReimaginedAt }: { lastEditedAt: string | null; lastReimaginedAt: string | null }) =>
        set({ lastEditedAt, lastReimaginedAt }),

      // =======================================================================
      // REFINEMENT CHAT ACTIONS
      // =======================================================================

      setRefinementFeedbackCount: (refinementFeedbackCount: number) =>
        set({ refinementFeedbackCount }),

      setLastRefinementClass: (lastRefinementClass: 'acknowledged' | 'clarify' | 'off_topic' | null) =>
        set({ lastRefinementClass }),

      // =======================================================================
      // BULK ACTIONS
      // =======================================================================

      /**
       * Clear entire chat session
       * Used when navigating back to dashboard or resetting after errors
       */
      clearSession: () => {
        // Clear sessionStorage explicitly
        Object.values(CHAT_STORAGE_KEYS).forEach((key) => {
          sessionStorage.removeItem(key);
        });
        // Also clear the persisted store
        sessionStorage.removeItem('chat-storage');

        // Reset to initial state
        set(initialState);
      },

      /**
       * Restore state when returning from editor with updated process
       */
      restoreFromEditor: (updatedProcess: ChatProcessData) => {
        const existingProcess = get().currentProcess;
        const mergedProcess = {
          ...existingProcess,
          ...updatedProcess,
          blueprint_id: updatedProcess.blueprint_id ?? existingProcess?.blueprint_id,
          version: updatedProcess.version ?? existingProcess?.version,
          // ENTERPRISE-GRADE: Preserve revert-to-default fields
          chart_id: updatedProcess.chart_id ?? existingProcess?.chart_id,
          process_type: updatedProcess.process_type ?? existingProcess?.process_type,
          derived_from: updatedProcess.derived_from ?? existingProcess?.derived_from,
          process_id: updatedProcess.process_id ?? existingProcess?.process_id,
        };
        set({
          currentProcess: mergedProcess,
          viewMode: 'process',
          lastEditedAt: new Date().toISOString(),
        });

        // Add notification message
        const currentMessages = get().messages;
        set({
          messages: [
            ...currentMessages,
            {
              role: 'assistant',
              content: `Process map updated! I've applied your manual edits to the process.`,
            },
          ],
        });
      },
    }),
    {
      name: 'chat-storage',
      storage: createJSONStorage(() => sessionStorage),
      // Bump version when persisted shape changes (e.g. domain migration)
      version: 2,
      migrate: (persisted: any, version: number) => {
        if (version < 2) {
          // Phase 3 migration: replace stale domain values (e.g. "operations")
          // with a valid domain from SUPPORTED_DOMAINS
          const domain = persisted?.selectedDomain;
          if (!domain || !SUPPORTED_DOMAINS.includes(domain)) {
            persisted = { ...persisted, selectedDomain: DEFAULT_DOMAIN };
          }
        }
        return persisted;
      },
      // Only persist essential state, not transient UI state
      partialize: (state) => ({
        messages: state.messages,
        currentProcess: state.currentProcess,
        viewMode: state.viewMode,
        conversationState: state.conversationState,
        selectedDomain: state.selectedDomain,
        persistedBucketProgress: state.persistedBucketProgress,
        reimaginedProcess: state.reimaginedProcess,
        hasReimaginedBlueprint: state.hasReimaginedBlueprint,
        lastEditedAt: state.lastEditedAt,
        lastReimaginedAt: state.lastReimaginedAt,
        conversationId: state.conversationId,
        conversationTitle: state.conversationTitle,
        refinementFeedbackCount: state.refinementFeedbackCount,
        lastRefinementClass: state.lastRefinementClass,
      }),
    }
  )
);

// =============================================================================
// SELECTORS (for computed/derived state)
// =============================================================================

/**
 * Selector: Check if conversation has started
 */
export const selectHasConversation = (state: ChatState): boolean => {
  return state.messages.length > 0;
};

/**
 * Selector: Check if we have a valid process
 */
export const selectHasProcess = (state: ChatState): boolean => {
  return state.currentProcess !== null &&
    Array.isArray(state.currentProcess.nodes) &&
    state.currentProcess.nodes.length > 0;
};

/**
 * Three-state machine for the chat-panel Enhance button:
 *  - 'none'           : no enhanced version exists -> single "Enhance" button
 *  - 'exists-clean'   : enhanced exists but as-is hasn't been edited since
 *                       (or we don't know — last_reimagined_at is NULL on
 *                       backfill) -> single "Go to Enhanced" button
 *  - 'exists-edited'  : enhanced exists AND as-is has been edited since
 *                       -> two buttons (Go to Enhanced + Enhance Again)
 */
export type EnhanceState = 'none' | 'exists-clean' | 'exists-edited';

export const selectEnhanceState = (state: ChatState): EnhanceState => {
  if (!state.hasReimaginedBlueprint) return 'none';
  // Treat NULL last_reimagined_at as "unknown" — we don't claim freshness.
  if (!state.lastReimaginedAt || !state.lastEditedAt) return 'exists-clean';
  return new Date(state.lastEditedAt) > new Date(state.lastReimaginedAt)
    ? 'exists-edited'
    : 'exists-clean';
};

/**
 * Three-state machine for the chat-panel "Regenerate As-Is" button:
 *  - 'hidden'  : no process exists yet -> button is not rendered
 *  - 'idle'    : process exists, no captured refinement deltas -> subdued
 *                outline button (still clickable for a fresh full rebuild)
 *  - 'pending' : process exists AND refinement deltas have been captured
 *                in chat -> primary gradient button with count badge
 */
export type RegenerateState = 'hidden' | 'idle' | 'pending';

export const selectRegenerateState = (state: ChatState): RegenerateState => {
  if (!selectHasProcess(state)) return 'hidden';
  return state.refinementFeedbackCount > 0 ? 'pending' : 'idle';
};

/**
 * Selector: Get the total automation potential average
 */
export const selectAverageAutomation = (state: ChatState): number => {
  if (!state.currentProcess?.nodes?.length) return 0;

  const total = state.currentProcess.nodes.reduce(
    (sum, node) => sum + (node.automation_potential || 0),
    0
  );
  return total / state.currentProcess.nodes.length;
};
