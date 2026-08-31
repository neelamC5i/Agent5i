import { useState, useEffect } from "react";
import { CheckCircle, Loader2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
const steps = ["Settings", "System Prompt", "User Input", "Rules", "Output Structure"];

const AgentEvaluation = ({ agentEvaluationOpen, setAgentEvaluationOpen }: any) => {
  const [currentStep, setCurrentStep] = useState(0);
  useEffect(() => {
    if (agentEvaluationOpen) {
      setCurrentStep(0); // Reset steps when dialog opens
    }
  }, [agentEvaluationOpen]);
  useEffect(() => {
    if (currentStep < steps.length) {
      const timer = setTimeout(() => {
        setCurrentStep((prev) => prev + 1);
      }, 1000);
      return () => clearTimeout(timer);
    }
  }, [currentStep]);

  return (
    <Dialog open={agentEvaluationOpen} onOpenChange={setAgentEvaluationOpen}>
      <DialogContent className="sm:w-[600px]">
        <DialogHeader>
          <DialogTitle className="h-12 text-lg font-semibold">Agent Evaluation</DialogTitle>
        </DialogHeader>

        <div className="flex flex-col items-center justify-center h-[500px]] ">
          <div className="w-full  ">
            <div className="space-y-4">
              {steps.map((step, index) => (
                <div key={index} className="flex items-center gap-3 p-3 border rounded-lg shadow-sm">
                  {index < currentStep ? (
                    <CheckCircle className="text-green-500" size={24} />
                  ) : index === currentStep ? (
                    <Loader2 className="animate-spin text-blue-500" size={24} />
                  ) : (
                    <div className="w-6 h-6 " />
                  )}
                  <span className="text-lg font-medium">{step}</span>
                </div>
              ))}
            </div>
          </div>
        </div>

        <DialogFooter className="mt-2">
          {currentStep === 5 && (
            <Button
              type="submit"
              className="gap-2"
              onClick={() => {
                setAgentEvaluationOpen(false);
              }}
            >
              <CheckCircle width="18" height="18" /> Completed
            </Button>
          )}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};
export default AgentEvaluation;
