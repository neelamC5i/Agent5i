import { useCallback } from 'react';
import { Node, Edge, useReactFlow } from '@xyflow/react';

interface UseFileOperationsProps {
  nodes: Node[];
  edges: Edge[];
  stickynotes: Node[];
  agentFlowName?: string;
  setNodes: React.Dispatch<React.SetStateAction<Node[]>>;
  setEdges: React.Dispatch<React.SetStateAction<Edge[]>>;
  setStickynotes: React.Dispatch<React.SetStateAction<Node[]>>;
  setHasUnsavedChanges: (value: boolean) => void;
  setHasUnsavedChangesInternal: (value: boolean) => void;
  addToHistory: () => void;
}

export function useFileOperations({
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
}: UseFileOperationsProps) {
  const reactFlowInstance = useReactFlow();

  // Export to JSON
  const handleExportFlow = useCallback(() => {
    if (reactFlowInstance) {
      const flowExport = {
        nodes: nodes,
        edges: edges,
        stickyNotes: stickynotes,
        viewport: {
          x: reactFlowInstance.getViewport().x,
          y: reactFlowInstance.getViewport().y,
          zoom: reactFlowInstance.getViewport().zoom
        }
      };

      const jsonString = JSON.stringify(flowExport, null, 2);
      const blob = new Blob([jsonString], { type: 'application/json' });
      const url = URL.createObjectURL(blob);

      const link = document.createElement('a');
      link.download = `workflow-${agentFlowName || 'untitled'}-${new Date().toISOString().slice(0, 10)}.json`;
      link.href = url;
      link.click();
      URL.revokeObjectURL(url);
    }
  }, [reactFlowInstance, nodes, edges, stickynotes, agentFlowName]);

  // Import from JSON
  const handleImportFlow = useCallback(() => {
    const input = document.createElement('input');
    input.type = 'file';
    input.accept = 'application/json';

    input.onchange = (e: Event) => {
      const target = e.target as HTMLInputElement;
      const file = target.files?.[0];

      if (file) {
        const reader = new FileReader();
        reader.onload = (event) => {
          try {
            const flowData = JSON.parse(event.target?.result as string);

            if (flowData.nodes && flowData.edges) {
              setNodes(flowData.nodes);
              setEdges(flowData.edges);

              if (Array.isArray(flowData.stickyNotes)) {
                setStickynotes(flowData.stickyNotes);
              } else if (Array.isArray(flowData.workflow?.stickyNotes)) {
                setStickynotes(flowData.workflow.stickyNotes);
              } else {
                setStickynotes([]);
              }

              if (flowData.viewport && reactFlowInstance) {
                const { x, y, zoom } = flowData.viewport;
                reactFlowInstance.setViewport({ x, y, zoom });
              }

              setHasUnsavedChanges(true);
              setHasUnsavedChangesInternal(true);
              setTimeout(() => addToHistory(), 0);
            } else {
              console.error('Invalid flow data format');
            }
          } catch (error) {
            console.error('Error parsing flow JSON:', error);
          }
        };
        reader.readAsText(file);
      }
    };

    input.click();
  }, [setNodes, setEdges, setStickynotes, setHasUnsavedChanges, setHasUnsavedChangesInternal, addToHistory, reactFlowInstance]);

  // Save workflow
  const handleSaveFlow = useCallback(() => {
    if (reactFlowInstance) {
      console.log('Saving workflow:', reactFlowInstance.toObject());
      setHasUnsavedChanges(false);
      setHasUnsavedChangesInternal(false);
    }
  }, [reactFlowInstance, setHasUnsavedChanges, setHasUnsavedChangesInternal]);

  return {
    handleExportFlow,
    handleImportFlow,
    handleSaveFlow
  };
}