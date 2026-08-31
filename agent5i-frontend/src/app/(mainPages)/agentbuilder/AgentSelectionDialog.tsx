import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import AgentHub from "@/public/AgentHub.png";
import { useEffect, useState } from "react";
import { cn } from "@/lib/utils";
import { cookieUtils } from "@/lib/cookieUtils";
const initialData = {
  name: "",
  description: "",
  category: "",
  system_prompt: "",
  input_params: [
    {
      name: "model",
      input: "",
      title: "LLM Model",
      values: [],
      field_type: "dropdown"
    }
  ],
  output_params: [],
  rules: [],
  skills: []
};
const templateData = [
  {
    name: "Content Summarizer",
    description:
      "The Content Summarizer is an AI-powered tool that condenses long-form text into concise and meaningful summaries. It efficiently extracts key points while preserving the original context, making it ideal for summarizing articles, reports, research papers, and other textual content. Users can quickly grasp essential information without reading the entire document, improving productivity and comprehension.",
    category: "",
    system_prompt:
      "You are an advanced content summarizer designed to generate concise, accurate, and coherent summaries from long-form text. Your goal is to extract key points while maintaining the context and essential details. Ensure the summary is clear, well-structured, and free of unnecessary information. If possible, break down complex ideas into simpler terms while preserving accuracy. Keep the tone neutral and professional, and adapt the summary length based on the provided content",
    input_params: [
      {
        name: "model",
        input: "",
        title: "LLM Model",
        values: [],
        field_type: "dropdown"
      },
      {
        max: 1,
        min: 0,
        name: "temperature",
        step: 0.01,
        input: 0,
        title: "Temperature",
        field_type: "slider",
        permissions: ["admin"]
      },
      {
        name: "Content",
        title: "Content",
        field_type: "text",
        description: "AL your content that need to be Summarize",
        placeholder: "Enter your text here"
      },
      {
        name: "Content Length",
        input: "short",
        title: "Content Length",
        values: ["short", "medium", "long"],
        field_type: "dropdown"
      }
    ],
    output_params: [],
    rules: []
  },
  {
    name: "Document Compliance Checker",
    description:
      "The Document Compliance Checker reviews documents for accuracy, consistency, and adherence to regulatory or company guidelines. It highlights missing information, formatting issues, and compliance risks, making it ideal for legal, financial, and corporate documentation.",
    category: "",
    system_prompt:
      "You are an AI-powered compliance assistant designed to analyze documents for adherence to company policies, legal requirements, and formatting guidelines. Identify missing sections, inconsistencies, and potential compliance risks. Provide actionable suggestions for improvement while maintaining document confidentiality.",
    input_params: [
      {
        name: "model",
        input: "",
        title: "LLM Model",
        values: [],
        field_type: "dropdown"
      },
      {
        name: "Document Upload",
        title: "Upload Document",
        field_type: "file",
        description: "Upload a document (PDF, DOCX, TXT) for compliance review",
        placeholder: "Select a file",
        filetype_allowed: ["PDF", "DOCX", "TXT"]
      },
      {
        name: "Compliance Type",
        input: "legal",
        title: "Compliance Type",
        values: ["legal", "financial", "corporate", "data privacy", "custom"],
        field_type: "dropdown"
      },
      {
        name: "Detailed Report",
        input: "summary",
        title: "Report Type",
        values: ["summary", "detailed"],
        field_type: "dropdown"
      }
    ],
    output_params: [],
    rules: []
  },
  {
    name: "Chat with Document",
    description:
      "The Chat with Document agent allows users to interact with uploaded documents through natural language queries. It enables quick retrieval of information, summarization, and intelligent insights from contracts, reports, research papers, and other business documents.",
    category: "",
    system_prompt:
      "You are an AI assistant specialized in document interaction. Your goal is to help users extract relevant information, summarize content, and provide insights from uploaded documents. Ensure responses are accurate, contextually relevant, and concise. If a query is unclear, ask for clarification before proceeding.",
    input_params: [
      {
        name: "model",
        input: "",
        title: "LLM Model",
        values: [],
        field_type: "dropdown"
      },
      {
        name: "Document Upload",
        title: "Upload Document",
        field_type: "file",
        description: "Upload a document (PDF, DOCX, TXT) to interact with",
        placeholder: "Select a file",
        filetype_allowed: ["PDF", "DOCX", "TXT"]
      }
    ],
    output_params: [],
    rules: []
  },
  {
    name: "Research Assistant",
    description:
      "The Research Assistant helps users gather, analyze, and summarize information on any topic. It scans multiple sources, provides key insights, and structures research findings into well-organized reports. Ideal for business analysis, market research, academic studies, and strategic decision-making.",
    category: "",
    system_prompt:
      "You are an AI-powered research assistant. Your task is to conduct in-depth research on given topics, extract relevant insights, and present them in a structured and concise manner. Ensure the information is accurate, well-organized, and properly referenced. If required, provide comparisons, trends, and actionable recommendations.",
    input_params: [
      {
        name: "model",
        input: "",
        title: "LLM Model",
        values: [],
        field_type: "dropdown"
      },
      {
        name: "Topic",
        title: "Research Topic",
        field_type: "text",
        description: "Enter the topic you want to research",
        placeholder: "E.g., AI in healthcare"
      },
      {
        name: "Research Depth",
        input: "summary",
        title: "Research Depth",
        values: ["summary", "detailed", "comparative analysis"],
        field_type: "dropdown"
      },
      {
        name: "Preferred Sources",
        title: "Preferred Sources",
        input: "News Articles",
        field_type: "dropdown",
        values: ["Academic Papers", "News Articles", "Market Reports", "Tech Blogs"]
      }
    ],
    output_params: [],
    rules: []
  }
];

