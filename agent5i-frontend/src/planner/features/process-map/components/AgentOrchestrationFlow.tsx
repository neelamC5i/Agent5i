"use client";

/**
 * Agent Orchestration Flow Visualization
 * 
 * Visualizes agent architecture with React Flow + Dagre layout.
 * Features:
 * - Automatic left-to-right layout using Dagre
 * - Custom agent nodes with role-based styling
 * - Orthogonal edge routing to prevent overlaps
 * - No node-node, edge-edge, or node-edge overlaps
 */

import React, { useMemo } from 'react';
import {
  ReactFlow,
  Controls,
  Background,
  useNodesState,
  useEdgesState,
  MarkerType,
  Position,
  Handle,
  BackgroundVariant,
} from '@xyflow/react';
import type { Node, Edge, NodeTypes, EdgeTypes } from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import dagre from 'dagre';
import { useSmartTitleLayout } from '@/planner/shared/utils/SmartNodeTitle';
import { measureTitleLayout } from '@/planner/shared/utils/measureTitle';

// ============================================================================
// TYPES
// ============================================================================

interface AgentBlueprint {
  id: string;
  name: string;
  description: string;
  role: string;
  inputs: string[];
  outputs: string[];
  tools: string[];
  sla_minutes?: number | null;
}

interface OrchestrationEdge {
  source: string;
  target: string;
  pattern?: string | null;
}

interface AgentOrchestrationFlowProps {
  agents: AgentBlueprint[];
  edges: OrchestrationEdge[];
}

// ============================================================================
// ROLE-BASED COLORS
// ============================================================================

const ROLE_COLORS: Record<string, { bg: string; border: string; text: string; accent: string }> = {
  'orchestrator': { bg: '#ede9fe', border: '#8b5cf6', text: '#5b21b6', accent: '#a78bfa' },
  'coordinator': { bg: '#ede9fe', border: '#8b5cf6', text: '#5b21b6', accent: '#a78bfa' },
  'worker': { bg: '#dbeafe', border: '#3b82f6', text: '#1e40af', accent: '#60a5fa' },
  'processor': { bg: '#dbeafe', border: '#3b82f6', text: '#1e40af', accent: '#60a5fa' },
  'validator': { bg: '#dcfce7', border: '#22c55e', text: '#166534', accent: '#4ade80' },
  'checker': { bg: '#dcfce7', border: '#22c55e', text: '#166534', accent: '#4ade80' },
  'analyzer': { bg: '#fef3c7', border: '#f59e0b', text: '#92400e', accent: '#fbbf24' },
  'reporter': { bg: '#fce7f3', border: '#ec4899', text: '#9d174d', accent: '#f472b6' },
  'notifier': { bg: '#fce7f3', border: '#ec4899', text: '#9d174d', accent: '#f472b6' },
  'integrator': { bg: '#ccfbf1', border: '#14b8a6', text: '#115e59', accent: '#2dd4bf' },
  'connector': { bg: '#ccfbf1', border: '#14b8a6', text: '#115e59', accent: '#2dd4bf' },
  'default': { bg: '#f1f5f9', border: '#64748b', text: '#334155', accent: '#94a3b8' },
};

const getRoleColor = (role: string) => {
  const roleLower = role.toLowerCase();
  for (const [key, value] of Object.entries(ROLE_COLORS)) {
    if (roleLower.includes(key)) {
      return value;
    }
  }
  return ROLE_COLORS['default'];
};

// ============================================================================
// CUSTOM AGENT NODE
// ============================================================================

const AGENT_NODE_BASE_WIDTH = 200;
const AGENT_NODE_MAX_WIDTH = 280;
const AGENT_NODE_H_PADDING = 32;
const AGENT_NODE_TITLE_FONT = '600 13px Inter, system-ui, sans-serif';

