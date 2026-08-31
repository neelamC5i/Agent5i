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
import { Input } from "@/components/ui/input";
// import { DialogClose } from "@radix-ui/react-dialog";
import { useRouter } from "next/navigation";
import { useToast } from "@/hooks/use-toast";
import { Toaster } from "@/components/ui/toaster";
import { createRecipe } from "@/app/services/recipe";

const Dialogrecipe = ({
  dialogOpen,
  setDialogOpen,
  nodeDetail,
  edgeDetail,
  recipeName = "",
  recipeDescription = "",
  title = "Create Orchestrator",
  editedId,
  setHasUnsavedChanges,
  stickyNotes = []
}: any) => {
  const router = useRouter();
  const { toast } = useToast();

  // const [isSubmitted, setIsSubmitted] = useState(true);
  const [formData, setFormData] = useState({
    name: recipeName,
    description: recipeDescription
  });


  const updateLoopingStepsBeforeSave = (nodes: any[], edges: any[]) => {
    let hasValidationErrors = false;

    // Build node map for quick lookup
    const nodeMap: Record<string, any> = {};
    nodes.forEach((node) => {
      nodeMap[node.id] = node;
    });

    // Build adjacency list
    const adjacencyMap: Record<string, string[]> = {};
    edges.forEach((edge) => {
      if (!adjacencyMap[edge.source]) {
        adjacencyMap[edge.source] = [];
      }
      adjacencyMap[edge.source].push(edge.target);
    });

    // Find all for-loop-start nodes and their corresponding end nodes
    const forLoopPairs: Record<string, string> = {};

    // Find all for-loop-end nodes and map them to their start nodes
    const forLoopEndNodes = nodes.filter(node => node.type === "for-loop-end");

    // First check: validate end nodes have start node references
    for (const endNode of forLoopEndNodes) {
      // Find edges pointing to the end node
      const incomingEdges = edges.filter(edge => edge.target === endNode.id);

      if (incomingEdges.length > 0) {
        const startNodeId = endNode.data?.startNodeId;
        if (!startNodeId) {
          // Error found - show toast and return early
          hasValidationErrors = true;
          toast({
            title: "Loop Configuration Error",
            description: `For-loop end node is missing a reference to its start node. Please fix this issue.`,
            variant: "destructive",
            duration: 4000
          });
          return { updatedNodes: nodes, hasValidationErrors };
        }
        forLoopPairs[startNodeId] = endNode.id;
      }
    }

    // BFS to collect steps between for-loop-start and for-loop-end
    const collectLoopingSteps = (
      startNodeId: string,
      endNodeId: string
    ): string[] => {
      const queue: string[] = [];
      const visited: Set<string> = new Set();
      const result: string[] = [];

      // Add start node to visited set to avoid processing it
      visited.add(startNodeId);

      // Start with the direct children of the start node
      const directChildren = adjacencyMap[startNodeId] || [];

      directChildren.forEach(child => {
        if (child !== endNodeId) { // Skip direct connection to end node
          queue.push(child);
        }
      });

      while (queue.length > 0) {
        const current = queue.shift()!;

        // Skip if already visited or reached the end node
        if (visited.has(current) || current === endNodeId) {
          continue;
        }

        visited.add(current);

        // Get the current node from nodeMap
        const currentNode = nodeMap[current];

        // Check if this node has a step property
        let stepValue = null;

        if (currentNode?.data) {
          // Try different possible locations for the step information
          if (currentNode.data.step !== undefined) {
            stepValue = currentNode.data.step;
          } else if (currentNode.data.label !== undefined) {
            stepValue = currentNode.data.label;
          } else if (currentNode.data.content !== undefined) {
            stepValue = currentNode.data.content;
          }
        }

        // Add step to result if found
        if (stepValue) {
          result.push(stepValue);
        }

        // Process neighbors
        const neighbors = adjacencyMap[current] || [];

        for (const neighbor of neighbors) {
          if (!visited.has(neighbor) && neighbor !== endNodeId) {
            queue.push(neighbor);
          }
        }
      }

      return result;
    };

    // Second check: validate start nodes have matching end nodes
    const updatedNodes = nodes.map((node) => {
      if (node.type === "for-loop-start") {
        const endNodeId = forLoopPairs[node.id];

        if (!endNodeId) {
          // Error found - show toast and return early by setting flag
          hasValidationErrors = true;
          toast({
            title: "Loop Configuration Error",
            description: `For-loop start node has no matching end node. Please fix this issue.`,
            variant: "destructive",
            duration: 4000
          });
          return node; // Just return the node unchanged
        }

        // Only proceed with successful cases
        const loopingSteps = collectLoopingSteps(node.id, endNodeId);
        return {
          ...node,
          data: {
            ...node.data,
            loopingSteps,
          },
        };
      }

      return node;
    });

    // Check if we encountered an error during the loop check
    if (hasValidationErrors) {
      return { updatedNodes: nodes, hasValidationErrors };
    }

    return { updatedNodes, hasValidationErrors };
  };


  const handleSubmit = async () => {
    if (!formData.name.trim()) {
      toast({
        title: "Name is required",
        description: "Please enter Orchestrator name",
        variant: "destructive",
        duration: 2000
      });
      return;
    }

    // Update the function call to get both nodes and validation status
    const { updatedNodes, hasValidationErrors } = updateLoopingStepsBeforeSave(nodeDetail, edgeDetail);

    // If validation errors were found, prevent saving without showing another toast
    if (hasValidationErrors) {
      // The updateLoopingStepsBeforeSave function already showed a toast
      return;
    }

    // Check if there are pattern nodes and remove worker/sequential nodes if present
    const hasSupervisorNode = updatedNodes.some(node => node.data?.agent_type === "custom-supervisor");
    const hasSequentialNode = updatedNodes.some(node => node.data?.agent_type === "custom-sequential");
    let finalNodes = updatedNodes;
    let finalEdges = edgeDetail;

    if (hasSupervisorNode || hasSequentialNode) {
      // Remove worker nodes if supervisor or sequential pattern is present
      // Worker nodes have type === "worker" and agent_type === "pattern-worker" or "pattern-sequential"
      const patternWorkerNodes = updatedNodes.filter(node => 
        node.type === "worker" && 
        (node.data?.agent_type === "pattern-worker" || node.data?.agent_type === "pattern-sequential")
      );
      
      if (patternWorkerNodes.length > 0) {
        // Get worker node IDs for edge filtering
        const workerNodeIds = patternWorkerNodes.map(node => node.id);
        
        // Remove worker nodes
        finalNodes = updatedNodes.filter(node => 
          !(node.type === "worker" && 
            (node.data?.agent_type === "pattern-worker" || node.data?.agent_type === "pattern-sequential"))
        );
        
        // Remove edges connected to worker nodes
        finalEdges = edgeDetail.filter((edge: any) => 
          !workerNodeIds.includes(edge.target) && !workerNodeIds.includes(edge.source)
        );
        
        console.log(`Removed ${patternWorkerNodes.length} pattern worker nodes and related edges due to pattern node presence`);
        
        // Optionally show a toast to inform the user
        const patternType = hasSupervisorNode ? "supervisor" : "sequential";
        toast({
          title: "Pattern Worker Nodes Removed",
          description: `${patternWorkerNodes.length} pattern worker node(s) and their connections were automatically removed because a ${patternType} pattern manages them.`,
          variant: "default",
          duration: 3000
        });
      }
    }

    // Clean up sticky notes to remove transient UI states
    const cleanedStickyNotes = stickyNotes.map((note: any) => {
      // Create a new object to avoid mutating the original
      return {
        ...note,
        selected: false, // Remove selection state
        dragging: false, // Remove dragging state
        resizing: false, // Remove resizing state
        zIndex: -10,     // Ensure consistent z-index
      };
    });

    const recipePayload = JSON.stringify({
      ...(editedId && { id: editedId }),
      name: formData?.name,
      description: formData?.description,
      workflow: {
        nodes: finalNodes,
        edges: finalEdges,
        stickyNotes: cleanedStickyNotes
      },
      execution_method: "manual"
    });

    try {
      setHasUnsavedChanges(false);
      const response = await createRecipe(recipePayload);
      if (response.ok) {
        if (title === "Edit Orchestrator") {
          toast({
            title: "Orchestrator Edited Successfully",
            description: "The Orchestrator has been edited successfully.",
            variant: "success",
            duration: 2000
          });
        } else {
          toast({
            title: "Orchestrator create Successfully",
            description: "The Orchestrator has been created successfully.",
            variant: "success",
            duration: 2000
          });
        }
        router.push("/recipe/inactive");
      } else {
        toast({
          title: "Failed to create",
          description: "There was an error creating the Orchestrator.",
          variant: "destructive",
          duration: 2000
        });
      }
    } catch (error) {
      toast({
        title: "Failed to create",
        description: "There was an error creating the Orchestrator.",
        variant: "destructive",
        duration: 2000
      });
    }
  };
  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const { name, value } = e.target;
    const updatedValue = name === "name" ? value : value;
    setFormData((prev) => ({ ...prev, [name]: updatedValue }));
  };

  const handleClose = (isOpen: boolean) => {
    setDialogOpen(isOpen);
  };
  return (
    <div>
      <Toaster />
      <Dialog open={dialogOpen} onOpenChange={handleClose}>
        <DialogContent className="sm:max-w-[425px] bg-popover">
          <DialogHeader>
            <DialogTitle className="text-muted-foreground font-bold text-xl ">{title}</DialogTitle>
            <DialogDescription>Save your workflow by entering the required details below.</DialogDescription>
          </DialogHeader>
          <div className="text-sm flex flex-col gap-4 py-4">
            <div>
              <label htmlFor="name" className="text-right">
                Orchestrator Name
              </label>
              <Input
                className="text-muted-foreground "
                id="name"
                name="name"
                value={formData.name}
                onChange={handleChange}
              />
            </div>
            <div>
              <label htmlFor="description" className="text-right">
                Description
              </label>
              <Input
                id="description"
                className="text-muted-foreground "
                name="description"
                value={formData.description}
                onChange={handleChange}
              />
            </div>
          </div>
          <DialogFooter>
            <Button
              type="submit"
              className="bg-primary rounded-xl"
              onClick={(e) => {
                e.preventDefault();
                handleSubmit();
              }}
            >
              Save Orchestrator
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
};

export default Dialogrecipe;
