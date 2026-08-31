// import ImageWithFallback from '@/components/ImageWithFallback'
// import { Button } from '@/components/ui/button'
// import { Command, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList, CommandSeparator } from '@/components/ui/command'
// import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger } from '@/components/ui/sheet'
// import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip'
// import {  PlusIcon, Save, StickyNote } from 'lucide-react'
// import React, { useState } from 'react'
// import { Agent } from '../../../../../../types/dashboard'
// import { ToolList } from '../../../../../../types/tools'
// import { useToast } from '@/hooks/use-toast'
// import { ForLoopEndNodeTemplate, StickyNoteNodeTemplate, UtilityNodesData } from '../utilityNodesData'

// const ToolBar = ({ nodes, setNodes, setHasUnsavedChanges, edges, stickynotes, setStickynotes, setOpenDialog, data, toolsList, customAgent }:any) => {
//   const { toast } = useToast();
//   const [isOpen, setIsOpen] = useState(true);


//   const toggleSheet = () => {
//     setIsOpen((prev) => !prev);
//   };

//   const handleAddNode = (node: Agent) => {
//     const lastNodePosition = nodes.length > 0 ? nodes[nodes.length - 1].position : { x: 30, y: 30 };

//     const newNode = {
//       id: `${nodes.length + 1}`,
//       type: "custom",
//       position: {
//         x: lastNodePosition.x + 60,
//         y: lastNodePosition.y + 90
//       },
//       data: {
//         ...node,
//         type: "agents",
//         step: nodes.length + 1,
//         user_input: "",
//         interrupt: false,
//         evaluatorSwitch: false,
//         rules: [],
//         outputType: []
//       }
//     };
//     setHasUnsavedChanges(true);
//     setNodes((prevNodes:any) => [...prevNodes, newNode]);
//   };

//   const handleAddTools = (node: ToolList) => {
//     const lastNodePosition = nodes.length > 0 ? nodes[nodes.length - 1].position : { x: 30, y: 30 };
//     const newNode = {
//       id: `${nodes.length + 1}`,
//       type: "custom",
//       position: {
//         x: lastNodePosition.x + 60,
//         y: lastNodePosition.y + 90
//       },
//       data: {
//         ...node,
//         type: "tools",
//         interrupt: false,
//         step: nodes.length + 1,
//         user_input: ""
//       }
//     };
//     setHasUnsavedChanges(true);
//     setNodes((prevNodes:any) => [...prevNodes, newNode]);
//   };

//   const handleRecipe = () => {
//     if (nodes?.length === 0) {
//       toast({
//         title: "Please add atleast one agent or tool!",
//         description: "To create flow you need to add the nodes",
//         variant: "destructive",
//         duration: 2000
//       });
//     } else if (edges?.length < nodes?.length - 1) {
//       toast({
//         title: "Please connect the nodes!",
//         description: "To create flow you need to connect the nodes",
//         variant: "destructive",
//         duration: 2000
//       });
//     } else {
//       setOpenDialog(true);
//     }
//   };


//   const handleUtilityNode = (node: any) => {
//     const lastNodePosition = nodes.length > 0 ? nodes[nodes.length - 1].position : { x: 30, y: 30 };

//     // Check if this node type creates an end node
//     if (node.type === 'for-loop-start' || node.createsEndNode) {
//       // Generate IDs for the paired nodes
//       const startNodeId = `${nodes.length + 1}`;
//       const endNodeId = `${nodes.length + 2}`;

//       // Create start node with reference to its end node
//       const startNode = {
//         id: startNodeId,
//         type: 'for-loop-start',
//         position: {
//           x: lastNodePosition.x + 60,
//           y: lastNodePosition.y + 90
//         },
//         data: {
//           ...node,
//           step: nodes.length + 1,
//           endNodeId: endNodeId  // Reference to paired end node
//         }
//       };

//       // Create end node with reference to its start node
//       const endNode = {
//         id: endNodeId,
//         type: 'for-loop-end',
//         position: {
//           x: lastNodePosition.x + 260,  // Position further to the right
//           y: lastNodePosition.y + 90
//         },
//         data: {
//           ...ForLoopEndNodeTemplate,
//           step: nodes.length + 2,
//           startNodeId: startNodeId  // Reference to paired start node
//         }
//       };

