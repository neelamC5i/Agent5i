"use client";

import React, { useCallback, useMemo, useRef } from 'react';
import {
  ReactFlow,
  Background,
  Controls,
  MiniMap,
  Connection,
  BackgroundVariant,
  ConnectionMode,
} from '@xyflow/react';
import type {
  Node,
  OnConnect,
  OnNodesChange,
  OnEdgesChange,
} from '@xyflow/react';

import { useDraftGraphStore, selectDragNodeId } from '../DraftGraphStore';
import { DEFAULT_SWIMLANE, LAYOUT_MODE } from '../constants';
import { isSystemReadOnlyNode } from '../utils/nodeIdentity';
import {
  defaultLabelForPaletteKey,
  draftTypeForPaletteKey,
  editableNodeTypes,
} from '../node-registry';
import { deletableEdgeTypes } from '../edge-types/DeletableEdge';
import { defaultEdgeOptions } from '../edge-types/edgeTheme';
import { canAddEdge } from '../validation/validateDraftGraph';
import { useFlowProjection } from '../hooks/useFlowProjection';
import type { DraftNode } from '@/planner/shared/types/draftGraph';

/**
 * The React Flow canvas and all of its event wiring: nodes/edges change
 * plumbing, drag start/end, palette drop, per-node callback bag, and
 * swimlane derivation. Reads everything else straight from the store.
 */
