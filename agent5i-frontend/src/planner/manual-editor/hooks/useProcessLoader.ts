"use client";

import { useCallback, useEffect, useRef, useState } from 'react';
import {
  useDraftGraphStore,
} from '../DraftGraphStore';
import { processToDraft } from '../adapters/processToDraft';
import { applyAutoLayout } from '../elk/autoLayout';
import * as manualEditClient from '../api/manualEditClient';
import { LAYOUT_MODE, NEW_PROCESS_ID } from '../constants';
import type { ProcessData } from '@/planner/shared/types/draftGraph';
import type { LoadedProcessData } from '../api/manualEditClient';

export interface ProcessLoaderNavigationState {
  processData?: any;
  isNew?: boolean;
  chartId?: string;
  defaultProcessId?: string;
  preserveLayout?: boolean;
  forceAutoLayout?: boolean;
  conversationId?: string | null;
}

export interface UseProcessLoaderArgs {
  processId: string | undefined;
  navigationState: ProcessLoaderNavigationState | null;
  getToken: () => string | null;
}

export interface UseProcessLoaderReturn {
  isLoading: boolean;
  error: string | null;
  isNewProcess: boolean;
  setIsNewProcess: (v: boolean) => void;
  currentProcessId: string | undefined;
  setCurrentProcessId: (v: string | undefined) => void;
  chartId: string | null;
  setChartId: (v: string | null) => void;
  defaultProcessId: string | null;
  setDefaultProcessId: (v: string | null) => void;
  originalProcessData: ProcessData | null;
  setOriginalProcessData: (v: ProcessData | null) => void;
}

/**
 * Owns the editor's "open a process" flow:
 *   - in-flight `AbortController` for load/saveAsDefault,
 *   - resolved chart/default ids (so callers can save back to the right chart),
 *   - `originalProcessData` for revert + close-back-to-chat plumbing,
 *   - the layout-mode decision tree that picks AI vs MANUAL on first paint.
 *
 * Setters for `currentProcessId`/`chartId`/`defaultProcessId` are exposed
 * because the saver hook writes them post-save.
 *
 * We deliberately do NOT depend on `accessToken` - a token refresh must
 * never re-trigger load. The token is read on-demand via `getToken()`.
 */