//       setHasUnsavedChanges(true);
//       // Add both nodes
//       setNodes((prevNodes:any) => [...prevNodes, startNode, endNode]);
//     }
//     // If it's not a start node
//     else {
//       const newNode = {
//         id: `${nodes.length + 1}`,
//         type: node.type,
//         position: {
//           x: lastNodePosition.x + 60,
//           y: lastNodePosition.y + 90
//         },
//         data: {
//           ...node,
//           step: nodes.length + 1,
//         }
//       };

//       setHasUnsavedChanges(false);
//       setNodes((prevNodes:any) => [...prevNodes, newNode]);
//     }
//   };

//   const handleAddStickyNote = (node: any) => {
//     const lastNodePosition = stickynotes.length > 0 ? stickynotes[stickynotes.length - 1].position : { x: 30, y: 30 };

//     const newNode = {
//       id: `note-${stickynotes.length + 1}`,
//       type: "sticky-note",
//       position: {
//         x: lastNodePosition.x + 200,
//         y: lastNodePosition.y + 100
//       },
//       zIndex:-10,
//       data: {
//         ...node,
//         title: node.title ,
//         label: node.description
//       }
//     };

//     setHasUnsavedChanges(true);
//     setStickynotes((prevNotes:any) => [...prevNotes, newNode]);
//   }


//   return (
//     <div className="absolute bottom-0 left-[10%] z-10">
//       <TooltipProvider>
//         <div
//           className="rounded-xl p-1 flex gap-4 justify-center items-center bg-primary-foreground "
//         >
//           <Tooltip>
//             <TooltipTrigger asChild>
//               <Button
//                 className=" font-bold rounded-xl"
//                 onClick={handleRecipe}
//               >
//                 Save
//                <Save height={24} width={24} />
//               </Button>
//             </TooltipTrigger>
//             <TooltipContent className="p-1 bg-gray-400" arrowPadding={3}>
//               <p className="text-sm">Save Orchestrator</p>
//             </TooltipContent>
//           </Tooltip>
//           <Tooltip>
//             <Sheet defaultOpen={isOpen} onOpenChange={toggleSheet}>
//               <SheetTrigger asChild>
//                 <TooltipTrigger>
//                   <Button className="bg-primary text-primary-foreground font-bold rounded-xl">
//                     Add
//                     <PlusIcon width="24" height="24" />
//                   </Button>{" "}
//                 </TooltipTrigger>
//               </SheetTrigger>
//               <SheetContent side="right" className=" top-5rem p-2 bg-popover">
//                 <SheetHeader>
//                   <SheetTitle className="text-popover-foreground">Tools and Agents</SheetTitle>
//                   <SheetDescription>
//                     {" "}
//                     <Command className="max-h-[530px] ">
//                       <CommandInput placeholder="Search..." />
//                       <CommandList>
//                         <CommandEmpty>No results found.</CommandEmpty>
//                         <CommandGroup className="text-xl" heading="Agents">
//                           {data.map((agentGrp:any) =>
//                             agentGrp?.agents?.map((agent:any, index:number) => (
//                               <div key={index} onClick={() => handleAddNode(agent)}>
//                                 <CommandItem className="gap-4 items-center">
//                                   <div className="bg-gray-100 h-10 w-10 rounded-full flex justify-center items-center border-2 border-primary bg-cover bg-center">
//                                     <ImageWithFallback
//                                       src={agent?.image_url}
//                                       alt={agent?.name}
//                                       fallbackText={agent?.name}
//                                       className="h-full w-full rounded-full"
//                                     />
//                                   </div>
//                                   <span className="text-2lg font-semibold text-popover-foreground">
//                                     {agent.name}
//                                   </span>
//                                 </CommandItem>
//                               </div>
//                             ))
//                           )}
//                         </CommandGroup>
//                         <CommandSeparator />
//                         <CommandGroup heading="Tools">
//                           {toolsList.map((tool:any, index:number) => (
//                             <div key={index} onClick={() => handleAddTools(tool)}>
//                               <CommandItem className="gap-4 items-center">
//                                 <div className="bg-gray-100 h-10 w-10 rounded-full flex justify-center items-center border-2 border-primary bg-cover bg-center">
//                                   <ImageWithFallback
//                                     src={tool.image_url}
//                                     alt={tool.name}
//                                     fallbackText={tool.name}
//                                     className="h-full w-full rounded-full"
//                                   />
//                                 </div>
//                                 <span className="text-2lg font-semibold text-popover-foreground">
//                                   {tool.name}
//                                 </span>
//                               </CommandItem>
//                             </div>
//                           ))}
//                         </CommandGroup>
//                         <CommandGroup heading="Custom Agents">
//                           {customAgent?.map((customAgent:any, index:number) => (
//                             <div key={index} onClick={() => handleAddNode(customAgent)}>
//                               <CommandItem className="gap-4 items-center">
//                                 <div className="bg-gray-100 h-10 w-10 rounded-full flex justify-center items-center border-2 border-primary bg-cover bg-center">
//                                   <ImageWithFallback
//                                     src=""
//                                     alt={customAgent?.name}
//                                     fallbackText={customAgent?.name}
//                                     className="h-full w-full rounded-full"
//                                   />
//                                 </div>
//                                 <span className="text-2lg font-semibold text-popover-foreground">
//                                   {customAgent.name}
//                                 </span>
//                               </CommandItem>
//                             </div>
//                           ))}
//                         </CommandGroup>

