export interface LLMConnection {
  id: string | number;
  user: number;
  name: string;
  provider: string;
  api_version: string;
  base_url: string;
  organization_id: string;
  project_id: string;
  region: string;
  config_data: any | null;
  is_active: boolean;
  description: string;
  created_at: string;
  updated_at: string;
  model_name: string;
}

export interface ModelOption {
  name: string;
  icon: string;
}

export const modelOptions: ModelOption[] = [
  {
    name: "azure_openai",
    icon: "https://upload.wikimedia.org/wikipedia/commons/thumb/0/04/ChatGPT_logo.svg/120px-ChatGPT_logo.svg.png"
  },
  { name: "anthropic", icon: "https://img.icons8.com/fluent/512/claude.png" },
  { name: "gemini", icon: "https://brandlogo.org/wp-content/uploads/2024/06/Gemini-Icon-300x300.png.webp" },
  { name: "Other", icon: "https://img.icons8.com/ios-filled/50/services.png" }
];
