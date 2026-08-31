import { useCallback, useRef, useEffect } from 'react';
import { NodeChange, EdgeChange, Connection, Edge, applyNodeChanges, applyEdgeChanges, addEdge, Node } from '@xyflow/react';

/**
 * Custom hook to handle React Flow node and edge changes with throttling.
 * Prevents excessive state updates during drag operations.
 */
export function useFlowChangeHandlers(
  setNodes: React.Dispatch<React.SetStateAction<Node[]>>,
  setEdges: React.Dispatch<React.SetStateAction<Edge[]>>,
  setStickynotes: React.Dispatch<React.SetStateAction<Node[]>>,
  setHasUnsavedChanges: React.Dispatch<React.SetStateAction<boolean>>,
  addToHistory: () => void,
  isDragging: boolean,
) {
  // Configuration
  const THROTTLE_INTERVAL = 30; // ms

  // Throttling references for regular nodes
  const lastUpdateTime = useRef<number>(0);
  const pendingPositionChanges = useRef<NodeChange[]>([]);
  const throttleTimeout = useRef<NodeJS.Timeout | null>(null);
  
  // Throttling references for sticky notes
  const lastStickyUpdateTime = useRef<number>(0);
  const pendingStickyPositionChanges = useRef<NodeChange[]>([]);
  const stickyThrottleTimeout = useRef<NodeJS.Timeout | null>(null);

  // Use a ref for isDragging so throttle closures always see the latest value
  const isDraggingRef = useRef(isDragging);
  isDraggingRef.current = isDragging;

  // Cleanup function to prevent memory leaks
  useEffect(() => {
    return () => {
      // Clear all pending timeouts on unmount
      if (throttleTimeout.current) clearTimeout(throttleTimeout.current);
      if (stickyThrottleTimeout.current) clearTimeout(stickyThrottleTimeout.current);
    };
  }, []);


  /**
   * Marks changes as unsaved and adds them to history
   * Uses setTimeout to avoid state updates during render
   */
  const markChanges = useCallback(() => {
    // Use setTimeout for both operations to ensure they happen after current render cycle
    setTimeout(() => {
      setHasUnsavedChanges(true);
      addToHistory();
    }, 0);
  }, [setHasUnsavedChanges, addToHistory]);
  
  /**
   * Processes accumulated node position changes
   */
  const processPositionChanges = useCallback((nds: Node[]) => {
    if (pendingPositionChanges.current.length === 0) return nds;
    
    const updatedNodes = applyNodeChanges(pendingPositionChanges.current, nds);
    pendingPositionChanges.current = [];
    return updatedNodes;
  }, []);
  
  /**
   * Processes accumulated sticky note position changes
   */
  const processStickyPositionChanges = useCallback((notes: Node[]) => {
    if (pendingStickyPositionChanges.current.length === 0) return notes;
    
    const updatedNotes = applyNodeChanges(pendingStickyPositionChanges.current, notes);
    pendingStickyPositionChanges.current = [];
    return updatedNotes;
  }, []);
  
  /**
   * Handles changes to regular nodes with throttling for position changes
   */
  const onNodesChange = useCallback((changes: NodeChange[]) => {
    // Separate position changes from other changes
    const positionChanges = changes.filter(change => 
      change.type === 'position' || change.type === 'dimensions'
    );
    const otherChanges = changes.filter(change => 
      change.type !== 'position' && change.type !== 'dimensions'
    );
    
    // Process non-position changes immediately
    if (otherChanges.length > 0) {
      setNodes(nds => {
        const updatedNodes = applyNodeChanges(otherChanges, nds);
        if (updatedNodes !== nds) markChanges();
        return updatedNodes;
      });
    }
    
    // Throttle position changes during dragging
    if (positionChanges.length > 0) {
      // Add to pending changes
      pendingPositionChanges.current = [
        ...pendingPositionChanges.current, 
        ...positionChanges
      ];
      
      const now = Date.now();
      
      // Case 1: Update immediately if threshold passed or not dragging
      if (now - lastUpdateTime.current > THROTTLE_INTERVAL || !isDraggingRef.current) {
        if (throttleTimeout.current) clearTimeout(throttleTimeout.current);
        
        lastUpdateTime.current = now;
        setNodes(nds => processPositionChanges(nds));
      } 
      // Case 2: Schedule an update if we're throttling
      else if (!throttleTimeout.current) {
        throttleTimeout.current = setTimeout(() => {
          lastUpdateTime.current = Date.now();
          setNodes(nds => processPositionChanges(nds));
          throttleTimeout.current = null;
          
          // Only mark unsaved changes when the dragging stops
          if (!isDraggingRef.current) markChanges();
        }, THROTTLE_INTERVAL);
      }
    }
  }, [setNodes, markChanges, processPositionChanges]);

  /**
   * Handles changes to edges
   */
  const onEdgesChange = useCallback((changes: EdgeChange[]) => {
    setEdges((eds) => {
      const updatedEdges = applyEdgeChanges(changes, eds);
      if (updatedEdges !== eds) markChanges();
      return updatedEdges;
    });
  }, [setEdges, markChanges]);

  /**
   * Handles changes to sticky notes with throttling for position changes
   */
  const onStickyNotesChange = useCallback((changes: NodeChange[]) => {
    // Separate position changes from other changes
    const positionChanges = changes.filter(change => 
      change.type === 'position' || change.type === 'dimensions'
    );
    const otherChanges = changes.filter(change => 
      change.type !== 'position' && change.type !== 'dimensions'
    );
    
    // Process non-position changes immediately
    if (otherChanges.length > 0) {
      setStickynotes(notes => {
        const updatedNotes = applyNodeChanges(otherChanges, notes);
        if (updatedNotes !== notes) markChanges();
        return updatedNotes;
      });
    }
    
    // Throttle position changes during dragging
    if (positionChanges.length > 0) {
      // Add to pending changes
      pendingStickyPositionChanges.current = [
        ...pendingStickyPositionChanges.current, 
        ...positionChanges
      ];
      
      const now = Date.now();
      
      // Case 1: Update immediately if threshold passed or not dragging
      if (now - lastStickyUpdateTime.current > THROTTLE_INTERVAL || !isDraggingRef.current) {
        if (stickyThrottleTimeout.current) clearTimeout(stickyThrottleTimeout.current);
        
        lastStickyUpdateTime.current = now;
        setStickynotes(notes => processStickyPositionChanges(notes));
      } 
      // Case 2: Schedule an update if we're throttling
      else if (!stickyThrottleTimeout.current) {
        stickyThrottleTimeout.current = setTimeout(() => {
          lastStickyUpdateTime.current = Date.now();
          setStickynotes(notes => processStickyPositionChanges(notes));
          stickyThrottleTimeout.current = null;
          
          // Only mark unsaved changes when the dragging stops
          if (!isDraggingRef.current) markChanges();
        }, THROTTLE_INTERVAL);
      }
    }
  }, [setStickynotes, markChanges, processStickyPositionChanges]);

  /**
   * Handles new connections between nodes
   */
  const onConnect = useCallback((params: Connection | Edge) => {
    let edgeType = 'custom-edge';
    if (params.targetHandle === 'for-input') {
      edgeType = 'step';
    }

    setEdges((eds) => {
      const newEdges = addEdge({ ...params, type: edgeType, animated: true }, eds);
      markChanges();
      return newEdges;
    });
  }, [setEdges, markChanges]);

  /**
   * Handles all node changes, including mixed types (regular and sticky notes)
   */
  const onAllNodesChange = useCallback((changes: NodeChange[]) => {
    
    // Standard behavior for non-mixed selections
    const nodeChanges = changes.filter(
      (change) => 'id' in change && (!change.id || !change.id.toString().startsWith('note-'))
    );
    const stickyChanges = changes.filter(
      (change) => 'id' in change && change.id && change.id.toString().startsWith('note-')
    );

    if (stickyChanges.length > 0) {
      onStickyNotesChange(stickyChanges);
    }

    if (nodeChanges.length > 0) {
      onNodesChange(nodeChanges);
    }

  }, [onNodesChange, onStickyNotesChange]);

  return {
    onAllNodesChange,  // Return the new combined handler
    onNodesChange,     // Keep these for backward compatibility
    onEdgesChange,
    onStickyNotesChange,
    onConnect
  };
}