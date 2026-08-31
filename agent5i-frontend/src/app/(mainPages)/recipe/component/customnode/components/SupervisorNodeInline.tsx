import React, { useState, useEffect } from "react";
import { Plus, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Badge } from "@/components/ui/badge";
import { getToolsList, getMCPTools } from "@/app/services/getToolsList";
import { getLLMDetails } from "@/app/services/profile";

interface Tool {
  id: number;
  name: string;
  description: string;
  input_params: any[];
  output_params: any[];
  custom_built: boolean;
  created_by: number | null;
  created_on: string;
  is_deleted: boolean;
  status: string;
  image_url: string;
}

interface MCPTool {
  name: string;
  description: string;
}

interface LLMConnection {
  id: number;
  name: string;
  provider: string;
  model_name: string;
  is_active: boolean;
  description: string;
}

interface SupervisorNodeProps {
  data: any;
}

const SupervisorNode: React.FC<SupervisorNodeProps> = ({ data }) => {
  const [availableTools, setAvailableTools] = useState<Tool[]>([]);
  const [toolsLoading, setToolsLoading] = useState(false);
  const [availableMCPTools, setAvailableMCPTools] = useState<MCPTool[]>([]);
  const [mcpToolsLoading, setMCPToolsLoading] = useState(false);
  const [availableModels, setAvailableModels] = useState<{value: string, label: string}[]>([]);
  const [modelsLoading, setModelsLoading] = useState(true);
  
  // Get pattern config data - support both supervisor and sequential patterns
  const isSupervisorPattern = data.agent_type === "custom-supervisor" && data.supervisor_config;
  const isSequentialPattern = data.agent_type === "custom-sequential" && data.nodes_config && data.nodes_config.length > 0;
  
  // Get config from appropriate source
  const patternConfig = isSupervisorPattern ? data.supervisor_config : 
                       isSequentialPattern ? data.nodes_config[0] : {};
  
  const [editedData, setEditedData] = useState({
    name: data.name || "",
    description: data.description || "",
    model: patternConfig.model?.input || "gpt-4o",
    temperature: patternConfig.temperature || 0.7,
    tokens: patternConfig.tokens || 2000,
    system_prompt: patternConfig.system_prompt || "",
    tools: patternConfig.tools || [],
    use_mcp_tools: patternConfig.use_mcp_tools || false,
    mcp_tools: patternConfig.mcp_tools || [],
    input_variables: patternConfig.input_variables || [],
    outputType: patternConfig.outputType || [],
    rules: patternConfig.rules || []
  });

  // Fetch available tools when component mounts
  useEffect(() => {
    if (!toolsLoading && availableTools.length === 0) {
      const fetchTools = async () => {
        try {
          setToolsLoading(true);
          const tools = await getToolsList();
          setAvailableTools(tools || []);
        } catch (error) {
          console.error("Error fetching tools:", error);
          setAvailableTools([]);
        } finally {
          setToolsLoading(false);
        }
      };
      fetchTools();
    }
  }, [toolsLoading, availableTools.length]);

  // Fetch available MCP tools when component mounts
  useEffect(() => {
    if (!mcpToolsLoading && availableMCPTools.length === 0) {
      const fetchMCPTools = async () => {
        try {
          setMCPToolsLoading(true);
          const mcpTools = await getMCPTools();
          setAvailableMCPTools(mcpTools || []);
        } catch (error) {
          console.error("Error fetching MCP tools:", error);
          setAvailableMCPTools([]);
        } finally {
          setMCPToolsLoading(false);
        }
      };
      fetchMCPTools();
    }
  }, [mcpToolsLoading, availableMCPTools.length]);

  // Fetch available models when component mounts
  useEffect(() => {
    const fetchModels = async () => {
      try {
        setModelsLoading(true);
        
        // First check sessionStorage
        const cachedConnections = sessionStorage.getItem('llmConnections');
        if (cachedConnections) {
          try {
            const connections = JSON.parse(cachedConnections);
            if (Array.isArray(connections)) {
              const modelOptions = connections
                .filter((connection: LLMConnection) => connection.is_active)
                .map((connection: LLMConnection) => ({
                  value: connection.model_name,
                  label: `${connection.model_name} (${connection.provider})`
                }));
              setAvailableModels(modelOptions);
              return;
            }
          } catch (parseError) {
            console.warn('Failed to parse cached LLM connections:', parseError);
          }
        }
        
        // Fallback to API call if no valid cache
        const response = await getLLMDetails();
        if (response.status === 'success' && Array.isArray(response.data)) {
          const modelOptions = response.data
            .filter((connection: LLMConnection) => connection.is_active)
            .map((connection: LLMConnection) => ({
              value: connection.model_name,
              label: `${connection.model_name} (${connection.provider})`
            }));
          setAvailableModels(modelOptions);
        } else {
          console.error('Invalid response format:', response);
          setAvailableModels([]);
        }
      } catch (error) {
        console.error('Failed to fetch models:', error);
        // Fallback to default models if API fails
        setAvailableModels([
          { value: 'gpt-4o', label: 'GPT-4o' },
        ]);
      } finally {
        setModelsLoading(false);
      }
    };

    fetchModels();
  }, []);


  return (
    <div className="w-full h-full flex flex-col">
      <div className="flex-1 overflow-hidden">
        <Tabs defaultValue="config" className="h-full flex flex-col">
          <TabsList className="grid w-full grid-cols-3 flex-shrink-0 mx-4 mt-2" style={{ width: 'calc(100% - 2rem)' }}>
            <TabsTrigger value="config">Configuration</TabsTrigger>
            <TabsTrigger value="tools">Tools</TabsTrigger>
            <TabsTrigger value="io">Input/Output</TabsTrigger>
          </TabsList>

          <div className="flex-1 overflow-y-auto mt-4 px-4 pb-2">
            <TabsContent value="config" className="space-y-4 m-0 data-[state=active]:mt-0">
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <Label htmlFor="supervisor-name">Supervisor Name</Label>
                  <Input
                    id="supervisor-name"
                    value={editedData.name}
                    onChange={(e) => setEditedData(prev => ({ ...prev, name: e.target.value }))}
                    placeholder="Enter supervisor name"
                  />
                </div>
                
                <div>
                  <Label htmlFor="supervisor-model">Model</Label>
                  <Select
                    value={editedData.model}
                    onValueChange={(value) => setEditedData(prev => ({ ...prev, model: value }))}
                  >
                    <SelectTrigger id="supervisor-model">
                      <SelectValue placeholder="Select model" />
                    </SelectTrigger>
                    <SelectContent>
                      {modelsLoading ? (
                        <SelectItem value="loading" disabled>
                          Loading models...
                        </SelectItem>
                      ) : availableModels.length > 0 ? (
                        availableModels.map((model) => (
                          <SelectItem key={model.value} value={model.value}>
                            {model.label}
                          </SelectItem>
                        ))
                      ) : (
                        <SelectItem value="no-models" disabled>
                          No models available
                        </SelectItem>
                      )}
                    </SelectContent>
                  </Select>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <Label htmlFor="supervisor-temperature">Temperature</Label>
                  <Input
                    id="supervisor-temperature"
                    type="number"
                    min="0"
                    max="2"
                    step="0.1"
                    value={editedData.temperature}
                    onChange={(e) => setEditedData(prev => ({ ...prev, temperature: parseFloat(e.target.value) }))}
                  />
                </div>
                
                <div>
                  <Label htmlFor="supervisor-tokens">Max Tokens</Label>
                  <Input
                    id="supervisor-tokens"
                    type="number"
                    value={editedData.tokens}
                    onChange={(e) => setEditedData(prev => ({ ...prev, tokens: parseInt(e.target.value) }))}
                    placeholder="Enter max tokens"
                  />
                </div>
              </div>

              <div>
                <Label htmlFor="supervisor-description">Description</Label>
                <Textarea
                  id="supervisor-description"
                  value={editedData.description}
                  onChange={(e) => setEditedData(prev => ({ ...prev, description: e.target.value }))}
                  placeholder="Enter supervisor description"
                  className="mt-1"
                  rows={2}
                />
              </div>

              <div>
                <Label htmlFor="supervisor-prompt">System Prompt</Label>
                <Textarea
                  id="supervisor-prompt"
                  value={editedData.system_prompt}
                  onChange={(e) => setEditedData(prev => ({ ...prev, system_prompt: e.target.value }))}
                  placeholder="Enter system prompt for the supervisor"
                  className="mt-1"
                  rows={4}
                />
              </div>

              {/* Rules Section */}
              <div>
                <div className="flex items-center justify-between mb-2">
                  <Label>Rules</Label>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => setEditedData(prev => ({
                      ...prev,
                      rules: [...prev.rules, { name: "", condition: "", action: "" }]
                    }))}
                  >
                    <Plus className="h-4 w-4 mr-1" />
                    Add Rule
                  </Button>
                </div>
                {editedData.rules.map((rule: any, index: number) => (
                  <div key={index} className="border rounded-lg p-3 space-y-3 mb-3">
                    <div className="flex justify-between items-start">
                      <div className="grid grid-cols-3 gap-3 flex-1">
                        <Input
                          placeholder="Rule name"
                          value={rule.name}
                          onChange={(e) => {
                            const newRules = [...editedData.rules];
                            newRules[index].name = e.target.value;
                            setEditedData(prev => ({ ...prev, rules: newRules }));
                          }}
                        />
                        <Input
                          placeholder="Condition"
                          value={rule.condition}
                          onChange={(e) => {
                            const newRules = [...editedData.rules];
                            newRules[index].condition = e.target.value;
                            setEditedData(prev => ({ ...prev, rules: newRules }));
                          }}
                        />
                        <Input
                          placeholder="Action"
                          value={rule.action}
                          onChange={(e) => {
                            const newRules = [...editedData.rules];
                            newRules[index].action = e.target.value;
                            setEditedData(prev => ({ ...prev, rules: newRules }));
                          }}
                        />
                      </div>
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        onClick={() => {
                          const newRules = editedData.rules.filter((_: any, i: number) => i !== index);
                          setEditedData(prev => ({ ...prev, rules: newRules }));
                        }}
                      >
                        <Trash2 className="h-4 w-4" />
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            </TabsContent>

            <TabsContent value="tools" className="space-y-4 m-0 data-[state=active]:mt-0">
              {/* Regular Tools Section */}
              <div>
                <Label>Configured Tools ({editedData.tools.length})</Label>
                {editedData.tools.length > 0 ? (
                  <div className="flex flex-wrap gap-2 mt-2 p-3 border rounded-md bg-muted/50">
                    {editedData.tools.map((toolName: string) => (
                      <Badge key={toolName} variant="secondary" className="text-sm">
                        {toolName}
                      </Badge>
                    ))}
                  </div>
                ) : (
                  <div className="mt-2 p-3 border rounded-md bg-muted/50 text-center">
                    <span className="text-sm text-muted-foreground">No tools configured</span>
                  </div>
                )}
              </div>

              {/* MCP Tools Section */}
              <div>
                <Label>Configured MCP Tools ({editedData.mcp_tools.length})</Label>
                {editedData.mcp_tools.length > 0 ? (
                  <div className="space-y-2">
                    <div className="flex flex-wrap gap-2 mt-2 p-3 border rounded-md bg-muted/50">
                      {editedData.mcp_tools.map((toolName: string) => (
                        <Badge key={toolName} variant="outline" className="text-sm bg-blue-50 border-blue-200">
                          {toolName}
                        </Badge>
                      ))}
                    </div>
                    {/* <div className="text-xs text-muted-foreground px-1">
                      <strong>Status:</strong> MCP Tools are {editedData.use_mcp_tools ? 'enabled' : 'disabled'}
                    </div> */}
                  </div>
                ) : (
                  <div className="mt-2 p-3 border rounded-md bg-muted/50 text-center">
                    <span className="text-sm text-muted-foreground">No MCP tools configured</span>
                    {/* <div className="text-xs text-muted-foreground mt-1">
                      <strong>Status:</strong> MCP Tools are {editedData.use_mcp_tools ? 'enabled' : 'disabled'}
                    </div> */}
                  </div>
                )}
              </div>

              {/* Available Tools Reference */}
              <div className="border-t pt-4">
                <Label className="text-sm text-muted-foreground">Available Tools Reference</Label>
                <div className="grid grid-cols-1 gap-2 mt-2 max-h-48 overflow-y-auto">
                  <div className="text-xs text-muted-foreground mb-2 px-1">
                    Regular Tools ({availableTools.length} available)
                  </div>
                  {toolsLoading ? (
                    <div className="flex items-center justify-center p-4">
                      <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-primary"></div>
                      <span className="ml-2 text-sm">Loading tools...</span>
                    </div>
                  ) : (
                    <div className="space-y-1">
                      {availableTools.map((tool: any) => (
                        <div key={tool.name} className={`p-2 rounded-md border-l-2 ${editedData.tools.includes(tool.name) ? 'border-l-green-500 bg-green-50' : 'border-l-gray-300 bg-gray-50'}`}>
                          <div className="flex items-center justify-between">
                            <div className="font-medium text-sm">{tool.name}</div>
                            {editedData.tools.includes(tool.name) && (
                              <Badge variant="secondary" className="text-xs">In Use</Badge>
                            )}
                          </div>
                          <div className="text-xs text-muted-foreground mt-1">{tool.description}</div>
                        </div>
                      ))}
                    </div>
                  )}
                  
                  <div className="text-xs text-muted-foreground mb-2 px-1 pt-3 border-t">
                    MCP Tools ({availableMCPTools.length} available)
                  </div>
                  {mcpToolsLoading ? (
                    <div className="flex items-center justify-center p-4">
                      <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-primary"></div>
                      <span className="ml-2 text-sm">Loading MCP tools...</span>
                    </div>
                  ) : (
                    <div className="space-y-1">
                      {availableMCPTools.map((tool: MCPTool) => (
                        <div key={tool.name} className={`p-2 rounded-md border-l-2 ${editedData.mcp_tools.includes(tool.name) ? 'border-l-blue-500 bg-blue-50' : 'border-l-gray-300 bg-gray-50'}`}>
                          <div className="flex items-center justify-between">
                            <div className="font-medium text-sm">{tool.name}</div>
                            {editedData.mcp_tools.includes(tool.name) && (
                              <Badge variant="outline" className="text-xs bg-blue-50 border-blue-200">In Use</Badge>
                            )}
                          </div>
                          <div className="text-xs text-muted-foreground mt-1">{tool.description}</div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </TabsContent>

            <TabsContent value="io" className="space-y-4 m-0 data-[state=active]:mt-0">
              {/* Input Variables Section */}
              <div>
                <div className="flex items-center justify-between mb-2">
                  <Label>Input Variables</Label>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => setEditedData(prev => ({
                      ...prev,
                      input_variables: [...prev.input_variables, { name: "", type: "str", input: "" }]
                    }))}
                  >
                    <Plus className="h-4 w-4 mr-1" />
                    Add Variable
                  </Button>
                </div>
                {editedData.input_variables.map((variable: any, index: number) => (
                  <div key={index} className="border rounded-lg p-3 space-y-2 mb-3">
                    <div className="flex gap-3 items-start">
                      <div className="flex-1">
                        <Input
                          placeholder="Variable name"
                          value={variable.name}
                          onChange={(e) => {
                            const newVariables = [...editedData.input_variables];
                            newVariables[index].name = e.target.value;
                            setEditedData(prev => ({ ...prev, input_variables: newVariables }));
                          }}
                        />
                      </div>
                      <div className="w-32">
                        <Select
                          value={variable.type}
                          onValueChange={(value) => {
                            const newVariables = [...editedData.input_variables];
                            newVariables[index].type = value;
                            setEditedData(prev => ({ ...prev, input_variables: newVariables }));
                          }}
                        >
                          <SelectTrigger>
                            <SelectValue />
                          </SelectTrigger>
                          <SelectContent>
                            <SelectItem value="str">String</SelectItem>
                            <SelectItem value="int">Integer</SelectItem>
                            <SelectItem value="float">Float</SelectItem>
                            <SelectItem value="bool">Boolean</SelectItem>
                          </SelectContent>
                        </Select>
                      </div>
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        onClick={() => {
                          const newVariables = editedData.input_variables.filter((_: any, i: number) => i !== index);
                          setEditedData(prev => ({ ...prev, input_variables: newVariables }));
                        }}
                      >
                        <Trash2 className="h-4 w-4" />
                      </Button>
                    </div>
                    <Textarea
                      placeholder="Variable input/description"
                      value={variable.input}
                      onChange={(e) => {
                        const newVariables = [...editedData.input_variables];
                        newVariables[index].input = e.target.value;
                        setEditedData(prev => ({ ...prev, input_variables: newVariables }));
                      }}
                      rows={2}
                    />
                  </div>
                ))}
              </div>

              {/* Output Types Section */}
              <div>
                <div className="flex items-center justify-between mb-2">
                  <Label>Output Types</Label>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => setEditedData(prev => ({
                      ...prev,
                      outputType: [...prev.outputType, { name: "", type: "", sample: "" }]
                    }))}
                  >
                    <Plus className="h-4 w-4 mr-1" />
                    Add Output
                  </Button>
                </div>
                {editedData.outputType.map((output: any, index: number) => (
                  <div key={index} className="border rounded-lg p-3 space-y-2 mb-3">
                    <div className="flex gap-3 items-start">
                      <div className="flex-1">
                        <Input
                          placeholder="Output name"
                          value={output.name}
                          onChange={(e) => {
                            const newOutputs = [...editedData.outputType];
                            newOutputs[index].name = e.target.value;
                            setEditedData(prev => ({ ...prev, outputType: newOutputs }));
                          }}
                        />
                      </div>
                      <div className="w-32">
                        <Input
                          placeholder="Type"
                          value={output.type}
                          onChange={(e) => {
                            const newOutputs = [...editedData.outputType];
                            newOutputs[index].type = e.target.value;
                            setEditedData(prev => ({ ...prev, outputType: newOutputs }));
                          }}
                        />
                      </div>
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        onClick={() => {
                          const newOutputs = editedData.outputType.filter((_: any, i: number) => i !== index);
                          setEditedData(prev => ({ ...prev, outputType: newOutputs }));
                        }}
                      >
                        <Trash2 className="h-4 w-4" />
                      </Button>
                    </div>
                    <Textarea
                      placeholder="Sample/description"
                      value={output.sample}
                      onChange={(e) => {
                        const newOutputs = [...editedData.outputType];
                        newOutputs[index].sample = e.target.value;
                        setEditedData(prev => ({ ...prev, outputType: newOutputs }));
                      }}
                      rows={2}
                    />
                  </div>
                ))}
              </div>
            </TabsContent>
          </div>
        </Tabs>
      </div>
    </div>
  );
};

export default SupervisorNode;