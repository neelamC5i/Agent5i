import { API_URL } from '@/planner/api/apiClient';
import { REVERT_REASON_DEFAULT } from '../constants';
import type {
  ProcessData,
  ProcessNode,
  ProcessEdge,
} from '@/planner/shared/types/draftGraph';

/**
 * Typed fetch wrappers for the manual-editor backend.
 *
 * Every call takes an explicit auth `token` (so the module stays trivially
 * testable, with no auth-store coupling) and an optional `AbortSignal`.
 * Errors are thrown as plain `Error`s whose message is the server's
 * `detail` field when present.
 *
 * Network shape MUST be preserved bit-for-bit; any drift here is a
 * behaviour change visible to the backend.
 */

export type LoadedProcessData = ProcessData & {
  chart_id?: string;
  derived_from?: string;
  process_type?: string;
  id?: string;
};

export interface SaveAsDefaultPayload {
  name: string;
  description: string;
  nodes: unknown[];
  edges: unknown[];
  generated_by: string;
  conversation_id: string | null;
}

export interface SaveAsDefaultResponse {
  chart_id: string;
  process_id: string;
}

export interface CreateProcessPayload {
  name: string;
  description: string;
  nodes: ProcessNode[];
  edges: ProcessEdge[];
  edit_metadata: unknown;
  chart_id: string | null;
  derived_from: string | null;
  conversation_id: string | null;
}

export interface ManualUpdatePayload {
  nodes: ProcessNode[];
  edges: ProcessEdge[];
  edit_type: 'MANUAL';
  edit_metadata: unknown;
}

export interface SaveProcessResponse {
  process_id?: string;
  chart_id?: string;
  [key: string]: unknown;
}

export interface RevertResponse extends LoadedProcessData {
  process_id?: string;
}

interface RequestOptions {
  token: string;
  signal?: AbortSignal;
}

const authHeaders = (token: string, withJsonBody: boolean): HeadersInit => {
  const headers: Record<string, string> = {
    Authorization: `Bearer ${token}`,
  };
  if (withJsonBody) headers['Content-Type'] = 'application/json';
  return headers;
};

const parseError = async (response: Response, fallback: string): Promise<string> => {
  const errorData = (await response
    .json()
    .catch(() => ({ detail: 'Unknown error' }))) as { detail?: string };
  return errorData.detail || fallback;
};

export async function loadProcess(
  id: string,
  { token, signal }: RequestOptions,
): Promise<LoadedProcessData> {
  const response = await fetch(`${API_URL}/manual-edit/processes/${id}`, {
    headers: authHeaders(token, false),
    signal,
  });
  if (!response.ok) {
    throw new Error(
      await parseError(response, `Failed to load process: ${response.statusText}`),
    );
  }
  return (await response.json()) as LoadedProcessData;
}

export async function loadDefault(
  chartId: string,
  { token, signal }: RequestOptions,
): Promise<LoadedProcessData | null> {
  const response = await fetch(
    `${API_URL}/manual-edit/processes/default/${chartId}`,
    {
      headers: authHeaders(token, false),
      signal,
    },
  );
  if (!response.ok) return null;
  return (await response.json()) as LoadedProcessData;
}

export async function saveAsDefault(
  payload: SaveAsDefaultPayload,
  { token, signal }: RequestOptions,
): Promise<SaveAsDefaultResponse | null> {
  const response = await fetch(`${API_URL}/manual-edit/processes/default`, {
    method: 'POST',
    headers: authHeaders(token, true),
    body: JSON.stringify(payload),
    signal,
  });
  if (!response.ok) return null;
  return (await response.json()) as SaveAsDefaultResponse;
}

export async function createWorking(
  payload: CreateProcessPayload,
  { token, signal }: RequestOptions,
): Promise<SaveProcessResponse> {
  const response = await fetch(`${API_URL}/manual-edit/processes/`, {
    method: 'POST',
    headers: authHeaders(token, true),
    body: JSON.stringify(payload),
    signal,
  });
  if (!response.ok) {
    throw new Error(await parseError(response, 'Failed to save process'));
  }
  return (await response.json()) as SaveProcessResponse;
}

export async function manualUpdate(
  processId: string,
  payload: ManualUpdatePayload,
  { token, signal }: RequestOptions,
): Promise<SaveProcessResponse> {
  const response = await fetch(
    `${API_URL}/manual-edit/processes/${processId}/manual-update`,
    {
      method: 'POST',
      headers: authHeaders(token, true),
      body: JSON.stringify(payload),
      signal,
    },
  );
  if (!response.ok) {
    throw new Error(await parseError(response, 'Failed to save process'));
  }
  return (await response.json()) as SaveProcessResponse;
}

export type SyncBlueprintResult =
  | { ok: true }
  | { ok: false; reason: 'auth' | 'network' | 'validation'; message?: string };

/**
 * Sync the editor's latest graph onto conversation.current_blueprint so the
 * dashboard / chat side reflects edits when the project is reopened. Best-
 * effort: non-2xx responses are returned as `{ ok: false }` rather than
 * thrown, since the tenant_processes save already succeeded by the time this
 * is called and we don't want to fail the whole save flow over a sync glitch.
 *
 * 401 is surfaced explicitly so the caller can show a "session expired" toast
 * instead of silently dropping the user's edits.
 */
export async function syncConversationBlueprint(
  conversationId: string,
  blueprint: Record<string, unknown>,
  { token, signal }: RequestOptions,
): Promise<SyncBlueprintResult> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}/conversations/${conversationId}`, {
      method: 'PATCH',
      headers: authHeaders(token, true),
      body: JSON.stringify({ current_blueprint: blueprint }),
      signal,
    });
  } catch (err) {
    return {
      ok: false,
      reason: 'network',
      message: err instanceof Error ? err.message : 'Network error',
    };
  }

  if (response.ok) return { ok: true };

  if (response.status === 401) {
    return { ok: false, reason: 'auth', message: 'Session expired' };
  }
  if (response.status === 422 || response.status === 400) {
    return {
      ok: false,
      reason: 'validation',
      message: await parseError(response, 'Invalid blueprint payload'),
    };
  }
  return {
    ok: false,
    reason: 'network',
    message: await parseError(response, `Sync failed (${response.status})`),
  };
}

export async function revert(
  chartId: string,
  { token, signal }: RequestOptions,
): Promise<RevertResponse> {
  const response = await fetch(`${API_URL}/manual-edit/processes/revert`, {
    method: 'POST',
    headers: authHeaders(token, true),
    body: JSON.stringify({
      chart_id: chartId,
      revert_reason: REVERT_REASON_DEFAULT,
    }),
    signal,
  });
  if (!response.ok) {
    throw new Error(await parseError(response, 'Failed to revert to DEFAULT'));
  }
  return (await response.json()) as RevertResponse;
}
