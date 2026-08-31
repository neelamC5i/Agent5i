/**
 * Auto-layout for process maps via Dagre.
 *
 * Produces a BPMN-style left-to-right hierarchical layout: START at the
 * left, END at the right, intermediate nodes ranked by graph topology, and
 * decision branches vertically separated (YES above, NO below).
 *
 * This is the only auto-layout entry point for the manual editor.
 */

import dagre from 'dagre';
import { DraftGraph, DraftNode, DraftEdge } from '@/planner/shared/types/draftGraph';
import { SYNTHETIC_END_ID, SYNTHETIC_START_ID } from '@/planner/shared/constants/synthetic';

interface AutoLayoutOptions {
    /** Use swimlanes for visual grouping (does not affect positioning) */
    useSwimlanes?: boolean;
    /** Direction of the layout: 'LR' (left-to-right) or 'TB' (top-to-bottom) */
    direction?: 'LR' | 'TB';
    /** Vertical spacing between nodes in the same rank */
    nodeSpacing?: number;
    /** Horizontal spacing between ranks (columns in LR layout) */
    rankSpacing?: number;
    /** Additional vertical spacing for decision branches */
    branchSpacing?: number;
}

const DEFAULT_OPTIONS: Required<AutoLayoutOptions> = {
    useSwimlanes: true,
    direction: 'LR',
    nodeSpacing: 150,
    rankSpacing: 300,
    branchSpacing: 100,
};

// Dimensions MUST match the actual rendered sizes in `EditableNodes` or the
// dagre layout will overlap nodes / cut edges short.
const NODE_DIMENSIONS: Record<string, { width: number; height: number }> = {
    trigger: { width: 140, height: 70 },
    start: { width: 140, height: 70 },
    action: { width: 260, height: 110 },
    decision: { width: 160, height: 160 },
    end: { width: 140, height: 70 },
    annotation: { width: 200, height: 90 },
};

const getNodeDimensions = (nodeType: string): { width: number; height: number } => {
    return NODE_DIMENSIONS[nodeType] || NODE_DIMENSIONS.action;
};

const isStartNode = (node: DraftNode): boolean => {
    return node.id === SYNTHETIC_START_ID ||
        node.type === 'trigger' ||
        node.type === 'start' ||
        (node.label?.toUpperCase() === 'START');
};

const isEndNode = (node: DraftNode): boolean => {
    return node.id === SYNTHETIC_END_ID ||
        node.type === 'end' ||
        (node.label?.toUpperCase() === 'END');
};

const findStartNodes = (nodes: DraftNode[]): DraftNode[] => {
    return nodes.filter(isStartNode);
};

const findEndNodes = (nodes: DraftNode[]): DraftNode[] => {
    return nodes.filter(isEndNode);
};

const isYesBranch = (edge: DraftEdge): boolean => {
    const label = edge.label?.toLowerCase() || '';
    const condition = edge.condition?.toLowerCase() || '';
    const handle = edge.sourceHandle?.toLowerCase() || '';

    return label.includes('yes') || label.includes('approved') ||
           condition.includes('yes') || condition.includes('approved') ||
           handle === 'yes';
};

const isNoBranch = (edge: DraftEdge): boolean => {
    const label = edge.label?.toLowerCase() || '';
    const condition = edge.condition?.toLowerCase() || '';
    const handle = edge.sourceHandle?.toLowerCase() || '';

    return label.includes('no') || label.includes('rejected') || label.includes('failed') ||
           condition.includes('no') || condition.includes('rejected') ||
           handle === 'no';
};

