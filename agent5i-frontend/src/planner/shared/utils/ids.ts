/**
 * Centralised ID generators - SINGLE SOURCE OF TRUTH.
 *
 * Replaces ad-hoc `Date.now()+Math.random()` strings scattered across the
 * codebase (see audit [M7]). All generators use `crypto.randomUUID()` which
 * is collision-resistant and standard in modern browsers / Node ≥ 19.
 *
 * Browsers: Chrome 92+, Firefox 95+, Safari 15.4+ all support
 * `crypto.randomUUID`. We provide a tiny fallback for older runtimes (e.g.
 * non-secure contexts) so this module can be used unconditionally.
 */

const safeUuid = (): string => {
  // Modern path
  if (
    typeof crypto !== 'undefined' &&
    typeof (crypto as Crypto).randomUUID === 'function'
  ) {
    return crypto.randomUUID();
  }
  // RFC4122 v4 fallback - only reached on legacy/non-secure contexts.
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    const v = c === 'x' ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
};

export const newNodeId = (): string => `node-${safeUuid()}`;
export const newEdgeId = (): string => `edge-${safeUuid()}`;
export const newAuditId = (): string => `audit-${safeUuid()}`;

/** Bare uuid (no prefix) for callers that don't want a tagged ID. */
export const newUuid = (): string => safeUuid();
