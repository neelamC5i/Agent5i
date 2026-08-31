"use client";

/**
 * Manual editor page (orchestrator).
 *
 * Versioning model:
 * - AI-generated processes are saved as the immutable DEFAULT baseline.
 * - All edits create WORKING versions linked via `chart_id`.
 * - Revert fetches DEFAULT by `chart_id` and forks a new WORKING version;
 *   DEFAULT is never loaded into the editor directly.
 *
 * Composition: side-effecty pieces live in hooks
 * (`useEditorShortcuts` / `useProcessLoader` / `useProcessSaver`),
 * presentational pieces in `components/`, and all backend I/O goes through
 * `manualEditClient`.
 */

import React, { useCallback, useEffect, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import '@xyflow/react/dist/style.css';
import { AlertCircle, Loader2 } from 'lucide-react';

import { cookieUtils } from '@/lib/cookieUtils';
import { useDraftGraphStore } from './DraftGraphStore';
import { useEditorShortcuts } from './hooks/useEditorShortcuts';
import { useProcessLoader } from './hooks/useProcessLoader';
import { useProcessSaver } from './hooks/useProcessSaver';
import Palette from './Palette';
import { validateDraftGraph } from './validation/validateDraftGraph';
import EditorHeader from './components/EditorHeader';
import EditorCanvas from './components/EditorCanvas';
import NotificationStack from './components/NotificationStack';
import ValidationPanel from './components/ValidationPanel';

const EDITOR_STATE_KEY = 'planner_editor_state';

interface NavigationState {
  processData?: any;
  isNew?: boolean;
  chartId?: string;
  defaultProcessId?: string;
  preserveLayout?: boolean;
  forceAutoLayout?: boolean;
  conversationId?: string | null;
}

interface ValidationToast {
  show: boolean;
  tone: 'success' | 'warning' | 'error';
  message: string;
}

export const ManualEditorPage: React.FC = () => {
  const params = useParams<{ processId: string }>();
  const processId = params?.processId;
  const router = useRouter();

  const getToken = useCallback(
    () => cookieUtils.get('access-token') || localStorage.getItem('token'),
    [],
  );

  // Read navigation state from sessionStorage (replaces react-router location.state)
  const [navigationState, setNavigationState] = useState<NavigationState | null>(null);
  useEffect(() => {
    try {
      const raw = sessionStorage.getItem(EDITOR_STATE_KEY);
      if (raw) {
        setNavigationState(JSON.parse(raw));
        sessionStorage.removeItem(EDITOR_STATE_KEY);
      }
    } catch {
      // ignore parse errors
    }
  }, []);

  const {
    isLoading,
    error,
    isNewProcess,
    setIsNewProcess,
    currentProcessId,
    setCurrentProcessId,
    chartId,
    setChartId,
    defaultProcessId,
    originalProcessData,
  } = useProcessLoader({ processId, navigationState, getToken });

  const {
    draftGraph,
    isDirty,
    isSaving,
    validationResult,
    setValidationResult,
    undo,
    redo,
    canUndo,
    canRedo,
    lastCommandDescription,
  } = useDraftGraphStore();

  const [showValidation, setShowValidation] = useState(false);
  const [validationNotification, setValidationNotification] =
    useState<ValidationToast>({ show: false, tone: 'success', message: '' });

  useEditorShortcuts(undo, redo, canUndo, canRedo);

  const { handleSave, handleClose, handleRevertToDefault, saveNotification } =
    useProcessSaver({
      draftGraph,
      isNewProcess,
      setIsNewProcess,
      currentProcessId,
      setCurrentProcessId,
      chartId,
      setChartId,
      defaultProcessId,
      originalProcessData,
      conversationId: navigationState?.conversationId,
      getToken,
      setShowValidation,
    });

  const handleValidate = useCallback(() => {
    if (!draftGraph) return;

    const result = validateDraftGraph(draftGraph);
    setValidationResult(result);
    setShowValidation(true);
    const errorCount = result.issues.filter((i) => i.type === 'error').length;
    const warningCount = result.issues.filter((i) => i.type === 'warning').length;
    let tone: 'success' | 'warning' | 'error' = 'success';
    let message = 'Process is valid!';
    if (errorCount > 0) {
      tone = 'error';
      message = `Found ${errorCount} error${errorCount === 1 ? '' : 's'} and ${warningCount} warning${warningCount === 1 ? '' : 's'}. Fix errors before saving.`;
    } else if (warningCount > 0) {
      tone = 'warning';
      message = `Process has ${warningCount} warning${warningCount === 1 ? '' : 's'}. Review before saving.`;
    }
    setValidationNotification({ show: true, tone, message });
    setTimeout(
      () => setValidationNotification((prev) => ({ ...prev, show: false })),
      3500,
    );
  }, [draftGraph, setValidationResult]);

  if (isLoading) {
    return (
      <div className="h-[calc(100vh-56px)] flex items-center justify-center bg-gray-100">
        <div className="text-center">
          <Loader2 className="w-12 h-12 animate-spin text-blue-500 mx-auto mb-4" />
          <p className="text-gray-600">Loading process editor...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="h-[calc(100vh-56px)] flex items-center justify-center bg-gray-100">
        <div className="text-center max-w-md">
          <AlertCircle className="w-12 h-12 text-red-500 mx-auto mb-4" />
          <h2 className="text-xl font-semibold text-gray-800 mb-2">Error Loading Process</h2>
          <p className="text-gray-600 mb-4">{error}</p>
          <button
            onClick={() => router.back()}
            className="px-4 py-2 bg-blue-500 text-white rounded-lg hover:bg-blue-600 transition"
          >
            Go Back
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="h-[calc(100vh-56px)] flex flex-col bg-gray-100">
      <EditorHeader
        isDirty={isDirty}
        isSaving={isSaving}
        isNewProcess={isNewProcess}
        currentProcessId={currentProcessId}
        domain={originalProcessData?.domain}
        chartId={chartId}
        canUndo={canUndo()}
        canRedo={canRedo()}
        lastCommandDescription={lastCommandDescription}
        onUndo={undo}
        onRedo={redo}
        onValidate={handleValidate}
        onRevert={handleRevertToDefault}
        onSave={handleSave}
        onClose={handleClose}
      />

      <div className="flex-1 flex overflow-hidden">
        <Palette />
        <EditorCanvas />
      </div>

      <NotificationStack
        saveNotification={saveNotification}
        validationNotification={validationNotification}
      />

      {/* Right-anchored so the 256px palette never overlaps it. */}
      {showValidation && validationResult && (
        <ValidationPanel
          result={validationResult}
          onClose={() => setShowValidation(false)}
        />
      )}
    </div>
  );
};

export default ManualEditorPage;
