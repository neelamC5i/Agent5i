/**
 * Converts DraftGraph back to process format for persistence and preserves
 * origin metadata for the audit trail.
 */

import {
  DraftGraph,
  DraftNode,
  DraftEdge,
  ProcessNode,
  ProcessEdge,
} from '@/planner/shared/types/draftGraph';
import { isSyntheticNode } from '../utils/nodeIdentity';
import { processTypeForDraftType } from '../node-registry';

function convertDraftToNode(node: DraftNode): ProcessNode {
  // Keep `department` and `swimlane` symmetric so RBAC consumers (which read
  // `department`) and visual consumers (which read `swimlane`) never disagree
  // for nodes the user has tagged via the in-editor Department dropdown.
  const department = node.department ?? node.swimlane;
  const swimlane = node.swimlane ?? node.department;

  return {
    id: node.id,
    name: node.label,
    label: node.label,
    description: node.description,
    type: processTypeForDraftType(node.type),
    swimlane,
    department,
    system: node.system,
    sla_minutes: node.sla_minutes,
    kpis: node.kpis,
    decision_point: node.type === 'decision',
    automation_potential: node.metadata?.automation_potential,
    time_manual: node.metadata?.time_manual,
    time_automated: node.metadata?.time_automated,
    compliance: node.metadata?.compliance,
    conditions: node.metadata?.conditions,
    position: node.position,
  };
}

function convertDraftToEdge(edge: DraftEdge): ProcessEdge {
  return {
    source: edge.source,
    target: edge.target,
    label: edge.label,
    condition: edge.condition,
    sourceHandle: edge.sourceHandle,
    targetHandle: edge.targetHandle,
  };
}

export function draftToProcess(draft: DraftGraph): {
  nodes: ProcessNode[];
  edges: ProcessEdge[];
} {
  // Strip synthetic START/END that the editor injected for visual scaffolding;
  // persisting them would corrupt the AI baseline.
  const realNodes = draft.nodes.filter((n) => !isSyntheticNode(n));
  const syntheticIds = new Set(
    draft.nodes.filter(isSyntheticNode).map((n) => n.id),
  );

  const nodes: ProcessNode[] = realNodes.map(convertDraftToNode);
  const edges: ProcessEdge[] = draft.edges
    .filter((e) => !syntheticIds.has(e.source) && !syntheticIds.has(e.target))
    .map(convertDraftToEdge);

  return { nodes, edges };
}

export function extractEditMetadata(draft: DraftGraph) {
  // Mirror draftToProcess(): synthetic START/END (and edges that touch them)
  // are stripped before persistence, so audit counts must exclude them too.
  const syntheticIds = new Set(
    draft.nodes.filter(isSyntheticNode).map((n) => n.id),
  );
  const persistedNodes = draft.nodes.filter((n) => !syntheticIds.has(n.id));
  const persistedEdges = draft.edges.filter(
    (e) => !syntheticIds.has(e.source) && !syntheticIds.has(e.target),
  );

  const userEditedNodes = persistedNodes.filter(n => n.origin === 'USER_EDIT');
  const userEditedEdges = persistedEdges.filter(e => e.origin === 'USER_EDIT');
  // `UpdateNodeCommand` sets `previous_origin` but never flips `origin`, so a
  // `previous_origin !== origin` check always counted zero. `edited_at` is the
  // real "user has touched this LLM node" signal.
  const modifiedNodes = persistedNodes.filter(
    (n) => n.origin === 'LLM' && Boolean(n.edited_at),
  );

  return {
    total_nodes: persistedNodes.length,
    total_edges: persistedEdges.length,
    user_created_nodes: userEditedNodes.length,
    user_created_edges: userEditedEdges.length,
    modified_nodes: modifiedNodes.length,
    has_manual_edits:
      userEditedNodes.length > 0 ||
      userEditedEdges.length > 0 ||
      modifiedNodes.length > 0,
    edit_summary: {
      llm_nodes: persistedNodes.filter(n => n.origin === 'LLM').length,
      user_nodes: userEditedNodes.length,
      rule_nodes: persistedNodes.filter(n => n.origin === 'RULE_INSERT').length,
    },
  };
}
