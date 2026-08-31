"use client";

import { useCallback, useMemo, useRef, useState } from 'react';
import type { Edge, Node } from '@xyflow/react';
import type {
  DraftEdge,
  DraftGraph,
  DraftNode,
  DraftNodeCallbacks,
  DraftNodeWithCallbacks,
} from '@/planner/shared/types/draftGraph';
import { toFlowEdge } from '../edge-types/edgeTheme';

type PerNodeCallbacks = Record<string, DraftNodeCallbacks>;

const projectNodes = (
  graph: DraftGraph | null,
  shared: DraftNodeCallbacks,
  perNode: PerNodeCallbacks,
): Node<DraftNodeWithCallbacks>[] => {
  if (!graph || graph.nodes.length === 0) return [];
  return graph.nodes.map((node: DraftNode) => ({
    id: node.id,
    type: node.type,
    position: node.position,
    data: { ...node, ...shared, ...(perNode[node.id] ?? {}) },
    draggable: true,
    selectable: true,
  }));
};

const projectEdges = (graph: DraftGraph | null): Edge[] => {
  if (!graph || graph.edges.length === 0) return [];
  return graph.edges.map((edge: DraftEdge) => toFlowEdge(edge));
};

export interface UseFlowProjectionArgs {
  draftGraph: DraftGraph | null;
  dragNodeId: string | null;
  perNodeCallbacks: PerNodeCallbacks;
  availableSwimlanes: string[];
}

export interface UseFlowProjectionReturn {
  flowNodes: Node[];
  flowEdges: Edge[];
  onEditingStart: () => void;
  onEditingEnd: () => void;
}

/**
 * Memoised React-Flow projection.
 *
 * While a node is being dragged or its inline editor is open we return the
 * previous reference and skip projection - the next idle render picks it
 * back up. "Is editing" is held in a ref because flipping React state on
 * every keystroke would defeat the purpose; `editingTick` exists only to
 * force a memo recompute when the flag flips back to false.
 */
export function useFlowProjection({
  draftGraph,
  dragNodeId,
  perNodeCallbacks,
  availableSwimlanes,
}: UseFlowProjectionArgs): UseFlowProjectionReturn {
  const isNodeEditingRef = useRef(false);
  const [editingTick, setEditingTick] = useState(0);

  const onEditingStart = useCallback(() => {
    isNodeEditingRef.current = true;
    setEditingTick((t) => t + 1);
  }, []);
  const onEditingEnd = useCallback(() => {
    isNodeEditingRef.current = false;
    setEditingTick((t) => t + 1);
  }, []);

  const lastFlowNodesRef = useRef<Node[]>([]);
  const lastFlowEdgesRef = useRef<Edge[]>([]);

  const flowNodes = useMemo<Node[]>(() => {
    if (dragNodeId || isNodeEditingRef.current) {
      return lastFlowNodesRef.current;
    }
    const projected = projectNodes(
      draftGraph,
      { availableSwimlanes, onEditingStart, onEditingEnd },
      perNodeCallbacks,
    ) as Node[];
    lastFlowNodesRef.current = projected;
    return projected;
  }, [
    draftGraph,
    dragNodeId,
    availableSwimlanes,
    perNodeCallbacks,
    onEditingStart,
    onEditingEnd,
    editingTick,
  ]);

  const flowEdges = useMemo<Edge[]>(() => {
    if (dragNodeId) return lastFlowEdgesRef.current;
    const projected = projectEdges(draftGraph);
    lastFlowEdgesRef.current = projected;
    return projected;
  }, [draftGraph, dragNodeId]);

  return { flowNodes, flowEdges, onEditingStart, onEditingEnd };
}