const AgentNode: React.FC<{ data: any }> = ({ data }) => {
  const colors = getRoleColor(data.role || 'default');

  const titleLayout = useSmartTitleLayout(
    data.name || '',
    AGENT_NODE_TITLE_FONT,
    AGENT_NODE_BASE_WIDTH,
    AGENT_NODE_MAX_WIDTH,
    AGENT_NODE_H_PADDING,
  );

  const nodeWidth = titleLayout.width;
  const titleLineHeight = 18;

  return (
    <div
      style={{
        background: colors.bg,
        border: `2px solid ${colors.border}`,
        borderRadius: '12px',
        padding: '12px 16px',
        width: `${nodeWidth}px`,
        boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06)',
      }}
    >
      {/* Input Handle */}
      <Handle
        type="target"
        position={Position.Left}
        id="left"
        style={{
          background: colors.border,
          width: 10,
          height: 10,
          border: '2px solid white',
        }}
      />

      {/* Role Badge */}
      <div
        style={{
          fontSize: '9px',
          fontWeight: 600,
          textTransform: 'uppercase',
          letterSpacing: '0.05em',
          color: colors.text,
          marginBottom: '4px',
          display: 'flex',
          alignItems: 'center',
          gap: '4px',
        }}
      >
        <span
          style={{
            width: '6px',
            height: '6px',
            borderRadius: '50%',
            background: colors.accent,
          }}
        />
        {data.role}
      </div>

      {/* Agent Name -- Smart title */}
      <div
        style={{
          fontSize: '13px',
          fontWeight: 600,
          color: colors.text,
          marginBottom: '4px',
          lineHeight: `${titleLineHeight}px`,
          overflow: 'hidden',
          wordBreak: 'break-word',
          maxHeight: `${titleLineHeight * 2}px`,
        }}
      >
        {titleLayout.lines === 1 ? (
          <span style={{ whiteSpace: 'nowrap' }}>{titleLayout.lineTexts[0]}</span>
        ) : (
          titleLayout.lineTexts.map((line, i) => (
            <div key={i} style={{ whiteSpace: 'nowrap' }}>{line}</div>
          ))
        )}
      </div>

      {/* Description (truncated) */}
      <div
        style={{
          fontSize: '10px',
          color: colors.text,
          opacity: 0.8,
          lineHeight: 1.4,
          overflow: 'hidden',
          display: '-webkit-box',
          WebkitLineClamp: 2,
          WebkitBoxOrient: 'vertical',
        }}
      >
        {data.description}
      </div>

      {/* Tools indicator */}
      {data.tools && data.tools.length > 0 && (
        <div
          style={{
            marginTop: '8px',
            fontSize: '9px',
            color: colors.text,
            opacity: 0.7,
            display: 'flex',
            alignItems: 'center',
            gap: '4px',
          }}
        >
          <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
            <path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z" />
          </svg>
          {data.tools.length} tool{data.tools.length !== 1 ? 's' : ''}
        </div>
      )}

      {/* Output Handle */}
      <Handle
        type="source"
        position={Position.Right}
        id="right"
        style={{
          background: colors.border,
          width: 10,
          height: 10,
          border: '2px solid white',
        }}
      />
    </div>
  );
};

// ============================================================================
// NODE & EDGE TYPES
// ============================================================================

const nodeTypes: NodeTypes = {
  agentNode: AgentNode,
};

// Edge types registry - using React Flow defaults
const edgeTypes: EdgeTypes = {};

// ============================================================================
// LAYOUT UTILITIES
// ============================================================================

const NODE_WIDTH = 200;
const NODE_HEIGHT = 100;

function getAgentNodeWidth(name: string): number {
  try {
    const layout = measureTitleLayout({
      title: name || '',
      font: AGENT_NODE_TITLE_FONT,
      baseWidth: AGENT_NODE_BASE_WIDTH,
      maxWidth: AGENT_NODE_MAX_WIDTH,
      horizontalPadding: AGENT_NODE_H_PADDING,
    });
    return layout.width;
  } catch {
    return NODE_WIDTH;
  }
}

interface NodePosition {
  node: Node;
  x: number;
  y: number;
  width: number;
  height: number;
}

/**
 * Resolve overlapping nodes by pushing them apart
 */
const resolveOverlaps = (positions: NodePosition[], minGap: number): NodePosition[] => {
  // Sort by X position (left to right)
  const sorted = [...positions].sort((a, b) => a.x - b.x);
  
  // First pass: resolve horizontal overlaps
  for (let i = 1; i < sorted.length; i++) {
    const prev = sorted[i - 1];
    const curr = sorted[i];
    
    const prevRight = prev.x + prev.width;
    const currLeft = curr.x;
    
    if (currLeft < prevRight + minGap) {
      curr.x = prevRight + minGap;
    }
  }
  
  // Second pass: resolve vertical overlaps at same X position
  // Group by similar X positions
  const groups = new Map<number, NodePosition[]>();
  sorted.forEach(pos => {
    const xKey = Math.round(pos.x / 50) * 50;
    if (!groups.has(xKey)) {
      groups.set(xKey, []);
    }
    groups.get(xKey)!.push(pos);
  });
  
  // Within each group, ensure vertical separation
  groups.forEach(group => {
    if (group.length > 1) {
      group.sort((a, b) => a.y - b.y);
      for (let i = 1; i < group.length; i++) {
        const prev = group[i - 1];
        const curr = group[i];
        
        const prevBottom = prev.y + prev.height;
        const currTop = curr.y;
        
        if (currTop < prevBottom + minGap) {
          curr.y = prevBottom + minGap;
        }
      }
    }
  });
  
  return sorted;
};

/**
 * Apply Dagre layout to nodes and edges
 */
