/* eslint-disable @typescript-eslint/no-unused-vars */
"use client";

import React, { useState, useEffect } from "react";
import { 
  generateCode, 
  executeCode, 
  saveCustomTool, 
  updateCustomTool,
  type RequiredInput,
  type ExpectedOutput,
  type DownloadInfo,
  type CodeResponse,
  type ExecutionResponse,
  type UpdateToolPayload,
  type Tool as ServiceTool
} from "@/app/services/customTools";
import { BASE_URL } from "@/app/services/config";
import { cookieUtils } from "@/lib/cookieUtils";

import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import {
  Clipboard,
  ClipboardCheck,
  Loader2,
  Send,
  Download,
  FileDown,
} from "lucide-react";
import { Textarea } from "@/components/ui/textarea";

// Use the Tool type from the service but add our local properties
interface Tool {
  id?: number;
  tool_name: string;
  user_id: string;
  code: string;
  required_inputs?: RequiredInput[];
  created_by?: string | number;  // Allow both string and number types for flexibility
}

interface UserInput {
  question: string;
  answer: string | File;
  isFile: boolean;
  isDownloadPath?: boolean;
  type?: string;
}

interface CustomToolDialogProps {
  mainDialogOpen: boolean;
  setMainDialogOpen: (open: boolean) => void;
  initialCode?: string | null;
  editMode?: boolean;
  toolToEdit?: Tool | null;
}

