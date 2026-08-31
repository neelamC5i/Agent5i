'use client';

import React, { useState, useCallback, useRef, useEffect } from 'react';
import type { NodeProps, NodeTypes } from '@xyflow/react';
import {
  ReactFlow,
  MiniMap,
  Background,
  useNodesState,
  useEdgesState,
  addEdge,
  Connection,
  Edge,
  Node,
  ReactFlowProvider,
  Panel
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import { useTheme } from 'next-themes';

import SupervisorNode from '../components/SupervisorNode';
import WorkerNode from '../components/WorkerNode';
import PatternHeader from '../components/PatternHeader';
import TemplateControls from '../components/TemplateControls';
import NodeToolbar from '../components/NodeToolbar';
import SavePatternDialog from '../components/SavePatternDialog';
import { AgentPattern, SupervisorConfig, WorkerConfig, PatternType } from '../types';
import {useRouter, useSearchParams} from "next/navigation";
import { patternService } from '../../../services/templates';
import { getPatternDefinition } from '../patternConstants';
import { useToast } from '@/hooks/use-toast';
// import { useUnsavedChangesWarning } from '@/hooks/useUnsavedChangesWarning';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";

// Ensure SupervisorNode and WorkerNode use correct NodeProps type
// If they use custom data, cast as React.FC<NodeProps>
const nodeTypes: NodeTypes = {
  supervisor: SupervisorNode as React.FC<NodeProps>,
  worker: WorkerNode as React.FC<NodeProps>,
  custom: WorkerNode as React.FC<NodeProps>, // Use WorkerNode for custom sequential nodes
};

const initialNodes: Node[] = [];
const initialEdges: Edge[] = [];

export default function AgentPatternBuilderPage() {
  const { toast } = useToast();
  const router = useRouter()
  const searchParams = useSearchParams();
  const patternId = searchParams.get('id');
  const patternType = searchParams.get('type') as PatternType;
  const isNewPattern = Boolean(!patternId && patternType);
  
  const [nodes, setNodes, onNodesChange] = useNodesState(initialNodes);
  const [edges, setEdges, onEdgesChange] = useEdgesState(initialEdges);
  const [selectedNode, setSelectedNode] = useState<Node | null>(null);
  const [hasUnsavedChanges, setHasUnsavedChanges] = useState(false);
  const [showMinimap, setShowMinimap] = useState(true);
  const [showGrid, setShowGrid] = useState(true);
  const [showNodeToolbar, setShowNodeToolbar] = useState(false);
  const [showSaveDialog, setShowSaveDialog] = useState(false);
  const [, setIsLoading] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  
  // Enable unsaved changes warning
  // useUnsavedChangesWarning(hasUnsavedChanges);
  
  // Confirmation dialog state
  const [showClearConfirm, setShowClearConfirm] = useState(false);
  const [showNodeDeleteConfirm, setShowNodeDeleteConfirm] = useState(false);
  const [nodeToDelete, setNodeToDelete] = useState<Node | null>(null);
  const [pattern, setPattern] = useState<AgentPattern>({
    name: '',
    description: '',
    pattern_type: patternType || 'supervisor',
    supervisor_config: {} as SupervisorConfig,
    workers_config: [],
    max_iterations: 15,
    logging_config: {
      enable_file_logging: false,
      log_file_path: '',
      log_level: 'INFO'
    },
    status: 'inactive'
  });
  const reactFlowWrapper = useRef<HTMLDivElement>(null);
  const [reactFlowInstance, setReactFlowInstance] = useState<any>(null);
  const { theme } = useTheme();

  // Get pattern definition from either URL parameter (for new patterns) or loaded pattern (for editing)
  const currentPatternType = pattern.pattern_type || 
    (pattern.agent_type === 'custom-sequential' ? 'sequential' : 
     pattern.agent_type === 'custom-supervisor' ? 'supervisor' : 
     patternType);
  const patternDefinition = currentPatternType ? getPatternDefinition(currentPatternType) : null;
  
  // Debug logging
  console.log('Current pattern type calculation:', {
    'pattern.pattern_type': pattern.pattern_type,
    'pattern.agent_type': pattern.agent_type,
    'patternType (from URL)': patternType,
    'currentPatternType': currentPatternType
  });

  // Load pattern if ID is provided
  useEffect(() => {
    const loadPattern = async () => {
      if (!patternId) return;
      
      try {
        setIsLoading(true);
        const loadedPattern = await patternService.getPattern(patternId, patternType);
        
        // Derive pattern_type from agent_type if not present and create updated pattern
        const updatedPattern = {
          ...loadedPattern,
          pattern_type: !loadedPattern.pattern_type && loadedPattern.agent_type
            ? (loadedPattern.agent_type === 'custom-sequential' ? 'sequential' as const
              : loadedPattern.agent_type === 'custom-supervisor' ? 'supervisor' as const
              : loadedPattern.pattern_type)
            : loadedPattern.pattern_type
        };
        
        console.log('Final pattern object:', updatedPattern);
        console.log('Pattern type:', updatedPattern.pattern_type, 'Agent type:', updatedPattern.agent_type);
        
        setPattern(updatedPattern);
        
        // Convert pattern to nodes and edges
        const patternNodes: Node[] = [];
        const patternEdges: Edge[] = [];
        
        // Handle sequential pattern
        if (updatedPattern.pattern_type === 'sequential' || updatedPattern.agent_type === 'custom-sequential') {
          // For sequential patterns, create nodes from nodes_config
          if (updatedPattern.nodes_config && updatedPattern.nodes_config.length > 0) {
            updatedPattern.nodes_config.forEach((nodeConfig: any, index: number) => {
              const sequentialNode: Node = {
                id: `sequential-${index + 1}`,
                type: 'custom',
                position: { x: 100 + (index * 250), y: 200 },
                data: {
                  ...updatedPattern,
                  label: nodeConfig.name || `Step ${index + 1}`,
                  step: index + 1,
                  name: nodeConfig.name,
                  description: nodeConfig.description,
                  system_prompt: nodeConfig.system_prompt,
                  model: nodeConfig.model,
                  temperature: nodeConfig.temperature,
                  tokens: nodeConfig.tokens,
                  tools: nodeConfig.tools,
                  rules: nodeConfig.rules,
                  input_variables: nodeConfig.input_variables,
                  outputType: nodeConfig.outputType
                }
              };
              patternNodes.push(sequentialNode);
              
              // Connect to previous node in sequence
              if (index > 0) {
                const edge: Edge = {
                  id: `edge-sequential-${index}-${index + 1}`,
                  source: patternNodes[index - 1].id,
                  target: sequentialNode.id,
                  type: 'default'
                };
                patternEdges.push(edge);
              }
            });
          }
        } else {
          // Handle supervisor pattern (existing logic)
          // Create supervisor node
          if (updatedPattern.supervisor_config) {
            const supervisorNode: Node = {
              id: 'supervisor-1',
              type: 'supervisor',
              position: { x: 250, y: 100 },
              data: {
                label: 'Supervisor Agent',
                config: updatedPattern.supervisor_config,
                patternType: updatedPattern.pattern_type
              }
            };
            patternNodes.push(supervisorNode);
          }
          
          // Create worker nodes
          updatedPattern.workers_config?.forEach((worker: any, index: number) => {
            const workerNode: Node = {
              id: `worker-${index + 1}`,
              type: 'worker',
              position: { x: 100 + (index * 200), y: 300 },
              data: {
                label: worker.name || 'Worker Agent',
                config: worker,
                patternType: updatedPattern.pattern_type
              }
            };
            patternNodes.push(workerNode);
            
            // Connect worker to supervisor
            if (patternNodes[0]) {
              const edge: Edge = {
                id: `edge-supervisor-worker-${index + 1}`,
                source: patternNodes[0].id,
                target: workerNode.id,
                type: 'default'
              };
              patternEdges.push(edge);
            }
          });
        }
        
        setNodes(patternNodes);
        setEdges(patternEdges);
      } catch (error) {
        console.error('Error loading pattern:', error);
        toast({
          title: "Error",
          description: "Failed to load pattern. Redirecting to patterns list.",
          variant: "destructive",
          duration: 3000
        });
        router.push('/agentbuilder');
      } finally {
        setIsLoading(false);
      }
    };

    loadPattern();
  }, [patternId, router, setNodes, setEdges, patternType, toast]);

  // Update existing nodes with pattern type information
  useEffect(() => {
    if (pattern.pattern_type) {
      setNodes((prevNodes) =>
        prevNodes.map((node) => ({
          ...node,
          data: {
            ...node.data,
            patternType: pattern.pattern_type
          }
        }))
      );
    }
  }, [pattern.pattern_type, setNodes]);

  // Validation functions
  const validateConnection = useCallback((params: Edge | Connection): boolean => {
    if (!patternDefinition) return true;

    const sourceNode = nodes.find(n => n.id === params.source);
    const targetNode = nodes.find(n => n.id === params.target);
    
    if (!sourceNode || !targetNode) return false;

    if (pattern.pattern_type === 'supervisor') {
      // In supervisor pattern: only supervisor can connect to workers
      if (sourceNode.type === 'worker' && targetNode.type === 'worker') {
        toast({
          title: "Invalid Connection",
          description: "In Supervisor pattern, workers cannot connect directly to each other. Only supervisor can connect to workers.",
          variant: "destructive",
          duration: 4000
        });
        return false;
      }
    } else if (pattern.pattern_type === 'sequential') {
      // In sequential pattern: only linear connections allowed
      const sourceConnections = edges.filter(e => e.source === params.source).length;
      const targetConnections = edges.filter(e => e.target === params.target).length;
      
      if (sourceConnections >= 1) {
        toast({
          title: "Invalid Connection",
          description: "In Sequential pattern, each agent can only have one output connection.",
          variant: "destructive",
          duration: 3000
        });
        return false;
      }
      if (targetConnections >= 1) {
        toast({
          title: "Invalid Connection",
          description: "In Sequential pattern, each agent can only have one input connection.",
          variant: "destructive",
          duration: 3000
        });
        return false;
      }
    }

    return true;
  }, [patternDefinition, nodes, edges, pattern.pattern_type, toast]);

  const validateNodeCreation = useCallback((type: string): boolean => {
    if (!patternDefinition) return true;

    const currentWorkerCount = nodes.filter(n => n.type === 'worker').length;
    const currentSupervisorCount = nodes.filter(n => n.type === 'supervisor').length;

    if (type === 'supervisor' && currentSupervisorCount >= 1 && pattern.pattern_type === 'supervisor') {
      toast({
        title: "Pattern Limit Exceeded",
        description: "Supervisor pattern allows only one supervisor agent.",
        variant: "destructive",
        duration: 3000
      });
      return false;
    }

    if (type === 'worker' && currentWorkerCount >= patternDefinition.restrictions.maxWorkers) {
      toast({
        title: "Pattern Limit Exceeded",
        description: `Maximum number of worker agents (${patternDefinition.restrictions.maxWorkers}) reached for this pattern.`,
        variant: "destructive",
        duration: 3000
      });
      return false;
    }

    if (type === 'supervisor' && pattern.pattern_type === 'sequential') {
      toast({
        title: "Invalid Node Type",
        description: "Sequential pattern does not allow supervisor agents.",
        variant: "destructive",
        duration: 3000
      });
      return false;
    }

    return true;
  }, [patternDefinition, nodes, pattern.pattern_type, toast]);

  const onConnect = useCallback(
    (params: Edge | Connection) => {
      if (validateConnection(params)) {
        setEdges((eds) => addEdge(params, eds));
        setHasUnsavedChanges(true);
      }
    },
    [setEdges, validateConnection]
  );

  const onInit = useCallback((instance: any) => {
    setReactFlowInstance(instance);
  }, []);

  const onDragOver = useCallback((event: React.DragEvent) => {
    event.preventDefault();
    event.dataTransfer.dropEffect = 'move';
  }, []);

  const onDrop = useCallback(
    (event: React.DragEvent) => {
      event.preventDefault();

      const type = event.dataTransfer.getData('application/reactflow');

      if (typeof type === 'undefined' || !type) {
        return;
      }

      if (!reactFlowInstance || !reactFlowWrapper.current) return;

      // Validate node creation based on pattern restrictions
      if (!validateNodeCreation(type)) {
        return;
      }

      const position = reactFlowInstance.screenToFlowPosition({
        x: event.clientX,
        y: event.clientY,
      });

      let newNode: Node;

      if (pattern.pattern_type === 'sequential' || pattern.agent_type === 'custom-sequential') {
        // For sequential patterns, create custom nodes with step numbers
        const existingSequentialNodes = nodes.filter(n => n.type === 'custom');
        const nextStep = existingSequentialNodes.length + 1;
        
        newNode = {
          id: `sequential-${Date.now()}`,
          type: 'custom',
          position,
          data: {
            label: `Step ${nextStep}`,
            step: nextStep,
            agent_type: 'custom-sequential',
            pattern_type: 'sequential',
            name: `Step ${nextStep}`,
            description: '',
            system_prompt: 'You are a sequential agent. Process the input and provide output for the next step.',
            model: { input: 'gpt-4o' },
            temperature: 0.7,
            tokens: 2000,
            tools: [],
            use_mcp_tools: false,
            mcp_tools: [],
            rules: [],
            input_variables: [],
            outputType: [
              {
                outputKey: 'result',
                outputKeyType: 'str',
                outputDescription: 'The processing result'
              }
            ],
            nodes_config: pattern.nodes_config || []
          },
        };
        
        // Add the new node config to the pattern's nodes_config
        const updatedNodesConfig = [...(pattern.nodes_config || [])];
        updatedNodesConfig.push({
          name: `Step ${nextStep}`,
          description: '',
          system_prompt: 'You are a sequential agent. Process the input and provide output for the next step.',
          model: { input: 'gpt-4o' },
          temperature: 0.7,
          tokens: 2000,
          tools: [],
          use_mcp_tools: false,
          mcp_tools: [],
          rules: [],
          input_variables: [],
          outputType: [
            {
              outputKey: 'result',
              outputKeyType: 'str',
              outputDescription: 'The processing result'
            }
          ]
        });
        
        setPattern(prev => ({ ...prev, nodes_config: updatedNodesConfig }));
      } else {
        // Regular supervisor/worker pattern
        newNode = {
          id: `${type}-${Date.now()}`,
          type,
          position,
          data: {
            label: type === 'supervisor' ? 'Supervisor Agent' : 'Worker Agent',
            config: type === 'supervisor' ? getDefaultSupervisorConfig() : getDefaultWorkerConfig(),
            patternType: pattern.pattern_type
          },
        };
      }

      setNodes((nds) => nds.concat(newNode));
      setHasUnsavedChanges(true);
    },
    [reactFlowInstance, setNodes, validateNodeCreation, pattern.pattern_type, pattern.agent_type, nodes, pattern.nodes_config]
  );

  const onNodeClick = useCallback((event: React.MouseEvent, node: Node) => {
    setSelectedNode(node);
    setShowNodeToolbar(true);
  }, []);

  const closeNodeToolbar = useCallback(() => {
    setShowNodeToolbar(false);
    setSelectedNode(null);
  }, []);

  const updateNodeData = useCallback((nodeId: string, data: any) => {
    setNodes((nds) => {
      const updatedNodes = nds.map((node) =>
        node.id === nodeId ? { ...node, data: { ...node.data, ...data } } : node
      );
      
      // Update selectedNode if it's the one being modified
      if (selectedNode && selectedNode.id === nodeId) {
        const updatedNode = updatedNodes.find(n => n.id === nodeId);
        if (updatedNode) {
          setSelectedNode(updatedNode);
        }
      }
      
      return updatedNodes;
    });
    setHasUnsavedChanges(true);
  }, [setNodes, selectedNode]);

  const savePattern = useCallback(() => {
    // Extract configuration from nodes
    const supervisorNode = nodes.find(n => n.type === 'supervisor');
    const sequentialNodes = nodes.filter(n => n.type === 'custom' || n.data?.agent_type === 'custom-sequential');

    if (pattern.pattern_type === 'sequential' || pattern.agent_type === 'custom-sequential') {
      // For sequential patterns, check if we have at least one sequential node
      if (sequentialNodes.length > 0) {
        setShowSaveDialog(true);
      } else {
        toast({
          title: "Validation Error",
          description: "Please add at least one agent to save the sequential pattern.",
          variant: "destructive",
          duration: 3000
        });
      }
    } else {
      // For supervisor patterns, check if we have a supervisor
      if (supervisorNode) {
        setShowSaveDialog(true);
      } else {
        toast({
          title: "Validation Error",
          description: "Please add at least one supervisor agent to save the pattern.",
          variant: "destructive",
          duration: 3000
        });
      }
    }
  }, [nodes, pattern.pattern_type, pattern.agent_type, toast]);

  const handleSavePattern = useCallback(async (patternData: Partial<AgentPattern>) => {
    // Extract nodes for all pattern types
    const supervisorNode = nodes.find(n => n.type === 'supervisor');
    const workerNodes = nodes.filter(n => n.type === 'worker');
    const sequentialNodes = nodes.filter(n => n.type === 'custom');
    
    // Always prepare all three config types for backend compatibility
    const nodes_config = sequentialNodes
      .sort((a, b) => {
        const stepA = typeof a.data?.step === 'number' ? a.data.step : 0;
        const stepB = typeof b.data?.step === 'number' ? b.data.step : 0;
        return stepA - stepB;
      })
      .map(node => ({
        name: node.data?.name || '',
        description: node.data?.description || '',
        system_prompt: node.data?.system_prompt || '',
        model: node.data?.model || { input: 'gpt-4o' },
        temperature: node.data?.temperature || 0.7,
        tokens: node.data?.tokens || 2000,
        tools: node.data?.tools || [],
        use_mcp_tools: node.data?.use_mcp_tools || false,
        mcp_tools: node.data?.mcp_tools || [],
        rules: node.data?.rules || [],
        input_variables: node.data?.input_variables || [],
        outputType: node.data?.outputType || []
      }));

    const supervisor_config = supervisorNode?.data.config || pattern.supervisor_config;
    const workers_config = workerNodes.map(node => node.data.config);

    let updatedPattern: any;
    
    if (pattern.pattern_type === 'sequential' || pattern.agent_type === 'custom-sequential') {
      // Handle sequential pattern - include all configs for backend compatibility
      updatedPattern = {
        ...pattern,
        ...patternData,
        agent_type: 'custom-sequential',
        pattern_type: 'sequential',
        nodes_config,
        supervisor_config,
        workers_config
      };
    } else {
      // Handle supervisor pattern - include all configs for backend compatibility
      updatedPattern = {
        ...pattern,
        ...patternData,
        supervisor_config,
        workers_config,
        nodes_config
      };
    }
    
    try {
      setIsSaving(true);
      let savedPattern: AgentPattern;
      
      if (patternId) {
        // Update existing pattern
        savedPattern = await patternService.updatePattern(patternId, updatedPattern);
      } else {
        // Create new pattern
        savedPattern = await patternService.createPattern(updatedPattern);
      }
      
      setPattern(savedPattern);
      setHasUnsavedChanges(false);
      toast({
        title: "Success",
        description: "Pattern saved successfully!",
        duration: 2000
      });
    } catch (error) {
      console.error('Error saving pattern:', error);
      toast({
        title: "Error",
        description: "Failed to save pattern. Please try again.",
        variant: "destructive",
        duration: 3000
      });
    } finally {
      setIsSaving(false);
      router.push(`/agentbuilder`);
    }
  }, [nodes, pattern, patternId, router, toast]);

  const clearCanvas = useCallback(() => {
    setShowClearConfirm(true);
  }, []);

  const confirmClearCanvas = () => {
    setNodes([]);
    setEdges([]);
    setSelectedNode(null);
    setHasUnsavedChanges(false);
    setPattern({
      name: '',
      description: '',
      supervisor_config: {} as SupervisorConfig,
        workers_config: [],
        max_iterations: 15,
        logging_config: {
          enable_file_logging: false,
          log_file_path: '',
          log_level: 'INFO'
        },
        status: 'inactive'
      });
    setShowClearConfirm(false);
  };

  const handleDeleteNode = useCallback((nodeId: string) => {
    // Prevent opening multiple delete dialogs
    if (showNodeDeleteConfirm || showClearConfirm || showSaveDialog) {
      return;
    }
    
    const node = nodes.find(n => n.id === nodeId);
    if (node) {
      setNodeToDelete(node);
      setShowNodeDeleteConfirm(true);
    }
  }, [nodes, showNodeDeleteConfirm, showClearConfirm, showSaveDialog]);

  const confirmDeleteNode = () => {
    if (!nodeToDelete) return;
    
    // Remove node and its connected edges
    setNodes(nodes => nodes.filter(n => n.id !== nodeToDelete.id));
    setEdges(edges => edges.filter(e => e.source !== nodeToDelete.id && e.target !== nodeToDelete.id));
    
    // Clear selection if deleted node was selected
    if (selectedNode?.id === nodeToDelete.id) {
      setSelectedNode(null);
      setShowNodeToolbar(false);
    }

    setHasUnsavedChanges(true);
    setShowNodeDeleteConfirm(false);
    setNodeToDelete(null);
    
    toast({
      title: "Success",
      description: "Node deleted successfully.",
      duration: 2000
    });
  };

  // Handle keyboard shortcuts
  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      // Check if the target is an input or textarea element
      const target = event.target as HTMLElement;
      if (
        target.tagName === 'INPUT' ||
        target.tagName === 'TEXTAREA' ||
        target.isContentEditable
      ) {
        return; // Don't capture keyboard shortcuts when typing in form elements
      }
      
      // Don't handle keyboard shortcuts when any dialog is open
      if (showClearConfirm || showNodeDeleteConfirm || showSaveDialog) {
        return;
      }
      
      if ((event.key === 'Delete' || event.key === 'Backspace') && selectedNode) {
        event.preventDefault(); // Prevent ReactFlow's default deletion
        event.stopPropagation();
        handleDeleteNode(selectedNode.id);
      }
    };

    // Use capture phase to intercept events before ReactFlow handles them
    window.addEventListener('keydown', handleKeyDown, true);
    return () => {
      window.removeEventListener('keydown', handleKeyDown, true);
    };
  }, [selectedNode, handleDeleteNode, showClearConfirm, showNodeDeleteConfirm, showSaveDialog]);

  return (
    <div className="flex flex-col w-full h-[90vh]">
      <ReactFlowProvider>
        {/* Header */}
        <PatternHeader 
          template={pattern}
          setTemplate={setPattern}
          onSave={savePattern}
          onClear={clearCanvas}
          hasUnsavedChanges={hasUnsavedChanges}
          patternType={pattern.pattern_type}
          isNewPattern={isNewPattern}
        />
        
        <div className="flex flex-1 overflow-hidden">
          {/* Main canvas area */}
          <div className="flex-1 relative" ref={reactFlowWrapper}>
            <ReactFlow
              nodes={nodes}
              edges={edges}
              onNodesChange={onNodesChange}
              onEdgesChange={onEdgesChange}
              onConnect={onConnect}
              onInit={onInit}
              onDrop={onDrop}
              onDragOver={onDragOver}
              onNodeClick={onNodeClick}
              nodeTypes={nodeTypes}
              fitView
              colorMode={theme === "dark" ? "dark" : "light"}
              className="react-flow-container"
              maxZoom={1.25}
              minZoom={0.25}
              deleteKeyCode={null}
              
              panOnScroll={true}
            >
              {showGrid && (
                <Background
                  gap={20}
                  size={2}
                  variant={"dots" as any}
                />
              )}
              {showMinimap && <MiniMap />}
              <TemplateControls
                showMinimap={showMinimap}
                setShowMinimap={setShowMinimap}
                showGrid={showGrid}
                setShowGrid={setShowGrid}
              />
              <Panel position="top-left" className="bg-background border border-border p-3 rounded-lg shadow-md z-[1000]">
                <div className="space-y-2">
                  <h3 className="font-semibold text-xs text-foreground">Agent Types</h3>
                  <p className="text-xs text-muted-foreground">Drag and drop to add</p>
                  {(pattern.pattern_type !== 'sequential') && (
                    <div
                      className="px-3 py-2 bg-muted hover:bg-muted/80 border border-blue-200 dark:border-blue-800 text-foreground rounded cursor-pointer text-xs transition-all duration-200 flex items-center gap-2 hover:shadow-sm"
                      onDragStart={(event) => event.dataTransfer.setData('application/reactflow', 'supervisor')}
                      draggable
                    >
                      <div className="w-4 h-4 rounded-full bg-blue-100 dark:bg-blue-900 flex items-center justify-center">
                        <span className="text-[10px]">🤖</span>
                      </div>
                      <span>Supervisor</span>
                    </div>
                  )}
                  <div
                    className="px-3 py-2 bg-muted hover:bg-muted/80 border border-green-200 dark:border-green-800 text-foreground rounded cursor-pointer text-xs transition-all duration-200 flex items-center gap-2 hover:shadow-sm"
                    onDragStart={(event) => event.dataTransfer.setData('application/reactflow', 'worker')}
                    draggable
                  >
                    <div className="w-4 h-4 rounded-full bg-green-100 dark:bg-green-900 flex items-center justify-center">
                      <span className="text-[10px]">👷</span>
                    </div>
                    <span>Worker</span>
                  </div>
                </div>
              </Panel>

            </ReactFlow>
          </div>
          
          {/* Properties Panel */}
          {/* <div className="w-80 bg-background border-l border-border flex-shrink-0">
            <TemplateProperties 
              selectedNode={null}
              updateNodeData={updateNodeData}
              template={template}
              setTemplate={setTemplate}
            />
          </div> */}
        </div>
        
        {/* Node Toolbar Dialog */}
        <NodeToolbar
          node={selectedNode}
          nodes={nodes}
          onClose={closeNodeToolbar}
          onUpdateNode={updateNodeData}
          onDeleteNode={handleDeleteNode}
          isVisible={showNodeToolbar}
        />
      </ReactFlowProvider>
      
      {/* Save Pattern Dialog */}
      <SavePatternDialog
        isOpen={showSaveDialog}
        onClose={() => { setShowSaveDialog(false);}}
        onSave={handleSavePattern}
        currentTemplate={pattern}
        isSaving={isSaving}
      />
      
      {/* Clear Canvas Confirmation Dialog */}
      <Dialog open={showClearConfirm} onOpenChange={setShowClearConfirm}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Clear Canvas</DialogTitle>
            <DialogDescription>
              Are you sure you want to clear the canvas? This will remove all nodes and reset the pattern. This action cannot be undone.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setShowClearConfirm(false)}>
              Cancel
            </Button>
            <Button onClick={confirmClearCanvas} className="bg-destructive text-destructive-foreground hover:bg-destructive/90">
              Clear Canvas
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
      
      {/* Node Delete Confirmation Dialog */}
      <Dialog open={showNodeDeleteConfirm} onOpenChange={(open) => {
        if (!open) {
          setShowNodeDeleteConfirm(false);
          setNodeToDelete(null);
        }
      }}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Delete Node</DialogTitle>
            <DialogDescription>
              Are you sure you want to delete this {nodeToDelete?.type === 'supervisor' ? 'supervisor' : 'worker'} node? This action cannot be undone.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => {
              setShowNodeDeleteConfirm(false);
              setNodeToDelete(null);
            }}>
              Cancel
            </Button>
            <Button onClick={confirmDeleteNode} className="bg-destructive text-destructive-foreground hover:bg-destructive/90">
              Delete Node
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

function getDefaultSupervisorConfig(): SupervisorConfig {
  return {
    system_prompt: 'You are a supervisor managing workflows. Route tasks to specialized workers or respond directly when appropriate.',
    model: { input: 'gpt-4o' },
    temperature: 0,
    tokens: 2000,
    rules: [],
    tools: [],
    use_mcp_tools: false,
    mcp_tools: [],
    outputType: [
      {
        outputKey: 'decision',
        outputKeyType: 'str',
        outputDescription: 'The supervisor\'s routing decision or direct response'
      }
    ],
    input_variables: []
  };
}

function getDefaultWorkerConfig(): WorkerConfig {
  return {
    name: 'worker',
    description: 'A specialized worker agent',
    system_prompt: 'You are a specialized worker. Complete the assigned tasks efficiently.',
    model: { input: 'gpt-4o' },
    temperature: 0.7,
    tokens: 3000,
    tools: [],
    use_mcp_tools: false,
    mcp_tools: [],
    rules: [],
    input_variables: [],
    outputType: [
      {
        outputKey: 'result',
        outputKeyType: 'str',
        outputDescription: 'The worker\'s output'
      }
    ]
  };
}