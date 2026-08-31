"use client";

import { apiFetch } from '@/planner/api/apiClient';
import { ENDPOINTS } from '@/planner/api/endpoints';

export interface ExportIssue {
  code: string;
  message: string;
  node_id: string | null;
  edge_id?: string | null;
}

export interface CatalogMatchedNode {
  node_id: string;
  matched_name: string;
  matched_kind: string;
}

export interface CatalogUnmatchedNode {
  node_id: string;
  node_name: string;
  reason: 'no_catalog_match' | 'not_agent_or_tool_intent';
  blocking: boolean;
}

export interface DecisionNodeMapped {
  node_id: string;
  node_name: string;
  branches: string[];
  strategy: string;
}

export interface LoopNodeMapped {
  node_id: string;
  node_name: string;
  loops_back_to: string;
  strategy: string;
}

export interface CatalogOverride {
  kind: string;
  name: string;
}

export interface OrchestratorExportPreview {
  conversation_id: string;
  validation: {
    is_valid: boolean;
    errors: ExportIssue[];
    warnings: ExportIssue[];
  };
  catalog_diff: {
    matched: CatalogMatchedNode[];
    unmatched: CatalogUnmatchedNode[];
  };
  decision_nodes_mapped: DecisionNodeMapped[];
  loop_nodes_mapped: LoopNodeMapped[];
  preview_workflow: { nodes: unknown[]; edges: unknown[] };
  can_confirm: boolean;
  blocking_reasons: string[];
}

export interface OrchestratorExportConfirmPayload {
  name: string;
  description?: string;
  folder?: string | null;
  catalog_overrides?: Record<string, CatalogOverride>;
}

export interface OrchestratorExportConfirmResponse {
  recipe_id: number;
  recipe_name: string;
  conversation_id: string;
  warnings: ExportIssue[];
  decision_nodes_mapped: DecisionNodeMapped[];
  loop_nodes_mapped: LoopNodeMapped[];
  created_at: string;
}

export async function previewOrchestratorExport(
  conversationId: string,
  catalogOverrides?: Record<string, CatalogOverride>,
): Promise<OrchestratorExportPreview> {
  return apiFetch<OrchestratorExportPreview>(
    ENDPOINTS.EXPORT_TO_ORCHESTRATOR_PREVIEW(conversationId),
    {
      method: 'POST',
      body: JSON.stringify({ catalog_overrides: catalogOverrides || {} }),
    },
  );
}

export async function confirmOrchestratorExport(
  conversationId: string,
  payload: OrchestratorExportConfirmPayload,
): Promise<OrchestratorExportConfirmResponse> {
  return apiFetch<OrchestratorExportConfirmResponse>(
    ENDPOINTS.EXPORT_TO_ORCHESTRATOR_CONFIRM(conversationId),
    {
      method: 'POST',
      body: JSON.stringify(payload),
    },
  );
}
