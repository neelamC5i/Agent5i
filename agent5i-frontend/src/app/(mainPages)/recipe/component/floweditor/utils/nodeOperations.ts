import { Node, Edge } from '@xyflow/react';

export function deleteNodeAndRecalculate(
  nodeId: string,
  nodes: Node[],
  edges: Edge[]
): { updatedNodes: Node[], updatedEdges: Edge[] } {
  const nodeToDelete = nodes.find((node) => node.id === nodeId);
  if (!nodeToDelete) return { updatedNodes: nodes, updatedEdges: edges };

  // Get incoming and outgoing edges
  const incomingEdges = edges.filter((edge) => edge.target === nodeId);
  const outgoingEdges = edges.filter((edge) => edge.source === nodeId);

  // Create new edges connecting sources of incoming edges to targets of outgoing edges
  const newEdges = incomingEdges.flatMap((incomingEdge) =>
    outgoingEdges.map((outgoingEdge) => ({
      ...incomingEdge,
      id: `${incomingEdge.source}-${outgoingEdge.target}`,
      source: incomingEdge.source,
      target: outgoingEdge.target
    }))
  );

  // Remove the node and its edges
  const filteredEdges = edges.filter((edge) => edge.source !== nodeId && edge.target !== nodeId);
  const filteredNodes = nodes.filter((node) => node.id !== nodeId);

  // Create a mapping of old step numbers to new step numbers
  const stepMapping: Record<number, number> = {};
  const deletedSteps = new Set<number>(); // Track deleted steps

  filteredNodes.forEach((node, index) => {
    stepMapping[node.data.step as number] = index + 1; // Map old step to new step
  });

  deletedSteps.add(nodeToDelete.data.step as number); // Add the deleted node's step

  // Recalculate step numbers and update input_params
  const recalculatedNodes = filteredNodes.map((node, index) => {
    if (Array.isArray(node.data?.input_params)) {
      const updatedInputParams = node.data.input_params.map((param) => {
        if (typeof param.input === "string" && param.input.includes("#")) {
          // Extract the referenced step number
          const match = param.input.match(/#(\d+)/);
          if (match) {
            const oldStep = parseInt(match[1], 10);
            const newStep = stepMapping[oldStep]; // Get the new step number

            if (newStep) {
              // Update to the new step number
              return {
                ...param,
                input: param.input.replace(`#${oldStep}`, `#${newStep}`)
              };
            } else if (deletedSteps.has(oldStep)) {
              // Clear input if the referenced step is deleted
              return {
                ...param,
                input: "" // Or set to a default value like "#invalid"
              };
            }
          }
        }
        return param; // Return unchanged if no update is needed
      });

      return {
        ...node,
        data: {
          ...node.data,
          step: index + 1, // Update step number
          input_params: updatedInputParams
        }
      };
    }

    return {
      ...node,
      data: {
        ...node.data,
        step: index + 1
      }
    };
  });

  return {
    updatedNodes: recalculatedNodes,
    updatedEdges: [...filteredEdges, ...newEdges]
  };
}

export function findSourceNodes(selectedNodeId: string, nodes: Node[], edges: Edge[]): Node[] {
  const sourceEdges = edges.filter((edge) => edge.target === selectedNodeId);
  const sourceNodeIds = sourceEdges.map((edge) => edge.source);
  const sourceNodes = nodes.filter((node) => sourceNodeIds.includes(node.id));

  return sourceNodes;
}