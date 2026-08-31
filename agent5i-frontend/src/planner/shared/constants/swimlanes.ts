/**
 * Swimlane / department color palette - SINGLE SOURCE OF TRUTH.
 *
 * Both the manual editor (`EditableNodes`) and the read-only viewer
 * (`ProcessMapVisualization/SwimlaneLayout`) MUST import from this module.
 * Do not duplicate this map anywhere else.
 */

export interface SwimlaneColor {
  bg: string;
  border: string;
  text: string;
}

export const SWIMLANE_COLORS: Record<string, SwimlaneColor> = {
  // Supply Chain
  Operations: { bg: '#fef3c7', border: '#f59e0b', text: '#92400e' },
  Procurement: { bg: '#fed7aa', border: '#f97316', text: '#9a3412' },
  Warehouse: { bg: '#e0e7ff', border: '#6366f1', text: '#3730a3' },
  'Warehouse Operations': { bg: '#f3e8ff', border: '#a855f7', text: '#6b21a8' },
  Logistics: { bg: '#dbeafe', border: '#3b82f6', text: '#1e40af' },
  Production: { bg: '#dcfce7', border: '#22c55e', text: '#166534' },
  'Shipping/Receiving': { bg: '#dbeafe', border: '#3b82f6', text: '#1e40af' },
  'Supply Chain': { bg: '#e0e7ff', border: '#6366f1', text: '#3730a3' },
  'Direct Store Delivery': { bg: '#fce7f3', border: '#ec4899', text: '#9d174d' },
  Finance: { bg: '#dcfce7', border: '#22c55e', text: '#166534' },
  'Quality Control': { bg: '#f3e8ff', border: '#a855f7', text: '#6b21a8' },
  'Customer Service': { bg: '#fce7f3', border: '#ec4899', text: '#9d174d' },
  Inventory: { bg: '#fef3c7', border: '#f59e0b', text: '#92400e' },
  Shipping: { bg: '#f3e8ff', border: '#a855f7', text: '#6b21a8' },
  Planning: { bg: '#cffafe', border: '#06b6d4', text: '#0e7490' },
  Customer: { bg: '#ccfbf1', border: '#14b8a6', text: '#115e59' },

  // Marketing
  Strategy: { bg: '#dbeafe', border: '#3b82f6', text: '#1e40af' },
  Creative: { bg: '#fce7f3', border: '#ec4899', text: '#9d174d' },
  Media: { bg: '#fef3c7', border: '#f59e0b', text: '#92400e' },
  Analytics: { bg: '#e0e7ff', border: '#6366f1', text: '#3730a3' },
  'Content Team': { bg: '#dcfce7', border: '#22c55e', text: '#166534' },
  'Brand Manager': { bg: '#f3e8ff', border: '#a855f7', text: '#6b21a8' },
  'Digital Marketing': { bg: '#cffafe', border: '#06b6d4', text: '#0e7490' },
  'Campaign Manager': { bg: '#fed7aa', border: '#f97316', text: '#9a3412' },
  'Social Media': { bg: '#fef9c3', border: '#eab308', text: '#713f12' },
  Marketing: { bg: '#fce7f3', border: '#ec4899', text: '#9d174d' },

  // Healthcare / general
  Reception: { bg: '#dbeafe', border: '#3b82f6', text: '#1e40af' },
  Registration: { bg: '#dcfce7', border: '#22c55e', text: '#166534' },
  'Clinical Staff': { bg: '#fef3c7', border: '#f59e0b', text: '#92400e' },
  Nursing: { bg: '#fce7f3', border: '#ec4899', text: '#9d174d' },
  Pharmacy: { bg: '#e0e7ff', border: '#6366f1', text: '#3730a3' },
  Physician: { bg: '#fee2e2', border: '#ef4444', text: '#991b1b' },
  'Financial Counselor': { bg: '#fef9c3', border: '#eab308', text: '#713f12' },
  'Bed Management': { bg: '#cffafe', border: '#06b6d4', text: '#0e7490' },
  Transport: { bg: '#fed7aa', border: '#f97316', text: '#9a3412' },
  'Emergency Team': { bg: '#fecaca', border: '#dc2626', text: '#7f1d1d' },
  Coding: { bg: '#ccfbf1', border: '#14b8a6', text: '#115e59' },

  // Engineering / dev
  Developer: { bg: '#dbeafe', border: '#3b82f6', text: '#1e40af' },
  'CI/CD System': { bg: '#dcfce7', border: '#22c55e', text: '#166534' },
  Security: { bg: '#fee2e2', border: '#ef4444', text: '#991b1b' },
  QA: { bg: '#fef3c7', border: '#f59e0b', text: '#92400e' },
  'Release Manager': { bg: '#e0e7ff', border: '#6366f1', text: '#3730a3' },
  SRE: { bg: '#f3e8ff', border: '#a855f7', text: '#6b21a8' },
  'On-Call': { bg: '#fce7f3', border: '#ec4899', text: '#9d174d' },
  Engineering: { bg: '#ccfbf1', border: '#14b8a6', text: '#115e59' },
  Monitoring: { bg: '#cffafe', border: '#06b6d4', text: '#0e7490' },
  Product: { bg: '#fed7aa', border: '#f97316', text: '#9a3412' },
  Architecture: { bg: '#fef9c3', border: '#eab308', text: '#713f12' },
  'E-Commerce': { bg: '#dbeafe', border: '#3b82f6', text: '#1e40af' },

  // Reimagined / agent
  'AI Agents': { bg: '#ede9fe', border: '#8b5cf6', text: '#5b21b6' },
  Compliance: { bg: '#fef3c7', border: '#d97706', text: '#92400e' },
  Tools: { bg: '#dbeafe', border: '#3b82f6', text: '#1e40af' },
  System: { bg: '#f1f5f9', border: '#64748b', text: '#334155' },
  Quality: { bg: '#f3e8ff', border: '#a855f7', text: '#6b21a8' },

  Default: { bg: '#f1f5f9', border: '#64748b', text: '#334155' },
};

