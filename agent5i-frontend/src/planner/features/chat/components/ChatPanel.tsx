"use client";

/**
 * ChatPanel Component
 * 
 * Left panel containing messages, suggestions, input, and generation buttons.
 * Extracted from ChatWithAI to improve maintainability.
 */

import React, { useState, useEffect, useRef } from 'react';
import { Bot, Loader2 } from 'lucide-react';
import { PremiumPromptInput } from './PremiumPromptInput';
import { ChatMessage as PremiumChatMessage } from './ChatMessage';
import { SuggestionCard } from './SuggestionCard';
import { GenerateProcessButton, EnhanceProcessMapButton } from './GenerateButton';
import { RegenerateAsIsButton } from './RegenerateAsIsButton';
import {
  ChatMessage,
  ChatProcessData,
  AgentLog,
  PromptSuggestion,
  SuggestionsResponse,
} from '@/planner/shared/types/chat';
import { apiFetch } from '@/planner/api/apiClient';
import { ENDPOINTS } from '@/planner/api/endpoints';
import { useChatStore } from '@/planner/features/chat/store/chatStore';

interface ChatPanelProps {
  // State
  messages: ChatMessage[];
  inputValue: string;
  isLoading: boolean;
  agentLogs: AgentLog[];
  currentProcess: ChatProcessData | null;

  // Generation gating
  canGenerate: boolean;
  blockingReason: string | null;
  missingForGeneration: string[];
  qualityGaps: string[];

  // Handlers
  onInputChange: (value: string) => void;
  onSendMessage: (messageOverride?: string) => void;
  onGenerateProcess: () => void;
  onForceGenerateProcess: () => void;
}

export const ChatPanel: React.FC<ChatPanelProps> = ({
  messages,
  inputValue,
  isLoading,
  agentLogs,
  currentProcess,
  canGenerate,
  blockingReason,
  missingForGeneration,
  qualityGaps,
  onInputChange,
  onSendMessage,
  onGenerateProcess,
  onForceGenerateProcess,
}) => {
  const hasProcess = currentProcess !== null;

  // Handle suggestion card click
  const handleSuggestionClick = (text: string) => {
    onInputChange(text);
    setTimeout(() => onSendMessage(text), 100);
  };

  return (
    <div
      className={`${
        !hasProcess ? 'w-full' : 'w-1/3'
      } border-r border-gray-200 flex flex-col bg-white`}
    >
      {/* Messages Area */}
      <div className="flex-1 overflow-y-auto">
        {/* Empty State with Suggestions */}
        {messages.length === 0 && (
          <EmptyState onSuggestionClick={handleSuggestionClick} />
        )}

        {/* Messages List */}
        {messages.map((msg, idx) => (
          <PremiumChatMessage
            key={idx}
            type={msg.role === 'user' ? 'user' : 'ai'}
            content={msg.content}
          />
        ))}

        {/* Loading Indicator */}
        {isLoading && <LoadingIndicator />}

        {/* Agent Logs */}
        {agentLogs.length > 0 && <AgentLogsSection logs={agentLogs} />}
      </div>

      {/* Input Section */}
      <div className="border-t border-gray-200">
        {/* Generate Process Button - Hide after process is generated */}
        {messages.length > 0 && !hasProcess && (
          <GenerateProcessButton
            canGenerate={canGenerate}
            blockingReason={blockingReason}
            missingItems={missingForGeneration}
            qualityGaps={qualityGaps}
            onGenerate={onGenerateProcess}
            onForceGenerate={onForceGenerateProcess}
            isLoading={isLoading}
            messageCount={messages.length}
          />
        )}

        {/* Post-generation actions: Regenerate As-Is + Enhance */}
        {hasProcess && (
          <>
            <RegenerateAsIsButton
              onRegenerate={onForceGenerateProcess}
              isLoading={isLoading}
            />
            <EnhanceProcessMapButton
              isLoading={isLoading}
            />
          </>
        )}

        {/* Text Input */}
        <PremiumPromptInput
          value={inputValue}
          onChange={onInputChange}
          onSubmit={() => onSendMessage()}
          placeholder="Describe your business process..."
          disabled={isLoading}
          isLoading={isLoading}
        />
      </div>
    </div>
  );
};

// =============================================================================
// SUB-COMPONENTS
// =============================================================================

interface EmptyStateProps {
  onSuggestionClick: (text: string) => void;
}