/** Topological rank per node (0 = START, higher = later in flow). */
const calculateNodeRanks = (nodes: DraftNode[], edges: DraftEdge[]): Map<string, number> => {
    const ranks = new Map<string, number>();
    const inDegree = new Map<string, number>();
    const adjacency = new Map<string, string[]>();

    nodes.forEach(node => {
        inDegree.set(node.id, 0);
        adjacency.set(node.id, []);
    });

    edges.forEach(edge => {
        if (adjacency.has(edge.source) && inDegree.has(edge.target)) {
            adjacency.get(edge.source)!.push(edge.target);
            inDegree.set(edge.target, inDegree.get(edge.target)! + 1);
        }
    });

    const queue: string[] = [];
    nodes.forEach(node => {
        if (inDegree.get(node.id) === 0 || isStartNode(node)) {
            queue.push(node.id);
            ranks.set(node.id, 0);
        }
    });

    while (queue.length > 0) {
        const current = queue.shift()!;
        const currentRank = ranks.get(current) || 0;
        const neighbors = adjacency.get(current) || [];

        neighbors.forEach(neighbor => {
            const newRank = currentRank + 1;
            const existingRank = ranks.get(neighbor);

            // Take the max so a join node gets ranked behind ALL its inputs.
            if (existingRank === undefined || newRank > existingRank) {
                ranks.set(neighbor, newRank);
            }

            const degree = inDegree.get(neighbor)! - 1;
            inDegree.set(neighbor, degree);
            if (degree === 0 && !queue.includes(neighbor)) {
                queue.push(neighbor);
            }
        });
    }

    return ranks;
};

interface BranchInfo {
    decisionNode: string;
    yesBranch: Set<string>;
    noBranch: Set<string>;
    convergenceNode: string | null;
}

const identifyBranches = (nodes: DraftNode[], edges: DraftEdge[]): BranchInfo[] => {
    const branches: BranchInfo[] = [];
    const decisionNodes = nodes.filter(n => n.type === 'decision');

    decisionNodes.forEach(decisionNode => {
        const outgoingEdges = edges.filter(e => e.source === decisionNode.id);
        const yesEdge = outgoingEdges.find(isYesBranch);
        const noEdge = outgoingEdges.find(isNoBranch);

        if (!yesEdge && !noEdge) return;

        const yesBranch = new Set<string>();
        const noBranch = new Set<string>();

        if (yesEdge) {
            traverseBranch(yesEdge.target, edges, yesBranch, noBranch);
        }
        if (noEdge) {
            traverseBranch(noEdge.target, edges, noBranch, yesBranch);
        }

        const convergenceNode = findConvergenceNode(yesBranch, noBranch, edges);

        branches.push({
            decisionNode: decisionNode.id,
            yesBranch,
            noBranch,
            convergenceNode,
        });
    });

    return branches;
};

/** BFS a branch until it converges with the opposite branch or terminates. */
const traverseBranch = (
    startNodeId: string,
    edges: DraftEdge[],
    currentBranch: Set<string>,
    otherBranch: Set<string>
): void => {
    const queue = [startNodeId];
    const visited = new Set<string>();

    while (queue.length > 0) {
        const nodeId = queue.shift()!;

        if (visited.has(nodeId) || otherBranch.has(nodeId)) {
            continue;
        }

        visited.add(nodeId);
        currentBranch.add(nodeId);

        const outgoing = edges.filter(e => e.source === nodeId);

        // Stop at the convergence point - don't pull the other branch into us.
        const connectsToOther = outgoing.some(e => otherBranch.has(e.target));
        if (connectsToOther) {
            continue;
        }

        outgoing.forEach(e => {
            if (!visited.has(e.target)) {
                queue.push(e.target);
            }
        });
    }
};

const findConvergenceNode = (
    yesBranch: Set<string>,
    noBranch: Set<string>,
    edges: DraftEdge[]
): string | null => {
    const yesTargets = new Set<string>();
    const noTargets = new Set<string>();

    edges.forEach(edge => {
        if (yesBranch.has(edge.source)) {
            yesTargets.add(edge.target);
        }
        if (noBranch.has(edge.source)) {
            noTargets.add(edge.target);
        }
    });

    // The convergence point sits OUTSIDE both branches by definition.
    const yesTargetsArr = Array.from(yesTargets);
    for (let i = 0; i < yesTargetsArr.length; i++) {
        const target = yesTargetsArr[i];
        if (noTargets.has(target) && !yesBranch.has(target) && !noBranch.has(target)) {
            return target;
        }
    }

    return null;
};

/**
 * @param preserveLocked - If true, leave nodes with `positionLocked=true`
 *   in place; useful when re-running layout after a partial manual edit.
 */
