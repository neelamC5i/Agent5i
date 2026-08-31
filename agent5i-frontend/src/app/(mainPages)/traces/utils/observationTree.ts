import { TraceObservation } from "@/app/services/traces";

export interface ObservationTreeNode {
  observation: TraceObservation;
  children: ObservationTreeNode[];
  depth: number;
}

/**
 * Builds a tree structure from flat observations using parent_observation_id.
 * Observations with no parent become root nodes. Children are sorted by start_time.
 */
export const buildObservationTree = (
  observations: TraceObservation[]
): ObservationTreeNode[] => {
  // Index observations by id
  const byId = new Map<string, TraceObservation>();
  observations.forEach((obs) => byId.set(obs.id, obs));

  // Group children by parent id
  const childrenOf = new Map<string, TraceObservation[]>();
  const roots: TraceObservation[] = [];

  observations.forEach((obs) => {
    if (!obs.parent_observation_id) {
      roots.push(obs);
    } else {
      const siblings = childrenOf.get(obs.parent_observation_id) || [];
      siblings.push(obs);
      childrenOf.set(obs.parent_observation_id, siblings);
    }
  });

  // Sort by start_time
  const sortByTime = (a: TraceObservation, b: TraceObservation) =>
    new Date(a.start_time).getTime() - new Date(b.start_time).getTime();

  roots.sort(sortByTime);

  // Recursively build tree
  const buildNode = (
    obs: TraceObservation,
    depth: number
  ): ObservationTreeNode => {
    const children = (childrenOf.get(obs.id) || []).sort(sortByTime);
    return {
      observation: obs,
      depth,
      children: children.map((child) => buildNode(child, depth + 1)),
    };
  };

  return roots.map((root) => buildNode(root, 0));
};

/**
 * Flattens the tree back into an ordered list with depth info,
 * useful for rendering as an indented list.
 */
export const flattenTree = (
  nodes: ObservationTreeNode[]
): ObservationTreeNode[] => {
  const result: ObservationTreeNode[] = [];

  const walk = (node: ObservationTreeNode) => {
    result.push(node);
    node.children.forEach(walk);
  };

  nodes.forEach(walk);
  return result;
};
