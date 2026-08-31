import { useCallback, useEffect } from 'react';
import { Node, useReactFlow } from '@xyflow/react';

interface UseNodeSearchProps {
  nodes: Node[];
  stickynotes: Node[];
  searchQuery: string;
  setSelectedNodeIds: React.Dispatch<React.SetStateAction<string[]>>;
  setNodes: React.Dispatch<React.SetStateAction<Node[]>>;
  setStickynotes: React.Dispatch<React.SetStateAction<Node[]>>;
}

export function useNodeSearch({
  nodes,
  stickynotes,
  searchQuery,
  setSelectedNodeIds,
  setNodes,
  setStickynotes
}: UseNodeSearchProps) {
  const reactFlowInstance = useReactFlow();

  // Focus on a specific node for search functionality
  const handleNodeFocus = useCallback((nodeId: string) => {
    const node = nodes.find(n => n.id === nodeId) ||
      stickynotes.find(n => n.id === nodeId);

    if (node && reactFlowInstance) {
      reactFlowInstance.setCenter(node.position.x, node.position.y, { zoom: 1, duration: 500 });

      const batchSelectionUpdates = () => {
        setSelectedNodeIds([nodeId]);

        setNodes(prev => prev.map(n => ({
          ...n,
          selected: n.id === nodeId
        })));

        setStickynotes(prev => prev.map(n => ({
          ...n,
          selected: n.id === nodeId
        })));
      };

      setTimeout(batchSelectionUpdates, 0);
    }
  }, [nodes, stickynotes, reactFlowInstance, setSelectedNodeIds, setNodes, setStickynotes]);

  // Search nodes effect
  useEffect(() => {
    if (!searchQuery.trim() || !reactFlowInstance) return;

    const timer = setTimeout(() => {
      const allNodes = [...nodes, ...stickynotes];
      const query = searchQuery.toLowerCase();

      const matchingNode = allNodes.find(node => {
        const label = typeof node.data?.label === 'string' ?
          node.data.label.toLowerCase() : '';

        const name = typeof node.data?.name === 'string' ?
          node.data.name.toLowerCase() : '';

        const title = typeof node.data?.title === 'string' ?
          node.data.title.toLowerCase() : '';

        const description = typeof node.data?.description === 'string' ?
          node.data.description.toLowerCase() : '';

        return label.includes(query) ||
          node.id.toLowerCase().includes(query) ||
          name.includes(query) ||
          title.includes(query) ||
          description.includes(query);
      });

      if (matchingNode) {
        reactFlowInstance.setCenter(
          matchingNode.position.x,
          matchingNode.position.y,
          { zoom: 1, duration: 500 }
        );

        setSelectedNodeIds([matchingNode.id]);

        setNodes(prev =>
          prev.map(n => ({
            ...n,
            selected: n.id === matchingNode.id
          }))
        );

        setStickynotes(prev =>
          prev.map(n => ({
            ...n,
            selected: n.id === matchingNode.id
          }))
        );
      }
    }, 300);

    return () => clearTimeout(timer);
  }, [searchQuery, reactFlowInstance, nodes, stickynotes, setSelectedNodeIds, setNodes, setStickynotes]);

  return {
    handleNodeFocus
  };
}