"use client";

/**
 * RegenerateAsIsButton
 *
 * Post-generation control that re-runs the As-Is blueprint generator with
 * the chat-captured refinement deltas applied. Two visual states driven by
 * `selectRegenerateState`:
 *  - 'idle'    : process exists but no refinement feedback captured yet ->
 *                disabled outline button prompting the user to describe a
 *                change in chat first.
 *  - 'pending' : refinement deltas captured -> primary purple gradient with
 *                a count badge. The user has explicitly asked for changes
 *                and clicking applies them.
 *
 * Click handler is the existing `handleForceGenerate` from
 * useProcessGeneration — it sends the GENERATE_TRIGGER with
 * force_generate=true, which routes the LangGraph pipeline directly to
 * blueprint_generator (bypassing the conversation_analyzer).
 */

import React from 'react';
import { RotateCcw, Sparkles } from 'lucide-react';
import { useChatStore, selectRegenerateState } from '@/planner/features/chat/store/chatStore';

interface RegenerateAsIsButtonProps {
  onRegenerate: () => void;
  isLoading: boolean;
}

const PRIMARY_PURPLE_GRADIENT =
  'linear-gradient(135deg, #6C00FF 0%, #5A00D9 50%, #4A00B3 100%)';
const PRIMARY_PURPLE_SHADOW =
  '0 10px 30px -8px rgba(108, 0, 255, 0.4), inset 0 1px 0 rgba(255, 255, 255, 0.2)';

export const RegenerateAsIsButton: React.FC<RegenerateAsIsButtonProps> = ({
  onRegenerate,
  isLoading,
}) => {
  const state = useChatStore(selectRegenerateState);
  const pendingCount = useChatStore((s) => s.refinementFeedbackCount);

  if (state === 'hidden') return null;

  if (state === 'pending') {
    return (
      <div className="px-4 pt-4">
        <button
          onClick={onRegenerate}
          disabled={isLoading}
          title="Regenerate the As-Is process map with your captured refinements applied"
          className="w-full px-6 py-4 text-white rounded-2xl disabled:opacity-50 disabled:cursor-not-allowed transition-all duration-300 flex items-center justify-center gap-3 font-bold text-base hover:scale-[1.02] hover:-translate-y-0.5 active:scale-[0.98]"
          style={{
            background: PRIMARY_PURPLE_GRADIENT,
            boxShadow: PRIMARY_PURPLE_SHADOW,
          }}
        >
          <Sparkles size={20} />
          <span>Regenerate As-Is</span>
          <span className="ml-1 inline-flex items-center justify-center min-w-[1.5rem] h-6 px-2 text-xs font-bold rounded-full bg-white/25 border border-white/40">
            {pendingCount}
          </span>
        </button>
      </div>
    );
  }

  // idle
  return (
    <div className="px-4 pt-4">
      <button
        onClick={undefined}
        disabled
        title="Describe a change in chat to enable regeneration."
        className="w-full px-6 py-3 rounded-2xl border-2 border-purple-200 bg-white text-purple-700 opacity-50 cursor-not-allowed transition-all duration-300 flex items-center justify-center gap-2 font-semibold text-sm"
      >
        <RotateCcw size={18} />
        <span>Regenerate As-Is</span>
      </button>
    </div>
  );
};

export default RegenerateAsIsButton;
