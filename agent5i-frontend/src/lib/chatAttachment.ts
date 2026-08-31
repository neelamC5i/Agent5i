export type ChatAttachmentStatus = "validating" | "uploading" | "ready" | "error";

export type ChatAttachment = {
  id: string;
  file: File;
  status: ChatAttachmentStatus;
  progress?: number;
  serverPath?: string;
  error?: string;
};

export function newAttachmentId(): string {
  if (typeof crypto !== "undefined" && crypto.randomUUID) {
    return crypto.randomUUID();
  }
  return `att-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`;
}