const getDagreLayoutedElements = (
  nodes: Node[],
  edges: Edge[]
): { nodes: Node[]; edges: Edge[] } => {
  const dagreGraph = new dagre.graphlib.Graph();
  dagreGraph.setDefaultEdgeLabel(() => ({}));
  
  // Configure Dagre with optimal spacing for agent visualization
  dagreGraph.setGraph({
    rankdir: 'LR',       // Left to right flow
    nodesep: 80,         // Vertical spacing between nodes
    ranksep: 150,        // Horizontal spacing between ranks
    marginx: 60,
    marginy: 60,
    edgesep: 40,         // Minimum separation between edges
  });

  // Add nodes to dagre with dynamic widths based on title measurement
  const nodeWidths = new Map<string, number>();
  nodes.forEach((node) => {
    const w = getAgentNodeWidth(node.data?.name as string);
    nodeWidths.set(node.id, w);
    dagreGraph.setNode(node.id, { width: w, height: NODE_HEIGHT });
  });

  // Add edges to dagre
  edges.forEach((edge) => {
    dagreGraph.setEdge(edge.source, edge.target);
  });

  // Run layout
  dagre.layout(dagreGraph);

  // Build positions
  const nodePositions: NodePosition[] = nodes.map((node) => {
    const nodeWithPosition = dagreGraph.node(node.id);
    const w = nodeWidths.get(node.id) || NODE_WIDTH;
    return {
      node,
      x: nodeWithPosition.x - w / 2,
      y: nodeWithPosition.y - NODE_HEIGHT / 2,
      width: w,
      height: NODE_HEIGHT,
    };
  });

  // Resolve overlaps
  const resolvedPositions = resolveOverlaps(nodePositions, 40);

  // Apply positions to nodes
  const layoutedNodes = resolvedPositions.map(({ node, x, y }) => ({
    ...node,
    position: { x, y },
  }));

  return { nodes: layoutedNodes, edges };
};

// ============================================================================
// STYLES
// ============================================================================

const flowStyles = `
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
  @keyframes dashdraw {
    from { stroke-dashoffset: 10; }
    to { stroke-dashoffset: 0; }
  }
`;

// ============================================================================
// MAIN COMPONENT
// ============================================================================

export const AgentOrchestrationFlow: React.FC<AgentOrchestrationFlowProps> = ({
  agents,
  edges: orchestrationEdges,
}) => {
  // Build flow nodes and edges
  const { flowNodes, flowEdges } = useMemo(() => {
    if (!agents || agents.length === 0) {
      return { flowNodes: [], flowEdges: [] };
    }

    // Create nodes from agents
    const nodes: Node[] = agents.map((agent) => ({
      id: agent.id,
      type: 'agentNode',
      position: { x: 0, y: 0 }, // Will be set by dagre
      data: {
        name: agent.name,
        description: agent.description,
        role: agent.role,
        inputs: agent.inputs,
        outputs: agent.outputs,
        tools: agent.tools,
        sla_minutes: agent.sla_minutes,
      },
    }));

    // Create edges from orchestration data
    const edges: Edge[] = orchestrationEdges.map((edge, index) => ({
      id: `edge-${edge.source}-${edge.target}-${index}`,
      source: edge.source,
      target: edge.target,
      sourceHandle: 'right',
      targetHandle: 'left',
      type: 'smoothstep', // Use smoothstep for better routing around nodes
      animated: true,
      style: {
        stroke: '#64748b',
        strokeWidth: 2,
      },
      markerEnd: {
        type: MarkerType.ArrowClosed,
        color: '#64748b',
      },
      label: edge.pattern || undefined,
      labelStyle: { fill: '#64748b', fontWeight: 600, fontSize: 10 },
      labelBgStyle: { fill: '#fff', fillOpacity: 0.9 },
    }));

    // Apply layout
    const { nodes: layoutedNodes, edges: layoutedEdges } = getDagreLayoutedElements(nodes, edges);

    return { flowNodes: layoutedNodes, flowEdges: layoutedEdges };
  }, [agents, orchestrationEdges]);

  const [nodes, setNodes, onNodesChange] = useNodesState(flowNodes);
  const [edges, setEdges, onEdgesChange] = useEdgesState(flowEdges);

  // Update when data changes
  React.useEffect(() => {
    setNodes(flowNodes);
    setEdges(flowEdges);
  }, [flowNodes, flowEdges, setNodes, setEdges]);

  if (agents.length === 0) {
    return (
      <div className="w-full h-full flex items-center justify-center bg-gray-50 rounded-lg">
        <p className="text-sm text-gray-400">No agents to visualize.</p>
      </div>
    );
  }

  return (
    <div className="w-full h-full" style={{ minHeight: '300px' }}>
      <style>{flowStyles}</style>
      <ReactFlow
        nodes={nodes}
        edges={edges}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        nodeTypes={nodeTypes}
        edgeTypes={edgeTypes}
        fitView
        fitViewOptions={{ padding: 0.2 }}
        minZoom={0.3}
        maxZoom={1.5}
        defaultEdgeOptions={{
          type: 'smoothstep', // Use smoothstep for better routing around nodes
          animated: true,
        }}
        nodesDraggable={false}
        nodesConnectable={false}
        elementsSelectable={true}
        attributionPosition="bottom-right"
      >
        <Background variant={BackgroundVariant.Dots} gap={16} size={1} color="#e5e7eb" />
        <Controls showInteractive={false} />
      </ReactFlow>
    </div>
  );
};

export default AgentOrchestrationFlow;
