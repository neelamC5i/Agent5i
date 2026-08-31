"use client";

/**
 * ChatWithAI Component
 * 
 * Main orchestrator component for the AI chat interface.
 * Refactored to ~180 lines by extracting:
 * - State management to useChatStore (Zustand)
 * - Session persistence to useChatSession hook
 * - Chat API logic to useChatAPI hook
 * - Process generation to useProcessGeneration hook
 * - Bucket calculations to useBucketProgress hook
 * - UI components to ChatHeader, ChatViewTabs, ChatPanel, PreviewPanel
 * 
 * Contract:
 * - Props: { onBack: () => void }
 * - Orchestrates all hooks and child components
 * - Handles navigation to/from editor
 * - Manages layouted positions ref for edit mode preservation
 */

import React, { useRef, useCallback, useState } from 'react';
import { useRouter } from 'next/navigation';
import { useQueryClient } from '@tanstack/react-query';

// Store
import { useChatStore } from '@/planner/features/chat/store/chatStore';

// Hooks
import { useChatSession } from '@/planner/features/chat/hooks/useChatSession';
import { useChatAPI } from '@/planner/features/chat/hooks/useChatAPI';
import { useProcessGeneration } from '@/planner/features/chat/hooks/useProcessGeneration';
import { useBucketProgress } from '@/planner/features/chat/hooks/useBucketProgress';

// Components
import { ChatHeader } from './ChatHeader';
import { ChatViewTabs } from './ChatViewTabs';
import { ChatPanel } from './ChatPanel';
import { PreviewPanel } from './PreviewPanel';
import { SaveToast } from '@/planner/shared/components/ui/SaveToast';
import { RenameDialog } from '@/planner/shared/components/ui/RenameDialog';

// API
import { apiFetch } from '@/planner/api/apiClient';
import { ENDPOINTS } from '@/planner/api/endpoints';

// Types
import { ChatWithAIProps, LayoutedPositions, ChatProcessData } from '@/planner/shared/types/chat';

// Utils
import { mergeLayoutedPositions, exportProcessAsJson } from '@/planner/shared/utils/chatHelpers';

