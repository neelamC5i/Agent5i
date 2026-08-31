"use client";

import { useRef, useLayoutEffect, useState, useCallback } from "react";
import { Textarea } from "@/components/ui/textarea";
import { Button } from "@/components/ui/button";
import {
  Paperclip,
  X,
  ArrowUp,
  Copy,
  ChevronDown,
  Loader2,
  Check,
  AlertCircle,
  RotateCcw,
} from "lucide-react";
import { Messages } from "../../../../../../types/dashboard";
import { marked } from "marked";
import { useToast } from "@/hooks/use-toast";
import { cn } from "@/lib/utils";
import type { ChatAttachment } from "@/lib/chatAttachment";
import { TRY_ME_FILE_ACCEPT } from "@/lib/tryMeFileTypes";

const SCROLL_THRESHOLD = 80;

const PROSE_CLASSES =
  "prose prose-sm max-w-none text-foreground " +
  "prose-headings:text-foreground prose-headings:font-semibold " +
  "prose-strong:text-foreground " +
  "prose-code:bg-muted prose-code:text-foreground prose-code:px-1 prose-code:py-0.5 prose-code:rounded prose-code:text-xs prose-code:before:content-none prose-code:after:content-none " +
  "prose-pre:bg-muted prose-pre:text-foreground prose-pre:overflow-x-auto " +
  "prose-ul:my-1 prose-ol:my-1 prose-li:my-0.5 " +
  "prose-p:my-1 prose-p:leading-relaxed";

const SUGGESTED_PROMPTS = [
  "What can you help me with?",
  "Walk me through an example",
  "Summarize your main capabilities",
];

const CHAT_CONTENT_CLASS = "w-full px-5 sm:px-8 lg:px-12 py-6";

interface ChatSectionProps {
  chatHistory: Messages;
  chatInput: string;
  setChatInput: (value: string) => void;
  onSubmit: (event: React.FormEvent) => Promise<void>;
  loading: boolean;
  attachments: ChatAttachment[];
  onFilesPicked: (files: File[]) => void;
  onRemoveAttachment: (id: string) => void;
  onRetryAttachment: (id: string) => void;
  agentName?: string;
}