export const EditorCanvas: React.FC = () => {
  const draftGraph = useDraftGraphStore((s) => s.draftGraph);
  const addNode = useDraftGraphStore((s) => s.addNode);
  const updateNode = useDraftGraphStore((s) => s.updateNode);
  const deleteNode = useDraftGraphStore((s) => s.deleteNode);
  const addDraftEdge = useDraftGraphStore((s) => s.addEdge);
  const deleteDraftEdge = useDraftGraphStore((s) => s.deleteEdge);
  const startDrag = useDraftGraphStore((s) => s.startDrag);
  const endDrag = useDraftGraphStore((s) => s.endDrag);
  const setLayoutMode = useDraftGraphStore((s) => s.setLayoutMode);
  const dragNodeId = useDraftGraphStore(selectDragNodeId);

  const reactFlowWrapper = useRef<HTMLDivElement>(null);
  const reactFlowInstance = useRef<any>(null);

  const handleNodeDelete = useCallback(
    (nodeId: string) => {
      const nodeToDelete = draftGraph?.nodes.find((n) => n.id === nodeId);
      if (nodeToDelete && isSystemReadOnlyNode(nodeToDelete)) {
        console.warn('Cannot delete system-injected Start or End nodes');
        return;
      }
      deleteNode(nodeId);
    },
    [draftGraph, deleteNode],
  );

  const handleNodeUpdate = useCallback(
    (nodeId: string, updates: Partial<DraftNode>) => {
      updateNode(nodeId, updates);
    },
    [updateNode],
  );

  const availableSwimlanes = useMemo<string[]>(() => {
    if (!draftGraph) return [];
    return Array.from(
      new Set(
        draftGraph.nodes
          .map((n) => (n.swimlane || '').trim())
          .filter((s) => s.length > 0),
      ),
    ).sort((a, b) => a.localeCompare(b));
  }, [draftGraph]);

  // Memoised on node ids only - rebuilding callbacks on every label change
  // would invalidate every node's `data` reference and force React Flow to
  // repaint the whole canvas.
  const perNodeCallbacks = useMemo(() => {
    if (!draftGraph) return {};
    const out: Record<
      string,
      { onUpdate: (u: Partial<DraftNode>) => void; onDelete: () => void }
    > = {};
    for (const node of draftGraph.nodes) {
      out[node.id] = {
        onUpdate: (updates: Partial<DraftNode>) => handleNodeUpdate(node.id, updates),
        onDelete: () => handleNodeDelete(node.id),
      };
    }
    return out;
  }, [
    // eslint-disable-next-line react-hooks/exhaustive-deps
    draftGraph?.nodes.map((n) => n.id).join(','),
    handleNodeUpdate,
    handleNodeDelete,
  ]);

  const { flowNodes, flowEdges } = useFlowProjection({
    draftGraph,
    dragNodeId,
    perNodeCallbacks,
    availableSwimlanes,
  });

  const handleNodeDragStop = useCallback(
    (_event: React.MouseEvent, node: Node) => {
      endDrag(node.id, node.position);
      setLayoutMode(LAYOUT_MODE.MANUAL);
    },
    [endDrag, setLayoutMode],
  );

  const handleNodesChange: OnNodesChange = useCallback(
    (changes) => {
      for (const change of changes) {
        if (change.type === 'position' && change.dragging === true) {
          startDrag(change.id);
        }
        if (change.type === 'remove') {
          handleNodeDelete(change.id);
        }
      }
    },
    [startDrag, handleNodeDelete],
  );

  const handleConnect: OnConnect = useCallback(
    (connection: Connection) => {
      if (!draftGraph || !connection.source || !connection.target) return;

      const sourceId = connection.source;
      const targetId = connection.target;

      const validation = canAddEdge(draftGraph, sourceId, targetId);
      if (!validation.canAdd) {
        alert(`Cannot add edge: ${validation.reason}`);
        return;
      }

      const sourceHandle = connection.sourceHandle || undefined;
      const targetHandle = connection.targetHandle || undefined;

      let label = '';
      const sourceNode = draftGraph.nodes.find((n) => n.id === sourceId);
      if (sourceNode?.type === 'decision') {
        label = sourceHandle === 'yes' ? 'YES' : sourceHandle === 'no' ? 'NO' : '';
      }

      addDraftEdge({
        source: sourceId,
        target: targetId,
        sourceHandle,
        targetHandle,
        label,
        origin: 'USER_EDIT',
      });
    },
    [draftGraph, addDraftEdge],
  );

  const handleEdgesChange: OnEdgesChange = useCallback(
    (changes) => {
      for (const change of changes) {
        if (change.type === 'remove') {
          deleteDraftEdge(change.id);
        }
      }
    },
    [deleteDraftEdge],
  );

  const onDrop = useCallback(
    (event: React.DragEvent) => {
      event.preventDefault();

      const nodeType = event.dataTransfer.getData('application/reactflow');
      if (!nodeType || !reactFlowWrapper.current || !reactFlowInstance.current) return;

      const bounds = reactFlowWrapper.current.getBoundingClientRect();
      const position = reactFlowInstance.current.screenToFlowPosition({
        x: event.clientX - bounds.left,
        y: event.clientY - bounds.top,
      });

      addNode({
        type: draftTypeForPaletteKey(nodeType),
        label: defaultLabelForPaletteKey(nodeType),
        position,
        origin: 'USER_EDIT',
        editable: true,
        swimlane: DEFAULT_SWIMLANE,
        metadata: {},
      });
    },
    [addNode],
  );

  const onDragOver = useCallback((event: React.DragEvent) => {
    event.preventDefault();
    event.dataTransfer.dropEffect = 'move';
  }, []);

  return (
    <div className="flex-1" ref={reactFlowWrapper} style={{ position: 'relative' }}>
      <ReactFlow
        nodes={flowNodes}
        edges={flowEdges}
        onNodesChange={handleNodesChange}
        onEdgesChange={handleEdgesChange}
        onConnect={handleConnect}
        onNodeDragStop={handleNodeDragStop}
        onDrop={onDrop}
        onDragOver={onDragOver}
        onInit={(instance) => {
          reactFlowInstance.current = instance;
        }}
        nodeTypes={editableNodeTypes as any}
        edgeTypes={deletableEdgeTypes}
        connectionMode={ConnectionMode.Loose}
        fitView
        fitViewOptions={{ padding: 0.2 }}
        defaultEdgeOptions={defaultEdgeOptions}
        elevateEdgesOnSelect={true}
        elevateNodesOnSelect={false}
      >
        <Background variant={BackgroundVariant.Dots} gap={20} size={1} />
        <Controls />
        <MiniMap nodeStrokeWidth={3} zoomable pannable />
      </ReactFlow>
    </div>
  );
};

export default EditorCanvas;
