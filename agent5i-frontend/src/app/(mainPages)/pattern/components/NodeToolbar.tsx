'use client';

import React, { useState, useEffect } from 'react';
import { Node } from '@xyflow/react';
import Image from 'next/image';
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { ScrollArea } from '@/components/ui/scroll-area';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Checkbox } from '@/components/ui/checkbox';
import { Separator } from '@/components/ui/separator';
import { Plus, Trash2, Crown, User } from 'lucide-react';
import { SupervisorConfig, WorkerConfig, Rule } from '../types';
import { getToolsList, getMCPTools } from '@/app/services/getToolsList';
import { getLLMDetails } from '@/app/services/profile';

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

interface LLMConnection {
  id: number;
  name: string;
  provider: string;
  model_name: string;
  is_active: boolean;
  description: string;
}

interface NodeToolbarProps {
  node: Node | null;
  nodes: Node[];
  onClose: () => void;
  onUpdateNode: (nodeId: string, data: any) => void;
  onDeleteNode?: (nodeId: string) => void;
  isVisible: boolean;
}

const NodeToolbar = ({ node, nodes, onClose, onUpdateNode, onDeleteNode, isVisible }: NodeToolbarProps) => {
  const [activeTab, setActiveTab] = useState('config');
  const [availableTools, setAvailableTools] = useState<Tool[]>([]);
  const [toolsLoading, setToolsLoading] = useState(true);
  const [availableMCPTools, setAvailableMCPTools] = useState<MCPTool[]>([]);
  const [mcpToolsLoading, setMCPToolsLoading] = useState(true);
  const [availableModels, setAvailableModels] = useState<{value: string, label: string}[]>([]);
  const [modelsLoading, setModelsLoading] = useState(true);

  // Fetch available tools when component mounts
  useEffect(() => {
    const fetchTools = async () => {
      try {
        setToolsLoading(true);
        // const tools = await getTools();
        const tools = await getToolsList();
        setAvailableTools(tools);
      } catch (error) {
        console.error('Error fetching tools:', error);
      } finally {
        setToolsLoading(false);
      }
    };

    fetchTools();
  }, []);

  // Fetch available MCP tools when component mounts
  useEffect(() => {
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
  }, []);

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
          { value: 'gpt-4', label: 'GPT-4' },
          { value: 'gpt-3.5-turbo', label: 'GPT-3.5 Turbo' }
        ]);
      } finally {
        setModelsLoading(false);
      }
    };

    fetchModels();
  }, []);

  if (!node) return null;

  // Get the current node data from the nodes array to ensure we have the latest data
  const currentNode = nodes.find(n => n.id === node.id) || node;

  // Handle pattern vs regular node data structure
  const isPatternNode = currentNode.data?.agent_type === "custom-supervisor";
  const isSequentialPattern = currentNode.data?.agent_type === "custom-sequential" || currentNode.type === 'custom';
  const isWorker = currentNode.type === 'worker' || currentNode.data?.isWorkerNode;

  let config: SupervisorConfig | WorkerConfig;
  let agentName: string;

  if (isPatternNode) {
    // Pattern supervisor node - use supervisor_config
    config = currentNode.data.supervisor_config as SupervisorConfig;
    agentName = (typeof currentNode.data.name === 'string' ? currentNode.data.name : '') || 'Supervisor Agent';
  } else if (isSequentialPattern) {
    // Sequential pattern node - extract from direct data or nodes_config
    const nodeIndex = typeof currentNode.data?.step === 'number' ? currentNode.data.step - 1 : 0;
    const nodesConfig = Array.isArray(currentNode.data?.nodes_config) ? currentNode.data.nodes_config : [];
    const nodeConfig = nodesConfig[nodeIndex];
    
    if (nodeConfig) {
      config = nodeConfig as WorkerConfig;
      agentName = nodeConfig.name || 'Sequential Agent';
    } else {
      // Fallback to direct data access
      config = {
        name: (typeof currentNode.data?.name === 'string' ? currentNode.data.name : '') || '',
        description: (typeof currentNode.data?.description === 'string' ? currentNode.data.description : '') || '',
        system_prompt: (typeof currentNode.data?.system_prompt === 'string' ? currentNode.data.system_prompt : '') || '',
        model: currentNode.data?.model || { input: 'gpt-4o' },
        temperature: currentNode.data?.temperature || 0.7,
        tokens: currentNode.data?.tokens || 2000,
        tools: currentNode.data?.tools || [],
        rules: currentNode.data?.rules || [],
        input_variables: currentNode.data?.input_variables || [],
        outputType: currentNode.data?.outputType || []
      } as WorkerConfig;
      agentName = (typeof currentNode.data?.name === 'string' ? currentNode.data.name : '') || 'Sequential Agent';
    }
  } else if (isWorker && currentNode.data?.isWorkerNode) {
    // Pattern worker node - data is directly the worker config
    config = {
      name: currentNode.data.name,
      description: currentNode.data.description,
      system_prompt: currentNode.data.system_prompt,
      model: currentNode.data.model,
      temperature: currentNode.data.temperature,
      tokens: currentNode.data.tokens,
      tools: currentNode.data.tools,
      rules: currentNode.data.rules,
      input_variables: currentNode.data.input_variables,
      outputType: currentNode.data.outputType
    } as WorkerConfig;
    agentName = (typeof currentNode.data.name === 'string' ? currentNode.data.name : '') || 'Worker Agent';
  } else {
    // Regular recipe node - use existing config structure
    config = currentNode.data.config as SupervisorConfig | WorkerConfig;
    agentName = isWorker 
      ? ((config as WorkerConfig).name || 'Worker Agent')
      : (typeof currentNode.data.name === 'string' ? currentNode.data.name : 'Supervisor Agent');
  }

  const updateConfig = (updates: Partial<SupervisorConfig | WorkerConfig>) => {
    const newConfig = { ...config, ...updates };

    if (isPatternNode) {
      // Pattern supervisor node - update supervisor_config
      onUpdateNode(currentNode.id, { supervisor_config: newConfig });
    } else if (isSequentialPattern) {
      // Sequential pattern node - update nodes_config and direct data
      const nodeIndex = typeof currentNode.data?.step === 'number' ? currentNode.data.step - 1 : 0;
      const existingNodesConfig = Array.isArray(currentNode.data?.nodes_config) ? currentNode.data.nodes_config : [];
      const updatedNodesConfig = [...existingNodesConfig];
      
      if (updatedNodesConfig[nodeIndex]) {
        updatedNodesConfig[nodeIndex] = { ...updatedNodesConfig[nodeIndex], ...updates };
      }
      
      // Also update direct properties for immediate UI feedback
      const updatedData = { 
        ...currentNode.data, 
        ...updates,
        nodes_config: updatedNodesConfig
      };
      
      onUpdateNode(currentNode.id, updatedData);
    } else if (isWorker && currentNode.data?.isWorkerNode) {
      // Pattern worker node - update the worker data directly
      const updatedData = { ...currentNode.data, ...updates };
      onUpdateNode(currentNode.id, updatedData);
    } else {
      // Regular recipe node - use existing config structure
      onUpdateNode(currentNode.id, { config: newConfig });
    }
  };

  const addRule = () => {
    const newRule: Rule = { rulename: '', ruleDescription: '' };
    const updatedRules = [...(config.rules || []), newRule];
    updateConfig({ rules: updatedRules });
  };

  const updateRule = (index: number, field: keyof Rule, value: string) => {
    const updatedRules = [...(config.rules || [])];
    updatedRules[index] = { ...updatedRules[index], [field]: value };
    updateConfig({ rules: updatedRules });
  };

  const removeRule = (index: number) => {
    const updatedRules = (config.rules || []).filter((_, i) => i !== index);
    updateConfig({ rules: updatedRules });
  };

  const toggleTool = (toolName: string) => {
    const currentTools = config.tools || [];
    const updatedTools = currentTools.includes(toolName)
      ? currentTools.filter((t: string) => t !== toolName)
      : [...currentTools, toolName];
    updateConfig({ tools: updatedTools });
  };

  const toggleMCPTool = (toolName: string) => {
    const currentMCPTools = (config as any).mcp_tools || [];
    const updatedMCPTools = currentMCPTools.includes(toolName)
      ? currentMCPTools.filter((t: string) => t !== toolName)
      : [...currentMCPTools, toolName];
    
    const useMCPTools = updatedMCPTools.length > 0;
    updateConfig({ 
      mcp_tools: updatedMCPTools,
      use_mcp_tools: useMCPTools 
    } as any);
  };

  return (
    <Dialog open={isVisible} onOpenChange={onClose}>
      <DialogContent className="sm:max-w-[700px] bg-popover mt-8">
        <DialogHeader>
          <div className="flex items-center gap-2">
            {isWorker ? <User size={20} className="text-green-600" /> : <Crown size={20} className="text-blue-600" />}
            <DialogTitle className="font-bold text-xl">{agentName}</DialogTitle>
          </div>
          <DialogDescription>
            <ScrollArea className="overflow-y-auto max-h-[500px]">
              <Tabs value={activeTab} onValueChange={setActiveTab} className="w-full">
                <TabsList className="grid w-full grid-cols-3">
                  <TabsTrigger value="config">Configuration</TabsTrigger>
                  <TabsTrigger value="tools">Tools</TabsTrigger>
                  <TabsTrigger value="io">Input/Output</TabsTrigger>
                </TabsList>

                <TabsContent value="config" className="space-y-4 mt-4">
                  <>
                    <div className="space-y-2">
                      <Label htmlFor="agent-name" className="font-semibold text-sm text-popover-foreground">Agent Name:</Label>
                      <Input
                        id="agent-name"
                        value={(config as WorkerConfig).name || ''}
                        onChange={(e) => updateConfig({ name: e.target.value } as Partial<WorkerConfig>)}
                        placeholder="Enter agent name"
                      />
                    </div>

                    <div className="space-y-2">
                      <Label htmlFor="agent-description" className="font-semibold text-sm text-popover-foreground">Description:</Label>
                      <Input
                        id="agent-description"
                        value={(config as WorkerConfig).description || ''}
                        onChange={(e) => updateConfig({ description: e.target.value } as Partial<WorkerConfig>)}
                        placeholder="Enter agent description"
                      />
                    </div>
                    <Separator />
                  </>


                  <div className="space-y-2">
                    <Label htmlFor="system-prompt" className="font-semibold text-sm text-popover-foreground">System Prompt:</Label>
                    <Textarea
                      id="system-prompt"
                      value={config.system_prompt || ''}
                      onChange={(e) => updateConfig({ system_prompt: e.target.value })}
                      rows={4}
                      placeholder="Enter system prompt for the agent"
                    />
                  </div>

                  <div className="grid grid-cols-2 gap-4">
                    <div className="space-y-2">
                      <Label htmlFor="model" className="font-semibold text-sm text-popover-foreground">Model:</Label>
                      <Select
                        value={config.model?.input || 'gpt-4o'}
                        onValueChange={(value) => updateConfig({ model: { input: value } })}
                      >
                        <SelectTrigger>
                          <SelectValue />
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

                    <div className="space-y-2">
                      <Label htmlFor="temperature" className="font-semibold text-sm text-popover-foreground">Temperature:</Label>
                      <Input
                        id="temperature"
                        type="number"
                        step="0.1"
                        min="0"
                        max="2"
                        value={config.temperature || 0}
                        onChange={(e) => updateConfig({ temperature: parseFloat(e.target.value) || 0 })}
                      />
                    </div>
                  </div>

                  <div className="space-y-2">
                    <Label htmlFor="tokens" className="font-semibold text-sm text-popover-foreground">Max Tokens:</Label>
                    <Input
                      id="tokens"
                      type="number"
                      min="1"
                      value={config.tokens || 2000}
                      onChange={(e) => updateConfig({ tokens: parseInt(e.target.value) || 2000 })}
                    />
                  </div>

                  <Separator />

                  {/* Rules Section */}
                  <div className="space-y-3">
                    <div className="flex items-center justify-between">
                      <Label className="font-semibold text-sm text-popover-foreground">Agent Rules:</Label>
                      <Button size="sm" variant="outline" onClick={addRule}>
                        <Plus size={14} className="mr-1" />
                        Add Rule
                      </Button>
                    </div>

                    {(config.rules || []).length === 0 ? (
                      <p className="text-sm text-muted-foreground italic">No rules defined</p>
                    ) : (
                      <div className="space-y-3">
                        {(config.rules || []).map((rule: Rule, index: number) => (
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

                <TabsContent value="tools" className="space-y-4 mt-4">
                  <div className="space-y-3">
                    <Label className="font-semibold text-sm text-popover-foreground">Available Tools:</Label>

                    {toolsLoading ? (
                      <div className="p-4 text-center text-sm text-muted-foreground">
                        Loading available tools...
                      </div>
                    ) : (
                      <div className="grid grid-cols-1 gap-3 max-h-64 overflow-y-auto border rounded-lg p-3">
                        {availableTools.map((tool) => (
                          <div key={tool.id} className="flex items-start space-x-3 p-2 border rounded-lg hover:bg-muted/50">
                            <Checkbox
                              id={tool.name}
                              checked={(config.tools || []).includes(tool.name)}
                              onCheckedChange={() => toggleTool(tool.name)}
                            />
                            <div className="flex-1 min-w-0">
                              <Label
                                htmlFor={tool.name}
                                className="text-sm font-medium cursor-pointer block"
                              >
                                {tool.name}
                              </Label>
                              {tool.description && (
                                <div className="text-xs text-muted-foreground mt-1 line-clamp-2">
                                  {tool.description}
                                </div>
                              )}
                            </div>
                            {tool.image_url && (
                              <Image
                                src={tool.image_url}
                                alt={tool.name}
                                width={32}
                                height={32}
                                className="rounded object-cover flex-shrink-0"
                                onError={(e) => {
                                  (e.target as HTMLImageElement).style.display = 'none';
                                }}
                              />
                            )}
                          </div>
                        ))}
                      </div>
                    )}

                    <div className="p-3 bg-muted rounded-lg">
                      <div className="text-sm text-foreground">
                        <strong>Selected Tools:</strong> {(config.tools || []).length} / {availableTools.length}
                      </div>
                      {(config.tools || []).length > 0 && (
                        <div className="mt-2 text-xs text-muted-foreground">
                          {(config.tools || []).join(', ')}
                        </div>
                      )}
                    </div>

                    <Separator />

                    {/* MCP Tools Section */}
                    <div className="space-y-3">
                      <Label className="font-semibold text-sm text-popover-foreground">MCP Tools:</Label>

                      {mcpToolsLoading ? (
                        <div className="p-4 text-center text-sm text-muted-foreground">
                          Loading MCP tools...
                        </div>
                      ) : (
                        <div className="grid grid-cols-1 gap-3 max-h-64 overflow-y-auto border rounded-lg p-3">
                          {availableMCPTools.map((tool) => (
                            <div key={tool.name} className="flex items-start space-x-3 p-2 border rounded-lg hover:bg-muted/50">
                              <Checkbox
                                id={`mcp-${tool.name}`}
                                checked={((config as any).mcp_tools || []).includes(tool.name)}
                                onCheckedChange={() => toggleMCPTool(tool.name)}
                              />
                              <div className="flex-1 min-w-0">
                                <Label
                                  htmlFor={`mcp-${tool.name}`}
                                  className="text-sm font-medium cursor-pointer block"
                                >
                                  {tool.name}
                                </Label>
                                {tool.description && (
                                  <div className="text-xs text-muted-foreground mt-1 line-clamp-2">
                                    {tool.description}
                                  </div>
                                )}
                              </div>
                            </div>
                          ))}
                        </div>
                      )}

                      <div className="p-3 bg-muted rounded-lg">
                        <div className="text-sm text-foreground">
                          <strong>Selected MCP Tools:</strong> {((config as any).mcp_tools || []).length} / {availableMCPTools.length}
                        </div>
                        <div className="text-xs text-muted-foreground mt-1">
                          <strong>Use MCP Tools:</strong> {((config as any).use_mcp_tools || false) ? 'Enabled' : 'Disabled'}
                        </div>
                        {((config as any).mcp_tools || []).length > 0 && (
                          <div className="mt-2 text-xs text-muted-foreground">
                            {((config as any).mcp_tools || []).join(', ')}
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                </TabsContent>

                <TabsContent value="io" className="space-y-4 mt-4">
                  <div className="space-y-6">
                    {/* Input Variables Section */}
                    <div className="space-y-3">
                      <div className="flex items-center justify-between">
                        <Label className="font-semibold text-sm text-popover-foreground">Input Variables:</Label>
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => {
                            const newInputVar = { name: '', input: '' };
                            const updatedInputs = [...(config.input_variables || []), newInputVar];
                            updateConfig({ input_variables: updatedInputs });
                          }}
                        >
                          <Plus size={14} className="mr-1" />
                          Add Input
                        </Button>
                      </div>

                      {(config.input_variables || []).length === 0 ? (
                        <p className="text-sm text-muted-foreground italic">No input variables defined</p>
                      ) : (
                        <div className="space-y-3">
                          {(config.input_variables || []).map((inputVar, index) => (
                            <div key={index} className="p-3 border rounded-lg space-y-2">
                              <div className="flex items-center gap-2">
                                <div className="flex-1 grid grid-cols-2 gap-2">
                                  <div>
                                    <Label className="text-xs text-muted-foreground">Variable Name</Label>
                                    <Input
                                      placeholder="Variable name"
                                      value={inputVar.name}
                                      onChange={(e) => {
                                        const updatedInputs = [...(config.input_variables || [])];
                                        updatedInputs[index] = { ...updatedInputs[index], name: e.target.value };
                                        updateConfig({ input_variables: updatedInputs });
                                      }}
                                    />
                                  </div>
                                  <div>
                                    <Label className="text-xs text-muted-foreground">Default Value</Label>
                                    <Input
                                      placeholder="Default value"
                                      value={inputVar.input}
                                      onChange={(e) => {
                                        const updatedInputs = [...(config.input_variables || [])];
                                        updatedInputs[index] = { ...updatedInputs[index], input: e.target.value };
                                        updateConfig({ input_variables: updatedInputs });
                                      }}
                                    />
                                  </div>
                                </div>
                                <Button
                                  size="sm"
                                  variant="ghost"
                                  onClick={() => {
                                    const updatedInputs = (config.input_variables || []).filter((_, i) => i !== index);
                                    updateConfig({ input_variables: updatedInputs });
                                  }}
                                >
                                  <Trash2 size={14} />
                                </Button>
                              </div>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>

                    <Separator />

                    {/* Output Types Section */}
                    <div className="space-y-3">
                      <div className="flex items-center justify-between">
                        <Label className="font-semibold text-sm text-popover-foreground">Output Configuration:</Label>
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => {
                            const newOutput = { outputKey: '', outputKeyType: 'str', outputDescription: '' };
                            const updatedOutputs = [...(config.outputType || []), newOutput];
                            updateConfig({ outputType: updatedOutputs });
                          }}
                        >
                          <Plus size={14} className="mr-1" />
                          Add Output
                        </Button>
                      </div>

                      {(config.outputType || []).length === 0 ? (
                        <p className="text-sm text-muted-foreground italic">No output types defined</p>
                      ) : (
                        <div className="space-y-3">
                          {(config.outputType || []).map((output, index) => (
                            <div key={index} className="p-3 border rounded-lg space-y-2">
                              <div className="flex items-start gap-2">
                                <div className="flex-1 space-y-2">
                                  <div className="grid grid-cols-2 gap-2">
                                    <div>
                                      <Label className="text-xs text-muted-foreground">Output Key</Label>
                                      <Input
                                        placeholder="Output key"
                                        value={output.outputKey}
                                        onChange={(e) => {
                                          const updatedOutputs = [...(config.outputType || [])];
                                          updatedOutputs[index] = { ...updatedOutputs[index], outputKey: e.target.value };
                                          updateConfig({ outputType: updatedOutputs });
                                        }}
                                      />
                                    </div>
                                    <div>
                                      <Label className="text-xs text-muted-foreground">Data Type</Label>
                                      <Select
                                        value={output.outputKeyType}
                                        onValueChange={(value) => {
                                          const updatedOutputs = [...(config.outputType || [])];
                                          updatedOutputs[index] = { ...updatedOutputs[index], outputKeyType: value };
                                          updateConfig({ outputType: updatedOutputs });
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
                                          <SelectItem value="list">List</SelectItem>
                                          <SelectItem value="dict">Dictionary</SelectItem>
                                          <SelectItem value="List[str]">List of Strings</SelectItem>
                                          <SelectItem value="List[int]">List of Integers</SelectItem>
                                        </SelectContent>
                                      </Select>
                                    </div>
                                  </div>
                                  <div>
                                    <Label className="text-xs text-muted-foreground">Description</Label>
                                    <Textarea
                                      placeholder="Output description"
                                      value={output.outputDescription}
                                      onChange={(e) => {
                                        const updatedOutputs = [...(config.outputType || [])];
                                        updatedOutputs[index] = { ...updatedOutputs[index], outputDescription: e.target.value };
                                        updateConfig({ outputType: updatedOutputs });
                                      }}
                                      rows={2}
                                    />
                                  </div>
                                </div>
                                <Button
                                  size="sm"
                                  variant="ghost"
                                  onClick={() => {
                                    const updatedOutputs = (config.outputType || []).filter((_, i) => i !== index);
                                    updateConfig({ outputType: updatedOutputs });
                                  }}
                                >
                                  <Trash2 size={14} />
                                </Button>
                              </div>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                </TabsContent>
              </Tabs>
            </ScrollArea>
          </DialogDescription>
        </DialogHeader>

        <div className="flex items-center justify-between p-4 border-t">
          {onDeleteNode && (
            <Button
              variant="destructive"
              className="font-bold rounded-xl min-w-[100px]"
              onClick={() => onDeleteNode(currentNode.id)}
            >
              <Trash2 className="mr-2 h-4 w-4" />
              Delete
            </Button>
          )}
          <div className={!onDeleteNode ? 'ml-auto' : ''}>
            <Button
              className="bg-primary text-primary-foreground font-bold rounded-xl min-w-[100px]"
              onClick={onClose}
            >
              Done
            </Button>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
};

export default NodeToolbar;