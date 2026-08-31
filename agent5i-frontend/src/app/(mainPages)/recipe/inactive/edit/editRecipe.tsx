// "use client";

// import { useState, useEffect } from "react";
// import "@xyflow/react/dist/style.css";
// import { Agent, Data } from "../../../../../../types/dashboard";
// import { ToolList } from "../../../../../../types/tools";
// import { getDashboard } from "@/app/services/dashboard";
// import { getTools } from "@/app/services/tools";
// import { getAgent } from "@/app/services/agentbuilder";
// import { useUnsavedChangesWarning } from "@/hooks/useUnsavedChangesWarning";

// import Dialogrecipe from "../../component/dialogrecipe";
// import FlowEditor from "../../component/floweditor/FlowEditor";
// import { Edge, Node } from "@xyflow/react";
// import EditorLoadingScreen from "../../component/floweditor/components/EditorLoadingScreen";

// function EditRecipe({ selectedRecipe }: any) {
//   // Initialize state from selectedRecipe workflow data
//   const initialNodes: Node[] = selectedRecipe?.workflow?.nodes || [];
//   const initialEdges: Edge[] = selectedRecipe?.workflow?.edges || [];
//   const initialStickyNotes: Node[] = selectedRecipe?.workflow?.stickyNotes || [];


//   const [nodes, setNodes] = useState<Node[]>(initialNodes);
//   const [edges, setEdges] = useState<Edge[]>(initialEdges);
//   const [stickynotes, setStickynotes] = useState<Node[]>(initialStickyNotes);
//   const [data, setData] = useState<Data[]>([]);
//   const [toolsList, setToolsList] = useState<ToolList[]>([]);
//   const [customAgent, setCustomAgent] = useState<Agent[]>([]);
//   const [openDialog, setOpenDialog] = useState(false);
//   const [isLoading, setIsLoading] = useState(false);

//   const [hasUnsavedChanges, setHasUnsavedChanges] = useState(false);
//   // Hook to warn about unsaved changes
//   useUnsavedChangesWarning(hasUnsavedChanges);

//   // Load dashboard data
//   useEffect(() => {
//     setIsLoading(true);
//     getDashboard()
//       .then((response) => {
//         if (Array.isArray(response)) {
//           setData(response);
//         } else {
//           setData([]);
//         }
//         setIsLoading(false);
//       })
//       .catch((error) => {
//         console.error("Error fetching Agents:", error);
//         setData([]);
//         setIsLoading(false);
//       });
//   }, []);

//   // Load tools data
//   useEffect(() => {
//     getTools()
//       .then((response) => {
//         if (Array.isArray(response)) {
//           setToolsList(response);
//         } else {
//           setToolsList([]);
//         }
//       })
//       .catch((error) => {
//         console.error("Error fetching Tools:", error);
//         setToolsList([]);
//       });
//   }, []);

//   // Load custom agents
//   useEffect(() => {
//     getAgent("inactive")
//       .then((response) => {
//         if (Array.isArray(response)) {
//           setCustomAgent(response);
//         } else {
//           setCustomAgent([]);
//         }
//       })
//       .catch((error) => {
//         console.error("Error fetching Custom Agent:", error);
//         setCustomAgent([]);
//       });
//   }, []);

//   return (
//     <>
//       {isLoading ? (
//         <EditorLoadingScreen responseData={data} />
//       ) : (
//         <div className="relative">

//           <FlowEditor
//             orchestratorName={selectedRecipe?.name}
//             nodes={nodes}
//             setNodes={setNodes}
//             edges={edges}
//             setEdges={setEdges}
//             stickynotes={stickynotes}
//             setStickynotes={setStickynotes}
//             setHasUnsavedChanges={setHasUnsavedChanges}
//             data={data}
//             toolsList={toolsList}
//             customAgent={customAgent}
//             setOpenDialog={setOpenDialog}
//           />


//           <Dialogrecipe
//             dialogOpen={openDialog}
//             setDialogOpen={setOpenDialog}
//             nodeDetail={nodes}
//             edgeDetail={edges}
//             stickyNotes={stickynotes}
//             recipeName={selectedRecipe?.name}
//             recipeDescription={selectedRecipe?.description}
//             title="Edit Orchestrator"
//             editedId={selectedRecipe?.id}
//             setHasUnsavedChanges={setHasUnsavedChanges}
//           />
//         </div>
//       )}
//     </>
//   );
// }

// export default EditRecipe;
