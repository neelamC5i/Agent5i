"use client";

import { useCallback, useEffect, useRef, useState } from 'react';
import {
  previewOrchestratorExport,
  confirmOrchestratorExport,
  type OrchestratorExportPreview,
  type OrchestratorExportConfirmResponse,
  type CatalogOverride,
} from '@/planner/features/process-map/api/orchestratorExportClient';

export type ExportStatus =
  | 'idle'
  | 'previewing'
  | 'needs-resolution'
  | 'confirming'
  | 'done'
  | 'error';

export function useExportToOrchestrator(conversationId: string | null) {
  const [status, setStatus] = useState<ExportStatus>('idle');
  const [preview, setPreview] = useState<OrchestratorExportPreview | null>(null);
  const [resolutions, setResolutions] = useState<Record<string, CatalogOverride>>({});
  const [confirmResult, setConfirmResult] = useState<OrchestratorExportConfirmResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Tracks whether a resolution was explicitly set by the user so we can
  // distinguish user-driven changes from reset/initial-mount changes.
  const resolutionChangedRef = useRef(false);

  const reset = useCallback(() => {
    resolutionChangedRef.current = false;
    setStatus('idle');
    setPreview(null);
    setResolutions({});
    setConfirmResult(null);
    setError(null);
  }, []);

  const runPreview = useCallback(async () => {
    if (!conversationId) return;
    setStatus('previewing');
    setError(null);
    try {
      const result = await previewOrchestratorExport(conversationId, resolutions);
      setPreview(result);
      setStatus(result.validation.errors.length > 0 ? 'error' : 'needs-resolution');
    } catch (err: any) {
      setError(err?.details?.detail || err?.message || 'Failed to preview export');
      setStatus('error');
    }
  }, [conversationId, resolutions]);

  const resolveNode = useCallback((nodeId: string, override: CatalogOverride | null) => {
    resolutionChangedRef.current = true;
    setResolutions((prev) => {
      const next = { ...prev };
      if (override) {
        next[nodeId] = override;
      } else {
        delete next[nodeId];
      }
      return next;
    });
  }, []);

  // When resolutions change due to user action (not reset), re-run preview so
  // the catalog diff reflects the latest overrides.
  useEffect(() => {
    if (!resolutionChangedRef.current) return;
    resolutionChangedRef.current = false;
    if (status === 'needs-resolution' || status === 'error') {
      runPreview();
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [resolutions]);

  const confirmExport = useCallback(async (name: string, description?: string, folder?: string) => {
    if (!conversationId) return;
    setStatus('confirming');
    setError(null);
    try {
      const result = await confirmOrchestratorExport(conversationId, {
        name,
        description,
        folder,
        catalog_overrides: resolutions,
      });
      setConfirmResult(result);
      setStatus('done');
    } catch (err: any) {
      // Handle duplicate recipe name (409 Conflict) by staying in needs-resolution
      // so user can edit the name and retry
      if (err?.status === 409) {
        setError(err?.details?.error || 'A recipe with this name already exists. Please choose a different name.');
        setStatus('needs-resolution');
      } else {
        setError(err?.details?.detail || err?.message || 'Failed to create the Orchestrator');
        setStatus('error');
      }
    }
  }, [conversationId, resolutions]);

  return {
    status,
    preview,
    resolutions,
    confirmResult,
    error,
    runPreview,
    resolveNode,
    confirmExport,
    reset,
  };
}
