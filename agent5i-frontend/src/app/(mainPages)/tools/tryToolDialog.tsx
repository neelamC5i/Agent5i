import React, { useState, useEffect } from "react";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { ArrowLeft, Loader2, Download, FileDown } from "lucide-react";
import { executeCode, ExecutionResponse, DownloadInfo } from "@/app/services/customTools";

type UserInput = { question: string; answer: string | File; isFile?: boolean; isDownloadPath?: boolean };

// Extend the ExecutionResponse type to include the image property for backward compatibility
interface ExtendedExecutionResponse extends ExecutionResponse {
  image?: string;
}

interface TryToolDialogProps {
  open: boolean;
  onClose: () => void;
  tool: {
    code: string;
    tool_name: string;
    required_inputs?: Array<{
      name: string;
      type: string;
      placeholder: string;
    }>;
  };
}

const TryToolDialog: React.FC<TryToolDialogProps> = ({
  open,
  onClose,
  tool,
}) => {
  console.log("Tool code:", tool);
  const [loading, setLoading] = useState(false);
  const [userInputs, setUserInputs] = useState<UserInput[]>([]);
  const [executionResult, setExecutionResult] = useState<string | null>(null);
  const [showOutput, setShowOutput] = useState(false);
  const [generatedImage, setGeneratedImage] = useState<string | null>(null);
  const [outputGenerated, setOutputGenerated] = useState(false);
  const [currentVenvName, setCurrentVenvName] = useState<string | null>(null);
  const [downloadInfo, setDownloadInfo] = useState<DownloadInfo | null>(null);
  const [downloadNotification, setDownloadNotification] = useState<string | null>(null);
  const [isDownloading, setIsDownloading] = useState(false);

  useEffect(() => {
    if (open && tool) {
      let code = tool.code;
      if (typeof code === "string" && code.startsWith("{")) {
        try {
          const parsedCode = JSON.parse(code);
          if (parsedCode.code) code = parsedCode.code;
        } catch (e) {
          console.error("Failed to parse tool code:", e);
        }
      }

      // Use required_inputs if available, otherwise fall back to extracting from code
      if (tool.required_inputs && Array.isArray(tool.required_inputs)) {
        const mappedInputs = tool.required_inputs.map(input => ({
          question: input.placeholder,
          answer: "",
          isFile: input.type === "file",
          isDownloadPath: input.type === "download_path" ||
            /download\s*path|save\s*to|save\s*path|output\s*path/i.test(input.placeholder)
        }));
        setUserInputs(mappedInputs);
      } else {
        // Fall back to the existing extraction method
        const extractedInputs = extractInputsFromCode(code);
        setUserInputs(extractedInputs);
      }

      setExecutionResult(null);
      setShowOutput(false);
      setGeneratedImage(null);
      setDownloadInfo(null);
      setDownloadNotification(null);
      setCurrentVenvName(null);
    }
  }, [open, tool]);

  useEffect(() => {
    if (downloadNotification) {
      const timer = setTimeout(() => {
        setDownloadNotification(null);
      }, 5000);
      return () => clearTimeout(timer);
    }
  }, [downloadNotification]);

  const extractInputsFromCode = (code: string) => {
    if (!code) return [];

    // Extract all input() calls
    const inputMatches = code.match(/input\(["'](.+?)["']\)/g);
    if (!inputMatches) return [];

    return inputMatches.map((match) => {
      const promptText = match.match(/["'](.+?)["']/)?.[1] || "";

      // More specific patterns for actual file uploads vs text inputs
      const fileUploadPatterns = [
        /upload.*file/i,
        /select.*file/i,
        /choose.*file/i,
        /browse.*file/i,
        /attach.*file/i,
        /load.*file/i,
        /import.*file/i,
        /pick.*file/i,
        /file.*upload/i,
        /file.*select/i,
        /file.*choose/i,
        /file.*browse/i,
        // Added file path patterns to be treated as file uploads
        /file.*path/i,
        /path.*file/i,
        /file.*location/i,
        /location.*file/i
      ];

      // Patterns that suggest text input (filename, etc.)
      // Removed file path patterns from here since we want them as file uploads
      const textInputPatterns = [
        /file.*name/i,
        /filename/i,
        /name.*file/i,
        /save.*as/i,
        /output.*name/i,
        /enter.*name/i,
        /type.*name/i,
        /specify.*name/i,
        /provide.*name/i,
        /what.*name/i,
        /give.*name/i,
        /input.*name/i,
        /name.*for/i,
        /folder.*name/i,
        /directory.*name/i,
        /extension/i,
        /format/i
      ];

      // Download/output path patterns - these should remain as text inputs
      const downloadPathPatterns = [
        /download\s*path/i,
        /save\s*to/i,
        /save\s*path/i,
        /output\s*path/i,
        /destination/i,
        /where.*save/i,
        /location.*save/i,
        /directory.*save/i,
        /folder.*save/i
      ];

      // Check for download/output paths first
      const isDownloadPath = downloadPathPatterns.some(pattern =>
        pattern.test(promptText)
      );

      // Check if it's clearly asking for text input (filename, etc.)
      const isTextInput = textInputPatterns.some(pattern =>
        pattern.test(promptText)
      );

      // Check if it's clearly asking for file upload (including file paths)
      const isFileUpload = fileUploadPatterns.some(pattern =>
        pattern.test(promptText)
      ) && !isTextInput && !isDownloadPath;

      // Additional logic: if it contains question words + file terms, likely text input
      const hasQuestionWords = /what|which|enter|type|specify|provide|give|input/i.test(promptText);
      const hasFileTerms = /file|csv|excel|xlsx|txt|pdf|json|image|photo|document/i.test(promptText);

      // If it has question words + file terms but no upload verbs, check if it's asking for a path
      const hasPathTerms = /path|location/i.test(promptText);
      const likelyTextInput = hasQuestionWords && hasFileTerms && !fileUploadPatterns.some(pattern =>
        pattern.test(promptText)
      ) && !hasPathTerms; // Don't treat as text input if it mentions path

      // Final determination
      let isFile = false;

      if (isDownloadPath) {
        isFile = false; // Text input for download/save paths
      } else if (isTextInput && !hasPathTerms) {
        isFile = false; // Text input for names, extensions, etc.
      } else if (isFileUpload || hasPathTerms) {
        isFile = true; // File upload for file paths and upload requests
      } else if (likelyTextInput) {
        isFile = false; // Text input
      } else {
        // Fallback: treat as file upload if it has upload language or path terms
        isFile = (/upload|select|choose|browse|attach|path|location/i.test(promptText) &&
          !/name|filename|extension|format/i.test(promptText)) ||
          /file.*path|path.*file/i.test(promptText);
      }

      return {
        question: promptText,
        answer: "",
        isFile,
        isDownloadPath
      };
    });
  };

  const updateInputAnswer = (index: number, value: string | File): void => {
    const updatedInputs = [...userInputs];
    updatedInputs[index].answer = value;
    setUserInputs(updatedInputs);
  };

  const formatFileSize = (bytes: number): string => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  const handleManualDownload = async () => {
    if (!downloadInfo || !currentVenvName) return;

    try {
      setIsDownloading(true);

      const downloadUrl = `http://agenthub-toolbuilder.c5ailabs.com/tool_builder/api/v1/download-file/${currentVenvName}/${downloadInfo.filename}`;

      // Create a temporary anchor element to trigger download
      const link = document.createElement('a');
      link.href = downloadUrl;
      link.download = downloadInfo.filename;
      link.style.display = 'none';

      // Add to DOM, click, and remove
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);

      // Show success notification
      if (downloadInfo.type === 'single') {
        setDownloadNotification(
          `File "${downloadInfo.filename}" (${formatFileSize(downloadInfo.size)}) downloaded successfully!`
        );
      } else if (downloadInfo.type === 'zip') {
        setDownloadNotification(
          `Archive "${downloadInfo.filename}" containing ${downloadInfo.contains?.length || 0} files (${formatFileSize(downloadInfo.size)}) downloaded successfully!`
        );
      }

    } catch (error) {
      console.error('Error downloading file:', error);
      setDownloadNotification('Error downloading file. Please try again.');
    } finally {
      setIsDownloading(false);
    }
  };

  const processExecutionResponse = (data: ExtendedExecutionResponse) => {
    // Process execution output
    if (data.output) {
      setExecutionResult(data.output);
    }

    if (data.venv_name) {
      setCurrentVenvName(data.venv_name);
    }

    // Handle image generation
    if (data?.image) {
      setGeneratedImage(`data:image/png;base64,${data.image}`);
    }

    // Set download info for manual download
    if (data.download_info) {
      setDownloadInfo(data.download_info);
    }
  };

  const handleRunCode = async () => {
    setLoading(true);

    try {
      let code = tool.code;
      if (typeof code === "string" && code.startsWith("{")) {
        try {
          const parsedCode = JSON.parse(code);
          if (parsedCode.code) code = parsedCode.code;
        } catch (e) {
          console.error("Failed to parse tool code:", e);
        }
      }

      // Collect text inputs
      const textInputs: Record<string, string> = {};
      userInputs.forEach((input) => {
        if (!input.isFile) {
          textInputs[input.question] = input.answer as string;
        }
      });

      // Collect file inputs
      const fileInputs: File[] = [];
      userInputs.forEach((input) => {
        if (input.isFile && input.answer instanceof File) {
          fileInputs.push(input.answer);
        }
      });

      // Use the executeCode function from the customTools service
      const data = await executeCode(
        code,
        currentVenvName || "default_venv",
        textInputs,
        fileInputs
      ) as ExtendedExecutionResponse; // Cast to extended type

      processExecutionResponse(data);

      // Fallback for older response format
      if (!data.output && !(data as ExtendedExecutionResponse).image && !data.download_info) {
        setExecutionResult(data.output || "No output returned.");
      }

      setOutputGenerated(true);
    } catch (error) {
      console.error("Error running code:", error);
      setExecutionResult("An error occurred while running the code.");
      setOutputGenerated(true);
    } finally {
      setLoading(false);
    }
  };

  const handleViewOutput = () => {
    setShowOutput(true);
  };

  const handleBackToInputs = () => {
    setShowOutput(false);
  };

  const handleDialogClose = () => {
    setOutputGenerated(false);
    setShowOutput(false);
    setExecutionResult(null);
    setGeneratedImage(null);
    setDownloadInfo(null);
    setDownloadNotification(null);
    setCurrentVenvName(null);
    onClose();
  };

  return (
    <>
      {/* Download Notification */}
      {downloadNotification && (
        <div className="fixed top-4 right-4 bg-green-500 text-white p-4 rounded-lg shadow-lg z-50 max-w-sm">
          <div className="flex items-center gap-2">
            <FileDown size={20} />
            <span className="text-sm">{downloadNotification}</span>
          </div>
        </div>
      )}

      <Dialog open={open} onOpenChange={handleDialogClose}>
        <DialogContent className="sm:max-w-lg">
          <DialogHeader>
            <DialogTitle>
              {showOutput ? "Execution Result" : `Try "${tool?.tool_name}"`}
            </DialogTitle>
          </DialogHeader>

          {showOutput ? (
            <div className="mt-4 flex flex-col gap-4">
              <div className="flex-1 min-h-[200px] max-h-[400px] overflow-auto">
                {generatedImage ? (
                  <div>
                    <div className="flex items-center justify-center py-4">
                      <img
                        src={generatedImage}
                        alt="Generated output"
                        className="object-contain"
                      />
                    </div>
                    {executionResult && executionResult.trim() !== "" && (
                      <div className="mt-4 w-full">
                        <h4 className="text-sm font-medium mb-2">
                          Console Output:
                        </h4>
                        <Textarea
                          className="w-full h-24 bg-gray-100 text-sm resize-none font-mono"
                          value={executionResult || ""}
                          readOnly
                        />
                      </div>
                    )}
                  </div>
                ) : (
                  <Textarea
                    className="w-full h-full min-h-[200px] bg-gray-100 resize-none"
                    value={executionResult || ""}
                    readOnly
                  />
                )}
              </div>

              {downloadInfo && (
                <div className="p-3 bg-blue-50 border border-blue-200 rounded-lg">
                  <div className="text-sm text-blue-800">
                    <div className="font-semibold">Generated Files:</div>
                    {downloadInfo.type === 'single' ? (
                      <div>📄 {downloadInfo.filename} ({formatFileSize(downloadInfo.size)})</div>
                    ) : (
                      <div>
                        📦 {downloadInfo.filename} ({formatFileSize(downloadInfo.size)})
                        <div className="ml-4 text-xs">
                          Contains: {downloadInfo.contains?.join(', ')}
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              )}

              <div className="flex justify-between mt-4">
                <Button
                  onClick={handleBackToInputs}
                  variant="outline"
                  className="flex items-center gap-2"
                >
                  <ArrowLeft size={16} />
                  Back to Inputs
                </Button>

                <div className="flex gap-2">
                  {downloadInfo && (
                    <Button
                      onClick={handleManualDownload}
                      disabled={isDownloading}
                      variant="outline"
                      className="flex items-center gap-2"
                    >
                      {isDownloading ? (
                        <Loader2 className="animate-spin" size={16} />
                      ) : (
                        <Download size={16} />
                      )}
                      Download {downloadInfo.type === 'zip' ? 'Archive' : 'File'}
                    </Button>
                  )}

                  <Button onClick={handleDialogClose} variant="default">
                    Close
                  </Button>
                </div>
              </div>
            </div>
          ) : (
            <div className="mt-4 flex flex-col gap-4">
              {userInputs.length > 0 ? (
                <>
                  <p className="text-sm text-gray-500">
                    This tool requires the following inputs:
                  </p>
                  <div className="space-y-4 max-h-[300px] overflow-y-auto">
                    {userInputs.map((input, index) => (
                      <div key={index} className="space-y-2">
                        <label className="text-sm font-medium">
                          {input.question}
                        </label>
                        {input.isFile && !input.isDownloadPath ? (
                          <input
                            type="file"
                            onChange={(e) => {
                              const file = e.target.files?.[0];
                              if (file) updateInputAnswer(index, file);
                            }}
                            className="w-full p-2 border border-gray-300 rounded"
                          />
                        ) : (
                          <input
                            type="text"
                            value={input.answer as string}
                            onChange={(e) =>
                              updateInputAnswer(index, e.target.value)
                            }
                            className="w-full p-2 border border-gray-300 rounded"
                            placeholder={
                              input.isDownloadPath ? "Enter download path..." : "Enter your answer..."
                            }
                          />
                        )}
                      </div>
                    ))}
                  </div>
                </>
              ) : (
                <p className="text-sm text-gray-500">
                  This tool does not require any inputs.
                </p>
              )}

              <div className="flex justify-between mt-4">
                {outputGenerated && (
                  <Button
                    onClick={handleViewOutput}
                    variant="outline"
                    className="flex items-center gap-2"
                  >
                    View Output
                  </Button>
                )}
                <div className="flex gap-2 ml-auto">
                  {outputGenerated && (
                    <Button onClick={handleDialogClose} variant="outline">
                      Close
                    </Button>
                  )}
                  <Button
                    onClick={handleRunCode}
                    disabled={loading}
                    className="bg-primary hover:bg-primary/90"
                  >
                    {loading ? (
                      <>
                        <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                        Running...
                      </>
                    ) : outputGenerated ? (
                      "Run Again"
                    ) : (
                      "Run Tool"
                    )}
                  </Button>
                </div>
              </div>
            </div>
          )}
        </DialogContent>
      </Dialog>
    </>
  );
};

export default TryToolDialog;