import React from "react";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Play, Trash2, Eye, EyeOff, Loader2 } from "lucide-react";
import { useWorkflowCache } from "./hooks/useWorkflowCache";
import WorkflowHeader from "./components/WorkflowHeader";
import ExecutionResults from "./components/ExecutionResults";
import InputConfiguration from "./components/InputConfiguration";
import SupervisorNode from "./components/SupervisorNodeInline";

interface NodeToolbarProps {
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
  data: any;
  node: any;
  loading: boolean;
  isSwitchOn: boolean;
  setIsSwitchOn: (value: boolean) => void;
  outputResult: boolean;
  exicutedResult: any;
  executionError: string | null;
  inputValues: any[];
  handleInputChange: (index: number, event: any) => void;
  handleDropdownChange: (index: number, value: any) => void;
  handleSliderChange: (index: number, event: any) => void;
  systemPrompt: string;
  handleSystemPromptChange: (event: any) => void;
  handleTest: () => void;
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
  onDelete: () => void;
}

const NodeToolbar: React.FC<NodeToolbarProps> = ({
  isOpen,
  onOpenChange,
  data,
  node,
  loading,
  isSwitchOn,
  setIsSwitchOn,
  exicutedResult,
  executionError,
  inputValues,
  handleInputChange,
  handleDropdownChange,
  handleSliderChange,
  systemPrompt,
  handleSystemPromptChange,
  handleTest,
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
  canUseParallelExecution,
  onParallelChange,
  onBatchSizeChange,
  isDisabled = false,
  onDelete
}) => {
  // Check if this is a pattern supervisor node or sequential pattern
  const isPatternSupervisor = data?.agent_type === "custom-supervisor" && data?.supervisor_config;
  const isPatternSequential = data?.agent_type === "custom-sequential" && data?.nodes_config;
  const isPattern = isPatternSupervisor || isPatternSequential;

  // For pattern supervisor nodes, we need to work with supervisor_config
  // For sequential patterns, use the first node config
  // For regular nodes, we work with the data directly
  const configData = isPatternSupervisor ? {
    ...data,
    // Map supervisor config to expected structure
    system_prompt: data.supervisor_config?.system_prompt || systemPrompt,
    rules: data.supervisor_config?.rules || rules,
    outputType: data.supervisor_config?.outputType || outputType,
    input_params: data.supervisor_config?.input_variables?.map((iv: any) => ({
      name: iv.name,
      input: iv.input,
      input_type: "str" // Default type
    })) || data.input_params,
    // Keep other supervisor config properties accessible
    temperature: data.supervisor_config?.temperature,
    model: data.supervisor_config?.model,
    tokens: data.supervisor_config?.tokens,
    tools: data.supervisor_config?.tools
  } : isPatternSequential && data.nodes_config && data.nodes_config.length > 0 ? {
    ...data,
    // Map first node config to expected structure for sequential patterns
    system_prompt: data.nodes_config[0]?.system_prompt || systemPrompt,
    rules: data.nodes_config[0]?.rules || rules,
    outputType: data.nodes_config[0]?.outputType || outputType,
    input_params: data.nodes_config[0]?.input_variables?.map((iv: any) => ({
      name: iv.name,
      input: iv.input,
      input_type: "str" // Default type
    })) || data.input_params,
    // Keep other first node config properties accessible
    temperature: data.nodes_config[0]?.temperature,
    model: data.nodes_config[0]?.model,
    tokens: data.nodes_config[0]?.tokens,
    tools: data.nodes_config[0]?.tools
  } : data;

  // State for controlling execution data visibility
  const [showExecutionData, setShowExecutionData] = React.useState(true);
  // State to force refresh after cache operations
  const [refreshTrigger, setRefreshTrigger] = React.useState(0);

  // Use the workflow cache hook
  const {
    workflowId,
    cacheExecutionData,
    getCachedExecutionData,
    cacheMultiStepResults,
    clearExecutionData,
    getAllCachedSteps,
    getWorkflowMetadata
  } = useWorkflowCache();

  // Enhanced test handler that clears cache before running test
  const handleTestWithClearCache = React.useCallback(() => {
    // Clear previous execution data for this workflow before running new test
    clearExecutionData();
    // Run the actual test
    handleTest();
  }, [clearExecutionData, handleTest]);

  // Enhanced clear cache handler that forces UI update
  const handleClearCache = React.useCallback(() => {
    clearExecutionData();
    // Trigger a refresh of cached data
    setRefreshTrigger(prev => prev + 1);
  }, [clearExecutionData]);

  // Get current step from data
  const getCurrentStep = () => data?.step || 1;
  const currentStep = getCurrentStep();

  // Get cached execution data or current execution data (with refresh dependency)
  const cachedData = React.useMemo(() => {
    return getCachedExecutionData(currentStep);
  }, [getCachedExecutionData, currentStep, refreshTrigger]);

  // Extract current step data from execution result
  const currentExecutionData = React.useMemo(() => {
    // If we have exicutedResult, check if it's a multi-step result or single step result
    if (exicutedResult) {
      // If it's an object with numeric keys (multi-step result), extract current step
      if (typeof exicutedResult === 'object' && !Array.isArray(exicutedResult)) {
        const currentStepKey = String(currentStep);
        if (currentStepKey in exicutedResult) {
          return exicutedResult[currentStepKey];
        }

        // Check if all keys are numeric (indicating multi-step result)
        const keys = Object.keys(exicutedResult);
        const allKeysNumeric = keys.every(key => !isNaN(parseInt(key)));

        if (allKeysNumeric && keys.length > 1) {

          // If it's clearly a multi-step result but current step not found, 
          // this might be an error case - return the whole result for debugging
          return exicutedResult;
        }
      }

      // Otherwise, treat it as single step result
      return exicutedResult;
    }

    // Fallback to cached data
    return cachedData;
  }, [exicutedResult, cachedData, currentStep]);

  // Get all cached steps up to current step (with refresh dependency)
  const allCachedSteps = React.useMemo(() => {
    const steps = getAllCachedSteps(currentStep);

    return steps;
  }, [getAllCachedSteps, currentStep, refreshTrigger]);

  const workflowMetadata = getWorkflowMetadata();

  // Function to capture current input state with resolved dynamic references
  const captureInputState = React.useCallback(() => {
    const processedInputs: Record<string, any> = {};

    // Create a combined steps object that includes both cached steps and current execution result
    const combinedSteps = { ...allCachedSteps };
    if (exicutedResult && typeof exicutedResult === 'object') {
      // Add current execution result to combined steps for reference resolution
      Object.keys(exicutedResult).forEach(key => {
        const stepNum = parseInt(key);
        if (!isNaN(stepNum)) {
          combinedSteps[stepNum] = { data: exicutedResult[key] };
        }
      });
    }

    // Process input_params if they exist
    if (data?.input_params && Array.isArray(data.input_params)) {
      data.input_params.forEach((param: any, index: number) => {
        if (!param.is_hidden) {
          const inputValue = inputValues[index];

          // Process dynamic references like #2, #3 etc.
          if (typeof inputValue === 'string' && inputValue.includes('#')) {
            const resolved = inputValue.replace(/#(\d+)/g, (match, stepNum) => {
              const stepNumber = parseInt(stepNum);
              const stepResult = combinedSteps[stepNumber];
              if (stepResult && stepResult.data) {
                return typeof stepResult.data === 'object'
                  ? JSON.stringify(stepResult.data)
                  : String(stepResult.data);
              }
              return match; // Keep original if no replacement found
            });
            processedInputs[param.title || param.name || `input_${index}`] = {
              original: inputValue,
              resolved: resolved,
              isDynamic: true
            };
          } else {
            processedInputs[param.title || param.name || `input_${index}`] = {
              value: inputValue,
              isDynamic: false
            };
          }
        }
      });
    }

    // Add system prompt if it exists
    if (systemPrompt && systemPrompt.trim()) {
      const resolvedPrompt = systemPrompt.includes('#') ? systemPrompt.replace(/#(\d+)/g, (match, stepNum) => {
        const stepNumber = parseInt(stepNum);
        const stepResult = combinedSteps[stepNumber];
        if (stepResult && stepResult.data) {
          return typeof stepResult.data === 'object'
            ? JSON.stringify(stepResult.data)
            : String(stepResult.data);
        }
        return match;
      }) : systemPrompt;

      processedInputs['system_prompt'] = {
        original: systemPrompt,
        resolved: resolvedPrompt,
        isDynamic: systemPrompt.includes('#')
      };
    }

    // If no inputs were captured but we have inputValues, try to capture them generically
    if (Object.keys(processedInputs).length === 0 && inputValues && inputValues.length > 0) {
      inputValues.forEach((value, index) => {
        if (value !== undefined && value !== null && value !== '') {
          processedInputs[`input_${index}`] = {
            value: value,
            isDynamic: false
          };
        }
      });
    }

    // Return the inputs object even if it's empty (don't return null)
    return Object.keys(processedInputs).length > 0 ? processedInputs : {};
  }, [data, inputValues, allCachedSteps, systemPrompt, exicutedResult]);

  // Cache new execution data when it becomes available (even if there are errors)
  React.useEffect(() => {

    if (exicutedResult) {
      // Capture current input state
      const inputState = captureInputState();

      // Cache the properly extracted current step data (not the whole multi-step result)
      cacheExecutionData(currentStep, currentExecutionData, node?.id, inputState);

      // If the result contains multi-step data, cache all steps separately
      cacheMultiStepResults(exicutedResult);
    }
  }, [exicutedResult, currentStep, currentExecutionData, cacheMultiStepResults, cacheExecutionData, node?.id, captureInputState]);

  // Determine if we have execution data to show (includes errors and partial results)
  const hasExecutionData = Boolean(
    currentExecutionData ||
    executionError ||
    Object.keys(allCachedSteps).length > 0
  );

  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <DialogContent className="p-0 z-50 flex flex-col bg-card shadow-2xl w-[1000px] h-[600px] max-w-none max-h-none rounded-2xl border overflow-hidden [&>button:last-child]:hidden">

        {/* Header */}
        <WorkflowHeader
          data={data}
          currentStep={currentStep}
          onClose={() => onOpenChange(false)}
        />

        {/* Main Content Area */}
        <div className="flex flex-1 overflow-hidden border-t">

          {/* Input Configuration Panel */}
          <div className={`${hasExecutionData && showExecutionData ? 'flex-1 border-r border-border/50' : 'w-full'} overflow-auto`}>
            {isPattern ? (
              <SupervisorNode
                data={data}
              />
            ) : (
              <InputConfiguration
                data={configData}
                inputValues={inputValues}
                handleInputChange={handleInputChange}
                handleDropdownChange={handleDropdownChange}
                handleSliderChange={handleSliderChange}
                systemPrompt={isPatternSupervisor ? (data.supervisor_config?.system_prompt || systemPrompt) : systemPrompt}
                handleSystemPromptChange={handleSystemPromptChange}
                sourceNodes={sourceNodes}
                conditions={conditions}
                handleApplyCondition={handleApplyCondition}
                onAddCondition={onAddCondition}
                onRemoveCondition={onRemoveCondition}
                interrupt={interrupt}
                evaluatorSwitch={evaluatorSwitch}
                rules={isPatternSupervisor ? (data.supervisor_config?.rules || rules) : rules}
                outputType={isPatternSupervisor ? (data.supervisor_config?.outputType || outputType) : outputType}
                handleInterrupt={handleInterrupt}
                handleEvaluatorSwitch={handleEvaluatorSwitch}
                handleAddRule={handleAddRule}
                handleDeleteRule={handleDeleteRule}
                handleInputruleChange={handleInputruleChange}
                handleOutputType={handleOutputType}
                handleDeleteOutputType={handleDeleteOutputType}
                handleInputOutputChanges={handleInputOutputChanges}
                hiddenInput={hiddenInput}
                onUnhideInput={onUnhideInput}
                parallel={parallel}
                batchSize={batchSize}
                canUseParallelExecution={canUseParallelExecution}
                onParallelChange={onParallelChange}
                onBatchSizeChange={onBatchSizeChange}
                isDisabled={isDisabled}
              />
            )}
          </div>

          {/* Execution Results Panel */}
          {hasExecutionData && showExecutionData && (
            <div className="w-1/2 overflow-y-auto bg-muted/20">
              <ExecutionResults
                currentStep={currentStep}
                currentExecutionData={currentExecutionData}
                allCachedSteps={allCachedSteps}
                hasExecutionData={hasExecutionData}
                isSwitchOn={isSwitchOn}
                setIsSwitchOn={setIsSwitchOn}
                workflowId={workflowId}
                data={data}
                onClearCache={handleClearCache}
                executionError={executionError}
              />
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="shrink-0 border-t bg-muted/30 px-4 py-2.5 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <Button
              variant="ghost"
              size="sm"
              onClick={onDelete}
              className="text-destructive hover:text-destructive hover:bg-destructive/10 gap-1.5"
              disabled={isDisabled}
            >
              <Trash2 className="h-3.5 w-3.5" />
              Delete
            </Button>

            {workflowMetadata.hasData && (
              <span className="text-xs text-muted-foreground">{workflowMetadata.stepCount} steps cached</span>
            )}
          </div>

          <div className="flex items-center gap-2">
            {/* Execution Data Toggle */}
            {hasExecutionData && (
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setShowExecutionData(!showExecutionData)}
                className="gap-1.5 text-muted-foreground hover:text-foreground"
              >
                {showExecutionData ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
                {showExecutionData ? 'Hide Results' : 'Show Results'}
              </Button>
            )}

            {/* Test Button */}
            <Button
              onClick={handleTestWithClearCache}
              disabled={loading || isDisabled}
              variant="outline"
              size="sm"
              className="gap-1.5"
            >
              {loading ? (
                <>
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  Testing...
                </>
              ) : (
                <>
                  <Play className="h-3.5 w-3.5" />
                  Test Step {currentStep}
                </>
              )}
            </Button>

            <Button size="sm" onClick={() => onOpenChange(false)}>
              Done
            </Button>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
};

export default NodeToolbar;