"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectTrigger,
  SelectValue,
  SelectContent,
  SelectGroup,
  SelectLabel,
  SelectItem
} from "@/components/ui/select";
import { postSubmit, postSubmitStream } from "@/app/services/dashboardsubmit";
import { Messages, Message } from "../../../../../types/dashboard";
import { useRouter } from "next/navigation";
import { ArrowLeft } from "lucide-react";
import { useToast } from "@/hooks/use-toast";
import { Badge } from "@/components/ui/badge";
import { cookieUtils } from "@/lib/cookieUtils";
import { listUserFiles } from "@/app/services/userFiles";
import { vaultFilePathsFromList, mergeFileNameDropdownValues } from "@/lib/vaultFileInput";
import AgentSidebar from "./components/AgentSidebar";
import ChatSection from "./components/ChatSection";
import { useWorkflowContext } from "@/context/WorkflowContext";
import { usePathname } from "next/navigation";
import type { ChatAttachment } from "@/lib/chatAttachment";
import { newAttachmentId } from "@/lib/chatAttachment";
import {
  TRY_ME_MAX_FILES,
  dedupeFiles,
  validateTryMeFile,
} from "@/lib/tryMeFileTypes";
import { uploadTryMeFile } from "@/app/services/tryMeUpload";
import { STREAM_DRAIN_CHARS_PER_FRAME } from "@/lib/streamDrain";

/** Serialize a user turn for the API (includes attachment note for the model). */
function messageContentForApi(msg: Message): string {
  const names = msg.fileNames;
  if (!names?.length) return msg.message;
  const note =
    names.length === 1
      ? `[Attached file: ${names[0]}]`
      : `[Attached files: ${names.join(", ")}]`;
  return msg.message?.trim() ? `${msg.message}\n\n${note}` : note;
}

function messagesForApi(history: Messages): Messages {
  return history.map((msg) =>
    msg.from === "user" && msg.fileNames?.length
      ? { ...msg, message: messageContentForApi(msg) }
      : msg,
  );
}

