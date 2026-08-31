/**
 * Centralized domain configuration for the frontend.
 * Domain is the sole business-logic driver.
 */

// ---------------------------------------------------------------------------
// Supported domains (ONLY these two are allowed)
// ---------------------------------------------------------------------------
export const SUPPORTED_DOMAINS = ['Supply Chain', 'Marketing'] as const;
export const DEFAULT_DOMAIN = 'Supply Chain';

// ---------------------------------------------------------------------------
// Domain options for chat dropdown
// Single source of truth — import this in any component rendering domain selects
// ---------------------------------------------------------------------------
export const DOMAIN_OPTIONS = [
  { value: 'Supply Chain', label: 'Supply Chain' },
  { value: 'Marketing', label: 'Marketing' },
] as const;

// ---------------------------------------------------------------------------
// Supported industries (admin tenant setup)
// ---------------------------------------------------------------------------
export const SUPPORTED_INDUSTRIES = ['Supply Chain', 'Marketing'];

// ---------------------------------------------------------------------------
// Departments for admin tenant setup / RBAC scope
// Single source of truth — no aliases
// ---------------------------------------------------------------------------
export const DEPARTMENTS = [
  'Supply Chain',
  'Marketing',
];

// ---------------------------------------------------------------------------
// Swimlane color mappings (re-exported from the canonical source).
// All consumers SHOULD prefer importing from `@/planner/shared/constants/swimlanes`
// directly; this re-export exists only to preserve existing call sites.
// ---------------------------------------------------------------------------
export { SWIMLANE_COLORS } from './swimlanes';