const ChatWithAI: React.FC<ChatWithAIProps> = ({ onBack }) => {
  const router = useRouter();
  const queryClient = useQueryClient();

  // ==========================================================================
  // STORE STATE
  // ==========================================================================
  const messages = useChatStore((s) => s.messages);
  const inputValue = useChatStore((s) => s.inputValue);
  const isLoading = useChatStore((s) => s.isLoading);
  const currentProcess = useChatStore((s) => s.currentProcess);
  const viewMode = useChatStore((s) => s.viewMode);
  const agentLogs = useChatStore((s) => s.agentLogs);
  const conversationId = useChatStore((s) => s.conversationId);
  const conversationTitle = useChatStore((s) => s.conversationTitle);
  const setConversationTitle = useChatStore((s) => s.setConversationTitle);

  // Store actions
  const setInputValue = useChatStore((s) => s.setInputValue);
  const setViewMode = useChatStore((s) => s.setViewMode);

  // ==========================================================================
  // HOOKS
  // ==========================================================================

  // Session management (handles back navigation and editor return)
  const { handleBack } = useChatSession({ onBack });

  // Chat API (handles message sending)
  const { sendMessage } = useChatAPI();

  // Process generation (handles process map generation)
  const { handleGenerateProcessMap, handleForceGenerate, canGenerate, missingForGeneration, blockingReason } = useProcessGeneration();

  // Bucket progress (calculates bucket values and generation gating)
  const { bucketProgress, generationGating } = useBucketProgress();

  // ==========================================================================
  // REFS
  // ==========================================================================

  // Store layouted positions from ProcessMapVisualization for edit mode
  // Using ref to avoid re-renders when layout updates
  const layoutedPositionsRef = useRef<LayoutedPositions | null>(null);

  // ==========================================================================
  // HANDLERS
  // ==========================================================================

  // Handle layout completion from ProcessMapVisualization
  const handleLayoutComplete = useCallback((layoutedData: LayoutedPositions) => {
    layoutedPositionsRef.current = layoutedData;
  }, []);

  // Handle edit process - navigate to manual editor
  const handleEditProcess = useCallback(() => {
    if (!currentProcess) return;

    // Merge layouted positions into process data for edit mode
    let processDataWithLayout: ChatProcessData = JSON.parse(JSON.stringify(currentProcess));
    let preservedEdgeGeometry = null;
    const hasLayoutedPositions = Boolean(layoutedPositionsRef.current);

    if (layoutedPositionsRef.current) {
      const result = mergeLayoutedPositions(currentProcess, layoutedPositionsRef.current);
      processDataWithLayout = result.processDataWithLayout;
      preservedEdgeGeometry = result.preservedEdgeGeometry;
    }

    // Store navigation state in sessionStorage since Next.js doesn't support router state
    sessionStorage.setItem('planner_editor_state', JSON.stringify({
      processData: processDataWithLayout,
      isNew: true,
      preserveLayout: hasLayoutedPositions,
      forceAutoLayout: !hasLayoutedPositions,
      preservedEdgeGeometry,
      chartId: currentProcess.chart_id || null,
      defaultProcessId: currentProcess.derived_from || currentProcess.process_id || null,
      conversationId,
    }));

    // Navigate to the manual editor
    router.push('/planner/process/new/edit');
  }, [currentProcess, router, conversationId]);

  // Handle export process
  const handleExportProcess = useCallback(() => {
    if (currentProcess) {
      const name = `as-is-${currentProcess.process_name || 'process'}`;
      exportProcessAsJson(currentProcess, name);
    }
  }, [currentProcess]);

  // Save / rename state
  const [showSaveToast, setShowSaveToast] = useState(false);
  const [showRenameDialog, setShowRenameDialog] = useState(false);
  const [isSaving, setIsSaving] = useState(false);

  const handleSaveProcess = useCallback(() => {
    setShowRenameDialog(true);
  }, []);

  const handleRenameConfirm = useCallback(async (newTitle: string) => {
    if (!conversationId) return;
    setIsSaving(true);
    try {
      await apiFetch(
        ENDPOINTS.CONVERSATION(conversationId),
        { method: 'PATCH', body: JSON.stringify({ title: newTitle }) },
      );
      queryClient.invalidateQueries({ queryKey: ['conversations'] });
      setConversationTitle(newTitle);
      setShowRenameDialog(false);
      setShowSaveToast(true);
    } catch (err) {
      console.error('Failed to save/rename project:', err);
    } finally {
      setIsSaving(false);
    }
  }, [conversationId, queryClient, setConversationTitle]);

  // ==========================================================================
  // RENDER
  // ==========================================================================

  return (
    <div className="flex flex-col h-[calc(100vh-56px)] bg-gray-50">
      <SaveToast show={showSaveToast} onClose={() => setShowSaveToast(false)} />
      <RenameDialog
        isOpen={showRenameDialog}
        currentTitle={conversationTitle || currentProcess?.process_name || messages.find((m) => m.role === 'user')?.content.slice(0, 60) || 'Untitled Process'}
        onConfirm={handleRenameConfirm}
        onCancel={() => setShowRenameDialog(false)}
        isLoading={isSaving}
      />

      {/* Header with Intelligence Buckets */}
      <ChatHeader
        onBack={handleBack}
        currentProcess={currentProcess}
        hasMessages={messages.length > 0}
        bucketProgress={bucketProgress}
        onEdit={handleEditProcess}
        onExport={handleExportProcess}
        onSave={handleSaveProcess}
      />

      {/* View Mode Tabs */}
      <ChatViewTabs
        currentProcess={currentProcess}
        viewMode={viewMode}
        onViewModeChange={setViewMode}
      />

      {/* Main Content */}
      <div className="flex-1 flex overflow-hidden">
        {/* Left Panel - Chat */}
        <ChatPanel
          messages={messages}
          inputValue={inputValue}
          isLoading={isLoading}
          agentLogs={agentLogs}
          currentProcess={currentProcess}
          canGenerate={canGenerate}
          blockingReason={blockingReason}
          missingForGeneration={missingForGeneration}
          qualityGaps={generationGating.qualityGaps}
          onInputChange={setInputValue}
          onSendMessage={sendMessage}
          onGenerateProcess={handleGenerateProcessMap}
          onForceGenerateProcess={handleForceGenerate}
        />

        {/* Right Panel - Preview */}
        <PreviewPanel
          currentProcess={currentProcess}
          viewMode={viewMode}
          onLayoutComplete={handleLayoutComplete}
        />
      </div>
    </div>
  );
};

export default ChatWithAI;
