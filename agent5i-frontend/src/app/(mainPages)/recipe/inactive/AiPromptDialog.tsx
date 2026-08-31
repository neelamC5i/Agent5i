"use client";
import React, { useState } from "react";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { useRouter } from "next/navigation";
import { useToast } from "@/hooks/use-toast";
import { Toaster } from "@/components/ui/toaster";
import { aiGeneratedRecipe } from "@/app/services/recipe";
import { MagicWandIcon } from "@radix-ui/react-icons";
import { Textarea } from "@/components/ui/textarea";
import { cn } from "@/lib/utils";

const AiPromptDialog = ({ aiDialogOpen, setAiDialogOpen }: any) => {
  const router = useRouter();
  const { toast } = useToast();
  const [queryPrompt, setQueryPrompt] = useState("");
  const [loading, setLoading] = useState(false);

  // const [isSubmitted, setIsSubmitted] = useState(true);

  const handleChange = (e: any) => {
    setQueryPrompt(e.target.value);
  };
  const handleSubmit = async () => {
    if (queryPrompt === "") {
      toast({
        title: "Query is required",
        description: "Please write your query to generate orchestrator",
        variant: "destructive",
        duration: 2000
      });
      return;
    }
    const payload = JSON.stringify({
      user_input: queryPrompt
    });
    try {
      setLoading(true);
      const response = await aiGeneratedRecipe(payload);
      const results = await response.json();
      if (response.status === 200) {
        const nodes = Array.isArray(results) ? results : results.nodes ?? [];
        const edges = Array.isArray(results) ? [] : results.edges ?? [];
        router.push(`/recipe/inactive/flow?data=${btoa(JSON.stringify({ nodes, edges }))}`);
      } else {
        toast({
          title: "Something went wrong!",
          description: "There is some issue in generating orchestrator",
          variant: "destructive",
          duration: 2000
        });
      }
    } catch (error) {
      toast({
        title: "Something went wrong!",
        description: "There is some issue in generating orchestrator",
        variant: "destructive",
        duration: 2000
      });
    } finally {
      setLoading(false);
      setAiDialogOpen(false);
    }
  };

  const handleClose = (isOpen: boolean) => {
    setAiDialogOpen(isOpen);
  };
  return (
    <div>
      <Toaster />
      <Dialog open={aiDialogOpen} onOpenChange={handleClose}>
        <DialogContent className=" bg-popover w-[650px]">
          <DialogHeader>
            <DialogTitle className="text-muted-foreground font-bold text-xl ">Generate from AI</DialogTitle>
            <DialogDescription>
              Write you prompt to generate Orchestrator. Explain query as much as you can
            </DialogDescription>
          </DialogHeader>
          <div className="text-sm flex flex-col gap-4 py-4">
            <div>
              <label htmlFor="name" className="text-right">
                Write Your Query
              </label>
              <Textarea
                className="text-muted-foreground min-h-[150px] "
                id="name"
                name="name"
                value={queryPrompt}
                onChange={handleChange}
              />
            </div>
          </div>
          <DialogFooter>
            <Button type="submit" className="bg-primary rounded-xl" onClick={handleSubmit}>
              {loading ? (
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
                  className={cn("animate-spin")}
                >
                  <path d="M21 12a9 9 0 1 1-6.219-8.56" />
                </svg>
              ) : (
                <MagicWandIcon className="w-6 h-6 mr-2" />
              )}
              {loading ? "Generating..." : "Generate Orchestrator"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};

export default AiPromptDialog;
