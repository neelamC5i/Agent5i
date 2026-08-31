import React, { useCallback, useState } from "react";
import { ReactFlow, Background, Node, Edge, ReactFlowProvider } from "@xyflow/react";
import "@xyflow/react/dist/style.css";

// Import pattern types
import { AgentPattern } from '../../../pattern/types';

// Import custom components
import CustomNode from "../customnode";
import CustomEdge from "../customedge";
import ForLoopStartNode from "../forloop/ForLoopStartNode";
import ForLoopEndNode from "../forloop/ForLoopEndNode";
import StickynoteNode from "../stickynote/StickynoteNode";
import WorkerNode from "../customnode/components/WorkerNode";
import FlowControls from "./components/FlowControls";
import KeyboardShortcuts from "./components/KeyboardShortcuts";
import FlowEditorHeader from "./components/FlowEditorHeader";
import FlowMiniMap from "./components/FlowMiniMap";

// Import custom hooks
import { useFlowHistory } from "./hooks/useFlowHistory";
import { useFlowChangeHandlers } from "./hooks/useFlowChangeHandlers";
import { useNodeOperations } from "./hooks/useNodeOperations";
import { useClipboardOperations } from "./hooks/useClipboardOperations";
import { useSelectionOperations } from "./hooks/useSelectionOperations";
import { useFileOperations } from "./hooks/useFileOperations";
import { useNodeSearch } from "./hooks/useNodeSearch";
import { useSelectionHandling } from "./hooks/useSelectionHandling";

// Import utilities
import { useTheme } from "next-themes";
import { useWorkflowContext } from "@/context/WorkflowContext";

const proOptions = { hideAttribution: true };

const edgeTypes = {
  "custom-edge": CustomEdge
};

interface FlowEditorProps {
  agentFlowName?: string;
  nodes: Node[];
  setNodes: React.Dispatch<React.SetStateAction<Node[]>>;
  edges: Edge[];
  setEdges: React.Dispatch<React.SetStateAction<Edge[]>>;
  stickynotes: Node[];
  setStickynotes: React.Dispatch<React.SetStateAction<Node[]>>;
  setHasUnsavedChanges: React.Dispatch<React.SetStateAction<boolean>>;
  data?: any[]; // Agent groups data
  toolsList?: any[]; // Tools list
  customAgent?: any[]; // Custom agents
  patterns?: AgentPattern[]; // Agent patterns
  setOpenDialog?: React.Dispatch<React.SetStateAction<boolean>>;
  onPaneClick?: () => void;
}

