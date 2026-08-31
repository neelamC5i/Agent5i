import React, { useState, useEffect } from 'react';
import { ScrollArea } from "@/components/ui/scroll-area";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { X, Loader2, Plus } from "lucide-react";
import { getToolsList, getMCPTools, getSkills } from "@/app/services/getToolsList";
import ConditionSection from "../ConditionSection";
import RenderInputField from "../RenderInputField";
import HiddenInputs from "../HiddenInputs";
import SystemPromptEditor from "../SystemPromptEditor";
import AgentRules from "../AgentRules";
import OutputStructure from "../OutputStructure";
import NodeSettings from "../NodeSettings";

interface AvailableTool {
  name: string;
  description?: string;
  [key: string]: unknown;
}

interface MCPTool {
  name: string;
  description?: string;
}

interface Skill {
  name: string;
  description?: string;
}

interface InputConfigurationProps {
  data?: any;
  inputValues: any[];
  handleInputChange: (index: number, event: any) => void;
  handleDropdownChange: (index: number, value: any) => void;
  handleSliderChange: (index: number, event: any) => void;
  systemPrompt: string;
  handleSystemPromptChange: (event: any) => void;
  sourceNodes: any[];
  conditions: any;
  handleApplyCondition: (condition: any) => void;
  onAddCondition: () => void;
  onRemoveCondition: (index: number) => void;
  interrupt: boolean;
  evaluatorSwitch: boolean;
  rules: any[];
  outputType: any[];
  handleInterrupt: () => void;
  handleEvaluatorSwitch: () => void;
  handleAddRule: () => void;
  handleDeleteRule: (index: number) => void;
  handleInputruleChange: (index: number, field: string, value: string) => void;
  handleOutputType: () => void;
  handleDeleteOutputType: (index: number) => void;
  handleInputOutputChanges: (index: number, field: string, value: string) => void;
  hiddenInput: any[];
  onUnhideInput: (index: number) => void;
  parallel?: boolean;
  batchSize?: number;
  canUseParallelExecution?: boolean;
  onParallelChange?: (value: boolean) => void;
  onBatchSizeChange?: (value: string) => void;
  isDisabled?: boolean;
}

