import { useCallback } from 'react';
import { Node, Edge } from '@xyflow/react';
import { deleteNodeAndRecalculate, findSourceNodes } from '../utils/nodeOperations';

interface UseNodeOperationsProps {
  nodes: Node[];
  edges: Edge[];
  stickynotes: Node[];
  setNodes: React.Dispatch<React.SetStateAction<Node[]>>;
  setEdges: React.Dispatch<React.SetStateAction<Edge[]>>;
  setStickynotes: React.Dispatch<React.SetStateAction<Node[]>>;
  setHasUnsavedChanges: (value: boolean) => void;
  setHasUnsavedChangesInternal: (value: boolean) => void;
  addToHistory: () => void;
}

export function useNodeOperations({
  nodes,
  edges,
  stickynotes,
  setNodes,
  setEdges,
  setStickynotes,
  setHasUnsavedChanges,
  setHasUnsavedChangesInternal,
  addToHistory
}: UseNodeOperationsProps) {

  // Delete a single node and its connected edges
  const deleteNodeAndEdges = useCallback((nodeId: string) => {
    const result = deleteNodeAndRecalculate(nodeId, nodes, edges);

    setHasUnsavedChanges(true);
    setHasUnsavedChangesInternal(true);
    setNodes(result.updatedNodes);
    setEdges(result.updatedEdges);

    // Add to history
    setTimeout(() => addToHistory(), 0);
  }, [nodes, edges, setNodes, setEdges, setHasUnsavedChanges, setHasUnsavedChangesInternal, addToHistory]);

  // Delete a sticky note
  const deleteStickyNote = useCallback((noteId: string) => {
    const updatedNotes = stickynotes.filter((note) => note.id !== noteId);

    setHasUnsavedChanges(true);
    setHasUnsavedChangesInternal(true);
    setStickynotes(updatedNotes);

    // Add to history
    setTimeout(() => addToHistory(), 0);
  }, [stickynotes, setStickynotes, setHasUnsavedChanges, setHasUnsavedChangesInternal, addToHistory]);

  // Delete selected nodes
  const deleteSelectedNodes = useCallback((nodeIds: string[]) => {
    let updatedNodes = [...nodes];
    let updatedEdges = [...edges];
    let updatedStickynotes = [...stickynotes];
    let hasChanges = false;
    
    // Separate sticky notes from regular nodes
    const stickyNoteIds: string[] = [];
    const regularNodeIds: string[] = [];
    
    nodeIds.forEach(nodeId => {
      if (nodeId.startsWith('note-') || stickynotes.some(note => note.id === nodeId)) {
        stickyNoteIds.push(nodeId);
      } else {
        regularNodeIds.push(nodeId);
      }
    });
    
    // Process regular nodes for deletion
    if (regularNodeIds.length > 0) {
      regularNodeIds.forEach(nodeId => {
        const result = deleteNodeAndRecalculate(nodeId, updatedNodes, updatedEdges);
        updatedNodes = result.updatedNodes;
        updatedEdges = result.updatedEdges;
      });
      hasChanges = true;
    }
    
    // Process sticky notes for deletion
    if (stickyNoteIds.length > 0) {
      updatedStickynotes = updatedStickynotes.filter(note => !stickyNoteIds.includes(note.id));
      hasChanges = true;
    }
    
    if (hasChanges) {
      setHasUnsavedChanges(true);
      setHasUnsavedChangesInternal(true);
      
      setNodes(updatedNodes);
      setEdges(updatedEdges);
      setStickynotes(updatedStickynotes);
      
      // Add to history
      setTimeout(() => addToHistory(), 0);
    }
  }, [nodes, edges, stickynotes, setNodes, setEdges, setStickynotes, setHasUnsavedChanges, setHasUnsavedChangesInternal, addToHistory]);

  // Delete selected edges
  const deleteSelectedEdges = useCallback((edgeIds: string[]) => {
    const updatedEdges = edges.filter(edge => !edgeIds.includes(edge.id));

    if (updatedEdges.length !== edges.length) {
      setHasUnsavedChanges(true);
      setHasUnsavedChangesInternal(true);
      setEdges(updatedEdges);

      // Add to history
      setTimeout(() => addToHistory(), 0);
    }
  }, [edges, setEdges, setHasUnsavedChanges, setHasUnsavedChangesInternal, addToHistory]);

  // Wrapper for findSourceNodes utility
  const findSourceNodesWrapper = useCallback((selectedNodeId: string) => {
    return findSourceNodes(selectedNodeId, nodes, edges);
  }, [nodes, edges]);

  return {
    deleteNodeAndEdges,
    deleteStickyNote,
    deleteSelectedNodes,
    deleteSelectedEdges,
    findSourceNodesWrapper
  };
}