export const SWIMLANE_NAMES: string[] = Object.keys(SWIMLANE_COLORS);

const DYNAMIC_PALETTE: SwimlaneColor[] = [
  { bg: '#dbeafe', border: '#3b82f6', text: '#1e40af' },
  { bg: '#dcfce7', border: '#22c55e', text: '#166534' },
  { bg: '#fef3c7', border: '#f59e0b', text: '#92400e' },
  { bg: '#fce7f3', border: '#ec4899', text: '#9d174d' },
  { bg: '#e0e7ff', border: '#6366f1', text: '#3730a3' },
  { bg: '#f3e8ff', border: '#a855f7', text: '#6b21a8' },
  { bg: '#ccfbf1', border: '#14b8a6', text: '#115e59' },
  { bg: '#fee2e2', border: '#ef4444', text: '#991b1b' },
  { bg: '#cffafe', border: '#06b6d4', text: '#0e7490' },
  { bg: '#fed7aa', border: '#f97316', text: '#9a3412' },
  { bg: '#fef9c3', border: '#eab308', text: '#713f12' },
  { bg: '#ede9fe', border: '#8b5cf6', text: '#5b21b6' },
  { bg: '#fecdd3', border: '#f43f5e', text: '#9f1239' },
  { bg: '#d1fae5', border: '#10b981', text: '#065f46' },
];

const dynamicColorCache = new Map<string, SwimlaneColor>();

const hashString = (str: string): number => {
  let hash = 0;
  for (let i = 0; i < str.length; i++) {
    hash = (hash * 31 + str.charCodeAt(i)) | 0;
  }
  return Math.abs(hash);
};

/**
 * Resolves a swimlane name to a stable color triplet.
 * Falls back to a deterministic color from the dynamic palette for unknown
 * lane names (cached by name so the same lane always renders identically).
 */
export const getSwimLaneColor = (swimlane?: string): SwimlaneColor => {
  if (!swimlane) return SWIMLANE_COLORS.Default;
  if (SWIMLANE_COLORS[swimlane]) return SWIMLANE_COLORS[swimlane];
  const cached = dynamicColorCache.get(swimlane);
  if (cached) return cached;
  const color = DYNAMIC_PALETTE[hashString(swimlane) % DYNAMIC_PALETTE.length];
  dynamicColorCache.set(swimlane, color);
  return color;
};
