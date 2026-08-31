import { BASE_URL } from "./config";
import { cookieUtils } from "@/lib/cookieUtils";

// Types for chat session API responses
export interface TabDetail {
  id: number;
  tab_id: string;
  tab_name: string;
}

export interface TabDetailsResponse {
  tabs: TabDetail[];
  memories: string;
}

export interface ChatMessage {
  role: "user" | "ai";
  content: string;
}

export interface TabHistoryResponse {
  chat_history: ChatMessage[];
}

export interface DeleteTabResponse {
  message: string;
}

/**
 * Fetch all chat tabs/sessions for an agent
 * @param agentName The name of the agent
 * @returns Promise<TabDetailsResponse>
 */
export const fetchAgentTabDetails = async (agentName: string): Promise<TabDetailsResponse> => {
  const token = cookieUtils.get("access-token");
  
  if (!token) {
    throw new Error("No authentication token found");
  }

  const formData = new FormData();
  formData.append("agent_name", agentName);

  try {
    const response = await fetch(`${BASE_URL}/agents/tab_details`, {
      method: "POST",
      headers: {
        "authorization": `Bearer ${token}`,
      },
      body: formData,
    });

    if (!response.ok) {
      throw new Error(`Failed to fetch tab details: ${response.statusText}`);
    }

    const data: TabDetailsResponse = await response.json();
    return data;
  } catch (error) {
    console.error("Error fetching tab details:", error);
    throw error;
  }
};

/**
 * Fetch chat history for a specific tab/session
 * @param tabId The ID of the tab/session
 * @returns Promise<TabHistoryResponse>  
 */
export const fetchTabHistory = async (tabId: number): Promise<TabHistoryResponse> => {
  const token = cookieUtils.get("access-token");
  
  if (!token) {
    throw new Error("No authentication token found");
  }

  const formData = new FormData();
  formData.append("id", tabId.toString());

  try {
    const response = await fetch(`${BASE_URL}/agents/tab_history`, {
      method: "POST", 
      headers: {
        "authorization": `Bearer ${token}`,
      },
      body: formData,
    });

    if (!response.ok) {
      throw new Error(`Failed to fetch tab history: ${response.statusText}`);
    }

    const data: TabHistoryResponse = await response.json();
    return data;
  } catch (error) {
    console.error("Error fetching tab history:", error);
    throw error;
  }
};

/**
 * Delete a chat tab/session
 * @param tabId The ID of the tab/session to delete
 * @returns Promise<DeleteTabResponse>  
 */
export const deleteTabHistory = async (tabId: number): Promise<DeleteTabResponse> => {
  const token = cookieUtils.get("access-token");
  
  if (!token) {
    throw new Error("No authentication token found");
  }

  const formData = new FormData();
  formData.append("id", tabId.toString());

  try {
    const response = await fetch(`${BASE_URL}/agents/tab_history`, {
      method: "DELETE", 
      headers: {
        "authorization": `Bearer ${token}`,
      },
      body: formData,
    });

    if (!response.ok) {
      throw new Error(`Failed to delete tab: ${response.statusText}`);
    }

    // Handle 204 No Content response
    if (response.status === 204) {
      return { message: "Tab History deleted successfully" };
    }

    const data: DeleteTabResponse = await response.json();
    return data;
  } catch (error) {
    console.error("Error deleting tab:", error);
    throw error;
  }
};