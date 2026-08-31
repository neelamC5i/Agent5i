"use client";

import type { Edge } from '@xyflow/react';
import { MarkerType } from '@xyflow/react';

export const edgeVisibilityStyles = `
  .react-flow__edges {
    z-index: 1 !important;
  }
  .react-flow__nodes {
    z-index: 10 !important;
  }
  .react-flow__edgelabel-renderer {
    z-index: 15 !important;
  }
  .react-flow__edge-path {
    stroke-width: 2px;
  }
  .react-flow__edge {
    pointer-events: all;
  }
  .react-flow__edge.animated .react-flow__edge-path {
    stroke-dasharray: 5 5;
    animation: dashdraw 0.5s linear infinite;
  }
  @keyframes dashdraw {
    from { stroke-dashoffset: 10; }
    to { stroke-dashoffset: 0; }
  }
  .react-flow__edge.animated[data-edge-type="yes"] .react-flow__edge-path,
  .react-flow__edge.animated .react-flow__edge-path[style*="rgb(22, 163, 74)"],
  .react-flow__edge.animated .react-flow__edge-path[style*="#16a34a"] {
    stroke: #16a34a !important;
  }
  .react-flow__edge.animated[data-edge-type="no"] .react-flow__edge-path,
  .react-flow__edge.animated .react-flow__edge-path[style*="rgb(220, 38, 38)"],
  .react-flow__edge.animated .react-flow__edge-path[style*="#dc2626"] {
    stroke: #dc2626 !important;
  }
  .react-flow__edge.animated[data-edge-type="default"] .react-flow__edge-path,
  .react-flow__edge.animated .react-flow__edge-path[style*="rgb(100, 116, 139)"],
  .react-flow__edge.animated .react-flow__edge-path[style*="#64748b"] {
    stroke: #64748b !important;
  }
`;

export const detectEdgeType = (label?: string, condition?: string): { isYes: boolean; isNo: boolean } => {
  const labelLower = (label || '').toLowerCase().trim();
  const conditionLower = (condition || '').toLowerCase().trim();

  const yesKeywords = ['yes', 'true', 'approved', 'accept', 'valid', 'success', 'pass', 'ok', 'proceed', 'continue'];
  const noKeywords = ['no', 'false', 'rejected', 'reject', 'invalid', 'fail', 'failed', 'error', 'deny', 'denied', 'stop', 'cancel'];

  const isYes = yesKeywords.some(keyword => labelLower === keyword || conditionLower === keyword);
  const isNo = noKeywords.some(keyword => labelLower === keyword || conditionLower === keyword);

  return { isYes, isNo };
};

export const validateAndRepairDecisionEdges = (
  decisionNodeIds: Set<string>,
  flowEdges: Edge[],
  endNodeId: string
): Edge[] => {
  const repairEdges: Edge[] = [];

  decisionNodeIds.forEach(nodeId => {
    const hasYesEdge = flowEdges.some(e =>
      e.source === nodeId && (e.sourceHandle === 'yes' || e.label === 'YES')
    );
    const hasNoEdge = flowEdges.some(e =>
      e.source === nodeId && (e.sourceHandle === 'no' || e.label === 'NO')
    );

    if (!hasYesEdge) {
      repairEdges.push({
        id: `auto-yes-${nodeId}`,
        source: nodeId,
        sourceHandle: 'yes',
        target: endNodeId,
        targetHandle: 'left',
        label: 'YES',
        type: 'smoothstep',
        animated: true,
        style: { stroke: '#16a34a', strokeWidth: 3 },
        markerEnd: { type: MarkerType.ArrowClosed, color: '#16a34a', width: 12, height: 12 },
        labelStyle: { fill: '#16a34a', fontWeight: 700, fontSize: 12 },
        labelBgStyle: { fill: '#fff', fillOpacity: 0.98, rx: 4, ry: 4 } as any,
        labelBgPadding: [6, 4] as [number, number],
      });
    }

    if (!hasNoEdge) {
      repairEdges.push({
        id: `auto-no-${nodeId}`,
        source: nodeId,
        sourceHandle: 'no',
        target: endNodeId,
        targetHandle: 'top',
        label: 'NO',
        type: 'smoothstep',
        animated: true,
        style: { stroke: '#dc2626', strokeWidth: 3 },
        markerEnd: { type: MarkerType.ArrowClosed, color: '#dc2626', width: 12, height: 12 },
        labelStyle: { fill: '#dc2626', fontWeight: 700, fontSize: 12 },
        labelBgStyle: { fill: '#fff', fillOpacity: 0.98, rx: 4, ry: 4 } as any,
        labelBgPadding: [6, 4] as [number, number],
      });
    }
  });

  return repairEdges;
};
