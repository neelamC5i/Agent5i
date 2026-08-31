"use client";

/**
 * useChatAPI
 *
 * Contract:
 * - Reads: messages, inputValue, selectedDomain, forceGenerate, accessToken
 * - Writes: messages, currentProcess, agentLogs, conversationState, forceGenerate, isLoading
 * - Side effects: POST /chat/ API call with request cancellation
 * - Returns: { sendMessage: () => Promise<void>, isLoading: boolean }
 *
 * Responsibilities:
 * - Message sending with API logic
 * - Message history management
 * - Request cancellation and retries for empty responses
 * - Loading state management
 */

import { useCallback, useRef } from 'react';
import { useChatStore } from '@/planner/features/chat/store/chatStore';
import { API_URL } from '@/planner/api/apiClient';
import { ChatMessage, ChatProcessNode, ChatProcessEdge } from '@/planner/shared/types/chat';
import { cookieUtils } from '@/lib/cookieUtils';

// Generation trigger constant
export const GENERATE_TRIGGER = '__GENERATE_BLUEPRINT__';

// API response type definition
interface ChatAPIResponse {
  messages?: { role: string; content: string }[];
  blueprint?: {
    id: string;
    version: number;
    name: string;
    nodes: any[];
    edges: any[];
    compliance?: any[];
  };
  agent_logs?: any[];
  conversation_id?: string;
  conversation_state?: any;
  stats?: any;
}

interface UseChatAPIReturn {
  sendMessage: (messageOverride?: string) => Promise<void>;
  isLoading: boolean;
}

type LastRefinementClass = 'acknowledged' | 'clarify' | 'off_topic' | null;

export function applyRefinementStats(
  stats: any,
  setRefinementFeedbackCount: (count: number) => void,
  setLastRefinementClass: (cls: LastRefinementClass) => void
): void {
  if (!stats || typeof stats !== 'object') return;

  if (typeof stats.refinement_feedback_count === 'number') {
    setRefinementFeedbackCount(stats.refinement_feedback_count);
  }

  if (Object.prototype.hasOwnProperty.call(stats, 'last_refinement_class')) {
    const cls = stats.last_refinement_class;
    if (
      cls === 'acknowledged' ||
      cls === 'clarify' ||
      cls === 'off_topic' ||
      cls === null
    ) {
      setLastRefinementClass(cls);
    }
  }
}

/**
 * Get auth token handling demo mode.
 * Uses agent5i cookie-based auth.
 */
function getAuthToken(): string | undefined {
  if (typeof window === 'undefined') return undefined;

  const token = cookieUtils.get('access-token');
  if (token) return token;

  const isDemoMode = localStorage.getItem('demo_mode') === 'true';
  return isDemoMode ? 'demo-token' : undefined;
}

/**
 * Transform API blueprint node to ChatProcessNode
 */
function transformBlueprintNode(node: any): ChatProcessNode {
  const lane = node.swimlane || node.department || '';
  return {
    id: node.id,
    name: node.label || node.name,
    label: node.label || node.name,
    description: node.description || '',
    type: node.type || (node.decision_point ? 'decision' : 'task'),
    kind: node.kind,
    swimlane: lane,
    automation_potential: node.automation_potential || 0,
    time_manual: node.time_manual || 'n/a',
    time_automated: node.time_automated || 'n/a',
    department: node.department || node.swimlane || '',
    decision_point: node.decision_point || false,
    conditions: node.conditions || null,
    compliance: node.compliance || [],
    inputs: node.inputs || [],
    outputs: node.outputs || [],
  };
}

/**
 * Transform API blueprint edge to ChatProcessEdge
 */
function transformBlueprintEdge(edge: any): ChatProcessEdge {
  return {
    source: edge.source,
    target: edge.target,
    label: edge.label || edge.condition || undefined,
    condition: edge.condition || undefined,
  };
}

