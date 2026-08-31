"use client";

/**
 * Shared primitives for editable node components: handle styling, the
 * standard 8-handle bidirectional cluster, lane-options helper, and the
 * origin → border/badge style table.
 */

import React from 'react';
import { Handle, Position } from '@xyflow/react';
import type { Node, NodeProps } from '@xyflow/react';
import type { DraftNodeWithCallbacks } from '@/planner/shared/types/draftGraph';

export type EditableNodeProps = NodeProps<Node<DraftNodeWithCallbacks>>;

/**
 * Resolve the department dropdown options. Source of truth = lanes
 * currently present in the graph (the legend). The current node's lane is
 * always included so a node mid-edit doesn't appear "unassigned" just
 * because it's the only occurrence of that lane.
 */
export const useLaneOptions = (
  available: string[] | undefined,
  currentLane: string | undefined,
): string[] => {
  const list = Array.isArray(available) ? available : [];
  const set = new Set(list.filter((s) => typeof s === 'string' && s.trim() !== ''));
  if (currentLane && currentLane.trim() !== '') set.add(currentLane);
  return Array.from(set).sort((a, b) => a.localeCompare(b));
};

export const getOriginStyle = (origin: string) => {
  switch (origin) {
    case 'USER_EDIT':
      return { borderColor: '#10b981', badgeBg: '#10b981', badgeText: 'Manual' };
    case 'LLM':
      return { borderColor: '#3b82f6', badgeBg: '#3b82f6', badgeText: 'AI' };
    case 'RULE_INSERT':
      return { borderColor: '#8b5cf6', badgeBg: '#8b5cf6', badgeText: 'Auto' };
    default:
      return { borderColor: '#64748b', badgeBg: '#64748b', badgeText: 'Unknown' };
  }
};

export const baseHandleStyle: React.CSSProperties = {
  width: 14,
  height: 14,
  borderRadius: '50%',
  border: '2px solid white',
  boxShadow: '0 2px 6px rgba(0, 0, 0, 0.4)',
  cursor: 'crosshair',
  zIndex: 100,
};

/**
 * Eight handles per node (4 source + 4 target overlays), enabling any-to-any
 * connections. Source handles are visible; target handles are invisible
 * overlays on the same anchors.
 */
export const BidirectionalHandles: React.FC<{ color: string }> = ({ color }) => (
  <>
    <Handle id="top" type="source" position={Position.Top}
      isConnectableStart={true} isConnectableEnd={false}
      style={{ ...baseHandleStyle, background: color, top: -7 }} />
    <Handle id="right" type="source" position={Position.Right}
      isConnectableStart={true} isConnectableEnd={false}
      style={{ ...baseHandleStyle, background: color, right: -7 }} />
    <Handle id="bottom" type="source" position={Position.Bottom}
      isConnectableStart={true} isConnectableEnd={false}
      style={{ ...baseHandleStyle, background: color, bottom: -7 }} />
    <Handle id="left" type="source" position={Position.Left}
      isConnectableStart={true} isConnectableEnd={false}
      style={{ ...baseHandleStyle, background: color, left: -7 }} />

    <Handle id="top" type="target" position={Position.Top}
      isConnectableStart={false} isConnectableEnd={true}
      style={{ ...baseHandleStyle, background: color, top: -7, opacity: 0, zIndex: 90 }} />
    <Handle id="right" type="target" position={Position.Right}
      isConnectableStart={false} isConnectableEnd={true}
      style={{ ...baseHandleStyle, background: color, right: -7, opacity: 0, zIndex: 90 }} />
    <Handle id="bottom" type="target" position={Position.Bottom}
      isConnectableStart={false} isConnectableEnd={true}
      style={{ ...baseHandleStyle, background: color, bottom: -7, opacity: 0, zIndex: 90 }} />
    <Handle id="left" type="target" position={Position.Left}
      isConnectableStart={false} isConnectableEnd={true}
      style={{ ...baseHandleStyle, background: color, left: -7, opacity: 0, zIndex: 90 }} />
  </>
);
