"use client";

import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { flushSync } from "react-dom";
import { AnimatePresence, motion } from "framer-motion";
import { marked } from "marked";
import {
  MessageCircle,
  X,
  Send,
  Trash2,
  ChevronDown,
  ExternalLink,
  Copy,
  Check,
  Loader2,
  Bot,
  History,
  Plus,
  ArrowLeft,
  GripVertical,
} from "lucide-react";
import { useRouter, usePathname } from "next/navigation";
import {
  ActionEvent,
  PlatformChatMessage,
  PlatformChatSession,
  ToolEndEvent,
  ToolStartEvent,
  deletePlatformChatSession,
  fetchPlatformChatInfo,
  listPlatformChatSessions,
  loadChatHistory,
  streamPlatformChatMessage,
} from "@/app/services/platformChat";
import { STREAM_DRAIN_CHARS_PER_FRAME } from "@/lib/streamDrain";
import { useWorkflowContext, type WorkflowPayload } from "@/context/WorkflowContext";
import { mergePageContext, toApiPageContext } from "@/lib/platformChatContext";

// ─── Constants ────────────────────────────────────────────────────────────────

const DEFAULT_HEIGHT = 500;
const MIN_HEIGHT = 300;
const MAX_HEIGHT = 800;
const DEFAULT_WIDTH = 384;
const MIN_WIDTH = 320;
const MAX_WIDTH = 560;
const SESSION_KEY = "platform-chat-session";
const PANEL_SIZE_KEY = "platform-chat-panel-size";

// ─── Types ────────────────────────────────────────────────────────────────────

interface ToolActivity {
  id: string;
  tool: string;
  status: "running" | "ok" | "error";
}

function finalizeToolActivity(
  items: ToolActivity[] | undefined,
  fallbackStatus: "ok" | "error" = "ok"
): ToolActivity[] | undefined {
  if (!items?.length) return items;
  let changed = false;
  const next = items.map((t) => {
    if (t.status !== "running") return t;
    changed = true;
    return { ...t, status: fallbackStatus };
  });
  return changed ? next : items;
}

