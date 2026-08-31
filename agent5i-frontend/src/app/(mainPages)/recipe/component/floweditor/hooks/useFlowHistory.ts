import { useCallback, useState, useEffect } from 'react';
import { Node, Edge } from '@xyflow/react';
import debounce from 'lodash.debounce';

export type HistoryState = {
  nodes: Node[];
  edges: Edge[];
  stickynotes: Node[];
};

// Maximum history stack size
const MAX_HISTORY_SIZE = 50;

export function useFlowHistory(
  nodes: Node[],
  edges: Edge[],
  stickynotes: Node[],
  setNodes: React.Dispatch<React.SetStateAction<Node[]>>,
  setEdges: React.Dispatch<React.SetStateAction<Edge[]>>,
  setStickynotes: React.Dispatch<React.SetStateAction<Node[]>>,
  setHasUnsavedChanges: React.Dispatch<React.SetStateAction<boolean>>
) {
  const [history, setHistory] = useState<HistoryState[]>([]);
  const [historyIndex, setHistoryIndex] = useState(-1);
  const [ignoreHistoryOnce, setIgnoreHistoryOnce] = useState(false);
  const [isDragging, setIsDragging] = useState(false);

  // Add initial state to history when component mounts
  useEffect(() => {
    if (history.length === 0) {
      setHistory([{ nodes, edges, stickynotes }]);
      setHistoryIndex(0);
    }
  }, []);

  // Regular addToHistory function for immediate updates
  const addToHistory = useCallback(() => {
    if (ignoreHistoryOnce) {
      setIgnoreHistoryOnce(false);
      return;
    }

    const newState: HistoryState = {
      nodes: JSON.parse(JSON.stringify(nodes)),
      edges: JSON.parse(JSON.stringify(edges)),
      stickynotes: JSON.parse(JSON.stringify(stickynotes))
    };

    // If we're not at the end of history, truncate future states
    const newHistory = history.slice(0, historyIndex + 1);
    
    // Limit history size if needed
    if (newHistory.length >= MAX_HISTORY_SIZE) {
      newHistory.shift(); // Remove oldest entry
    }
    
    setHistory([...newHistory, newState]);
    setHistoryIndex(newHistory.length);
  }, [nodes, edges, stickynotes, history, historyIndex, ignoreHistoryOnce]);

  // Create a debounced version of addToHistory
  const debouncedAddToHistory = useCallback(
    debounce(() => {
      if (ignoreHistoryOnce) {
        setIgnoreHistoryOnce(false);
        return;
      }

      const newState: HistoryState = {
        nodes: JSON.parse(JSON.stringify(nodes)),
        edges: JSON.parse(JSON.stringify(edges)),
        stickynotes: JSON.parse(JSON.stringify(stickynotes))
      };

      // If we're not at the end of history, truncate future states
      const newHistory = history.slice(0, historyIndex + 1);
      
      // Limit history size if needed
      if (newHistory.length >= MAX_HISTORY_SIZE) {
        newHistory.shift(); // Remove oldest entry
      }
      
      setHistory([...newHistory, newState]);
      setHistoryIndex(newHistory.length);
    }, 300),
    [nodes, edges, stickynotes, history, historyIndex, ignoreHistoryOnce]
  );

  // Track drag state
  const onNodeDragStart = useCallback(() => {
    setIsDragging(true);
  }, []);
  
  const onNodeDragStop = useCallback(() => {
    setIsDragging(false);
    debouncedAddToHistory();
  }, [debouncedAddToHistory]);

  // Cancel any pending debounced calls when component unmounts
  useEffect(() => {
    return () => {
      debouncedAddToHistory.cancel();
    };
  }, [debouncedAddToHistory]);

  // Undo function
  const undo = useCallback(() => {
    if (historyIndex > 0) {
      setIgnoreHistoryOnce(true);
      const prevState = history[historyIndex - 1];
      setNodes(prevState.nodes);
      setEdges(prevState.edges);
      setStickynotes(prevState.stickynotes);
      setHistoryIndex(historyIndex - 1);
      setHasUnsavedChanges(true);
    }
  }, [history, historyIndex, setNodes, setEdges, setStickynotes, setHasUnsavedChanges]);

  // Redo function
  const redo = useCallback(() => {
    if (historyIndex < history.length - 1) {
      setIgnoreHistoryOnce(true);
      const nextState = history[historyIndex + 1];
      setNodes(nextState.nodes);
      setEdges(nextState.edges);
      setStickynotes(nextState.stickynotes);
      setHistoryIndex(historyIndex + 1);
      setHasUnsavedChanges(true);
    }
  }, [history, historyIndex, setNodes, setEdges, setStickynotes, setHasUnsavedChanges]);

  return {
    addToHistory,
    debouncedAddToHistory,
    undo,
    redo,
    isDragging,
    setIsDragging,
    onNodeDragStart,
    onNodeDragStop,
    canUndo: historyIndex > 0,
    canRedo: historyIndex < history.length - 1
  };
}