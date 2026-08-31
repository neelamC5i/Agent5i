"use client";

import { useCallback, useEffect, useRef, useState } from 'react';
import { useRouter } from 'next/navigation';
import { useDraftGraphStore } from '../DraftGraphStore';
import { processToDraft } from '../adapters/processToDraft';
import { draftToProcess, extractEditMetadata } from '../adapters/draftToProcess';
import { validateDraftGraph } from '../validation/validateDraftGraph';
import { applyAutoLayout } from '../elk/autoLayout';
import * as manualEditClient from '../api/manualEditClient';
import { setChatNavState } from '@/planner/features/chat/hooks/useChatSession';
import { EDIT_TYPE_MANUAL, LAYOUT_MODE, NEW_PROCESS_ID } from '../constants';
import type {
  DraftGraph,
  ProcessData,
  ProcessNode,
  ProcessEdge,
} from '@/planner/shared/types/draftGraph';
import type { ChatProcessData } from '@/planner/shared/types/chat';

export interface SaveNotification {
  show: boolean;
  success: boolean;
  message: string;
}

export interface UseProcessSaverArgs {
  draftGraph: DraftGraph | null;
  isNewProcess: boolean;
  setIsNewProcess: (v: boolean) => void;
  currentProcessId: string | undefined;
  setCurrentProcessId: (v: string | undefined) => void;
  chartId: string | null;
  setChartId: (v: string | null) => void;
  defaultProcessId: string | null;
  originalProcessData: ProcessData | null;
  conversationId: string | null | undefined;
  getToken: () => string | null;
  setShowValidation: (v: boolean) => void;
}

export interface UseProcessSaverReturn {
  handleSave: () => Promise<void>;
  handleClose: () => Promise<void>;
  handleRevertToDefault: () => Promise<void>;
  saveNotification: SaveNotification;
  setSaveNotification: React.Dispatch<React.SetStateAction<SaveNotification>>;
}

type PersistOk = {
  ok: true;
  processId: string;
  chartId: string | null;
  processNodes: ProcessNode[];
  processEdges: ProcessEdge[];
};

type PersistErr = {
  ok: false;
  reason: 'no-draft' | 'validation' | 'auth' | 'network';
  message?: string;
};

type PersistResult = PersistOk | PersistErr;

const EDITOR_HAD_SAVES_KEY = 'planner_editor_had_saves';

/**
 * Owns "save", "revert to default", and the auto-save-on-close flow that
 * keeps `conversation.current_blueprint` in sync with the editor's latest
 * graph. The discriminated union returned by `persistDraft` lets Save and
 * Close share validation/persistence/sync logic while disagreeing on what
 * to do about each failure mode.
 *
 * Validation rule (per spec): only block on errors, never on warnings.
 * Identical for Save and Close.
 */