interface ChatMsg {
  id: string;
  role: "user" | "assistant";
  content: string;
  streaming?: boolean;
  actions?: ActionEvent[];
  toolActivity?: ToolActivity[];
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

function getOrCreateSessionId(): string {
  try {
    const stored = localStorage.getItem(SESSION_KEY);
    if (stored) return stored;
    const id = crypto.randomUUID();
    localStorage.setItem(SESSION_KEY, id);
    return id;
  } catch {
    return crypto.randomUUID();
  }
}

function saveSessionId(id: string) {
  try { localStorage.setItem(SESSION_KEY, id); } catch { /* ignore */ }
}

function loadPanelSize(): { height: number; width: number } {
  try {
    const raw = localStorage.getItem(PANEL_SIZE_KEY);
    if (!raw) return { height: DEFAULT_HEIGHT, width: DEFAULT_WIDTH };
    const parsed = JSON.parse(raw) as { height?: number; width?: number };
    return {
      height: Math.min(MAX_HEIGHT, Math.max(MIN_HEIGHT, parsed.height ?? DEFAULT_HEIGHT)),
      width: Math.min(MAX_WIDTH, Math.max(MIN_WIDTH, parsed.width ?? DEFAULT_WIDTH)),
    };
  } catch {
    return { height: DEFAULT_HEIGHT, width: DEFAULT_WIDTH };
  }
}

function savePanelSize(height: number, width: number) {
  try {
    localStorage.setItem(PANEL_SIZE_KEY, JSON.stringify({ height, width }));
  } catch { /* ignore */ }
}

function getModels(): string[] {
  try {
    const raw = sessionStorage.getItem("llmConnections");
    if (!raw) return ["gpt-5.4-mini"];
    const parsed = JSON.parse(raw);
    if (Array.isArray(parsed)) {
      return parsed.map((m: { name?: string }) => m.name ?? "").filter(Boolean);
    }
    return ["gpt-5.4-mini"];
  } catch {
    return ["gpt-5.4-mini"];
  }
}

function formatDate(iso: string | null): string {
  if (!iso) return "";
  const d = new Date(iso);
  const now = new Date();
  const diff = now.getTime() - d.getTime();
  if (diff < 86400000) {
    return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  }
  if (diff < 604800000) {
    return d.toLocaleDateString([], { weekday: "short" });
  }
  return d.toLocaleDateString([], { month: "short", day: "numeric" });
}

// ─── Action Card ──────────────────────────────────────────────────────────────

function ActionCard({ action }: { action: ActionEvent }) {
  const router = useRouter();
  const [copied, setCopied] = useState(false);
  const { action_type, data } = action;

  const handleCopy = (text: string) => {
    navigator.clipboard.writeText(text).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    });
  };

  if (action_type === "curl_generated" && data.curl) {
    return (
      <div className="mt-2 rounded-lg border border-border bg-muted/50 p-3 text-sm">
        <div className="mb-2 flex items-center justify-between">
          <span className="font-medium text-foreground">cURL Command</span>
          <button
            onClick={() => handleCopy(data.curl as string)}
            className="flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground"
          >
            {copied ? <Check size={12} /> : <Copy size={12} />}
            {copied ? "Copied" : "Copy"}
          </button>
        </div>
        <pre className="overflow-x-auto whitespace-pre-wrap break-all font-mono text-xs text-foreground">
          {data.curl}
        </pre>
      </div>
    );
  }

  if (action_type === "agent_created" || action_type === "agent_edited") {
    return (
      <div className="mt-2 flex items-center gap-2 rounded-lg border border-border bg-muted/50 p-3 text-sm">
        <Bot size={16} className="shrink-0 text-primary" />
        <div className="min-w-0 flex-1">
          <span className="font-medium text-foreground">{data.name ?? "Agent"}</span>
          {data.description && (
            <p className="truncate text-xs text-muted-foreground">{data.description}</p>
          )}
        </div>
        {data.id && (
          <button
            onClick={() => router.push(`/agent/${data.id}`)}
            className="flex shrink-0 items-center gap-1 rounded bg-primary/10 px-2 py-1 text-xs text-primary hover:bg-primary/20"
          >
            <ExternalLink size={10} /> Run
          </button>
        )}
      </div>
    );
  }

  if (action_type === "orchestration_created" || action_type === "orchestration_edited") {
    const nodeCount = Number(data.node_count ?? 0);
    const canOpen = Boolean(data.id) && nodeCount > 0;
    return (
      <div className="mt-2 flex items-center gap-2 rounded-lg border border-border bg-muted/50 p-3 text-sm">
        <div className="min-w-0 flex-1">
          <span className="font-medium text-foreground">{data.name ?? "Orchestration"}</span>
          {data.node_count !== undefined && (
            <p className="text-xs text-muted-foreground">
              {nodeCount === 0
                ? "No steps yet — ask the assistant to add agents on the canvas first"
                : `${String(nodeCount)} nodes`}
            </p>
          )}
        </div>
        {canOpen && (
          <button
            onClick={() => router.push(`/recipe/inactive/edit/${data.id}`)}
            className="flex shrink-0 items-center gap-1 rounded bg-primary/10 px-2 py-1 text-xs text-primary hover:bg-primary/20"
          >
            <ExternalLink size={10} /> Open
          </button>
        )}
      </div>
    );
  }

  if (action_type === "schedule_created") {
    return (
      <div className="mt-2 rounded-lg border border-border bg-muted/50 p-3 text-sm">
        <div className="flex items-center justify-between">
          <span className="font-medium text-foreground">Schedule set</span>
          <button
            onClick={() => router.push("/recipe/active")}
            className="flex items-center gap-1 text-xs text-primary hover:underline"
          >
            <ExternalLink size={10} /> View
          </button>
        </div>
        {data.cron && (
          <p className="mt-1 font-mono text-xs text-muted-foreground">
            {data.cron} ({data.timezone ?? "UTC"})
          </p>
        )}
      </div>
    );
  }

  if (action_type === "execution_result") {
    return (
      <div className="mt-2 rounded-lg border border-border bg-muted/50 p-3 text-sm">
        <div className="flex items-center justify-between">
          <span className="font-medium text-foreground">Execution result</span>
          <button
            onClick={() => router.push("/traces")}
            className="flex items-center gap-1 text-xs text-primary hover:underline"
          >
            <ExternalLink size={10} /> Traces
          </button>
        </div>
      </div>
    );
  }

  return null;
}

function ToolActivityList({ items }: { items: ToolActivity[] }) {
  if (!items.length) return null;
  return (
    <div className="mt-2 space-y-1 rounded-lg border border-border/60 bg-muted/30 px-2 py-1.5">
      {items.map((t) => (
        <div key={t.id} className="flex items-center gap-2 text-xs text-muted-foreground">
          {t.status === "running" ? (
            <Loader2 size={12} className="animate-spin shrink-0" />
          ) : t.status === "ok" ? (
            <Check size={12} className="shrink-0 text-green-600" />
          ) : (
            <X size={12} className="shrink-0 text-destructive" />
          )}
          <span className="truncate font-mono">{t.tool}</span>
        </div>
      ))}
    </div>
  );
}

// ─── Message bubble ───────────────────────────────────────────────────────────

