"use client";

import React, { useEffect, useState, useCallback } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { ArrowLeft, Sparkles, AlertCircle, RotateCcw, Download, Image, Save, AlertTriangle, X, Workflow } from 'lucide-react';
import { useChatStore } from '@/planner/features/chat/store/chatStore';
import { apiFetch } from '@/planner/api/apiClient';
import { ENDPOINTS } from '@/planner/api/endpoints';
import { ReactFlowProvider } from '@xyflow/react';
import ProcessMapVisualization from '@/planner/features/process-map/components/ProcessMapVisualization/index';
import { ErrorBoundary } from '@/planner/shared/components/layout/ErrorBoundary';
import { SaveToast } from '@/planner/shared/components/ui/SaveToast';
import { RenameDialog } from '@/planner/shared/components/ui/RenameDialog';
import { useQueryClient } from '@tanstack/react-query';
import { SYNTHETIC_END_ID, SYNTHETIC_START_ID } from '@/planner/shared/constants/synthetic';
import { useExportToOrchestrator } from '@/planner/features/process-map/hooks/useExportToOrchestrator';
import { OrchestratorExportModal } from '@/planner/features/process-map/components/OrchestratorExportModal';

// =============================================================================
// CONSTANTS
// =============================================================================

const YES_KEYWORDS = ['yes', 'true', 'approved', 'accept', 'valid', 'success', 'pass', 'ok', 'proceed', 'continue'];
const NO_KEYWORDS = ['no', 'false', 'rejected', 'reject', 'invalid', 'fail', 'failed', 'error', 'deny', 'denied', 'stop', 'cancel'];

const LOADING_STAGES = [
  'Analyzing your process...',
  'Finding matching AI agents...',
  'Designing enhanced workflow...',
  'Evaluating process improvements...',
  'Building optimized workflow...',
  'Optimizing decision gates...',
  'Validating connections...',
  'Applying AI recommendations...',
  'Finalizing process map...',
];

// =============================================================================
// TYPE MAPPING HELPERS
// =============================================================================

const mapTypeToApi = (t: string): string =>
  t === 'task' ? 'default' : t === 'start' ? 'input' : t === 'end' ? 'output' : t;

type ReimaginedNodeKind = 'event' | 'activity' | 'decision' | 'subprocess';

const inferKindForApi = (node: { id?: string; type?: string; kind?: string }): ReimaginedNodeKind => {
  if (node.kind === 'event' || node.kind === 'activity' || node.kind === 'decision' || node.kind === 'subprocess') {
    return node.kind;
  }
  if (node.id === SYNTHETIC_START_ID || node.id === SYNTHETIC_END_ID) return 'event';
  if (node.type === 'decision') return 'decision';
  if (node.type === 'subprocess') return 'subprocess';
  if (node.type === 'start' || node.type === 'end') return 'event';
  return 'activity';
};

const isApiLifecycleEvent = (node: { id?: string; kind?: string }): boolean =>
  node.kind === 'event' || node.id === SYNTHETIC_START_ID || node.id === SYNTHETIC_END_ID;

export const mapTypeFromApi = (node: { id?: string; type?: string; kind?: string }): string => {
  const type = node.type || 'default';
  if (type === 'input') return isApiLifecycleEvent(node) ? 'start' : 'task';
  if (type === 'output') return isApiLifecycleEvent(node) ? 'end' : 'task';
  if (type === 'default') return 'task';
  return type;
};

// =============================================================================
// DECISION NORMALIZATION
// =============================================================================

interface RawNode {
  id: string;
  name: string;
  label: string;
  description: string;
  type: string;
  kind?: ReimaginedNodeKind;
  swimlane: string;
  decision_point: boolean;
  conditions: Record<string, string> | null;
  position: { x: number; y: number };
  performed_task_from_asis?: string | null;
}

interface RawEdge {
  id: string;
  source: string;
  target: string;
  label: string | null;
  condition: string | null;
}

