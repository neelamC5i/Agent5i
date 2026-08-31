/**
 * Centralised magic strings. Anything compared with `===` against a literal
 * AND used outside the file it lives in belongs here so renames and type
 * checks happen in one place.
 */

/** Layout-mode states from `DraftGraphStore.layoutMode`. */
export const LAYOUT_MODE = {
  AI: 'AI',
  MANUAL: 'MANUAL',
} as const;
export type LayoutMode = (typeof LAYOUT_MODE)[keyof typeof LAYOUT_MODE];

/** Routing placeholder for "create a brand-new process". */
export const NEW_PROCESS_ID = 'new';

/** Synthetic node ids used when injecting visual START/END scaffolding.
 *  Re-exported from shared/constants so backend, read-only viewer, and editor
 *  share one definition.
 */
export { SYNTHETIC_END_ID, SYNTHETIC_START_ID } from '@/planner/shared/constants/synthetic';

/** Default swimlane assigned to user-dropped nodes. */
export const DEFAULT_SWIMLANE = 'Default';
/** Swimlane used for synthetic START/END scaffolding. */
export const SYSTEM_SWIMLANE = 'System';

/** Edit-type tag posted to the backend for manual edits. */
export const EDIT_TYPE_MANUAL = 'MANUAL';

/** Revert-to-default reason posted to the backend. */
export const REVERT_REASON_DEFAULT = 'REVERT_TO_DEFAULT';

// Palette default labels live in `node-registry.NODE_KINDS.defaultLabel`;
// use `defaultLabelForPaletteKey()` from the registry.