export function useChatAPI(): UseChatAPIReturn {
  const isLoading = useChatStore((s) => s.isLoading);

  // Store actions
  const setMessages = useChatStore((s) => s.setMessages);
  const addMessage = useChatStore((s) => s.addMessage);
  const setInputValue = useChatStore((s) => s.setInputValue);
  const setIsLoading = useChatStore((s) => s.setIsLoading);
  const setCurrentProcess = useChatStore((s) => s.setCurrentProcess);
  const setAgentLogs = useChatStore((s) => s.setAgentLogs);
  const setConversationState = useChatStore((s) => s.setConversationState);
  const setForceGenerate = useChatStore((s) => s.setForceGenerate);
  const setViewMode = useChatStore((s) => s.setViewMode);
  const setConversationId = useChatStore((s) => s.setConversationId);
  const setRefinementFeedbackCount = useChatStore((s) => s.setRefinementFeedbackCount);
  const setLastRefinementClass = useChatStore((s) => s.setLastRefinementClass);

  //Request cancellation
  const abortControllerRef = useRef<AbortController | null>(null);

  /**
   * Internal helper to make the API call with retry logic for empty responses
   */
  const makeApiCall = useCallback(
    async (
      apiMessage: string,
      conversationHistory: any[],
      currentForceGenerate: boolean,
      blueprintId: string | undefined,
      expectedVersion: number | undefined,
      signal: AbortSignal,
      retryCount = 0
    ): Promise<ChatAPIResponse> => {
      const MAX_RETRIES = 2;
      const selectedDomain = useChatStore.getState().selectedDomain;
      const authToken = getAuthToken();

      try {
        const response = await fetch(`${API_URL}/chat/`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            ...(authToken ? { Authorization: `Bearer ${authToken}` } : {}),
          },
          body: JSON.stringify({
            message: apiMessage,
            domain: selectedDomain,
            conversation_history: conversationHistory,
            force_generate: currentForceGenerate,
            blueprint_id: blueprintId,
            expected_version: expectedVersion,
            conversation_id: useChatStore.getState().conversationId ?? undefined,
          }),
          signal,
        });

        if (!response.ok) {
          const errorData = await response
            .json()
            .catch(() => ({ detail: 'Unknown error' }));
          throw new Error(errorData.detail || `Server error: ${response.status}`);
        }

        const data: ChatAPIResponse = await response.json();

        const hasValidMessage =
          Array.isArray(data.messages) &&
          data.messages.some(
            (m: any) =>
              m.role === 'assistant' &&
              typeof m.content === 'string' &&
              m.content.trim().length > 0
          );

        // Retry if empty and under retry limit
        if (!hasValidMessage && retryCount < MAX_RETRIES) {
          console.warn(
            `[Chat] Empty response received, retrying (attempt ${retryCount + 1}/${MAX_RETRIES})`
          );
          await new Promise((resolve) => setTimeout(resolve, 300));
          return makeApiCall(
            apiMessage,
            conversationHistory,
            currentForceGenerate,
            blueprintId,
            expectedVersion,
            signal,
            retryCount + 1
          );
        }

        return data;
      } catch (error: any) {
        const isAbortError = error instanceof DOMException && error.name === 'AbortError';
        if (isAbortError) {
          console.log('[Chat] Request cancelled');
        }
        throw error;
      }
    },
    []
  );

  const sendMessage = useCallback(async (messageOverride?: string) => {
    // Read isLoading at execution time to catch race conditions
    const currentIsLoading = useChatStore.getState().isLoading;
    if (currentIsLoading) return;

    const currentMessages = useChatStore.getState().messages;
    const currentInputValue = messageOverride || useChatStore.getState().inputValue;
    const currentSelectedDomain = useChatStore.getState().selectedDomain;
    const textToSend = currentInputValue;

    if (!textToSend.trim()) return;

    // CRITICAL: Read forceGenerate at execution time, not render time
    const currentForceGenerate = useChatStore.getState().forceGenerate;
    const latestProcess = useChatStore.getState().currentProcess;
    const processId = (latestProcess as { id?: string } | null)?.id;
    const blueprintId = latestProcess?.blueprint_id || processId;
    const expectedVersion = latestProcess?.version;

    // Use constant instead of magic string
    const isGenerationTrigger = currentForceGenerate && textToSend === GENERATE_TRIGGER;

    // Add user message ONLY if not a silent generation trigger
    let updatedMessages = currentMessages;
    if (!isGenerationTrigger) {
      const newUserMessage: ChatMessage = { role: 'user', content: textToSend };
      updatedMessages = [...currentMessages, newUserMessage];
      setMessages(updatedMessages);
    }

    setInputValue('');
    setIsLoading(true);
    setAgentLogs([]);

    // Abort any previous request ONCE per user action (not per retry)
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    abortControllerRef.current = new AbortController();

    // Build conversation history using fresh messages
    const conversationHistory = updatedMessages.map((m) => ({
      role: m.role,
      content: m.content,
    }));

    try {
      // For generation triggers, use a meaningful message for the backend
      const apiMessage = isGenerationTrigger
        ? 'Generate the process map based on our conversation'
        : textToSend;

      const data = await makeApiCall(
        apiMessage,
        conversationHistory,
        currentForceGenerate,
        blueprintId,
        expectedVersion,
        abortControllerRef.current.signal
      );

      // Take LAST message and validate properly
      if (Array.isArray(data.messages) && data.messages.length > 0) {
        const assistantMsg = data.messages[data.messages.length - 1];
        if (
          assistantMsg &&
          assistantMsg.role === 'assistant' &&
          typeof assistantMsg.content === 'string' &&
          assistantMsg.content.trim().length > 0
        ) {
          console.log('[Chat] Adding assistant response', {
            contentLength: assistantMsg.content.length,
          });
          addMessage({ role: 'assistant', content: assistantMsg.content });
        } else if (assistantMsg?.role === 'assistant') {
          console.warn('[Chat] Skipping invalid assistant message', { assistantMsg });
        }
      }

      // Update process blueprint ONLY if one was generated
      if (
        data.blueprint &&
        Array.isArray(data.blueprint.nodes) &&
        data.blueprint.nodes.length > 0
      ) {
        const mappedNodes = data.blueprint.nodes.map(transformBlueprintNode);
        const mappedEdges = (data.blueprint.edges || []).map(transformBlueprintEdge);

        setCurrentProcess({
          blueprint_id: data.blueprint.id,
          version: data.blueprint.version,
          process_name: data.blueprint.name,
          domain: currentSelectedDomain,
          annual_volume: 1000,
          nodes: mappedNodes,
          edges: mappedEdges,
          compliance: data.blueprint.compliance || [],
        });

        setViewMode('process');
      }

      // Update agent logs
      if (Array.isArray(data.agent_logs)) {
        setAgentLogs(data.agent_logs);
      }

      // Track the active conversation ID returned by the backend
      if (data.conversation_id) {
        setConversationId(data.conversation_id);
      }

      // Update conversation state for buckets
      if (data.conversation_state) {
        setConversationState(data.conversation_state);
      } else if (data.stats) {
        setConversationState(data.stats);
      }

      // Refinement-chat surface (post-generation)
      const stats = data.stats || {};
      applyRefinementStats(
        stats,
        setRefinementFeedbackCount,
        setLastRefinementClass
      );

      setForceGenerate(false);
    } catch (error: any) {
      const isAbortError = error instanceof DOMException && error.name === 'AbortError';
      if (!isAbortError) {
        console.error('[Chat] Request failed:', error);
        addMessage({
          role: 'assistant',
          content: `Sorry, I encountered an error: ${error.message}`,
        });
      }
      setForceGenerate(false);
    } finally {
      setIsLoading(false);
    }
  }, [
    setMessages,
    addMessage,
    setInputValue,
    setIsLoading,
    setCurrentProcess,
    setAgentLogs,
    setConversationState,
    setConversationId,
    setForceGenerate,
    setViewMode,
    setRefinementFeedbackCount,
    setLastRefinementClass,
    makeApiCall,
  ]);

  return {
    sendMessage,
    isLoading,
  };
}

export default useChatAPI;