function MessageBubble({ msg }: { msg: ChatMsg }) {
  const isUser = msg.role === "user";
  const renderedHtml =
    !isUser && !msg.streaming && msg.content
      ? (marked.parse(msg.content) as string)
      : null;

  return (
    <div className={`mb-3 flex min-w-0 ${isUser ? "justify-end" : "justify-start"}`}>
      <div className="min-w-0 max-w-[85%]">
        <div
          className={`min-w-0 rounded-2xl px-3 py-2 text-sm ${
            isUser
              ? "bg-primary text-primary-foreground"
              : "bg-muted text-foreground"
          }`}
        >
          {isUser ? (
            <p className="whitespace-pre-wrap break-words">{msg.content}</p>
          ) : renderedHtml ? (
            <div
              className="prose prose-sm max-w-none min-w-0 overflow-x-auto break-words dark:prose-invert prose-code:before:content-none prose-code:after:content-none prose-pre:overflow-x-auto [&_pre]:max-w-full [&_table]:block [&_table]:max-w-full [&_table]:overflow-x-auto [&_td]:break-words [&_th]:break-words [&_th]:whitespace-nowrap"
              dangerouslySetInnerHTML={{ __html: renderedHtml }}
            />
          ) : (
            <p className="whitespace-pre-wrap">
              {msg.content || (msg.streaming
                ? <span className="inline-block h-2 w-2 animate-pulse rounded-full bg-current opacity-60" />
                : "")}
            </p>
          )}
        </div>
        {msg.toolActivity && msg.toolActivity.length > 0 && (
          <ToolActivityList items={msg.toolActivity} />
        )}
        {msg.actions?.map((a, i) => (
          <ActionCard key={i} action={a} />
        ))}
      </div>
    </div>
  );
}

// ─── Session list panel ───────────────────────────────────────────────────────

interface SessionListProps {
  sessions: PlatformChatSession[];
  currentTabId: string;
  onSelect: (session: PlatformChatSession) => void;
  onDelete: (dbId: number) => void;
  onNew: () => void;
  onBack: () => void;
}