const FlowEditor: React.FC<FlowEditorProps> = ({
  agentFlowName,
  nodes,
  setNodes,
  edges,
  setEdges,
  stickynotes,
  setStickynotes,
  setHasUnsavedChanges,
  data,
  toolsList,
  customAgent,
  patterns,
  setOpenDialog,
  onPaneClick: onPaneClickProp
}) => {
  const { updatePageSelection, closePlatformChat } = useWorkflowContext();
  const [selectedNodeIds, setSelectedNodeIds] = useState<string[]>([]);
  const [selectedEdgeIds, setSelectedEdgeIds] = useState<string[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [hasUnsavedChangesInternal, setHasUnsavedChangesInternal] = useState(false);
  const [expandedPatterns, setExpandedPatterns] = useState<{ [nodeId: string]: boolean }>({});
  const [showMinimap, setShowMinimap] = useState<boolean>(() => {
    try {
      const savedPref = localStorage.getItem('flow-editor-show-minimap');
      return savedPref !== null ? savedPref === 'true' : true; // Default to true if not set
    } catch {
      return true;
    }
  });
  const [showToolbar, setShowToolbar] = useState<boolean>(() => {
    try {
      const savedPref = localStorage.getItem('flow-editor-show-toolbar');
      return savedPref !== null ? savedPref === 'true' : true; // Default to true if not set
    } catch {
      return true;
    }
  });

  // ReactFlow theme
  const { theme } = useTheme();
  
  // State for triggering minimap refresh on color changes
  const [minimapKey, setMinimapKey] = useState<number>(Date.now());
  
  // Function to handle minimap color changes
  const handleMiniMapColorsChange = useCallback(() => {
    setMinimapKey(Date.now()); // Update key to force re-render
  }, []);

  // Function to toggle worker visibility for a pattern
  const togglePatternWorkers = useCallback((nodeId: string) => {
    setExpandedPatterns(prev => {
      const newExpanded = { ...prev, [nodeId]: !prev[nodeId] };
      
      // If collapsing, remove worker nodes and edges
      if (!newExpanded[nodeId]) {
        const workerNodeIds = nodes.filter(n => n.data?.parentNodeId === nodeId).map(n => n.id);
        setNodes(prev => prev.filter(n => !workerNodeIds.includes(n.id)));
        setEdges(prev => prev.filter(e => 
          !workerNodeIds.includes(e.source) && 
          !workerNodeIds.includes(e.target) &&
          !(e.source === nodeId && workerNodeIds.includes(e.target))
        ));
      } else {
        // If expanding, create worker nodes
        const patternNode = nodes.find(n => n.id === nodeId);
        
        // Handle supervisor patterns
        if (patternNode?.data?.agent_type === 'custom-supervisor' && patternNode?.data?.workers_config && Array.isArray(patternNode.data.workers_config)) {
          createWorkerNodes(nodeId, patternNode.data.workers_config, patternNode.position);
        }
        // Handle sequential patterns
        else if (patternNode?.data?.agent_type === 'custom-sequential' && patternNode?.data?.nodes_config && Array.isArray(patternNode.data.nodes_config)) {
          createSequentialNodes(nodeId, patternNode.data.nodes_config, patternNode.position);
        }
      }
      
      return newExpanded;
    });
  }, [nodes, setNodes, setEdges]); // Remove createWorkerNodes from deps to avoid circular dependency

  // Function to create worker nodes for a pattern
  const createWorkerNodes = useCallback((parentNodeId: string, workers: any[], parentPosition: any) => {
    const newNodes: Node[] = [];
    const newEdges: Edge[] = [];
    
    workers.forEach((worker, index) => {
      const workerId = `${parentNodeId}-worker-${index}`;
      const spacing = 220; // Spacing between workers
      const offsetX = (index - (workers.length - 1) / 2) * spacing;
      
      const workerNode: Node = {
        id: workerId,
        type: 'worker',
        position: {
          x: parentPosition.x + offsetX,
          y: parentPosition.y + 180 // Increased spacing from parent
        },
        data: {
          ...worker,
          label: worker.name || `Worker ${index + 1}`,
          agent_type: 'pattern-worker',
          parentNodeId,
          workerIndex: index,
          isWorkerNode: true
        },
        draggable: true
      };
      
      newNodes.push(workerNode);
      
      // Create edge from parent to worker
      const edge: Edge = {
        id: `${parentNodeId}-to-${workerId}`,
        source: parentNodeId,
        sourceHandle: 'pattern-workers',
        target: workerId,
        type: 'default',
        style: {
          stroke: '#94a3b8',
          strokeWidth: 2
        },
        markerEnd: {
          type: 'arrowclosed' as any,
          color: '#94a3b8'
        }
      };
      
      newEdges.push(edge);
    });
    
    setNodes(prev => [...prev, ...newNodes]);
    setEdges(prev => [...prev, ...newEdges]);
  }, [setNodes, setEdges]);

  // Function to create sequential nodes for a pattern
  const createSequentialNodes = useCallback((parentNodeId: string, sequentialNodes: any[], parentPosition: any) => {
    const newNodes: Node[] = [];
    const newEdges: Edge[] = [];
    
    // Skip the first node as it's represented by the main pattern node
    const chainNodes = sequentialNodes.slice(1);
    
    chainNodes.forEach((nodeConfig, index) => {
      const nodeId = `${parentNodeId}-seq-${index + 1}`;
      const yOffset = 180 + (index * 120); // Vertical spacing for sequential chain
      
      const sequentialNode: Node = {
        id: nodeId,
        type: 'worker',
        position: {
          x: parentPosition.x,
          y: parentPosition.y + yOffset
        },
        data: {
          ...nodeConfig,
          label: nodeConfig.name || `Step ${index + 2}`,
          agent_type: 'pattern-sequential',
          parentNodeId,
          sequentialIndex: index + 1,
          isSequentialNode: true
        },
        draggable: true
      };
      
      newNodes.push(sequentialNode);
      
      // Create edge from previous node to current
      const sourceId = index === 0 ? parentNodeId : `${parentNodeId}-seq-${index}`;
      const sourceHandle = index === 0 ? 'pattern-workers' : undefined;
      
      const edge: Edge = {
        id: `${sourceId}-to-${nodeId}`,
        source: sourceId,
        sourceHandle,
        target: nodeId,
        type: 'default',
        style: {
          stroke: '#16a34a', // Green for sequential flow
          strokeWidth: 2
        },
        markerEnd: {
          type: 'arrowclosed' as any,
          color: '#16a34a'
        }
      };
      
      newEdges.push(edge);
    });
    
    setNodes(prev => [...prev, ...newNodes]);
    setEdges(prev => [...prev, ...newEdges]);
  }, [setNodes, setEdges]);

  // Function to handle worker config updates
  const updateWorkerConfig = useCallback((workerId: string, newConfig: any) => {
    setNodes(prev => prev.map(node => {
      if (node.id === workerId) {
        return {
          ...node,
          data: {
            ...node.data,
            ...newConfig
          }
        };
      }
      
      // Also update in parent pattern node if needed
      if (node.data?.workers_config && Array.isArray(node.data.workers_config)) {
        const workerIndex = nodes.find(n => n.id === workerId)?.data?.workerIndex;
        if (typeof workerIndex === 'number') {
          const updatedWorkers = [...node.data.workers_config];
          updatedWorkers[workerIndex] = { ...updatedWorkers[workerIndex], ...newConfig };
          return {
            ...node,
            data: {
              ...node.data,
              workers_config: updatedWorkers
            }
          };
        }
      }
      
      // Handle sequential patterns with nodes_config
      if (node.data?.nodes_config && Array.isArray(node.data.nodes_config)) {
        const workerIndex = nodes.find(n => n.id === workerId)?.data?.workerIndex;
        if (typeof workerIndex === 'number') {
          const updatedNodes = [...node.data.nodes_config];
          updatedNodes[workerIndex] = { ...updatedNodes[workerIndex], ...newConfig };
          return {
            ...node,
            data: {
              ...node.data,
              nodes_config: updatedNodes
            }
          };
        }
      }
      
      return node;
    }));
    
    setHasUnsavedChanges?.(true);
  }, [nodes, setNodes, setHasUnsavedChanges]);

  // Use the history hook
  const {
    addToHistory,
    undo,
    redo,
    isDragging,
    onNodeDragStart,
    onNodeDragStop,
    canUndo,
    canRedo
  } = useFlowHistory(
    nodes,
    edges,
    stickynotes,
    setNodes,
    setEdges,
    setStickynotes,
    (value) => {
      setHasUnsavedChanges(value);
      setHasUnsavedChangesInternal(value);
    }
  );

  // Use the change handlers hook
  const {
    onAllNodesChange,
    // onNodesChange,
    onEdgesChange,
    // onStickyNotesChange,
    onConnect
  } = useFlowChangeHandlers(
    setNodes,
    setEdges,
    setStickynotes,
    (value) => {
      setHasUnsavedChanges(value);
      setHasUnsavedChangesInternal(value);
    },
    addToHistory,
    isDragging
  );

  // Use the node operations hook
  const {
    deleteNodeAndEdges,
    deleteStickyNote,
    deleteSelectedNodes,
    deleteSelectedEdges,
    findSourceNodesWrapper
  } = useNodeOperations({
    nodes,
    edges,
    stickynotes,
    setNodes,
    setEdges,
    setStickynotes,
    setHasUnsavedChanges,
    setHasUnsavedChangesInternal,
    addToHistory
  });

  // Use the clipboard operations hook
  const {
    handleCopy,
    handlePaste,
    handleCut
  } = useClipboardOperations({
    nodes,
    edges,
    stickynotes,
    setNodes,
    setEdges,
    setStickynotes,
    selectedNodeIds,
    setSelectedNodeIds,
    setHasUnsavedChanges,
    setHasUnsavedChangesInternal,
    addToHistory,
    deleteSelectedNodes
  });

  // Use the selection operations hook
  const {
    handleSelectAll
  } = useSelectionOperations({
    nodes,
    stickynotes,
    setNodes,
    setStickynotes,
    setSelectedNodeIds
  });

  // Use the file operations hook
  const {
    handleExportFlow,
    handleImportFlow,
    handleSaveFlow
  } = useFileOperations({
    nodes,
    edges,
    stickynotes,
    agentFlowName,
    setNodes,
    setEdges,
    setStickynotes,
    setHasUnsavedChanges,
    setHasUnsavedChangesInternal,
    addToHistory
  });

  // Use the node search hook
  const {
    handleNodeFocus
  } = useNodeSearch({
    nodes,
    stickynotes,
    searchQuery,
    setSelectedNodeIds,
    setNodes,
    setStickynotes
  });

  const handleSelectionContext = useCallback(
    ({
      selectedNodeId,
      selectedStep,
    }: {
      selectedNodeId: string | null;
      selectedStep: string | null;
    }) => {
      updatePageSelection({ selectedNodeId, selectedStep });
    },
    [updatePageSelection],
  );

  // Use the selection handling hook
  const {
    onSelectionChange
  } = useSelectionHandling({
    setSelectedNodeIds,
    setSelectedEdgeIds,
    onSelectionContext: handleSelectionContext,
  });

  // Handle save button click
  const handleSaveClick = useCallback(() => {
    if (setOpenDialog) {
      setOpenDialog(true);
    } else {
      handleSaveFlow();
    }
  }, [setOpenDialog, handleSaveFlow]);

  // Extract node types into a separate variable
  const nodeTypes = {
    custom: (nodeData: any) => (
      <CustomNode
        key={nodeData.id}
        data={nodeData.data}
        node={nodeData}
        allNodes={nodes}
        onDelete={deleteNodeAndEdges}
        findSourceNodes={findSourceNodesWrapper}
        // Pattern-specific props
        isPatternExpanded={expandedPatterns[nodeData.id] || false}
        onTogglePatternWorkers={() => togglePatternWorkers(nodeData.id)}
        onUpdateWorkerConfig={updateWorkerConfig}
      />
    ),
    worker: (nodeData: any) => (
      <WorkerNode
        key={nodeData.id}
        data={nodeData.data}
        onUpdateConfig={(config) => updateWorkerConfig(nodeData.id, config)}
      />
    ),
    default: (nodeData: any) => (
      <CustomNode
        key={nodeData.id}
        data={nodeData.data}
        node={nodeData}
        allNodes={nodes}
        onDelete={deleteNodeAndEdges}
        findSourceNodes={findSourceNodesWrapper}
        // Pattern-specific props
        isPatternExpanded={expandedPatterns[nodeData.id] || false}
        onTogglePatternWorkers={() => togglePatternWorkers(nodeData.id)}
        onUpdateWorkerConfig={updateWorkerConfig}
      />
    ),
    "for-loop-start": (nodeData: any) => (
      <ForLoopStartNode
        key={nodeData.id}
        data={nodeData.data}
        node={nodeData}
        allNodes={nodes}
        onDelete={deleteNodeAndEdges}
        findSourceNodes={findSourceNodesWrapper}
      />
    ),
    "for-loop-end": (nodeData: any) => (
      <ForLoopEndNode
        key={nodeData.id}
        data={nodeData.data}
        node={nodeData}
        allNodes={nodes}
        onDelete={deleteNodeAndEdges}
        findSourceNodes={findSourceNodesWrapper}
      />
    ),
    "sticky-note": (nodeData: any) => (
      <StickynoteNode
        key={nodeData.id}
        data={nodeData.data}
        node={nodeData}
        onDelete={deleteStickyNote}
      />
    ),
  };

  const handlePaneClick = useCallback(() => {
    closePlatformChat();
    onPaneClickProp?.();
  }, [closePlatformChat, onPaneClickProp]);

  return (
    <div
      className="flex flex-col w-full h-[90vh]"
      onMouseDownCapture={() => closePlatformChat()}
    >
      {/* Header with search and actions */}
      <FlowEditorHeader
        agentFlowName={agentFlowName || "Create Orchestrator"}
        onSave={handleSaveFlow}
        onExport={handleExportFlow}
        onImport={handleImportFlow}
        hasUnsavedChanges={hasUnsavedChangesInternal}
        searchQuery={searchQuery}
        onSearchChange={setSearchQuery}
        nodes={nodes}
        stickynotes={stickynotes}
        onNodeSelect={handleNodeFocus}
        data={data}
        toolsList={toolsList}
        customAgent={customAgent}
        patterns={patterns}
        setNodes={setNodes}
        setEdges={setEdges}
        setStickynotes={setStickynotes}
        setHasUnsavedChanges={setHasUnsavedChanges}
        setOpenDialog={setOpenDialog}
        showMinimap={showMinimap}
        setShowMinimap={setShowMinimap}
        showToolbar={showToolbar}
        setShowToolbar={setShowToolbar}
        onMiniMapColorsChange={handleMiniMapColorsChange}
      />

      {/* ReactFlow canvas */}
      <div className="flex-grow relative overflow-hidden">
        <ReactFlow
          proOptions={proOptions}

          nodes={[...nodes, ...stickynotes]}
          nodeTypes={nodeTypes}
          nodesDraggable
          onNodesChange={onAllNodesChange}
          edges={edges}
          edgeTypes={edgeTypes}
          onEdgesChange={onEdgesChange}
          onConnect={onConnect}
          onNodeDragStart={onNodeDragStart}
          onNodeDragStop={onNodeDragStop}
          onSelectionChange={onSelectionChange}
          onPaneClick={handlePaneClick}
          onNodeClick={() => closePlatformChat()}

          selectNodesOnDrag={false}
          // elevateNodesOnSelect={true}
          multiSelectionKeyCode="Shift"
          selectionKeyCode="Shift"
          deleteKeyCode={null}
          maxZoom={1}
          minZoom={0.25}
          panOnScroll={true}
          colorMode={theme === "dark" ? "dark" : "light"}
          className="react-flow-container"
        >
          <Background
            gap={20}
            size={2}
          />
          {showMinimap && (
            <FlowMiniMap 
              theme={theme} 
              key={`minimap-${minimapKey}`} // Force re-render when colors change
            />
          )}
          {showToolbar && (
            <FlowControls
              // onDelete={deleteSelectedNodes}
              // onDeleteEdges={deleteSelectedEdges}
              onCopy={handleCopy}
              onPaste={handlePaste}
              onCut={handleCut}
              onUndo={undo}
              onRedo={redo}
              onSelectAll={handleSelectAll}
              canUndo={canUndo}
              canRedo={canRedo}
              selectedNodeIds={selectedNodeIds}
            // selectedEdgeIds={selectedEdgeIds}
            />
          )}
          <KeyboardShortcuts
            onDelete={deleteSelectedNodes}
            onDeleteEdges={deleteSelectedEdges}
            onCopy={handleCopy}
            onPaste={handlePaste}
            onCut={handleCut}
            onUndo={undo}
            onRedo={redo}
            onSelectAll={handleSelectAll}
            canUndo={canUndo}
            canRedo={canRedo}
            selectedNodeIds={selectedNodeIds}
            selectedEdgeIds={selectedEdgeIds}
            onSave={handleSaveClick}
          />
        </ReactFlow>
      </div>
    </div>
  );
};

const FlowEditorWithProvider: React.FC<FlowEditorProps> = (props) => {
  return (
    <ReactFlowProvider>
      <FlowEditor {...props} />
    </ReactFlowProvider>
  );
};

export default FlowEditorWithProvider;