export function useProcessLoader({
  processId,
  navigationState,
  getToken,
}: UseProcessLoaderArgs): UseProcessLoaderReturn {
  const [isNewProcess, setIsNewProcess] = useState(
    Boolean(navigationState?.isNew) || processId === NEW_PROCESS_ID,
  );
  const [currentProcessId, setCurrentProcessId] = useState<string | undefined>(processId);
  const [chartId, setChartId] = useState<string | null>(
    navigationState?.chartId ?? null,
  );
  const [defaultProcessId, setDefaultProcessId] = useState<string | null>(
    navigationState?.defaultProcessId ?? null,
  );
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [originalProcessData, setOriginalProcessData] =
    useState<ProcessData | null>(null);

  const inflightAbortRef = useRef<AbortController | null>(null);

  // Latches once we've done the initial load from `navigationState.processData`.
  // After the first save, handleSave does router.replace(/process/<newId>/edit)
  // to put the real id in the URL. That changes `processId` and re-runs the
  // load effect — but `navigationState` is still the in-memory object from the
  // first mount, so without this guard the effect would re-enter the
  // processData branch and call saveAsDefault AGAIN, minting a brand-new DEFAULT
  // + chart_id on every save (orphaning the process and breaking persistence).
  const initializedFromNavStateRef = useRef(false);

  useEffect(() => {
    setCurrentProcessId(processId);
  }, [processId]);

  const setDraftGraph = useDraftGraphStore((s) => s.setDraftGraph);
  const setLayoutMode = useDraftGraphStore((s) => s.setLayoutMode);
  const reset = useDraftGraphStore((s) => s.reset);

  const saveAsDefault = useCallback(
    async (
      processData: any,
      signal?: AbortSignal,
    ): Promise<{ chartId: string; processId: string } | null> => {
      const token = getToken();
      if (!token) return null;
      try {
        const result = await manualEditClient.saveAsDefault(
          {
            name: processData.process_name || 'AI Generated Process',
            description: 'AI-generated process map (immutable baseline)',
            nodes: processData.nodes || [],
            edges: processData.edges || [],
            generated_by: 'LLM',
            conversation_id:
              navigationState?.conversationId ??
              processData.conversation_id ??
              null,
          },
          { token, signal },
        );
        if (!result) return null;
        return { chartId: result.chart_id, processId: result.process_id };
      } catch (err: any) {
        if (err?.name === 'AbortError') return null;
        console.error('Error saving DEFAULT process:', err);
        return null;
      }
    },
    [getToken, navigationState],
  );

  const loadProcess = useCallback(
    async (id: string, signal?: AbortSignal) => {
      // Every setState past an `await` is gated on `signal.aborted` so an
      // unmount-mid-load can't land state on a dead component, and a stale
      // load can't overwrite a fresher one that already started.
      const aborted = () => Boolean(signal?.aborted);
      try {
        if (aborted()) return;
        setIsLoading(true);
        setError(null);

        const token = getToken();
        if (!token) {
          throw new Error('Session expired. Please login again.');
        }

        const processData: LoadedProcessData = await manualEditClient.loadProcess(
          id,
          { token, signal },
        );
        if (aborted()) return;

        if (processData.chart_id) {
          setChartId(processData.chart_id);
        }
        if (processData.derived_from) {
          setDefaultProcessId(processData.derived_from);
        }

        if (processData.chart_id) {
          try {
            const defaultData = await manualEditClient.loadDefault(
              processData.chart_id,
              { token, signal },
            );
            if (aborted()) return;
            if (defaultData) {
              setOriginalProcessData(defaultData);
              if (defaultData.id) setDefaultProcessId(defaultData.id);
            } else {
              setOriginalProcessData(processData);
            }
          } catch (err: any) {
            if (err?.name === 'AbortError') throw err;
            if (aborted()) return;
            setOriginalProcessData(processData);
          }
        } else {
          setOriginalProcessData(processData);
        }

        const draft = processToDraft(processData);
        const hasValidPositions = draft.nodes.some(
          (node) =>
            node.position && (node.position.x !== 0 || node.position.y !== 0),
        );

        if (aborted()) return;
        const layoutMode = useDraftGraphStore.getState().layoutMode;

        if (hasValidPositions && layoutMode === LAYOUT_MODE.MANUAL) {
          setDraftGraph(draft);
        } else if (hasValidPositions) {
          const unlockedDraft = {
            ...draft,
            nodes: draft.nodes.map((n) => ({ ...n, positionLocked: false })),
          };
          setDraftGraph(unlockedDraft);
          setLayoutMode(LAYOUT_MODE.MANUAL);
        } else {
          const layoutedDraft = applyAutoLayout(draft, { useSwimlanes: true });
          setDraftGraph(layoutedDraft);
          setLayoutMode(LAYOUT_MODE.AI);
        }
      } catch (err: any) {
        if (err?.name === 'AbortError') return;
        if (signal?.aborted) return;
        setError(err instanceof Error ? err.message : 'Failed to load process');
      } finally {
        if (!signal?.aborted) {
          setIsLoading(false);
        }
      }
    },
    [getToken, setDraftGraph, setLayoutMode],
  );

  // Re-runs when the route param or navigation state changes;
  // intentionally does NOT depend on the auth token.
  useEffect(() => {
    inflightAbortRef.current?.abort();
    const controller = new AbortController();
    inflightAbortRef.current = controller;

    const initializeEditor = async () => {
      // Don't silently reload over unsaved edits.
      if (useDraftGraphStore.getState().isDirty) {
        setIsLoading(false);
        return;
      }

      if (navigationState?.processData && !initializedFromNavStateRef.current) {
        // Only consume `navigationState.processData` ONCE. A post-save
        // router.replace re-runs this effect with the real id but the same
        // in-memory navigationState; re-entering here would call saveAsDefault
        // again and fork a new DEFAULT/chart on every save. After the first
        // init we latch and let later runs fall through to loadProcess(id).
        initializedFromNavStateRef.current = true;

        // Clear any error set by an earlier run of this effect. On first mount
        // navigationState is null (sessionStorage is read in a post-render
        // effect) and processId is "new", so the else-branch below sets
        // 'No process data provided'. When navigationState arrives on the next
        // render we recover here — but unless we clear the error, the page's
        // `if (error)` gate keeps showing the error screen even though the
        // draft loaded fine. loadProcess() already clears error on its own path.
        setError(null);
        if (!navigationState.chartId) {
          const defaultResult = await saveAsDefault(
            navigationState.processData,
            controller.signal,
          );
          if (defaultResult) {
            setChartId(defaultResult.chartId);
            setDefaultProcessId(defaultResult.processId);
            const originalWithChartId = {
              ...navigationState.processData,
              chart_id: defaultResult.chartId,
              process_type: 'DEFAULT',
            };
            setOriginalProcessData(originalWithChartId);
          } else {
            setOriginalProcessData(navigationState.processData);
          }
        } else {
          setChartId(navigationState.chartId);
          setDefaultProcessId(navigationState.defaultProcessId || null);
          setOriginalProcessData(navigationState.processData);
        }

        const draft = processToDraft(navigationState.processData);
        const hasValidPositions = draft.nodes.some(
          (node) =>
            node.position && (node.position.x !== 0 || node.position.y !== 0),
        );

        if (navigationState.forceAutoLayout) {
          const layoutedDraft = applyAutoLayout(draft, { useSwimlanes: true });
          setDraftGraph(layoutedDraft);
          setLayoutMode(LAYOUT_MODE.AI);
          setIsLoading(false);
          return;
        }

        if (navigationState.preserveLayout && hasValidPositions) {
          const preservedDraft = {
            ...draft,
            nodes: draft.nodes.map((n) => ({ ...n, positionLocked: true })),
          };
          setDraftGraph(preservedDraft);
          setLayoutMode(LAYOUT_MODE.MANUAL);
          setIsLoading(false);
          return;
        }

        const layoutMode = useDraftGraphStore.getState().layoutMode;
        if (hasValidPositions && layoutMode === LAYOUT_MODE.MANUAL) {
          setDraftGraph(draft);
        } else if (hasValidPositions) {
          const unlockedDraft = {
            ...draft,
            nodes: draft.nodes.map((n) => ({ ...n, positionLocked: false })),
          };
          setDraftGraph(unlockedDraft);
          setLayoutMode(LAYOUT_MODE.MANUAL);
        } else {
          const layoutedDraft = applyAutoLayout(draft, { useSwimlanes: true });
          setDraftGraph(layoutedDraft);
          setLayoutMode(LAYOUT_MODE.AI);
        }
        setIsLoading(false);
        return;
      }

      if (currentProcessId && currentProcessId !== NEW_PROCESS_ID) {
        await loadProcess(currentProcessId, controller.signal);
      } else {
        setError('No process data provided');
        setIsLoading(false);
      }
    };

    initializeEditor();

    return () => {
      controller.abort();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentProcessId, navigationState]);

  // Split from the load effect so the load effect can re-run on dependency
  // changes without dropping the store every time.
  useEffect(() => {
    return () => {
      inflightAbortRef.current?.abort();
      reset();
    };
  }, [reset]);

  return {
    isLoading,
    error,
    isNewProcess,
    setIsNewProcess,
    currentProcessId,
    setCurrentProcessId,
    chartId,
    setChartId,
    defaultProcessId,
    setDefaultProcessId,
    originalProcessData,
    setOriginalProcessData,
  };
}
