import { useCallback, useState } from 'react';
import { Node, Edge } from '@xyflow/react';

interface UseClipboardOperationsProps {
  nodes: Node[];
  edges: Edge[];
  stickynotes: Node[];
  setNodes: React.Dispatch<React.SetStateAction<Node[]>>;
  setEdges: React.Dispatch<React.SetStateAction<Edge[]>>;
  setStickynotes: React.Dispatch<React.SetStateAction<Node[]>>;
  selectedNodeIds: string[];
  setSelectedNodeIds: React.Dispatch<React.SetStateAction<string[]>>;
  setHasUnsavedChanges: (value: boolean) => void;
  setHasUnsavedChangesInternal: (value: boolean) => void;
  addToHistory: () => void;
  deleteSelectedNodes: (nodeIds: string[]) => void;
}

export function useClipboardOperations({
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
  deleteSelectedNodes,
}: UseClipboardOperationsProps) {
  // Clipboard state for copy/paste
  const [clipboard, setClipboard] = useState<{ nodes: Node[], edges: Edge[], stickynotes: Node[] } | null>(null);

  // Handle copy operation
  const handleCopy = useCallback(() => {
    if (selectedNodeIds.length === 0) return;

    // Get selected nodes
    const nodesToCopy = nodes.filter(node => selectedNodeIds.includes(node.id));

    // Get selected sticky notes
    const stickynotesToCopy = stickynotes.filter(note => selectedNodeIds.includes(note.id));

    // Get edges between selected nodes
    const edgesToCopy = edges.filter(
      edge =>
        selectedNodeIds.includes(edge.source) &&
        selectedNodeIds.includes(edge.target)
    );

    // Save to clipboard
    setClipboard({ nodes: nodesToCopy, edges: edgesToCopy, stickynotes: stickynotesToCopy });
  }, [nodes, edges, stickynotes, selectedNodeIds]);

  // Handle paste operation
  const handlePaste = useCallback(() => {
    if (!clipboard) return;

    // Create a mapping for new IDs to avoid duplicates
    const idMapping: Record<string, string> = {};

    // Get highest step number from existing nodes for incrementing
    const highestStep = Math.max(
      0,
      ...nodes.map(n => n.data?.step !== undefined ? Number(n.data.step) : 0)
    );
    
    // Create copies of nodes with new IDs and positions
    const newNodes = clipboard.nodes.map((node, index) => {
      const newId = `${node.id}-copy-${Date.now()}-${Math.random().toString(36).substr(2, 5)}`;
      idMapping[node.id] = newId;

      return {
        ...node,
        id: newId,
        position: {
          x: node.position.x + 50,
          y: node.position.y + 50
        },
        data: {
          ...node.data,
          // Update step number if it exists - simply use highest step + index + 1
          ...(node.data?.step !== undefined && {
            step: highestStep + index + 1
          })
        },
        selected: true
      };
    });

    // Create copies of sticky notes with new IDs and positions
    const newStickyNotes = clipboard.stickynotes.map(note => {
      const newId = `${note.id}-copy-${Date.now()}-${Math.random().toString(36).substr(2, 5)}`;
      idMapping[note.id] = newId;

      return {
        ...note,
        id: newId,
        position: {
          x: note.position.x + 50,
          y: note.position.y + 50
        },
        selected: true
      };
    });

    // Create copies of edges with updated source/target
    const newEdges = clipboard.edges.map(edge => ({
      ...edge,
      id: `${edge.id}-copy-${Date.now()}`,
      source: idMapping[edge.source],
      target: idMapping[edge.target]
    }));

    // Add to the flow
    setNodes(prev => [...prev, ...newNodes]);
    setStickynotes(prev => [...prev, ...newStickyNotes]);
    setEdges(prev => [...prev, ...newEdges]);
    setHasUnsavedChanges(true);
    setHasUnsavedChangesInternal(true);
    
    // Select all newly pasted items
    setSelectedNodeIds([...newNodes.map(node => node.id), ...newStickyNotes.map(note => note.id)]);

    // Add to history
    setTimeout(() => addToHistory(), 0);
  }, [clipboard, nodes, setNodes, setStickynotes, setEdges, setHasUnsavedChanges, setHasUnsavedChangesInternal, setSelectedNodeIds, addToHistory]);

  // Handle cut operation
  const handleCut = useCallback(() => {
    if (selectedNodeIds.length === 0) return;

    // First copy
    handleCopy();

    // Then delete
    deleteSelectedNodes(selectedNodeIds);
  }, [selectedNodeIds, handleCopy, deleteSelectedNodes]);

  return {
    handleCopy,
    handlePaste,
    handleCut
  };
}