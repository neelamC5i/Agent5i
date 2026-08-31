"use client";

import type { Node } from '@xyflow/react';

export interface ProcessNode {
  id: string;
  label?: string;
  name?: string;
  description?: string;
  type?: 'task' | 'decision' | 'end' | 'start' | 'parallel_gateway';
  kind?: 'event' | 'activity' | 'decision' | 'subprocess';
  swimlane?: string;
  automation_potential?: number;
  time_manual?: string;
  time_automated?: string;
  compliance?: string[];
  decision_point?: boolean;
  conditions?: { yes: string; no: string };
  position?: { x: number; y: number };
}

export interface ProcessEdge {
  source: string;
  target: string;
  label?: string;
  condition?: string;
}

export interface LayoutedData {
  nodes: Array<{ id: string; position: { x: number; y: number } }>;
  edges: Array<{
    id: string;
    source: string;
    target: string;
    sourceHandle?: string;
    targetHandle?: string;
    label?: string;
  }>;
}

export interface ProcessMapVisualizationProps {
  nodes: ProcessNode[];
  edges: ProcessEdge[];
  onNodeUpdate?: (nodeId: string, updates: Partial<ProcessNode>) => void;
  onNodeDelete?: (nodeId: string) => void;
  onNodeAdd?: (afterNodeId: string) => void;
  editable?: boolean;
  showSwimlanes?: boolean;
  onLayoutComplete?: (layoutedData: LayoutedData) => void;
  canvasBackground?: string;
  canvasDotColor?: string;
}

export interface NodePosition {
  node: Node;
  x: number;
  y: number;
  width: number;
  height: number;
  swimlane: string;
}
