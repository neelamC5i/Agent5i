"use client";

/**
 * Custom edge with an on-screen delete button shown while selected.
 * Built on SmoothStepEdge so the arrow direction stays correct.
 */

import React, { useState } from 'react';
import {
  getSmoothStepPath,
  EdgeLabelRenderer,
  BaseEdge,
} from '@xyflow/react';
import type { EdgeProps } from '@xyflow/react';
import { X } from 'lucide-react';
import { useDraftGraphStore } from '../DraftGraphStore';

/**
 * Custom edge with an inline delete button. The button is shown when the
 * edge is selected OR hovered: the editor uses React Flow in controlled
 * mode, so selection state isn't reliably written back, and we don't want
 * deletion to depend on it.
 *
 * Hover handlers live on a wrapping <g>, not on the wide hit-area path
 * directly, so events bubble from BaseEdge as well — otherwise hovering
 * exactly on the visible line is intercepted by BaseEdge (a sibling) and
 * the hit-area never sees mouseenter.
 */
export const DeletableEdge: React.FC<EdgeProps> = ({
  id,
  sourceX,
  sourceY,
  targetX,
  targetY,
  sourcePosition,
  targetPosition,
  style = {},
  markerEnd,
  label,
  selected,
}) => {
  const deleteDraftEdge = useDraftGraphStore((state) => state.deleteEdge);
  const [hovered, setHovered] = useState(false);

  const [edgePath, labelX, labelY] = getSmoothStepPath({
    sourceX,
    sourceY,
    sourcePosition,
    targetX,
    targetY,
    targetPosition,
  });

  const handleDelete = (event: React.MouseEvent) => {
    event.stopPropagation();
    deleteDraftEdge(id);
  };

  const showDelete = selected || hovered;

  return (
    <>
      <g
        onMouseEnter={() => setHovered(true)}
        onMouseLeave={() => setHovered(false)}
      >
        {/* Wide invisible hit-area so the user can click the line itself,
            not just the thin SVG stroke. */}
        <path
          d={edgePath}
          fill="none"
          stroke="transparent"
          strokeWidth={20}
          style={{ cursor: 'pointer', pointerEvents: 'stroke' }}
        />
        <BaseEdge path={edgePath} markerEnd={markerEnd} style={style} />
      </g>

      <EdgeLabelRenderer>
        <div
          style={{
            position: 'absolute',
            transform: `translate(-50%, -50%) translate(${labelX}px,${labelY}px)`,
            pointerEvents: 'all',
            zIndex: 500,
          }}
          className="nodrag nopan"
          onMouseEnter={() => setHovered(true)}
          onMouseLeave={() => setHovered(false)}
        >
          {label && (
            <div className="bg-white px-2 py-1 rounded text-xs font-medium border border-gray-300 mb-1 shadow-sm">
              {label}
            </div>
          )}

          {showDelete && (
            <button
              onClick={handleDelete}
              className="bg-red-500 hover:bg-red-600 text-white rounded-full p-1.5 shadow-lg transition-all hover:scale-110 flex items-center justify-center"
              title="Delete edge"
            >
              <X size={16} />
            </button>
          )}
        </div>
      </EdgeLabelRenderer>
    </>
  );
};

export const deletableEdgeTypes = {
  smoothstep: DeletableEdge,
  default: DeletableEdge,
  straight: DeletableEdge,
  step: DeletableEdge,
  bezier: DeletableEdge,
};
