export type Data = {
  label: string;
  agents: Array<Agent>;
  description: string;
};
export type Agent = {
  description: string;
  type: string;
  step: number;
  name: string;
  image_url: string;
  user_input: string;
  interrupt: boolean;
  rules: Array<Rules>;
  outputType: Array<OutputType>;
  output_params?: Array<OutputType>;
  input_params: Array<InputField>;
  system_prompt?: string;
  tools?: Array<string>;
  mcp_tools?: Array<string>;
  use_mcp_tools?: boolean;
  skills?: Array<string>;
  agent_type?: string;
};
export type OutputType = {
  outputKey: string;
  outputDesciption: string;
  outputKeyType: string;
};
export type Rules = {
  rulename: string;
  ruleDescription: string;
};

export type InputField = {
  title: string;
  placeholder: string;
  name: string;
  field_type: string;
  value: string;
};

export type AiReply = {
  message: string;
};

export type Message = {
  from: "user" | "ai";
  message: string;
  /** Original filenames when the user attached files to this turn */
  fileNames?: string[];
  streaming?: boolean;
};

export type Messages = Array<Message>;