export function applyAutoLayout(
    graph: DraftGraph,
    options: AutoLayoutOptions = {},
    preserveLocked: boolean = false
): DraftGraph {
    const opts = { ...DEFAULT_OPTIONS, ...options };

    if (!graph.nodes || graph.nodes.length === 0) {
        return graph;
    }

    const nodeRanks = calculateNodeRanks(graph.nodes, graph.edges);
    const branches = identifyBranches(graph.nodes, graph.edges);

    const dagreGraph = new dagre.graphlib.Graph();
    dagreGraph.setDefaultEdgeLabel(() => ({}));

    dagreGraph.setGraph({
        rankdir: opts.direction,
        nodesep: opts.nodeSpacing,
        ranksep: opts.rankSpacing,
        edgesep: 50,
        marginx: 80,
        marginy: 60,
        align: undefined,
        ranker: 'network-simplex',
        acyclicer: 'greedy',
    });

    graph.nodes.forEach(node => {
        const { width, height } = getNodeDimensions(node.type);
        const rank = nodeRanks.get(node.id);

        const nodeConfig: any = { width, height };
        if (rank !== undefined) {
            nodeConfig.rank = rank;
        }

        dagreGraph.setNode(node.id, nodeConfig);
    });

    graph.edges.forEach(edge => {
        if (dagreGraph.hasNode(edge.source) && dagreGraph.hasNode(edge.target)) {
            // Weight YES > NO so dagre routes YES branches above NO branches.
            const edgeConfig: any = {};
            if (isYesBranch(edge)) {
                edgeConfig.weight = 2;
            } else if (isNoBranch(edge)) {
                edgeConfig.weight = 1;
            }
            dagreGraph.setEdge(edge.source, edge.target, edgeConfig);
        }
    });

    try {
        dagre.layout(dagreGraph);
    } catch (error) {
        console.error('Dagre layout failed:', error);
        return graph;
    }

    // Dagre returns CENTER coordinates; React Flow expects TOP-LEFT.
    const layoutedNodes: DraftNode[] = graph.nodes.map(node => {
        if (preserveLocked && node.positionLocked) {
            return node;
        }

        const dagreNode = dagreGraph.node(node.id);
        if (!dagreNode) {
            return node;
        }

        const { width, height } = getNodeDimensions(node.type);
        const x = dagreNode.x - width / 2;
        const y = dagreNode.y - height / 2;

        return {
            ...node,
            position: { x, y },
        };
    });

    const branchAdjustedNodes = applyBranchSeparation(layoutedNodes, branches, graph.edges, opts);
    const finalNodes = adjustStartEndPositions(branchAdjustedNodes, graph.edges, opts.direction);

    return {
        ...graph,
        nodes: finalNodes,
    };
}

/**
 * Vertically separate decision branches so YES sits above and NO sits below
 * the main flow line, then snap the convergence node to the decision's center.
 */
function applyBranchSeparation(
    nodes: DraftNode[],
    branches: BranchInfo[],
    edges: DraftEdge[],
    opts: Required<AutoLayoutOptions>
): DraftNode[] {
    if (branches.length === 0) {
        return nodes;
    }

    const adjustedNodes = [...nodes];
    const nodeMap = new Map(adjustedNodes.map(n => [n.id, n]));

    branches.forEach(branch => {
        const decisionNode = nodeMap.get(branch.decisionNode);
        if (!decisionNode) return;

        const decisionY = decisionNode.position.y;
        const decisionHeight = getNodeDimensions(decisionNode.type).height;
        const decisionCenterY = decisionY + decisionHeight / 2;

        branch.yesBranch.forEach(nodeId => {
            const node = nodeMap.get(nodeId);
            if (!node) return;

            const nodeHeight = getNodeDimensions(node.type).height;
            const targetY = decisionCenterY - opts.branchSpacing - nodeHeight / 2;

            if (node.position.y > targetY) {
                node.position.y = targetY;
            }
        });

        branch.noBranch.forEach(nodeId => {
            const node = nodeMap.get(nodeId);
            if (!node) return;

            const nodeHeight = getNodeDimensions(node.type).height;
            const targetY = decisionCenterY + opts.branchSpacing - nodeHeight / 2;

            if (node.position.y < targetY) {
                node.position.y = targetY;
            }
        });

        if (branch.convergenceNode) {
            const convergenceNode = nodeMap.get(branch.convergenceNode);
            if (convergenceNode) {
                const convergenceHeight = getNodeDimensions(convergenceNode.type).height;
                convergenceNode.position.y = decisionCenterY - convergenceHeight / 2;
            }
        }
    });

    return adjustedNodes;
}