//                         <CommandGroup heading="Others">
//                           {UtilityNodesData.map((node, index) => (
//                             <div key={index} onClick={() => handleUtilityNode(node)}>
//                               <CommandItem className="gap-4 items-center">
//                                 <div className="bg-gray-100 h-10 w-10 rounded-full flex justify-center items-center border-2 border-primary bg-cover bg-center">
//                                   <ImageWithFallback
//                                     src=""
//                                     alt={node?.name}
//                                     fallbackText={node?.name}
//                                     className="h-full w-full rounded-full"
//                                   />
//                                 </div>
//                                 <span className="text-2lg font-semibold text-popover-foreground">
//                                   {node?.name}
//                                 </span>
//                               </CommandItem>
//                             </div>
//                           ))}
//                           <div onClick={() => handleAddStickyNote(StickyNoteNodeTemplate)}>
//                             <CommandItem className="gap-4 items-center">
//                               <div className="bg-gray-100 h-10 w-10 rounded-full flex justify-center items-center border-2 border-primary bg-cover bg-center">
//                                 <ImageWithFallback
//                                   src=""
//                                   alt={StickyNoteNodeTemplate?.name}
//                                   fallbackText={StickyNoteNodeTemplate?.name}
//                                   className="h-full w-full rounded-full"
//                                 />
//                               </div>
//                               <span className="text-2lg font-semibold text-popover-foreground">
//                                 {StickyNoteNodeTemplate?.name}
//                               </span>
//                             </CommandItem>
//                           </div>
//                         </CommandGroup>
//                       </CommandList>
//                     </Command>
//                   </SheetDescription>
//                 </SheetHeader>
//               </SheetContent>
//             </Sheet>
//             <TooltipContent className="p-1 bg-gray-400" arrowPadding={3}>
//               <p className="text-sm">Add Agents/Tools</p>
//             </TooltipContent>
//           </Tooltip>

//           <Tooltip>
//             <TooltipTrigger asChild>
//               <Button
//                 className="bg-primary text-primary-foreground font-bold rounded-xl"
//                 onClick={()=>handleAddStickyNote(StickyNoteNodeTemplate)}
//               >
//                 Add Note
//                <StickyNote  height={24} width={24}/>
//               </Button>
//             </TooltipTrigger>
//             <TooltipContent className="p-1 bg-gray-400" arrowPadding={3}>
//               <p className="text-sm">Add Sticky Note</p>
//             </TooltipContent>
//           </Tooltip>
//         </div>
//       </TooltipProvider>
//     </div>
//   )
// }

// export default ToolBar