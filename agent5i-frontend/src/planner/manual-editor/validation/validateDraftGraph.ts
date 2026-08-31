/**
 * DraftGraph validation. Runs before save to surface structural problems.
 *
 * Rules enforced:
 *   1. Every non-start node MUST have an incoming edge.
 *   2. Every non-end node MUST have an outgoing edge.
 *   3. No floating chains (orphan source nodes).
 *   4. Start nodes must have an outgoing edge.
 *   5. End nodes must have an incoming edge.
 *   6. Decision nodes should have at least 2 outgoing branches (warning).
 *
 * Annotations are documentation and intentionally have no edges.
 */

import { DraftGraph, ValidationResult, ValidationIssue } from '@/planner/shared/types/draftGraph';

/**
 * Recently-edited nodes are treated as work-in-progress: structural
 * problems surface as warnings instead of save-blocking errors for this
 * grace window, then escalate to errors.
 */
const ORPHAN_GRACE_MS = 30_000;

export function validateDraftGraph(graph: DraftGraph): ValidationResult {
  const issues: ValidationIssue[] = [];
  
  if (graph.nodes.length === 0) {
    issues.push({
      type: 'error',
      message: 'Graph must have at least one node',
    });
    return { valid: false, issues };
  }
  
  const nodeIds = new Set<string>();
  for (const node of graph.nodes) {
    if (nodeIds.has(node.id)) {
      issues.push({
        type: 'error',
        node_id: node.id,
        message: `Duplicate node ID: ${node.id}`,
      });
    }
    nodeIds.add(node.id);
  }
  
  const edgeIds = new Set<string>();
  for (const edge of graph.edges) {
    if (edgeIds.has(edge.id)) {
      issues.push({
        type: 'error',
        edge_id: edge.id,
        message: `Duplicate edge ID: ${edge.id}`,
      });
    }
    edgeIds.add(edge.id);
  }
  
  for (const edge of graph.edges) {
    if (!nodeIds.has(edge.source)) {
      issues.push({
        type: 'error',
        edge_id: edge.id,
        message: `Edge references non-existent source node: ${edge.source}`,
      });
    }
    if (!nodeIds.has(edge.target)) {
      issues.push({
        type: 'error',
        edge_id: edge.id,
        message: `Edge references non-existent target node: ${edge.target}`,
      });
    }
  }
  
  const nodesWithEdges = new Set<string>();
  graph.edges.forEach(edge => {
    nodesWithEdges.add(edge.source);
    nodesWithEdges.add(edge.target);
  });

  const nowOuter = Date.now();

  for (const node of graph.nodes) {
    if (node.type === 'trigger' || node.type === 'end') continue;
    // Annotations carry no edges by design.
    if (node.type === 'annotation') continue;

    if (!nodesWithEdges.has(node.id)) {
      const t = node.edited_at ? Date.parse(node.edited_at) : NaN;
      const inGrace =
        Number.isFinite(t) && nowOuter - t < ORPHAN_GRACE_MS;
      issues.push({
        type: inGrace ? 'warning' : 'error',
        node_id: node.id,
        message: `Node "${node.label}" has no connections`,
      });
    }
  }
  
  for (const node of graph.nodes) {
    if (!node.label || node.label.trim() === '') {
      issues.push({
        type: 'error',
        node_id: node.id,
        message: 'Node has no label',
      });
    }
  }
  
  for (const node of graph.nodes) {
    if (node.type === 'decision') {
      const outgoingEdges = graph.edges.filter(e => e.source === node.id);
      if (outgoingEdges.length < 2) {
        // Warning, not error: the BPMN "two branches" rule is best-practice,
        // not data integrity. The user is often mid-edit (YES added, NO
        // pending) and blocking save here is a major UX regression.
        issues.push({
          type: 'warning',
          node_id: node.id,
          message: `Decision node "${node.label}" should have at least 2 outgoing branches`,
        });
      }
    }
  }

  const incomingEdgeMap = new Map<string, number>();
  const outgoingEdgeMap = new Map<string, number>();

  graph.edges.forEach(edge => {
    outgoingEdgeMap.set(edge.source, (outgoingEdgeMap.get(edge.source) || 0) + 1);
    incomingEdgeMap.set(edge.target, (incomingEdgeMap.get(edge.target) || 0) + 1);
  });

  const now = Date.now();
  const isWithinGrace = (node: { edited_at?: string }): boolean => {
    if (!node.edited_at) return false;
    const t = Date.parse(node.edited_at);
    return Number.isFinite(t) && now - t < ORPHAN_GRACE_MS;
  };

  for (const node of graph.nodes) {
    const hasIncoming = (incomingEdgeMap.get(node.id) || 0) > 0;
    const hasOutgoing = (outgoingEdgeMap.get(node.id) || 0) > 0;
    const isStartNode = node.type === 'trigger';
    const isEndNode = node.type === 'end';
    if (node.type === 'annotation') continue;

    const grace = isWithinGrace(node);

    if (hasOutgoing && !hasIncoming && !isStartNode) {
      issues.push({
        type: grace ? 'warning' : 'error',
        node_id: node.id,
        message: `Orphan source node "${node.label}" has outgoing edges but no incoming edges. Every non-start node must have at least one incoming edge.`,
      });
    }

    if (hasIncoming && !hasOutgoing && !isEndNode) {
      issues.push({
        type: grace ? 'warning' : 'error',
        node_id: node.id,
        message: `Dead-end node "${node.label}" has incoming edges but no outgoing edges. Every non-end node must have at least one outgoing edge.`,
      });
    }

    if (isStartNode && !hasOutgoing) {
      issues.push({
        type: 'error',
        node_id: node.id,
        message: `Start node "${node.label}" must have at least one outgoing edge.`,
      });
    }

    if (isEndNode && !hasIncoming) {
      issues.push({
        type: 'error',
        node_id: node.id,
        message: `End node "${node.label}" must have at least one incoming edge.`,
      });
    }
  }
  
  const circularPaths = detectCircularPaths(graph);
  if (circularPaths.length > 0) {
    issues.push({
      type: 'info',
      message: `Found ${circularPaths.length} circular path(s) in the graph`,
    });
  }
  
  const startNodes = graph.nodes.filter(n => n.type === 'trigger');
  if (startNodes.length > 1) {
    issues.push({
      type: 'warning',
      message: `Found ${startNodes.length} start nodes. Consider having only one start point.`,
    });
  }
  
  const endNodes = graph.nodes.filter(n => n.type === 'end');
  if (endNodes.length > 1) {
    issues.push({
      type: 'info',
      message: `Found ${endNodes.length} end nodes. This is allowed but consider if all paths are intentional.`,
    });
  }
  
  const hasErrors = issues.some(i => i.type === 'error');
  
  return {
    valid: !hasErrors,
    issues,
  };
}

