"use client";

import { useState, useEffect } from "react";
import "@xyflow/react/dist/style.css";
import { getDashboard } from "@/app/services/dashboard";
import { getTools } from "@/app/services/tools";
import { patternService } from "@/app/services/templates";
import { AgentPattern } from "@/app/(mainPages)/pattern/types";
import { useRouter } from "next/navigation";
import { Agent, Data } from "../../../../../../types/dashboard";
import { ToolList } from "../../../../../../types/tools";
import Dialogrecipe from "../../component/dialogrecipe";
import { Node, Edge } from "@xyflow/react";
import { getAgent } from "@/app/services/agentbuilder";
import { cookieUtils } from "@/lib/cookieUtils";
import FlowEditor from "../../component/floweditor/FlowEditor";
import { useUnsavedChangesWarning } from "@/hooks/useUnsavedChangesWarning";
import EditorLoadingScreen from "../../component/floweditor/components/EditorLoadingScreen";
import { AlertCircle } from "lucide-react";
import { useToast } from "@/hooks/use-toast";
import { useWorkflowContext } from "@/context/WorkflowContext";
import { usePathname } from "next/navigation";
import { normalizeFlowNodes } from "../../component/floweditor/utils/normalizeFlowNodes";

// Constants
const initialNodes: Node[] = [];
const initialEdges: Edge[] = [];

function Page() {
  const router = useRouter();
  const { toast } = useToast();

  const [nodes, setNodes] = useState<Node[]>(initialNodes);
  const [edges, setEdges] = useState<Edge[]>(initialEdges);
  const [data, setData] = useState<Data[]>([]);
  const [stickynotes, setStickynotes] = useState<Node[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [toolsList, setToolsList] = useState<ToolList[]>([]);
  const [customAgent, setCustomAgent] = useState<Agent[]>([]);
  const [patterns, setPatterns] = useState<AgentPattern[]>([]);
  const [openDialog, setOpenDialog] = useState(false);

  // New state for tracking loading progress
  const [loadingState, setLoadingState] = useState({
    agents: true,
    tools: true,
    customAgents: true,
    patterns: true,
    workflow: true,
  });
  const [loadingErrors, setLoadingErrors] = useState<string[]>([]);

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
  }, [registerWorkflowApplyHandler, setNodes, setEdges, setStickynotes]);

  useEffect(() => {
    setPageContext({
      page: "orchestration_create",
      pathname,
      label: "New orchestration",
      workflow: { nodes, edges, stickyNotes: stickynotes },
      unsavedChanges: hasUnsavedChanges,
    });
    return () => setPageContext(null);
  }, [nodes, edges, stickynotes, pathname, setPageContext, hasUnsavedChanges]);
  
  // Get URL params for potential imported data
  const searchParams = typeof window !== 'undefined' 
    ? new URLSearchParams(window.location.search) 
    : new URLSearchParams('');
  const responseData = searchParams.get("data") 
    ? JSON.parse(atob(searchParams.get("data") as string)) 
    : null;

  // Initial data loading
  useEffect(() => {
    // Check permissions
    const permissionList = cookieUtils.getJSON("permissions") || {};
    const canCreate = permissionList?.["recipe"]?.includes("add_recipe");
    if (!canCreate) {
      router.push("/404");
      return;
    }

    // Process workflow data (from URL or create empty)
    if (responseData !== null) {
      setTimeout(() => {
        setNodes(normalizeFlowNodes(responseData?.nodes));
        setEdges(responseData?.edges || []);
        setStickynotes(normalizeFlowNodes(responseData?.stickyNotes));
        setLoadingState(prev => ({ ...prev, workflow: false }));
      }, 500); // Small delay for UI smoothness
    } else {
      // Empty canvas is ready immediately
      setLoadingState(prev => ({ ...prev, workflow: false }));
    }

    // 1. Load agents data
    getDashboard()
      .then((response) => {
        if (Array.isArray(response)) {
          setData(response);
        } else {
          setData([]);
        }
        setLoadingState(prev => ({ ...prev, agents: false }));
      })
      .catch((error) => {
        console.error("Error fetching Agents:", error);
        setData([]);
        setLoadingState(prev => ({ ...prev, agents: false }));
        setLoadingErrors(prev => [...prev, "Agent templates could not be loaded"]);
      });

    // 2. Load tools data
    getTools()
      .then((response) => {
        if (Array.isArray(response)) {
          setToolsList(response);
        } else {
          setToolsList([]);
        }
        setLoadingState(prev => ({ ...prev, tools: false }));
      })
      .catch((error) => {
        console.error("Error fetching Tools:", error);
        setToolsList([]);
        setLoadingState(prev => ({ ...prev, tools: false }));
        addUniqueError("Tool templates could not be loaded");
      });

    // 3. Load custom agents
    getAgent("inactive")
      .then((response) => {
        if (Array.isArray(response)) {
          setCustomAgent(response);
        } else {
          setCustomAgent([]);
        }
        setLoadingState(prev => ({ ...prev, customAgents: false }));
      })
      .catch((error) => {
        console.error("Error fetching Custom Agent:", error);
        setCustomAgent([]);
        setLoadingState(prev => ({ ...prev, customAgents: false }));
        setLoadingErrors(prev => [...prev, "Custom agents could not be loaded"]);
      });

    // 4. Load patterns
    patternService.getPatterns()
      .then((response) => {
        if (Array.isArray(response)) {
          setPatterns(response);
        } else {
          setPatterns([]);
        }
        setLoadingState(prev => ({ ...prev, patterns: false }));
      })
      .catch((error) => {
        console.error("Error fetching Patterns:", error);
        setPatterns([]);
        setLoadingState(prev => ({ ...prev, patterns: false }));
        setLoadingErrors(prev => [...prev, "Agent patterns could not be loaded"]);
      });
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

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
    
    // Transition to the editor
    setTimeout(() => {
      setIsLoading(false);
    }, 100);
  };

  // Check permissions
  const permissionList = cookieUtils.getJSON("permissions") || {};
  const canCreate = permissionList?.["recipe"]?.includes("add_recipe");
  if (!canCreate) {
    return null; // We're redirecting in the useEffect
  }

  return (
    <>
      {isLoading ? (
        <EditorLoadingScreen 
          responseData={responseData} 
          loadingState={loadingState}
          loadingErrors={loadingErrors}
          setLoadingErrors={setLoadingErrors}
          onComplete={handleLoadingComplete}
        />
      ) : (
        <div className="relative">
          <FlowEditor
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
            setHasUnsavedChanges={setHasUnsavedChanges}
          />
        </div>
      )}
    </>
  );
}

export default Page;
