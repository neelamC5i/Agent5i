"use client";

import React, { useCallback, useEffect, useMemo } from 'react';
import {
  ReactFlow,
  Node,
  Edge,
  Background,
  Controls,
  MiniMap,
  useNodesState,
  useEdgesState,
  MarkerType,
  Position,
} from '@xyflow/react';
import dagre from 'dagre';
import '@xyflow/react/dist/style.css';

interface ProcessNode {
  id: string;
  name: string;
  description?: string;
  automation_potential?: number;
  time_manual?: string;
  time_automated?: string;
  department?: string;
  decision_point?: boolean;
  compliance?: string[];
  inputs?: string[];
  outputs?: string[];
}

interface ProcessEdge {
  source: string;
  target: string;
  condition?: string;
  label?: string;
}

interface BPMNVisualizationProps {
  processData: {
    nodes: ProcessNode[];
    edges: ProcessEdge[];
    process_name?: string;
  };
  onNodeClick?: (node: ProcessNode) => void;
}

// Custom node component for BPMN-style rendering
const BPMNProcessNode = ({ data }: any) => {
  if (data.node_type === 'start') {
    return (
      <div className="relative">
        <div className="w-12 h-12 rounded-full border-4 border-gray-700 bg-white flex items-center justify-center">
          <div className="w-6 h-6 rounded-full bg-gray-700" />
        </div>
        <div className="absolute -bottom-6 left-1/2 transform -translate-x-1/2 text-xs font-semibold whitespace-nowrap">
          START
        </div>
      </div>
    );
  }

  if (data.node_type === 'end') {
    return (
      <div className="relative">
        <div className="w-12 h-12 rounded-full border-4 border-gray-700 bg-gray-700 flex items-center justify-center" />
        <div className="absolute -bottom-6 left-1/2 transform -translate-x-1/2 text-xs font-semibold whitespace-nowrap">
          END
        </div>
      </div>
    );
  }

  if (data.decision_point) {
    return (
      <div className="relative">
        <div className="w-36 h-36 transform rotate-45 bg-yellow-100 border-2 border-yellow-600">
          <div className="transform -rotate-45 absolute inset-0 flex items-center justify-center">
            <div className="text-center p-2 text-xs font-medium break-words overflow-hidden max-w-[90px] line-clamp-4">
              {data.label}
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="bg-gray-50 border-gray-400 border-2 rounded-lg p-3 min-w-[200px] max-w-[250px] shadow-md">
      <div className="font-semibold text-sm mb-1 text-gray-800">
        {data.label}
      </div>
      {data.department && (
        <div className="text-xs text-gray-600 mb-1">
          📍 {data.department}
        </div>
      )}
      {data.description && (
        <div className="text-xs text-gray-600 mt-1">
          {data.description}
        </div>
      )}
      {data.compliance && data.compliance.length > 0 && (
        <div className="flex flex-wrap gap-1 mt-2">
          {data.compliance.map((tag: string, idx: number) => (
            <span key={idx} className="text-xs bg-purple-100 text-purple-700 px-2 py-0.5 rounded">
              {tag}
            </span>
          ))}
        </div>
      )}
    </div>
  );
};

const nodeTypes = {
  bpmnProcess: BPMNProcessNode,
};

// Dagre layout configuration
const getLayoutedElements = (nodes: Node[], edges: Edge[], direction = 'LR') => {
  const dagreGraph = new dagre.graphlib.Graph();
  dagreGraph.setDefaultEdgeLabel(() => ({}));
  
  const nodeWidth = 250;
  const nodeHeight = 120;
  
  dagreGraph.setGraph({ 
    rankdir: direction,
    nodesep: 100,
    ranksep: 150,
    marginx: 50,
    marginy: 50
  });

  nodes.forEach((node) => {
    dagreGraph.setNode(node.id, { 
      width: node.data.node_type === 'start' || node.data.node_type === 'end' ? 60 : nodeWidth, 
      height: node.data.node_type === 'start' || node.data.node_type === 'end' ? 60 : nodeHeight 
    });
  });

  edges.forEach((edge) => {
    dagreGraph.setEdge(edge.source, edge.target);
  });

  dagre.layout(dagreGraph);

  const layoutedNodes = nodes.map((node) => {
    const nodeWithPosition = dagreGraph.node(node.id);
    return {
      ...node,
      position: {
        x: nodeWithPosition.x - (node.data.node_type === 'start' || node.data.node_type === 'end' ? 30 : nodeWidth / 2),
        y: nodeWithPosition.y - (node.data.node_type === 'start' || node.data.node_type === 'end' ? 30 : nodeHeight / 2),
      },
    };
  });

  return { nodes: layoutedNodes, edges };
};

export default function BPMNVisualization({ processData, onNodeClick }: BPMNVisualizationProps) {
  // Transform process data to React Flow format
  const { initialNodes, initialEdges } = useMemo(() => {
    const nodes: Node[] = [];
    const edges: Edge[] = [];

    // Add START node
    nodes.push({
      id: 'start',
      type: 'bpmnProcess',
      data: { label: 'START', node_type: 'start' },
      position: { x: 0, y: 0 },
      sourcePosition: Position.Right,
    });

    // Add process nodes
    processData.nodes.forEach((node, index) => {
      nodes.push({
        id: node.id,
        type: 'bpmnProcess',
        data: {
          label: node.name,
          description: node.description,
          automation_potential: node.automation_potential,
          time_manual: node.time_manual,
          time_automated: node.time_automated,
          department: node.department,
          decision_point: node.decision_point,
          compliance: node.compliance || [],
          originalNode: node,
        },
        position: { x: 0, y: 0 }, // Will be set by dagre
        sourcePosition: Position.Right,
        targetPosition: Position.Left,
      });

      // Connect start to first node
      if (index === 0) {
        edges.push({
          id: 'start-to-first',
          source: 'start',
          target: node.id,
          type: 'smoothstep',
          animated: false,
          markerEnd: { type: MarkerType.ArrowClosed },
        });
      }
    });

    // Add END node
    nodes.push({
      id: 'end',
      type: 'bpmnProcess',
      data: { label: 'END', node_type: 'end' },
      position: { x: 0, y: 0 },
      targetPosition: Position.Left,
    });

    // Add process edges
    processData.edges.forEach((edge, index) => {
      edges.push({
        id: `edge-${index}`,
        source: edge.source,
        target: edge.target,
        label: edge.condition || edge.label || undefined,
        type: edge.condition ? 'smoothstep' : 'smoothstep',
        animated: false,
        markerEnd: { type: MarkerType.ArrowClosed },
        style: edge.condition === 'rejected' ? { stroke: '#ef4444', strokeWidth: 2 } : undefined,
        labelStyle: { fill: '#374151', fontWeight: 600, fontSize: 11 },
        labelBgStyle: { fill: '#ffffff', fillOpacity: 0.8 },
      });
    });

    // Connect last node to end
    if (processData.nodes.length > 0) {
      const lastNode = processData.nodes[processData.nodes.length - 1];
      const hasEdgeFromLast = processData.edges.some(e => e.source === lastNode.id);
      if (!hasEdgeFromLast) {
        edges.push({
          id: 'last-to-end',
          source: lastNode.id,
          target: 'end',
          type: 'smoothstep',
          animated: false,
          markerEnd: { type: MarkerType.ArrowClosed },
        });
      }
    }

    // Apply dagre layout
    const layouted = getLayoutedElements(nodes, edges);
    
    return {
      initialNodes: layouted.nodes,
      initialEdges: layouted.edges,
    };
  }, [processData]);

  const [nodes, setNodes, onNodesChange] = useNodesState(initialNodes);
  const [edges, setEdges, onEdgesChange] = useEdgesState(initialEdges);

  // Update nodes when process data changes
  useEffect(() => {
    setNodes(initialNodes);
    setEdges(initialEdges);
  }, [initialNodes, initialEdges, setNodes, setEdges]);

  const onNodeClickHandler = useCallback((event: React.MouseEvent, node: Node) => {
    if (onNodeClick && node.data.originalNode) {
      onNodeClick(node.data.originalNode as ProcessNode);
    }
  }, [onNodeClick]);

  return (
    <div className="w-full h-full bg-gray-50 rounded-lg border border-gray-200">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        onNodeClick={onNodeClickHandler}
        nodeTypes={nodeTypes}
        fitView
        attributionPosition="bottom-right"
        minZoom={0.1}
        maxZoom={1.5}
        defaultEdgeOptions={{
          type: 'smoothstep',
          animated: false,
        }}
      >
        <Background color="#e5e7eb" gap={16} />
        <Controls />
        <MiniMap 
          nodeColor={(node) => {
            if (node.data.node_type === 'start' || node.data.node_type === 'end') return '#374151';
            if (node.data.decision_point) return '#fbbf24';
            return '#a3a3a3';
          }}
          maskColor="rgba(0, 0, 0, 0.1)"
        />
      </ReactFlow>
    </div>
  );
}
