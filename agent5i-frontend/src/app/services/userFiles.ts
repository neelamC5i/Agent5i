import { BASE_URL } from "@/app/services/config";
import { cookieUtils } from "@/lib/cookieUtils";

/**
 * Path segment for user-files API, relative to BASE_URL.
 * Override with NEXT_PUBLIC_USER_FILES_PATH when backend mounts elsewhere (e.g. /api/user-files).
 */
function userFilesBaseUrl(): string {
  const base = (BASE_URL || "").replace(/\/$/, "");
  const segment =
    (typeof process !== "undefined" && process.env.NEXT_PUBLIC_USER_FILES_PATH) || "/user-files";
  const path = segment.startsWith("/") ? segment : `/${segment}`;
  return `${base}${path}`;
}

/** Align fields with backend OpenAPI when the user-files API ships. */
export type UserFileListItem = {
  name: string;
  size?: number;
  last_modified?: string;
  download_url?: string;
  /** When present, use for DELETE; otherwise `name` is treated as the blob path. */
  blob_name?: string;
};

export type UserFilesListResponse = {
  files: UserFileListItem[];
};

export type UserFileUploadResponse = Partial<UserFileListItem> & Record<string, unknown>;

export class UserFilesApiError extends Error {
  constructor(
    message: string,
    public readonly status: number
  ) {
    super(message);
    this.name = "UserFilesApiError";
  }
}

export function deleteBlobNameFromItem(item: UserFileListItem): string {
  return item.blob_name ?? item.name;
}

function bearer(): string {
  const token = cookieUtils.get("access-token");
  return token ? `Bearer ${token}` : "";
}

async function readErrorMessage(response: Response): Promise<string> {
  try {
    const data = await response.json();
    const msg =
      (typeof data?.message === "string" && data.message) ||
      (typeof data?.detail === "string" && data.detail) ||
      (Array.isArray(data?.detail) && data.detail.map((d: { msg?: string }) => d?.msg).filter(Boolean).join(", "));
    if (msg) return String(msg);
  } catch {
    /* ignore */
  }
  return response.statusText || "Request failed";
}

function mapStatusToMessage(status: number, fallback: string): string {
  if (status === 400) {
    return "That file could not be uploaded. Check the file and try again.";
  }
  if (status === 401) {
    return "Your session has expired. Please sign in again.";
  }
  if (status === 403) {
    return "You are not allowed to do that with this file.";
  }
  if (status === 404) {
    return "That file is no longer available.";
  }
  if (status >= 500) {
    return "Something went wrong on our side. Please try again in a moment.";
  }
  return fallback;
}

/** Short TTL so many nodes / tabs share one list call; vault refresh invalidates explicitly. */
const LIST_CACHE_TTL_MS = 60_000;

type ListCacheEntry = { fetchedAt: number; files: UserFileListItem[] };

let listMemoryCache: ListCacheEntry | null = null;
let listInFlight: Promise<UserFileListItem[]> | null = null;
/** Bumped on invalidate so stale in-flight responses do not repopulate the cache. */
let userFilesListEpoch = 0;

/**
 * Clears the in-memory list cache and drops any in-flight list promise handle so the
 * next `listUserFiles()` performs a fresh network request (use after upload/delete/refresh).
 */
export function invalidateUserFilesListCache(): void {
  listMemoryCache = null;
  listInFlight = null;
  userFilesListEpoch++;
}

async function fetchUserFilesListFromNetwork(): Promise<UserFileListItem[]> {
  const response = await fetch(userFilesBaseUrl(), {
    method: "GET",
    headers: {
      Authorization: bearer(),
      Accept: "application/json",
    },
  });

  if (!response.ok) {
    const detail = await readErrorMessage(response);
    throw new UserFilesApiError(mapStatusToMessage(response.status, detail), response.status);
  }

  const data: UserFilesListResponse = await response.json();
  return Array.isArray(data.files) ? data.files : [];
}

/**
 * Lists user files with in-flight deduplication and a short memory cache to avoid
 * hammering Azure list_blobs when many components mount or effects re-run.
 */
export async function listUserFiles(): Promise<UserFileListItem[]> {
  if (listMemoryCache && Date.now() - listMemoryCache.fetchedAt < LIST_CACHE_TTL_MS) {
    return listMemoryCache.files;
  }

  if (listInFlight) {
    return listInFlight;
  }

  const epochAtStart = userFilesListEpoch;
  const pending = fetchUserFilesListFromNetwork()
    .then((files) => {
      if (epochAtStart === userFilesListEpoch) {
        listMemoryCache = { fetchedAt: Date.now(), files };
      }
      return files;
    })
    .finally(() => {
      if (listInFlight === pending) {
        listInFlight = null;
      }
    });

  listInFlight = pending;
  return pending;
}

export function uploadUserFile(
  file: File,
  onProgress?: (p: { loaded: number; total: number }) => void
): Promise<UserFileUploadResponse> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", userFilesBaseUrl());
    const auth = bearer();
    if (auth) {
      xhr.setRequestHeader("Authorization", auth);
    }
    xhr.responseType = "json";

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && onProgress) {
        onProgress({ loaded: event.loaded, total: event.total });
      }
    };

    xhr.onerror = () => {
      reject(new UserFilesApiError("We could not reach the server. Check your connection and try again.", 0));
    };

    xhr.onload = () => {
      const status = xhr.status;
      if (status >= 200 && status < 300) {
        const body = xhr.response;
        resolve((typeof body === "object" && body !== null ? body : {}) as UserFileUploadResponse);
        return;
      }
      let message = mapStatusToMessage(status, xhr.statusText || "Upload failed");
      if (typeof xhr.response === "object" && xhr.response !== null) {
        const r = xhr.response as { message?: string; detail?: string };
        if (r.message) message = mapStatusToMessage(status, r.message);
        else if (r.detail) message = mapStatusToMessage(status, String(r.detail));
      }
      reject(new UserFilesApiError(message, status));
    };

    const formData = new FormData();
    formData.append("file", file);
    xhr.send(formData);
  });
}

export async function deleteUserFile(blobName: string): Promise<void> {
  const response = await fetch(userFilesBaseUrl(), {
    method: "DELETE",
    headers: {
      Authorization: bearer(),
      "Content-Type": "application/json",
      Accept: "application/json",
    },
    body: JSON.stringify({ blob_name: blobName }),
  });

  if (!response.ok) {
    const detail = await readErrorMessage(response);
    throw new UserFilesApiError(mapStatusToMessage(response.status, detail), response.status);
  }
}
