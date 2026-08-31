import React, { useState, useEffect } from "react";
import { Handle, Position } from "@xyflow/react";
import { Settings, User, Edit3, Plus, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Badge } from "@/components/ui/badge";
import { getToolsList, getMCPTools } from "@/app/services/getToolsList";
import { getLLMDetails } from "@/app/services/profile";

interface MCPTool {
  name: string;
  description: string;
}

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

interface LLMConnection {
  id: number;
  name: string;
  provider: string;
  model_name: string;
  is_active: boolean;
  description: string;
}

interface WorkerNodeProps {
  data: any;
  onUpdateConfig: (config: any) => void;
}

const WorkerNode: React.FC<WorkerNodeProps> = ({ data, onUpdateConfig }) => {
  const [isEditOpen, setIsEditOpen] = useState(false);
  const [availableTools, setAvailableTools] = useState<Tool[]>([]);
  const [toolsLoading, setToolsLoading] = useState(false);
  const [availableMCPTools, setAvailableMCPTools] = useState<MCPTool[]>([]);
  const [mcpToolsLoading, setMCPToolsLoading] = useState(false);
  const [availableModels, setAvailableModels] = useState<{value: string, label: string}[]>([]);
  const [modelsLoading, setModelsLoading] = useState(true);
  const [editedData, setEditedData] = useState({
    name: data.name || "",
    description: data.description || "",
    model: data.model?.input || "",
    temperature: data.temperature || 0.7,
    tokens: data.tokens || 4000,
    system_prompt: data.system_prompt || "",
    tools: data.tools || [],
    use_mcp_tools: data.use_mcp_tools || false,
    mcp_tools: data.mcp_tools || [],
    input_variables: data.input_variables || [],
    outputType: data.outputType || [],
    rules: data.rules || []
  });

  // Fetch available tools when dialog opens
  useEffect(() => {
    if (isEditOpen && !toolsLoading && availableTools.length === 0) {
      const fetchTools = async () => {
        try {
          setToolsLoading(true);
          const tools = await getToolsList();
          setAvailableTools(tools);
        } catch (error) {
          console.error('Error fetching tools:', error);
        } finally {
          setToolsLoading(false);
        }
      };
      fetchTools();
    }
  }, [isEditOpen, toolsLoading, availableTools.length]);

  // Fetch MCP tools when dialog opens
  useEffect(() => {
    if (isEditOpen && !mcpToolsLoading && availableMCPTools.length === 0) {
      const fetchMCPTools = async () => {
        try {
          setMCPToolsLoading(true);
          const mcpTools = await getMCPTools();
          setAvailableMCPTools(mcpTools);
        } catch (error) {
          console.error('Error fetching MCP tools:', error);
        } finally {
          setMCPToolsLoading(false);
        }
      };
      fetchMCPTools();
    }
  }, [isEditOpen, mcpToolsLoading, availableMCPTools.length]);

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

  const handleSave = () => {
    onUpdateConfig({
      ...data,
      name: editedData.name,
      description: editedData.description,
      model: { input: editedData.model },
      temperature: editedData.temperature,
      tokens: editedData.tokens,
      system_prompt: editedData.system_prompt,
      tools: editedData.tools,
      use_mcp_tools: editedData.use_mcp_tools,
      mcp_tools: editedData.mcp_tools,
      input_variables: editedData.input_variables,
      outputType: editedData.outputType,
      rules: editedData.rules
    });
    setIsEditOpen(false);
  };

  const handleCancel = () => {
    setEditedData({
      name: data.name || "",
      description: data.description || "",
      model: data.model?.input || "",
      temperature: data.temperature || 0.7,
      tokens: data.tokens || 4000,
      system_prompt: data.system_prompt || "",
      tools: data.tools || [],
      use_mcp_tools: data.use_mcp_tools || false,
      mcp_tools: data.mcp_tools || [],
      input_variables: data.input_variables || [],
      outputType: data.outputType || [],
      rules: data.rules || []
    });
    setIsEditOpen(false);
  };

  

  const addInputVariable = () => {
    const newVar = { name: '', input: '' };
    setEditedData(prev => ({ ...prev, input_variables: [...prev.input_variables, newVar] }));
  };

  const updateInputVariable = (index: number, field: string, value: string) => {
    const updated = [...editedData.input_variables];
    updated[index] = { ...updated[index], [field]: value };
    setEditedData(prev => ({ ...prev, input_variables: updated }));
  };

  const removeInputVariable = (index: number) => {
    setEditedData(prev => ({ 
      ...prev, 
      input_variables: prev.input_variables.filter((_:any, i:number) => i !== index) 
    }));
  };

  const addOutputType = () => {
    const newOutput = { outputKey: '', outputKeyType: 'str', outputDescription: '' };
    setEditedData(prev => ({ ...prev, outputType: [...prev.outputType, newOutput] }));
  };

  const updateOutputType = (index: number, field: string, value: string) => {
    const updated = [...editedData.outputType];
    updated[index] = { ...updated[index], [field]: value };
    setEditedData(prev => ({ ...prev, outputType: updated }));
  };

  const removeOutputType = (index: number) => {
    setEditedData(prev => ({ 
      ...prev, 
      outputType: prev.outputType.filter((_:any, i:number) => i !== index) 
    }));
  };

  const addRule = () => {
    const newRule = { rulename: '', ruleDescription: '' };
    setEditedData(prev => ({ ...prev, rules: [...prev.rules, newRule] }));
  };

  const updateRule = (index: number, field: string, value: string) => {
    const updated = [...editedData.rules];
    updated[index] = { ...updated[index], [field]: value };
    setEditedData(prev => ({ ...prev, rules: updated }));
  };

  const removeRule = (index: number) => {
    setEditedData(prev => ({ 
      ...prev, 
      rules: prev.rules.filter((_:any, i:number) => i !== index) 
    }));
  };

  return (
    <div style={{
      background: '#f8fafc',
      border: '1px solid #cbd5e1',
      borderRadius: '8px',
      padding: '8px',
      width: '180px',
      height: '60px',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'space-between',
      fontSize: '12px'
    }}>
      <Handle
        type="target"
        position={Position.Top}
        style={{
          width: 8,
          height: 8,
          background: "#94a3b8",
          top: -4
        }}
      />
      
      <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flex: 1, minWidth: 0 }}>
        <div style={{
          background: '#e2e8f0',
          height: '20px',
          width: '20px',
          borderRadius: '50%',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          flexShrink: 0
        }}>
          <User style={{ height: '12px', width: '12px', color: '#64748b' }} />
        </div>
        <div style={{ minWidth: 0, flex: 1 }}>
          <div style={{ 
            fontWeight: 500, 
            color: '#1e293b',
            whiteSpace: 'nowrap',
            overflow: 'hidden',
            textOverflow: 'ellipsis'
          }}>
            {data.name || `Worker ${(data.workerIndex || 0) + 1}`}
          </div>
          <div style={{ fontSize: '10px', color: '#64748b' }}>Worker</div>
        </div>
      </div>
      
      <button 
        onClick={() => setIsEditOpen(true)}
        style={{
          background: 'transparent',
          border: 'none',
          padding: '4px',
          cursor: 'pointer',
          borderRadius: '4px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center'
        }}
      >
        <Edit3 style={{ height: '12px', width: '12px' }} />
      </button>

      {isEditOpen && (
        <Dialog open={isEditOpen} onOpenChange={setIsEditOpen}>
          <DialogContent className="max-w-5xl max-h-[85vh] flex flex-col">
            <DialogHeader className="flex-shrink-0">
              <DialogTitle className="flex items-center gap-2">
                <Settings className="h-5 w-5" />
                Edit Worker Configuration
              </DialogTitle>
            </DialogHeader>
            
            <div className="flex-1 overflow-auto">
              <Tabs defaultValue="config" className="h-full flex flex-col">
                <TabsList className="grid w-full grid-cols-3 flex-shrink-0">
                  <TabsTrigger value="config">Configuration</TabsTrigger>
                  <TabsTrigger value="tools">Tools</TabsTrigger>
                  <TabsTrigger value="io">Input/Output</TabsTrigger>
                </TabsList>

                <div className="flex-1 overflow-y-auto mt-4">
                  <TabsContent value="config" className="space-y-4 m-0 data-[state=active]:mt-0">
                    <div className="grid grid-cols-2 gap-4">
                      <div>
                        <Label htmlFor="worker-name">Worker Name</Label>
                        <Input
                          id="worker-name"
                          value={editedData.name}
                          onChange={(e) => setEditedData(prev => ({ ...prev, name: e.target.value }))}
                          placeholder="Enter worker name"
                        />
                      </div>
                  
                  <div>
                    <Label htmlFor="worker-model">Model</Label>
                    <Select
                      value={editedData.model}
                      onValueChange={(value) => setEditedData(prev => ({ ...prev, model: value }))}
                    >
                      <SelectTrigger>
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
                
                <div>
                  <Label htmlFor="worker-description">Description</Label>
                  <Input
                    id="worker-description"
                    value={editedData.description}
                    onChange={(e) => setEditedData(prev => ({ ...prev, description: e.target.value }))}
                    placeholder="Brief description of worker's role"
                  />
                </div>
                
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <Label htmlFor="worker-temperature">Temperature</Label>
                    <Input
                      id="worker-temperature"
                      type="number"
                      min="0"
                      max="2"
                      step="0.1"
                      value={editedData.temperature}
                      onChange={(e) => setEditedData(prev => ({ ...prev, temperature: parseFloat(e.target.value) }))}
                    />
                  </div>
                  
                  <div>
                    <Label htmlFor="worker-tokens">Max Tokens</Label>
                    <Input
                      id="worker-tokens"
                      type="number"
                      min="1"
                      max="8000"
                      value={editedData.tokens}
                      onChange={(e) => setEditedData(prev => ({ ...prev, tokens: parseInt(e.target.value) }))}
                    />
                  </div>
                </div>
                
                <div>
                  <Label htmlFor="worker-system-prompt">System Prompt</Label>
                  <Textarea
                    id="worker-system-prompt"
                    value={editedData.system_prompt}
                    onChange={(e) => setEditedData(prev => ({ ...prev, system_prompt: e.target.value }))}
                    placeholder="Define the worker's role, capabilities, and behavior..."
                    rows={6}
                  />
                </div>
                
                {/* Rules Section */}
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <Label className="font-semibold text-sm">Worker Rules:</Label>
                    <Button size="sm" variant="outline" onClick={addRule}>
                      <Plus size={14} className="mr-1" />
                      Add Rule
                    </Button>
                  </div>
                  
                  {editedData.rules.length === 0 ? (
                    <p className="text-sm text-muted-foreground italic">No rules defined</p>
                  ) : (
                    <div className="space-y-3">
                      {editedData.rules.map((rule: any, index: number) => (
                        <div key={index} className="p-3 border rounded-lg space-y-2">
                          <div className="flex items-center gap-2">
                            <Input
                              placeholder="Rule name"
                              value={rule.rulename}
                              onChange={(e) => updateRule(index, 'rulename', e.target.value)}
                              className="flex-1"
                            />
                            <Button size="sm" variant="ghost" onClick={() => removeRule(index)}>
                              <Trash2 size={14} />
                            </Button>
                          </div>
                          <Textarea
                            placeholder="Rule description"
                            value={rule.ruleDescription}
                            onChange={(e) => updateRule(index, 'ruleDescription', e.target.value)}
                            rows={2}
                          />
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </TabsContent>

              <TabsContent value="tools" className="space-y-4 m-0 data-[state=active]:mt-0">
                {/* Regular Tools Section */}
                <div>
                  <Label>Configured Tools ({(editedData.tools || []).length})</Label>
                  {(editedData.tools || []).length > 0 ? (
                    <div className="flex flex-wrap gap-2 mt-2 p-3 border rounded-md bg-muted/50">
                      {(editedData.tools || []).map((toolName: string) => (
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
                  <Label>Configured MCP Tools ({(editedData.mcp_tools || []).length})</Label>
                  {(editedData.mcp_tools || []).length > 0 ? (
                    <div className="space-y-2">
                      <div className="flex flex-wrap gap-2 mt-2 p-3 border rounded-md bg-muted/50">
                        {(editedData.mcp_tools || []).map((toolName: string) => (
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
                          <div key={tool.name} className={`p-2 rounded-md border-l-2 ${(editedData.tools || []).includes(tool.name) ? 'border-l-green-500 bg-green-50' : 'border-l-gray-300 bg-gray-50'}`}>
                            <div className="flex items-center justify-between">
                              <div className="font-medium text-sm">{tool.name}</div>
                              {(editedData.tools || []).includes(tool.name) && (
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
                          <div key={tool.name} className={`p-2 rounded-md border-l-2 ${(editedData.mcp_tools || []).includes(tool.name) ? 'border-l-blue-500 bg-blue-50' : 'border-l-gray-300 bg-gray-50'}`}>
                            <div className="flex items-center justify-between">
                              <div className="font-medium text-sm">{tool.name}</div>
                              {(editedData.mcp_tools || []).includes(tool.name) && (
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
                {/* Input Variables */}
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <Label className="font-semibold text-sm">Input Variables:</Label>
                    <Button size="sm" variant="outline" onClick={addInputVariable}>
                      <Plus size={14} className="mr-1" />
                      Add Input
                    </Button>
                  </div>
                  
                  {editedData.input_variables.length === 0 ? (
                    <p className="text-sm text-muted-foreground italic">No input variables defined</p>
                  ) : (
                    <div className="space-y-2">
                      {editedData.input_variables.map((inputVar: any, index: number) => (
                        <div key={index} className="p-3 border rounded-lg">
                          <div className="flex items-center gap-2">
                            <div className="flex-1 grid grid-cols-2 gap-2">
                              <Input
                                placeholder="Variable name"
                                value={inputVar.name}
                                onChange={(e) => updateInputVariable(index, 'name', e.target.value)}
                              />
                              <Input
                                placeholder="Default value"
                                value={inputVar.input}
                                onChange={(e) => updateInputVariable(index, 'input', e.target.value)}
                              />
                            </div>
                            <Button size="sm" variant="ghost" onClick={() => removeInputVariable(index)}>
                              <Trash2 size={14} />
                            </Button>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Output Types */}
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <Label className="font-semibold text-sm">Output Configuration:</Label>
                    <Button size="sm" variant="outline" onClick={addOutputType}>
                      <Plus size={14} className="mr-1" />
                      Add Output
                    </Button>
                  </div>
                  
                  {editedData.outputType.length === 0 ? (
                    <p className="text-sm text-muted-foreground italic">No output types defined</p>
                  ) : (
                    <div className="space-y-2">
                      {editedData.outputType.map((output: any, index: number) => (
                        <div key={index} className="p-3 border rounded-lg space-y-2">
                          <div className="flex items-start gap-2">
                            <div className="flex-1 space-y-2">
                              <div className="grid grid-cols-2 gap-2">
                                <Input
                                  placeholder="Output key"
                                  value={output.outputKey}
                                  onChange={(e) => updateOutputType(index, 'outputKey', e.target.value)}
                                />
                                <Select
                                  value={output.outputKeyType}
                                  onValueChange={(value) => updateOutputType(index, 'outputKeyType', value)}
                                >
                                  <SelectTrigger>
                                    <SelectValue />
                                  </SelectTrigger>
                                  <SelectContent>
                                    <SelectItem value="str">String</SelectItem>
                                    <SelectItem value="int">Integer</SelectItem>
                                    <SelectItem value="float">Float</SelectItem>
                                    <SelectItem value="bool">Boolean</SelectItem>
                                    <SelectItem value="list">List</SelectItem>
                                    <SelectItem value="dict">Dictionary</SelectItem>
                                  </SelectContent>
                                </Select>
                              </div>
                              <Textarea
                                placeholder="Output description"
                                value={output.outputDescription}
                                onChange={(e) => updateOutputType(index, 'outputDescription', e.target.value)}
                                rows={2}
                              />
                            </div>
                            <Button size="sm" variant="ghost" onClick={() => removeOutputType(index)}>
                              <Trash2 size={14} />
                            </Button>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </TabsContent>
                </div>
              </Tabs>
            </div>
            
            <div className="flex justify-end gap-3 pt-4 border-t flex-shrink-0">
              <Button variant="outline" onClick={handleCancel}>
                Cancel
              </Button>
              <Button onClick={handleSave}>
                Save Changes
              </Button>
            </div>
          </DialogContent>
        </Dialog>
      )}
    </div>
  );
};

export default WorkerNode;