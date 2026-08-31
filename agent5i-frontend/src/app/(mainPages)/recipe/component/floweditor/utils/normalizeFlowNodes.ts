import { Node } from "@xyflow/react";

const DEFAULT_POSITION = { x: 30, y: 30 };

function coercePosition(
  position: unknown,
  index: number
): { x: number; y: number } {
  if (
    position &&
    typeof position === "object" &&
    typeof (position as { x?: unknown }).x === "number" &&
    typeof (position as { y?: unknown }).y === "number" &&
    !Number.isNaN((position as { x: number }).x) &&
    !Number.isNaN((position as { y: number }).y)
  ) {
    return {
      x: (position as { x: number }).x,
      y: (position as { y: number }).y,
    };
  }

  const col = index % 4;
  const row = Math.floor(index / 4);
  return {
    x: DEFAULT_POSITION.x + col * 140,
    y: DEFAULT_POSITION.y + row * 100,
  };
}

/** Ensures every React Flow node has a valid position (list API previews omit it). */
export function normalizeFlowNodes(nodes: Node[] | undefined | null): Node[] {
  if (!Array.isArray(nodes)) return [];
  return nodes.map((node, index) => ({
    ...node,
    position: coercePosition(node?.position, index),
  }));
}
