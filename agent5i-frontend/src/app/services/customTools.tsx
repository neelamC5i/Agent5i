import { cookieUtils } from "@/lib/cookieUtils";
import { BASE_URL } from "./config";

interface InputParam {
  name: string;
  type: string;
  placeholder: string;
}

interface OutputParam {
  name: string;
  type: string;
  description: string;
}

export interface Tool {
  id: number;
  name: string;
  description: string;
  input_params: InputParam[];
  output_params: OutputParam[];
  custom_built: boolean;
  created_by: number;
  created_by_username: string;
  created_on: string;
  is_deleted: boolean;
  status: string;
  // For backward compatibility
  tool_name?: string;
  user_id?: string;
  code?: string;
  required_inputs?: InputParam[];
}

// type ToolCode = {
//   code: string;
//   [key: string]: any;
// };

/**
 * Get all custom tools
 * @returns Array of tools
 */
export const getCustomTools = async (): Promise<Tool[]> => {
  try {
    const myHeaders = new Headers();
    myHeaders.append(
      "Authorization",
      `Bearer ${cookieUtils.get("access-token")}`
    );

    const response = await fetch(
      `${BASE_URL}/tools/custom_tools?status=inactive%2Capproved`,
      {
        method: "GET",
        headers: myHeaders,
      }
    );
    
    const json = await response.json();
    
    if (Array.isArray(json)) {
      // Add backward compatibility fields
      return json.map((tool) => ({
        ...tool,
        tool_name: tool.name,
        required_inputs: tool.input_params,
      }));
    }
    return [];
  } catch (error) {
    console.error("Error fetching tools:", error);
    return [];
  }
};

/**
 * Get a specific custom tool by ID
 * @param toolId The ID of the tool to fetch
 * @returns The tool details or null if not found
 */
export const getCustomToolById = async (toolId: number): Promise<Tool | null> => {
  try {
    const response = await fetch(`${BASE_URL}/tools/custom_tools/${toolId}`, {
      method: "GET",
      headers: {
        Authorization: `Bearer ${cookieUtils.get("access-token")}`,
      },
    });

    if (!response.ok) {
      throw new Error(`Failed to fetch tool details: ${response.status}`);
    }

    const toolData = await response.json();
    
    // Ensure we have the required_inputs field properly populated for backwards compatibility
    return {
      ...toolData,
      tool_name: toolData.name || toolData.tool_name || "",
      user_id: toolData.user_id || "",
      required_inputs: toolData.input_params || toolData.required_inputs || [],
    };
  } catch (error) {
    console.error("Error fetching tool details:", error);
    return null;
  }
};

/**
 * Delete a custom tool by ID
 * @param toolId The ID of the tool to delete
 * @returns True if successful, false otherwise
 */
export const deleteCustomTool = async (toolId: number): Promise<boolean> => {
  try {
    const response = await fetch(`${BASE_URL}/tools/custom_tools/${toolId}`, {
      method: "DELETE",
      headers: {
        Authorization: `Bearer ${cookieUtils.get("access-token")}`,
      },
    });

    return response.ok;
  } catch (error) {
    console.error("Error deleting tool:", error);
    return false;
  }
};

// Types for code generation and execution
export interface RequiredInput {
  name: string;
  type: string;
  placeholder: string;
}

export interface ExpectedOutput {
  name: string;
  type: string;
  description: string;
}

export interface CodeResponse {
  success: boolean;
  message: string;
  data: {
    generated_code: string;
    required_inputs?: RequiredInput[];
    expected_outputs?: ExpectedOutput[];
  };
}

export interface DownloadInfo {
  type: "single" | "zip";
  filename: string;
  path: string;
  size: number;
  contains?: string[];
}

export interface ExecutionResponse {
  venv_name: string;
  output: string;
  uploaded_files: string[];
  generated_files?: string[];
  download_info?: DownloadInfo;
}

export interface SaveToolPayload {
  code: string;
  tool_name: string;
  user_id: string;
  required_inputs?: RequiredInput[];
}

export interface UpdateToolPayload {
  code: string;
  required_inputs: RequiredInput[];
  tool_name: string;
  user_id: string;
}

/**
 * Generate code based on user message
 * @param code The existing code
 * @param messages Array of user messages
 * @returns Response with generated code
 */
export const generateCode = async (
  code: string | null, 
  messages: { role: string; content: string; type: string }[]
): Promise<CodeResponse> => {
  try {
    const response = await fetch(`${BASE_URL}/tools/generate_code`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
        Authorization: `Bearer ${cookieUtils.get("access-token")}`,
      },
      body: JSON.stringify({
        code,
        messages: messages.filter((m) => m.role === "user"),
      }),
    });

    const data: CodeResponse = await response.json();
    return data;
  } catch (error) {
    console.error("Error generating code:", error);
    throw new Error("Failed to generate code");
  }
};

/**
 * Execute generated code with user inputs
 * @param generatedCode The code to execute
 * @param venvName The virtual environment name
 * @param textInputs Text input values
 * @param fileInputs Optional file inputs
 * @returns Execution response
 */
export const executeCode = async (
  generatedCode: string,
  venvName: string | null,
  textInputs: Record<string, string>,
  fileInputs?: File[]
): Promise<ExecutionResponse> => {
  try {
    const formData = new FormData();
    formData.append("generated_code", generatedCode);
    formData.append("venv_name", venvName || "");
    
    // Add text inputs as JSON string
    formData.append("text_inputs", JSON.stringify(textInputs));

    // Add files if they exist
    if (fileInputs && fileInputs.length > 0) {
      fileInputs.forEach(file => {
        formData.append("files", file);
      });
    }

    const response = await fetch(`${BASE_URL}/tools/execute_code`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${cookieUtils.get("access-token")}`,
      },
      body: formData,
    });

    const data: ExecutionResponse = await response.json();
    return data;
  } catch (error) {
    console.error("Error executing code:", error);
    throw new Error("Failed to execute code");
  }
};

/**
 * Save a new custom tool
 * @param toolName The tool name
 * @param toolDesc The tool description
 * @param generatedCode The generated code
 * @param requiredInputs The required inputs
 * @param requiredOutputs The expected outputs
 * @returns Result of the operation
 */
export const saveCustomTool = async (
  toolName: string,
  toolDesc: string,
  generatedCode: string,
  requiredInputs: RequiredInput[],
  requiredOutputs: ExpectedOutput[]
): Promise<boolean> => {
  try {
    const customToolPayload = {
      name: toolName,
      description: toolDesc,
      input_params: requiredInputs,
      output_params: requiredOutputs,
      code: generatedCode,
    };

    const response = await fetch(`${BASE_URL}/tools/custom_tools`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${cookieUtils.get("access-token")}`,
      },
      body: JSON.stringify(customToolPayload),
    });

    return response.ok;
  } catch (error) {
    console.error("Error saving custom tool:", error);
    return false;
  }
};

/**
 * Update an existing tool
 * @param toolId The ID of the tool to update
 * @param payload The update payload
 * @returns Success or failure
 */
export const updateCustomTool = async (
  toolId: number,
  payload: UpdateToolPayload
): Promise<boolean> => {
  try {
    const response = await fetch(
      `${BASE_URL}/tools/custom_tools/${toolId}`,
      {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${cookieUtils.get("access-token")}`,
        },
        body: JSON.stringify(payload),
      }
    );

    return response.ok;
  } catch (error) {
    console.error("Error updating tool:", error);
    return false;
  }
};
