import { BASE_URL } from "./config";
import { cookieUtils } from "@/lib/cookieUtils";

export interface TraceObservation {
  id: string;
  trace_id: string;
  type: "SPAN" | "GENERATION" | "AGENT" | "CHAIN";
  name: string;
  start_time: string;
  end_time: string;
  completion_start_time: string | null;
  model: string | null;
  model_parameters: any;
  input: any;
  output: any;
  version: string | null;
  metadata: any;
  usage: any[];
  level: string;
  status_message: string | null;
  parent_observation_id: string | null;
  latency: number;
  calculated_total_cost: number;
  prompt_tokens?: number;
  completion_tokens?: number;
  total_tokens?: number;
}

export interface TraceListItem {
  id: string;
  timestamp: string;
  name: string;
  input: {
    query: string;
    input_variables: any;
    chat_history_len: number;
  };
  output: {
    response: string;
  };
  session_id: string;
  release: string | null;
  version: string | null;
  user_id: string;
  metadata: {
    agent: string;
    user: string;
    agent_name: string;
    resourceAttributes: any;
    scope: any;
  };
  tags: any[];
  public: boolean;
  environment: string;
  html_path: string;
  latency: number;
  total_cost: number;
  observations: string[];
  scores: any[];
  bookmarked: boolean;
  externalId: string | null;
  updatedAt: string;
  createdAt: string;
  projectId: string;
}

export interface TracesListResponse {
  page: number;
  limit: number;
  data: TraceListItem[];
}

export interface TraceDetails {
  id: string;
  timestamp: string;
  name: string;
  input: {
    query: string;
    input_variables: any;
    chat_history_len: number;
  };
  output: {
    response: string;
  };
  session_id: string;
  release: string | null;
  version: string | null;
  user_id: string;
  metadata: {
    agent: string;
    user: string;
    agent_name: string;
    resourceAttributes: any;
    scope: any;
  };
  tags: any[];
  public: boolean;
  environment: string;
  html_path: string;
  latency: number;
  total_cost: number;
  observations: any[][]; // Array of arrays with key-value pairs for each observation
  scores: any[];
  bookmarked: boolean;
  externalId: string | null;
  updatedAt: string;
  createdAt: string;
  projectId: string;
}

// Utility function to parse observation from key-value array pairs
export const parseObservation = (observationArray: any[][]): TraceObservation => {
  const observation: any = {};
  
  observationArray.forEach(([key, value]) => {
    observation[key] = value;
  });

  return {
    id: observation.id || '',
    trace_id: observation.trace_id || '',
    type: observation.type || 'SPAN',
    name: observation.name || '',
    start_time: observation.start_time || '',
    end_time: observation.end_time || '',
    completion_start_time: observation.completion_start_time,
    model: observation.model,
    model_parameters: observation.model_parameters || {},
    input: observation.input,
    output: observation.output,
    version: observation.version,
    metadata: observation.metadata || {},
    usage: observation.usage || [],
    level: observation.level || 'DEFAULT',
    status_message: observation.status_message,
    parent_observation_id: observation.parent_observation_id,
    latency: observation.latency || 0,
    calculated_total_cost: observation.calculated_total_cost || 0,
    prompt_tokens: observation.promptTokens || observation.prompt_tokens || 0,
    completion_tokens: observation.completionTokens || observation.completion_tokens || 0,
    total_tokens: observation.totalTokens || observation.total_tokens || 0,
  } as TraceObservation;
};

// Utility function to get observation type color and icon
export const getObservationTypeInfo = (type: string) => {
  switch (type) {
    case 'GENERATION':
      return { 
        color: 'bg-blue-500', 
        textColor: 'text-blue-700', 
        bgColor: 'bg-blue-50', 
        label: 'Model Call',
        icon: '🤖'
      };
    case 'SPAN':
      return { 
        color: 'bg-green-500', 
        textColor: 'text-green-700', 
        bgColor: 'bg-green-50', 
        label: 'Span',
        icon: '📊'
      };
    case 'AGENT':
      return { 
        color: 'bg-purple-500', 
        textColor: 'text-purple-700', 
        bgColor: 'bg-purple-50', 
        label: 'Agent',
        icon: '🔮'
      };
    case 'CHAIN':
      return { 
        color: 'bg-orange-500', 
        textColor: 'text-orange-700', 
        bgColor: 'bg-orange-50', 
        label: 'Chain',
        icon: '⛓️'
      };
    default:
      return { 
        color: 'bg-gray-500', 
        textColor: 'text-gray-700', 
        bgColor: 'bg-gray-50', 
        label: type,
        icon: '📝'
      };
  }
};

// Get traces list with pagination and optional name filter
export const getTracesList = async (
  pageNumber: number = 1,
  name: string = ""
): Promise<TracesListResponse> => {
  try {
    const token = cookieUtils.get("access-token");
    
    if (!token) {
      throw new Error("No authentication token found");
    }

    // Build URL with query parameters
    const params = new URLSearchParams({
      page_number: pageNumber.toString(),
    });

    if (name.trim()) {
      params.append("name", name.trim());
    }

    const url = `${BASE_URL}/traces?${params.toString()}`;

    const response = await fetch(url, {
      method: "GET",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
    });

    if (!response.ok) {
      const errorData = await response.text();
      throw new Error(`Failed to fetch traces: ${response.status} ${response.statusText} - ${errorData}`);
    }

    const data: TracesListResponse = await response.json();
    return data;
  } catch (error) {
    console.error("Error in getTracesList:", error);
    throw error;
  }
};

// Get detailed information about a specific trace
export const getTraceDetails = async (traceId: string): Promise<TraceDetails> => {
  try {
    const token = cookieUtils.get("access-token");
    
    if (!token) {
      throw new Error("No authentication token found");
    }

    if (!traceId || !traceId.trim()) {
      throw new Error("Trace ID is required");
    }

    const url = `${BASE_URL}/traces/${traceId.trim()}`;

    const response = await fetch(url, {
      method: "GET",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
    });

    if (!response.ok) {
      const errorData = await response.text();
      throw new Error(`Failed to fetch trace details: ${response.status} ${response.statusText} - ${errorData}`);
    }

    const data: TraceDetails = await response.json();
    return data;
  } catch (error) {
    console.error("Error in getTraceDetails:", error);
    throw error;
  }
};

// Additional utility functions for traces

// Format trace data for display
export const formatTraceForDisplay = (trace: TraceListItem) => {
  return {
    ...trace,
    formattedTimestamp: new Date(trace.timestamp).toLocaleString(),
    formattedLatency: `${trace.latency.toFixed(3)}s`,
    formattedCost: `$${trace.total_cost.toFixed(6)}`,
    truncatedQuery: trace.input.query.length > 100 
      ? trace.input.query.substring(0, 100) + "..."
      : trace.input.query,
  };
};

// Search traces by multiple criteria (can be extended)
export const searchTraces = async (searchParams: {
  page?: number;
  name?: string;
  userId?: string;
  dateFrom?: string;
  dateTo?: string;
}): Promise<TracesListResponse> => {
  const { page = 1, name = "" } = searchParams;
  // For now, using the basic search. Can be extended when backend supports more filters
  return getTracesList(page, name);
};