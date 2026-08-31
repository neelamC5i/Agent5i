"use client";
import { useState, useEffect, useRef, useCallback, useMemo } from "react";
import { Handle, Position, useReactFlow } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import DeleteDialog from "./DeleteDialog";
import { exicutePartialRecipe } from "@/app/services/recipe";
import { useToast } from "@/hooks/use-toast";
import NodeHeader from "./customnode/NodeHeader";
import EmptyFieldsWarning from "./customnode/EmptyFieldsWarning";
import NodeToolbarRefactored from "./customnode/NodeToolbarRefactored";
import { Trash2, Settings } from "lucide-react";

import { cookieUtils } from "@/lib/cookieUtils";
import { listUserFiles } from "@/app/services/userFiles";
import { vaultFilePathsFromList, mergeFileNameDropdownValues } from "@/lib/vaultFileInput";

const CustomNode = ({ 
  data, 
  node, 
  allNodes, 
  onDelete, 
  findSourceNodes,
  // Pattern-specific props
  isPatternExpanded = false,
  onTogglePatternWorkers = () => {},
}: any) => {
  const [inputValues, setInputValues] = useState((data.input_params || []).map((param: any) => param.input || ""));
  const [systemPrompt, setSystemPrompt] = useState(data?.system_prompt || "");

  const { toast } = useToast();
  const { setNodes } = useReactFlow();
  const [sourceNodes, setSourceNodes] = useState([]);
  const [hiddenInput, setHiddenInput] = useState<any[]>([]);

  const [isSwitchOn, setIsSwitchOn] = useState(false);
  const [rules, setRules] = useState<any>(data?.rules);
  const [outputType, setOutputType] = useState<any>(data?.outputType || data?.output_params);
  const [interrupt, setInterrupt] = useState(data?.interrupt);
  const [evaluatorSwitch, setEvaluatorSwitch] = useState(data?.evaluatorSwitch);
  const [isDeleteDialogOpen, setIsDeleteDialogOpen] = useState(false);
  const [openNodeToolbar, setOpenNodeToolbar] = useState(false);
  const pendingToolbarOpen = useRef(false);
  const [exicutedResult, setExicutedResult] = useState<any>();
  const [loading, setLoading] = useState(false);
  const [executionError, setExecutionError] = useState<string | null>(null);
  const [outputResult, setOutputResult] = useState(false);

  const [conditions, setConditions] = useState(() => {
    if (Array.isArray(data.conditions)) {
      return data.conditions;
    }
    return [];
  })

  // Open toolbar after node becomes selected via Settings button
  useEffect(() => {
    if (node.selected && pendingToolbarOpen.current) {
      pendingToolbarOpen.current = false;
      setOpenNodeToolbar(true);
    }
  }, [node.selected]);
    

  const handleTest = async () => {
    const recipePayload = JSON.stringify({
      nodes: allNodes.slice(0, parseInt(node?.id))
    });

    setLoading(true);
    setExecutionError(null);
    try {
      const response = await exicutePartialRecipe(recipePayload);
      const result = await response.json();
      if (response.ok) {
        if (result?.success) {
          setExicutedResult(result?.result);
        } else {
          setExicutedResult(null);
          setExecutionError(`Error: ${result?.error}\n\nTraceback:\n${result?.traceback}`);
        }
      } else {
        toast({
          title: "Failed to Execute",
          description: "There was an error while executing the recipe.",
          variant: "destructive",
          duration: 2000
        });
      }
    } catch (error) {
      toast({
        title: "Execution Failed",
        description: "There was an error while executing the recipe.",
        variant: "destructive",
        duration: 2000
      });
    } finally {
      setLoading(false);
      setOutputResult(true);
    }
  };

  const handleDeleteClick = () => {
    setIsDeleteDialogOpen(true);
  };

  const confirmDelete = () => {
    onDelete(node.id);
    setIsDeleteDialogOpen(false);
  };

  const cancelDelete = () => {
    setIsDeleteDialogOpen(false);
  };

  const handleAddRule = () => {
    setRules([...rules, { rulename: "", ruleDescription: "" }]);
  };

  const handleOutputType = () => {
    setOutputType([...outputType, { outputKey: "", outputKeyType: "", outputDescription: "" }]);
  };

  const handleIntterupt = () => {
    const updatedInterrupt = !interrupt;
    setInterrupt(updatedInterrupt);
    data.interrupt = updatedInterrupt;
  };

  const handleEvaluatorSwitch = () => {
    const updatedSwitch = !evaluatorSwitch;
    setEvaluatorSwitch(updatedSwitch);
    data.evaluatorSwitch = updatedSwitch;
  };

  const handleDeleteRule = (index: any) => {
    const updatedRules = rules.filter((_: any, i: any) => i !== index);
    setRules(updatedRules);
    data.rules = updatedRules;
  };

  const handleDeleteOutputType = (index: any) => {
    const updatedOutputType = outputType.filter((_: any, i: any) => i !== index);
    setOutputType(updatedOutputType);
    data.outputType = updatedOutputType;
  };

  const handleInputruleChange = (index: number, field: keyof (typeof rules)[0], value: string) => {
    const updatedRules = [...rules];
    updatedRules[index][field] = value;
    setRules(updatedRules);
    data.rules = updatedRules;
  };

  const handleInputOutputChanges = (index: number, field: keyof (typeof outputType)[0], value: string) => {
    const updatedOutputType = [...outputType];
    updatedOutputType[index][field] = value;
    setOutputType(updatedOutputType);
    data.outputType = updatedOutputType;
  };

  const handleInputChange = (index: number, event: any) => {
    const { value } = event.target;
    
    // Handle supervisor configuration fields (negative indices)
    if (index < 0) {
      if (data?.agent_type === "custom-supervisor" && data?.supervisor_config) {
        const updatedSupervisorConfig = { ...data.supervisor_config };
        
        switch (index) {
          case -1: // Model
            updatedSupervisorConfig.model = { input: value };
            break;
          case -2: // Temperature  
            updatedSupervisorConfig.temperature = parseFloat(value) || 0;
            break;
          case -3: // Tokens
            updatedSupervisorConfig.tokens = parseInt(value) || 2000;
            break;
          case -4: // Tools
            updatedSupervisorConfig.tools = Array.isArray(value) ? value : [];
            break;
        }
        
        data.supervisor_config = updatedSupervisorConfig;
      } else if (data?.agent_type === "custom-sequential" && data?.nodes_config) {
        // Handle sequential pattern - update the first node config
        const updatedNodesConfig = [...data.nodes_config];
        if (updatedNodesConfig.length > 0) {
          const firstNode = { ...updatedNodesConfig[0] };
          
          switch (index) {
            case -1: // model
              firstNode.model = { input: value };
              break;
            case -2: // temperature
              firstNode.temperature = parseFloat(value) || 0;
              break;
            case -3: // tokens
              firstNode.tokens = parseInt(value) || 2000;
              break;
            case -4: // tools
              firstNode.tools = Array.isArray(value) ? value : [];
              break;
          }
          
          updatedNodesConfig[0] = firstNode;
          data.nodes_config = updatedNodesConfig;
        }
      }
      return;
    }
    
    // Regular input field handling
    setInputValues((prevValues: any) => {
      const updatedValues = [...prevValues];
      updatedValues[index] = value;
      return updatedValues;
    });
    if (!data.input_params) {
      data.input_params = [];
    }
    const updatedInputParams = [...data.input_params];
    updatedInputParams[index] = {
      ...updatedInputParams[index],
      input: value
    };
    data.input_params = updatedInputParams;
  };

  const handleSliderChange = (index: any, event: any) => {
    const { value } = event.target;
    
    // Handle supervisor configuration fields (negative indices)
    if (index < 0) {
      if (data?.agent_type === "custom-supervisor" && data?.supervisor_config) {
        const updatedSupervisorConfig = { ...data.supervisor_config };
        
        switch (index) {
          case -2: // Temperature  
            updatedSupervisorConfig.temperature = parseFloat(value) || 0;
            break;
          case -3: // Tokens
            updatedSupervisorConfig.tokens = parseInt(value) || 2000;
            break;
        }
        
        data.supervisor_config = updatedSupervisorConfig;
      } else if (data?.agent_type === "custom-sequential" && data?.nodes_config) {
        // Handle sequential pattern - update the first node config
        const updatedNodesConfig = [...data.nodes_config];
        if (updatedNodesConfig.length > 0) {
          const firstNode = { ...updatedNodesConfig[0] };
          
          switch (index) {
            case -2: // temperature
              firstNode.temperature = parseFloat(value) || 0;
              break;
            case -3: // tokens
              firstNode.tokens = parseInt(value) || 2000;
              break;
          }
          
          updatedNodesConfig[0] = firstNode;
          data.nodes_config = updatedNodesConfig;
        }
      }
      return;
    }
    
    // Regular slider handling
    setInputValues((prevValues: any) => {
      const updatedValues = [...prevValues];
      updatedValues[index] = value;
      return updatedValues;
    });

    if (!data.input_params) {
      data.input_params = [];
    }
    const updatedInputParams = [...data.input_params];
    updatedInputParams[index] = {
      ...updatedInputParams[index],
      input: value
    };
    data.input_params = updatedInputParams;
  };

  const handleDropdownChange = (index: any, value: any) => {
    // Handle supervisor configuration fields (negative indices)
    if (index < 0) {
      if (data?.agent_type === "custom-supervisor" && data?.supervisor_config) {
        const updatedSupervisorConfig = { ...data.supervisor_config };
        
        switch (index) {
          case -1: // Model
            updatedSupervisorConfig.model = { input: value };
            break;
          case -4: // Tools
            updatedSupervisorConfig.tools = Array.isArray(value) ? value : [];
            break;
        }
        
        data.supervisor_config = updatedSupervisorConfig;
      }
      return;
    }
    
    // Regular dropdown handling
    const updatedValues = [...inputValues];
    updatedValues[index] = value;
    setInputValues(updatedValues);

    if (!data.input_params) {
      data.input_params = [];
    }
    const updatedInputParams = [...data.input_params];
    updatedInputParams[index] = {
      ...updatedInputParams[index],
      input: value
    };
    data.input_params = updatedInputParams;
  };

  const handleSystemPromptChange = (event: any) => {
    const newPrompt = event.target.value;
    setSystemPrompt(newPrompt);
    
    // Handle supervisor pattern
    if (data?.agent_type === "custom-supervisor" && data?.supervisor_config) {
      data.supervisor_config.system_prompt = newPrompt;
    } 
    // Handle sequential pattern - update the first node config
    else if (data?.agent_type === "custom-sequential" && data?.nodes_config && data.nodes_config.length > 0) {
      const updatedNodesConfig = [...data.nodes_config];
      updatedNodesConfig[0] = { ...updatedNodesConfig[0], system_prompt: newPrompt };
      data.nodes_config = updatedNodesConfig;
    }
    // Handle regular agents
    else {
      data.system_prompt = newPrompt;
    }
  };

  const handleUnhideInput = (index: number) => {
    const updatedHiddenInput = hiddenInput.filter((_: any, i: any) => i !== index);
    setHiddenInput(updatedHiddenInput);

    if (data.input_params && hiddenInput[index]) {
      const inputIndex = data.input_params.findIndex((input: any) => input.title === hiddenInput[index].title);
      if (inputIndex !== -1) {
        delete data.input_params[inputIndex].is_hidden;
      }
    }
    setInputValues([...inputValues]);
  };

  const handleApplyCondition = (newConditions: any) => {
    if (newConditions && Array.isArray(newConditions)) {
      data.conditions = newConditions;
      setConditions(newConditions);
    }
  };

  const onAddCondition = () => {
    const newCondition = {
      filter_type: "data",
      source_step: 1,
      field: "",
      operator: "==",
      value: ""
    };

    handleApplyCondition([...(data.conditions || []), newCondition]);

  }

  const onRemoveCondition = (index: number) => {
    if (!Array.isArray(data.conditions)) return;
    const updatedConditions = data.conditions.filter((_: any, i: number) => i !== index);
    handleApplyCondition(updatedConditions);
  }

  const sourceNodesRef = useRef<any[]>([]);

  // Update source nodes whenever the toolbar opens so conditions always use latest edges.
  const updateSourceNodes = useCallback(() => {
    const sources = findSourceNodes(node?.id);
    sourceNodesRef.current = sources;
    setSourceNodes(sources);
  }, [findSourceNodes, node?.id]);

  useEffect(() => {
    if (openNodeToolbar) {
      updateSourceNodes();
    }
  }, [openNodeToolbar, updateSourceNodes]);

  // Ensure data has step property for workflow tracking
  useEffect(() => {
    if (data && node?.id) {
      data.step = parseInt(node.id) || 1;
    }
  }, [data, node?.id]);

  const emptyInputCount = useMemo(() => 
    inputValues.filter((value: any) => (typeof value === "string" ? value.trim() === "" : !value)).length,
    [inputValues]
  );

  const emptyFieldTitles = useMemo(() => 
    (data.input_params || [])
      .filter((_: any, index: any) =>
        typeof inputValues[index] === "string" ? inputValues[index].trim() === "" : !inputValues[index]
      )
      .map((param: any) => param?.title),
    [inputValues, data.input_params]
  );

  useEffect(() => {
    const hiddeninput = data?.input_params ? data.input_params.filter((item: any) => item?.is_hidden) : [];
    setHiddenInput(hiddeninput);
  }, []);

  // useEffect(() => {
  //   if (Array.isArray(data.condition) && data.condition.length > 0) {
  //     const userAddedCondition = data.condition.find((c: any) => c.user_added);

  //     if (userAddedCondition) {
  //       setCondition(userAddedCondition);
  //     }
  //   }
  // }, [data.condition]);

  useEffect(() => {

    if (data?.type === "agents") {
      const llmConnections = cookieUtils.getJSON("llmConnections") || [];
      const parsedConnections = llmConnections.map((connection: any) => connection.name);

      // Initialize input_params if it doesn't exist
      if (!data.input_params) {
        data.input_params = [];
      }

      // Find if there's already a model input
      const modelInputIndex = data.input_params.findIndex((input: any) => input.name === "model");

      // If model input exists, update its values but preserve the existing selection
      if (modelInputIndex !== -1) {
        const updatedInputParams = [...data.input_params];
        const existingInput = updatedInputParams[modelInputIndex].input;

        // Preserve the existing selection if it's valid, otherwise set to first available model
        const preservedInput = existingInput && parsedConnections.includes(existingInput)
          ? existingInput
          : parsedConnections.length > 0 ? parsedConnections[0] : "";

        updatedInputParams[modelInputIndex] = {
          ...updatedInputParams[modelInputIndex],
          values: parsedConnections,
          input: preservedInput
        };

        data.input_params = updatedInputParams;
        setInputValues(updatedInputParams.map((param: any) => param.input || ""));
      }
      // If no model input exists, add a new one
      else {
        const newModelInput = {
          name: "model",
          input: parsedConnections.length > 0 ? parsedConnections[0] : "",
          title: "LLM Model",
          values: parsedConnections,
          field_type: "dropdown"
        };

        const updatedInputParams = [newModelInput, ...(data.input_params || [])];
        data.input_params = updatedInputParams;
        setInputValues(updatedInputParams.map((param: any) => param.input || ""));
      }
    }
  }, []);

  useEffect(() => {
    if (data?.type !== "agents") return;
    let cancelled = false;
    (async () => {
      try {
        const files = await listUserFiles();
        if (cancelled) return;
        if (!data.input_params) data.input_params = [];
        const paths = vaultFilePathsFromList(files);
        const merged = mergeFileNameDropdownValues(data.input_params, paths);
        if (merged === data.input_params) return;
        data.input_params = merged;
        setInputValues(merged.map((param: any) => param.input || ""));
      } catch {
        /* leave dropdown as stored in workflow */
      }
    })();
    return () => {
      cancelled = true;
    };
    // Intentionally once on mount (same as model dropdown effect above).
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div className="group/node relative">
      {/* Hover toolbar - appears above node like n8n */}
      <div className="absolute -top-10 left-1/2 -translate-x-1/2 flex items-center gap-1 bg-card border border-border rounded-lg shadow-lg px-1.5 py-1 opacity-0 group-hover/node:opacity-100 transition-all duration-200 z-50 pointer-events-none group-hover/node:pointer-events-auto">
        <button
          onClick={(e) => { e.stopPropagation(); if (node.selected) { updateSourceNodes(); setOpenNodeToolbar(true); } else { pendingToolbarOpen.current = true; setNodes(nds => nds.map(n => ({ ...n, selected: n.id === node?.id }))); updateSourceNodes(); } }}
          className="p-1.5 rounded-md hover:bg-muted transition-colors text-muted-foreground hover:text-foreground"
          title="Settings"
        >
          <Settings className="h-3.5 w-3.5" />
        </button>
        <div className="w-px h-4 bg-border" />
        <button
          onClick={(e) => { e.stopPropagation(); handleDeleteClick(); }}
          className="p-1.5 rounded-md hover:bg-destructive/10 transition-colors text-muted-foreground hover:text-destructive"
          title="Delete node"
        >
          <Trash2 className="h-3.5 w-3.5" />
        </button>
        {/* Invisible bridge to prevent hover gap */}
        <div className="absolute -bottom-3 left-0 right-0 h-3" />
      </div>

      <div className={`
        relative bg-card rounded-xl border-2 transition-all duration-200 min-w-[220px] max-w-[260px]
        ${node.selected 
          ? "border-primary shadow-[0_0_0_2px_hsl(var(--primary)/0.15)] scale-[1.02]" 
          : "border-border/60 shadow-md hover:shadow-lg hover:border-border"}
      `}>
        {/* Colored top accent bar */}
        {/* Colored top accent bar */}
        <div className={`h-1.5 rounded-t-[10px] bg-primary`} />

        <EmptyFieldsWarning emptyInputCount={emptyInputCount} emptyFieldTitles={emptyFieldTitles} />

        <div className="p-3">
          <NodeHeader
            data={data}
            onOpenNodeToolbar={() => {
              updateSourceNodes();
              setOpenNodeToolbar(true);
            }}
            onDeleteClick={handleDeleteClick}
            isPatternExpanded={isPatternExpanded}
            onTogglePatternWorkers={onTogglePatternWorkers}
          />
        </div>

        {node.selected && (
          <NodeToolbarRefactored
            isOpen={openNodeToolbar}
            onOpenChange={setOpenNodeToolbar}
            data={data}
            node={node}
            loading={loading}
            isSwitchOn={isSwitchOn}
            setIsSwitchOn={setIsSwitchOn}
            outputResult={outputResult}
            exicutedResult={exicutedResult}
            executionError={executionError}
            inputValues={inputValues}
            handleInputChange={handleInputChange}
            handleDropdownChange={handleDropdownChange}
            handleSliderChange={handleSliderChange}
            systemPrompt={systemPrompt}
            handleSystemPromptChange={handleSystemPromptChange}
            handleTest={handleTest}
            sourceNodes={sourceNodes}
            conditions={conditions}
            handleApplyCondition={handleApplyCondition}
            onAddCondition={onAddCondition}
            onRemoveCondition={onRemoveCondition}
            interrupt={interrupt}
            evaluatorSwitch={evaluatorSwitch}
            rules={rules}
            outputType={outputType}
            handleInterrupt={handleIntterupt}
            handleEvaluatorSwitch={handleEvaluatorSwitch}
            handleAddRule={handleAddRule}
            handleDeleteRule={handleDeleteRule}
            handleInputruleChange={handleInputruleChange}
            handleOutputType={handleOutputType}
            handleDeleteOutputType={handleDeleteOutputType}
            handleInputOutputChanges={handleInputOutputChanges}
            hiddenInput={hiddenInput}
            onUnhideInput={handleUnhideInput}
            onDelete={handleDeleteClick}
          />
        )}

        <DeleteDialog
          title={"Are you absolutely sure?"}
          description={"This action cannot be undone. This will delete the currrent and susequent nodes."}
          deleteDialogOpen={isDeleteDialogOpen}
          setDeleteDialogOpen={setIsDeleteDialogOpen}
          confirmDelete={confirmDelete}
          cancelDelete={cancelDelete}
        />

        <Handle
          type="target"
          position={Position.Left}
          id="b"
          className="!w-2 !h-2 !bg-muted-foreground/30 !border-0 !rounded-full"
        />
        <Handle
          type="source"
          position={Position.Right}
          id="a"
          className="!w-2 !h-2 !bg-muted-foreground/30 !border-0 !rounded-full"
        />
      
        {/* Bottom handle for patterns to connect to workers */}
        {((data?.agent_type === "custom-supervisor" && data?.workers_config) || 
          (data?.agent_type === "custom-sequential" && data?.nodes_config)) && (
          <Handle
            type="source"
            position={Position.Bottom}
            id="pattern-workers"
            className="!w-2 !h-2 !bg-muted-foreground/30 !border-0 !rounded-full"
          />
        )}
      </div>
    </div>
  );
};

export default CustomNode;
