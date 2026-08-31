"use client";

/**
 * Planner API endpoints configuration.
 * Now uses the same backend as agent5i — all planner endpoints are under /api/planner/.
 */

import { BASE_URL } from "@/app/services/config";

export const API_BASE_URL = `${BASE_URL}/planner`;

export const ENDPOINTS = {
  // Chat
  CHAT: "/chat/",

  // Conversations
  CONVERSATIONS: "/conversations/",
  CONVERSATION: (id: string) => `/conversations/${id}/`,

  // Manual edit
  MANUAL_EDIT_PROCESSES: "/manual-edit/processes/",
  MANUAL_EDIT_DEFAULT: "/manual-edit/processes/default/",
  MANUAL_EDIT_REVERT: "/manual-edit/processes/revert/",
  MANUAL_EDIT_PROCESS: (id: string) => `/manual-edit/processes/${id}/`,

  // Dashboards
  DASHBOARDS: "/dashboards/",

  // Suggestions
  SUGGESTIONS: "/suggestions/",

  // Upload
  UPLOAD_SESSIONS: "/upload/sessions/",
  UPLOAD_SESSION: (id: string) => `/upload/sessions/${id}/`,
  UPLOAD_SESSION_FILES: (id: string) => `/upload/sessions/${id}/files/`,
  UPLOAD_SESSION_FILE: (id: string, docId: string) =>
    `/upload/sessions/${id}/files/${docId}/`,
  UPLOAD_SESSION_SYNTHESIZE: (id: string) =>
    `/upload/sessions/${id}/synthesize/`,

  // Agent Recommendation
  AGENT_RECOMMENDATION: "/agent-recommendation/",

  // Export to Orchestrator
  EXPORT_TO_ORCHESTRATOR_PREVIEW: (conversationId: string) =>
    `/conversations/${conversationId}/export-to-orchestrator/preview/`,
  EXPORT_TO_ORCHESTRATOR_CONFIRM: (conversationId: string) =>
    `/conversations/${conversationId}/export-to-orchestrator/confirm/`,
} as const;