function detectCircularPaths(graph: DraftGraph): string[][] {
  const adjacency = new Map<string, string[]>();
  
  graph.edges.forEach(edge => {
    if (!adjacency.has(edge.source)) {
      adjacency.set(edge.source, []);
    }
    adjacency.get(edge.source)!.push(edge.target);
  });
  
  const visited = new Set<string>();
  const recursionStack = new Set<string>();
  const cycles: string[][] = [];
  
  function dfs(node: string, path: string[]): void {
    visited.add(node);
    recursionStack.add(node);
    path.push(node);
    
    const neighbors = adjacency.get(node) || [];
    for (const neighbor of neighbors) {
      if (!visited.has(neighbor)) {
        dfs(neighbor, [...path]);
      } else if (recursionStack.has(neighbor)) {
        const cycleStart = path.indexOf(neighbor);
        if (cycleStart !== -1) {
          cycles.push(path.slice(cycleStart));
        }
      }
    }
    
    recursionStack.delete(node);
  }
  
  for (const node of graph.nodes) {
    if (!visited.has(node.id)) {
      dfs(node.id, []);
    }
  }
  
  return cycles;
}

export function canAddEdge(
  graph: DraftGraph,
  sourceId: string,
  targetId: string
): { canAdd: boolean; reason?: string } {
  const sourceExists = graph.nodes.some(n => n.id === sourceId);
  const targetExists = graph.nodes.some(n => n.id === targetId);
  
  if (!sourceExists) {
    return { canAdd: false, reason: 'Source node does not exist' };
  }
  if (!targetExists) {
    return { canAdd: false, reason: 'Target node does not exist' };
  }
  
  const edgeExists = graph.edges.some(
    e => e.source === sourceId && e.target === targetId
  );
  if (edgeExists) {
    return { canAdd: false, reason: 'Edge already exists' };
  }
  
  if (sourceId === targetId) {
    return { canAdd: false, reason: 'Cannot create self-loop' };
  }
  
  return { canAdd: true };
}

// Note: `autoFixIssues` was removed because the previous implementation
// silently dropped edges. Any future auto-fix must be opt-in and preview
// the change before applying.
