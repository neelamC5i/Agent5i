import { useCallback } from 'react';
import { Node, Edge, useReactFlow } from '@xyflow/react';

interface UseSelectionHandlingProps {
  setSelectedNodeIds: React.Dispatch<React.SetStateAction<string[]>>;
  setSelectedEdgeIds: React.Dispatch<React.SetStateAction<string[]>>;
  onSelectionContext?: (ctx: { selectedNodeId: string | null; selectedStep: string | null }) => void;
}

export function useSelectionHandling({
  setSelectedNodeIds,
  setSelectedEdgeIds,
  onSelectionContext,
}: UseSelectionHandlingProps) {
  const reactFlowInstance = useReactFlow();

  const onSelectionChange = useCallback(({ nodes: selectedNodes, edges: selectedEdges }: { nodes: Node[], edges: Edge[] }) => {
    const nodeIds = selectedNodes?.map((node: Node) => node.id) || [];
    setSelectedNodeIds(nodeIds);

    const edgeIds = selectedEdges?.map((edge: Edge) => edge.id) || [];
    setSelectedEdgeIds(edgeIds);

    if (onSelectionContext) {
      const primaryId = nodeIds.length > 0 ? nodeIds[0] : null;
      const stepLabel =
        selectedNodes?.length === 1
          ? String((selectedNodes[0].data as { label?: string })?.label ?? selectedNodes[0].id)
          : null;
      onSelectionContext({
        selectedNodeId: primaryId,
        selectedStep: stepLabel,
      });
    }

    // Only center on a node if there's exactly one node selected
    if (selectedNodes?.length === 1 && reactFlowInstance) {
      const node = selectedNodes[0];
      const viewport = reactFlowInstance.getViewport();
      const screenWidth = window.innerWidth;
      const screenHeight = window.innerHeight;
      
      // Get current zoom level
      const currentZoom = viewport.zoom;
      
      // Define zoom threshold - below this level, always center
      const zoomThreshold = 0.40;
      
      // Convert node position to screen coordinates
      const nodeScreenX = (node.position.x * viewport.zoom) + viewport.x;
      const nodeScreenY = (node.position.y * viewport.zoom) + viewport.y;
      
      // Calculate the visible area (with some padding)
      const visibleLeft = 50;
      const visibleTop = 50;
      const visibleRight = screenWidth - 400;
      const visibleBottom = screenHeight - 250;
      
      // Check if the node is outside the visible area or close to the edge
      const isOutsideOrNearEdge = 
        nodeScreenX < visibleLeft || 
        nodeScreenX > visibleRight || 
        nodeScreenY < visibleTop || 
        nodeScreenY > visibleBottom;
      
      // Center if node is outside view OR zoom is below threshold
      if (isOutsideOrNearEdge || currentZoom < zoomThreshold) {
        // Calculate target zoom based on current zoom
        // If zoom is very low, use a higher zoom level for better visibility
        const targetZoom = currentZoom < zoomThreshold ? 0.8 : Math.min(currentZoom, 0.8);
        
        reactFlowInstance.setCenter(
          node.position.x + 200,
          node.position.y + 100,
          { 
            zoom: targetZoom, 
            duration: 500 
          }
        );
      }
    }
  }, [reactFlowInstance, setSelectedNodeIds, setSelectedEdgeIds, onSelectionContext]);

  return {
    onSelectionChange
  };
}