"use client";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Handle, Position } from "@xyflow/react";
import { CheckCircledIcon, CrossCircledIcon, MinusCircledIcon, PlayIcon } from "@radix-ui/react-icons";
import "@xyflow/react/dist/style.css";
import { Separator } from "@/components/ui/separator";
import { marked } from "marked";
import { useEffect, useState } from "react";
import { exicuteRecipe, getStepwiseOutput } from "@/app/services/recipe";
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Button } from "@/components/ui/button";
import { MinusCircleIcon } from "lucide-react";
import RenderInputField from "../customnode/RenderInputField";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { ScrollArea } from "@/components/ui/scroll-area";
import { useToast } from "@/hooks/use-toast";
import RerunDialog from "./rejectRerunDialog";
import { useRouter } from "next/navigation";

function getStepStatus(stepwiseStatus: any[], stepNumber: number): string | undefined {
  if (!stepwiseStatus || stepwiseStatus.length === 0) return undefined;
  const entries = stepwiseStatus.filter((s: any) => s.step === stepNumber);
  return entries.length > 0 ? entries[entries.length - 1]?.status : undefined;
}

const HistoryCustomNode = ({ data, node, selectedHistory, nodes, findSourceNodes, setSelectedRecipe }: any) => {
  const [inputValues, setInputValues] = useState(data.input_params.map((param: any) => param.input || ""));
  const [rules, setRules] = useState<any>(data?.rules);
  const [outputType, setOutputType] = useState<any>(data?.outputType);
  const [systemPrompt, setSystemPrompt] = useState(data?.system_prompt || "");
  const [openNodeToolbar, setOpenNodeToolbar] = useState(false);
  const [exicutedResult, setExicutedResult] = useState("");
  const [outputResult, setOutputResult] = useState(false);
  const [isSwitchOn, setIsSwitchOn] = useState(false);
  const [focusedIndex, setFocusedIndex] = useState("");
  const [sourceNodes, setSourceNodes] = useState([]);
  const [openStepList, setOpenStepList] = useState(false);
  const [file, setFile] = useState();
  const [openRerunDialog, setOPenRerunDialog] = useState(false);
  const { toast } = useToast();
  const router = useRouter();

  const handleAddRule = () => {
    setRules([...rules, { rulename: "", ruleDescription: "" }]);
  };
  const handleOutputType = () => {
    setOutputType([...outputType, { outputKey: "", outputKeyType: "", outputDesciption: "" }]);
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

  const handleSelectStepOutput = (historyId: string, step: string) => {
    // setLoading(true);

    try {
      getStepwiseOutput(historyId, step)
        .then((response) => {
          setExicutedResult(response?.result.slice(0, 10000));
        })
        .catch((error) => {
          console.error("Error fetching recipes:", error);
        });
    } finally {
      setOutputResult(true);
    }
  };
  const handleSystemPromptChange = (event: any) => {
    const newPrompt = event.target.value;
    setSystemPrompt(newPrompt);
    data.system_propmt = newPrompt;
  };
  const handleInputChange = (index: number, event: any) => {
    const { type, value, files } = event.target;

    setInputValues((prevValues: any) => {
      const updatedValues = [...prevValues];
      if (type === "file" && files.length > 0) {
        updatedValues[index] = files[0].name; // Store file name
        setFile(files[0]);
      } else if (type !== "file") {
        updatedValues[index] = value; // Update for non-file inputs
      }
      return updatedValues;
    });

    const updatedInputParams = [...data.input_params];
    updatedInputParams[index] = {
      ...updatedInputParams[index],
      input: type === "file" ? `static/${files[0].name.replaceAll(" ", "")}` : value // Store file object or value
    };
    data.input_params = updatedInputParams;

    if (type !== "file") {
      setOpenStepList(value.endsWith("#"));
    }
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

  const handleSelectStep = (index: number, stepValue: any) => {
    const newValues = [...inputValues];
    newValues[index] = `${newValues[index]}${stepValue}`;
    setInputValues(newValues);
    data.input_params[index].input = newValues[index];
    setOpenStepList(false);
  };
  useEffect(() => {
    setSourceNodes(findSourceNodes(node?.id));
  }, [node?.id, findSourceNodes]);
  const disableinputField = getStepStatus(selectedHistory?.stepwise_status, data?.step) === "interrupted";
  function updateInterrupt(data: any, stepToUpdate: any) {
    return data.map((item: any) => {
      if (item.data.step === stepToUpdate) {
        return {
          ...item,
          data: {
            ...item.data,
            interrupt: false
          }
        };
      }
      return item;
    });
  }
  const handleContinue = async (step: any) => {
    setSelectedRecipe(null);
    router.back();
    toast({
      title: "Orchestrator Resumed Successfully",
      description: "The recipe has been Resumed successfully.",
      variant: "success",
      duration: 2000
    });
    const filteredNodes = updateInterrupt(nodes, step);
    const interruptedFormData = new FormData();
    const payload = JSON.stringify({
      exec_history_id: selectedHistory.id,
      step: step,
      data: filteredNodes
    });
    interruptedFormData.append("data", payload);
    if (file) {
      interruptedFormData.append("file", file);
    }

    try {
      const response = await exicuteRecipe(interruptedFormData);
      if (response.ok) {
        const responseJson = await response.json();
        if (responseJson?.message?.success) {
          toast({
            title: "Orchestrator Executed Successfully",
            description: "The recipe has been Executed successfully.",
            variant: "success",
            duration: 2000
          });
        } else {
          setSelectedRecipe(null);
          toast({
            title: "Execution Failed",
            description: responseJson?.error,
            variant: "destructive",
            duration: 4000
          });
        }
      } else {
        setSelectedRecipe(null);
        const data = await response.json();
        toast({
          title: "Execution Failed",
          description: data?.detail,
          variant: "destructive",
          duration: 4000
        });
      }
    } catch (error) {
      setSelectedRecipe(null);

      toast({
        title: "Execution Failed",
        description: "There was an error executing the recipe.",
        variant: "destructive",
        duration: 4000
      });
    }
  };

  return (
    <div className={`bg-card shadow-xl rounded-lg border-2 border-l-[24px] p-2`}>
      {getStepStatus(selectedHistory?.stepwise_status, data?.step) === "success" ? (
        <span className="absolute top-0 right-0 transform translate-x-1/2 -translate-y-1/2 bg-green-500 text-white text-xs font-semibold rounded-full w-7 h-7 flex items-center justify-center">
          <CheckCircledIcon width="24" height="24" />
        </span>
      ) : getStepStatus(selectedHistory?.stepwise_status, data?.step) === "interrupted" ? (
        <span className="absolute top-0 right-0 transform translate-x-1/2 -translate-y-1/2 bg-primary text-white text-xs font-semibold rounded-full w-7 h-7 flex items-center justify-center">
          <PlayIcon width="20" height="20" />
        </span>
      ) : getStepStatus(selectedHistory?.stepwise_status, data?.step) ? (
        <span className="absolute top-0 right-0 transform translate-x-1/2 -translate-y-1/2 bg-red-500 text-white text-xs font-semibold rounded-full w-7 h-7 flex items-center justify-center">
          <CrossCircledIcon width="24" height="24" />
        </span>
      ) : (
        <span className="absolute top-0 right-0 transform translate-x-1/2 -translate-y-1/2 bg-gray-500 text-white text-xs font-semibold rounded-full w-7 h-7 flex items-center justify-center">
          <MinusCircledIcon width="24" height="24" />
        </span>
      )}
      <div>
        <div
          className=" flex items-center gap-4  w-full"
          onClick={() => {
            handleSelectStepOutput(selectedHistory?.id, data?.step);
            findSourceNodes(node?.id);
            setOpenNodeToolbar(true);
          }}
        >
          <div
            className="bg-gray-100 h-16 w-16 rounded-full flex justify-center items-center border-2 border-primary bg-cover bg-center"
            style={{
              backgroundImage: `url(${data.image_url})`,
              backgroundSize: "cover",
              backgroundRepeat: "no-repeat"
            }}
          ></div>
          <p className="text-lg font-bold text-card-foreground">{data?.name || data?.agent_name}</p>
        </div>
        <div className=" flex justify-center gap-8 items-center ">
          <p className="text-lg font-bold text-gray-500">STEP: {data?.step}</p>
        </div>
        <Dialog open={openNodeToolbar} onOpenChange={setOpenNodeToolbar}>
          <DialogContent className="sm:max-w-[700px] bg-popover  ">
            <DialogHeader>
              <DialogTitle className="font-bold text-xl ">{data?.name || data?.agent_name}</DialogTitle>

              <DialogDescription>
                <ScrollArea className="  overflow-y-auto max-h-[400px]">
                  {/* This is the Output component */}
                  {isSwitchOn ? (
                    <>
                      <label className="font-semibold text-lg text-popover-foreground ">Output:</label>
                      {exicutedResult && (
                        <div className="mt-2 border-t-2">
                          <div>
                            <p
                              style={{
                                wordWrap: "break-word",
                                whiteSpace: "pre-wrap"
                              }}
                              dangerouslySetInnerHTML={{
                                __html: marked(exicutedResult.slice(0, 5000))
                              }}
                            ></p>
                          </div>
                        </div>
                      )}
                      {getStepStatus(selectedHistory?.stepwise_status, data?.step) === "failed" && (
                        <div className="mt-2 p-2 border-2">
                          <label className="font-semibold text-md  text-black">Error:</label>
                          <p className="text-md text-red-500">{selectedHistory?.error}</p>
                        </div>
                      )}
                    </>
                  ) : (
                    <>
                      <Separator className="mt-2" />
                      <div className=" flex items-center gap-2">
                        <span className="font-semibold ">Note: </span>
                        <span className="text-sm text-yellow-600">
                          {" "}
                          Please use # symbol to pick previous step output
                        </span>
                      </div>
                      {data?.input_params &&
                        data?.input_params.map(
                          (input: any, index: number) =>
                            !input.is_hidden && (
                              <div key={index} className="mt-2 p-2 ">
                                <label className="font-semibold text-sm text-popover-foreground">{input.title}:</label>
                                <RenderInputField
                                  input={input}
                                  index={index}
                                  inputValues={inputValues}
                                  handleInputChange={handleInputChange}
                                  handleDropdownChange={handleDropdownChange}
                                  handleSliderChange={handleSliderChange}
                                  setFocusedIndex={setFocusedIndex}
                                  isDisabled={!disableinputField}
                                  isFileUploadEnabled={true}
                                />
                                <Separator className="mt-2" color="black" />
                                {inputValues[index] && openStepList && focusedIndex === index.toString() && (
                                  <ul className="absolute mt-1 w-72  shadow-lg max-h-60 overflow-auto rounded-lg z-10 bg-popover">
                                    {sourceNodes.map((stepValue: any) => (
                                      <li
                                        onClick={() => handleSelectStep(index, stepValue?.data?.step.toString())}
                                        key={stepValue}
                                        className="flex items-center p-2 hover:bg-blue-100 dark:hover:bg-blue-600 cursor-pointer"
                                      >
                                        <span className="flex-grow">Step: {stepValue?.data?.step}</span>
                                      </li>
                                    ))}
                                  </ul>
                                )}
                              </div>
                            )
                        )}

                      {data?.type === "agents" && (
                        <>
                          <div>
                            <Button variant="link" onClick={handleAddRule} disabled={!disableinputField}>
                              Add Rules
                            </Button>
                          </div>
                          <div className="m-2 space-y-2 ">
                            {rules?.map((rule: any, index: any) => (
                              <div key={index} className="flex space-x-2 items-center">
                                <Input
                                  type="text"
                                  value={rule.rulename}
                                  onChange={(e) => handleInputruleChange(index, "rulename", e.target.value)}
                                  placeholder="Rule Name"
                                  className="bg-gray-100 text-sm border-2 border-gray-100 p-2 rounded w-1/3"
                                />
                                <Input
                                  type="text"
                                  value={rule.ruleDescription}
                                  onChange={(e) => handleInputruleChange(index, "ruleDescription", e.target.value)}
                                  placeholder="Rule Description"
                                  className="bg-gray-100 text-sm border-2 border-gray-100 p-2 rounded"
                                />
                                <MinusCircleIcon
                                  className="w-1/8"
                                  color="red"
                                  onClick={() => handleDeleteRule(index)}
                                />
                              </div>
                            ))}
                          </div>
                          <div>
                            <Button variant="link" onClick={handleOutputType} disabled={!disableinputField}>
                              Add Output Structure
                            </Button>
                          </div>
                          <div className="m-2 space-y-2">
                            {outputType?.map((output: any, index: any) => (
                              <div key={index} className="flex space-x-2 items-center">
                                <Input
                                  type="text"
                                  value={output.outputKey}
                                  onChange={(e) => handleInputOutputChanges(index, "outputKey", e.target.value)}
                                  placeholder="Output Key"
                                  className="bg-gray-100 text-sm border-2 border-gray-100 p-2 rounded w-1/3"
                                />

                                <Select
                                  onValueChange={(value) => handleInputOutputChanges(index, "outputKeyType", value)}
                                  value={output.outputKeyType}
                                >
                                  <SelectTrigger className="w-1/5 bg-gray-100 ">
                                    <SelectValue placeholder="Select type" />
                                  </SelectTrigger>
                                  <SelectContent>
                                    <SelectGroup>
                                      <SelectItem value="str">Text</SelectItem>
                                      <SelectItem value="list">List</SelectItem>
                                      <SelectItem value="dict">Dict</SelectItem>
                                      <SelectItem value="bool">True/False</SelectItem>
                                      <SelectItem value="int">Number</SelectItem>
                                      <SelectItem value="float">Decimal</SelectItem>
                                    </SelectGroup>
                                  </SelectContent>
                                </Select>
                                <Input
                                  type="text"
                                  value={output.outputDesciption}
                                  onChange={(e) => handleInputOutputChanges(index, "outputDesciption", e.target.value)}
                                  placeholder="Output Description"
                                  className="bg-gray-100 text-sm border-2 border-gray-100 p-2 rounded "
                                />
                                <MinusCircleIcon
                                  className=" w-1/10"
                                  color="red"
                                  onClick={() => handleDeleteOutputType(index)}
                                />
                              </div>
                            ))}
                          </div>
                          <div className="mt-10">
                            <label className="font-semibold text-md text-popover-foreground">Prompt:</label>
                            <Textarea
                              disabled
                              placeholder="Give the model instructions and context."
                              className="h-[100px] text-md "
                              style={{ width: "100%" }}
                            />
                          </div>
                        </>
                      )}

                      {data?.system_prompt && (
                        <div className="p-2">
                          <label className="font-semibold text-sm text-popover-foreground">System Prompt:</label>
                          <Textarea
                            disabled
                            value={systemPrompt}
                            onChange={handleSystemPromptChange}
                            style={{ width: "100%" }}
                            className="text-sm rounded h-[100px]"
                          />
                        </div>
                      )}
                    </>
                  )}
                </ScrollArea>
              </DialogDescription>
            </DialogHeader>

            <div className="items-center p-2 space-x-2 py-2 border-t flex justify-between">
              <div className="w-1/2">
                {outputResult && (
                  <Button variant="ghost" onClick={() => setIsSwitchOn((prev) => !prev)} className=" text-lg font-bold">
                    {isSwitchOn ? "Back" : "View Output"}
                  </Button>
                )}
              </div>
              <div>
                {getStepStatus(selectedHistory?.stepwise_status, data?.step) === "interrupted" && (
                  <div className="flex gap-4 ">
                    <Button
                      size="sm"
                      className="rounded-lg"
                      onClick={() => setOPenRerunDialog(true)}
                      variant="destructive"
                    >
                      Reject & Rerun
                    </Button>
                    <Button size="sm" className="rounded-lg" onClick={() => handleContinue(data?.step)}>
                      Approve & Continue
                    </Button>
                  </div>
                )}
              </div>
            </div>
            <RerunDialog
              openRerunDialog={openRerunDialog}
              setOPenRerunDialog={setOPenRerunDialog}
              totalStep={data?.step}
              selectedHistory={selectedHistory}
              setSelectedRecipe={setSelectedRecipe}
              file={file}
              nodes={nodes}
            />
          </DialogContent>
        </Dialog>
      </div>

      <Handle
        type="source"
        position={Position.Right}
        id="a"
        style={{ background: "#c6c6c6", width: "10px", height: "10px" }}
      />
      <Handle
        type="target"
        position={Position.Left}
        id="b"
        style={{ background: "#c6c6c6", width: "10px", height: "10px" }}
      />
    </div>
  );
};

export default HistoryCustomNode;