/**
 * Pin START to the leftmost (or topmost in TB) edge and END to the opposite
 * edge, vertically aligned with their connected neighbors so the entry and
 * exit points read as clearly-anchored bookends.
 */
function adjustStartEndPositions(
    nodes: DraftNode[],
    edges: DraftEdge[],
    direction: 'LR' | 'TB'
): DraftNode[] {
    const startNodes = findStartNodes(nodes);
    const endNodes = findEndNodes(nodes);
    const regularNodes = nodes.filter(n =>
        !startNodes.includes(n) && !endNodes.includes(n)
    );

    if (regularNodes.length === 0 && startNodes.length === 0 && endNodes.length === 0) {
        return nodes;
    }

    let minX = Infinity, maxX = -Infinity;
    let minY = Infinity, maxY = -Infinity;

    regularNodes.forEach(node => {
        const { width, height } = getNodeDimensions(node.type);
        minX = Math.min(minX, node.position.x);
        maxX = Math.max(maxX, node.position.x + width);
        minY = Math.min(minY, node.position.y);
        maxY = Math.max(maxY, node.position.y + height);
    });

    // Fall back to start/end bounds if there are no other nodes to anchor to.
    if (!isFinite(minX)) {
        const allNodes = [...startNodes, ...endNodes];
        allNodes.forEach(node => {
            const { width, height } = getNodeDimensions(node.type);
            minX = Math.min(minX, node.position.x);
            maxX = Math.max(maxX, node.position.x + width);
            minY = Math.min(minY, node.position.y);
            maxY = Math.max(maxY, node.position.y + height);
        });
    }

    const centerY = isFinite(minY) && isFinite(maxY) ? (minY + maxY) / 2 : 200;
    const centerX = isFinite(minX) && isFinite(maxX) ? (minX + maxX) / 2 : 400;

    return nodes.map(node => {
        const { width, height } = getNodeDimensions(node.type);

        if (startNodes.includes(node)) {
            if (direction === 'LR') {
                const startEdge = edges.find(e => e.source === node.id);
                const firstConnected = startEdge
                    ? regularNodes.find(n => n.id === startEdge.target)
                    : null;

                let startY: number;
                if (firstConnected) {
                    const connectedDims = getNodeDimensions(firstConnected.type);
                    startY = firstConnected.position.y + (connectedDims.height - height) / 2;
                } else {
                    startY = centerY - height / 2;
                }

                return {
                    ...node,
                    position: {
                        x: isFinite(minX) ? minX - width - 100 : 50,
                        y: startY,
                    },
                };
            } else {
                return {
                    ...node,
                    position: {
                        x: centerX - width / 2,
                        y: isFinite(minY) ? minY - height - 100 : 50,
                    },
                };
            }
        }

        if (endNodes.includes(node)) {
            if (direction === 'LR') {
                const endSourceEdges = edges.filter(e => e.target === node.id);
                const endSourceNodes = endSourceEdges
                    .map(e => nodes.find(n => n.id === e.source))
                    .filter((n): n is DraftNode => n !== undefined && !endNodes.includes(n));

                let endY: number;
                if (endSourceNodes.length > 0) {
                    // Average the inputs' centers so END sits at their visual midpoint.
                    const avgY = endSourceNodes.reduce((sum, n) => {
                        const dims = getNodeDimensions(n.type);
                        return sum + n.position.y + dims.height / 2;
                    }, 0) / endSourceNodes.length;
                    endY = avgY - height / 2;
                } else {
                    endY = centerY - height / 2;
                }

                return {
                    ...node,
                    position: {
                        x: isFinite(maxX) ? maxX + 100 : 800,
                        y: endY,
                    },
                };
            } else {
                return {
                    ...node,
                    position: {
                        x: centerX - width / 2,
                        y: isFinite(maxY) ? maxY + 100 : 600,
                    },
                };
            }
        }

        return node;
    });
}

export default applyAutoLayout;
