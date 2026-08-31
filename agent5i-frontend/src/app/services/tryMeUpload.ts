import { BASE_URL } from "@/app/services/config";
import { cookieUtils } from "@/lib/cookieUtils";

export type TryMeUploadResult = {
  path: string;
  name: string;
  size: number;
};

export class TryMeUploadError extends Error {
  constructor(
    message: string,
    public readonly status: number,
  ) {
    super(message);
    this.name = "TryMeUploadError";
  }
}

function uploadUrl(): string {
  const base = (BASE_URL || "").replace(/\/$/, "");
  return `${base}/agents/try-me/upload/`;
}

function bearer(): string | null {
  return cookieUtils.get("access-token");
}

export function uploadTryMeFile(
  file: File,
  onProgress?: (p: { loaded: number; total: number }) => void,
): Promise<TryMeUploadResult> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", uploadUrl());
    const auth = bearer();
    if (auth) {
      xhr.setRequestHeader("Authorization", `Bearer ${auth}`);
    }
    xhr.responseType = "json";

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && onProgress) {
        onProgress({ loaded: event.loaded, total: event.total });
      }
    };

    xhr.onerror = () => {
      reject(new TryMeUploadError("Could not reach the server.", 0));
    };

    xhr.onload = () => {
      const status = xhr.status;
      if (status >= 200 && status < 300) {
        const body = xhr.response as TryMeUploadResult | null;
        if (body && typeof body.path === "string") {
          resolve(body);
          return;
        }
        reject(new TryMeUploadError("Invalid upload response.", status));
        return;
      }
      let message = "Upload failed.";
      if (typeof xhr.response === "object" && xhr.response !== null) {
        const r = xhr.response as { error?: string; message?: string };
        message = r.error || r.message || message;
      }
      reject(new TryMeUploadError(message, status));
    };

    const formData = new FormData();
    formData.append("file", file);
    xhr.send(formData);
  });
}
