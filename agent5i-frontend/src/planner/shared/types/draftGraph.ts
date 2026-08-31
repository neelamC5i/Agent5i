/**
 * DraftGraph Type Definitions
 * 
 * This is the single source of truth for manual process editing.
 * These types mirror the backend DraftGraph schema exactly.
 */

export type NodeOrigin = 'LLM' | 'USER_EDIT' | 'RULE_INSERT';
export type NodeType = 'trigger' | 'action' | 'decision' | 'end' | 'annotation' | 'start';

export interface DraftNode {
  id: string;
  type: NodeType;
  label: string;
  position: {
    x: number;
    y: number;
  };
  origin: NodeOrigin;
  editable: boolean;
  metadata?: Record<string, any>;
  
  // Extended fields from existing ProcessNode
  description?: string;
  department?: string;
  swimlane?: string;
  system?: string;
  sla_minutes?: number;
  kpis?: string[];
  
  // Editor-specific fields (not persisted)
  previous_origin?: NodeOrigin;
  edited_at?: string;
  edited_by?: string;
  // Lock position when user manually moves node
  positionLocked?: boolean;
}

/**
 * Runtime node payload that flows from `projectNodes` into React Flow's
 * `data` prop. `DraftNode` carries persisted state; the callback bag is
 * appended at projection time so editable nodes can mutate the store
 * without reaching for `(data as any).onUpdate`.
 *
 * Add new callbacks here (NOT inline in the projection layer) so node
 * components have a single typed contract.
 */
export interface DraftNodeCallbacks {
  /** Patch a node's persisted fields (label, swimlane, description, ...). */
  onUpdate?: (updates: Partial<DraftNode>) => void;
  /** Delete this node and its incident edges. */
  onDelete?: () => void;
  /** Notify the page that an inline editor opened (suppresses re-projection). */
  onEditingStart?: () => void;
  /** Notify the page that the inline editor closed. */
  onEditingEnd?: () => void;
  /**
   * Distinct, non-empty swimlane names already present in the graph.
   * Drives the Department `<select>` so users can only choose lanes
   * that exist in the legend (plus a "+ New department…" custom option).
   */
  availableSwimlanes?: string[];
}

export type DraftNodeWithCallbacks = DraftNode & DraftNodeCallbacks & Record<string, unknown>;

export interface DraftEdge {
  id: string;
  source: string;
  target: string;
  label?: string;
  origin: NodeOrigin;
  
  // Handle IDs for directional connections (Lucidchart-style)
  // These MUST be persisted to maintain edge direction intent
  sourceHandle?: string;  // 'top' | 'bottom' | 'left' | 'right' | 'yes' | 'no'
  targetHandle?: string;  // 'top' | 'bottom' | 'left' | 'right'
  
  // Editor-specific fields
  condition?: string;
}

export interface DraftGraph {
  nodes: DraftNode[];
  edges: DraftEdge[];
  version: number;
  audit_id: string;
  
  // Optional metadata
  locked_by_manual_edit?: boolean;
  edited_at?: string;
  edited_by?: string;
}

export interface ValidationIssue {
  type: 'error' | 'warning' | 'info';
  node_id?: string;
  edge_id?: string;
  message: string;
  auto_fix?: {
    description: string;
    action: () => void;
  };
}

export interface ValidationResult {
  valid: boolean;
  issues: ValidationIssue[];
}

export interface ProcessNode {
  id: string;
  label?: string;
  name?: string;
  description?: string;
  type?: 'task' | 'decision' | 'end' | 'start' | 'parallel_gateway';
  kind?: 'event' | 'activity' | 'decision' | 'subprocess';
  swimlane?: string;
  department?: string;
  automation_potential?: number;
  time_manual?: string;
  time_automated?: string;
  compliance?: string[];
  decision_point?: boolean;
  conditions?: { yes: string; no: string };
  system?: string;
  sla_minutes?: number;
  kpis?: string[];
  // Position for preserving user's node placement
  position?: { x: number; y: number };
}

export interface ProcessEdge {
  // Optional ID used only on the frontend to preserve edge geometry between
  // read-only and edit modes. The backend ignores this field.
  id?: string;
  source: string;
  target: string;
  label?: string;
  condition?: string;
  
  // Handle IDs for directional connections (Lucidchart-style)
  sourceHandle?: string;
  targetHandle?: string;
}

/**
 * Canonical domain literal union.
 *
 * Domains are RBAC scopes - they live in `SUPPORTED_DOMAINS`
 * (`@/planner/shared/constants/domains`). The Domain type re-states that union here
 * so editor consumers don't have to import the runtime constant just to
 * type-check a field.
 *
 * NOTE: `ProcessData.domain` stays typed as `string | Domain` because server
 * responses are not type-safe at the network boundary. New code SHOULD
 * narrow to `Domain` after validating against `SUPPORTED_DOMAINS`. (audit M12)
 */
export type Domain = 'Supply Chain' | 'Marketing';

export interface ProcessData {
  id: string;
  tenant_id: string;
  name: string;
  description?: string;
  /** Server-resolved domain. See `Domain` for the canonical literal union. */
  domain: Domain | string;
  nodes: ProcessNode[];
  edges: ProcessEdge[];
  compliance_tags?: string[];
  status: string;
  version: number;
  created_at: string;
  updated_at: string;
  
  // ENTERPRISE-GRADE: Revert to Default fields
  chart_id?: string;           // Global ID linking all versions of one logical process map
  process_type?: 'DEFAULT' | 'WORKING';  // DEFAULT = immutable AI baseline, WORKING = editable
  derived_from?: string;       // Points to DEFAULT process_id
  previous_version?: string;   // Links version history chain
  immutable?: boolean;         // True for DEFAULT processes
  generated_by?: string;       // 'LLM' for AI-generated
  revert_reason?: string;      // 'REVERT_TO_DEFAULT' when reverted
}
