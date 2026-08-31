import React, { useState } from 'react';
import {  Save, StickyNote, FileDown, FileUp } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Node } from '@xyflow/react';
import { Agent } from '../../../../../../../types/dashboard';
import { ToolList } from '../../../../../../../types/tools';
import { AgentPattern } from '../../../../pattern/types';
import { ForLoopEndNodeTemplate, StickyNoteNodeTemplate, UtilityNodesData } from '../../utilityNodesData';

// Import our new components
import FlowBreadcrumb from './header/FlowBreadcrumb';
import SearchBar from './header/SearchBar';
import NodesSheet from './header/NodesSheet';
import SettingsMenu from './header/SettingsMenu';
import HelpDialog from './header/HelpDialog';

interface FlowEditorHeaderProps {
  agentFlowName?: string | undefined;
  onSave: () => void;
  onExport: () => void;
  onImport: () => void;
  hasUnsavedChanges: boolean;
  searchQuery: string;
  onSearchChange: (query: string) => void;
  nodes: Node[];
  stickynotes: Node[];
  onNodeSelect: (nodeId: string) => void;
  // Props for agent/tool integration
  data?: any[];
  toolsList?: any[];
  customAgent?: any[];
  patterns?: AgentPattern[];
  setNodes?: React.Dispatch<React.SetStateAction<Node[]>>;
  setEdges?: React.Dispatch<React.SetStateAction<any[]>>;
  setStickynotes?: React.Dispatch<React.SetStateAction<Node[]>>;
  setHasUnsavedChanges?: React.Dispatch<React.SetStateAction<boolean>>;
  setOpenDialog?: React.Dispatch<React.SetStateAction<boolean>>;
  // Props for settings
  showMinimap: boolean;
  setShowMinimap: React.Dispatch<React.SetStateAction<boolean>>;
  showToolbar: boolean;
  setShowToolbar: React.Dispatch<React.SetStateAction<boolean>>;
  // Optional callback for minimap settings change
  onMiniMapColorsChange?: () => void;
}

