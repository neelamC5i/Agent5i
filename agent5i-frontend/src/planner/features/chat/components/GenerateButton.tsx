"use client";

/**
 * GenerateButton Component
 * 
 * Process map generation button with gating logic and helper text.
 * Uses backend can_generate and blocking_reason exclusively.
 */

import React from 'react';
import { useRouter } from 'next/navigation';
import { TrendingUp, Bot, Eye, Sparkles } from 'lucide-react';
import { useChatStore, selectEnhanceState } from '@/planner/features/chat/store/chatStore';

interface GenerateProcessButtonProps {
  canGenerate: boolean;
  blockingReason: string | null;
  missingItems: string[];
  qualityGaps: string[];
  onGenerate: () => void;
  onForceGenerate: () => void;
  isLoading: boolean;
  messageCount: number;
}

export const GenerateProcessButton: React.FC<GenerateProcessButtonProps> = ({
  canGenerate,
  blockingReason,
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  missingItems,
  qualityGaps,
  onGenerate,
  onForceGenerate,
  isLoading,
  messageCount,
}) => {
  const showForceGenerate = !canGenerate && messageCount >= 10;

  return (
    <div className="px-4 pt-4">
      <button
        onClick={onGenerate}
        disabled={isLoading || !canGenerate}
        className="w-full px-6 py-4 text-white rounded-2xl disabled:opacity-50 disabled:cursor-not-allowed transition-all duration-300 flex items-center justify-center gap-3 font-bold text-base hover:scale-[1.02] hover:-translate-y-0.5 active:scale-[0.98]"
        style={{
          background:
            'linear-gradient(135deg, #6C00FF 0%, #5A00D9 50%, #4A00B3 100%)',
          boxShadow:
            '0 10px 30px -8px rgba(108, 0, 255, 0.4), inset 0 1px 0 rgba(255, 255, 255, 0.2)',
        }}
        title={
          !canGenerate && blockingReason
            ? blockingReason
            : undefined
        }
      >
        <TrendingUp size={22} />
        <span>
          {canGenerate ? 'Generate Process Map Now' : 'Add info to unlock generation'}
        </span>
      </button>

      {!canGenerate && blockingReason && (
        <div className="mt-2 text-xs text-gray-600">
          {blockingReason}
        </div>
      )}

      {canGenerate && qualityGaps.length > 0 && (
        <div className="mt-2 text-xs text-gray-600">
          To improve map quality, consider adding:{' '}
          <span className="font-semibold">{qualityGaps.join(', ')}</span>
        </div>
      )}

      {showForceGenerate && (
        <div className="mt-3 text-center">
          <p className="text-xs text-gray-500 mb-2">
            Ready to generate with current information?
          </p>
          <button
            onClick={onForceGenerate}
            disabled={isLoading}
            className="text-xs font-medium text-blue-600 hover:text-blue-800 underline disabled:opacity-50"
          >
            Generate now with current details →
          </button>
        </div>
      )}
    </div>
  );
};

interface EnhanceProcessMapButtonProps {
  isLoading: boolean;
}

const PRIMARY_PURPLE_GRADIENT =
  'linear-gradient(135deg, #9333ea 0%, #7e22ce 50%, #6b21a8 100%)';
const PRIMARY_PURPLE_SHADOW =
  '0 10px 30px -8px rgba(147, 51, 234, 0.4), inset 0 1px 0 rgba(255, 255, 255, 0.2)';

/**
 * Two-state enhance UI driven by `selectEnhanceState`:
 *  - 'none' : single primary "Enhance the process map" button.
 *  - any other state ('exists-clean' or 'exists-edited') : two buttons.
 *      Primary "Enhance again" re-runs the agent-recommendation pipeline
 *      using the latest as-is as input. Secondary "Go to enhanced process"
 *      navigates to the existing version (no LLM call).
 */
export const EnhanceProcessMapButton: React.FC<EnhanceProcessMapButtonProps> = ({
  isLoading,
}) => {
  const router = useRouter();
  const enhanceState = useChatStore(selectEnhanceState);
  const setReimaginedProcess = useChatStore((s) => s.setReimaginedProcess);

  const goToEnhanced = () =>
    router.push('/planner/enhance?useCached=true');

  // "Enhance Again" must use the latest as-is edits as input. Bust the
  // client-side cache so EnhanceProcessMapPage doesn't return the previous
  // result, and signal forceRefresh so it skips the cache-hit branch even on
  // an unrelated cache key collision.
  const enhanceAgain = () => {
    setReimaginedProcess(null);
    router.push('/planner/enhance?forceRefresh=true');
  };

  if (enhanceState === 'none') {
    return (
      <div className="px-4 pt-4">
        <button
          onClick={() => router.push('/planner/enhance')}
          disabled={isLoading}
          className="w-full px-6 py-4 text-white rounded-2xl disabled:opacity-50 disabled:cursor-not-allowed transition-all duration-300 flex items-center justify-center gap-3 font-bold text-base hover:scale-[1.02] hover:-translate-y-0.5 active:scale-[0.98]"
          style={{
            background: PRIMARY_PURPLE_GRADIENT,
            boxShadow: PRIMARY_PURPLE_SHADOW,
          }}
        >
          <Bot size={22} />
          <span>Enhance the process map</span>
        </button>
      </div>
    );
  }

  // Enhanced version exists (clean OR edited): always show both buttons so
  // the user can either jump to the existing enhancement or kick off a
  // re-run with the latest as-is.
  return (
    <div className="px-4 pt-4 flex gap-2">
      <button
        onClick={goToEnhanced}
        disabled={isLoading}
        title="View the latest enhanced version"
        className="flex-1 px-4 py-4 rounded-2xl border-2 border-purple-200 bg-white text-purple-700 hover:bg-purple-50 disabled:opacity-50 disabled:cursor-not-allowed transition-all duration-300 flex items-center justify-center gap-2 font-semibold text-sm"
      >
        <Eye size={18} />
        <span>Go to enhanced</span>
      </button>
      <button
        onClick={enhanceAgain}
        disabled={isLoading}
        title="Re-run the enhancement using your most recent edits"
        className="flex-1 px-4 py-4 text-white rounded-2xl disabled:opacity-50 disabled:cursor-not-allowed transition-all duration-300 flex items-center justify-center gap-2 font-bold text-sm hover:scale-[1.02] hover:-translate-y-0.5 active:scale-[0.98]"
        style={{
          background: PRIMARY_PURPLE_GRADIENT,
          boxShadow: PRIMARY_PURPLE_SHADOW,
        }}
      >
        <Sparkles size={18} />
        <span>Enhance again</span>
      </button>
    </div>
  );
};

export default GenerateProcessButton;
