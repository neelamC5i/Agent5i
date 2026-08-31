/** Single source of truth for edit-mode edge styling. */

import type { Edge } from '@xyflow/react';
import { MarkerType } from '@xyflow/react';
import type { DraftEdge } from '@/planner/shared/types/draftGraph';

export const EDGE_COLOR_YES = '#16a34a';
export const EDGE_COLOR_NO = '#dc2626';
export const EDGE_COLOR_DEFAULT = '#64748b';

interface EdgeColorInput {
  label?: string;
  condition?: string;
  sourceHandle?: string;
}

const isYes = ({ label, condition, sourceHandle }: EdgeColorInput): boolean => {
  if (sourceHandle === 'yes') return true;
  if (label === 'YES' || label === 'yes') return true;
  if (condition?.includes('yes') || condition?.includes('approved')) return true;
  return false;
};

const isNo = ({ label, condition, sourceHandle }: EdgeColorInput): boolean => {
  if (sourceHandle === 'no') return true;
  if (label === 'NO' || label === 'no') return true;
  if (
    condition?.includes('no') ||
    condition?.includes('rejected') ||
    condition?.includes('failed')
  )
    return true;
  return false;
};

export const getEdgeColor = (input: EdgeColorInput): string => {
  if (isYes(input)) return EDGE_COLOR_YES;
  if (isNo(input)) return EDGE_COLOR_NO;
  return EDGE_COLOR_DEFAULT;
};

export const normalizeEdgeLabel = (input: EdgeColorInput): string | undefined => {
  if (isYes(input)) return 'YES';
  if (isNo(input)) return 'NO';
  return input.label || undefined;
};

/**
 * Project a `DraftEdge` (store shape) into a React Flow `Edge`. All visual
 * properties live here so the canvas only needs `draftGraph` to render.
 */
export const toFlowEdge = (edge: DraftEdge): Edge => {
  const color = getEdgeColor(edge);
  const label = normalizeEdgeLabel(edge);

  return {
    id: edge.id,
    source: edge.source,
    target: edge.target,
    sourceHandle: edge.sourceHandle,
    targetHandle: edge.targetHandle,
    label,
    type: 'smoothstep',
    animated: true,
    style: {
      stroke: color,
      strokeWidth: 2.5,
    },
    markerEnd: { type: MarkerType.ArrowClosed, color },
    markerStart: undefined,
    labelStyle: label
      ? { fill: color, fontWeight: 600, fontSize: 12 }
      : undefined,
    labelBgStyle: label
      ? { fill: '#fff', fillOpacity: 0.95, padding: 4 }
      : undefined,
    labelBgPadding: [8, 4] as [number, number],
    labelBgBorderRadius: 4,
    data: { pathOptions: { offset: 30, borderRadius: 15 } },
  } as Edge;
};

/**
 * Defaults for <ReactFlow defaultEdgeOptions={...}>. Universally-applicable
 * props only - per-edge geometry lives in `toFlowEdge` (React Flow's
 * `DefaultEdgeOptions` type rejects `pathOptions`).
 */
export const defaultEdgeOptions = {
  type: 'smoothstep' as const,
  animated: true,
  style: { strokeWidth: 2 },
  markerEnd: { type: MarkerType.ArrowClosed },
};
