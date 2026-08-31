/**
 * useBucketProgress
 * 
 * Contract:
 * - Reads: conversationState.tracker (from backend via chat store)
 * - Returns: { bucketProgress: {...}, generationGating: {...} }
 * 
 * Responsibilities:
 * - Read intentProgress, processProgress, dependenciesProgress from backend tracker
 * - Derive canGenerateNow and blockingReason from backend can_generate
 */

import { useChatStore } from '@/planner/features/chat/store/chatStore';
import { BucketProgress, GenerationGating } from '@/planner/shared/types/chat';

interface UseBucketProgressReturn {
  bucketProgress: BucketProgress;
  generationGating: GenerationGating;
  hasConversation: boolean;
}

export function useBucketProgress(): UseBucketProgressReturn {
  const messages = useChatStore((s) => s.messages);
  const conversationState = useChatStore((s) => s.conversationState);

  const hasConversation = messages.length > 0;

  const tracker = conversationState?.tracker;
  const intentProgress = tracker?.intent_pct ?? 0;
  const processProgress = tracker?.process_pct ?? 0;
  const dependenciesProgress = tracker?.dependencies_pct ?? 0;

  const canGenerateNow = conversationState?.can_generate ?? false;

  const blockingReason = conversationState?.blocking_reason ?? null;
  const missingForGeneration: string[] = blockingReason ? [blockingReason] : [];

  const qualityGaps: string[] = [];

  return {
    bucketProgress: {
      intentProgress,
      processProgress,
      dependenciesProgress,
    },
    generationGating: {
      canGenerateNow,
      missingForGeneration,
      qualityGaps,
    },
    hasConversation,
  };
}

export default useBucketProgress;
