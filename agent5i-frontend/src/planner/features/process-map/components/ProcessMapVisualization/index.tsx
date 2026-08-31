"use client";

import React, { useEffect, useState, useMemo } from 'react';
import {
  ReactFlow,
  Controls,
  Background,
  useNodesState,
  useEdgesState,
  MarkerType,
  BackgroundVariant,
} from '@xyflow/react';
import type { Node, Edge, EdgeTypes } from '@xyflow/react';
import '@xyflow/react/dist/style.css';

import type { ProcessMapVisualizationProps } from './types';
import { nodeTypes } from './NodeRenderer';
import { edgeVisibilityStyles, detectEdgeType, validateAndRepairDecisionEdges } from './EdgeRenderer';
import { getSwimLaneColor, getNodeDimensions, getDagreLayoutedElements } from './SwimlaneLayout';
import { SYNTHETIC_END_ID, SYNTHETIC_START_ID } from '@/planner/shared/constants/synthetic';

const edgeTypes: EdgeTypes = {};

export const ProcessMapVisualization: React.FC<ProcessMapVisualizationProps> = ({
  nodes: processNodes,
  edges: processEdges,
  onNodeUpdate,
  onNodeDelete,
  onNodeAdd,
  editable = false,
  showSwimlanes = true,
  onLayoutComplete,
  canvasBackground,
  canvasDotColor,
}) => {
  const [nodes, setNodes, onNodesChange] = useNodesState<Node>([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>([]);
  const [swimlaneRects, setSwimlaneRects] = useState<any[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  const swimlanes = useMemo(() => {
    const lanes = new Set<string>();
    processNodes.forEach(node => { if (node.swimlane) lanes.add(node.swimlane); });
    lanes.add('System');
    return Array.from(lanes);
  }, [processNodes]);

  const decisionNodeIds = useMemo(() => {
    const ids = new Set<string>();
    processNodes.forEach(node => {
      if (node.decision_point || node.type === 'decision') ids.add(node.id);
    });
    return ids;
  }, [processNodes]);

  useEffect(() => {
    const buildGraph = () => {
      if (!processNodes || processNodes.length === 0) { setIsLoading(false); return; }
      setIsLoading(true);

      const hasStartInNodes = processNodes.some(n => n.type === 'start');
      const startNode: Node | null = hasStartInNodes ? null : {
        id: SYNTHETIC_START_ID, type: 'startNode',
        data: { label: 'Start', swimlane: 'System' }, position: { x: 0, y: 0 },
      };

      const flowNodes: Node[] = processNodes.map((node) => {
        const isDecision = node.decision_point || node.type === 'decision';
        const isEnd = node.type === 'end';
        const isStart = node.type === 'start';
        return {
          id: node.id,
          type: isStart ? 'startNode' : isDecision ? 'decisionNode' : isEnd ? 'endNode' : 'taskNode',
          data: {
            label: node.name || node.label || node.id,
            description: node.description,
            swimlane: node.swimlane || 'Default',
            editable,
            onUpdate: onNodeUpdate ? (updates: any) => onNodeUpdate(node.id, updates) : undefined,
            onDelete: onNodeDelete ? () => onNodeDelete(node.id) : undefined,
            onAdd: onNodeAdd ? () => onNodeAdd(node.id) : undefined,
          },
          position: node.position && (node.position.x !== 0 || node.position.y !== 0)
            ? { x: node.position.x, y: node.position.y }
            : { x: 0, y: 0 },
        };
      });

      const hasEndInNodes = processNodes.some(n => n.type === 'end');
      const endNode: Node | null = hasEndInNodes ? null : {
        id: SYNTHETIC_END_ID, type: 'endNode',
        data: { label: 'End', swimlane: 'System' }, position: { x: 0, y: 0 },
      };

      const flowEdges: Edge[] = [];
      const edgesFromDecision = new Map<string, number>();

      // Topology-based root detection — nodes with no incoming edges. Array
      // order is unreliable for graphs produced by LLM merge or VLM extraction.
      if (startNode && processNodes.length > 0) {
        const nodesWithIncoming = new Set(processEdges.map(e => e.target));
        let roots = processNodes
          .filter(n => !nodesWithIncoming.has(n.id))
          .map(n => n.id);
        if (roots.length === 0) {
          roots = [processNodes[0].id];
        }
        roots.forEach((rootId, rIdx) => {
          flowEdges.push({
            id: `start-edge-${rIdx}`, source: SYNTHETIC_START_ID, target: rootId,
            sourceHandle: 'right', targetHandle: 'left', type: 'smoothstep', animated: true,
            style: { stroke: '#16a34a', strokeWidth: 3 },
            markerEnd: { type: MarkerType.ArrowClosed, color: '#16a34a', width: 12, height: 12 },
          });
        });
      }

      processEdges.forEach((edge, idx) => {
        const { isYes, isNo } = detectEdgeType(edge.label, edge.condition);
        const isFromDecision = decisionNodeIds.has(edge.source);

        let edgeColor = '#64748b';
        let edgeLabel: string | undefined = edge.label;
        let sourceHandle: string | undefined;
        let targetHandle: string | undefined = 'left';
        let isAnimated = false;

        if (isFromDecision) {
          const existingCount = edgesFromDecision.get(edge.source) || 0;
          edgesFromDecision.set(edge.source, existingCount + 1);

          if (isYes) {
            edgeColor = '#16a34a'; edgeLabel = 'YES'; sourceHandle = 'yes'; targetHandle = 'left'; isAnimated = true;
          } else if (isNo) {
            edgeColor = '#dc2626'; edgeLabel = 'NO'; sourceHandle = 'no'; targetHandle = 'top'; isAnimated = true;
          } else if (existingCount === 0) {
            edgeColor = '#16a34a'; edgeLabel = 'YES'; sourceHandle = 'yes'; targetHandle = 'left'; isAnimated = true;
          } else {
            edgeColor = '#dc2626'; edgeLabel = 'NO'; sourceHandle = 'no'; targetHandle = 'top'; isAnimated = true;
          }
        } else {
          sourceHandle = 'right'; targetHandle = 'left'; isAnimated = true;
        }

        flowEdges.push({
          id: `edge-${idx}`, source: edge.source, target: edge.target,
          sourceHandle, targetHandle, label: edgeLabel, type: 'smoothstep', animated: isAnimated,
          style: { stroke: edgeColor, strokeWidth: 2 },
          markerEnd: { type: MarkerType.ArrowClosed, color: edgeColor },
          labelStyle: edgeLabel ? { fill: edgeColor, fontWeight: 600, fontSize: 11 } : undefined,
          labelBgStyle: edgeLabel ? { fill: '#fff', fillOpacity: 0.9 } : undefined,
        });
      });

      // Deduplicate edges. Key includes label so that distinct conditional
      // transitions between the same pair of nodes (e.g. yes/no on a decision)
      // both survive.
      const seenEdgePairs = new Set<string>();
      const dedupedEdges: Edge[] = [];
      for (const edge of flowEdges) {
        const label = typeof edge.label === 'string' ? edge.label : '';
        const key = `${edge.source}::${edge.target}::${label}`;
        if (!seenEdgePairs.has(key)) { seenEdgePairs.add(key); dedupedEdges.push(edge); }
      }
      flowEdges.length = 0;
      flowEdges.push(...dedupedEdges);

      // Auto-connect terminal nodes to END
      const autoConnectEndId = endNode ? SYNTHETIC_END_ID : processNodes.find(n => n.type === 'end')?.id;
      if (autoConnectEndId) {
        const nodesWithOutgoing = new Set(processEdges.map(e => e.source));
        const endPoints = processNodes.filter(n => {
          if (nodesWithOutgoing.has(n.id)) return false;
          if (n.type === 'end' || n.id === autoConnectEndId) return false;
          if ((n.decision_point || n.type === 'decision') && n.conditions) return false;
          return true;
        });
        endPoints.forEach((node, idx) => {
          flowEdges.push({
            id: `end-edge-${idx}`, source: node.id, target: autoConnectEndId,
            sourceHandle: 'right', targetHandle: 'left', type: 'smoothstep', animated: true,
            style: { stroke: '#dc2626', strokeWidth: 2 },
            markerEnd: { type: MarkerType.ArrowClosed, color: '#dc2626' },
          });
        });
      }

      // Validate decision edges
      const endNodeIdForValidation = endNode ? SYNTHETIC_END_ID : (processNodes.find(n => n.type === 'end')?.id || SYNTHETIC_END_ID);
      flowEdges.push(...validateAndRepairDecisionEdges(decisionNodeIds, flowEdges, endNodeIdForValidation));

      // Fallback: ensure End has incoming edges
      const endId = endNode ? SYNTHETIC_END_ID : endNodeIdForValidation;
      if (!flowEdges.some(e => e.target === endId)) {
        const lastDecision = Array.from(decisionNodeIds).pop();
        const fallbackSource = lastDecision || processNodes[processNodes.length - 1]?.id;
        if (fallbackSource) {
          const isDecision = decisionNodeIds.has(fallbackSource);
          if (isDecision) {
            const oldNoIdx = flowEdges.findIndex(e => e.source === fallbackSource && (e.sourceHandle === 'no' || e.label === 'NO') && e.target !== endId);
            if (oldNoIdx !== -1) flowEdges.splice(oldNoIdx, 1);
          }
          flowEdges.push({
            id: 'fallback-end-edge', source: fallbackSource, target: endId,
            sourceHandle: isDecision ? 'no' : 'right', targetHandle: isDecision ? 'top' : 'left',
            label: isDecision ? 'NO' : undefined, type: 'smoothstep', animated: true,
            style: { stroke: '#dc2626', strokeWidth: 2 },
            markerEnd: { type: MarkerType.ArrowClosed, color: '#dc2626' },
            labelStyle: isDecision ? { fill: '#dc2626', fontWeight: 700, fontSize: 12 } : undefined,
            labelBgStyle: isDecision ? { fill: '#fff', fillOpacity: 0.98 } : undefined,
          });
        }
      }

      const allNodes = [...(startNode ? [startNode] : []), ...flowNodes, ...(endNode ? [endNode] : [])];
      const hasValidSavedPositions = allNodes.some(n => n.position && (n.position.x !== 0 || n.position.y !== 0));

      let finalNodes: Node[];
      let finalEdges: Edge[];
      let rects: any[] = [];

      if (hasValidSavedPositions) {
        finalNodes = allNodes;
        finalEdges = flowEdges;
        let gMinX = Infinity, gMaxX = -Infinity, gMinY = Infinity, gMaxY = -Infinity;
        finalNodes.forEach(node => {
          const { width, height } = getNodeDimensions(node.type || 'taskNode');
          gMinX = Math.min(gMinX, node.position.x); gMaxX = Math.max(gMaxX, node.position.x + width);
          gMinY = Math.min(gMinY, node.position.y); gMaxY = Math.max(gMaxY, node.position.y + height);
        });
        gMinX = Math.max(0, gMinX - 40); gMaxX += 40; gMinY = Math.max(0, gMinY - 40); gMaxY += 40;
        const slHeight = 180;
        swimlanes.forEach((lane, idx) => {
          rects.push({
            id: `swimlane-${idx}`, name: lane, x: gMinX, y: idx * slHeight,
            width: gMaxX - gMinX, height: slHeight, color: getSwimLaneColor(lane),
          });
        });
      } else {
        const result = getDagreLayoutedElements(allNodes, flowEdges, swimlanes, 'LR');
        finalNodes = result.nodes; finalEdges = result.edges; rects = result.swimlaneRects;
      }

      setNodes(finalNodes);
      setEdges(finalEdges);
      setSwimlaneRects(rects);
      setIsLoading(false);

      if (onLayoutComplete) {
        onLayoutComplete({
          nodes: finalNodes.map((n: Node) => ({ id: n.id, position: n.position })),
          edges: finalEdges.map((e: Edge) => ({
            id: e.id, source: e.source, target: e.target,
            sourceHandle: e.sourceHandle || undefined, targetHandle: e.targetHandle || undefined,
            label: typeof e.label === 'string' ? e.label : undefined,
          })),
        });
      }
    };

    buildGraph();
  }, [processNodes, processEdges, swimlanes, decisionNodeIds, editable, onNodeUpdate, onNodeDelete, onNodeAdd]);

  if (isLoading) {
    return (
      <div className="w-full h-full flex items-center justify-center bg-gray-50">
        <div className="text-center">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600 mx-auto mb-4"></div>
          <p className="text-gray-600">Generating process map...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="w-full h-full relative" style={{ backgroundColor: canvasBackground || '#ffffff' }}>
      <style>{edgeVisibilityStyles}</style>

      <div className="absolute top-4 left-4 z-10 bg-white rounded-lg shadow-lg p-3 text-xs">
        <div className="font-bold mb-2 text-gray-700">BPMN Legend</div>
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <div className="w-6 h-3 rounded-full bg-green-100 border-2 border-green-600"></div>
            <span>Start / End</span>
          </div>
          <div className="flex items-center gap-2">
            <div className="w-4 h-4 bg-amber-100 border-2 border-amber-500 transform rotate-45"></div>
            <span>Decision</span>
          </div>
          <div className="flex items-center gap-2">
            <div className="w-6 h-4 bg-gray-100 border-2 border-gray-400 rounded"></div>
            <span>Task</span>
          </div>
          <div className="flex items-center gap-2 mt-2 pt-2 border-t border-gray-200">
            <div className="w-6 h-0.5" style={{ backgroundImage: 'repeating-linear-gradient(90deg, #16a34a 0px, #16a34a 3px, transparent 3px, transparent 6px)' }}></div>
            <span className="text-green-600">YES path</span>
          </div>
          <div className="flex items-center gap-2">
            <div className="w-6 h-0.5" style={{ backgroundImage: 'repeating-linear-gradient(90deg, #dc2626 0px, #dc2626 3px, transparent 3px, transparent 6px)' }}></div>
            <span className="text-red-600">NO path</span>
          </div>
          <div className="flex items-center gap-2">
            <div className="w-6 h-0.5" style={{ backgroundImage: 'repeating-linear-gradient(90deg, #64748b 0px, #64748b 3px, transparent 3px, transparent 6px)' }}></div>
            <span className="text-gray-600">Default path</span>
          </div>
        </div>
      </div>

      {showSwimlanes && swimlaneRects.length > 0 && (
        <div className="absolute top-4 right-4 z-10 bg-white rounded-lg shadow-lg p-3 text-xs max-h-64 overflow-y-auto">
          <div className="font-bold mb-2 text-gray-700">Departments</div>
          <div className="space-y-1">
            {swimlanes.map(lane => {
              if (lane === 'System') return null;
              const color = getSwimLaneColor(lane);
              return (
                <div key={lane} className="flex items-center gap-2">
                  <div className="w-4 h-4 rounded" style={{ background: color.bg, border: `2px solid ${color.border}` }}></div>
                  <span style={{ color: color.text }}>{lane}</span>
                </div>
              );
            })}
          </div>
        </div>
      )}

      <ReactFlow
        nodes={nodes} edges={edges}
        onNodesChange={onNodesChange} onEdgesChange={onEdgesChange}
        nodeTypes={nodeTypes} edgeTypes={edgeTypes}
        fitView fitViewOptions={{ padding: 0.3 }}
        attributionPosition="bottom-right"
        minZoom={0.1} maxZoom={2}
        defaultEdgeOptions={{ type: 'orthogonal', animated: false }}
        nodesDraggable={false} nodesConnectable={false} elementsSelectable={true}
      >
        <Background variant={BackgroundVariant.Dots} gap={20} size={1} color={canvasDotColor || '#e5e7eb'} />
        <Controls />
      </ReactFlow>
    </div>
  );
};

export default ProcessMapVisualization;