const FlowEditorHeader: React.FC<FlowEditorHeaderProps> = ({
  agentFlowName,
  onSave,
  onExport,
  onImport,
  hasUnsavedChanges,
  searchQuery,
  onSearchChange,
  nodes,
  onMiniMapColorsChange,
  stickynotes,
  onNodeSelect,
  data = [],
  toolsList = [],
  customAgent = [],
  patterns = [],
  setNodes,
  setStickynotes,
  setHasUnsavedChanges,
  setOpenDialog,
  showMinimap,
  setShowMinimap,
  showToolbar,
  setShowToolbar
}) => {
  const [isSheetOpen, setIsSheetOpen] = useState(false);
  const [showHelpDialog, setShowHelpDialog] = useState(false);
  

  // Node management handlers
  const handleAddNode = (node: Agent) => {
    if (!setNodes) return;
    
    const lastNodePosition = nodes.length > 0 ? nodes[nodes.length - 1].position : { x: 30, y: 30 };

    const newNode = {
      id: `${nodes.length + 1}`,
      type: "custom",
      position: {
        x: lastNodePosition.x + 60,
        y: lastNodePosition.y + 90
      },
      selected: false, 
      data: {
        ...node,
        type: "agents",
        step: nodes.length + 1,
        user_input: "",
        interrupt: false,
        evaluatorSwitch: false,
        rules: node.rules || [],
        outputType: node.output_params || node.outputType || [],
        tools: node.tools || [],
        mcp_tools: node.mcp_tools || [],
        use_mcp_tools: node.use_mcp_tools || false,
        skills: node.skills || [],
      }
    };
    
    if (setHasUnsavedChanges) {
      setHasUnsavedChanges(true);
    }
    
    setNodes((prevNodes: any) => [...prevNodes, newNode]);
  };

  const handleAddTools = (node: ToolList) => {
    if (!setNodes) return;
    
    const lastNodePosition = nodes.length > 0 ? nodes[nodes.length - 1].position : { x: 30, y: 30 };
    const newNode = {
      id: `${nodes.length + 1}`,
      type: "custom",
      position: {
        x: lastNodePosition.x + 60,
        y: lastNodePosition.y + 90
      },
      selected: false,
      data: {
        ...node,
        type: "tools",
        interrupt: false,
        step: nodes.length + 1,
        user_input: ""
      }
    };
    
    if (setHasUnsavedChanges) {
      setHasUnsavedChanges(true);
    }
    
    setNodes((prevNodes: any) => [...prevNodes, newNode]);
  };

  const handleUtilityNode = (node: any) => {
    if (!setNodes) return;
    
    const lastNodePosition = nodes.length > 0 ? nodes[nodes.length - 1].position : { x: 30, y: 30 };

    // Check if this node type creates an end node
    if (node.type === 'for-loop-start' || node.createsEndNode) {
      // Generate IDs for the paired nodes
      const startNodeId = `${nodes.length + 1}`;
      const endNodeId = `${nodes.length + 2}`;

      // Create start node with reference to its end node
      const startNode = {
        id: startNodeId,
        type: 'for-loop-start',
        position: {
          x: lastNodePosition.x + 60,
          y: lastNodePosition.y + 90
        },
        selected: false,
        data: {
          ...node,
          step: nodes.length + 1,
          endNodeId: endNodeId  // Reference to paired end node
        }
      };

      // Create end node with reference to its start node
      const endNode = {
        id: endNodeId,
        type: 'for-loop-end',
        position: {
          x: lastNodePosition.x + 260,  // Position further to the right
          y: lastNodePosition.y + 90
        },
        data: {
          ...ForLoopEndNodeTemplate,
          step: nodes.length + 2,
          startNodeId: startNodeId  // Reference to paired start node
        }
      };

      if (setHasUnsavedChanges) {
        setHasUnsavedChanges(true);
      }
      
      // Add both nodes
      setNodes((prevNodes: any) => [...prevNodes, startNode, endNode]);
    }
    else {
      const newNode = {
        id: `${nodes.length + 1}`,
        type: node.type,
        position: {
          x: lastNodePosition.x + 60,
          y: lastNodePosition.y + 90
        },
        data: {
          ...node,
          step: nodes.length + 1,
        }
      };

      if (setHasUnsavedChanges) {
        setHasUnsavedChanges(true);
      }
      
      setNodes((prevNodes: any) => [...prevNodes, newNode]);
    }
  };

  const handleAddStickyNoteFromSheet = (node: any) => {
    if (!setStickynotes) return;
    
    const lastNodePosition = stickynotes.length > 0 ? stickynotes[stickynotes.length - 1].position : { x: 30, y: 30 };

    const newNode = {
      id: `note-${stickynotes.length + 1}`,
      type: "sticky-note",
      position: {
        x: lastNodePosition.x + 200,
        y: lastNodePosition.y + 100
      },
      zIndex: -1,
      selected: false,
      data: {
        ...node,
        title: node.title,
        label: node.description
      }
    };

    if (setHasUnsavedChanges) {
      setHasUnsavedChanges(true);
    }
    
    setStickynotes((prevNotes: any) => [...prevNotes, newNode]);
  };

  const handleAddPattern = (pattern: AgentPattern) => {
    if (!setNodes) return;
    
    const lastNodePosition = nodes.length > 0 ? nodes[nodes.length - 1].position : { x: 30, y: 30 };
    const currentStep = nodes.length + 1;
    
    // Determine if this is a sequential or supervisor pattern
    const isSequentialPattern = pattern.agent_type === 'custom-sequential' || 
                               pattern.pattern_type === 'sequential' ||
                               (pattern.nodes_config && pattern.nodes_config.length > 0);
    
    // Create appropriate pattern node based on type
    const patternNode = {
      id: `${currentStep}`,
      type: "custom",
      position: { 
        x: lastNodePosition.x + 60, 
        y: lastNodePosition.y + 90 
      },
      selected: false,
      data: {
        // Basic node properties
        id: pattern.id,
        name: pattern.name,
        description: pattern.description,
        type: "agents",
        agent_type: isSequentialPattern ? "custom-sequential" : "custom-supervisor",
        step: currentStep,
        user_input: "",
        interrupt: false,
        status: pattern.status || "inactive",
        
        // Pattern identification
        pattern_id: pattern.id,
        pattern_name: pattern.name,
        pattern_type: pattern.pattern_type || (isSequentialPattern ? 'sequential' : 'supervisor'),
        
        // Configuration based on pattern type
        ...(isSequentialPattern ? {
          // Sequential pattern configuration
          nodes_config: pattern.nodes_config || [],
          max_iterations: pattern.max_iterations || 15,
          logging_config: pattern.logging_config || {
            enable_file_logging: false,
            log_level: "INFO"
          },
          
          // For backward compatibility with CustomNode, use first node's data
          system_prompt: pattern.nodes_config?.[0]?.system_prompt || "",
          rules: pattern.nodes_config?.[0]?.rules || [],
          outputType: pattern.nodes_config?.[0]?.outputType || [],
          input_variables: pattern.nodes_config?.[0]?.input_variables || [],
          
          // Set image URL for sequential agent
          image_url: "https://agenthubv1azfiles.blob.core.windows.net/static/SequentialAgent.png"
        } : {
          // Supervisor pattern configuration  
          supervisor_config: {
            ...pattern.supervisor_config,
            // Ensure input_variables exist for the CustomNode component
            input_variables: pattern.supervisor_config.input_variables || []
          },
          workers_config: pattern.workers_config || [],
          max_iterations: pattern.max_iterations || 15,
          logging_config: pattern.logging_config || {
            enable_file_logging: false,
            log_level: "INFO"
          },
          
          // For backward compatibility with CustomNode
          system_prompt: pattern.supervisor_config.system_prompt || "",
          rules: pattern.supervisor_config.rules || [],
          outputType: pattern.supervisor_config.outputType || [],
          
          // Set image URL for supervisor agent
          image_url: "https://agenthubv1azfiles.blob.core.windows.net/static/SupervisorAgent.png"
        })
      }
    };
    
    if (setHasUnsavedChanges) {
      setHasUnsavedChanges(true);
    }
    
    // Add the pattern node
    setNodes((prevNodes: Node[]) => [...prevNodes, patternNode]);
  };

  const handleSaveClick = () => {
    if (setOpenDialog) {
      setOpenDialog(true);
    } else {
      onSave();
    }
  };

  return (
    <div className="w-full bg-background border-b border-border">
      <div className="px-4 py-2 flex items-center justify-between gap-2">
        {/* Left Section - Breadcrumb */}
        <FlowBreadcrumb 
          agentFlowName={agentFlowName} 
          hasUnsavedChanges={hasUnsavedChanges}
        />

        {/* Middle Section - Search */}
        <SearchBar 
          searchQuery={searchQuery} 
          onSearchChange={onSearchChange} 
          nodes={nodes} 
          stickynotes={stickynotes} 
          onNodeSelect={onNodeSelect} 
        />

        {/* Right Section - Actions */}
        <div className="flex items-center gap-2">
          {/* Add Agent/Tool Button with Sheet */}
          <NodesSheet 
            isOpen={isSheetOpen}
            setIsOpen={setIsSheetOpen}
            data={data}
            toolsList={toolsList}
            customAgent={customAgent}
            patterns={patterns}
            utilityNodes={UtilityNodesData}
            stickyNoteTemplate={StickyNoteNodeTemplate}
            onAddAgent={handleAddNode}
            onAddTool={handleAddTools}
            onAddUtilityNode={handleUtilityNode}
            onAddStickyNote={handleAddStickyNoteFromSheet}
            onAddPattern={handleAddPattern}
          />

          {/* Add Note Button */}
          <Button
            size="sm"
            variant="outline"
            className="flex items-center gap-1 rounded"
            onClick={() => handleAddStickyNoteFromSheet(StickyNoteNodeTemplate)}
            title='Add Sticky Note'
          >
            <StickyNote className="h-4 w-4" />
            <span className="hidden sm:inline">Note</span>
          </Button>

          {/* Settings Menu */}
          <SettingsMenu 
            showMinimap={showMinimap}
            setShowMinimap={setShowMinimap}
            showToolbar={showToolbar}
            setShowToolbar={setShowToolbar}
            onHelp={() => setShowHelpDialog(true)}
            onMiniMapColorsChange={onMiniMapColorsChange}
          />
          
          {/* Import Button */}
          <Button
            size="sm"
            variant="outline"
            className="flex items-center gap-1 rounded"
            onClick={onImport}
            title='Import Orchestrator'
          >
            <FileUp className="h-4 w-4" />
            <span className="hidden sm:inline">Import</span>
          </Button>

          {/* Export Button */}
          <Button
            size="sm"
            variant="outline"
            className="flex items-center gap-1 rounded"
            onClick={onExport}
            title='Export Orchestrator'
          >
            <FileDown className="h-4 w-4" />
            <span className="hidden sm:inline">Export</span>
          </Button>

          {/* Save Button */}
          <Button
            size="sm"
            variant="default"
            className="flex items-center gap-1 rounded"
            onClick={handleSaveClick}
            title='Save Orchestrator'
          >
            <Save className="h-4 w-4" />
            <span className="hidden sm:inline">Save</span>
          </Button>
        </div>
      </div>

      {/* Help Dialog */}
      <HelpDialog open={showHelpDialog} onOpenChange={setShowHelpDialog} />
    </div>
  );
};

export default FlowEditorHeader;