const AgentSelectionDialog = ({
  openAgentSelection,
  setOpenAgentSelection,
  setParsedData,
  setIsOpen,
  setIsEdit
}: any) => {
  const [generatingTemplate, setGeneratingTemplate] = useState<string | null>(null);
  const [availableModels, setAvailableModels] = useState<string[]>([]);



  useEffect(() => {
    // Load models from session storage when component mounts
    try {
      let connections = cookieUtils.getJSON('llmConnections') || [];
      if (connections && connections.length > 0) {
        connections = connections.map((connection: any) => connection.name);;
        setAvailableModels(connections);
      }

    } catch (error) {
      console.error("Error loading models from session storage:", error);
    }
  }, []);

  




  const updatedInitialData = {
    ...initialData,
    input_params: initialData.input_params.map(param => {
      if (param.name === 'model') {
        return {
          ...param,
          values: availableModels,
          input: ""
        };
      }
      return param;
    })
  };

  // Update templates with current available models
  const updatedTemplates = templateData.map(template => {
    return {
      ...template,
      input_params: template.input_params.map(param => {
        if (param.name === 'model') {
          return {
            ...param,
            values: availableModels,
            input: ""
          };
        }
        return param;
      })
    };
  });

  return (
    <Dialog open={openAgentSelection} onOpenChange={setOpenAgentSelection}>
      <DialogContent className="sm:min-w-[650px] p-6">
        <DialogHeader className="text-center h-8">
          <DialogTitle className="mb-0 text-xl ">Create new agent.</DialogTitle>
        </DialogHeader>

        <div className="flex flex-col items-center space-y-4 ">
          <Button
            className="bg-primary text-primary-foreground px-6 py-2 rounded-xl w-full"
            onClick={() => {
              setParsedData(updatedInitialData);
              setOpenAgentSelection(false);
              setIsOpen(true);
              setIsEdit(false);
            }}
          >
            Create from scratch
          </Button>

          <h2 className="text-lg font-semibold mt-4">Use an agent template</h2>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 w-full">
            {updatedTemplates?.map((tmplate, index) => (
              <div key={index}>
                <Card className="border p-2 flex flex-col items-center space-y-2">
                  <img src={AgentHub?.src} alt={tmplate.name} className="h-24 w-24 rounded-full" />
                  <p className="font-medium">{tmplate.name}</p>
                  <Button
                    variant="outline"
                    className="border-blue-500 text-blue-500 rounded-xl"
                    onClick={() => {
                      setGeneratingTemplate(tmplate.name);
                      setTimeout(() => {
                        setParsedData(tmplate);
                        setOpenAgentSelection(false);
                        setIsOpen(true);
                        setIsEdit(false);
                        setGeneratingTemplate(null);
                      }, 4000);
                    }}
                  >
                    {generatingTemplate === tmplate.name && (
                      <svg
                        xmlns="http://www.w3.org/2000/svg"
                        width="24"
                        height="24"
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="2"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        className={cn("animate-spin mr-2")}
                      >
                        <path d="M21 12a9 9 0 1 1-6.219-8.56" />
                      </svg>
                    )}
                    {generatingTemplate === tmplate.name ? "Generating..." : "Use Template"}
                  </Button>
                </Card>
              </div>
            ))}
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
};
export default AgentSelectionDialog;
