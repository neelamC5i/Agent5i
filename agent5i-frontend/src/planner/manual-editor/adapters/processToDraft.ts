/**
 * Converts existing process data to DraftGraph format for editing.
 * All nodes are marked with origin=LLM and editable=true.
 */

import {
  DraftGraph,
  DraftNode,
  DraftEdge,
  ProcessData,
  ProcessNode,
  ProcessEdge,
} from '@/planner/shared/types/draftGraph';
import { newAuditId } from '@/planner/shared/utils/ids';
import {
  SYNTHETIC_END_ID,
  SYNTHETIC_START_ID,
  SYSTEM_SWIMLANE,
} from '../constants';
import { draftTypeForProcessType } from '../node-registry';

/**
 * Marker placed on `metadata` for START/END nodes that the adapter created
 * because the source ProcessData lacked them. `draftToProcess` strips any
 * node carrying this flag so editor-only scaffolding never reaches the
 * persisted graph.
 */
export const SYNTHETIC_NODE_FLAG = '__synthetic_editor_node__';

function convertNodeToDraft(node: ProcessNode): DraftNode {
  // Legacy data may set `decision_point: true` without `type: 'decision'`;
  // honour that flag, then defer to the registry for everything else.
  const draftType = node.decision_point
    ? 'decision'
    : draftTypeForProcessType(node.type);
  // Only synthetic bookends use the literal 'START'/'END' label. Real nodes
  // with type='end' (BPMN end events, named "Submit Report" etc.) keep their
  // business label so the editor never silently relabels user content.
  const isSyntheticStart = node.id === SYNTHETIC_START_ID;
  const isSyntheticEnd = node.id === SYNTHETIC_END_ID;
  let label: string;
  if (isSyntheticStart) {
    label = 'START';
  } else if (isSyntheticEnd) {
    label = 'END';
  } else {
    label = node.name || node.label || node.id;
  }
  return {
    id: node.id,
    type: draftType,
    label,
    position: node.position || { x: 0, y: 0 },
    origin: 'LLM',
    editable: true,
    description: node.description,
    department: node.department,
    swimlane: node.swimlane || node.department,
    system: node.system,
    sla_minutes: node.sla_minutes,
    kpis: node.kpis,
    metadata: {
      automation_potential: node.automation_potential,
      time_manual: node.time_manual,
      time_automated: node.time_automated,
      compliance: node.compliance,
      conditions: node.conditions,
    },
  };
}

function convertEdgeToDraft(edge: ProcessEdge, index: number): DraftEdge {
  // Prefer the stable edge ID from process data so the read-only visualizer's
  // orthogonal geometry is preserved on round-trip; older data has none.
  const id = edge.id || `edge-${index}`;

  return {
    id,
    source: edge.source,
    target: edge.target,
    label: edge.label,
    origin: 'LLM',
    condition: edge.condition,
    sourceHandle: edge.sourceHandle,
    targetHandle: edge.targetHandle,
  };
}