const Playground = ({ params }: { params: { id: string } }) => {
  const agent = sessionStorage.getItem("agent");
  const parsedAgent = agent ? JSON.parse(agent) : null;
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [attachments, setAttachments] = useState<ChatAttachment[]>([]);
  const attachmentsRef = useRef<ChatAttachment[]>([]);
  attachmentsRef.current = attachments;
  const [inputs, setInputs] = useState(() => parsedAgent?.input_params || []);

  const [, setError] = useState<string | null>(null);
  const [chatInput, setChatInput] = useState<string>("");

  const [formData, setFormData] = useState<Record<string, any>>({});
  const [loading, setLoading] = useState(false);
  const [chatHistory, setChatHistory] = useState<Messages>([]);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [currentSessionId, setCurrentSessionId] = useState<string | null>(null);
  const [memories, setMemories] = useState<string>("");
  const [sidebarRefresh, setSidebarRefresh] = useState(0);
  const router = useRouter();
  const pathname = usePathname();
  const { setPageContext } = useWorkflowContext();
  const { toast } = useToast();

  useEffect(() => {
    if (!parsedAgent) return;
    setPageContext({
      page: "agent",
      pathname,
      label: parsedAgent.name ?? "Agent",
      agentId: params.id,
      agentName: parsedAgent.name,
    });
    return () => setPageContext(null);
  }, [parsedAgent?.name, params.id, pathname, setPageContext]);
  // RAF-based streaming buffer: tokens accumulate here and are flushed to React
  // state at most once per animation frame (~60fps), keeping the UI responsive.
  const streamBufferRef = useRef<string>("");
  const rafIdRef = useRef<number | null>(null);


  // Handle LLM connections and update inputs
  useEffect(() => {
    const llmConnections = cookieUtils.getJSON("llmConnections");
    const parsedConnections = llmConnections ? llmConnections.map((connection: any) => connection.name) : [];

    setInputs((prevInputs: any) => {
      // Find if there's already a model input
      const modelInputIndex = prevInputs.findIndex((input: any) => input.name === "model");

      // If model input exists, update its values while preserving existing selection
      if (modelInputIndex !== -1) {
        const updatedInputs = [...prevInputs];
        const existingInput = updatedInputs[modelInputIndex].input;

        // Preserve the existing selection if it's valid, otherwise set to first available model
        const preservedInput = existingInput && parsedConnections.includes(existingInput)
          ? existingInput
          : "";

        updatedInputs[modelInputIndex] = {
          ...updatedInputs[modelInputIndex],
          values: parsedConnections,
          input: preservedInput
        };
        return updatedInputs;
      }
      // If no model input exists, add a new one
      else {
        return [
          {
            name: "model",
            input: "",
            title: "LLM Model",
            values: parsedConnections,
            field_type: "dropdown"
          },
          ...prevInputs
        ];
      }
    });
  }, []);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const files = await listUserFiles();
        if (cancelled) return;
        const paths = vaultFilePathsFromList(files);
        setInputs((prev: any[]) => mergeFileNameDropdownValues(prev, paths));
      } catch {
        /* keep server-provided values; user may have no KB API yet */
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  //  Update formData when inputs change
  useEffect(() => {
    const initialFormData: Record<string, any> = {};
    inputs.forEach((input: any) => {
      // Use the input's default value if available
      if (input.input !== undefined) {
        initialFormData[input.name] = input.input;
      }
    });
    setFormData(initialFormData);
  }, [inputs]);

  const addMessage = (newMessage: Message) => {
    setChatHistory((prevChatHistory) => [...prevChatHistory, newMessage]);
  };

  const patchAttachment = useCallback((id: string, patch: Partial<ChatAttachment>) => {
    setAttachments((prev) =>
      prev.map((a) => (a.id === id ? { ...a, ...patch } : a)),
    );
  }, []);

  const startUpload = useCallback(
    (entry: ChatAttachment) => {
      patchAttachment(entry.id, { status: "uploading", progress: 0, error: undefined });
      uploadTryMeFile(entry.file, ({ loaded, total }) => {
        const pct = total > 0 ? Math.round((loaded / total) * 100) : 0;
        patchAttachment(entry.id, { progress: pct });
      })
        .then((result) => {
          patchAttachment(entry.id, {
            status: "ready",
            serverPath: result.path,
            progress: 100,
          });
        })
        .catch((err: Error) => {
          patchAttachment(entry.id, {
            status: "error",
            error: err.message || "Upload failed",
          });
        });
    },
    [patchAttachment],
  );

  const handleFilesPicked = useCallback(
    (files: File[]) => {
      const merged = dedupeFiles([
        ...attachmentsRef.current.map((a) => a.file),
        ...files,
      ]);
      if (merged.length > TRY_ME_MAX_FILES) {
        toast({
          title: "Too many files",
          description: `You can attach up to ${TRY_ME_MAX_FILES} files per message.`,
          variant: "destructive",
          duration: 3000,
        });
      }
      const capped = merged.slice(0, TRY_ME_MAX_FILES);
      const existingKeys = new Set(
        attachmentsRef.current.map((a) => `${a.file.name}:${a.file.size}`),
      );
      const toAdd: ChatAttachment[] = [];
      for (const file of capped) {
        const key = `${file.name}:${file.size}`;
        if (existingKeys.has(key)) continue;
        const err = validateTryMeFile(file);
        const entry: ChatAttachment = {
          id: newAttachmentId(),
          file,
          status: err ? "error" : "validating",
          error: err ?? undefined,
        };
        toAdd.push(entry);
        existingKeys.add(key);
      }
      if (!toAdd.length) return;
      setAttachments((prev) => [...prev, ...toAdd]);
      for (const entry of toAdd) {
        if (entry.status === "error") continue;
        startUpload(entry);
      }
    },
    [startUpload, toast],
  );

  const handleRemoveAttachment = useCallback((id: string) => {
    setAttachments((prev) => prev.filter((a) => a.id !== id));
  }, []);

  const handleRetryAttachment = useCallback(
    (id: string) => {
      const entry = attachmentsRef.current.find((a) => a.id === id);
      if (!entry) return;
      const err = validateTryMeFile(entry.file);
      if (err) {
        patchAttachment(id, { status: "error", error: err });
        return;
      }
      startUpload(entry);
    },
    [patchAttachment, startUpload],
  );

  // const clearChatHistory = () => {
  //   setChatHistory([]);
  // };

  const handleFileChange = (event: React.ChangeEvent<HTMLInputElement>, allowedTypes: string[] | undefined) => {
    const file = event.target.files && event.target.files.length > 0 ? event.target.files[0] : null;
    if (file && allowedTypes) {
      const fileExtension = file.name.split(".").pop()?.toLowerCase(); // Gets the extension from the file name
      const allowedExtensions = allowedTypes.map((type) => type.toLowerCase());

      if (!fileExtension || !allowedExtensions.includes(fileExtension)) {
        setError(`Invalid file type. Allowed types are: ${allowedTypes.join(", ")}`);
        toast({
          title: "Invalid file type.",
          description: `Allowed types are: ${allowedTypes.join(", ")}`,
          variant: "destructive",
          duration: 2000
        });
        setSelectedFile(null);
        event.target.value = "";
        return;
      }
    }
    setError(null); // Clear any previous error
    setSelectedFile(file);
  };

  // Session management functions
  const handleSessionChange = (newSessionId: string | null, newChatHistory: Messages) => {
    setCurrentSessionId(newSessionId);
    setChatHistory(newChatHistory);
    setSessionId(newSessionId); // Use the loaded session for API calls
  };

  const handleNewSession = () => {
    setCurrentSessionId(null);
    setChatHistory([]);
    setSessionId(null);
  };

  const handleInputChange = (index: number, value: any) => {
    const inputName = inputs[index]?.name;

    // Handle temperature changes for patterns
    if (parsedAgent && parsedAgent.agent_type === 'custom-supervisor') {
      if (inputName === 'supervisor_temperature' && parsedAgent.supervisor_config) {
        parsedAgent.supervisor_config.temperature = parseFloat(value);
      } else if (inputName === 'worker_temperature' && parsedAgent.workers_config && parsedAgent.workers_config.length > 0) {
        // Update temperature for all workers
        parsedAgent.workers_config.forEach((worker: any) => {
          worker.temperature = parseFloat(value);
        });
      }
    }

    setFormData((prevFormData) => ({
      ...prevFormData,
      [inputName]: value
    }));

    // Also update the inputs state so input_variables stays in sync
    setInputs((prevInputs: any[]) =>
      prevInputs.map((inp: any, i: number) =>
        i === index ? { ...inp, input: value } : inp
      )
    );
  };

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setLoading(true);

    // Ensure all inputs have values in formData before submission
    const finalFormData = { ...formData };
    inputs.forEach((input: any) => {
      if (finalFormData[input.name] === undefined && input.input !== undefined) {
        finalFormData[input.name] = input.input;
      }
    });

    const dataToSubmit = new FormData();
    dataToSubmit.append("name", decodeURIComponent(params.id));

    //agent custom type
    if (parsedAgent) {
      if (parsedAgent.agent_type) {
        dataToSubmit.append("agent_type", parsedAgent.agent_type);

        // Check if this is a pattern (supervisor or sequential type)
        const isSupervisorPattern = parsedAgent.agent_type === 'custom-supervisor';
        const isSequentialPattern = parsedAgent.agent_type === 'custom-sequential';
        // const isPattern = isSupervisorPattern || isSequentialPattern;

        if (isSupervisorPattern && parsedAgent.supervisor_config && parsedAgent.workers_config) {
          // Supervisor pattern execution payload
          dataToSubmit.append("supervisor_config", JSON.stringify(parsedAgent.supervisor_config));
          dataToSubmit.append("workers_config", JSON.stringify(parsedAgent.workers_config));

          // Add max_iterations and logging_config for patterns
          dataToSubmit.append("max_iterations", String(finalFormData.max_iterations || parsedAgent.max_iterations || 15));
          dataToSubmit.append("logging_config", JSON.stringify(parsedAgent.logging_config || {
            enable_file_logging: false,
            log_level: "INFO"
          }));

          // Create input_variables array for pattern
          const patternInputVariables: any[] = [];

          // Add all form data as input variables
          Object.entries(finalFormData).forEach(([key, value]) => {
            if (key !== 'user_input' && key !== 'model') {
              patternInputVariables.push({
                name: key,
                input: value
              });
            }
          });

          dataToSubmit.append("input_variables", JSON.stringify(patternInputVariables || []));

          // Include guardrails for supervisor pattern if they exist
          if (parsedAgent.guardrails) {
            dataToSubmit.append("guardrails", JSON.stringify(parsedAgent.guardrails || {}));
          }

        } else if (isSequentialPattern && parsedAgent.nodes_config) {
          // Sequential pattern execution payload
          dataToSubmit.append("nodes_config", JSON.stringify(parsedAgent.nodes_config));

          // Add logging_config for patterns
          dataToSubmit.append("logging_config", JSON.stringify(parsedAgent.logging_config || {
            enable_file_logging: false,
            log_level: "INFO"
          }));


          // Create input_variables array for sequential pattern
          const patternInputVariables: any[] = [];

          // Add all form data as input variables
          Object.entries(finalFormData).forEach(([key, value]) => {
            if (key !== 'user_input' && key !== 'model') {
              patternInputVariables.push({
                name: key,
                input: value
              });
            }
          });

          dataToSubmit.append("input_variables", JSON.stringify(patternInputVariables || []));

          // Include guardrails for sequential pattern if they exist
          if (parsedAgent.guardrails) {
            dataToSubmit.append("guardrails", JSON.stringify(parsedAgent.guardrails || {}));
          }
        } else {
          // Regular agent execution payload
          dataToSubmit.append("input_variables", JSON.stringify(inputs || []));
          dataToSubmit.append("system_prompt", JSON.stringify(parsedAgent.system_prompt || ""));
          dataToSubmit.append("rules", JSON.stringify(parsedAgent.rules || []));
          dataToSubmit.append("outputType", JSON.stringify(parsedAgent.output_params || {}));
          dataToSubmit.append("tools", JSON.stringify(parsedAgent.tools || []));
          dataToSubmit.append("mcp_tools", JSON.stringify(parsedAgent.mcp_tools || []));
          dataToSubmit.append("use_mcp_tools", JSON.stringify(parsedAgent.use_mcp_tools || false));
          dataToSubmit.append("skills", JSON.stringify(parsedAgent.skills || []));

          // Include guardrails if they exist
          dataToSubmit.append("guardrails", JSON.stringify(parsedAgent.guardrails || {}));

        }
      }
    }

    Object.entries(finalFormData).forEach(([key, value]) => dataToSubmit.append(key, value));

    const readyPaths = attachments
      .filter((a) => a.status === "ready" && a.serverPath)
      .map((a) => a.serverPath as string);
    if (readyPaths.length > 0) {
      dataToSubmit.append("file_paths", JSON.stringify(readyPaths));
    } else if (selectedFile) {
      dataToSubmit.append("file", selectedFile);
    }

    const readyNames = attachments
      .filter((a) => a.status === "ready")
      .map((a) => a.file.name);
    const submittedUserInput = chatInput.trim() ? chatInput : null;
    const userTurn: Message | null =
      submittedUserInput || readyNames.length > 0 || selectedFile
        ? {
            from: "user",
            message: submittedUserInput ?? "",
            ...(readyNames.length > 0
              ? { fileNames: readyNames }
              : selectedFile
                ? { fileNames: [selectedFile.name] }
                : {}),
          }
        : null;

    setAttachments([]);

    if (submittedUserInput) {
      dataToSubmit.append("user_input", submittedUserInput);
      setChatInput("");
    } else {
      dataToSubmit.append("user_input", "");
    }

    const historyForSubmit: Messages = userTurn
      ? [...chatHistory, userTurn]
      : chatHistory;
    dataToSubmit.append("chat_history", JSON.stringify(messagesForApi(historyForSubmit)));

    if (memories) {
      dataToSubmit.append("memories", memories);
    }

    // Include session_id if it exists (for all requests after the first one)
    if (sessionId) {
      dataToSubmit.append("session_id", sessionId);
    }

    // Commit the user bubble before streaming starts so the first SSE chunk
    // cannot append the AI message to a stale prev that omits this turn.
    if (userTurn) {
      flushSync(() => {
        setChatHistory((prev) => {
          const last = prev[prev.length - 1];
          if (
            last?.from === "user" &&
            last.message === userTurn.message &&
            JSON.stringify(last.fileNames ?? []) ===
              JSON.stringify(userTurn.fileNames ?? [])
          ) {
            return prev;
          }
          return [...prev, userTurn];
        });
      });
    }

    const agentType = parsedAgent?.agent_type;
    const isStreamable =
      !agentType || agentType === "custom" || agentType === "custom-agent";

    try {
      if (isStreamable) {
        let firstChunk = true;
        if (rafIdRef.current) {
          cancelAnimationFrame(rafIdRef.current);
          rafIdRef.current = null;
        }
        streamBufferRef.current = "";

        // Drains the token buffer into React state — called by requestAnimationFrame,
        // so React re-renders at most 60 times/sec regardless of token arrival rate.
        const scheduleDrain = () => {
          if (!rafIdRef.current) {
            rafIdRef.current = requestAnimationFrame(drainBuffer);
          }
        };

        const drainBuffer = () => {
          rafIdRef.current = null;
          const text = streamBufferRef.current;
          if (!text) return;

          const slice = text.slice(0, STREAM_DRAIN_CHARS_PER_FRAME);
          streamBufferRef.current = text.slice(STREAM_DRAIN_CHARS_PER_FRAME);

          let applied = false;
          setChatHistory((prev) => {
            const last = prev[prev.length - 1];
            if (!last || last.from !== "ai" || !last.streaming) {
              return prev;
            }
            applied = true;
            const updated = [...prev];
            updated[updated.length - 1] = {
              ...last,
              message: last.message + slice,
            };
            return updated;
          });

          if (streamBufferRef.current) {
            scheduleDrain();
          } else if (!applied) {
            scheduleDrain();
          }
        };

        await postSubmitStream(
          dataToSubmit,
          (chunk) => {
            if (firstChunk) {
              firstChunk = false;
              // Put the first token's content directly into the AI message so it
              // is non-empty and passes ChatSection's length filter immediately.
              // An empty placeholder would be filtered from the render list, causing
              // drainBuffer to retry each frame until state commits — by which time
              // all chunks have arrived on fast connections and appear all at once.
              setChatHistory((prev) => {
                let base = prev;
                if (submittedUserInput) {
                  const last = base[base.length - 1];
                  if (!(last?.from === "user" && last.message === submittedUserInput)) {
                    base = [...base, { from: "user", message: submittedUserInput }];
                  }
                }
                return [...base, { from: "ai", message: chunk, streaming: true }];
              });
              // First chunk is already committed to state — don't double-buffer it.
            } else {
              streamBufferRef.current += chunk;
              scheduleDrain();
            }
          },
          (data) => {
            // Cancel any pending RAF and discard its buffer — the done event
            // carries the authoritative final message from the backend.
            if (rafIdRef.current) {
              cancelAnimationFrame(rafIdRef.current);
              rafIdRef.current = null;
            }
            const pendingTokens = streamBufferRef.current;
            streamBufferRef.current = "";
            setChatHistory((prev) => {
              const updated = [...prev];
              const lastIndex = updated.length - 1;
              const lastMessage = updated[lastIndex];
              if (lastMessage && lastMessage.from === "ai") {
                // Streaming AI message exists — replace it with the final content
                const streamedText = lastMessage.message + pendingTokens;
                updated[lastIndex] = {
                  from: "ai",
                  message: data.message || streamedText,
                  streaming: false,
                };
              } else {
                // No chunks arrived before done — append the AI message
                // instead of overwriting the user's message.
                updated.push({
                  from: "ai",
                  message: data.message || "",
                  streaming: false,
                });
              }
              return updated;
            });
            if (data.session_id && !sessionId) {
              setSessionId(data.session_id);
              setCurrentSessionId(data.session_id);
            }
            setSidebarRefresh((prev) => prev + 1);
          },
          (err) => {
            if (rafIdRef.current) {
              cancelAnimationFrame(rafIdRef.current);
              rafIdRef.current = null;
            }
            streamBufferRef.current = "";
            toast({
              title: "Error",
              description: err.message,
              variant: "destructive",
              duration: 2000,
            });
          }
        );
      } else {
        // Supervisor / sequential: non-streaming fallback
        const response = await postSubmit(dataToSubmit);

        if (response?.message) {
          addMessage({ from: "ai", message: response?.message });
        }

        if (response?.session_id && !sessionId) {
          setSessionId(response.session_id);
          setCurrentSessionId(response.session_id);
        }

        setSidebarRefresh((prev) => prev + 1);

        if (response?.detail) {
          toast({
            title: "Error",
            description: response?.detail,
            variant: "destructive",
            duration: 5000,
          });
        }
      }
    } catch (error) {
      toast({
        title: "Error",
        description: error instanceof Error ? error.message : "An unknown error occurred",
        variant: "destructive",
        duration: 2000
      });
    } finally {
      setLoading(false);
    }
  };

  const renderInputField = (input: any, index: number) => {
    switch (input.field_type) {
      case "dropdown": {
        const options = (Array.isArray(input.values) ? input.values : [])
          .map((o: unknown) => String(o))
          .filter((o: string) => o.length > 0);
        const raw = formData[input.name] !== undefined ? formData[input.name] : input?.input;
        const safeValue =
          raw !== undefined && raw !== null && raw !== "" && options.includes(String(raw))
            ? String(raw)
            : undefined;

        if (options.length === 0) {
          return (
            <div className="rounded-md border border-input bg-muted/30 px-3 py-2 text-sm text-muted-foreground">
              {input.placeholder || "No options available"}
            </div>
          );
        }

        return (
          <Select
            onValueChange={(value) => handleInputChange(index, value)}
            value={safeValue}
          >
            <SelectTrigger className="font-semibold text-md text-popover-foreground">
              <SelectValue placeholder={input.placeholder || input.title || "Select"} />
            </SelectTrigger>
            <SelectContent>
              <SelectGroup>
                <SelectLabel>{input.title}</SelectLabel>
                {options.map((option: string) => (
                  <SelectItem key={option} value={option}>
                    {option}
                  </SelectItem>
                ))}
              </SelectGroup>
            </SelectContent>
          </Select>
        );
      }

      case "slider":
        return (
          <div className="flex items-center gap-4">
            <input
              type="range"
              min={input.min}
              max={input.max}
              step={input.step}
              value={formData[input.name] !== undefined ? formData[input.name] : input.input}
              onChange={(event) => handleInputChange(index, event.target.value)}
              className="w-full mt-2"
            />
            <span className="text-md font-semibold">
              {formData[input.name] !== undefined ? formData[input.name] : input.input}
            </span>
          </div>
        );

      case "file":
        return (
          <>
            <div className="border rounded p-1.5 text-xs">
              <input
                type="file"
                name={input.name}
                onChange={(event) => {
                  const file = event.target.files?.[0] ?? null;
                  handleFileChange(event, input.filetype_allowed);
                  // Write filename only into this variable's binding, not all variables
                  if (file) handleInputChange(index, file.name);
                }}
                placeholder={input.placeholder}
                className="w-full text-xs file:mr-2 file:py-1 file:px-2 file:rounded file:border-0 file:text-xs file:font-medium file:bg-muted file:text-muted-foreground hover:file:bg-muted/80"
              />
            </div>
            {input?.filetype_allowed && (
              <p className="text-xs text-muted-foreground mt-1">*Allowed: {input.filetype_allowed.join(", ")}</p>
            )}
          </>
        );

      default:
        return (
          <Input
            type="text"
            placeholder={input.placeholder}
            value={formData[input.name] !== undefined ? formData[input.name] : input.input || ""}
            onChange={(event) => handleInputChange(index, event.target.value)}
            className="bg-primary-foreground text-md  p-2 rounded"
          />
        );
    }
  };

  return (
    <div className="flex flex-col h-[90vh]">
      {/* Top Navigation Bar */}
      <div className="flex items-center justify-between px-4  border-b bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/60">
        <button 
          onClick={() => router.back()} 
          className="flex items-center gap-2 text-sm hover:bg-muted px-3 py-2 rounded-md transition-colors"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Agents
        </button>
        
        {/* Agent Info Header */}
        <div className="flex items-center gap-2">
          <h1 className="font-semibold text-lg">{decodeURIComponent(params.id)}</h1>
          {parsedAgent && parsedAgent.agent_type === 'custom-supervisor' && (
            <Badge variant="secondary">Pattern</Badge>
          )}
        </div>
        
        <div></div> {/* Spacer for centering */}
      </div>

      {/* Main Content Area */}
      <div className="flex-1 flex overflow-hidden">
        {/* Left Sidebar */}
        <AgentSidebar
          inputs={inputs}
          renderInputField={renderInputField}
          chatHistory={chatHistory}
          agentName={decodeURIComponent(params.id)}
          currentSessionId={currentSessionId}
          onSessionChange={handleSessionChange}
          onNewSession={handleNewSession}
          onMemoriesLoaded={setMemories}
          refreshTrigger={sidebarRefresh}
        />

        {/* Chat Section */}
        <ChatSection
          chatHistory={chatHistory}
          chatInput={chatInput}
          setChatInput={setChatInput}
          onSubmit={handleSubmit}
          loading={loading}
          attachments={attachments}
          onFilesPicked={handleFilesPicked}
          onRemoveAttachment={handleRemoveAttachment}
          onRetryAttachment={handleRetryAttachment}
          agentName={parsedAgent?.name ?? decodeURIComponent(params.id)}
        />
      </div>
    </div>
  );
};

export default Playground;