const ChatSection: React.FC<ChatSectionProps> = ({
  chatHistory,
  chatInput,
  setChatInput,
  onSubmit,
  loading,
  attachments,
  onFilesPicked,
  onRemoveAttachment,
  onRetryAttachment,
  agentName = "Agent",
}) => {
  const chatContainerRef = useRef<HTMLDivElement | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const isNearBottomRef = useRef(true);
  const [showScrollButton, setShowScrollButton] = useState(false);
  const { toast } = useToast();

  const readyAttachments = attachments.filter((a) => a.status === "ready");
  const hasUploading = attachments.some(
    (a) => a.status === "uploading" || a.status === "validating",
  );
  const canSend =
    !loading &&
    !hasUploading &&
    (Boolean(chatInput.trim()) || readyAttachments.length > 0);

  const visibleMessages = chatHistory.filter(
    (message) =>
      message.from === "user"
        ? Boolean(message.message?.trim() || (message.fileNames?.length ?? 0) > 0)
        : (message.message?.length ?? 0) > 0,
  );

  const showTypingIndicator =
    loading &&
    (() => {
      const last = chatHistory[chatHistory.length - 1];
      return (
        chatHistory.length === 0 ||
        last?.from === "user" ||
        (last?.from === "ai" && last.streaming && !last.message)
      );
    })();

  const handleScroll = useCallback(() => {
    const el = chatContainerRef.current;
    if (!el) return;
    const nearBottom =
      el.scrollHeight - el.scrollTop - el.clientHeight < SCROLL_THRESHOLD;
    isNearBottomRef.current = nearBottom;
    setShowScrollButton(!nearBottom);
  }, []);

  const scrollToBottom = useCallback(() => {
    const el = chatContainerRef.current;
    if (!el) return;
    el.scrollTop = el.scrollHeight;
    isNearBottomRef.current = true;
    setShowScrollButton(false);
  }, []);

  useLayoutEffect(() => {
    const last = chatHistory[chatHistory.length - 1];
    if (last?.from === "user" || loading) {
      isNearBottomRef.current = true;
    }
    if (isNearBottomRef.current && chatContainerRef.current) {
      chatContainerRef.current.scrollTop =
        chatContainerRef.current.scrollHeight;
    }
  }, [chatHistory, loading]);

  const copyMessage = async (text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      toast({ description: "Copied to clipboard" });
    } catch {
      toast({
        variant: "destructive",
        description: "Could not copy to clipboard",
      });
    }
  };

  const handleSuggestionClick = (prompt: string) => {
    setChatInput(prompt);
  };

  const handleFileInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const list = e.target.files;
    if (list?.length) {
      onFilesPicked(Array.from(list));
    }
    e.target.value = "";
  };

  const MessageLabel = ({ role }: { role: "user" | "ai" }) => (
    <div
      className={cn(
        "text-xs font-medium mb-1.5",
        role === "user"
          ? "text-primary-foreground/80 text-right"
          : "text-muted-foreground",
      )}
    >
      {role === "user" ? "You" : "Agent"}
    </div>
  );

  const TypingIndicator = () => (
    <div className="flex w-full justify-start">
      <div className="min-w-0 w-full max-w-[95%]">
        <MessageLabel role="ai" />
        <div className="flex items-center gap-1">
          <span className="h-2 w-2 rounded-full bg-muted-foreground/50 animate-bounce" />
          <span
            className="h-2 w-2 rounded-full bg-muted-foreground/50 animate-bounce"
            style={{ animationDelay: "0.15s" }}
          />
          <span
            className="h-2 w-2 rounded-full bg-muted-foreground/50 animate-bounce"
            style={{ animationDelay: "0.3s" }}
          />
        </div>
      </div>
    </div>
  );

  const AttachmentChip = ({ att }: { att: ChatAttachment }) => (
    <span
      className={cn(
        "inline-flex items-center gap-1 text-xs rounded-full px-2.5 py-1 max-w-[220px]",
        att.status === "error"
          ? "bg-destructive/15 text-destructive"
          : "bg-muted text-muted-foreground",
      )}
    >
      {att.status === "uploading" || att.status === "validating" ? (
        <Loader2 className="h-3 w-3 shrink-0 animate-spin" />
      ) : att.status === "ready" ? (
        <Check className="h-3 w-3 shrink-0 text-green-600" />
      ) : att.status === "error" ? (
        <AlertCircle className="h-3 w-3 shrink-0" />
      ) : (
        <Paperclip className="h-3 w-3 shrink-0" />
      )}
      <span className="truncate">{att.file.name}</span>
      {att.status === "uploading" && att.progress != null ? (
        <span className="text-[10px] opacity-80">{att.progress}%</span>
      ) : null}
      {att.status === "error" ? (
        <button
          type="button"
          onClick={() => onRetryAttachment(att.id)}
          className="p-0.5 hover:text-foreground"
          aria-label={`Retry upload ${att.file.name}`}
        >
          <RotateCcw className="h-3 w-3" />
        </button>
      ) : null}
      <button
        type="button"
        onClick={() => onRemoveAttachment(att.id)}
        className="p-0.5 hover:text-foreground"
        aria-label={`Remove ${att.file.name}`}
      >
        <X className="h-3 w-3" />
      </button>
    </span>
  );

  return (
    <div className="flex-1 min-w-0 flex flex-col overflow-hidden bg-background relative">
      <div
        className="flex-1 overflow-y-auto"
        ref={chatContainerRef}
        onScroll={handleScroll}
      >
        <div className={CHAT_CONTENT_CLASS}>
          {visibleMessages.length === 0 && !loading ? (
            <div className="flex flex-col items-center justify-center min-h-[40vh] text-center">
              <h2 className="text-lg font-semibold text-foreground mb-1">
                {agentName}
              </h2>
              <p className="text-sm text-muted-foreground mb-6 max-w-xl">
                Start a conversation — ask anything or try a suggestion below.
              </p>
              <div className="flex flex-wrap justify-center gap-2 w-full max-w-2xl">
                {SUGGESTED_PROMPTS.map((prompt) => (
                  <button
                    key={prompt}
                    type="button"
                    onClick={() => handleSuggestionClick(prompt)}
                    className="text-sm px-3 py-2 rounded-full border border-border bg-muted/50 hover:bg-muted text-foreground transition-colors"
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div
              className="space-y-5"
              aria-live="polite"
              aria-relevant="additions"
            >
              {visibleMessages.map((message, index) => (
                <div
                  key={`${message.from}-${index}-${message.streaming ? "s" : "d"}`}
                  className={cn(
                    "flex w-full",
                    message.from === "user" ? "justify-end" : "justify-start",
                  )}
                >
                  {message.from === "user" ? (
                    <div className="max-w-[75%] min-w-0 rounded-2xl rounded-br-sm bg-primary px-4 py-3 text-sm text-primary-foreground break-words">
                      <MessageLabel role="user" />
                      {(message.fileNames?.length ?? 0) > 0 && (
                        <div className="flex flex-col gap-1 mb-1.5">
                          {message.fileNames!.map((name) => (
                            <div
                              key={name}
                              className="flex items-center gap-1.5 text-primary-foreground/90"
                            >
                              <Paperclip className="h-3.5 w-3.5 shrink-0" />
                              <span className="truncate text-xs font-medium">
                                {name}
                              </span>
                            </div>
                          ))}
                        </div>
                      )}
                      {message.message?.trim() ? (
                        <p className="whitespace-pre-wrap">{message.message}</p>
                      ) : null}
                    </div>
                  ) : (
                    <div className="group relative min-w-0 w-full max-w-[95%]">
                      <MessageLabel role="ai" />
                      {message.streaming ? (
                        <p className="text-sm whitespace-pre-wrap leading-relaxed text-foreground">
                          {message.message}
                          <span
                            className="inline-block w-0.5 h-4 ml-0.5 bg-foreground/40 animate-pulse align-middle"
                            aria-hidden
                          />
                        </p>
                      ) : (
                        <div
                          className={PROSE_CLASSES}
                          dangerouslySetInnerHTML={{
                            __html: marked.parse(message.message),
                          }}
                        />
                      )}
                      {!message.streaming && message.message && (
                        <div className="mt-1 flex opacity-0 group-hover:opacity-100 transition-opacity">
                          <Button
                            type="button"
                            variant="ghost"
                            size="icon"
                            className="h-7 w-7 text-muted-foreground hover:text-foreground"
                            onClick={() => copyMessage(message.message)}
                            aria-label="Copy response"
                          >
                            <Copy className="h-3.5 w-3.5" />
                          </Button>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              ))}

              {showTypingIndicator && <TypingIndicator />}
            </div>
          )}
        </div>
      </div>

      {showScrollButton && (
        <div className="absolute bottom-28 left-1/2 -translate-x-1/2 z-10">
          <Button
            type="button"
            variant="secondary"
            size="sm"
            className="rounded-full shadow-md gap-1 h-8 px-3"
            onClick={scrollToBottom}
            aria-label="Scroll to latest messages"
          >
            <ChevronDown className="h-4 w-4" />
            Latest
          </Button>
        </div>
      )}

      <div className="shrink-0 border-t bg-background/80 backdrop-blur supports-[backdrop-filter]:bg-background/60">
        <div className={cn(CHAT_CONTENT_CLASS, "py-3 pt-3 pb-4")}>
          {attachments.length > 0 && (
            <div className="flex flex-wrap gap-1.5 mb-2">
              {attachments.map((att) => (
                <AttachmentChip key={att.id} att={att} />
              ))}
            </div>
          )}

          <div className="flex items-end gap-2 p-2 rounded-2xl border border-border bg-muted/30 shadow-sm">
            <input
              ref={fileInputRef}
              type="file"
              multiple
              accept={TRY_ME_FILE_ACCEPT}
              className="hidden"
              onChange={handleFileInputChange}
            />

            <Button
              type="button"
              variant="ghost"
              size="icon"
              className="h-9 w-9 shrink-0 text-muted-foreground hover:text-foreground rounded-full"
              onClick={() => fileInputRef.current?.click()}
              disabled={loading}
              aria-label="Attach files"
            >
              <Paperclip className="h-4 w-4" />
            </Button>

            <Textarea
              value={chatInput}
              onChange={(e) => setChatInput(e.target.value)}
              placeholder="Message…"
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  if (canSend) onSubmit(e);
                }
              }}
              className="flex-1 resize-none min-h-[40px] max-h-[150px] border-0 bg-transparent shadow-none focus-visible:ring-0 focus-visible:ring-offset-0 px-1 py-2"
              disabled={loading}
            />

            <Button
              type="button"
              size="icon"
              className="h-9 w-9 shrink-0 rounded-full"
              onClick={onSubmit}
              disabled={!canSend}
              aria-label="Send message"
            >
              <ArrowUp className="h-4 w-4" />
            </Button>
          </div>
          <p className="text-[11px] text-muted-foreground text-center mt-2">
            Enter to send · Shift+Enter for new line · Up to 5 files (PDF, images,
            CSV, Excel, …)
          </p>
        </div>
      </div>
    </div>
  );
};

export default ChatSection;
