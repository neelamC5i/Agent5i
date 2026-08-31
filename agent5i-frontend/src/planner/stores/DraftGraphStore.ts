/**
 * DraftGraph state store (Zustand) with snapshot-based undo/redo.
 *
 * Each undoable mutation pushes the prior `DraftGraph` onto `undoStack`
 * with a human-readable description. Undo restores the snapshot and moves
 * the current graph onto `redoStack`; redo is the mirror.
 *
 * Stacks are session-only: cleared on revert, preserved across save.
 */

import { create } from 'zustand';
import { DraftGraph, DraftNode, DraftEdge, ValidationResult } from '@/planner/shared/types/draftGraph';
import { newNodeId, newEdgeId } from '@/planner/shared/utils/ids';

// TODO: Port nodeIdentity utility from manual-editor/utils/nodeIdentity
// import { isSystemReadOnlyNode } from './utils/nodeIdentity';
function isSystemReadOnlyNode(node: DraftNode): boolean {
  return node.type === 'start' || node.type === 'end';
}

interface Snapshot {
  graph: DraftGraph;
  description: string;
}

export interface SetDraftGraphOptions {
  /**
   * - true (default): loading from server / chat - the graph IS the baseline.
   * - false: re-seed inside an undo chain (e.g. revert to default that the
   *   user still wants to undo); preserves `isDirty`.
   */
  resetDirty?: boolean;
}

interface DraftGraphStore {
  draftGraph: DraftGraph | null;
  isDirty: boolean;
  isSaving: boolean;
  validationResult: ValidationResult | null;
  layoutMode: 'AI' | 'MANUAL';
  undoStack: Snapshot[];
  redoStack: Snapshot[];
  lastCommandDescription: string | null;
  /**
   * Position the active drag started from. Read it via `selectDragNodeId`
   * to derive "what's being dragged?" without tracking it separately.
   */
  dragStartPosition: { nodeId: string; position: { x: number; y: number } } | null;

  setDraftGraph: (graph: DraftGraph, options?: SetDraftGraphOptions) => void;
  addNode: (node: Omit<DraftNode, 'id'>) => void;
  updateNode: (nodeId: string, updates: Partial<DraftNode>) => void;
  deleteNode: (nodeId: string) => void;
  startDrag: (nodeId: string) => void;
  endDrag: (nodeId: string, finalPosition: { x: number; y: number }) => void;
  addEdge: (edge: Omit<DraftEdge, 'id'>) => void;
  deleteEdge: (edgeId: string) => void;
  applyAutoLayoutWithUndo: (newGraph: DraftGraph) => void;
  undo: () => void;
  redo: () => void;
  canUndo: () => boolean;
  canRedo: () => boolean;
  clearUndoHistory: () => void;
  setValidationResult: (result: ValidationResult) => void;
  markClean: () => void;
  setSaving: (saving: boolean) => void;
  setLayoutMode: (mode: 'AI' | 'MANUAL') => void;
  reset: () => void;
}