export function useProcessSaver({
  draftGraph,
  isNewProcess,
  setIsNewProcess,
  currentProcessId,
  setCurrentProcessId,
  chartId,
  setChartId,
  defaultProcessId,
  originalProcessData,
  conversationId,
  getToken,
  setShowValidation,
}: UseProcessSaverArgs): UseProcessSaverReturn {
  const router = useRouter();
  const setValidationResult = useDraftGraphStore((s) => s.setValidationResult);
  const markClean = useDraftGraphStore((s) => s.markClean);
  const setSaving = useDraftGraphStore((s) => s.setSaving);
  const setDraftGraph = useDraftGraphStore((s) => s.setDraftGraph);
  const setLayoutMode = useDraftGraphStore((s) => s.setLayoutMode);
  const clearUndoHistory = useDraftGraphStore((s) => s.clearUndoHistory);

  // setSaving is async, so two clicks in the same tick would both pass the
  // `saving` check and fire two POSTs. The ref flips synchronously.
  const savingRef = useRef(false);

  // Tracks whether any save succeeded during this editor session. Save runs
  // markClean(), so by Close-time isDirty is false even though edits were
  // committed. Without this, clean-close treats save-then-close identically
  // to view-then-close, navigating to /chat without `updatedProcess`, and
  // the chat panel renders the stale pre-edit snapshot from chatStore.
  const hadSavesRef = useRef(false);

  // Save can route-replace to a concrete process id, which remounts this hook.
  // Keep a tiny session flag so close logic still knows this editor session had saves.
  useEffect(() => {
    if (typeof window === 'undefined') return;
    hadSavesRef.current = sessionStorage.getItem(EDITOR_HAD_SAVES_KEY) === '1';
  }, []);

  const [saveNotification, setSaveNotification] = useState<SaveNotification>({
    show: false,
    success: false,
    message: '',
  });

  const flashSaveError = useCallback(
    (message: string, ms: number = 4000) => {
      setSaveNotification({ show: true, success: false, message });
      setTimeout(
        () => setSaveNotification((prev) => ({ ...prev, show: false })),
        ms,
      );
    },
    [],
  );

  // Keep persisted chat state aligned with editor updates so hydration cannot
  // restore a stale pre-edit process after navigating back to chat.
  const syncPersistedChatProcess = useCallback((updatedProcess: ChatProcessData) => {
    if (typeof window === 'undefined') return;
    const raw = sessionStorage.getItem('chat-storage');
    if (!raw) return;

    try {
      const parsed = JSON.parse(raw);
      if (!parsed || typeof parsed !== 'object') return;
      if (!parsed.state || typeof parsed.state !== 'object') return;

      parsed.state.currentProcess = updatedProcess;
      parsed.state.viewMode = 'process';
      parsed.state.lastEditedAt = new Date().toISOString();

      sessionStorage.setItem('chat-storage', JSON.stringify(parsed));
    } catch {
      // Ignore malformed persisted data and rely on nav-state fallback.
    }
  }, []);

  const persistDraft = useCallback(async (): Promise<PersistResult> => {
    if (!draftGraph) return { ok: false, reason: 'no-draft' };

    const validation = validateDraftGraph(draftGraph);
    const errorCount = validation.issues.filter((i) => i.type === 'error').length;
    setValidationResult(validation);

    if (!validation.valid || errorCount > 0) {
      setShowValidation(true);
      return {
        ok: false,
        reason: 'validation',
        message: `Please fix ${errorCount} validation error${
          errorCount === 1 ? '' : 's'
        } before saving`,
      };
    }

    const token = getToken();
    if (!token) {
      return { ok: false, reason: 'auth', message: 'Session expired. Please login again.' };
    }

    const { nodes: processNodes, edges: processEdges } = draftToProcess(draftGraph);
    const editMetadata = extractEditMetadata(draftGraph);

    // `manualUpdate` PUTs to /processes/<id>/manual-update — calling it without
    // a real persisted id sends `/processes/undefined/manual-update` (404).
    // `isNewProcess` alone isn't a safe gate: the editor can be opened for an
    // AI-generated draft (DEFAULT saved via saveAsDefault) where no WORKING row
    // exists yet, or a prior save can flip isNewProcess=false while leaving
    // currentProcessId unresolved. Treat a missing / placeholder / literal
    // "undefined" id as "no row yet" and create instead of update.
    const hasRealProcessId =
      typeof currentProcessId === 'string' &&
      currentProcessId !== '' &&
      currentProcessId !== NEW_PROCESS_ID &&
      currentProcessId !== 'undefined' &&
      currentProcessId !== 'null';
    const shouldCreate = isNewProcess || !hasRealProcessId;

    let result: manualEditClient.SaveProcessResponse;
    try {
      result = shouldCreate
        ? await manualEditClient.createWorking(
            {
              name: originalProcessData?.name || 'New Process',
              description: 'User-created process',
              nodes: processNodes,
              edges: processEdges,
              edit_metadata: editMetadata,
              chart_id: chartId,
              derived_from: defaultProcessId,
              conversation_id:
                conversationId ??
                (originalProcessData as any)?.conversation_id ??
                null,
            },
            { token },
          )
        : await manualEditClient.manualUpdate(
            currentProcessId as string,
            {
              nodes: processNodes,
              edges: processEdges,
              edit_type: EDIT_TYPE_MANUAL,
              edit_metadata: editMetadata,
            },
            { token },
          );
    } catch (err) {
      return {
        ok: false,
        reason: 'network',
        message: err instanceof Error ? err.message : 'Failed to save process',
      };
    }

    // Prefer the id the server just returned; only fall back to the current id
    // if it's a real persisted id (never the 'new'/'undefined' placeholders,
    // which is what caused /processes/undefined/manual-update on the next save).
    const newProcessId =
      result.process_id || (hasRealProcessId ? (currentProcessId as string) : '');
    const newChartId = result.chart_id ?? chartId;

    // Sync the saved blueprint onto the conversation row so the dashboard
    // reflects edits when the project is reopened. Best-effort: a 401 is
    // surfaced (so the user knows their session expired) but other failures
    // don't undo the tenant_processes save that already succeeded.
    if (conversationId) {
      const blueprint = {
        ...((originalProcessData as Record<string, unknown> | null) || {}),
        process_name: originalProcessData?.name || 'Edited Process',
        nodes: processNodes,
        edges: processEdges,
        chart_id: newChartId,
        process_id: newProcessId,
        process_type: 'WORKING',
        derived_from:
          defaultProcessId ||
          (originalProcessData as { derived_from?: string } | null)?.derived_from,
      };
      const sync = await manualEditClient.syncConversationBlueprint(
        conversationId,
        blueprint,
        { token },
      );
      if (!sync.ok && sync.reason === 'auth') {
        flashSaveError(
          'Session expired — please log in again to save edits to the project.',
          6000,
        );
      } else if (!sync.ok) {
        // eslint-disable-next-line no-console
        console.warn('Failed to sync edited blueprint to conversation:', sync);
      }
    }

    return {
      ok: true,
      processId: newProcessId,
      chartId: newChartId,
      processNodes,
      processEdges,
    };
  }, [
    draftGraph,
    isNewProcess,
    currentProcessId,
    chartId,
    defaultProcessId,
    originalProcessData,
    conversationId,
    getToken,
    setValidationResult,
    setShowValidation,
    flashSaveError,
  ]);

  const handleSave = useCallback(async () => {
    if (!draftGraph) return;
    if (savingRef.current) return;
    savingRef.current = true;
    setSaving(true);

    try {
      const result = await persistDraft();

      if (!result.ok) {
        flashSaveError(
          result.message || 'Failed to save process',
          result.reason === 'network' ? 5000 : 3000,
        );
        return;
      }

      markClean();
      // Save → Close (clean-close branch) needs to know edits were committed
      // this session, so it can carry `updatedProcess` to chat instead of
      // letting the chat panel render the stale pre-edit snapshot.
      hadSavesRef.current = true;
      if (typeof window !== 'undefined') {
        sessionStorage.setItem(EDITOR_HAD_SAVES_KEY, '1');
      }
      setSaveNotification({
        show: true,
        success: true,
        message: 'Process saved successfully!',
      });

      if (result.processId && result.processId !== currentProcessId) {
        setCurrentProcessId(result.processId);
        setIsNewProcess(false);
        router.replace(`/planner/process/${result.processId}/edit`);
      }
      if (result.chartId) {
        setChartId(result.chartId);
      }

      setTimeout(
        () => setSaveNotification((prev) => ({ ...prev, show: false })),
        3000,
      );
    } finally {
      setSaving(false);
      savingRef.current = false;
    }
  }, [
    draftGraph,
    persistDraft,
    currentProcessId,
    markClean,
    router,
    setSaving,
    setCurrentProcessId,
    setIsNewProcess,
    setChartId,
    flashSaveError,
  ]);

  const handleClose = useCallback(async () => {
    const buildUpdatedProcessData = (
      processNodes: ProcessNode[],
      processEdges: ProcessEdge[],
      effectiveChartId: string | null,
      effectiveProcessId: string | null,
    ) => {
      // `'new'` is a routing token, not a real process id — never let it leak
      // back to chat. Fall back to the original DEFAULT id instead.
      const resolvedProcessId =
        effectiveProcessId && effectiveProcessId !== NEW_PROCESS_ID
          ? effectiveProcessId
          : originalProcessData?.id;
      return {
        ...originalProcessData,
        nodes: processNodes,
        edges: processEdges,
        process_name: originalProcessData?.name || 'Edited Process',
        chart_id: effectiveChartId || originalProcessData?.chart_id,
        process_type: originalProcessData?.process_type,
        derived_from: defaultProcessId || originalProcessData?.derived_from,
        process_id: resolvedProcessId,
      };
    };

    const { isDirty } = useDraftGraphStore.getState();

    // Clean close with NO saves this session = pure read-only visit. Don't
    // pass updatedProcess so the chat panel keeps its cached state and any
    // existing enhancement isn't invalidated.
    if (!isDirty && !hadSavesRef.current) {
      if (typeof window !== 'undefined') {
        sessionStorage.removeItem(EDITOR_HAD_SAVES_KEY);
      }
      router.push('/planner/chat');
      return;
    }

    if (!draftGraph) {
      if (typeof window !== 'undefined') {
        sessionStorage.removeItem(EDITOR_HAD_SAVES_KEY);
      }
      router.push('/planner/chat');
      return;
    }

    // Clean close AFTER one or more successful saves: persistDraft already
    // ran, so just rebuild updatedProcess from the current draft (which
    // equals the last-saved state since markClean ran) and propagate.
    if (!isDirty && hadSavesRef.current) {
      const { nodes: processNodes, edges: processEdges } = draftToProcess(draftGraph);
      // Note: Next.js router.push doesn't support passing state like
      // react-router. Use sessionStorage or a store for cross-page data.
      const updatedProcessData = buildUpdatedProcessData(
        processNodes,
        processEdges,
        chartId,
        currentProcessId ?? null,
      );
      // Hand the edited process to the chat page via the nav-state channel it
      // actually reads (consumed by useChatSession -> restoreFromEditor). The
      // old `editorUpdatedProcess`/`editorFromEditor` keys were never read, so
      // the main page kept showing the stale pre-edit blueprint.
      setChatNavState({
        fromEditor: true,
        updatedProcess: updatedProcessData as ChatProcessData,
      });
      syncPersistedChatProcess(updatedProcessData as ChatProcessData);
      if (typeof window !== 'undefined') {
        sessionStorage.removeItem(EDITOR_HAD_SAVES_KEY);
      }
      router.push('/planner/chat');
      return;
    }

    if (savingRef.current) return;
    savingRef.current = true;
    setSaving(true);

    try {
      const result = await persistDraft();

      if (!result.ok) {
        if (result.reason === 'validation') {
          flashSaveError(
            result.message || 'Please fix validation errors before leaving',
            4000,
          );
          return;
        }
        if (result.reason === 'auth') {
          // Don't offer discard during expired-session — the user can't re-auth
          // without leaving and would lose work.
          flashSaveError(
            result.message ||
              'Session expired. Please log in again before leaving.',
            6000,
          );
          return;
        }
        // Network error: ask before discarding so we don't silently lose work.
        const proceed = window.confirm(
          `Could not auto-save your changes (${
            result.message || 'unknown error'
          }). Leave anyway and discard edits?`,
        );
        if (!proceed) return;
        router.push('/planner/chat');
        return;
      }

      markClean();
      if (result.chartId) setChartId(result.chartId);
      if (result.processId && result.processId !== currentProcessId) {
        setCurrentProcessId(result.processId);
        setIsNewProcess(false);
      }

      const updatedProcessData = buildUpdatedProcessData(
        result.processNodes,
        result.processEdges,
        result.chartId,
        result.processId,
      );

      setChatNavState({
        fromEditor: true,
        updatedProcess: updatedProcessData as ChatProcessData,
      });
      syncPersistedChatProcess(updatedProcessData as ChatProcessData);
      if (typeof window !== 'undefined') {
        sessionStorage.removeItem(EDITOR_HAD_SAVES_KEY);
      }
      router.push('/planner/chat');
    } finally {
      setSaving(false);
      savingRef.current = false;
    }
  }, [
    draftGraph,
    persistDraft,
    originalProcessData,
    defaultProcessId,
    currentProcessId,
    chartId,
    router,
    markClean,
    setSaving,
    setChartId,
    setCurrentProcessId,
    setIsNewProcess,
    flashSaveError,
    syncPersistedChatProcess,
  ]);

  const handleRevertToDefault = useCallback(async () => {
    if (!chartId) {
      alert('No DEFAULT version available to revert to.');
      return;
    }

    if (
      !window.confirm(
        'Revert to the original AI-generated version? All your edits will be discarded.',
      )
    ) {
      return;
    }

    setSaving(true);

    try {
      const token = getToken();
      if (!token) {
        throw new Error('Session expired. Please login again.');
      }

      const result = await manualEditClient.revert(chartId, { token });

      clearUndoHistory();

      const revertedProcessData = {
        ...result,
        id: result.process_id ?? result.id,
      } as ProcessData;

      const draft = processToDraft(revertedProcessData);
      const layoutedDraft = applyAutoLayout(draft, { useSwimlanes: true }, false);
      setDraftGraph(layoutedDraft, { resetDirty: false });
      setLayoutMode(LAYOUT_MODE.AI);

      if (result.process_id) {
        setCurrentProcessId(result.process_id);
      }
      setIsNewProcess(false);
      if (result.process_id) {
        router.replace(`/planner/process/${result.process_id}/edit`);
      }

      setSaveNotification({
        show: true,
        success: true,
        message: 'Reverted to original AI-generated version',
      });
      setTimeout(
        () => setSaveNotification((prev) => ({ ...prev, show: false })),
        3000,
      );
    } catch (err) {
      flashSaveError(
        err instanceof Error ? err.message : 'Failed to revert',
        5000,
      );
    } finally {
      setSaving(false);
    }
  }, [
    chartId,
    getToken,
    clearUndoHistory,
    setDraftGraph,
    setLayoutMode,
    router,
    setSaving,
    setCurrentProcessId,
    setIsNewProcess,
    flashSaveError,
  ]);

  return {
    handleSave,
    handleClose,
    handleRevertToDefault,
    saveNotification,
    setSaveNotification,
  };
}
