import { BASE_URL } from "@/app/services/config";
import { cookieUtils } from "@/lib/cookieUtils";
import type { ApiPageContext } from "@/lib/platformChatContext";

export interface PlatformChatMessage {
  role: "user" | "assistant";
  content: string;
  action_data?: ActionData[] | null;
  created_at?: string;
}

export interface ActionData {
  id?: number;
  name?: string;
  description?: string;
  status?: string;
  curl?: string;
  result_summary?: string;
  agent_name?: string;
  result?: string;
  cron?: string;
  timezone?: string;
  node_count?: number;
  action_type?: string;
  data?: ActionData;
  [key: string]: unknown;
}

export interface ActionEvent {
  type: "action";
  action_type: string;
  data: ActionData;
}

export interface ToolStartEvent {
  type: "tool_start";
  tool: string;
  run_id?: string;
  input?: Record<string, unknown>;
}

export interface ToolEndEvent {
  type: "tool_end";
  tool: string;
  run_id?: string;
  status: "ok" | "error";
}

export interface SubChunkEvent {
  type: "sub_chunk";
  agent?: string;
  content: string;
}

export interface PlatformChatSession {
  db_id: number;
  tab_id: string;
  tab_name: string;
  created_at: string | null;
  message_count: number;
}

export interface PlatformChatHistoryResult {
  messages: PlatformChatMessage[];
  db_id: number | null;
  tab_name?: string;
}

export interface DeletePlatformChatSessionParams {
  dbId?: number;
  sessionId?: string;
}

export interface PlatformChatApiInfo {
  available_models: { id: string; label: string; provider?: string }[];
  default_model: string;
  action_types?: string[];
}

export interface StreamPlatformChatParams {
  message: string;
  sessionId: string;
  model: string;
  pageContext?: ApiPageContext | null;
  onChunk: (content: string) => void;
  onAction: (event: ActionEvent) => void;
  onToolStart?: (event: ToolStartEvent) => void;
  onToolEnd?: (event: ToolEndEvent) => void;
  onSubChunk?: (event: SubChunkEvent) => void;
  onDone: (sessionId: string, metainfo: Record<string, unknown>) => void;
  onError: (err: Error) => void;
}

function authHeader(): Headers {
  const h = new Headers();
  h.append("Authorization", `Bearer ${cookieUtils.get("access-token")}`);
  return h;
}

function parseErrorMessage(status: number, body: unknown): string {
  if (status === 403) {
    const msg =
      typeof body === "object" && body !== null && "message" in body
        ? String((body as { message: string }).message)
        : null;
    return msg ?? "Access denied. Check your model permissions or usage quota.";
  }
  if (typeof body === "object" && body !== null && "message" in body) {
    return String((body as { message: string }).message);
  }
  return `Platform chat request failed: ${status}`;
}

export const fetchPlatformChatInfo = async (): Promise<PlatformChatApiInfo | null> => {
  try {
    const res = await fetch(`${BASE_URL}/platform-chat/`, { headers: authHeader() });
    if (!res.ok) return null;
    const data = await res.json();
    return {
      available_models: data.available_models ?? [],
      default_model: data.default_model ?? "gpt-5.4-mini",
      action_types: data.action_types,
    };
  } catch {
    return null;
  }
};

export const streamPlatformChatMessage = async (
  params: StreamPlatformChatParams
): Promise<void> => {
  const {
    message,
    sessionId,
    model,
    pageContext,
    onChunk,
    onAction,
    onToolStart,
    onToolEnd,
    onSubChunk,
    onDone,
    onError,
  } = params;

  const headers = authHeader();
  headers.append("Content-Type", "application/json");

  let response: Response;
  try {
    response = await fetch(`${BASE_URL}/platform-chat/`, {
      method: "POST",
      headers,
      body: JSON.stringify({
        message,
        session_id: sessionId,
        model,
        page_context: pageContext ?? null,
      }),
    });
  } catch (err) {
    onError(err instanceof Error ? err : new Error(String(err)));
    return;
  }

  if (!response.ok || !response.body) {
    let body: unknown = null;
    try {
      body = await response.json();
    } catch {
      body = null;
    }
    onError(new Error(parseErrorMessage(response.status, body)));
    return;
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const parts = buffer.split("\n\n");
      buffer = parts.pop() ?? "";
      for (const part of parts) {
        if (!part.startsWith("data: ")) continue;
        try {
          const data = JSON.parse(part.slice(6));
          if (data.type === "chunk") onChunk(data.content);
          else if (data.type === "action") onAction(data as ActionEvent);
          else if (data.type === "tool_start" && onToolStart) onToolStart(data as ToolStartEvent);
          else if (data.type === "tool_end" && onToolEnd) onToolEnd(data as ToolEndEvent);
          else if (data.type === "sub_chunk" && onSubChunk) onSubChunk(data as SubChunkEvent);
          else if (data.type === "done") {
            const meta = { ...(data.metainfo ?? {}) };
            if (data.db_id != null) meta.db_id = data.db_id;
            if (data.workflow != null) meta.workflow = data.workflow;
            onDone(data.session_id ?? sessionId, meta);
          } else if (data.type === "error") onError(new Error(data.message));
        } catch { /* malformed frame */ }
      }
    }
  } finally {
    reader.releaseLock();
  }
};

export const loadChatHistory = async (
  sessionId: string
): Promise<PlatformChatHistoryResult> => {
  const empty: PlatformChatHistoryResult = { messages: [], db_id: null };
  try {
    const res = await fetch(
      `${BASE_URL}/platform-chat/history/?session_id=${encodeURIComponent(sessionId)}`,
      { headers: authHeader() }
    );
    if (!res.ok) return empty;
    const data = await res.json();
    return {
      messages: data.messages ?? [],
      db_id: data.db_id ?? null,
      tab_name: data.tab_name,
    };
  } catch {
    return empty;
  }
};

export const listPlatformChatSessions = async (): Promise<PlatformChatSession[]> => {
  try {
    const res = await fetch(`${BASE_URL}/platform-chat/sessions/`, { headers: authHeader() });
    if (!res.ok) return [];
    const data = await res.json();
    return data.sessions ?? [];
  } catch {
    return [];
  }
};

export const deletePlatformChatSession = async (
  params: DeletePlatformChatSessionParams
): Promise<boolean> => {
  const { dbId, sessionId } = params;
  if (dbId == null && !sessionId) return false;
  try {
    const headers = authHeader();
    headers.append("Content-Type", "application/json");
    const body: Record<string, unknown> = {};
    if (dbId != null) body.db_id = dbId;
    if (sessionId) body.session_id = sessionId;
    const res = await fetch(`${BASE_URL}/platform-chat/sessions/`, {
      method: "DELETE",
      headers,
      body: JSON.stringify(body),
    });
    return res.ok;
  } catch {
    return false;
  }
};