const InputConfiguration: React.FC<InputConfigurationProps> = ({
  data,
  inputValues,
  handleInputChange,
  handleDropdownChange,
  handleSliderChange,
  systemPrompt,
  handleSystemPromptChange,
  sourceNodes,
  conditions,
  handleApplyCondition,
  onAddCondition,
  onRemoveCondition,
  interrupt,
  evaluatorSwitch,
  rules,
  outputType,
  handleInterrupt,
  handleEvaluatorSwitch,
  handleAddRule,
  handleDeleteRule,
  handleInputruleChange,
  handleOutputType,
  handleDeleteOutputType,
  handleInputOutputChanges,
  hiddenInput,
  onUnhideInput,
  parallel,
  batchSize,
  canUseParallelExecution = false,
  onParallelChange,
  onBatchSizeChange,
  isDisabled = false
}) => {
  // Check if this is a pattern supervisor node
  const isPatternSupervisor = data?.agent_type === "custom-supervisor" && data?.supervisor_config;
  const isAgent = data?.type === 'agents';
  const showConfiguration = isAgent || isPatternSupervisor;

  // Tools state for regular agents
  const [tools, setTools] = useState<string[]>(data?.tools || []);
  const [mcpTools, setMcpTools] = useState<string[]>(data?.mcp_tools || []);
  const [availableTools, setAvailableTools] = useState<AvailableTool[]>([]);
  const [availableMCPTools, setAvailableMCPTools] = useState<MCPTool[]>([]);
  const [toolsLoading, setToolsLoading] = useState(false);
  const [mcpToolsLoading, setMcpToolsLoading] = useState(false);
  const [showToolPicker, setShowToolPicker] = useState(false);
  const [showMCPToolPicker, setShowMCPToolPicker] = useState(false);

  // Skills state for regular agents
  const [skills, setSkills] = useState<string[]>(data?.skills || []);
  const [availableSkills, setAvailableSkills] = useState<Skill[]>([]);
  const [skillsLoading, setSkillsLoading] = useState(false);
  const [showSkillPicker, setShowSkillPicker] = useState(false);

  // Fetch available tools for regular agents
  useEffect(() => {
    if (!isAgent || isPatternSupervisor) return;
    const fetchTools = async () => {
      try {
        setToolsLoading(true);
        const result = await getToolsList();
        if (Array.isArray(result)) {
          setAvailableTools(result);
        }
      } catch (error) {
        console.error('Error fetching tools:', error);
      } finally {
        setToolsLoading(false);
      }
    };
    fetchTools();
  }, [isAgent, isPatternSupervisor]);

  // Fetch available MCP tools for regular agents
  useEffect(() => {
    if (!isAgent || isPatternSupervisor) return;
    const fetchMCPTools = async () => {
      try {
        setMcpToolsLoading(true);
        const result = await getMCPTools();
        if (Array.isArray(result)) {
          setAvailableMCPTools(result);
        }
      } catch (error) {
        console.error('Error fetching MCP tools:', error);
      } finally {
        setMcpToolsLoading(false);
      }
    };
    fetchMCPTools();
  }, [isAgent, isPatternSupervisor]);

  // Fetch available skills for regular agents
  useEffect(() => {
    if (!isAgent || isPatternSupervisor) return;
    const fetchSkills = async () => {
      try {
        setSkillsLoading(true);
        const result = await getSkills();
        if (Array.isArray(result)) {
          setAvailableSkills(result);
        }
      } catch (error) {
        console.error('Error fetching skills:', error);
      } finally {
        setSkillsLoading(false);
      }
    };
    fetchSkills();
  }, [isAgent, isPatternSupervisor]);

  const handleAddTool = (toolName: string) => {
    if (tools.includes(toolName)) return;
    const updated = [...tools, toolName];
    setTools(updated);
    if (data) data.tools = updated;
  };

  const handleRemoveTool = (toolName: string) => {
    const updated = tools.filter((t) => t !== toolName);
    setTools(updated);
    if (data) data.tools = updated;
  };

  const handleAddMCPTool = (toolName: string) => {
    if (mcpTools.includes(toolName)) return;
    const updated = [...mcpTools, toolName];
    setMcpTools(updated);
    if (data) {
      data.mcp_tools = updated;
      data.use_mcp_tools = updated.length > 0;
    }
  };

  const handleRemoveMCPTool = (toolName: string) => {
    const updated = mcpTools.filter((t) => t !== toolName);
    setMcpTools(updated);
    if (data) {
      data.mcp_tools = updated;
      data.use_mcp_tools = updated.length > 0;
    }
  };

  const handleAddSkill = (skillName: string) => {
    if (skills.includes(skillName)) return;
    const updated = [...skills, skillName];
    setSkills(updated);
    if (data) data.skills = updated;
  };

  const handleRemoveSkill = (skillName: string) => {
    const updated = skills.filter((s) => s !== skillName);
    setSkills(updated);
    if (data) data.skills = updated;
  };

  return (
    <ScrollArea className="flex-1 px-4 py-2">



      <div className="space-y-3 mt-2">
        {/* Node Settings Section */}
        <NodeSettings
          interrupt={interrupt}
          evaluatorSwitch={evaluatorSwitch}
          hasEvaluator={data?.type === 'agents'}
          onInterruptChange={handleInterrupt}
          onEvaluatorChange={handleEvaluatorSwitch}
          disabled={isDisabled}
        />

        {/* For Loop Execution Settings */}
        {data?.type === "for-loop-start" && canUseParallelExecution && (
          <div className="rounded-md border border-border/60 p-3 space-y-3">
            <h3 className="font-medium text-sm">Loop Execution Settings</h3>

            <div className="flex items-center justify-between gap-4">
              <div>
                <p className="text-sm font-medium">Parallel Execution</p>
                <p className="text-xs text-muted-foreground">Run loop iterations in parallel.</p>
              </div>
              <Switch
                checked={Boolean(parallel)}
                onCheckedChange={(checked) => onParallelChange?.(checked)}
                disabled={isDisabled}
              />
            </div>

            {Boolean(parallel) && (
              <div className="space-y-1.5">
                <label htmlFor="for-loop-batch-size" className="text-sm font-medium">
                  Batch Size (1-100)
                </label>
                <Input
                  id="for-loop-batch-size"
                  type="number"
                  min={1}
                  max={100}
                  step={1}
                  value={batchSize ?? 5}
                  onChange={(e) => onBatchSizeChange?.(e.target.value)}
                  disabled={isDisabled}
                />
              </div>
            )}
          </div>
        )}

        


        {/* Conditions Section */}
        {sourceNodes && sourceNodes.length > 0 && (
          <ConditionSection
            sourceNodes={sourceNodes}
            conditions={conditions}
            onConditionChange={handleApplyCondition}
            onAddCondition={onAddCondition}
            onRemoveCondition={onRemoveCondition}
            isDisabled={isDisabled}
          />

        )}

        {/* Pattern Supervisor Configuration Section */}
        {isPatternSupervisor && (
          <div>
            <h3 className="font-medium text-sm mb-2">Supervisor Configuration</h3>
            <div className="space-y-3">
              {/* Model Selection */}
              <div className="space-y-1.5">
                <label className="font-medium text-sm text-foreground">LLM Model</label>
                <RenderInputField
                  input={{
                    name: "model",
                    title: "LLM Model",
                    field_type: "dropdown",
                    values: [
                      "gpt-4o-mini",
                      "gpt-4o",
                      "gpt-3.5-turbo",
                      "claude-3-sonnet",
                      "claude-3-haiku"
                    ]
                  }}
                  index={-1} // Special index for supervisor config
                  inputValues={[data.supervisor_config?.model?.input || data.model?.input || "gpt-4o"]}
                  handleInputChange={handleInputChange}
                  handleDropdownChange={handleDropdownChange}
                  handleSliderChange={handleSliderChange}
                  sourceNodes={sourceNodes}
                  isDisabled={isDisabled}
                />
              </div>

              {/* Temperature */}
              <div className="space-y-1.5">
                <label className="font-medium text-sm text-foreground">Temperature</label>
                <RenderInputField
                  input={{
                    name: "temperature",
                    title: "Temperature",
                    field_type: "slider",
                    slider_min: 0,
                    slider_max: 2,
                    slider_step: 0.1
                  }}
                  index={-2} // Special index for supervisor config
                  inputValues={[data.supervisor_config?.temperature ?? data.temperature ?? 0.7]}
                  handleInputChange={handleInputChange}
                  handleDropdownChange={handleDropdownChange}
                  handleSliderChange={handleSliderChange}
                  sourceNodes={sourceNodes}
                  isDisabled={isDisabled}
                />
              </div>

              {/* Max Tokens */}
              <div className="space-y-1.5">
                <label className="font-medium text-sm text-foreground">Max Tokens</label>
                <RenderInputField
                  input={{
                    name: "tokens",
                    title: "Max Tokens",
                    field_type: "number",
                    min: 1,
                    max: 8000
                  }}
                  index={-3} // Special index for supervisor config
                  inputValues={[data.supervisor_config?.tokens ?? data.tokens ?? 2000]}
                  handleInputChange={handleInputChange}
                  handleDropdownChange={handleDropdownChange}
                  handleSliderChange={handleSliderChange}
                  sourceNodes={sourceNodes}
                  isDisabled={isDisabled}
                />
              </div>

              {/* Tools */}
              <div className="space-y-1.5">
                <label className="font-medium text-sm text-foreground">Tools</label>
                <RenderInputField
                  input={{
                    name: "tools",
                    title: "Tools",
                    field_type: "multiselect",
                    values: [] // This would need to be populated with available tools
                  }}
                  index={-4} // Special index for supervisor config
                  inputValues={[data.supervisor_config?.tools || data.tools || []]}
                  handleInputChange={handleInputChange}
                  handleDropdownChange={handleDropdownChange}
                  handleSliderChange={handleSliderChange}
                  sourceNodes={sourceNodes}
                  isDisabled={isDisabled}
                />
              </div>
            </div>
          </div>
        )}

        {/* Input Fields Section */}
        {data?.input_params && data.input_params.length > 0 && (
          <div>
            <h3 className="font-medium text-sm mb-2">Input Configuration</h3>
            <div className="space-y-2.5">
              {data.input_params.map((input: any, index: number) =>
                !input.is_hidden && (
                  <div key={index} className="space-y-1">
                    <label className="font-medium text-xs text-muted-foreground">
                      {input.title}
                    </label>
                    <RenderInputField
                      input={input}
                      index={index}
                      inputValues={inputValues}
                      handleInputChange={handleInputChange}
                      handleDropdownChange={handleDropdownChange}
                      handleSliderChange={handleSliderChange}
                      sourceNodes={sourceNodes}
                      isDisabled={isDisabled}
                      currentStep={data?.step}
                    />
                  </div>
                )
              )}
            </div>
          </div>
        )}

        {/* Hidden Inputs Section */}
        {hiddenInput && hiddenInput.length > 0 && (
          <div>
            <HiddenInputs
              hiddenInputs={hiddenInput}
              onUnhideInput={onUnhideInput}
            />
          </div>
        )}


        {/* Agent Rules Section */}
        {showConfiguration && (
          <div>
            <AgentRules
              rules={rules}
              onAddRule={handleAddRule}
              onDeleteRule={handleDeleteRule}
              onRuleChange={handleInputruleChange}
              isDisabled={isDisabled}
            />
          </div>
        )}

        {/* Output Structure Section */}
        {showConfiguration && (
          <div>
            <OutputStructure
              outputTypes={outputType}
              onAddOutputType={handleOutputType}
              onDeleteOutputType={handleDeleteOutputType}
              onOutputTypeChange={handleInputOutputChanges}
              isDisabled={isDisabled}
            />
          </div>
        )}

        {/* Tools Section (for regular agents) */}
        {isAgent && !isPatternSupervisor && (
          <div>
            <h3 className="font-medium text-sm mb-2">Tools</h3>

            {/* Regular Tools */}
            <div className="mb-4">
              <div className="flex items-center justify-between mb-2">
                <label className="font-medium text-sm text-foreground">
                  Tools ({tools.length})
                </label>
                {!isDisabled && (
                  <button
                    type="button"
                    onClick={() => setShowToolPicker(!showToolPicker)}
                    className="flex items-center gap-1 text-xs text-primary hover:text-primary/80 font-medium"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    {showToolPicker ? 'Hide' : 'Add / Remove'}
                  </button>
                )}
              </div>

              {/* Currently configured tools */}
              {tools.length > 0 ? (
                <div className="flex flex-wrap gap-2 p-3 border rounded-md bg-muted/50">
                  {tools.map((toolName: string) => (
                    <Badge key={toolName} variant="secondary" className="text-sm flex items-center gap-1 pr-1">
                      {toolName}
                      {!isDisabled && (
                        <button
                          type="button"
                          onClick={() => handleRemoveTool(toolName)}
                          className="ml-1 rounded-full hover:bg-destructive/20 p-0.5"
                          title={`Remove ${toolName}`}
                        >
                          <X className="h-3 w-3" />
                        </button>
                      )}
                    </Badge>
                  ))}
                </div>
              ) : (
                <div className="p-3 border rounded-md bg-muted/50 text-center">
                  <span className="text-sm text-muted-foreground">No tools configured</span>
                </div>
              )}

              {/* Tool picker */}
              {showToolPicker && (
                <div className="mt-2 border rounded-md max-h-48 overflow-y-auto">
                  {toolsLoading ? (
                    <div className="flex items-center justify-center p-4">
                      <Loader2 className="h-4 w-4 animate-spin" />
                      <span className="ml-2 text-sm text-muted-foreground">Loading tools...</span>
                    </div>
                  ) : availableTools.length > 0 ? (
                    <div className="divide-y">
                      {availableTools.map((tool) => {
                        const isActive = tools.includes(tool.name);
                        return (
                          <button
                            key={tool.name}
                            type="button"
                            onClick={() => isActive ? handleRemoveTool(tool.name) : handleAddTool(tool.name)}
                            className={`w-full text-left px-3 py-2 text-sm hover:bg-accent transition-colors flex items-center justify-between ${isActive ? 'bg-primary/5' : ''}`}
                          >
                            <div>
                              <div className="font-medium">{tool.name}</div>
                              {tool.description && (
                                <div className="text-xs text-muted-foreground mt-0.5">{tool.description}</div>
                              )}
                            </div>
                            {isActive ? (
                              <Badge variant="secondary" className="text-xs shrink-0 ml-2">Active</Badge>
                            ) : (
                              <Plus className="h-3.5 w-3.5 text-muted-foreground shrink-0 ml-2" />
                            )}
                          </button>
                        );
                      })}
                    </div>
                  ) : (
                    <div className="p-4 text-center text-sm text-muted-foreground">
                      No tools available
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* MCP Tools */}
            <div>
              <div className="flex items-center justify-between mb-2">
                <label className="font-medium text-sm text-foreground">
                  MCP Tools ({mcpTools.length})
                </label>
                {!isDisabled && (
                  <button
                    type="button"
                    onClick={() => setShowMCPToolPicker(!showMCPToolPicker)}
                    className="flex items-center gap-1 text-xs text-primary hover:text-primary/80 font-medium"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    {showMCPToolPicker ? 'Hide' : 'Add / Remove'}
                  </button>
                )}
              </div>

              {/* Currently configured MCP tools */}
              {mcpTools.length > 0 ? (
                <div className="flex flex-wrap gap-2 p-3 border rounded-md bg-muted/50">
                  {mcpTools.map((toolName: string) => (
                    <Badge key={toolName} variant="outline" className="text-sm bg-blue-50 border-blue-200 flex items-center gap-1 pr-1">
                      {toolName}
                      {!isDisabled && (
                        <button
                          type="button"
                          onClick={() => handleRemoveMCPTool(toolName)}
                          className="ml-1 rounded-full hover:bg-destructive/20 p-0.5"
                          title={`Remove ${toolName}`}
                        >
                          <X className="h-3 w-3" />
                        </button>
                      )}
                    </Badge>
                  ))}
                </div>
              ) : (
                <div className="p-3 border rounded-md bg-muted/50 text-center">
                  <span className="text-sm text-muted-foreground">No MCP tools configured</span>
                </div>
              )}

              {/* MCP Tool picker */}
              {showMCPToolPicker && (
                <div className="mt-2 border rounded-md max-h-48 overflow-y-auto">
                  {mcpToolsLoading ? (
                    <div className="flex items-center justify-center p-4">
                      <Loader2 className="h-4 w-4 animate-spin" />
                      <span className="ml-2 text-sm text-muted-foreground">Loading MCP tools...</span>
                    </div>
                  ) : availableMCPTools.length > 0 ? (
                    <div className="divide-y">
                      {availableMCPTools.map((tool) => {
                        const isActive = mcpTools.includes(tool.name);
                        return (
                          <button
                            key={tool.name}
                            type="button"
                            onClick={() => isActive ? handleRemoveMCPTool(tool.name) : handleAddMCPTool(tool.name)}
                            className={`w-full text-left px-3 py-2 text-sm hover:bg-accent transition-colors flex items-center justify-between ${isActive ? 'bg-blue-50/50' : ''}`}
                          >
                            <div>
                              <div className="font-medium">{tool.name}</div>
                              {tool.description && (
                                <div className="text-xs text-muted-foreground mt-0.5">{tool.description}</div>
                              )}
                            </div>
                            {isActive ? (
                              <Badge variant="outline" className="text-xs bg-blue-50 border-blue-200 shrink-0 ml-2">Active</Badge>
                            ) : (
                              <Plus className="h-3.5 w-3.5 text-muted-foreground shrink-0 ml-2" />
                            )}
                          </button>
                        );
                      })}
                    </div>
                  ) : (
                    <div className="p-4 text-center text-sm text-muted-foreground">
                      No MCP tools available
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* Skills */}
            <div className="mt-4">
              <div className="flex items-center justify-between mb-2">
                <label className="font-medium text-sm text-foreground">
                  Skills ({skills.length})
                </label>
                {!isDisabled && (
                  <button
                    type="button"
                    onClick={() => setShowSkillPicker(!showSkillPicker)}
                    className="flex items-center gap-1 text-xs text-primary hover:text-primary/80 font-medium"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    {showSkillPicker ? 'Hide' : 'Add / Remove'}
                  </button>
                )}
              </div>

              {skills.length > 0 ? (
                <div className="flex flex-wrap gap-2 p-3 border rounded-md bg-muted/50">
                  {skills.map((skillName: string) => (
                    <Badge key={skillName} variant="outline" className="text-sm bg-green-50 border-green-200 flex items-center gap-1 pr-1">
                      {skillName}
                      {!isDisabled && (
                        <button
                          type="button"
                          onClick={() => handleRemoveSkill(skillName)}
                          className="ml-1 rounded-full hover:bg-destructive/20 p-0.5"
                          title={`Remove ${skillName}`}
                        >
                          <X className="h-3 w-3" />
                        </button>
                      )}
                    </Badge>
                  ))}
                </div>
              ) : (
                <div className="p-3 border rounded-md bg-muted/50 text-center">
                  <span className="text-sm text-muted-foreground">No skills configured</span>
                </div>
              )}

              {showSkillPicker && (
                <div className="mt-2 border rounded-md max-h-48 overflow-y-auto">
                  {skillsLoading ? (
                    <div className="flex items-center justify-center p-4">
                      <Loader2 className="h-4 w-4 animate-spin" />
                      <span className="ml-2 text-sm text-muted-foreground">Loading skills...</span>
                    </div>
                  ) : availableSkills.length > 0 ? (
                    <div className="divide-y">
                      {availableSkills.map((skill) => {
                        const isActive = skills.includes(skill.name);
                        return (
                          <button
                            key={skill.name}
                            type="button"
                            onClick={() => isActive ? handleRemoveSkill(skill.name) : handleAddSkill(skill.name)}
                            className={`w-full text-left px-3 py-2 text-sm hover:bg-accent transition-colors flex items-center justify-between ${isActive ? 'bg-green-50/50' : ''}`}
                          >
                            <div>
                              <div className="font-medium">{skill.name}</div>
                              {skill.description && (
                                <div className="text-xs text-muted-foreground mt-0.5">{skill.description}</div>
                              )}
                            </div>
                            {isActive ? (
                              <Badge variant="outline" className="text-xs bg-green-50 border-green-200 shrink-0 ml-2">Active</Badge>
                            ) : (
                              <Plus className="h-3.5 w-3.5 text-muted-foreground shrink-0 ml-2" />
                            )}
                          </button>
                        );
                      })}
                    </div>
                  ) : (
                    <div className="p-4 text-center text-sm text-muted-foreground">
                      No skills available
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        )}

        {/* System Prompt Section */}
        {showConfiguration && (
          <div>
            <SystemPromptEditor
              systemPrompt={systemPrompt}
              onSystemPromptChange={handleSystemPromptChange}
              isDisabled={isDisabled}
            />
          </div>
        )}


      </div>
    </ScrollArea>
  );
};

export default InputConfiguration;