function SessionList({ sessions, currentTabId, onSelect, onDelete, onNew, onBack }: SessionListProps) {
  return (
    <div className="flex flex-1 flex-col overflow-hidden">
      {/* sub-header */}
      <div className="flex items-center justify-between border-b border-border px-3 py-2">
        <button
          onClick={onBack}
          className="flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground"
        >
          <ArrowLeft size={12} /> Back
        </button>
        <button
          onClick={onNew}
          className="flex items-center gap-1 rounded-md bg-primary/10 px-2 py-1 text-xs text-primary hover:bg-primary/20"
        >
          <Plus size={12} /> New chat
        </button>
      </div>

      {/* list */}
      <div className="flex-1 overflow-y-auto">
        {sessions.length === 0 && (
          <p className="px-4 py-6 text-center text-xs text-muted-foreground">No previous conversations</p>
        )}
        {sessions.map((s) => (
          <div
            key={s.db_id}
            className={`group flex cursor-pointer items-start gap-2 border-b border-border/50 px-3 py-2.5 hover:bg-muted/50 ${
              s.tab_id === currentTabId ? "bg-primary/5" : ""
            }`}
          >
            <div className="min-w-0 flex-1" onClick={() => onSelect(s)}>
              <p className={`truncate text-sm font-medium ${s.tab_id === currentTabId ? "text-primary" : "text-foreground"}`}>
                {s.tab_name || "New conversation"}
              </p>
              <p className="mt-0.5 text-xs text-muted-foreground">
                {s.message_count / 2 | 0} message{(s.message_count / 2 | 0) !== 1 ? "s" : ""} · {formatDate(s.created_at)}
              </p>
            </div>
            <button
              onClick={(e) => { e.stopPropagation(); onDelete(s.db_id); }}
              className="mt-0.5 shrink-0 rounded p-0.5 text-muted-foreground opacity-0 hover:bg-destructive/10 hover:text-destructive group-hover:opacity-100"
              title="Delete"
            >
              <Trash2 size={13} />
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}

// ─── Main widget ──────────────────────────────────────────────────────────────

export default function UniversalChatbot() {
  const pathname = usePathname();
  const {
    pageContext,
    setPageContext,
    applyWorkflowFromChat,
    setWorkflow,
    registerPlatformChatClose,
  } = useWorkflowContext();
  const effectivePageContext = useMemo(
    () => mergePageContext(pathname, pageContext),
    [pathname, pageContext]
  );

  const isWorkflowEditorPage =
    pathname.includes("/recipe/inactive/edit") ||
    pathname.includes("/recipe/inactive/flow");

  const handleOrchestrationCreated = useCallback(
    (data: ActionEvent["data"]) => {
      if (data.id == null) return;
      const wf = data.workflow as WorkflowPayload | undefined;
      setPageContext({
        page: "orchestration_edit",
        pathname,
        recipeId: data.id,
        recipeName: String(data.name ?? "Orchestration"),
        workflow: wf ?? { nodes: [], edges: [], stickyNotes: [] },
      });
      if (isWorkflowEditorPage && wf && (wf.nodes?.length ?? 0) > 0) {
        applyWorkflowFromChat(wf);
      }
    },
    [pathname, setPageContext, applyWorkflowFromChat, isWorkflowEditorPage]
  );

  // ── panel visibility & view ─────────────────────────────────────────────────
  const [isOpen, setIsOpen] = useState(false);
  const [view, setView] = useState<"chat" | "history">("chat");

  // ── chat state ──────────────────────────────────────────────────────────────
  const [messages, setMessages] = useState<ChatMsg[]>([]);
  const [input, setInput] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);

  // ── session ─────────────────────────────────────────────────────────────────
  const [sessionId, setSessionId] = useState(getOrCreateSessionId);
  const [currentDbId, setCurrentDbId] = useState<number | null>(null);
  const [historyLoaded, setHistoryLoaded] = useState(false);

  // ── sessions list ────────────────────────────────────────────────────────────
  const [sessions, setSessions] = useState<PlatformChatSession[]>([]);

  // ── model selector ───────────────────────────────────────────────────────────
  const [model, setModel] = useState("gpt-5.4-mini");
  const [models, setModels] = useState<string[]>(["gpt-5.4-mini"]);
  const [showModelSelect, setShowModelSelect] = useState(false);

  // ── panel size (resizable) ───────────────────────────────────────────────────
  const initialSize = useRef(loadPanelSize());
  const [panelHeight, setPanelHeight] = useState(initialSize.current.height);
  const [panelWidth, setPanelWidth] = useState(initialSize.current.width);
  const isDraggingHeightRef = useRef(false);
  const isDraggingWidthRef = useRef(false);
  const dragStartYRef = useRef(0);
  const dragStartXRef = useRef(0);
  const dragStartHeightRef = useRef(DEFAULT_HEIGHT);
  const dragStartWidthRef = useRef(DEFAULT_WIDTH);

  // ── refs ─────────────────────────────────────────────────────────────────────
  const chatBottomRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const streamBufferRef = useRef("");
  const rafIdRef = useRef<number | null>(null);
  const panelRef = useRef<HTMLDivElement>(null);
  const bubbleRef = useRef<HTMLButtonElement>(null);

  const refreshSessions = useCallback(async () => {
    const s = await listPlatformChatSessions();
    setSessions(s);
    const current = s.find((x) => x.tab_id === sessionId);
    if (current) setCurrentDbId(current.db_id);
    return s;
  }, [sessionId]);

  // ── Load models when panel opens ─────────────────────────────────────────────
  useEffect(() => {
    if (!isOpen) return;
    fetchPlatformChatInfo().then((info) => {
      if (info?.available_models?.length) {
        const ids = info.available_models.map((m) => m.id);
        setModels(ids);
        const defaultM = info.default_model;
        setModel((current) =>
          ids.includes(current) ? current : ids.includes(defaultM) ? defaultM : ids[0]
        );
      } else {
        const m = getModels();
        setModels(m);
        if (m.length > 0) {
          setModel((current) => (m.includes(current) ? current : m[0]));
        }
      }
    });
  }, [isOpen]);

  // ── Preload sessions when panel opens ────────────────────────────────────────
  useEffect(() => {
    if (!isOpen) return;
    refreshSessions();
  }, [isOpen, refreshSessions]);

  // ── Load current session history on mount (survives page refresh) ───────────
  useEffect(() => {
    if (historyLoaded) return;
    setHistoryLoaded(true);
    loadChatHistory(sessionId).then((result) => {
      if (result.db_id != null) setCurrentDbId(result.db_id);
      if (result.messages.length === 0) return;
      setMessages(
        result.messages.map((m: PlatformChatMessage) => ({
          id: crypto.randomUUID(),
          role: m.role,
          content: m.content,
          actions: (m.action_data ?? []).map((ad) => ({
            type: "action" as const,
            action_type: String(ad.action_type ?? ""),
            data: (ad.data ?? ad) as ActionEvent["data"],
          })).filter((a) => a.action_type),
        }))
      );
    });
  }, [historyLoaded, sessionId]);

  // ── Refresh sessions list when history view opens ────────────────────────────
  useEffect(() => {
    if (view !== "history") return;
    refreshSessions();
  }, [view, refreshSessions]);

  // ── Scroll to bottom ─────────────────────────────────────────────────────────
  useLayoutEffect(() => {
    if (isOpen && view === "chat") {
      chatBottomRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [messages, isOpen, view]);

  // ── Focus input ───────────────────────────────────────────────────────────────
  useEffect(() => {
    if (isOpen && view === "chat") {
      setTimeout(() => inputRef.current?.focus(), 80);
    }
  }, [isOpen, view]);

  // ── Register close handler for orchestrator / other page integrations ─────────
  useEffect(() => {
    registerPlatformChatClose(() => {
      setIsOpen(false);
      setShowModelSelect(false);
    });
    return () => registerPlatformChatClose(null);
  }, [registerPlatformChatClose]);

  // ── Click outside to close ───────────────────────────────────────────────────
  useEffect(() => {
    if (!isOpen && !showModelSelect) return;
    const handler = (e: Event) => {
      const target = e.target;
      if (!(target instanceof globalThis.Node)) return;
      if (panelRef.current?.contains(target) || bubbleRef.current?.contains(target)) return;
      setIsOpen(false);
      setShowModelSelect(false);
    };
    document.addEventListener("mousedown", handler, true);
    document.addEventListener("pointerdown", handler, true);
    return () => {
      document.removeEventListener("mousedown", handler, true);
      document.removeEventListener("pointerdown", handler, true);
    };
  }, [isOpen, showModelSelect]);

  // ── Resize drag (height: top handle, width: left edge) ───────────────────────
  const handleHeightResizeMouseDown = useCallback((e: React.MouseEvent) => {
    e.preventDefault();
    isDraggingHeightRef.current = true;
    dragStartYRef.current = e.clientY;
    dragStartHeightRef.current = panelHeight;
    let latestHeight = panelHeight;

    const onMove = (me: MouseEvent) => {
      if (!isDraggingHeightRef.current) return;
      const delta = dragStartYRef.current - me.clientY;
      latestHeight = Math.min(MAX_HEIGHT, Math.max(MIN_HEIGHT, dragStartHeightRef.current + delta));
      setPanelHeight(latestHeight);
    };
    const onUp = () => {
      isDraggingHeightRef.current = false;
      document.removeEventListener("mousemove", onMove);
      document.removeEventListener("mouseup", onUp);
      savePanelSize(latestHeight, panelWidth);
    };
    document.addEventListener("mousemove", onMove);
    document.addEventListener("mouseup", onUp);
  }, [panelHeight, panelWidth]);

  const handleWidthResizeMouseDown = useCallback((e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    isDraggingWidthRef.current = true;
    dragStartXRef.current = e.clientX;
    dragStartWidthRef.current = panelWidth;
    let latestWidth = panelWidth;

    const onMove = (me: MouseEvent) => {
      if (!isDraggingWidthRef.current) return;
      const delta = dragStartXRef.current - me.clientX;
      latestWidth = Math.min(MAX_WIDTH, Math.max(MIN_WIDTH, dragStartWidthRef.current + delta));
      setPanelWidth(latestWidth);
    };
    const onUp = () => {
      isDraggingWidthRef.current = false;
      document.removeEventListener("mousemove", onMove);
      document.removeEventListener("mouseup", onUp);
      savePanelSize(panelHeight, latestWidth);
    };
    document.addEventListener("mousemove", onMove);
    document.addEventListener("mouseup", onUp);
  }, [panelWidth, panelHeight]);

  // ── RAF drain (match agent page pattern — retry if React state not committed yet) ──
  const cancelRaf = useCallback(() => {
    if (rafIdRef.current !== null) {
      cancelAnimationFrame(rafIdRef.current);
      rafIdRef.current = null;
    }
  }, []);

  // ── Send message ─────────────────────────────────────────────────────────────
  const handleSend = useCallback(async () => {
    const text = input.trim();
    if (!text || isStreaming) return;
    setInput("");

    const userMsg: ChatMsg = { id: crypto.randomUUID(), role: "user", content: text };
    const assistantId = crypto.randomUUID();
    const assistantMsg: ChatMsg = {
      id: assistantId,
      role: "assistant",
      content: "",
      streaming: true,
      actions: [],
      toolActivity: [],
    };
    // Commit the user + assistant placeholders before SSE starts so the first
    // chunk/tool event cannot race a stale prev that omits this turn (fast
    // connections otherwise buffer everything and flush all at once).
    flushSync(() => {
      setMessages((prev) => [...prev, userMsg, assistantMsg]);
      setIsStreaming(true);
    });
    streamBufferRef.current = "";

    let firstChunk = true;

    const scheduleDrain = () => {
      if (rafIdRef.current === null) {
        rafIdRef.current = requestAnimationFrame(() => {
          rafIdRef.current = null;
          const text = streamBufferRef.current;
          if (!text) return;

          const slice = text.slice(0, STREAM_DRAIN_CHARS_PER_FRAME);
          streamBufferRef.current = text.slice(STREAM_DRAIN_CHARS_PER_FRAME);

          let applied = false;
          setMessages((prev) => {
            const msg = prev.find((m) => m.id === assistantId);
            if (!msg || !msg.streaming) return prev;
            applied = true;
            return prev.map((m) =>
              m.id === assistantId ? { ...m, content: m.content + slice } : m
            );
          });

          if (streamBufferRef.current) {
            scheduleDrain();
          } else if (!applied) {
            scheduleDrain();
          }
        });
      }
    };

    const upsertTool = (
      tool: string,
      status: ToolActivity["status"],
      runId?: string
    ) => {
      const id = runId ?? tool;
      flushSync(() => {
        setMessages((prev) =>
          prev.map((m) => {
            if (m.id !== assistantId) return m;
            const list = [...(m.toolActivity ?? [])];
            const idx = list.findIndex((t) => t.id === id);
            const entry: ToolActivity = { id, tool, status };
            if (idx >= 0) list[idx] = entry;
            else list.push(entry);
            return { ...m, toolActivity: list };
          })
        );
      });
    };

    await streamPlatformChatMessage({
      message: text,
      sessionId,
      model,
      pageContext: toApiPageContext(effectivePageContext),
      onChunk(content) {
        if (firstChunk) {
          firstChunk = false;
          // Commit the first tokens immediately so the bubble is non-empty before
          // RAF batching; on fast connections later chunks still drain per frame.
          flushSync(() => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId ? { ...m, content: m.content + content } : m
              )
            );
          });
        } else {
          streamBufferRef.current += content;
          scheduleDrain();
        }
      },
      onAction(event) {
        if (event.action_type === "orchestration_created") {
          handleOrchestrationCreated(event.data);
        } else if (event.action_type === "orchestration_edited") {
          const wf = event.data.workflow as WorkflowPayload | undefined;
          if (wf) {
            if (isWorkflowEditorPage) applyWorkflowFromChat(wf);
            else setWorkflow(wf);
          }
          if (event.data.id != null) {
            setPageContext({
              ...effectivePageContext,
              page: effectivePageContext.page ?? "orchestration_edit",
              pathname,
              recipeId: event.data.id,
              recipeName: String(
                event.data.name ?? effectivePageContext.recipeName ?? "Orchestration"
              ),
              workflow: wf ?? effectivePageContext.workflow,
            });
          }
        }
        flushSync(() => {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId ? { ...m, actions: [...(m.actions ?? []), event] } : m
            )
          );
        });
      },
      onToolStart(event: ToolStartEvent) {
        upsertTool(event.tool, "running", event.run_id);
      },
      onToolEnd(event: ToolEndEvent) {
        upsertTool(
          event.tool,
          event.status === "error" ? "error" : "ok",
          event.run_id
        );
      },
      onDone(_sid, metainfo) {
        cancelRaf();
        const remaining = streamBufferRef.current;
        streamBufferRef.current = "";
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantId
              ? {
                  ...m,
                  content: m.content + remaining,
                  streaming: false,
                  toolActivity: finalizeToolActivity(m.toolActivity, "ok"),
                }
              : m
          )
        );
        setIsStreaming(false);
        if (typeof metainfo.db_id === "number") setCurrentDbId(metainfo.db_id);
        const wf = metainfo.workflow as WorkflowPayload | undefined;
        if (wf && typeof wf === "object" && Array.isArray(wf.nodes)) {
          if (isWorkflowEditorPage) {
            applyWorkflowFromChat(wf);
          } else {
            // Keep session canvas in page context across chat turns (home/list/etc.)
            setWorkflow(wf);
          }
        }
        refreshSessions();
      },
      onError(err) {
        cancelRaf();
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantId
              ? {
                  ...m,
                  content: `Error: ${err.message}`,
                  streaming: false,
                  toolActivity: finalizeToolActivity(m.toolActivity, "error"),
                }
              : m
          )
        );
        setIsStreaming(false);
      },
    });
  }, [
    input,
    isStreaming,
    sessionId,
    model,
    effectivePageContext,
    cancelRaf,
    refreshSessions,
    applyWorkflowFromChat,
    handleOrchestrationCreated,
    isWorkflowEditorPage,
    setWorkflow,
    setPageContext,
  ]);

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  // ── Start new chat ────────────────────────────────────────────────────────────
  const startNewChat = useCallback(() => {
    const newId = crypto.randomUUID();
    saveSessionId(newId);
    setSessionId(newId);
    setCurrentDbId(null);
    setMessages([]);
    setHistoryLoaded(true);
    setView("chat");
  }, []);

  // ── Delete current session ────────────────────────────────────────────────────
  const deleteCurrentSession = useCallback(async () => {
    const deletedTabId = sessionId;
    if (currentDbId != null) {
      await deletePlatformChatSession({ dbId: currentDbId });
    } else if (messages.length > 0) {
      await deletePlatformChatSession({ sessionId: deletedTabId });
    }
    setSessions((prev) => prev.filter((s) => s.tab_id !== deletedTabId));
    startNewChat();
  }, [currentDbId, sessionId, messages.length, startNewChat]);

  // ── Delete a specific session from list ────────────────────────────────────────
  const deleteSession = useCallback(async (dbId: number) => {
    const deleted = sessions.find((s) => s.db_id === dbId);
    await deletePlatformChatSession({ dbId });
    setSessions((prev) => prev.filter((s) => s.db_id !== dbId));
    if (deleted?.tab_id === sessionId) {
      startNewChat();
    }
  }, [sessions, sessionId, startNewChat]);

  // ── Switch to an older session ─────────────────────────────────────────────────
  const selectSession = useCallback(async (session: PlatformChatSession) => {
    saveSessionId(session.tab_id);
    setSessionId(session.tab_id);
    setCurrentDbId(session.db_id);
    setMessages([]);
    setView("chat");
    setHistoryLoaded(true);
    const result = await loadChatHistory(session.tab_id);
    if (result.db_id != null) setCurrentDbId(result.db_id);
    setMessages(
      result.messages.map((m: PlatformChatMessage) => ({
        id: crypto.randomUUID(),
        role: m.role,
        content: m.content,
        actions: (m.action_data ?? []).map((ad) => ({
          type: "action" as const,
          action_type: String(ad.action_type ?? ""),
          data: (ad.data ?? ad) as ActionEvent["data"],
        })).filter((a) => a.action_type),
      }))
    );
  }, []);

  // ─── Render ──────────────────────────────────────────────────────────────────

  return (
    <>
      {/* Floating bubble */}
      <button
        ref={bubbleRef}
        onClick={() => setIsOpen((o) => !o)}
        className="fixed bottom-6 right-6 z-[200] flex h-12 w-12 items-center justify-center rounded-full bg-primary text-primary-foreground shadow-lg transition-all hover:scale-105 hover:shadow-xl focus:outline-none"
        aria-label="Open platform assistant"
      >
        <AnimatePresence mode="wait">
          {isOpen ? (
            <motion.span
              key="close"
              initial={{ rotate: -90, opacity: 0 }}
              animate={{ rotate: 0, opacity: 1 }}
              exit={{ rotate: 90, opacity: 0 }}
              transition={{ duration: 0.15 }}
            >
              <X size={20} />
            </motion.span>
          ) : (
            <motion.span
              key="open"
              initial={{ rotate: 90, opacity: 0 }}
              animate={{ rotate: 0, opacity: 1 }}
              exit={{ rotate: -90, opacity: 0 }}
              transition={{ duration: 0.15 }}
            >
              <MessageCircle size={20} />
            </motion.span>
          )}
        </AnimatePresence>
        {isStreaming && (
          <span className="absolute -right-0.5 -top-0.5 h-3 w-3 animate-pulse rounded-full bg-green-400" />
        )}
      </button>

      {/* Chat panel */}
      <AnimatePresence>
        {isOpen && (
          <motion.div
            ref={panelRef}
            initial={{ opacity: 0, y: 16, scale: 0.97 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 16, scale: 0.97 }}
            transition={{ duration: 0.18, ease: "easeOut" }}
            className="fixed right-6 z-[200] flex flex-col overflow-hidden rounded-2xl border border-border bg-background shadow-2xl"
            style={{ bottom: "5.5rem", height: panelHeight, width: panelWidth }}
          >
            {/* ── Width resize (left edge) ───────────────────────────────────── */}
            <div
              onMouseDown={handleWidthResizeMouseDown}
              className="absolute bottom-0 left-0 top-0 z-10 w-1.5 cursor-ew-resize hover:bg-primary/20"
              title="Drag to resize width"
            />

            {/* ── Height resize (top handle) ─────────────────────────────────── */}
            <div
              onMouseDown={handleHeightResizeMouseDown}
              className="flex cursor-ns-resize items-center justify-center border-b border-border/40 py-1 hover:bg-muted/40"
              title="Drag to resize height"
            >
              <GripVertical size={14} className="rotate-90 text-muted-foreground/50" />
            </div>

            {/* ── Header ─────────────────────────────────────────────────────── */}
            <div className="flex items-center justify-between border-b border-border bg-muted/30 px-3 py-2.5">
              <div className="flex items-center gap-2">
                <Bot size={15} className="text-primary" />
                <span className="text-sm font-semibold text-foreground">
                  {view === "history"
                    ? "Chat history"
                    : effectivePageContext.recipeName
                      ? effectivePageContext.recipeName
                      : effectivePageContext.agentName
                        ? effectivePageContext.agentName
                        : effectivePageContext.label ?? "Agent5i Assistant"}
                  {effectivePageContext.unsavedChanges && (
                    <span className="text-xs text-amber-600" title="Unsaved changes">*</span>
                  )}
                </span>
              </div>

              <div className="flex items-center gap-1">
                {view === "chat" && (
                  <>
                    {/* Model selector */}
                    <div className="relative">
                      <button
                        onClick={() => setShowModelSelect((s) => !s)}
                        className="flex items-center gap-1 rounded-md border border-border bg-background px-2 py-1 text-xs text-muted-foreground hover:text-foreground"
                      >
                        {model.length > 14 ? model.slice(0, 14) + "…" : model}
                        <ChevronDown size={10} />
                      </button>
                      {showModelSelect && (
                        <div className="absolute right-0 top-full z-10 mt-1 max-h-48 w-52 overflow-y-auto rounded-md border border-border bg-background shadow-lg">
                          {models.map((m) => (
                            <button
                              key={m}
                              onClick={() => { setModel(m); setShowModelSelect(false); }}
                              className={`block w-full px-3 py-1.5 text-left text-xs hover:bg-muted ${m === model ? "text-primary" : "text-foreground"}`}
                            >
                              {m}
                            </button>
                          ))}
                        </div>
                      )}
                    </div>

                    {/* History */}
                    <button
                      onClick={() => setView("history")}
                      className="rounded-md p-1 text-muted-foreground hover:bg-muted hover:text-foreground"
                      title="Chat history"
                    >
                      <History size={14} />
                    </button>

                    {/* New chat */}
                    <button
                      onClick={startNewChat}
                      className="rounded-md p-1 text-muted-foreground hover:bg-muted hover:text-foreground"
                      title="New chat"
                    >
                      <Plus size={14} />
                    </button>

                    {/* Delete current chat */}
                    <button
                      onClick={deleteCurrentSession}
                      className="rounded-md p-1 text-muted-foreground hover:bg-destructive/10 hover:text-destructive"
                      title="Delete this conversation"
                    >
                      <Trash2 size={14} />
                    </button>
                  </>
                )}

                {view === "history" && (
                  <button
                    onClick={() => setView("chat")}
                    className="flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground"
                  >
                    <ArrowLeft size={12} /> Back
                  </button>
                )}
              </div>
            </div>

            {/* ── Content ────────────────────────────────────────────────────── */}
            {view === "history" ? (
              <SessionList
                sessions={sessions}
                currentTabId={sessionId}
                onSelect={selectSession}
                onDelete={deleteSession}
                onNew={startNewChat}
                onBack={() => setView("chat")}
              />
            ) : (
              <>
                {/* Messages */}
                <div className="flex-1 overflow-x-hidden overflow-y-auto px-4 py-3">
                  {messages.length === 0 && (
                    <div className="flex h-full flex-col items-center justify-center text-center text-sm text-muted-foreground">
                      <Bot size={30} className="mb-3 text-primary/40" />
                      <p className="font-medium">Platform Assistant</p>
                      <p className="mt-1 text-xs leading-relaxed">
                        Create agents, build orchestrations, get API commands, run code, and more — all through conversation.
                      </p>
                    </div>
                  )}
                  {messages.map((msg) => (
                    <MessageBubble key={msg.id} msg={msg} />
                  ))}
                  {isStreaming && messages[messages.length - 1]?.role === "user" && (
                    <div className="mb-3 flex justify-start">
                      <div className="rounded-2xl bg-muted px-3 py-2">
                        <Loader2 size={14} className="animate-spin text-muted-foreground" />
                      </div>
                    </div>
                  )}
                  <div ref={chatBottomRef} />
                </div>

                {/* Input */}
                <div className="border-t border-border bg-muted/10 px-3 py-2.5">
                  <div className="flex items-end gap-2">
                    <textarea
                      ref={inputRef}
                      value={input}
                      onChange={(e) => setInput(e.target.value)}
                      onKeyDown={handleKeyDown}
                      placeholder="Ask anything about the platform…"
                      rows={1}
                      disabled={isStreaming}
                      className="flex-1 resize-none rounded-xl border border-border bg-background px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-1 focus:ring-primary disabled:opacity-50"
                      style={{ maxHeight: "100px", overflowY: "auto" }}
                      onInput={(e) => {
                        const t = e.currentTarget;
                        t.style.height = "auto";
                        t.style.height = `${Math.min(t.scrollHeight, 100)}px`;
                      }}
                    />
                    <button
                      onClick={handleSend}
                      disabled={!input.trim() || isStreaming}
                      className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-primary text-primary-foreground transition-opacity hover:opacity-90 disabled:opacity-40"
                    >
                      {isStreaming ? (
                        <Loader2 size={16} className="animate-spin" />
                      ) : (
                        <Send size={16} />
                      )}
                    </button>
                  </div>
                </div>
              </>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </>
  );
}
