/**
 * useProcessGeneration
 * 
 * Contract:
 * - Reads: conversationState, messages, inputValue, canGenerateNow (from useBucketProgress)
 * - Writes: forceGenerate (via store)
 * - Side effects: Triggers sendMessage (indirect API call)
 * - Returns: { handleGenerateProcessMap, handleForceGenerate, canGenerate, missingForGeneration, blockingReason }
 * 
 * Responsibilities:
 * - Process map generation trigger
 * - Generation gating validation (backend-only — no local bypass below 50%)
 * - Force generate flag management
 * 
 * NOTE: Generation is triggered via sendMessage with '__GENERATE_BLUEPRINT__' marker
 * to avoid auto-typing messages into the input field.
 */

import { useCallback } from 'react';
import { useChatStore } from '@/planner/features/chat/store/chatStore';
import { useBucketProgress } from './useBucketProgress';
import { useChatAPI, GENERATE_TRIGGER } from './useChatAPI';

interface UseProcessGenerationReturn {
  handleGenerateProcessMap: () => void;
  handleForceGenerate: () => void;
  canGenerate: boolean;
  missingForGeneration: string[];
  blockingReason: string | null;
}

export function useProcessGeneration(): UseProcessGenerationReturn {
  const messages = useChatStore((s) => s.messages);
  const conversationState = useChatStore((s) => s.conversationState);
  const inputValue = useChatStore((s) => s.inputValue);
  const setForceGenerate = useChatStore((s) => s.setForceGenerate);
  
  const { sendMessage } = useChatAPI();
  const { generationGating } = useBucketProgress();
  
  const { canGenerateNow, missingForGeneration } = generationGating;
  const blockingReason = conversationState?.blocking_reason ?? null;

  const handleGenerateProcessMap = useCallback(() => {
    if (!canGenerateNow) {
      const msg = blockingReason
        ? blockingReason
        : 'Not ready to generate yet. Please add a bit more detail.';
      alert(msg);
      return;
    }

    if (!inputValue.trim() && messages.length === 0) {
      alert('Please describe your process first before generating the map.');
      return;
    }

    setForceGenerate(true);
    
    if (inputValue.trim()) {
      setTimeout(() => sendMessage(), 0);
    } else {
      setTimeout(() => sendMessage(GENERATE_TRIGGER), 0);
    }
  }, [
    canGenerateNow,
    blockingReason,
    inputValue,
    messages.length,
    setForceGenerate,
    sendMessage,
  ]);

  const handleForceGenerate = useCallback(() => {
    // System safety guard: prevent concurrent generation
    if (useChatStore.getState().isLoading) {
      console.warn('[Generation] Generation already in progress, ignoring force generate');
      return;
    }

    if (messages.length === 0) {
      alert('Please describe your process first before generating the map.');
      return;
    }

    console.log('[Generation] Force generating despite business logic gating');
    setForceGenerate(true);

    if (inputValue.trim()) {
      setTimeout(() => sendMessage(), 0);
    } else {
      setTimeout(() => sendMessage(GENERATE_TRIGGER), 0);
    }
  }, [
    inputValue,
    messages.length,
    setForceGenerate,
    sendMessage,
  ]);

  return {
    handleGenerateProcessMap,
    handleForceGenerate,
    canGenerate: canGenerateNow,
    missingForGeneration,
    blockingReason,
  };
}

export default useProcessGeneration;