const CustomToolDialog: React.FC<CustomToolDialogProps> = ({
  mainDialogOpen,
  setMainDialogOpen,
  initialCode = null,
  editMode = false,
  toolToEdit = null,
}) => {
  const [userMessage, setUserMessage] = useState("");
  const [messages, setMessages] = useState<
    { role: string; content: string; type: string }[]
  >([]);
  const [generatedCode, setGeneratedCode] = useState(initialCode);

  const [copied, setCopied] = useState(false);
  const [loading, setLoading] = useState(false);
  const [currentVenvName, setCurrentVenvName] = useState<string | null>(null);
  const [executionResult, setExecutionResult] = useState<string | null>(null);
  const [generatedImage, setGeneratedImage] = useState<string | null>(null);
  const [venvHistory, setVenvHistory] = useState<string[]>([]);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [userInputs, setUserInputs] = useState<
    {
      question: string;
      answer: string | File;
      isFile: boolean;
      isDownloadPath?: boolean;
    }[]
  >([]);
  const [requiredInputs, setRequiredInputs] = useState<Record<string, any>[]>(
    []
  );
  const [requiredOutputs, setRequiredOutputs] = useState<Record<string, any>[]>(
    []
  );
  const [inputDialogOpen, setInputDialogOpen] = useState(false);
  const [openNameDialog, setOpenNameDialog] = useState(false);
  const [toolName, setToolName] = useState("");
  const [ToolUserId, setToolUserId] = useState("");
  console.log("Tool User ID:", ToolUserId);
  
  const [toolDesc, setToolDesc] = useState("");
  const [toolCreated, setToolCreated] = useState(false);
  const [uploadedFiles, setUploadedFiles] = useState<string[]>([]);
  const [downloadInfo, setDownloadInfo] = useState<DownloadInfo | null>(null);
  const [downloadNotification, setDownloadNotification] = useState<
    string | null
  >(null);
  const [isDownloading, setIsDownloading] = useState(false);
  const [apiResponseData, setApiResponseData] = useState<CodeResponse | null>(
    null
  );

  useEffect(() => {
    if (initialCode) {
      setGeneratedCode(initialCode);
    }

    // Set tool name if in edit mode
    if (editMode && toolToEdit) {
      console.log("Editing tool:", toolToEdit);
      
      setToolName(toolToEdit.tool_name);
      // Convert created_by to string if it's a number
      setToolUserId(toolToEdit.created_by ? String(toolToEdit.created_by) : ""); 

      // Populate required inputs if they exist
      if (toolToEdit.required_inputs && toolToEdit.required_inputs.length > 0) {
        setRequiredInputs(toolToEdit.required_inputs);

        // Convert required_inputs to UserInput format for userInputs
        const inputs: UserInput[] = toolToEdit.required_inputs.map((input) => ({
          question: input.placeholder,
          answer: "",
          isFile: input.type === "file",
          isDownloadPath:
            input.placeholder.toLowerCase().includes("path") &&
            input.placeholder.toLowerCase().includes("save"),
          type: input.type,
        }));

        setUserInputs(inputs);
      }
    }
  }, [initialCode, editMode, toolToEdit]);

  useEffect(() => {
    if (!mainDialogOpen) {
      setUserMessage("");
      setMessages([]);
      setGeneratedCode(initialCode);
      setCopied(false);
      setLoading(false);
      setCurrentVenvName(null);
      setExecutionResult(null);
      setGeneratedImage(null);
      setSidebarOpen(true);
      setUserInputs([]);
      setInputDialogOpen(false);
      setOpenNameDialog(false);
      if (!editMode) {
        setToolName("");
      }
      setToolDesc("");
      setToolCreated(false);
      setDownloadInfo(null);
      setDownloadNotification(null);
      setIsDownloading(false);
    }
  }, [mainDialogOpen, initialCode, editMode]);

  useEffect(() => {
    if (downloadNotification) {
      const timer = setTimeout(() => {
        setDownloadNotification(null);
      }, 5000);
      return () => clearTimeout(timer);
    }
  }, [downloadNotification]);

  const handleSendMessage = async () => {
    if (!userMessage.trim()) return;

    const userMessageObj = {
      role: "user",
      content: userMessage,
      type: "text",
    };
    const newMessages = [...messages, userMessageObj];
    setMessages(newMessages);
    setUserMessage("");
    setLoading(true);

    try {
      const data = await generateCode(generatedCode, newMessages);
      // Store the full response data
      setApiResponseData(data);

      const code = data.data.generated_code;
      const fullRes = data;

      // Process required inputs if they exist in the response
      if (data.data.required_inputs && data.data.required_inputs.length > 0) {
        // Convert required_inputs to UserInput format
        const inputs: UserInput[] = data.data.required_inputs.map((input) => ({
          question: input.placeholder,
          answer: "",
          isFile: input.type === "file",
          isDownloadPath:
            input.placeholder.toLowerCase().includes("path") &&
            input.placeholder.toLowerCase().includes("save"),
          type: input.type,
        }));

        setUserInputs(inputs);
      }

      const assistantTextMessage = {
        role: "assistant",
        content: "I've generated the code for you. Any modifications needed?",
        type: "text",
      };
      setMessages((prev) => [...prev, assistantTextMessage]);
      setGeneratedCode(code);
      setRequiredInputs(fullRes.data.required_inputs || []);
      setRequiredOutputs(fullRes.data.expected_outputs || []);
      setCopied(false);
    } catch (error) {
      console.error("Error generating code:", error);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content:
            "Sorry, I encountered an error generating the code. Could you please try again?",
          type: "text",
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const handleRunCode = async () => {
    if (!generatedCode) return;

    setLoading(true);
    setExecutionResult(null);
    setGeneratedImage(null);
    setDownloadInfo(null);

    // No need to extract inputs from code anymore
    // as they're already set from the API response

    if (userInputs.length > 0) {
      setInputDialogOpen(true);
    } else {
      executeCodeHandler();
    }
  };

  const executeCodeHandler = async () => {
    setLoading(true);

    try {
      if (!generatedCode) {
        throw new Error("No code to execute");
      }
      
      // Process text inputs to JSON string
      const textInputs: Record<string, string> = {};
      // Collect files for upload
      const fileInputs: File[] = [];
      
      userInputs.forEach((input) => {
        if (!input.isFile) {
          textInputs[input.question] = input.answer as string;
        } else if (input.isFile && input.answer instanceof File) {
          fileInputs.push(input.answer);
        }
      });

      const data = await executeCode(
        generatedCode, 
        currentVenvName, 
        textInputs, 
        fileInputs.length > 0 ? fileInputs : undefined
      );
      
      await processExecutionResponse(data);
    } catch (error) {
      console.error("Error executing code:", error);
      setExecutionResult("Error executing code: " + String(error));
    } finally {
      setLoading(false);
      setInputDialogOpen(false);
    }
  };

  const processExecutionResponse = async (data: ExecutionResponse) => {
    // Process execution output
    if (data.output) {
      setExecutionResult(data.output);
    }

    if (data.venv_name) {
      setCurrentVenvName(data.venv_name);
    }

    // Track uploaded files
    if (data.uploaded_files && Array.isArray(data.uploaded_files)) {
      setUploadedFiles(data.uploaded_files);
    }

    if (data.download_info) {
      setDownloadInfo(data.download_info);
      // await handleAutomaticDownload(data.download_info, data.venv_name);
    }
  };

  const handleManualDownload = async () => {
    if (!downloadInfo || !currentVenvName) return;

    try {
      setIsDownloading(true);

      const downloadUrl = `http://agenthub-toolbuilder.c5ailabs.com/tool_builder/api/v1/download-file/${currentVenvName}/${downloadInfo.filename}`;

      // Create a temporary anchor element to trigger download
      const link = document.createElement("a");
      link.href = downloadUrl;
      link.download = downloadInfo.filename;
      link.style.display = "none";

      // Add to DOM, click, and remove
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);

      // Show success notification
      if (downloadInfo.type === "single") {
        setDownloadNotification(
          `File "${downloadInfo.filename}" (${formatFileSize(
            downloadInfo.size
          )}) downloaded successfully!`
        );
      } else if (downloadInfo.type === "zip") {
        setDownloadNotification(
          `Archive "${downloadInfo.filename}" containing ${
            downloadInfo.contains?.length || 0
          } files (${formatFileSize(
            downloadInfo.size
          )}) downloaded successfully!`
        );
      }
    } catch (error) {
      console.error("Error downloading file:", error);
      setDownloadNotification("Error downloading file. Please try again.");
    } finally {
      setIsDownloading(false);
    }
  };

  const formatFileSize = (bytes: number): string => {
    if (bytes === 0) return "0 Bytes";
    const k = 1024;
    const sizes = ["Bytes", "KB", "MB", "GB"];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + " " + sizes[i];
  };

  const handleInputSubmit = () => {
    const inputValues: Record<string, string> = {};
    userInputs.forEach((input) => {
      if (typeof input.answer === "string") {
        inputValues[input.question] = input.answer;
      }
    });
    executeCodeHandler();
    setInputDialogOpen(false);
  };

  const updateInputAnswer = (index: number, value: string | File): void => {
    const updatedInputs: {
      question: string;
      answer: string | File;
      isFile: boolean;
    }[] = [...userInputs];
    updatedInputs[index].answer = value;
    setUserInputs(updatedInputs);
  };

  const copyCodeToClipboard = () => {
    if (generatedCode) {
      navigator.clipboard.writeText(generatedCode);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  interface SaveToolPayload {
    code: string;
    tool_name: string;
    user_id: string;
    required_inputs?: RequiredInput[];
  }

  interface UpdateToolPayload {
    code: string;
    required_inputs: RequiredInput[];
    tool_name: string;
    user_id: string;
  }

  const handleUpdateTool = async (): Promise<void> => {
    if (!generatedCode || !toolName.trim()) return;

    // Check if toolToEdit exists and has an ID
    if (!toolToEdit || !toolToEdit.id) {
      console.error("Cannot update tool: Missing tool ID");
      return;
    }

    const payload: UpdateToolPayload = {
      code: generatedCode,
      required_inputs: requiredInputs as RequiredInput[],
      tool_name: toolName,
      user_id: ToolUserId, // Note: Using the user_id you specified for update
    };

    try {
      // Pass the tool ID as the first parameter to updateCustomTool
      const success = await updateCustomTool(toolToEdit.id, payload);
      
      if (success) {
        console.log("Tool updated successfully");
        setToolCreated(true);
        window.dispatchEvent(new CustomEvent("toolsSaved"));
        setMainDialogOpen(false);
      } else {
        throw new Error("Failed to update tool");
      }
    } catch (error) {
      console.error("Error updating tool:", error);
    }
  };

  const handleSaveTool = async (name: string): Promise<void> => {
    if (!generatedCode || !name.trim()) return;

    try {
      const success = await saveCustomTool(
        toolName,
        toolDesc,
        generatedCode,
        requiredInputs as RequiredInput[],
        requiredOutputs as ExpectedOutput[]
      );

      if (success) {
        console.log("Custom tool saved successfully");
        setToolCreated(true);
        window.dispatchEvent(new CustomEvent("toolsSaved"));
      } else {
        throw new Error("Failed to save custom tool");
      }
    } catch (error) {
      console.error("Error saving tool:", error);
    } finally {
      setOpenNameDialog(false);
    }
  };

  return (
    <DialogContent className="max-w-6xl max-h-screen overflow-hidden mt-6">
      <DialogHeader>
        <div className="flex items-center justify-between w-full">
          <h2 className="text-xl font-bold">
            {editMode ? "Edit Custom Tool" : "Create Custom Tool"}
          </h2>
          <div className="flex items-center gap-2">
            {executionResult?.trim() && (
              <>
                {editMode ? (
                  <Button
                    onClick={handleUpdateTool}
                    className="bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded-lg mr-10"
                  >
                    Update Tool
                  </Button>
                ) : (
                  <Button
                    onClick={() => setOpenNameDialog(true)}
                    className="bg-green-600 hover:bg-green-700 text-white px-4 py-2 rounded-lg mr-10"
                  >
                    Save Tool
                  </Button>
                )}
              </>
            )}
          </div>
        </div>
      </DialogHeader>

      {downloadNotification && (
        <div className="fixed top-4 right-4 bg-green-500 text-white p-4 rounded-lg shadow-lg z-50 max-w-sm">
          <div className="flex items-center gap-2">
            <FileDown size={20} />
            <span className="text-sm">{downloadNotification}</span>
          </div>
        </div>
      )}

      {/* Custom Tool Dialog Content */}
      <div className="flex h-[80vh] bg-white text-black">
        <div className="flex w-full gap-4 p-1 bg-gray-100">
          {/* Left Panel */}
          <div className="w-1/2 p-4 bg-white text-black flex flex-col border border-gray-100 rounded-l shadow-md">
            <div className="flex-1 overflow-y-auto mb-4">
              {messages.map((msg, index) => (
                <div
                  key={index}
                  className={`mb-4 p-3 rounded-lg ${
                    msg.role === "user"
                      ? "bg-[#7C3AED] text-white"
                      : "bg-gray-700 text-white"
                  } ${msg.type === "code" ? "font-mono text-sm" : ""}`}
                >
                  {msg.content}
                </div>
              ))}
            </div>

            <div className="flex items-center gap-2">
              <Textarea
                className="w-full bg-white text-black resize-none"
                placeholder={
                  editMode
                    ? "Describe the changes you want to make..."
                    : "Type your message..."
                }
                value={userMessage}
                onChange={(e) => setUserMessage(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    handleSendMessage();
                  }
                }}
              />
              <Button
                onClick={handleSendMessage}
                disabled={loading}
                variant="default"
              >
                {loading ? (
                  <Loader2 className="animate-spin" size={20} />
                ) : (
                  <Send size={20} />
                )}
              </Button>
            </div>
          </div>

          {/* Right Panel */}
          <div className="w-1/2 p-4 bg-white text-black flex flex-col border border-gray-300 rounded-l shadow-md">
            <div className="relative">
              <Textarea
                className="w-full h-64 bg-gray-800 text-white resize-none"
                placeholder="# The generated code comes here"
                value={generatedCode || ""}
                readOnly
              />
              <Button
                onClick={copyCodeToClipboard}
                variant="ghost"
                className="absolute top-2 right-2 p-2 bg-gray-700 hover:bg-gray-600"
                title="Copy code"
              >
                {copied ? (
                  <ClipboardCheck size={16} />
                ) : (
                  <Clipboard size={16} />
                )}
              </Button>
            </div>

            <div className="flex justify-between mt-4">
              <Button
                onClick={handleRunCode}
                disabled={loading || !generatedCode}
                variant="destructive"
                className="px-6 py-2"
              >
                {loading ? (
                  <Loader2 className="animate-spin" size={20} />
                ) : (
                  "Run Code"
                )}
              </Button>

              {downloadInfo && (
                <Button
                  onClick={handleManualDownload}
                  disabled={isDownloading}
                  variant="outline"
                  className="px-6 py-2 flex items-center gap-2"
                >
                  {isDownloading ? (
                    <Loader2 className="animate-spin" size={16} />
                  ) : (
                    <Download size={16} />
                  )}
                  Download {downloadInfo.type === "zip" ? "Archive" : "File"}
                </Button>
              )}
            </div>

            {downloadInfo && (
              <div className="mt-2 p-3 bg-blue-50 border border-blue-200 rounded-lg">
                <div className="text-sm text-blue-800">
                  <div className="font-semibold">Generated Files:</div>
                  {downloadInfo.type === "single" ? (
                    <div>
                      📄 {downloadInfo.filename} (
                      {formatFileSize(downloadInfo.size)})
                    </div>
                  ) : (
                    <div>
                      📦 {downloadInfo.filename} (
                      {formatFileSize(downloadInfo.size)})
                      <div className="ml-4 text-xs">
                        Contains: {downloadInfo.contains?.join(", ")}
                      </div>
                    </div>
                  )}
                </div>
              </div>
            )}

            <div className="mt-3 flex-1 flex flex-col">
              <h3 className="font-bold">Output</h3>
              {generatedImage ? (
                <div className="bg-gray-800 p-2 rounded-lg h-64 flex items-center justify-center">
                  <img
                    src={generatedImage}
                    alt="Generated output"
                    width={300}
                    height={300}
                    className="max-h-full object-contain"
                  />
                </div>
              ) : (
                <Textarea
                  className="w-full flex-1 bg-gray-800 text-white resize-none"
                  value={executionResult || ""}
                  readOnly
                />
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Input Dialog Modal */}
      {inputDialogOpen && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-gray-800 text-white p-6 rounded-lg w-96 max-h-[80vh] overflow-y-auto">
            <h2 className="text-xl font-bold mb-4">Code Requires Input</h2>
            <div className="space-y-4">
              {userInputs?.map((input, index) => (
                <div key={index} className="space-y-2">
                  <label className="block">{input.question}</label>
                  {input.isFile && !input.isDownloadPath ? (
                    <input
                      type="file"
                      onChange={(e) => {
                        const file = e.target.files?.[0];
                        if (file) updateInputAnswer(index, file);
                      }}
                      className="w-full p-2 bg-gray-700 rounded"
                    />
                  ) : (
                    <input
                      type="text"
                      placeholder={
                        input.isDownloadPath ? "Enter download path..." : ""
                      }
                      value={input.answer as string}
                      onChange={(e) => updateInputAnswer(index, e.target.value)}
                      className="w-full p-2 bg-gray-700 rounded"
                    />
                  )}
                </div>
              ))}
            </div>

            <div className="flex justify-end space-x-2 mt-6">
              <Button
                onClick={() => {
                  setInputDialogOpen(false);
                  setLoading(false);
                }}
                variant="outline"
                className="bg-gray-600"
              >
                Cancel
              </Button>
              <Button
                onClick={handleInputSubmit}
                variant="default"
                className="bg-blue-500"
              >
                Submit
              </Button>
            </div>
          </div>
        </div>
      )}

      {/* Tool Name Dialog - Only show for create mode */}
      {!editMode && (
        <Dialog open={openNameDialog} onOpenChange={setOpenNameDialog}>
          <DialogContent className="sm:max-w-md">
            <DialogHeader>
              <DialogTitle>Name Your Tool</DialogTitle>
            </DialogHeader>
            <div className="flex flex-col gap-4">
              <Textarea
                placeholder="Enter tool name"
                value={toolName}
                onChange={(e) => setToolName(e.target.value)}
              />
              <Textarea
                placeholder="Enter tool description"
                value={toolDesc}
                onChange={(e) => setToolDesc(e.target.value)}
              />
              <Button
                onClick={() => {
                  handleSaveTool(toolName);
                  setOpenNameDialog(false);
                  setMainDialogOpen(false);
                }}
                disabled={!toolName.trim()}
                className="bg-[#7C3AED] text-white"
              >
                Submit
              </Button>
            </div>
          </DialogContent>
        </Dialog>
      )}
    </DialogContent>
  );
};

export default CustomToolDialog;
