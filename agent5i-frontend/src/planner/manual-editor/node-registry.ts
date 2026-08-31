/**
 * Single source of truth for the node kinds the editor supports.
 *
 * Adding a new kind = append one row to `NODE_KINDS` and ship its
 * component. The palette, React-Flow `nodeTypes` map, and both
 * draft<->process adapters all derive from this list.
 *
 * The reverse lookup (process->draft) uses `isPrimaryProcessType` to
 * disambiguate when two kinds share a process type (today: action and
 * annotation both serialise to `task` - action is the canonical one).
 */

import type { FC } from 'react';
import { type Node, type NodeProps } from '@xyflow/react';
import {
  Circle,
  Diamond,
  Play,
  Square,
  StickyNote,
  type LucideIcon,
} from 'lucide-react';

import type {
  DraftNode,
  DraftNodeWithCallbacks,
  ProcessNode,
} from '@/planner/shared/types/draftGraph';
import { EditableAnnotationNode } from './node-types/AnnotationNode';
import { EditableDecisionNode } from './node-types/DecisionNode';
import { EditableEndNode } from './node-types/EndNode';
import { EditableStartNode } from './node-types/StartNode';
import { EditableTaskNode } from './node-types/TaskNode';

export type PaletteKey = 'start' | 'action' | 'decision' | 'annotation' | 'end';
export type DraftNodeType = DraftNode['type'];
export type ProcessNodeType = NonNullable<ProcessNode['type']>;

export interface NodeKindDescriptor {
  /** dataTransfer string set by the palette and read by `EditorCanvas.onDrop`. */
  paletteKey: PaletteKey;
  /** Type stored on `DraftNode.type`; drives the React Flow `nodeTypes` lookup. */
  draftType: DraftNodeType;
  /** Type stored on `ProcessNode.type` for backend persistence. */
  processType: ProcessNodeType;
  /**
   * When multiple kinds share the same `processType` (e.g. action + annotation
   * both serialise to `task`), exactly one MUST set this so the reverse
   * lookup picks the canonical kind. Defaults to false.
   */
  isPrimaryProcessType?: boolean;
  /** Default label set when this kind is dropped from the palette. */
  defaultLabel: string;
  paletteLabel: string;
  paletteIcon: LucideIcon;
  paletteColor: string;
  paletteBgColor: string;
  paletteDescription: string;
  component: FC<NodeProps<Node<DraftNodeWithCallbacks>>>;
}

export const NODE_KINDS: NodeKindDescriptor[] = [
  {
    paletteKey: 'start',
    draftType: 'trigger',
    processType: 'start',
    isPrimaryProcessType: true,
    defaultLabel: 'START',
    paletteLabel: 'Start',
    paletteIcon: Play,
    paletteColor: '#16a34a',
    paletteBgColor: '#dcfce7',
    paletteDescription: 'Process start point',
    component: EditableStartNode,
  },
  {
    paletteKey: 'action',
    draftType: 'action',
    processType: 'task',
    isPrimaryProcessType: true,
    defaultLabel: 'New Task',
    paletteLabel: 'Task',
    paletteIcon: Square,
    paletteColor: '#3b82f6',
    paletteBgColor: '#dbeafe',
    paletteDescription: 'Action or task step',
    component: EditableTaskNode,
  },
  {
    paletteKey: 'decision',
    draftType: 'decision',
    processType: 'decision',
    isPrimaryProcessType: true,
    defaultLabel: 'Decision?',
    paletteLabel: 'Decision',
    paletteIcon: Diamond,
    paletteColor: '#f59e0b',
    paletteBgColor: '#fef3c7',
    paletteDescription: 'Decision point (Yes/No)',
    component: EditableDecisionNode,
  },
  {
    paletteKey: 'annotation',
    draftType: 'annotation',
    // Annotations have no distinct process type; they fall through to 'task'
    // on save and the action kind owns the reverse mapping.
    processType: 'task',
    defaultLabel: 'Note',
    paletteLabel: 'Note',
    paletteIcon: StickyNote,
    paletteColor: '#d97706',
    paletteBgColor: '#fef3c7',
    paletteDescription: 'Sticky-note annotation',
    component: EditableAnnotationNode,
  },
  {
    paletteKey: 'end',
    draftType: 'end',
    processType: 'end',
    isPrimaryProcessType: true,
    defaultLabel: 'END',
    paletteLabel: 'End',
    paletteIcon: Circle,
    paletteColor: '#dc2626',
    paletteBgColor: '#fee2e2',
    paletteDescription: 'Process end point',
    component: EditableEndNode,
  },
];

/** Registry-backed React Flow `nodeTypes` map. */
export const editableNodeTypes: Partial<
  Record<DraftNodeType, NodeKindDescriptor['component']>
> = Object.fromEntries(NODE_KINDS.map((k) => [k.draftType, k.component]));

/** palette dataTransfer key -> draft node type (defaults to action). */
export function draftTypeForPaletteKey(key: string): DraftNodeType {
  return NODE_KINDS.find((k) => k.paletteKey === key)?.draftType ?? 'action';
}

/** palette dataTransfer key -> default label (defaults to "New Node"). */
export function defaultLabelForPaletteKey(key: string): string {
  return (
    NODE_KINDS.find((k) => k.paletteKey === key)?.defaultLabel ?? 'New Node'
  );
}

/** draft node type -> persisted process type (defaults to 'task'). */
export function processTypeForDraftType(t: DraftNodeType): ProcessNodeType {
  return NODE_KINDS.find((k) => k.draftType === t)?.processType ?? 'task';
}

/**
 * persisted process type -> draft node type (defaults to 'action').
 * Picks the kind flagged `isPrimaryProcessType` to disambiguate when
 * multiple kinds share the same processType.
 */
export function draftTypeForProcessType(
  t: ProcessNodeType | undefined,
): DraftNodeType {
  if (!t) return 'action';
  return (
    NODE_KINDS.find((k) => k.processType === t && k.isPrimaryProcessType)
      ?.draftType ?? 'action'
  );
}
