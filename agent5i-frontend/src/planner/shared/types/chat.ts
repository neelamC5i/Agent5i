/**
 * Chat Types and Constants
 * 
 * Centralized type definitions for the chat feature.
 * This is the single source of truth for all chat-related types.
 */

import { SUPPORTED_DOMAINS } from '@/planner/shared/constants/domains';

// =============================================================================
// CORE TYPES
// =============================================================================

/**
 * Chat message representing a single conversation turn
 */
export interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
}

/**
 * View mode for the chat interface
 */
export type ViewMode = 'chat' | 'process';

/**
 * Domain selection (sole business-logic driver)
 * Derived from SUPPORTED_DOMAINS constant — never hardcode values here.
 */
export type Domain = (typeof SUPPORTED_DOMAINS)[number];

// =============================================================================
// PROCESS TYPES
// =============================================================================

/**
 * Process node in the chat context
 * NOTE: This is a chat-specific version. For editing, see types/draftGraph.ts
 */
export interface ChatProcessNode {
  id: string;
  name: string;
  label: string;
  description: string;
  type: string;
  kind?: 'event' | 'activity' | 'decision' | 'subprocess';
  swimlane: string;
  automation_potential: number;
  time_manual: string;
  time_automated: string;
  department: string;
  decision_point: boolean;
  conditions: { yes?: string; no?: string } | null;
  compliance: string[];
  inputs: string[];
  outputs: string[];
  position?: { x: number; y: number };
}

/**
 * Process edge in the chat context
 */
export interface ChatProcessEdge {
  id?: string;
  source: string;
  target: string;
  label?: string;
  condition?: string;
  sourceHandle?: string;
  targetHandle?: string;
}

/**
 * Complete process data structure for the chat
 */
export interface ChatProcessData {
  blueprint_id?: string;
  version?: number;
  process_name?: string;
  industry?: string;
  domain?: string;
  annual_volume?: number;
  nodes: ChatProcessNode[];
  edges: ChatProcessEdge[];
  compliance?: string[];

  // ENTERPRISE-GRADE: Revert to Default fields
  chart_id?: string;           // Global ID linking all versions of one logical process map
  process_type?: 'DEFAULT' | 'WORKING';  // DEFAULT = immutable AI baseline, WORKING = editable
  derived_from?: string;       // Points to DEFAULT process_id
  process_id?: string;         // Current working process ID
}

// =============================================================================
// AGENT TYPES
// =============================================================================

/**
 * Agent log entry for tracking agent activity
 */
export interface AgentLog {
  agent: string;
  status: 'success' | 'error' | string;
  output?: any;
  error?: string;
  timestamp: number;
}


// =============================================================================
// CONVERSATION STATE (from backend)
// =============================================================================

/**
 * Objective in conversation state
 */
export interface ConversationObjective {
  id: string;
  description?: string;
  confidence?: number;
  state?: 'pending' | 'accepted' | 'locked';
}

/**
 * As-Is process state from conversation
 */
export interface AsIsProcess {
  steps?: Array<{ name: string; description?: string }>;
  roles?: string[];
  systems?: string[];
  pain_points?: string[];
}

/**
 * Tracker sub-dimension scores returned by backend
 */
export interface TrackerDetails {
  [dimension: string]: number;
}

/**
 * Full tracker state from backend
 */
export interface Tracker {
  intent_pct: number;
  process_pct: number;
  dependencies_pct: number;
  intent_details: TrackerDetails;
  process_details: TrackerDetails;
  dependencies_details: TrackerDetails;
}

/**
 * Complete conversation state returned by backend
 */
export interface ConversationState {
  phase?: string;
  tracker?: Tracker;
  completion_percentage?: number;
  dimensions_asked?: string[];
  can_generate?: boolean;
  blocking_reason?: string | null;
  summary_shown?: boolean;
  process_description?: string;
  process_name?: string;
  intent?: string;
  elements?: Record<string, any>;
  domain?: string;
  turn_count?: number;
  [key: string]: any;
}

// =============================================================================
// LAYOUT TYPES
// =============================================================================

/**
 * Layouted position for a node
 */
export interface LayoutedNodePosition {
  id: string;
  position: { x: number; y: number };
}

/**
 * Layouted edge with waypoints
 */
export interface LayoutedEdge {
  id: string;
  source: string;
  target: string;
  sourceHandle?: string;
  targetHandle?: string;
  label?: string;
  waypoints?: Array<{ x: number; y: number }>;
  edgeType?: 'yes' | 'no' | 'default';
  originalSourceX?: number;
  originalSourceY?: number;
  originalTargetX?: number;
  originalTargetY?: number;
}

/**
 * Complete layouted positions data
 */
export interface LayoutedPositions {
  nodes: LayoutedNodePosition[];
  edges: LayoutedEdge[];
}

/**
 * Edge geometry for preservation between views
 */
export interface PreservedEdgeGeometry {
  id: string;
  waypoints?: Array<{ x: number; y: number }>;
  edgeType?: 'yes' | 'no' | 'default';
  originalSourceX?: number;
  originalSourceY?: number;
  originalTargetX?: number;
  originalTargetY?: number;
}

// =============================================================================
// NAVIGATION STATE
// =============================================================================

/**
 * Navigation state from editor
 */
export interface EditorNavigationState {
  updatedProcess?: ChatProcessData;
  fromEditor?: boolean;

  // Resume-from-recent-projects fields
  conversationId?: string;
  resumeMessages?: ChatMessage[];
  resumeBlueprint?: ChatProcessData | null;
  resumeConversationState?: ConversationState | null;
  resumeDomain?: Domain;

  // View mode to restore on navigation (e.g. returning from /enhance)
  resumeViewMode?: ViewMode;
}

/**
 * Navigation state to editor
 */
export interface ToEditorNavigationState {
  processData: ChatProcessData;
  isNew: boolean;
  preserveLayout: boolean;
  preservedEdgeGeometry: PreservedEdgeGeometry[] | null;
  // ENTERPRISE-GRADE: Revert to Default fields
  chartId?: string;            // Global ID linking all versions of one logical process map
  defaultProcessId?: string;   // Points to DEFAULT process_id for revert functionality
}

// =============================================================================
// PROMPT SUGGESTION TYPES
// =============================================================================

/**
 * A dynamic prompt suggestion returned by the /suggestions/ API
 */
export interface PromptSuggestion {
  id: string;
  title: string;
  description: string;
  prompt_text: string;
}

/**
 * Response shape from GET /suggestions/
 */
export interface SuggestionsResponse {
  suggestions: PromptSuggestion[];
}

// =============================================================================
// COMPONENT PROPS
// =============================================================================

/**
 * Props for the main ChatWithAI component
 */
export interface ChatWithAIProps {
  onBack: () => void;
}

// =============================================================================
// BUCKET PROGRESS TYPES
// =============================================================================

/**
 * Bucket progress values
 */
export interface BucketProgress {
  intentProgress: number;
  processProgress: number;
  dependenciesProgress: number;
}

/**
 * Generation gating state
 */
export interface GenerationGating {
  canGenerateNow: boolean;
  missingForGeneration: string[];
  qualityGaps: string[];
}

// =============================================================================
// CONSTANTS
// =============================================================================

/**
 * Session storage keys for chat persistence
 */
export const CHAT_STORAGE_KEYS = {
  messages: 'chat_messages',
  currentProcess: 'chat_current_process',
  viewMode: 'chat_view_mode',
  conversationState: 'chat_conversation_state',
} as const;

export type ChatStorageKey = typeof CHAT_STORAGE_KEYS[keyof typeof CHAT_STORAGE_KEYS];
