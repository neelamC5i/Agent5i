"use client";

/**
 * Upload-doc API client.
 *
 * Multipart uploads are NOT routed through `apiFetch` because that helper
 * forces a JSON Content-Type. We use raw `fetch` here and attach the
 * Authorization header manually.
 */

import { API_URL } from '@/planner/api/apiClient';
import { ENDPOINTS } from '@/planner/api/endpoints';
import { cookieUtils } from '@/lib/cookieUtils';

import type {
  SynthesizeResponse,
  UploadedDocumentRead,
  UploadSessionRead,
} from './types';

function authHeader(): Record<string, string> {
  const token = cookieUtils.get('access-token');
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function handle<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let detail: string | undefined;
    try {
      const data = await response.json();
      detail = typeof data?.detail === 'string' ? data.detail : JSON.stringify(data);
    } catch {
      detail = await response.text();
    }
    throw new Error(detail || `Request failed with status ${response.status}`);
  }
  if (response.status === 204) return undefined as unknown as T;
  return (await response.json()) as T;
}

export async function createUploadSession(domain?: string | null): Promise<UploadSessionRead> {
  const response = await fetch(`${API_URL}${ENDPOINTS.UPLOAD_SESSIONS}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...authHeader() },
    body: JSON.stringify({ domain: domain ?? null }),
  });
  return handle<UploadSessionRead>(response);
}

export async function getUploadSession(sessionId: string): Promise<UploadSessionRead> {
  const response = await fetch(
    `${API_URL}${ENDPOINTS.UPLOAD_SESSION(sessionId)}`,
    { headers: { ...authHeader() } },
  );
  return handle<UploadSessionRead>(response);
}

/**
 * Uploads files to a session. NOTE: the backend returns the list of newly
 * created documents (not the session). Callers should re-fetch the session
 * via `getUploadSession` to get updated session state.
 */
export async function uploadFiles(
  sessionId: string,
  files: File[],
  domain?: string | null,
): Promise<UploadedDocumentRead[]> {
  const form = new FormData();
  for (const file of files) form.append('files', file, file.name);
  if (domain) form.append('domain', domain);

  const response = await fetch(
    `${API_URL}${ENDPOINTS.UPLOAD_SESSION_FILES(sessionId)}`,
    {
      method: 'POST',
      headers: { ...authHeader() },
      body: form,
    },
  );
  return handle<UploadedDocumentRead[]>(response);
}

/**
 * Deletes a document. The backend returns a `{ message }` ack, not the
 * session, so callers should re-fetch via `getUploadSession`.
 */
export async function deleteUploadedFile(
  sessionId: string,
  docId: string,
): Promise<void> {
  const response = await fetch(
    `${API_URL}${ENDPOINTS.UPLOAD_SESSION_FILE(sessionId, docId)}`,
    { method: 'DELETE', headers: { ...authHeader() } },
  );
  await handle<{ message: string }>(response);
}

export async function synthesizeUploadSession(
  sessionId: string,
): Promise<SynthesizeResponse> {
  const response = await fetch(
    `${API_URL}${ENDPOINTS.UPLOAD_SESSION_SYNTHESIZE(sessionId)}`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...authHeader() },
    },
  );
  return handle<SynthesizeResponse>(response);
}
