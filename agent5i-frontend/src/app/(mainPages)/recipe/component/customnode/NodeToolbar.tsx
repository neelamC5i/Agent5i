import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
// import ConditionSection from "./ConditionSection";
import RenderInputField from "../customnode/RenderInputField";
import HiddenInputs from "./HiddenInputs";
import SystemPromptEditor from "./SystemPromptEditor";
import TestAgent from "../TestAgent";
import AgentRules from "./AgentRules";
import OutputStructure from "./OutputStructure";
import NodeSettings from "./NodeSettings";
import { cn } from "@/lib/utils";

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
  isDisabled?: boolean;
}

const NodeToolbar = ({
  isOpen,
  onOpenChange,
  data,
  node,
  loading,
  isSwitchOn,
  setIsSwitchOn,
  outputResult,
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
  isDisabled = false
}: NodeToolbarProps) => {
  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-[700px] bg-popover">
        <DialogHeader>
          <DialogTitle className="font-bold text-xl">{data?.name || data?.agent_name}</DialogTitle>

          <DialogDescription>
            <ScrollArea className="overflow-y-auto max-h-[400px]">
              {isSwitchOn ? (
                <>
                  <label className="font-semibold text-lg text-popover-foreground">Output:</label>
                  <TestAgent exicutedResult={exicutedResult} executionError={executionError} selectedNode={node?.id} />
                </>
              ) : (
                <>
                  <NodeSettings
                    interrupt={interrupt}
                    evaluatorSwitch={evaluatorSwitch}
                    hasEvaluator={data?.type === "agents"}
                    onInterruptChange={handleInterrupt}
                    onEvaluatorChange={handleEvaluatorSwitch}
                    disabled={isDisabled}
                  />

                  {/* <ConditionSection initialCondition={condition} onConditionChange={handleApplyCondition} isDisabled={isDisabled} /> */}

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
                              previousSteps={sourceNodes}
                              isDisabled={isDisabled}
                            />
                            <Separator className="mt-2" color="black" />
                          </div>
                        )
                    )}

                  {data?.type === "agents" && !isSwitchOn && (
                    <>
                      <AgentRules
                        rules={rules}
                        onAddRule={handleAddRule}
                        onDeleteRule={handleDeleteRule}
                        onRuleChange={handleInputruleChange}
                        isDisabled={isDisabled}
                      />
                      <OutputStructure
                        outputTypes={outputType}
                        onAddOutputType={handleOutputType}
                        onDeleteOutputType={handleDeleteOutputType}
                        onOutputTypeChange={handleInputOutputChanges}
                        isDisabled={isDisabled}
                      />
                    </>
                  )}

                  <HiddenInputs hiddenInputs={hiddenInput} onUnhideInput={onUnhideInput} />

                  {data?.system_prompt && (
                    <SystemPromptEditor systemPrompt={systemPrompt} onSystemPromptChange={handleSystemPromptChange} />
                  )}
                </>
              )}
            </ScrollArea>
          </DialogDescription>
        </DialogHeader>

        <div className="items-center p-2 space-x-2 py-2 border-t flex justify-between">
          <div className="w-1/2">
            {outputResult && (
              <Button variant="ghost" onClick={() => setIsSwitchOn(!isSwitchOn)} className="text-lg font-bold">
                {isSwitchOn ? "Back" : "View Output"}
              </Button>
            )}
          </div>

          {!isSwitchOn && (
            <div className="flex items-center space-x-4">
              <Button
                className="bg-primary text-primary-foreground font-bold rounded-xl min-w-[100px] flex items-center justify-center"
                onClick={handleTest}
              >
                {loading && (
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
                {loading ? "Running..." : "Test"}
              </Button>
              <Button
                className="bg-primary text-primary-foreground font-bold rounded-xl min-w-[100px]"
                onClick={() => onOpenChange(false)}
              >
                Ok
              </Button>
            </div>
          )}
        </div>
      </DialogContent>
    </Dialog>
  );
};

export default NodeToolbar;