export function processToDraft(process: ProcessData): DraftGraph {
  const nodes: DraftNode[] = process.nodes.map(convertNodeToDraft);
  
  const hasStartNode = nodes.some(n => n.type === 'trigger' || n.id === SYNTHETIC_START_ID);
  if (!hasStartNode) {
    nodes.unshift({
      id: SYNTHETIC_START_ID,
      type: 'trigger',
      label: 'START',
      position: { x: 0, y: 0 },
      origin: 'RULE_INSERT',
      editable: false,
      swimlane: SYSTEM_SWIMLANE,
      metadata: { [SYNTHETIC_NODE_FLAG]: true },
    });
  }

  const hasEndNode = nodes.some(n => n.type === 'end' || n.id === SYNTHETIC_END_ID);
  if (!hasEndNode) {
    nodes.push({
      id: SYNTHETIC_END_ID,
      type: 'end',
      label: 'END',
      position: { x: 0, y: 0 },
      origin: 'RULE_INSERT',
      editable: false,
      swimlane: SYSTEM_SWIMLANE,
      metadata: { [SYNTHETIC_NODE_FLAG]: true },
    });
  }
  
  let edges: DraftEdge[] = process.edges.map((edge, idx) => 
    convertEdgeToDraft(edge, idx)
  );

  // Auto-injected edge IDs need to be collision-safe: hardcoded slugs would
  // clash on a save -> reload round-trip because draftToProcess preserves
  // them. The `__rule__:` prefix marks them, and we dedupe against the live
  // ID set on every push.
  const usedEdgeIds = new Set<string>(edges.map(e => e.id));
  const ruleEdgeId = (slug: string): string => {
    const base = `__rule__:${slug}`;
    if (!usedEdgeIds.has(base)) {
      usedEdgeIds.add(base);
      return base;
    }
    let n = 2;
    while (usedEdgeIds.has(`${base}#${n}`)) n++;
    const id = `${base}#${n}`;
    usedEdgeIds.add(id);
    return id;
  };

  // Edges may target the placeholder 'end' ID even when the real END node uses
  // a different id; rewrite them so validation lines up.
  const canonicalEndId = process.nodes.find(n => n.type === 'end' || n.id === SYNTHETIC_END_ID)?.id || SYNTHETIC_END_ID;
  edges = edges.map(e => e.target === SYNTHETIC_END_ID && canonicalEndId !== SYNTHETIC_END_ID
    ? { ...e, target: canonicalEndId }
    : e);

  
  if (!hasStartNode && nodes.length > 1) {
    const firstProcessNode = nodes.find(n => n.id !== SYNTHETIC_START_ID && n.id !== SYNTHETIC_END_ID);
    if (firstProcessNode) {
      const hasStartEdge = edges.some(e => e.source === SYNTHETIC_START_ID);
      if (!hasStartEdge) {
        edges.unshift({
          id: ruleEdgeId('start-edge'),
          source: SYNTHETIC_START_ID,
          target: firstProcessNode.id,
          label: '',
          origin: 'RULE_INSERT',
          sourceHandle: 'bottom',
          targetHandle: 'top',
        });
      }
    }
  }
  
  // Mirror the repair the read-only visualizer does: every node without an
  // outgoing edge gets connected to END, and every decision node MUST have
  // both YES and NO branches for BPMN compliance.
  const endNodeId = nodes.find(n => n.type === 'end' || n.id === SYNTHETIC_END_ID)?.id || SYNTHETIC_END_ID;
  const nodesWithOutgoing = new Set(edges.map(e => e.source));
  const processNodeIds = nodes.filter(n => n.id !== SYNTHETIC_START_ID && n.id !== endNodeId).map(n => n.id);

  const orphanNodes = processNodeIds.filter(id => !nodesWithOutgoing.has(id));

  orphanNodes.forEach((nodeId) => {
    const node = nodes.find(n => n.id === nodeId);
    // Decision nodes with conditions own their own branches; skip them.
    if (node && node.type === 'decision' && node.metadata?.conditions) {
      return;
    }

    const hasEndEdge = edges.some(e => e.source === nodeId && e.target === endNodeId);
    if (!hasEndEdge) {
      edges.push({
        id: ruleEdgeId(`end-edge-${nodeId}`),
        source: nodeId,
        target: endNodeId,
        label: '',
        // Treat as LLM since the orphan came from the original process.
        origin: 'LLM',
        sourceHandle: 'bottom',
        targetHandle: 'top',
      });
    }
  });

  const decisionNodeIds = new Set<string>();
  nodes.forEach(node => {
    if (node.type === 'decision') {
      decisionNodeIds.add(node.id);
    }
  });

  decisionNodeIds.forEach(nodeId => {
    const hasYesEdge = edges.some(e =>
      e.source === nodeId && (e.sourceHandle === 'yes' || e.label === 'YES' || e.label === 'yes')
    );
    const hasNoEdge = edges.some(e =>
      e.source === nodeId && (e.sourceHandle === 'no' || e.label === 'NO' || e.label === 'no')
    );

    if (!hasYesEdge) {
      edges.push({
        id: ruleEdgeId(`auto-yes-${nodeId}`),
        source: nodeId,
        target: endNodeId,
        sourceHandle: 'yes',
        targetHandle: 'left',
        label: 'YES',
        origin: 'RULE_INSERT',
      });
    }
    if (!hasNoEdge) {
      edges.push({
        id: ruleEdgeId(`auto-no-${nodeId}`),
        source: nodeId,
        target: endNodeId,
        sourceHandle: 'no',
        targetHandle: 'top',
        label: 'NO',
        origin: 'RULE_INSERT',
      });
    }
  });

  // Fallback for cyclic flows: if END still has no incoming edges, force one
  // from a decision's NO branch (preferred) or the last process node.
  const endHasIncoming = edges.some(e => e.target === endNodeId);
  if (!endHasIncoming) {
    const lastDecision = Array.from(decisionNodeIds).pop();
    const fallbackSource = lastDecision || processNodeIds[processNodeIds.length - 1];
    if (fallbackSource) {
      const isDecision = decisionNodeIds.has(fallbackSource);
      if (isDecision) {
        // Drop the existing NO edge before redirecting it to END.
        const oldNoIdx = edges.findIndex(
          e => e.source === fallbackSource && (e.sourceHandle === 'no' || e.label === 'NO' || e.label === 'no') && e.target !== endNodeId
        );
        if (oldNoIdx !== -1) {
          usedEdgeIds.delete(edges[oldNoIdx].id);
          edges.splice(oldNoIdx, 1);
        }
      }
      edges.push({
        id: ruleEdgeId('fallback-end-edge'),
        source: fallbackSource,
        target: endNodeId,
        sourceHandle: isDecision ? 'no' : 'bottom',
        targetHandle: 'top',
        label: isDecision ? 'NO' : '',
        origin: 'RULE_INSERT',
      });
    }
  }
  
  return {
    nodes,
    edges,
    version: process.version,
    audit_id: newAuditId(),
    locked_by_manual_edit: false,
  };
}
