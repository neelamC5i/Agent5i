import { useCallback } from 'react';
import { Node } from '@xyflow/react';

interface UseSelectionOperationsProps {
  nodes: Node[];
  stickynotes: Node[];
  setNodes: React.Dispatch<React.SetStateAction<Node[]>>;
  setStickynotes: React.Dispatch<React.SetStateAction<Node[]>>;
  setSelectedNodeIds: React.Dispatch<React.SetStateAction<string[]>>;
}

export function useSelectionOperations({
  nodes,
  stickynotes,
  setNodes,
  setStickynotes,
  setSelectedNodeIds
}: UseSelectionOperationsProps) {
  
  // Handle select all
  const handleSelectAll = useCallback(() => {
    const allNodeIds = [...nodes, ...stickynotes].map(node => node.id);
    setSelectedNodeIds(allNodeIds);

    // Update node selection states in ReactFlow
    const updatedNodes = [...nodes].map(node => ({
      ...node,
      selected: true
    }));
    const updatedStickynotes = [...stickynotes].map(note => ({
      ...note,
      selected: true
    }));

    setNodes(updatedNodes);
    setStickynotes(updatedStickynotes);
  }, [nodes, stickynotes, setNodes, setStickynotes, setSelectedNodeIds]);

  return {
    handleSelectAll
  };
}