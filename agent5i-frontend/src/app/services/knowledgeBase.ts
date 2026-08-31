import { BASE_URL } from "./config";
import { cookieUtils } from "@/lib/cookieUtils";

const KB_BASE = `${BASE_URL}/knowledge_base`;

function authHeaders(json = true): HeadersInit {
  const h: HeadersInit = {
    Authorization: `Bearer ${cookieUtils.get("access-token")}`,
  };
  if (json) h["Content-Type"] = "application/json";
  return h;
}

// ─── Types ───────────────────────────────────────────────────

export interface KBDocument {
  id: number;
  knowledge_base_id: number;
  filename: string;
  blob_url: string;
  chunk_count: number;
  status: "indexed" | "processing" | "failed" | string;
  indexed_at: string | null;
  error_message: string;
  created_at: string;
  updated_at: string;
}

export interface SearchResultItem {
  id: string;
  content: string;
  source: string;
  document_id: string;
  chunk_index: number;
  score: number;
  reranker_score: number;
}

export interface SearchResponse {
  knowledge_base_id: number;
  query: string;
  top_k: number;
  results: SearchResultItem[];
  document_id?: number;
  doc_ids?: number[];
}

export interface PermissionUser {
  user_id: number;
  username: string;
  access_level: "viewer" | "editor" | "admin";
  granted_by?: number;
  granted_at?: string;
}

export interface PermissionGroup {
  group_id: number;
  group_name: string;
  access_level: "viewer" | "editor" | "admin";
  granted_by?: number;
  granted_at?: string;
}

export interface PermissionsSnapshot {
  knowledge_base_id: number;
  owner: PermissionUser;
  user_grants: PermissionUser[];
  group_grants: PermissionGroup[];
}

// ─── Documents ───────────────────────────────────────────────

export async function listKBDocuments(): Promise<KBDocument[]> {
  const res = await fetch(`${KB_BASE}/documents/`, {
    headers: authHeaders(),
  });
  if (!res.ok) throw new Error(`Failed to list documents: ${res.status}`);
  return res.json();
}

export async function uploadKBDocument(file: File): Promise<KBDocument> {
  const formData = new FormData();
  formData.append("file", file);
  const res = await fetch(`${KB_BASE}/documents/`, {
    method: "POST",
    headers: { Authorization: `Bearer ${cookieUtils.get("access-token")}` },
    body: formData,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.error || `Upload failed: ${res.status}`);
  }
  return res.json();
}

export async function deleteKBDocument(docId: number): Promise<void> {
  const res = await fetch(`${KB_BASE}/documents/${docId}/`, {
    method: "DELETE",
    headers: authHeaders(),
  });
  if (!res.ok && res.status !== 204) {
    throw new Error(`Delete failed: ${res.status}`);
  }
}

// ─── Search ──────────────────────────────────────────────────

export async function searchKB(
  query: string,
  topK = 5
): Promise<SearchResponse> {
  const res = await fetch(`${KB_BASE}/search/`, {
    method: "POST",
    headers: authHeaders(),
    body: JSON.stringify({ query, top_k: topK }),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.error || `Search failed: ${res.status}`);
  }
  return res.json();
}

export async function searchKBDocument(
  docId: number,
  query: string,
  topK = 5
): Promise<SearchResponse> {
  const res = await fetch(`${KB_BASE}/documents/${docId}/search/`, {
    method: "POST",
    headers: authHeaders(),
    body: JSON.stringify({ query, top_k: topK }),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.error || `Search failed: ${res.status}`);
  }
  return res.json();
}

export async function searchKBDocuments(
  docIds: number[],
  query: string,
  topK = 5
): Promise<SearchResponse> {
  const res = await fetch(`${KB_BASE}/documents/search/`, {
    method: "POST",
    headers: authHeaders(),
    body: JSON.stringify({ query, top_k: topK, doc_ids: docIds }),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.error || `Search failed: ${res.status}`);
  }
  return res.json();
}

// ─── Permissions ─────────────────────────────────────────────

export async function getKBPermissions(): Promise<PermissionsSnapshot> {
  const res = await fetch(`${KB_BASE}/permissions/`, {
    headers: authHeaders(),
  });
  if (!res.ok) throw new Error(`Failed to load permissions: ${res.status}`);
  return res.json();
}

export async function grantUserPermission(
  userId: number,
  accessLevel: "viewer" | "editor" | "admin"
) {
  const res = await fetch(`${KB_BASE}/permissions/users/`, {
    method: "POST",
    headers: authHeaders(),
    body: JSON.stringify({ user_id: userId, access_level: accessLevel }),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.error || `Grant failed: ${res.status}`);
  }
  return res.json();
}

export async function updateUserPermission(
  userId: number,
  accessLevel: "viewer" | "editor" | "admin"
) {
  const res = await fetch(`${KB_BASE}/permissions/users/${userId}/`, {
    method: "PATCH",
    headers: authHeaders(),
    body: JSON.stringify({ access_level: accessLevel }),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.error || `Update failed: ${res.status}`);
  }
  return res.json();
}

export async function revokeUserPermission(userId: number): Promise<void> {
  const res = await fetch(`${KB_BASE}/permissions/users/${userId}/`, {
    method: "DELETE",
    headers: authHeaders(),
  });
  if (!res.ok && res.status !== 204) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.error || `Revoke failed: ${res.status}`);
  }
}

export async function grantGroupPermission(
  groupId: number,
  accessLevel: "viewer" | "editor" | "admin"
) {
  const res = await fetch(`${KB_BASE}/permissions/groups/`, {
    method: "POST",
    headers: authHeaders(),
    body: JSON.stringify({ group_id: groupId, access_level: accessLevel }),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.error || `Grant failed: ${res.status}`);
  }
  return res.json();
}

export async function updateGroupPermission(
  groupId: number,
  accessLevel: "viewer" | "editor" | "admin"
) {
  const res = await fetch(`${KB_BASE}/permissions/groups/${groupId}/`, {
    method: "PATCH",
    headers: authHeaders(),
    body: JSON.stringify({ access_level: accessLevel }),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.error || `Update failed: ${res.status}`);
  }
  return res.json();
}

export async function revokeGroupPermission(groupId: number): Promise<void> {
  const res = await fetch(`${KB_BASE}/permissions/groups/${groupId}/`, {
    method: "DELETE",
    headers: authHeaders(),
  });
  if (!res.ok && res.status !== 204) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.error || `Revoke failed: ${res.status}`);
  }
}

// ─── Admin ───────────────────────────────────────────────────

export async function initSearchIndex(): Promise<{ message: string }> {
  const res = await fetch(`${KB_BASE}/index/init`, {
    method: "POST",
    headers: authHeaders(),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.error || `Init failed: ${res.status}`);
  }
  return res.json();
}