function normalizeDecisions(nodes: RawNode[], edges: RawEdge[]): void {
  const conditionRemap = new Map<string, string>();

  for (const node of nodes) {
    if (node.type !== 'decision' || !node.conditions) continue;
    const keys = Object.keys(node.conditions);
    if (keys.length !== 2) continue;

    let yesKey = keys[0];
    let noKey = keys[1];
    if (
      NO_KEYWORDS.includes(keys[0].toLowerCase()) ||
      YES_KEYWORDS.includes(keys[1].toLowerCase())
    ) {
      yesKey = keys[1];
      noKey = keys[0];
    }

    conditionRemap.set(`${node.id}:${yesKey}`, 'yes');
    conditionRemap.set(`${node.id}:${noKey}`, 'no');

    node.conditions = {
      yes: node.conditions[yesKey],
      no: node.conditions[noKey],
    };
  }

  for (const edge of edges) {
    if (!edge.condition) continue;
    const mapped = conditionRemap.get(`${edge.source}:${edge.condition}`);
    if (mapped) {
      edge.condition = mapped;
    }
  }
}

// =============================================================================
// RESPONSE TRANSFORMER
// =============================================================================

interface ReimaginedData {
  name: string;
  rationale: string;
  nodes: Array<{
    id: string;
    name?: string;
    label?: string;
    description?: string;
    type?: string;
    kind?: ReimaginedNodeKind;
    swimlane?: string;
    decision_point?: boolean;
    conditions?: Record<string, string> | null;
    position?: { x: number; y: number };
    performed_task_from_asis?: string | null;
  }>;
  edges: Array<{
    source: string;
    target: string;
    label?: string | null;
    condition?: string | null;
  }>;
}

export function transformResponse(structured: any): ReimaginedData {
  const nodes: RawNode[] = (structured.nodes || []).map((n: any) => ({
    id: n.id,
    name: n.name || n.label || n.id,
    label: n.label || n.name || n.id,
    description: n.description || '',
    type: n.type || 'default',
    kind: n.kind,
    swimlane: n.swimlane || 'Operations',
    decision_point: n.decision_point ?? false,
    conditions: n.conditions || null,
    position: n.position || { x: 0, y: 0 },
    performed_task_from_asis: n.performed_task_from_asis ?? null,
  }));

  const edges: RawEdge[] = (structured.edges || []).map((e: any) => ({
    id: e.id || `e_${e.source}_${e.target}`,
    source: e.source,
    target: e.target,
    label: e.label ?? null,
    condition: e.condition ?? null,
  }));

  normalizeDecisions(nodes, edges);

  const mappedNodes = nodes.map((n) => ({
    id: n.id,
    name: n.name,
    label: n.label,
    description: n.description,
    type: mapTypeFromApi(n),
    kind: n.kind,
    swimlane: n.swimlane,
    decision_point: n.decision_point,
    conditions: n.conditions as { yes: string; no: string } | null,
    position: { x: 0, y: 0 },
    performed_task_from_asis: n.performed_task_from_asis,
  }));

  const mappedEdges = edges.map((e) => ({
    source: e.source,
    target: e.target,
    label: e.label || undefined,
    condition: e.condition || undefined,
  }));

  return {
    name: structured.name || 'Reimagined Process',
    rationale: structured.rationale || '',
    nodes: mappedNodes,
    edges: mappedEdges,
  };
}

const FALLBACK_PROCESS_NAME = 'Reimagined Process';
const MAX_DISPLAY_TITLE_LENGTH = 60;
const UNFIT_TITLE_PATTERNS: RegExp[] = [
  /\bai\b/i,
  /\bllm\b/i,
  /\bgpt\b/i,
  /tool[- ]?enhanced/i,
  /ai[- ]?enhanced/i,
  /ai[- ]?powered/i,
  /ai[- ]?generated/i,
];

function getDisplayProcessName(rawName: string | undefined): string {
  const trimmed = (rawName ?? '').trim();
  if (!trimmed) return FALLBACK_PROCESS_NAME;
  if (trimmed.length > MAX_DISPLAY_TITLE_LENGTH) return FALLBACK_PROCESS_NAME;
  if (UNFIT_TITLE_PATTERNS.some((re) => re.test(trimmed))) return FALLBACK_PROCESS_NAME;
  return trimmed;
}