export const useDraftGraphStore = create<DraftGraphStore>((set: any, get: any) => {
  /**
   * Single chokepoint for undoable mutations. Snapshots the current graph
   * onto the undo stack BEFORE applying `mutate`, then publishes the new
   * graph and clears the redo stack.
   */
  const commit = (description: string, mutate: (g: DraftGraph) => DraftGraph) => {
    const state = get();
    if (!state.draftGraph) return;
    const before = state.draftGraph;
    const next = mutate(before);
    set({
      draftGraph: next,
      isDirty: true,
      undoStack: [...state.undoStack, { graph: before, description }],
      redoStack: [],
      lastCommandDescription: description,
    });
  };

  return {
    draftGraph: null,
    isDirty: false,
    isSaving: false,
    validationResult: null,
    layoutMode: 'AI',
    undoStack: [],
    redoStack: [],
    lastCommandDescription: null,
    dragStartPosition: null,

    setDraftGraph: (graph: DraftGraph, options: SetDraftGraphOptions = {}) => {
      const { resetDirty = true } = options;
      set({
        draftGraph: graph,
        ...(resetDirty ? { isDirty: false } : {}),
        validationResult: null,
      });
    },

    addNode: (nodeData: Omit<DraftNode, 'id'>) => {
      const newNode: DraftNode = {
        ...nodeData,
        id: newNodeId(),
        origin: 'USER_EDIT',
        editable: true,
        edited_at: new Date().toISOString(),
      };
      commit(`Add ${newNode.type}: ${newNode.label}`, (g) => ({
        ...g,
        nodes: [...g.nodes, newNode],
      }));
    },

    updateNode: (nodeId: string, updates: Partial<DraftNode>) => {
      const state = get();
      if (!state.draftGraph) return;
      const existing = state.draftGraph.nodes.find((n: DraftNode) => n.id === nodeId);
      if (!existing) return;

      const labelChanged =
        updates.label !== undefined && updates.label !== existing.label;
      const description = updates.label
        ? 'Rename node'
        : updates.position
          ? 'Move node'
          : 'Update node';

      commit(description, (g) => ({
        ...g,
        nodes: g.nodes.map((n) =>
          n.id === nodeId
            ? {
                ...n,
                ...updates,
                previous_origin:
                  labelChanged && !n.previous_origin ? n.origin : n.previous_origin,
                edited_at: new Date().toISOString(),
              }
            : n,
        ),
      }));
    },

    deleteNode: (nodeId: string) => {
      const state = get();
      if (!state.draftGraph) return;
      const nodeToDelete = state.draftGraph.nodes.find((n: DraftNode) => n.id === nodeId);
      if (!nodeToDelete) return;
      if (isSystemReadOnlyNode(nodeToDelete)) {
        console.warn('Cannot delete system-injected Start or End nodes');
        return;
      }
      commit(`Delete node: ${nodeToDelete.label || nodeId}`, (g) => ({
        ...g,
        nodes: g.nodes.filter((n) => n.id !== nodeId),
        edges: g.edges.filter((e) => e.source !== nodeId && e.target !== nodeId),
      }));
    },

    startDrag: (nodeId: string) => {
      const state = get();
      if (!state.draftGraph) return;
      if (state.dragStartPosition?.nodeId === nodeId) return;
      const node = state.draftGraph.nodes.find((n: DraftNode) => n.id === nodeId);
      if (node) {
        set({ dragStartPosition: { nodeId, position: { ...node.position } } });
      }
    },

    endDrag: (nodeId: string, finalPosition: { x: number; y: number }) => {
      const state = get();
      const clearDrag = { dragStartPosition: null };

      if (!state.dragStartPosition || state.dragStartPosition.nodeId !== nodeId) {
        set(clearDrag);
        return;
      }
      const startPos = state.dragStartPosition.position;
      if (startPos.x === finalPosition.x && startPos.y === finalPosition.y) {
        set(clearDrag);
        return;
      }

      commit('Move node', (g) => ({
        ...g,
        nodes: g.nodes.map((n) =>
          n.id === nodeId
            ? { ...n, position: finalPosition, positionLocked: true }
            : n,
        ),
      }));
      set(clearDrag);
    },

    addEdge: (edgeData: Omit<DraftEdge, 'id'>) => {
      const newEdge: DraftEdge = {
        ...edgeData,
        id: newEdgeId(),
        origin: 'USER_EDIT',
      };
      commit(`Add connection: ${newEdge.source} → ${newEdge.target}`, (g) => ({
        ...g,
        edges: [...g.edges, newEdge],
      }));
    },

    deleteEdge: (edgeId: string) => {
      commit('Delete connection', (g) => ({
        ...g,
        edges: g.edges.filter((e) => e.id !== edgeId),
      }));
    },

    applyAutoLayoutWithUndo: (newGraph: DraftGraph) => {
      const state = get();
      if (!state.draftGraph) return;
      const positionsByNodeId = new Map<string, { x: number; y: number }>();
      newGraph.nodes.forEach((n) => positionsByNodeId.set(n.id, n.position));
      commit('Auto-layout', (g) => ({
        ...g,
        nodes: g.nodes.map((n) => {
          const p = positionsByNodeId.get(n.id);
          return p ? { ...n, position: p } : n;
        }),
      }));
    },

    undo: () => {
      const state = get();
      if (state.undoStack.length === 0 || !state.draftGraph) return;
      const newUndoStack = [...state.undoStack];
      const snapshot = newUndoStack.pop()!;
      const currentGraph = state.draftGraph;
      set({
        draftGraph: snapshot.graph,
        isDirty: true,
        undoStack: newUndoStack,
        redoStack: [
          ...state.redoStack,
          { graph: currentGraph, description: snapshot.description },
        ],
        lastCommandDescription:
          newUndoStack.length > 0 ? newUndoStack[newUndoStack.length - 1].description : null,
      });
    },

    redo: () => {
      const state = get();
      if (state.redoStack.length === 0 || !state.draftGraph) return;
      const newRedoStack = [...state.redoStack];
      const snapshot = newRedoStack.pop()!;
      const currentGraph = state.draftGraph;
      set({
        draftGraph: snapshot.graph,
        isDirty: true,
        undoStack: [
          ...state.undoStack,
          { graph: currentGraph, description: snapshot.description },
        ],
        redoStack: newRedoStack,
        lastCommandDescription: snapshot.description,
      });
    },

    canUndo: () => get().undoStack.length > 0,
    canRedo: () => get().redoStack.length > 0,

    clearUndoHistory: () => {
      set({
        undoStack: [],
        redoStack: [],
        lastCommandDescription: null,
        dragStartPosition: null,
      });
    },

    setValidationResult: (result: ValidationResult) => set({ validationResult: result }),
    markClean: () => set({ isDirty: false }),
    setSaving: (saving: boolean) => set({ isSaving: saving }),
    setLayoutMode: (mode: 'AI' | 'MANUAL') => set({ layoutMode: mode }),

    reset: () => {
      set({
        draftGraph: null,
        isDirty: false,
        isSaving: false,
        validationResult: null,
        layoutMode: 'AI',
        undoStack: [],
        redoStack: [],
        lastCommandDescription: null,
        dragStartPosition: null,
      });
    },
  };
});

/** Id of the node currently being dragged, or null. */
export const selectDragNodeId = (s: DraftGraphStore): string | null =>
  s.dragStartPosition?.nodeId ?? null;
