/**
 * Chat Helper Utilities
 * 
 * Pure utility functions for chat-related operations.
 * No side effects, no state dependencies.
 */

import {
  ChatProcessData,
  ChatProcessNode,
  LayoutedPositions,
  PreservedEdgeGeometry,
  ChatMessage,
} from '@/planner/shared/types/chat';
import { SYNTHETIC_END_ID, SYNTHETIC_START_ID } from '@/planner/shared/constants/synthetic';

// =============================================================================
// AUTH HELPERS
// =============================================================================

/**
 * Get authentication token, handling demo mode
 */
export function getAuthToken(accessToken: string | null): string | undefined {
  const isDemoMode =
    typeof window !== 'undefined' &&
    localStorage.getItem('demo_mode') === 'true';
  return accessToken || (isDemoMode ? 'demo-token' : undefined);
}

// =============================================================================
// CONVERSATION HELPERS
// =============================================================================

/**
 * Build conversation history from messages array
 */
export function buildConversationHistory(
  messages: ChatMessage[]
): Array<{ role: string; content: string }> {
  return messages.map((m) => ({
    role: m.role,
    content: m.content,
  }));
}

// =============================================================================
// TIMELINE HELPERS
// =============================================================================

/**
 * Calculate timeline estimate based on agent architecture
 */
export function calculateTimeline(
  agentCount: number,
  averageAutomation: number
): {
  estimatedWeeks: number;
  complexityMultiplier: number;
} {
  const baseWeeks = agentCount * 2.5;
  const complexityMultiplier =
    averageAutomation > 80 ? 1.2 : averageAutomation > 60 ? 1.0 : 0.8;
  const estimatedWeeks = Math.ceil(baseWeeks * complexityMultiplier);

  return {
    estimatedWeeks,
    complexityMultiplier,
  };
}

// =============================================================================
// LAYOUT POSITION HELPERS
// =============================================================================

/**
 * Merge layouted positions into process data for edit mode
 * This ensures the editor shows the exact same diagram as read-only mode
 */
export function mergeLayoutedPositions(
  currentProcess: ChatProcessData,
  layoutedPositions: LayoutedPositions
): {
  processDataWithLayout: ChatProcessData;
  preservedEdgeGeometry: PreservedEdgeGeometry[] | null;
} {
  const positionMap = new Map(
    layoutedPositions.nodes.map((n) => [n.id, n.position])
  );
  const layoutEdges = layoutedPositions.edges;
  const originalEdges = currentProcess.edges || [];

  // Build a lookup by source/target to merge any additional metadata
  const originalEdgeBuckets = new Map<
    string,
    {
      source: string;
      target: string;
      label?: string | null;
      condition?: string | null;
      sourceHandle?: string;
      targetHandle?: string;
    }[]
  >();

  originalEdges.forEach((edge) => {
    const key = `${edge.source}::${edge.target}`;
    if (!originalEdgeBuckets.has(key)) {
      originalEdgeBuckets.set(key, []);
    }
    originalEdgeBuckets.get(key)!.push(edge);
  });

  const processDataWithLayout: ChatProcessData = {
    ...currentProcess,
    nodes: currentProcess.nodes.map((node) => ({
      ...node,
      position: positionMap.get(node.id) || node.position || { x: 0, y: 0 },
    })),
    edges: layoutEdges.map((layoutEdge) => {
      const key = `${layoutEdge.source}::${layoutEdge.target}`;
      const bucket = originalEdgeBuckets.get(key) || [];

      // Try to find the best matching original edge by label/condition
      const matchingOriginal =
        bucket.find(
          (e) =>
            (layoutEdge.label && e.label === layoutEdge.label) ||
            (layoutEdge.label && e.condition === layoutEdge.label) ||
            (!layoutEdge.label && !e.label)
        ) || bucket[0];

      return {
        id: layoutEdge.id,
        source: layoutEdge.source,
        target: layoutEdge.target,
        label:
          typeof layoutEdge.label === 'string'
            ? layoutEdge.label
            : matchingOriginal?.label || matchingOriginal?.condition || undefined,
        condition: matchingOriginal?.condition || undefined,
        sourceHandle: layoutEdge.sourceHandle || matchingOriginal?.sourceHandle,
        targetHandle: layoutEdge.targetHandle || matchingOriginal?.targetHandle,
      };
    }),
  };

  // Add START and END nodes from layout if they don't exist in currentProcess
  const startNode = layoutedPositions.nodes.find((n) => n.id === SYNTHETIC_START_ID);
  const endNode = layoutedPositions.nodes.find((n) => n.id === SYNTHETIC_END_ID);

  if (startNode && !processDataWithLayout.nodes.some((n) => n.id === SYNTHETIC_START_ID)) {
    processDataWithLayout.nodes.unshift(createSystemNode(SYNTHETIC_START_ID, 'start', 'START', startNode.position));
  }

  if (endNode && !processDataWithLayout.nodes.some((n) => n.id === SYNTHETIC_END_ID)) {
    processDataWithLayout.nodes.push(createSystemNode(SYNTHETIC_END_ID, 'end', 'END', endNode.position));
  }

  // Extract edge geometry for preservation
  const preservedEdgeGeometry: PreservedEdgeGeometry[] = layoutEdges.map((e) => ({
    id: e.id,
    waypoints: e.waypoints,
    edgeType: e.edgeType,
    originalSourceX: e.originalSourceX,
    originalSourceY: e.originalSourceY,
    originalTargetX: e.originalTargetX,
    originalTargetY: e.originalTargetY,
  }));

  return {
    processDataWithLayout,
    preservedEdgeGeometry,
  };
}

/**
 * Create a system node (START or END)
 */
function createSystemNode(
  id: string,
  type: 'start' | 'end',
  label: string,
  position: { x: number; y: number }
): ChatProcessNode {
  return {
    id,
    name: label,
    label,
    type,
    kind: 'event',
    position,
    swimlane: 'System',
    department: 'System',
    description: `Process ${type} point`,
    automation_potential: 0,
    time_manual: 'n/a',
    time_automated: 'n/a',
    decision_point: false,
    conditions: null,
    compliance: [],
    inputs: [],
    outputs: [],
  };
}

// =============================================================================
// EXPORT HELPERS
// =============================================================================

/**
 * Export process data as JSON file
 */
export function exportProcessAsJson(process: ChatProcessData, fileName?: string): void {
  const dataStr = JSON.stringify(process, null, 2);
  const blob = new Blob([dataStr], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = `${fileName || process.process_name || 'process'}.json`;
  link.click();
  URL.revokeObjectURL(url);
}

// =============================================================================
// VALIDATION HELPERS
// =============================================================================

/**
 * Validate process data structure
 */
export function validateProcessData(
  process: unknown
): process is ChatProcessData {
  if (!process || typeof process !== 'object') return false;
  
  const p = process as any;
  if (!Array.isArray(p.nodes)) return false;
  if (!Array.isArray(p.edges)) return false;
  
  return true;
}

/**
 * Check if process has valid content (not empty)
 */
export function hasValidProcessContent(process: ChatProcessData | null): boolean {
  return !!(process && Array.isArray(process.nodes) && process.nodes.length > 0);
}
