"use client";

import type { Node, Edge } from '@xyflow/react';
import dagre from 'dagre';
import type { NodePosition } from './types';
import { getSwimLaneColor as sharedGetSwimLaneColor } from '@/planner/shared/constants/swimlanes';
import { SYNTHETIC_END_ID, SYNTHETIC_START_ID } from '@/planner/shared/constants/synthetic';

export const getSwimLaneColor = (swimlane: string) =>
  sharedGetSwimLaneColor(swimlane);

export const resolveOverlaps = (
  positions: NodePosition[],
  minGap: number,
  direction: 'TB' | 'LR'
): NodePosition[] => {
  const bySwimlane = new Map<string, NodePosition[]>();
  positions.forEach(p => {
    const lane = p.swimlane;
    if (!bySwimlane.has(lane)) bySwimlane.set(lane, []);
    bySwimlane.get(lane)!.push(p);
  });

  const resolved: NodePosition[] = [];

  bySwimlane.forEach((laneNodes) => {
    if (direction === 'LR') {
      laneNodes.sort((a, b) => a.x - b.x);
      for (let i = 1; i < laneNodes.length; i++) {
        const prev = laneNodes[i - 1];
        const curr = laneNodes[i];
        const prevRight = prev.x + prev.width;
        if (curr.x < prevRight + minGap) curr.x = prevRight + minGap;
      }
    } else {
      laneNodes.sort((a, b) => a.y - b.y);
      for (let i = 1; i < laneNodes.length; i++) {
        const prev = laneNodes[i - 1];
        const curr = laneNodes[i];
        const prevBottom = prev.y + prev.height;
        if (curr.y < prevBottom + minGap) curr.y = prevBottom + minGap;
      }
    }
    resolved.push(...laneNodes);
  });

  return resolved;
};

export const getNodeDimensions = (nodeType: string): { width: number; height: number } => {
  switch (nodeType) {
    case 'decisionNode': return { width: 160, height: 160 };
    case 'startNode':
    case 'endNode': return { width: 140, height: 70 };
    default: return { width: 220, height: 80 };
  }
};

