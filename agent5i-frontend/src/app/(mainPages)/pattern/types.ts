export interface ModelConfig {
  input: string;
}

export interface Rule {
  rulename: string;
  ruleDescription: string;
}

export interface InputVariable {
  name: string;
  input: string;
}

export interface OutputType {
  outputKey: string;
  outputKeyType: string;
  outputDescription: string;
}

export interface SupervisorConfig {
  system_prompt: string;
  model: ModelConfig;
  temperature: number;
  tokens: number;
  rules: Rule[];
  tools: string[];
  use_mcp_tools?: boolean;
  mcp_tools?: string[];
  skills?: string[];
  outputType: OutputType[];
  input_variables: InputVariable[];
}

export interface WorkerConfig {
  name: string;
  description: string;
  system_prompt: string;
  model: ModelConfig;
  temperature: number;
  tokens: number;
  tools: string[];
  use_mcp_tools?: boolean;
  mcp_tools?: string[];
  skills?: string[];
  rules: Rule[];
  input_variables: InputVariable[];
  outputType: OutputType[];
}

export interface LoggingConfig {
  enable_file_logging: boolean;
  log_file_path: string;
  log_level: string;
}

export type PatternType = 'supervisor' | 'sequential';

export interface PatternRestrictions {
  maxWorkers: number;
  requiresSupervisor: boolean;
  allowsWorkerToWorkerConnections: boolean;
  connectionRules: string[];
  description: string;
}

// Sequential pattern specific types
export interface SequentialNodeConfig extends WorkerConfig {
  step?: number;
}

export interface SequentialPatternData {
  id?: number;
  name: string;
  description: string;
  agent_type: 'custom-sequential';
  pattern_type: 'sequential';
  pattern_name?: string;
  nodes_config: SequentialNodeConfig[];
  input_variables: InputVariable[];
  logging_config: LoggingConfig;
  status: 'active' | 'inactive' | 'draft';
  use_mcp_tools?: boolean;
  interrupt?: boolean;
  user_input?: string;
  image_url?: string;
  input_params?: Array<{
    name: string;
    input: string;
    title: string;
    values: string[];
    field_type: string;
  }>;
  created_by?: number;
  created_on?: string;
  is_deleted?: boolean;
  created_at?: string;
  updated_at?: string;
}

export interface AgentPattern {
  id?: number;
  name: string;
  description: string;
  pattern_type?: PatternType;
  supervisor_config: SupervisorConfig;
  workers_config: WorkerConfig[];
  max_iterations: number;
  logging_config: LoggingConfig;
  status: 'active' | 'inactive' | 'draft';
  agent_type?: string;
  created_by?: number;
  created_on?: string;
  is_deleted?: boolean;
  created_at?: string;
  updated_at?: string;
  // Sequential pattern specific fields
  nodes_config?: SequentialNodeConfig[];
  input_params?: Array<{
    name: string;
    input: string;
    title: string;
    values: string[];
    field_type: string;
  }>;
  pattern_name?: string;
  use_mcp_tools?: boolean;
  interrupt?: boolean;
  user_input?: string;
  image_url?: string;
}

export interface NodeData {
  label: string;
  config?: SupervisorConfig | WorkerConfig;
  // Sequential pattern node data
  id?: number;
  name?: string;
  step?: number;
  type?: string;
  rules?: Rule[];
  status?: string;
  image_url?: string;
  interrupt?: boolean;
  agent_type?: string;
  outputType?: OutputType[];
  pattern_id?: number;
  user_input?: string;
  description?: string;
  input_params?: any[];
  pattern_name?: string;
  pattern_type?: PatternType;
  logging_config?: LoggingConfig;
  use_mcp_tools?: boolean;
  nodes_config?: SequentialNodeConfig[];
  input_variables?: InputVariable[];
  // Worker node specific fields
  isWorkerNode?: boolean;
  system_prompt?: string;
  model?: ModelConfig;
  temperature?: number;
  tokens?: number;
  tools?: string[];
}