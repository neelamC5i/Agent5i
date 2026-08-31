"use client";
import { useEffect, useState } from "react";
import { RecipeList } from "../../../../../../../types/recipe";
import { getRecipeById } from "@/app/services/recipe";
import { normalizeFlowNodes } from "../../../component/floweditor/utils/normalizeFlowNodes";
import { patternService } from "@/app/services/templates";
import { AgentPattern } from "../../../../pattern/types";
import { useRouter } from "next/navigation";
import { cookieUtils } from "@/lib/cookieUtils";
import EditorLoadingScreen from "../../../component/floweditor/components/EditorLoadingScreen";
import { useToast } from "@/hooks/use-toast";
import { AlertCircle } from "lucide-react";

import "@xyflow/react/dist/style.css";
import { Agent, Data } from "../../../../../../../types/dashboard";
import { ToolList } from "../../../../../../../types/tools";
import { getDashboard } from "@/app/services/dashboard";
import { getTools } from "@/app/services/tools";
import { getAgent } from "@/app/services/agentbuilder";
import { useUnsavedChangesWarning } from "@/hooks/useUnsavedChangesWarning";
import Dialogrecipe from "../../../component/dialogrecipe";
import FlowEditor from "../../../component/floweditor/FlowEditor";
import { Edge, Node } from "@xyflow/react";
import { useWorkflowContext } from "@/context/WorkflowContext";
import { usePathname } from "next/navigation";

