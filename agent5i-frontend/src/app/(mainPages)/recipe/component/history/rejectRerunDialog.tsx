import { exicuteRecipe } from "@/app/services/recipe";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle
} from "@/components/ui/dialog";
import {
  Select,
  SelectContent,
  SelectGroup,
  SelectItem,
  SelectLabel,
  SelectTrigger,
  SelectValue
} from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { useToast } from "@/hooks/use-toast";
import { useRouter } from "next/navigation";

import React, { useState } from "react";

const RerunDialog = ({
  openRerunDialog,
  setOPenRerunDialog,
  totalStep,
  setSelectedRecipe,
  selectedHistory,
  file,
  nodes
}: any) => {
  const [selectedSteptoRerun, setSelectedSteptoRerun] = useState("");
  const [feedback, setFeedback] = useState("");
  const { toast } = useToast();
  const router = useRouter();
  function updateInterrupt(data: any, stepToUpdate: any) {
    return data.map((item: any) => {
      if (item.data.step === parseInt(stepToUpdate)) {
        return {
          ...item,
          data: {
            ...item.data,
            user_input: feedback
          }
        };
      }
      return item;
    });
  }
  const handleContinue = async () => {
    setSelectedRecipe(null);
    router.back();
    toast({
      title: "Orchestrator Resumed Successfully",
      description: "The recipe has been Resumed successfully.",
      variant: "success",
      duration: 2000
    });
    const filteredNodes = updateInterrupt(nodes, selectedSteptoRerun);
    const interruptedFormData = new FormData();
    const payload = JSON.stringify({
      exec_history_id: selectedHistory.id,
      step: parseInt(selectedSteptoRerun),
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
    <Dialog open={openRerunDialog} onOpenChange={setOPenRerunDialog}>
      <DialogContent className="sm:max-w-[525px]">
        <DialogHeader>
          <DialogTitle>Add Comments and Step</DialogTitle>
          <DialogDescription>
            Please Select the step from which you want to rerun. Add your feedback to incorporate to the flow
          </DialogDescription>
        </DialogHeader>
        <div>
          <div className="mt-2 p-2">
            <Select onValueChange={(value) => setSelectedSteptoRerun(value)}>
              <SelectTrigger className="w-[180px]">
                <SelectValue placeholder="Select Step" />
              </SelectTrigger>
              <SelectContent>
                <SelectGroup>
                  <SelectLabel>Select Step</SelectLabel>
                  {Array.from({ length: totalStep - 1 }, (_, i) => (
                    <div key={i}>
                      <SelectItem value={(i + 1).toString()}>Step {i + 1}</SelectItem>
                    </div>
                  ))}
                </SelectGroup>
              </SelectContent>
            </Select>
          </div>
          <div className="mt-1 p-2">
            <Textarea
              id="comments"
              value={feedback}
              className=""
              placeholder="Enter your comments...."
              onChange={(e) => setFeedback(e.target.value)}
            />
          </div>
        </div>

        <DialogFooter>
          <Button size="sm" className="rounded-lg w-20" disabled={selectedSteptoRerun === ""} onClick={handleContinue}>
            Rerun
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default RerunDialog;
