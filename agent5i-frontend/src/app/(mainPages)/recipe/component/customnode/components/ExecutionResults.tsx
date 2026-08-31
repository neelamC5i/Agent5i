import React from 'react';
import { ScrollArea } from "@/components/ui/scroll-area";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Expand, Copy, Check } from "lucide-react";

interface ExecutionResultsProps {
  currentStep: number;
  currentExecutionData: any;
  allCachedSteps: Record<number, any>;
  hasExecutionData: boolean;
  isSwitchOn: boolean;
  setIsSwitchOn: (value: boolean) => void;
  workflowId: string;
  data?: any;
  onClearCache: () => void;
  executionError?: string | null;
}

const ExecutionResults: React.FC<ExecutionResultsProps> = ({
  currentStep,
  currentExecutionData,
  allCachedSteps,
  hasExecutionData,
  workflowId,
  data,
  onClearCache,
  executionError
}) => {
  const [cacheUpdateTrigger, setCacheUpdateTrigger] = React.useState(0);
  const [outputModalOpen, setOutputModalOpen] = React.useState(false);
  const [selectedOutput, setSelectedOutput] = React.useState<any>(null);
  const [selectedStepInfo, setSelectedStepInfo] = React.useState<any>(null);
  const [copied, setCopied] = React.useState(false);

  // Force re-check of cache when execution data changes
  React.useEffect(() => {
    if (currentExecutionData) {
      const timer = setTimeout(() => {
        setCacheUpdateTrigger(prev => prev + 1);
      }, 150);
      return () => clearTimeout(timer);
    }
  }, [currentExecutionData]);

  // Custom hook to get step data from cache for any step
  const getStepDataFromCache = React.useCallback((stepNumber?: number) => {
    const targetStep = stepNumber || currentStep;
    let stepData = allCachedSteps[targetStep];
    
    if (!stepData || !stepData.inputs) {
      const cacheKey = 'workflow_executions';
      const cached = localStorage.getItem(cacheKey);
      
      if (cached) {
        try {
          const workflowExecutions = JSON.parse(cached);
          const workflowData = workflowExecutions[workflowId];
          if (workflowData && workflowData.steps && workflowData.steps[targetStep]) {
            const freshStepData = workflowData.steps[targetStep];
            stepData = {
              ...stepData,
              ...freshStepData,
              inputs: freshStepData.inputs || stepData?.inputs
            };
          }
        } catch (parseError) {
          console.error('JSON parse error for step', targetStep, ':', parseError);
        }
      }
    }
    return stepData;
  }, [allCachedSteps, currentStep, workflowId, cacheUpdateTrigger]);

  const openOutputModal = (output: any, stepInfo?: any) => {
    setSelectedOutput(output);
    setSelectedStepInfo(stepInfo);
    setOutputModalOpen(true);
  };

  const copyToClipboard = async (text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch (err) {
      console.error('Failed to copy:', err);
    }
  };

  if (!hasExecutionData) {
    return null;
  }

  const stepDataFromCache = getStepDataFromCache();

  return (
    <div className="border-t">
      <div className="p-4">
        <div className="flex items-center justify-between mb-3">
          <h3 className="font-semibold text-lg">Execution Results</h3>
          <div className="flex items-center gap-2">
            {Object.keys(allCachedSteps).length > 0 && (
              <Button 
                variant="ghost" 
                size="sm"
                onClick={onClearCache}
                className="text-xs text-destructive hover:text-destructive/80 hover:bg-destructive/10 px-2"
              >
                Clear
              </Button>
            )}
          </div>
        </div>

        {/* Error Display */}
        {executionError && (
          <div className="mb-4">
            <div className="bg-destructive/10 border border-destructive/20 p-3 rounded-lg">
              <div className="flex items-center gap-2 mb-2">
                <div className="w-5 h-5 bg-destructive rounded text-destructive-foreground text-xs flex items-center justify-center font-medium">
                  !
                </div>
                <span className="text-sm font-medium text-destructive">Execution Error - Step {currentStep}</span>
              </div>
              <div className="text-xs text-destructive font-mono max-h-20 overflow-y-auto">
                {executionError}
              </div>
            </div>
          </div>
        )}
        
        {/* Current Step Results */}
        {currentExecutionData && (
          <div className="space-y-3">
            <div className="flex items-center gap-2">
              <div className="w-6 h-6 bg-primary rounded text-primary-foreground text-xs flex items-center justify-center font-medium">
                {currentStep}
              </div>
              <span className="text-sm font-medium">
                {executionError ? 'Partial Result' : 'Current Step'} - {data?.name || `Step ${currentStep}`}
              </span>
            </div>
            
            {/* Show inputs if available */}
            {stepDataFromCache && stepDataFromCache.inputs && Object.keys(stepDataFromCache.inputs).length > 0 && (
              <div className="mb-3 overflow-y-auto max-h-40">
                <h5 className="text-xs font-medium text-muted-foreground mb-2">📥 Inputs:</h5>
                <div className="bg-muted/30 p-3 rounded border text-xs space-y-2">
                  {Object.entries(stepDataFromCache.inputs).map(([key, value]: [string, any]) => (
                    <div key={key} className="border-b border-muted/20 pb-2 last:border-b-0">
                      <span className="font-medium text-foreground">{key}:</span>
                      <div className="mt-1">
                        {value && value.isDynamic ? (
                          <div className="space-y-1">
                            <div className="text-amber-600">
                              Template: <span className="font-mono">{value.original}</span>
                            </div>
                            <div className="text-green-600">
                              Resolved: <span className="font-mono">{value.resolved}</span>
                            </div>
                          </div>
                        ) : (
                          <div className="font-mono text-muted-foreground">
                            {typeof (value && value.value !== undefined ? value.value : value) === 'object' 
                              ? JSON.stringify(value && value.value !== undefined ? value.value : value) 
                              : String(value && value.value !== undefined ? value.value : value)}
                          </div>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
            
            {/* Show output with expand button */}
            <div>
              <div className="flex items-center justify-between mb-2">
                <h5 className="text-xs font-medium text-muted-foreground">📤 Output:</h5>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => openOutputModal(currentExecutionData, { step: currentStep, name: data?.name })}
                  className="text-xs h-6 px-2"
                >
                  <Expand className="w-3 h-3 mr-1" />
                  View Full
                </Button>
              </div>
              <div className="bg-accent/50 p-3 rounded-lg border border-accent">
                <div className="text-xs text-accent-foreground font-mono max-h-32 overflow-y-auto">
                  {typeof currentExecutionData === 'object' 
                    ? JSON.stringify(currentExecutionData, null, 2) 
                    : String(currentExecutionData)}
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Execution Flow */}
        {Object.keys(allCachedSteps).length > 1 && (
          <div className="mt-4 pt-4 border-t">
            <div className="flex items-center justify-between mb-3">
              <h4 className="font-medium text-sm">Execution Flow</h4>
              <Badge variant="outline" className="text-xs">
                {Object.keys(allCachedSteps).length} steps
              </Badge>
            </div>
            
            <div className="space-y-2">
              {Object.entries(allCachedSteps)
                .sort(([a], [b]) => parseInt(a) - parseInt(b))
                .map(([stepNum]) => {
                  const isCurrentStep = parseInt(stepNum) === currentStep;
                  const enhancedStepData = getStepDataFromCache(parseInt(stepNum));
                  
                  return (
                    <div key={stepNum} className={`border rounded p-2 text-xs ${isCurrentStep ? 'bg-primary/10 border-primary/20' : 'bg-muted/50'}`}>
                      <div className="flex items-center justify-between mb-1">
                        <div className="flex items-center gap-2">
                          <div className={`w-4 h-4 rounded text-xs flex items-center justify-center font-medium ${
                            isCurrentStep ? 'bg-primary text-primary-foreground' : 'bg-muted-foreground text-white'
                          }`}>
                            {stepNum}
                          </div>
                          <span className="font-medium">
                            {isCurrentStep ? `${data?.name || `Step ${stepNum}`} (Current)` : `Step ${stepNum}`}
                          </span>
                        </div>
                        <div className="flex items-center gap-1">
                          {!isCurrentStep && (
                            <Badge variant="secondary" className="text-xs h-4">
                              Prior
                            </Badge>
                          )}
                          {enhancedStepData?.data && (
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() => openOutputModal(enhancedStepData.data, { step: parseInt(stepNum), name: `Step ${stepNum}` })}
                              className="text-xs h-4 px-1"
                            >
                              <Expand className="w-2 h-2" />
                            </Button>
                          )}
                        </div>
                      </div>
                      
                      {/* Compact Step Info */}
                      <div className="text-muted-foreground">
                        {enhancedStepData?.inputs && Object.keys(enhancedStepData.inputs).length > 0 && (
                          <span className="mr-3">📥 {Object.keys(enhancedStepData.inputs).length} inputs</span>
                        )}
                        <span>📤 {enhancedStepData?.data ? 'Has output' : 'No output'}</span>
                      </div>
                    </div>
                  );
                })
              }
            </div>
          </div>
        )}
      </div>

      {/* Output Modal */}
      <Dialog open={outputModalOpen} onOpenChange={setOutputModalOpen}>
        <DialogContent className="max-w-4xl h-[80vh] flex flex-col">
          <DialogHeader>
            <DialogTitle className="flex items-center justify-between">
              <span>
                Output - {selectedStepInfo?.name || `Step ${selectedStepInfo?.step}`}
              </span>
              <div className="flex items-center gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => copyToClipboard(typeof selectedOutput === 'object' ? JSON.stringify(selectedOutput, null, 2) : String(selectedOutput))}
                  className="text-xs"
                >
                  {copied ? <Check className="w-3 h-3 mr-1" /> : <Copy className="w-3 h-3 mr-1" />}
                  {copied ? 'Copied!' : 'Copy'}
                </Button>
              </div>
            </DialogTitle>
          </DialogHeader>
          <div className="flex-1 overflow-hidden">
            <ScrollArea className="h-full">
              <pre className="text-sm font-mono whitespace-pre-wrap p-4 bg-muted/20 rounded border">
                {typeof selectedOutput === 'object' 
                  ? JSON.stringify(selectedOutput, null, 2) 
                  : String(selectedOutput)}
              </pre>
            </ScrollArea>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
};

export default ExecutionResults;