const EmptyState: React.FC<EmptyStateProps> = ({ onSuggestionClick }) => {
  const [suggestions, setSuggestions] = useState<PromptSuggestion[]>([]);
  const [isLoadingSuggestions, setIsLoadingSuggestions] = useState(true);
  const selectedDomain = useChatStore((s) => s.selectedDomain);
  const hasFetched = useRef(false);

  useEffect(() => {
    // Reset fetch guard when domain changes
    hasFetched.current = false;
  }, [selectedDomain]);

  useEffect(() => {
    if (hasFetched.current) return;
    hasFetched.current = true;

    let cancelled = false;
    setIsLoadingSuggestions(true);

    const url = `${ENDPOINTS.SUGGESTIONS}?domain=${encodeURIComponent(selectedDomain)}`;

    apiFetch<SuggestionsResponse>(url)
      .then((res) => {
        if (!cancelled && res.suggestions && res.suggestions.length > 0) {
          setSuggestions(res.suggestions.slice(0, 3));
        }
      })
      .catch(() => {
        // Backend returns domain-specific fallback — no client-side fallback needed
      })
      .finally(() => {
        if (!cancelled) setIsLoadingSuggestions(false);
      });

    return () => {
      cancelled = true;
    };
  }, [selectedDomain]);

  return (
    <div className="text-center p-4 mt-8">
      <Bot size={48} className="mx-auto mb-4 text-gray-400" />
      <p
        className="text-2xl font-bold mb-2"
        style={{ color: '#0F1720' }}
      >
        Welcome to AI Process Builder
      </p>
      <p className="text-sm mb-8 text-gray-500">
        Describe your business process and I&apos;ll help you transform it into an
        AI agent architecture.
      </p>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 max-w-6xl mx-auto px-4">
        {isLoadingSuggestions && suggestions.length === 0 ? (
          // Lightweight skeleton while API responds
          <>
            {[0, 1, 2].map((i) => (
              <div key={i} className="animate-pulse rounded-2xl p-6 border border-gray-100">
                <div className="h-10 w-10 bg-gray-200 rounded-xl mb-4" />
                <div className="h-4 bg-gray-200 rounded w-3/4 mb-2" />
                <div className="h-3 bg-gray-100 rounded w-full" />
              </div>
            ))}
          </>
        ) : (
          suggestions.map((s) => (
            <SuggestionCard
              key={s.id}
              title={s.title}
              description={s.description}
              onClick={() => onSuggestionClick(s.prompt_text)}
            />
          ))
        )}
      </div>
    </div>
  );
};

const LoadingIndicator: React.FC = () => (
  <div
    className="px-6 py-6"
    style={{ background: 'rgba(108, 0, 255, 0.02)' }}
  >
    <div className="max-w-4xl mx-auto flex gap-4">
      <div
        className="w-9 h-9 rounded-xl flex items-center justify-center flex-shrink-0"
        style={{
          background: 'linear-gradient(135deg, #6C00FF 0%, #5A00D9 100%)',
          boxShadow: '0 4px 12px rgba(108, 0, 255, 0.25)',
        }}
      >
        <Bot className="w-4 h-4 text-white" />
      </div>
      <div className="flex-1">
        <p
          className="text-xs font-semibold mb-2 uppercase tracking-wider"
          style={{ color: '#6C00FF' }}
        >
          ALEX
        </p>
        <div className="flex items-center gap-2">
          <Loader2
            size={16}
            className="animate-spin"
            style={{ color: '#6C00FF' }}
          />
          <span className="text-sm text-gray-600">
            Analyzing your process...
          </span>
        </div>
      </div>
    </div>
  </div>
);

interface AgentLogsSectionProps {
  logs: AgentLog[];
}

const AgentLogsSection: React.FC<AgentLogsSectionProps> = ({ logs }) => (
  <div className="bg-gray-50 rounded-lg p-3 border border-gray-200 mx-4 mb-4">
    <h4 className="text-xs font-semibold text-gray-700 mb-2">
      Agent Activity
    </h4>
    <div className="space-y-1">
      {logs.map((log, idx) => (
        <div key={idx} className="text-xs flex items-center gap-2">
          <span
            className={`w-2 h-2 rounded-full ${
              log.status === 'success' ? 'bg-green-500' : 'bg-red-500'
            }`}
          />
          <span className="text-gray-600">{log.agent}</span>
        </div>
      ))}
    </div>
  </div>
);

export default ChatPanel;
