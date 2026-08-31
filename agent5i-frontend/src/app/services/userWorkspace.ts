import { BASE_URL } from "@/app/services/config";
import { cookieUtils } from "@/lib/cookieUtils";

function userWorkspaceBaseUrl(): string {
  const base = (BASE_URL || "").replace(/\/$/, "");
  const segment =
    (typeof process !== "undefined" && process.env.NEXT_PUBLIC_USER_WORKSPACE_PATH) ||
    "/user-workspace";
  const path = segment.startsWith("/") ? segment : `/${segment}`;
  // Match user-files: no trailing slash avoids APPEND_SLASH redirect (auth header loss on some clients).
  return `${base}${path}`.replace(/\/$/, "");
}

export type WorkspaceFileItem = {
  name: string;
  relative_path: string;
  size: number;
  last_modified: string;
};

export type WorkspaceDirectoryItem = {
  name: string;
  relative_path: string;
};

export type UserWorkspaceListResponse = {
  user_id?: number;
  root?: string;
  path: string;
  files: WorkspaceFileItem[];
  directories: WorkspaceDirectoryItem[];
};

export class UserWorkspaceApiError extends Error {
  constructor(
    message: string,
    public readonly status: number
  ) {
    super(message);
    this.name = "UserWorkspaceApiError";
  }
}

function bearer(): string {
  const token = cookieUtils.get("access-token");
  return token ? `Bearer ${token}` : "";
}

async function readErrorMessage(response: Response): Promise<string> {
  try {
    const data = await response.json();
    const msg =
      (typeof data?.error === "string" && data.error) ||
      (typeof data?.message === "string" && data.message) ||
      (typeof data?.detail === "string" && data.detail);
    if (msg) return String(msg);
  } catch {
    /* ignore */
  }
  return response.statusText || "Request failed";
}

function mapStatusToMessage(status: number, fallback: string): string {
  if (status === 401) {
    return "Your session has expired. Please sign in again.";
  }
  if (status === 403) {
    return "You are not allowed to access this file.";
  }
  if (status === 404) {
    return "That file or folder is no longer available.";
  }
  if (status >= 500) {
    return "Something went wrong on our side. Please try again in a moment.";
  }
  return fallback;
}

export async function listUserWorkspace(path = ""): Promise<UserWorkspaceListResponse> {
  const url = new URL(userWorkspaceBaseUrl());
  if (path) {
    url.searchParams.set("path", path);
  }

  const response = await fetch(url.toString(), {
    method: "GET",
    headers: {
      Authorization: bearer(),
      Accept: "application/json",
    },
  });

  if (!response.ok) {
    const detail = await readErrorMessage(response);
    throw new UserWorkspaceApiError(mapStatusToMessage(response.status, detail), response.status);
  }

  const data: UserWorkspaceListResponse = await response.json();
  return {
    user_id: typeof data.user_id === "number" ? data.user_id : undefined,
    root: typeof data.root === "string" ? data.root : undefined,
    path: typeof data.path === "string" ? data.path : "",
    files: Array.isArray(data.files) ? data.files : [],
    directories: Array.isArray(data.directories) ? data.directories : [],
  };
}

export function userWorkspaceDownloadUrl(relativePath: string): string {
  const url = new URL(`${userWorkspaceBaseUrl().replace(/\/$/, "")}/download/`);
  url.searchParams.set("path", relativePath);
  return url.toString();
}

export async function downloadUserWorkspaceFile(
  relativePath: string,
  fileName: string
): Promise<void> {
  const response = await fetch(userWorkspaceDownloadUrl(relativePath), {
    method: "GET",
    headers: {
      Authorization: bearer(),
    },
  });

  if (!response.ok) {
    const detail = await readErrorMessage(response);
    throw new UserWorkspaceApiError(mapStatusToMessage(response.status, detail), response.status);
  }

  const blob = await response.blob();
  const objectUrl = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = objectUrl;
  anchor.download = fileName;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(objectUrl);
}

export async function deleteUserWorkspaceFile(relativePath: string): Promise<void> {
  const response = await fetch(userWorkspaceBaseUrl(), {
    method: "DELETE",
    headers: {
      Authorization: bearer(),
      "Content-Type": "application/json",
      Accept: "application/json",
    },
    body: JSON.stringify({ relative_path: relativePath }),
  });

  if (!response.ok) {
    const detail = await readErrorMessage(response);
    throw new UserWorkspaceApiError(mapStatusToMessage(response.status, detail), response.status);
  }
}