const Page = ({ params }: { params: { id: string } }) => {
  const router = useRouter();
  const { toast } = useToast();
  
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  
  // Recipe data
  const [selectedRecipe, setSelectedRecipe] = useState<RecipeList | null>(null);
  
  // Editor states
  const [nodes, setNodes] = useState<Node[]>([]);
  const [edges, setEdges] = useState<Edge[]>([]);
  const [stickynotes, setStickynotes] = useState<Node[]>([]);
  const [data, setData] = useState<Data[]>([]);
  const [toolsList, setToolsList] = useState<ToolList[]>([]);
  const [customAgent, setCustomAgent] = useState<Agent[]>([]);
  const [patterns, setPatterns] = useState<AgentPattern[]>([]);
  const [openDialog, setOpenDialog] = useState(false);
  
  // Loading and error states
  const [loadingState, setLoadingState] = useState({
    recipe: true,
    agents: true,
    tools: true,
    customAgents: true,
    patterns: true,
  });
  const [loadingErrors, setLoadingErrors] = useState<string[]>([]);
  
  // Unsaved changes warning
  const [hasUnsavedChanges, setHasUnsavedChanges] = useState(false);
  useUnsavedChangesWarning(hasUnsavedChanges);

  const pathname = usePathname();
  const { setPageContext, registerWorkflowApplyHandler } = useWorkflowContext();

  useEffect(() => {
    registerWorkflowApplyHandler((wf) => {
      setNodes(normalizeFlowNodes(wf.nodes as Node[]));
      setEdges((wf.edges as Edge[]) ?? []);
      setStickynotes(normalizeFlowNodes((wf.stickyNotes as Node[]) ?? []));
      setHasUnsavedChanges(true);
    });
    return () => registerWorkflowApplyHandler(null);
  }, [registerWorkflowApplyHandler]);

  useEffect(() => {
    if (!selectedRecipe) return;
    setPageContext({
      page: "orchestration_edit",
      pathname,
      label: selectedRecipe.name,
      recipeId: selectedRecipe.id,
      recipeName: selectedRecipe.name,
      workflow: { nodes, edges, stickyNotes: stickynotes },
      unsavedChanges: hasUnsavedChanges,
    });
    return () => setPageContext(null);
  }, [selectedRecipe, nodes, edges, stickynotes, pathname, setPageContext, hasUnsavedChanges]);

  // Check permissions
  const permissionList = cookieUtils.getJSON("permissions") || {};
  const canEdit = permissionList?.["recipe"]?.includes("change_recipe");
  
  // Add this helper function inside your component before the useEffect:
  const addUniqueError = (message: string) => {
    setLoadingErrors(prev => {
      // Only add if this exact error message doesn't already exist
      if (!prev.includes(message)) {
        return [...prev, message];
      }
      return prev;
    });
  };

  useEffect(() => {
    if (!canEdit) {
      router.push("/404");
      return;
    }
    
    // Load all data in parallel
    const loadAllData = async () => {
      // 1. Load recipe data
      const fetchRecipe = async () => {
        try {
          const currentRecipe = await getRecipeById(params?.id, "inactive");
          if (currentRecipe) {
            setSelectedRecipe(currentRecipe as RecipeList);
            const rawWorkflow = currentRecipe.workflow as {
              nodes?: Node[];
              edges?: Edge[];
              stickyNotes?: Node[];
            } | null | undefined;
            const workflow =
              rawWorkflow && typeof rawWorkflow === "object"
                ? rawWorkflow
                : { nodes: [], edges: [], stickyNotes: [] };
            setNodes(normalizeFlowNodes(workflow.nodes));
            setEdges(workflow.edges ?? []);
            setStickynotes(normalizeFlowNodes(workflow.stickyNotes));
          } else {
            setError("Recipe not found. It may have been deleted or you may not have permission to view it.");
            setLoadingErrors(prev => [...prev, "Recipe not found"]);
          }
          setLoadingState(prev => ({ ...prev, recipe: false }));
        } catch (err) {
          console.error("Error fetching recipes:", err);
          setError("Failed to load recipe. Please try again.");
          setLoadingState(prev => ({ ...prev, recipe: false }));
          setLoadingErrors(prev => [...prev, "Recipe could not be loaded"]);
        }
      };
      
      // 2. Load agents data
      const fetchAgents = async () => {
        try {
          const response = await getDashboard();
          if (Array.isArray(response)) {
            setData(response);
          } else {
            setData([]);
          }
          setLoadingState(prev => ({ ...prev, agents: false }));
        } catch (error) {
          console.error("Error fetching Agents:", error);
          setData([]);
          setLoadingState(prev => ({ ...prev, agents: false }));
          setLoadingErrors(prev => [...prev, "Agent templates could not be loaded"]);
        }
      };
      
      // 3. Load tools data
      const fetchTools = async () => {
        try {
          const response = await getTools();
          if (Array.isArray(response)) {
            setToolsList(response);
          } else {
            setToolsList([]);
          }
          setLoadingState(prev => ({ ...prev, tools: false }));
        } catch (error) {
          console.error("Error fetching Tools:", error);
          setToolsList([]);
          setLoadingState(prev => ({ ...prev, tools: false }));
          addUniqueError("Tool templates could not be loaded");
        }
      };
      
      // 4. Load custom agents
      const fetchCustomAgents = async () => {
        try {
          const response = await getAgent("inactive");
          if (Array.isArray(response)) {
            setCustomAgent(response);
          } else {
            setCustomAgent([]);
          }
          setLoadingState(prev => ({ ...prev, customAgents: false }));
        } catch (error) {
          console.error("Error fetching Custom Agent:", error);
          setCustomAgent([]);
          setLoadingState(prev => ({ ...prev, customAgents: false }));
          setLoadingErrors(prev => [...prev, "Custom agents could not be loaded"]);
        }
      };

      // 4. Load patterns
      const fetchPatterns = async () => {
        try {
          const response = await patternService.getPatterns();
          if (Array.isArray(response)) {
            setPatterns(response);
          } else {
            setPatterns([]);
          }
          setLoadingState(prev => ({ ...prev, patterns: false }));
        } catch (error) {
          console.error("Error fetching Patterns:", error);
          setPatterns([]);
          setLoadingState(prev => ({ ...prev, patterns: false }));
          setLoadingErrors(prev => [...prev, "Agent patterns could not be loaded"]);
        }
      };
      
      // Run all fetches in parallel
      await Promise.all([
        fetchRecipe(),
        fetchAgents(),
        fetchTools(),
        fetchCustomAgents(),
        fetchPatterns()
      ]);
    };
    
    loadAllData();
  }, [params?.id, router, canEdit]);
  
  // Handler for when loading screen completes
  const handleLoadingComplete = () => {
    // Show toast messages for any errors
    if (loadingErrors.length > 0) {
      // If there are multiple errors, group them in a single toast
      toast({
        variant: "destructive",
        title: "Loading Issues Detected",
        description: (
          <div className="mt-2 space-y-2">
            <p>Some resources failed to load:</p>
            <ul className="list-disc list-inside space-y-1 text-sm">
              {loadingErrors.map((error, index) => (
                <li key={index}>{error}</li>
              ))}
            </ul>
            <p className="text-sm">The editor will function with limited capabilities.</p>
          </div>
        ),
        duration: 8000, // Show for 8 seconds
        action: <AlertCircle className="h-5 w-5" />
      });
    }
    
    setTimeout(() => {
      setIsLoading(false);
    }, 100);
  };

  if (!canEdit) {
    return null; // We're redirecting in the useEffect
  }

  // Show loading screen while data is being fetched
  if (isLoading) {
    return (
      <EditorLoadingScreen 
        responseData={selectedRecipe}
        loadingState={loadingState}
        loadingErrors={loadingErrors}
        setLoadingErrors={setLoadingErrors}
        onComplete={handleLoadingComplete}
      />
    );
  }

  // Show error message if there was a problem loading the recipe
  if (error || !selectedRecipe) {
    return (
      <div className="flex items-center justify-center w-full h-[90vh] bg-background">
        <div className="w-full max-w-md p-8 space-y-4 bg-card rounded-lg shadow-lg border border-border text-center">
          <h2 className="text-xl font-bold text-destructive">Error Loading Recipe</h2>
          <p className="text-muted-foreground">{error || "Recipe not found"}</p>
          <button 
            className="px-4 py-2 bg-primary text-primary-foreground rounded-md hover:bg-primary/90"
            onClick={() => router.push("/recipe/inactive")}
          >
            Return to Recipes
          </button>
        </div>
      </div>
    );
  }

  // Show the editor with loaded data
  return (
    <div className="relative">
      <FlowEditor
        agentFlowName={selectedRecipe.name}
        nodes={nodes}
        setNodes={setNodes}
        edges={edges}
        setEdges={setEdges}
        stickynotes={stickynotes}
        setStickynotes={setStickynotes}
        setHasUnsavedChanges={setHasUnsavedChanges}
        data={data}
        toolsList={toolsList}
        customAgent={customAgent}
        patterns={patterns}
        setOpenDialog={setOpenDialog}
      />

      <Dialogrecipe
        dialogOpen={openDialog}
        setDialogOpen={setOpenDialog}
        nodeDetail={nodes}
        edgeDetail={edges}
        stickyNotes={stickynotes}
        recipeName={selectedRecipe.name}
        recipeDescription={selectedRecipe.description}
        title="Edit Orchestrator"
        editedId={selectedRecipe.id}
        setHasUnsavedChanges={setHasUnsavedChanges}
      />
    </div>
  );
};

export default Page;
