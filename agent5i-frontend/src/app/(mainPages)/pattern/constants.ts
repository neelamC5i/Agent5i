export const AVAILABLE_TOOLS = [
  'GoogleSearchTool',
  'WebScrapeTool',
  'FileReadTool',
  'FileWriteTool',
  'EmailTool',
  'DatabaseQueryTool',
  'APICallTool',
  'CalculatorTool',
  'DateTimeTool',
  'WeatherTool',
  'TranslationTool',
  'ImageGenerationTool',
  'TextSummaryTool',
  'SentimentAnalysisTool',
  'DataVisualizationTool'
];

export const MODEL_OPTIONS = [
  { value: 'gpt-4o', label: 'GPT-4O' },
  { value: 'gpt-4', label: 'GPT-4' },
  { value: 'gpt-3.5-turbo', label: 'GPT-3.5 Turbo' },
  { value: 'claude-3-sonnet', label: 'Claude 3 Sonnet' },
  { value: 'claude-3-haiku', label: 'Claude 3 Haiku' },
  { value: 'gemini-pro', label: 'Gemini Pro' },
  { value: 'llama-2-70b', label: 'Llama 2 70B' },
  { value: 'mistral-large', label: 'Mistral Large' }
];

export const OUTPUT_TYPES = [
  'str',
  'int', 
  'float',
  'bool',
  'List[str]',
  'List[int]',
  'Dict',
  'List[Dict]',
  'Any'
];