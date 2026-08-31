import { Handle, Position, useReactFlow } from '@xyflow/react'
import React, { useEffect, useState } from 'react'
import DeleteDialog from '../DeleteDialog'
import { useToast } from '@/hooks/use-toast'
import EmptyFieldsWarning from '../customnode/EmptyFieldsWarning'
import { exicutePartialRecipe } from '@/app/services/recipe'
import { CircleStop } from 'lucide-react'
import NodeToolbar from '../customnode/NodeToolbarRefactored'

const ForLoopEndNode = ({ data, node, onDelete, findSourceNodes, allNodes, isHistory }: any) => {
  const [inputValues, setInputValues] = useState(data.input_params.map((param: any) => param.input || ""));
  const [systemPrompt, setSystemPrompt] = useState(data?.system_prompt || "");

  const { toast } = useToast();
  const [sourceNodes, setSourceNodes] = useState([]);
  const [emptyFieldTitles, setEmptyFieldTitles] = useState<string[]>([]);
  const [emptyInputCount, setEmptyInputCount] = useState(0);
  const [hiddenInput, setHiddenInput] = useState<any[]>([]);

  const [isSwitchOn, setIsSwitchOn] = useState(false);
  const [rules, setRules] = useState<any>(data?.rules);
  const [outputType, setOutputType] = useState<any>(data?.outputType || data?.output_params);
  const [interrupt, setInterrupt] = useState(data?.interrupt);
  const [evaluatorSwitch, setEvaluatorSwitch] = useState(data?.evaluatorSwitch);
  const [isDeleteDialogOpen, setIsDeleteDialogOpen] = useState(false);
  const [openNodeToolbar, setOpenNodeToolbar] = useState(false);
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

  // Add state for paired highlight without modifying node selection
  const [isPairedNodeSelected, setIsPairedNodeSelected] = useState(false);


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
    setInputValues((prevValues: any) => {
      const updatedValues = [...prevValues];
      updatedValues[index] = value;
      return updatedValues;
    });

    const updatedInputParams = [...data.input_params];
    updatedInputParams[index] = {
      ...updatedInputParams[index],
      input: value
    };
    data.input_params = updatedInputParams;
  };

  const handleSliderChange = (index: any, event: any) => {
    const { value } = event.target;
    setInputValues((prevValues: any) => {
      const updatedValues = [...prevValues];
      updatedValues[index] = value;
      return updatedValues;
    });

    const updatedInputParams = [...data.input_params];
    updatedInputParams[index] = {
      ...updatedInputParams[index],
      input: value
    };
    data.input_params = updatedInputParams;
  };

  const handleDropdownChange = (index: any, value: any) => {
    const updatedValues = [...inputValues];
    updatedValues[index] = value;
    setInputValues(updatedValues);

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
    data.system_propmt = newPrompt;
  };

  const handleUnhideInput = (index: number) => {
    const updatedHiddenInput = hiddenInput.filter((_: any, i: any) => i !== index);
    setHiddenInput(updatedHiddenInput);

    const inputIndex = data.input_params.findIndex((input: any) => input.title === hiddenInput[index].title);
    if (inputIndex !== -1) {
      delete data.input_params[inputIndex].is_hidden;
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

  useEffect(() => {
    setSourceNodes(findSourceNodes(node?.id));
  }, [node?.id, findSourceNodes]);

  useEffect(() => {
    const count = inputValues.filter((value: any) => (typeof value === "string" ? value.trim() === "" : !value)).length;
    setEmptyInputCount(count);
    const emptyFields = data.input_params
      .filter((_: any, index: any) =>
        typeof inputValues[index] === "string" ? inputValues[index].trim() === "" : !inputValues[index]
      )
      .map((param: any) => param?.title);
    setEmptyFieldTitles(emptyFields);
  }, [inputValues, data.input_params]);

  useEffect(() => {
    const hiddeninput = data?.input_params ? data.input_params.filter((item: any) => item?.is_hidden) : [];
    setHiddenInput(hiddeninput);
  }, []);


  // Get nodes from React Flow
  const { getNodes } = useReactFlow();

  // Check if paired node is selected
  useEffect(() => {
    if (!data.startNodeId) return;

    // Find the start node and check if it's selected
    const nodes = getNodes();
    const pairedNode = nodes.find(n => n.id === data.startNodeId);

    if (pairedNode && pairedNode.selected) {
      setIsPairedNodeSelected(true);
    } else {
      setIsPairedNodeSelected(false);
    }
  }, [data.startNodeId, getNodes]);

  return (
    <div className="relative w-20 h-20">
      <EmptyFieldsWarning emptyInputCount={emptyInputCount} emptyFieldTitles={emptyFieldTitles} />
      <div className={`w-full h-full bg-card border-2 shadow-xl flex items-center justify-center rounded-full 
        ${(node.selected || isPairedNodeSelected) ? "border-primary" : ""}`}>
        <div className='flex flex-col items-center gap-2'>
          <CircleStop height="28" width="28" onClick={() => setOpenNodeToolbar(true)} />
          {/* <RotateCw height="28" width="28" onClick={() => setOpenNodeToolbar(true)} /> */}
          {/* <p className="text-lg text-center font-bold text-card-foreground cursor-pointer" onClick={() => setOpenNodeToolbar(true)}>{data?.name}</p>
          <p className=" font-bold text-gray-500">STEP: {data?.step}</p>
          <TrashIcon onClick={handleDeleteClick} height="28" width="28" /> */}
        </div>

        {node.selected && (
          <NodeToolbar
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
            isDisabled={isHistory}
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
      </div>


      <Handle
        type="target"
        id="a"
        position={Position.Left}
        style={{
          top: '50%',
          width: '12px',
          height: '12px',
          background: '#555',
        }}
      />

      <Handle
        type="source"
        id="b"
        position={Position.Right}
        style={{
          top: '50%',
          width: '12px',
          height: '12px',
          background: '#555',
        }}
      />


      {/* <Handle
        type="source"
        id="false"
        position={Position.Right}
        style={{
          top: '40%',
          width: '12px',
          height: '12px',
          background: 'red',
        }}

      />
      <span className="absolute text-[10px] right-[-40px] top-[25%]">End</span>


      <Handle
        type="source"
        id="true"
        position={Position.Right}
        style={{
          top: '60%',
          width: '12px',
          height: '12px',
          background: 'green',
        }}
      />
      <span className="absolute text-[10px] right-[-38px] top-[65%]">Start</span> */}

    </div>
  )
}

export default ForLoopEndNode