export const getDagreLayoutedElements = (
  nodes: Node[],
  edges: Edge[],
  swimlanes: string[],
  direction: 'TB' | 'LR' = 'LR'
): { nodes: Node[]; edges: Edge[]; swimlaneRects: any[] } => {
  const dagreGraph = new dagre.graphlib.Graph();
  dagreGraph.setDefaultEdgeLabel(() => ({}));

  // LR layout with large horizontal spacing but reduced vertical spacing
  dagreGraph.setGraph({
    rankdir: direction,
    nodesep: 300,      // Very large horizontal spacing (keep nodes far apart horizontally)
    ranksep: 120,      // Reduced vertical spacing (force edges to route horizontally)
    marginx: 150,
    marginy: 80,       // Reduced vertical margin
    edgesep: 100,      // Larger minimum separation between edges
  });

  // Create swimlane index for positioning
  const swimlaneIndex: Record<string, number> = {};
  swimlanes.forEach((lane, idx) => {
    swimlaneIndex[lane] = idx;
  });
  const swimlaneHeight = direction === 'LR' ? 180 : 450;  // Reduced height for LR layout

  // Add nodes to dagre with proper dimensions
  nodes.forEach((node) => {
    const { width, height } = getNodeDimensions(node.type || 'taskNode');
    dagreGraph.setNode(node.id, { width, height });
  });

  // Add edges to dagre
  edges.forEach((edge) => {
    dagreGraph.setEdge(edge.source, edge.target);
  });

  // Calculate layout
  dagre.layout(dagreGraph);

  // Build initial positions from dagre
  const nodePositions: NodePosition[] = nodes.map((node) => {
    const nodeWithPosition = dagreGraph.node(node.id);
    const { width, height } = getNodeDimensions(node.type || 'taskNode');
    const lane = (node.data?.swimlane as string) || 'Default';
    const laneIdx = swimlaneIndex[lane] ?? 0;

    let x: number, y: number;

    if (direction === 'LR') {
      // Horizontal flow: dagre X position, swimlane-based Y position
      x = nodeWithPosition.x - width / 2;
      const baseY = laneIdx * swimlaneHeight + 60;
      y = baseY + (swimlaneHeight - height) / 2;
    } else {
      // Vertical flow: swimlane-based X position, dagre Y position
      const baseX = laneIdx * 300 + 60;
      x = baseX + (300 - width) / 2;
      y = nodeWithPosition.y - height / 2;
    }

    return {
      node,
      x,
      y,
      width,
      height,
      swimlane: lane,
    };
  });

  // Resolve overlaps
  const resolvedPositions = resolveOverlaps(nodePositions, 60, direction);

  // Post-process Start and End node positions for better visual alignment
  const processNodePositions = resolvedPositions.filter(p =>
    p.node.id !== 'start' && p.node.id !== 'end'
  );

  if (processNodePositions.length > 0) {
    // Calculate bounds of process nodes only
    const minX = Math.min(...processNodePositions.map(p => p.x));
    const maxX = Math.max(...processNodePositions.map(p => p.x + p.width));
    const minY = Math.min(...processNodePositions.map(p => p.y));
    const maxY = Math.max(...processNodePositions.map(p => p.y + p.height));
    const centerY = (minY + maxY) / 2;

    // Find the first node connected from Start (for Start vertical alignment)
    const startEdge = edges.find(e => e.source === SYNTHETIC_START_ID);
    const firstConnectedNode = startEdge
      ? resolvedPositions.find(p => p.node.id === startEdge.target)
      : null;

    // Find all nodes that connect TO End (for End vertical alignment)
    const endSourceNodeIds = edges
      .filter(e => e.target === SYNTHETIC_END_ID)
      .map(e => e.source);
    const endSourceNodes = resolvedPositions.filter(p =>
      endSourceNodeIds.includes(p.node.id)
    );

    // Position Start: left of flow, aligned with first connected node
    const startPos = resolvedPositions.find(p => p.node.id === SYNTHETIC_START_ID);
    if (startPos) {
      startPos.x = minX - startPos.width - 100;  // 100px gap before first node
      if (firstConnectedNode) {
        startPos.y = firstConnectedNode.y + (firstConnectedNode.height - startPos.height) / 2;
      } else {
        startPos.y = centerY - startPos.height / 2;
      }
    }

    // Position End: right of flow, aligned with average of connected source nodes
    const endPos = resolvedPositions.find(p => p.node.id === SYNTHETIC_END_ID);
    if (endPos) {
      endPos.x = maxX + 100;  // 100px gap after last node
      if (endSourceNodes.length > 0) {
        const avgY = endSourceNodes.reduce((sum, p) => sum + p.y + p.height / 2, 0) / endSourceNodes.length;
        endPos.y = avgY - endPos.height / 2;
      } else {
        endPos.y = centerY - endPos.height / 2;
      }
    }
  }

  // Apply resolved positions to nodes
  const layoutedNodes = resolvedPositions.map(({ node, x, y }) => ({
    ...node,
    position: { x, y },
  }));

  // Calculate swimlane rectangles
  const swimlaneRects: any[] = [];

  // Find bounds
  let globalMinX = Infinity, globalMaxX = -Infinity;
  let globalMinY = Infinity, globalMaxY = -Infinity;

  layoutedNodes.forEach(node => {
    const { width, height } = getNodeDimensions(node.type || 'taskNode');
    globalMinX = Math.min(globalMinX, node.position.x);
    globalMaxX = Math.max(globalMaxX, node.position.x + width);
    globalMinY = Math.min(globalMinY, node.position.y);
    globalMaxY = Math.max(globalMaxY, node.position.y + height);
  });

  // Add padding
  globalMinX = Math.max(0, globalMinX - 40);
  globalMaxX = globalMaxX + 40;
  globalMinY = Math.max(0, globalMinY - 40);
  globalMaxY = globalMaxY + 40;

  swimlanes.forEach((lane, idx) => {
    if (direction === 'LR') {
      // Horizontal rows for LR layout
      const baseY = idx * swimlaneHeight;
      swimlaneRects.push({
        id: `swimlane-${idx}`,
        name: lane,
        x: globalMinX,
        y: baseY,
        width: globalMaxX - globalMinX,
        height: swimlaneHeight,
        color: getSwimLaneColor(lane),
      });
    } else {
      // Vertical columns for TB layout
      const baseX = idx * 300;
      swimlaneRects.push({
        id: `swimlane-${idx}`,
        name: lane,
        x: baseX,
        y: globalMinY,
        width: 300,
        height: globalMaxY - globalMinY,
        color: getSwimLaneColor(lane),
      });
    }
  });

  return { nodes: layoutedNodes, edges, swimlaneRects };
};
