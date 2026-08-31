/**
 * Single source of truth for "is this node off-limits to the user?".
 * Every layer (store, page, node components) MUST go through these
 * predicates so deletion rules can never drift between them.
 */

import type { DraftNode } from '@/planner/shared/types/draftGraph';
import { SYNTHETIC_NODE_FLAG } from '../adapters/processToDraft';

/** A node injected by the editor as visual scaffolding. */
export const isSyntheticNode = (
  n: Pick<DraftNode, 'metadata'>,
): boolean => Boolean(n.metadata?.[SYNTHETIC_NODE_FLAG]);

/**
 * A node the user is not allowed to delete or rewrite. Covers:
 *   1. Synthetic START/END the editor injected.
 *   2. RULE_INSERT trigger/end nodes that are explicitly non-editable.
 *
 * Operates on the structural fields only - callers pass either a full
 * DraftNode or a `DraftNodeWithCallbacks` (which extends DraftNode).
 */
export const isSystemReadOnlyNode = (
  n: Pick<DraftNode, 'type' | 'editable' | 'origin' | 'metadata'>,
): boolean =>
  isSyntheticNode(n) ||
  ((n.type === 'trigger' || n.type === 'end') &&
    n.editable === false &&
    n.origin === 'RULE_INSERT');
