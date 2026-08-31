"use client";
import { Handle, Position } from "@xyflow/react";
import { CheckCircledIcon, CrossCircledIcon, MinusCircledIcon, PlayIcon } from "@radix-ui/react-icons";
import "@xyflow/react/dist/style.css";
import { Separator } from "@/components/ui/separator";
import { marked } from "marked";
import { useEffect, useState } from "react";
import { exicuteRecipe, getStepwiseOutput } from "@/app/services/recipe";
import { Button } from "@/components/ui/button";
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

const HistoryForLoopNode = ({ data, node, selectedHistory, nodes, findSourceNodes, setSelectedRecipe }: any) => {
  const [inputValues, setInputValues] = useState(data.input_params.map((param: any) => param.input || ""));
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

  const handleSelectStepOutput = (historyId: string, step: string) => {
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

  const handleInputChange = (index: number, event: any) => {
    const { type, value, files } = event.target;

    setInputValues((prevValues: any) => {
      const updatedValues = [...prevValues];
      if (type === "file" && files.length > 0) {
        updatedValues[index] = files[0].name;
        setFile(files[0]);
      } else if (type !== "file") {
        updatedValues[index] = value;
      }
      return updatedValues;
    });

    const updatedInputParams = [...data.input_params];
    updatedInputParams[index] = {
      ...updatedInputParams[index],
      input: type === "file" ? `static/${files[0].name.replaceAll(" ", "")}` : value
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
    <div className="relative w-32 h-32">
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

      <div className="w-full h-full bg-card border-2 shadow-xl flex items-center justify-center rounded-full">
        <div
          className="flex flex-col items-center gap-2"
          onClick={() => {
            handleSelectStepOutput(selectedHistory?.id, data?.step);
            findSourceNodes(node?.id);
            setOpenNodeToolbar(true);
          }}
        >
          <p className="text-lg text-center font-bold text-card-foreground">{data?.name}</p>
          <p className="font-bold text-gray-500">STEP: {data?.step}</p>
        </div>

        <Dialog open={openNodeToolbar} onOpenChange={setOpenNodeToolbar}>
          <DialogContent className="sm:max-w-[700px] bg-popover">
            <DialogHeader>
              <DialogTitle className="font-bold text-xl">{data?.name}</DialogTitle>

              <DialogDescription>
                <ScrollArea className="overflow-y-auto max-h-[400px]">
                  {isSwitchOn ? (
                    <>
                      <label className="font-semibold text-lg text-popover-foreground">Output:</label>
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
                          <label className="font-semibold text-md text-black">Error:</label>
                          <p className="text-md text-red-500">{selectedHistory?.error}</p>
                        </div>
                      )}
                    </>
                  ) : (
                    <>
                      <Separator className="mt-2" />
                      <div className="flex items-center gap-2">
                        <span className="font-semibold">Note: </span>
                        <span className="text-sm text-yellow-600">
                          Please use # symbol to pick previous step output
                        </span>
                      </div>
                      {data?.input_params &&
                        data?.input_params.map(
                          (input: any, index: number) =>
                            !input.is_hidden && (
                              <div key={index} className="mt-2 p-2">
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
                                  <ul className="absolute mt-1 w-72 shadow-lg max-h-60 overflow-auto rounded-lg z-10 bg-popover">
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
                    </>
                  )}
                </ScrollArea>
              </DialogDescription>
            </DialogHeader>

            <div className="items-center p-2 space-x-2 py-2 border-t flex justify-between">
              <div className="w-1/2">
                {outputResult && (
                  <Button variant="ghost" onClick={() => setIsSwitchOn((prev) => !prev)} className="text-lg font-bold">
                    {isSwitchOn ? "Back" : "View Output"}
                  </Button>
                )}
              </div>
              <div>
                {getStepStatus(selectedHistory?.stepwise_status, data?.step) === "interrupted" && (
                  <div className="flex gap-4">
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
        type="target"
        id="for-input"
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
      <span className="absolute text-[10px] right-[-38px] top-[65%]">Start</span>
    </div>
  );
};

export default HistoryForLoopNode;