// =============================================================================
// LOADING INDICATOR COMPONENT
// =============================================================================

function LoadingIndicator() {
  const [stageIndex, setStageIndex] = useState(0);

  useEffect(() => {
    const interval = setInterval(() => {
      setStageIndex((prev) => (prev + 1) % LOADING_STAGES.length);
    }, 15000);
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="flex-1 flex items-center justify-center bg-gray-50">
      <div className="text-center max-w-md">
        <div className="relative mx-auto w-16 h-16 mb-6">
          <div className="absolute inset-0 rounded-full border-4 border-purple-200" />
          <div className="absolute inset-0 rounded-full border-4 border-transparent border-t-purple-600 animate-spin" />
          <div className="absolute inset-0 flex items-center justify-center">
            <Sparkles size={24} className="text-purple-600 animate-pulse" />
          </div>
        </div>
        <p className="text-lg font-semibold text-gray-800 mb-2 transition-all duration-500">
          {LOADING_STAGES[stageIndex]}
        </p>
        <p className="text-sm text-gray-500">
          This may take 2–5 minutes as AI agents analyze and redesign your process.
        </p>
        <div className="mt-6 w-64 mx-auto h-1.5 bg-gray-200 rounded-full overflow-hidden">
          <div
            className="h-full bg-gradient-to-r from-purple-500 to-indigo-500 rounded-full transition-all duration-[15000ms] ease-linear"
            style={{ width: `${((stageIndex + 1) / LOADING_STAGES.length) * 100}%` }}
          />
        </div>
      </div>
    </div>
  );
}

// =============================================================================
// MAIN COMPONENT
// =============================================================================

export default function EnhanceProcessMap() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const forceRefresh = searchParams.get('forceRefresh') === 'true';

  const currentProcess = useChatStore((s) => s.currentProcess);
  const conversationId = useChatStore((s) => s.conversationId);
  const setConversationTitle = useChatStore((s) => s.setConversationTitle);
  const setReimaginedProcess = useChatStore((s) => s.setReimaginedProcess);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ReimaginedData | null>(null);
  // Set when the backend returns the enhanced map but could not persist it
  // (`_persistence_failed`). The map is shown, but it will be lost on reload,
  // so we surface a non-blocking warning.
  const [persistenceWarning, setPersistenceWarning] = useState(false);

  const queryClient = useQueryClient();

  const [retryCount, setRetryCount] = useState(0);
  const [showComparison, setShowComparison] = useState(false);
  const [showSaveToast, setShowSaveToast] = useState(false);
  const [showRenameDialog, setShowRenameDialog] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [showOrchestratorModal, setShowOrchestratorModal] = useState(false);

  const orchestratorExport = useExportToOrchestrator(conversationId);

  const handleExportToOrchestrator = useCallback(() => {
    setShowOrchestratorModal(true);
    orchestratorExport.runPreview();
  }, [orchestratorExport]);

  const handleCloseOrchestratorModal = useCallback(() => {
    setShowOrchestratorModal(false);
    orchestratorExport.reset();
  }, [orchestratorExport]);

  const handleGoToOrchestrator = useCallback(() => {
    const recipeId = orchestratorExport.confirmResult?.recipe_id;
    setShowOrchestratorModal(false);
    orchestratorExport.reset();
    if (recipeId) {
      window.location.href = `/recipe/inactive/edit/${recipeId}`;
    }
  }, [orchestratorExport]);

  const handleSaveClick = useCallback(() => {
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

  const getSourceId = useCallback(() => {
    if (!currentProcess) return '';
    return currentProcess.blueprint_id || currentProcess.process_id || 'process_v1';
  }, [currentProcess]);

  useEffect(() => {
    const controller = new AbortController();

    if (!currentProcess || !currentProcess.nodes?.length) {
      setLoading(false);
      return;
    }

    const sourceId = getSourceId();

    // forceRefresh (set by "Enhance Again") bypasses the cache so the LLM
    // call uses the user's latest as-is edits as input rather than returning
    // the previous result.
    if (forceRefresh) {
      useChatStore.getState().setReimaginedProcess(null);
    } else {
      const cached = useChatStore.getState().reimaginedProcess;
      if (cached && cached.sourceId === sourceId) {
        try {
          const transformed = transformResponse(cached.data);
          if (transformed.nodes.length === 0) {
            useChatStore.getState().setReimaginedProcess(null);
          } else {
            setResult(transformed);
            setLoading(false);
            return;
          }
        } catch {
          useChatStore.getState().setReimaginedProcess(null);
        }
      }
    }

    const doFetch = async () => {
      setLoading(true);
      setError(null);
      setPersistenceWarning(false);

      try {
        const payload = {
          id: sourceId,
          name: currentProcess.process_name || 'Unnamed Process',
          version: currentProcess.version || 1,
          nodes: currentProcess.nodes.map((n) => ({
            id: n.id,
            name: n.name || n.label,
            label: n.label || n.name,
            description: n.description || '',
            type: mapTypeToApi(n.type),
            kind: inferKindForApi(n),
            swimlane: n.swimlane || n.department || 'Operations',
            decision_point: n.decision_point,
            conditions: n.conditions,
            position: n.position || { x: 0, y: 0 },
          })),
          edges: currentProcess.edges.map((e) => ({
            id: e.id || `e_${e.source}_${e.target}`,
            source: e.source,
            target: e.target,
            label: e.label || null,
            condition: e.condition || null,
          })),
          ...(conversationId ? { conversation_id: conversationId } : {}),
          domain: useChatStore.getState().selectedDomain,
        };

        const response = await apiFetch<{ structured_output: any }>(
          ENDPOINTS.AGENT_RECOMMENDATION,
          { method: 'POST', body: JSON.stringify(payload), signal: controller.signal },
        );

        if (controller.signal.aborted) return;

        let transformed: ReimaginedData;
        try {
          transformed = transformResponse(response.structured_output);
        } catch {
          setError('Failed to parse the enhanced process. The AI returned unexpected data. Please try again.');
          return;
        }

        if (transformed.nodes.length === 0) {
          setError('The AI returned an empty process map. This sometimes happens on the first attempt. Please try again.');
          return;
        }

        // The backend returns the enhanced map even when it could not persist
        // it to the conversation (e.g. missing/unknown conversation_id). In
        // that case the map is shown but will not survive a reload, so warn.
        if (response.structured_output?._persistence_failed) {
          setPersistenceWarning(true);
        }

        setResult(transformed);
        const store = useChatStore.getState();
        store.setReimaginedProcess({ sourceId, data: response.structured_output });
        store.setHasReimaginedBlueprint(true);
        store.setReimagineTimestamps({
          lastEditedAt: store.lastEditedAt,
          lastReimaginedAt: new Date().toISOString(),
        });
      } catch (err: any) {
        if (err?.name === 'AbortError' || controller.signal.aborted) return;
        const message = err?.details?.detail || err?.message || 'Failed to enhance process';
        setError(typeof message === 'string' ? message : JSON.stringify(message));
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      }
    };

    doFetch();

    return () => controller.abort();
  }, [currentProcess, getSourceId, retryCount, forceRefresh]);

  const handleBack = () => router.push('/planner/chat');

  const handleRetry = () => {
    setError(null);
    setResult(null);
    setReimaginedProcess(null);
    setRetryCount((c) => c + 1);
  };

  const handleExportJson = () => {
    if (!result) return;
    const name = `${result.name || 'enhanced-process'}`;
    const dataStr = JSON.stringify(result, null, 2);
    const blob = new Blob([dataStr], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `${name}.json`;
    link.click();
    URL.revokeObjectURL(url);
  };

  // No process data
  if (!currentProcess || !currentProcess.nodes?.length) {
    return (
      <div className="flex flex-col h-[calc(100vh-56px)] bg-white">
        <Header onBack={handleBack} />
        <div className="flex-1 flex items-center justify-center bg-gray-50">
          <div className="text-center max-w-sm">
            <AlertCircle size={48} className="mx-auto mb-4 text-gray-400" />
            <h2 className="text-xl font-semibold text-gray-700 mb-2">No Process Map Found</h2>
            <p className="text-gray-500 mb-6">
              Generate an AS-IS process map first, then come back to enhance it.
            </p>
            <button
              onClick={handleBack}
              className="px-6 py-2.5 bg-purple-600 text-white rounded-lg hover:bg-purple-700 transition-colors font-medium"
            >
              Go back to Chat
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-[calc(100vh-56px)] bg-white">
      <SaveToast show={showSaveToast} onClose={() => setShowSaveToast(false)} />

      {persistenceWarning && (
        <div className="fixed top-6 right-6 z-[9999] max-w-md">
          <div className="flex items-start gap-3 px-5 py-3 bg-amber-50 border border-amber-300 text-amber-900 rounded-lg shadow-lg">
            <AlertTriangle size={18} className="mt-0.5 flex-shrink-0 text-amber-600" />
            <span className="text-sm font-medium">
              This enhanced map couldn&apos;t be saved to your project and will be
              lost when you reload. Save it now to keep it.
            </span>
            <button
              onClick={() => setPersistenceWarning(false)}
              className="ml-2 p-0.5 hover:bg-amber-100 rounded transition-colors flex-shrink-0"
              aria-label="Dismiss warning"
            >
              <X size={14} />
            </button>
          </div>
        </div>
      )}
      <RenameDialog
        isOpen={showRenameDialog}
        currentTitle={result?.name || currentProcess?.process_name || 'Untitled Process'}
        onConfirm={handleRenameConfirm}
        onCancel={() => setShowRenameDialog(false)}
        isLoading={isSaving}
      />

      {showOrchestratorModal && (
        <OrchestratorExportModal
          status={orchestratorExport.status}
          preview={orchestratorExport.preview}
          error={orchestratorExport.error}
          defaultName={result?.name || 'Reimagined Process'}
          resolutions={orchestratorExport.resolutions}
          onResolveNode={orchestratorExport.resolveNode}
          onConfirm={(name, description, folder) => orchestratorExport.confirmExport(name, description, folder)}
          onRetryPreview={orchestratorExport.runPreview}
          onClose={handleCloseOrchestratorModal}
          onGoToOrchestrator={handleGoToOrchestrator}
        />
      )}

      <Header
        onBack={handleBack}
        processName={result?.name}
        onCompare={() => setShowComparison(true)}
        showComparison={showComparison}
        onHideComparison={() => setShowComparison(false)}
      />

      {loading && <LoadingIndicator />}

      {error && (
        <div className="flex-1 flex items-center justify-center bg-gray-50">
          <div className="text-center max-w-md">
            <AlertCircle size={48} className="mx-auto mb-4 text-red-400" />
            <h2 className="text-xl font-semibold text-gray-700 mb-2">Something went wrong</h2>
            <p className="text-gray-500 mb-6 text-sm">{error}</p>
            <button
              onClick={handleRetry}
              className="inline-flex items-center gap-2 px-6 py-2.5 bg-purple-600 text-white rounded-lg hover:bg-purple-700 transition-colors font-medium"
            >
              <RotateCcw size={16} />
              Try Again
            </button>
          </div>
        </div>
      )}

      {!loading && !error && result && (
        <ErrorBoundary
          fallback={
            <div className="flex-1 flex items-center justify-center bg-gray-50">
              <div className="text-center max-w-md">
                <AlertCircle size={48} className="mx-auto mb-4 text-red-400" />
                <h2 className="text-xl font-semibold text-gray-700 mb-2">Rendering Error</h2>
                <p className="text-gray-500 mb-6 text-sm">
                  The process map could not be displayed. Please try again.
                </p>
                <button
                  onClick={handleRetry}
                  className="inline-flex items-center gap-2 px-6 py-2.5 bg-purple-600 text-white rounded-lg hover:bg-purple-700 transition-colors font-medium"
                >
                  <RotateCcw size={16} />
                  Try Again
                </button>
              </div>
            </div>
          }
        >
          {showComparison && currentProcess ? (
            /* ---- Comparison View ---- */
            <div className="flex-1 flex flex-col overflow-hidden p-6" style={{ backgroundColor: 'rgba(147, 51, 234, 0.15)' }}>
              {/* Process Summary Section */}
              {result.rationale && (
                <div className="mb-4 bg-white border border-gray-200 rounded-lg px-6 py-4 shadow-sm">
                  <h3 className="text-base font-semibold text-gray-800 mb-2 flex items-center gap-2">
                    <Sparkles size={16} className="text-purple-600" />
                    Process Summary
                  </h3>
                  <p className="text-sm text-gray-600 leading-relaxed">
                    {result.rationale}
                  </p>
                </div>
              )}

              {/* Side-by-side panels */}
              <div className="flex-1 grid grid-cols-2 gap-4 min-h-0">
                {/* AS-IS Process (left) */}
                <div className="bg-white border border-gray-200 rounded-lg shadow-sm overflow-hidden flex flex-col">
                  <div className="px-4 py-3 flex items-center justify-between bg-gray-50 border-b border-gray-200">
                    <h3 className="text-sm font-semibold text-gray-700">
                      AS-IS Process
                    </h3>
                  </div>
                  <div className="flex-1 min-h-0">
                    <ReactFlowProvider>
                      <ProcessMapVisualization
                        nodes={currentProcess.nodes as any}
                        edges={currentProcess.edges as any}
                        editable={false}
                        showSwimlanes={true}
                      />
                    </ReactFlowProvider>
                  </div>
                </div>

                {/* Enhanced Process (right) */}
                <div className="border-2 border-purple-400 rounded-lg shadow-md overflow-hidden flex flex-col" style={{ backgroundColor: 'rgba(147, 51, 234, 0.04)' }}>
                  <div className="px-4 py-3 flex items-center justify-between bg-gradient-to-r from-purple-600 via-violet-600 to-indigo-700">
                    <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                      <Sparkles size={14} />
                      Enhanced Process
                    </h3>
                  </div>
                  <div className="flex-1 min-h-0">
                    <ReactFlowProvider>
                      <ProcessMapVisualization
                        nodes={result.nodes as any}
                        edges={result.edges as any}
                        editable={false}
                        showSwimlanes={true}
                        canvasBackground="rgba(147, 51, 234, 0.05)"
                        canvasDotColor="rgba(147, 51, 234, 0.15)"
                      />
                    </ReactFlowProvider>
                  </div>
                </div>
              </div>
            </div>
          ) : (
            /* ---- Standalone Enhanced View ---- */
            <div className="flex-1 flex flex-col overflow-hidden p-6" style={{ backgroundColor: 'rgba(147, 51, 234, 0.15)' }}>
              {/* Process Summary Section */}
              {result.rationale && (
                <div className="mb-4 bg-white border border-gray-200 rounded-lg px-6 py-4 shadow-sm">
                  <h3 className="text-base font-semibold text-gray-800 mb-2 flex items-center gap-2">
                    <Sparkles size={16} className="text-purple-600" />
                    Process Summary
                  </h3>
                  <p className="text-sm text-gray-600 leading-relaxed">
                    {result.rationale}
                  </p>
                </div>
              )}

              {/* Enhanced/Reimagined Process Section */}
              <div className="flex-1 border-2 border-purple-400 rounded-lg shadow-md overflow-hidden flex flex-col" style={{ backgroundColor: 'rgba(147, 51, 234, 0.04)' }}>
                <div className="px-4 py-3 flex items-center justify-between bg-gradient-to-r from-purple-600 via-violet-600 to-indigo-700">
                  <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                    <Sparkles size={14} />
                    Enhanced As-is Process
                  </h3>
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => {/* TODO: Implement edit functionality */}}
                      className="px-3 py-1.5 bg-white text-purple-700 rounded-md hover:bg-gray-100 transition-colors font-medium text-xs shadow-sm"
                    >
                      Edit
                    </button>
                    <button
                      onClick={handleExportJson}
                      className="px-3 py-1.5 bg-white text-purple-700 rounded-md hover:bg-gray-100 transition-colors font-medium text-xs flex items-center gap-1.5 shadow-sm"
                    >
                      <Download size={12} />
                      Export
                    </button>
                    <button
                      onClick={() => {/* TODO: Implement image export */}}
                      className="px-3 py-1.5 bg-white text-purple-700 rounded-md hover:bg-gray-100 transition-colors font-medium text-xs flex items-center gap-1.5 shadow-sm"
                    >
                      <Image size={12} />
                      Image
                    </button>
                    <button
                      onClick={handleSaveClick}
                      className="px-3 py-1.5 bg-white text-purple-700 rounded-md hover:bg-gray-100 transition-colors font-medium text-xs flex items-center gap-1.5 shadow-sm"
                    >
                      <Save size={12} />
                      Save
                    </button>
                    <button
                      onClick={handleExportToOrchestrator}
                      disabled={!conversationId || persistenceWarning}
                      title={!conversationId || persistenceWarning ? 'Save this process to your project before exporting' : undefined}
                      className="px-3 py-1.5 bg-white text-purple-700 rounded-md hover:bg-gray-100 transition-colors font-medium text-xs flex items-center gap-1.5 shadow-sm disabled:opacity-50 disabled:cursor-not-allowed"
                    >
                      <Workflow size={12} />
                      Export to Orchestrator
                    </button>
                  </div>
                </div>
                <div className="flex-1 min-h-0">
                  <ReactFlowProvider>
                    <ProcessMapVisualization
                      nodes={result.nodes as any}
                      edges={result.edges as any}
                      editable={false}
                      showSwimlanes={true}
                      canvasBackground="rgba(147, 51, 234, 0.06)"
                      canvasDotColor="rgba(147, 51, 234, 0.18)"
                    />
                  </ReactFlowProvider>
                </div>
              </div>
            </div>
          )}
        </ErrorBoundary>
      )}
    </div>
  );
}

// =============================================================================
// HEADER COMPONENT
// =============================================================================

function Header({
  onBack,
  processName,
  onCompare,
  showComparison,
  onHideComparison,
}: {
  onBack: () => void;
  processName?: string;
  onCompare?: () => void;
  showComparison?: boolean;
  onHideComparison?: () => void;
}) {
  return (
    <div className="bg-white border-b border-gray-200 px-5 py-3 shrink-0">
      <div className="flex items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <button
            onClick={onBack}
            className="p-1.5 hover:bg-gray-100 rounded-lg transition-colors text-gray-500 hover:text-gray-700"
            aria-label="Go back"
          >
            <ArrowLeft size={18} />
          </button>
          <div>
            <h1 className="text-lg font-bold text-gray-900">
              {showComparison
                ? 'Process Comparison'
                : processName
                  ? `${getDisplayProcessName(processName)}`
                  : 'Enhance Process Map'}
            </h1>
            <p className="text-gray-500 text-xs">
              {showComparison
                ? 'Compare AS-IS and Enhanced processes side-by-side'
                : 'AI-driven process enhancement with agents and tools'}
            </p>
          </div>
        </div>
        {showComparison && onHideComparison ? (
          <button
            onClick={onHideComparison}
            className="px-4 py-2 bg-purple-600 text-white rounded-lg hover:bg-purple-700 transition-colors font-medium text-sm whitespace-nowrap"
          >
            Hide Comparison
          </button>
        ) : (
          onCompare && (
            <button
              onClick={onCompare}
              className="px-4 py-2 bg-white border border-gray-300 text-gray-700 rounded-lg hover:bg-gray-50 transition-colors font-medium text-sm whitespace-nowrap"
            >
              Compare with As-is
            </button>
          )
        )}
      </div>
    </div>
  );
}
