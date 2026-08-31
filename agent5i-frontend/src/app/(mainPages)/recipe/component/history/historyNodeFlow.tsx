"use client";

import { useCallback, useState } from "react";
import {
  ReactFlow,
  Background,
  Node,
  Edge,
  NodeChange,
  applyNodeChanges,
  EdgeChange,
  applyEdgeChanges,
  MiniMap
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";

// import { useRouter } from "next/navigation";
// import { useToast } from "@/hooks/use-toast";
import CustomEdge from "../customedge";
import HistoryCustomNode from "./historyCustomNode";
import { ArrowLeftIcon } from "@radix-ui/react-icons";
import { useRouter } from "next/navigation";
import StickynoteNode from "../stickynote/StickynoteNode";
import ForLoopEndNode from "../forloop/ForLoopEndNode";
import ForLoopStartNode from "../forloop/ForLoopStartNode";

const proOptions = { hideAttribution: true };
const edgeTypes = {
  "custom-edge": CustomEdge
};

function HistoryNodeFlow({ selectedHistory, setSelectedRecipe }: any) {
  const initialNodes: Node[] = selectedHistory?.recipe_data?.nodes;
  const initialEdges: Edge[] = selectedHistory?.recipe_data?.edges;
  const initialStickyNotes: Node[] = selectedHistory?.recipe_data?.stickyNotes || [];
  const [nodes, setNodes] = useState<Node[]>(initialNodes);
  const [edges, setEdges] = useState<Edge[]>(initialEdges);
  const [stickynotes, setStickynotes] = useState<Node[]>(initialStickyNotes);
  const router = useRouter()
  // const { toast } = useToast();
  const onNodesChange = useCallback((changes: NodeChange[]) => setNodes((nds) => applyNodeChanges(changes, nds)), []);

  const onEdgesChange = useCallback((changes: EdgeChange[]) => setEdges((eds) => applyEdgeChanges(changes, eds)), []);

  const onStickyNotesChange = useCallback((changes: NodeChange[]) => {
    setStickynotes((notes) => {
      const updatedNotes = applyNodeChanges(changes, notes);
      return JSON.stringify(notes) === JSON.stringify(updatedNotes) ? notes : updatedNotes;
    });
  }, [setStickynotes]);

  function findSourceNodes(selectedNodeId: any) {
    const sourceEdges = edges.filter((edge: any) => edge.target === selectedNodeId);
    const sourceNodeIds = sourceEdges.map((edge: any) => edge.source);
    const sourceNodes = nodes.filter((node: any) => sourceNodeIds.includes(node.id));

    return sourceNodes;
  }
  return (
    <div>
      <div className="flex p-2 pl-4 gap-2 text-primary cursor-pointer w-32" onClick={() => router.back()}>
        <ArrowLeftIcon width="20" height="20" />
        <h3>Back</h3>
      </div>
      <div className=" flex ">
        <div
          className="w-[97%]"
          style={{
            height: "80vh",
            overflow: "hidden"
          }}
        >
          <ReactFlow
            selectNodesOnDrag={false}
            elevateNodesOnSelect={false}
            nodes={[...nodes, ...stickynotes]}
            proOptions={proOptions}
            nodesDraggable
            onNodesChange={(changes) => {
              // Filter changes based on node ID prefix
              const nodeChanges = changes.filter(
                (change) => 'id' in change && (!change.id || !change.id.toString().startsWith('note-'))
              );
              const stickyChanges = changes.filter(
                (change) => 'id' in change && change.id && change.id.toString().startsWith('note-')
              );

              if (nodeChanges.length > 0) onNodesChange(nodeChanges);
              if (stickyChanges.length > 0) onStickyNotesChange(stickyChanges);
            }}
            edges={edges}
            onEdgesChange={onEdgesChange}
            edgeTypes={edgeTypes}
            nodeTypes={{
              custom: (nodeData) => (
                <HistoryCustomNode
                  data={nodeData.data}
                  node={nodeData}
                  nodes={nodes}
                  selectedHistory={selectedHistory}
                  findSourceNodes={findSourceNodes}
                  setSelectedRecipe={setSelectedRecipe}
                />
              ),
              "for-loop-start": (nodeData) => (
                <ForLoopStartNode
                  key={nodeData.id}
                  data={nodeData.data}
                  node={nodeData}
                  allNodes={nodes}
                  // onDelete={deleteNodeAndEdges}
                  findSourceNodes={findSourceNodes}
                  isHistory={true}
                />),
              "for-loop-end": (nodeData) => (
                <ForLoopEndNode
                  key={nodeData.id}
                  data={nodeData.data}
                  node={nodeData}
                  allNodes={nodes}
                  // onDelete={deleteNodeAndEdges}
                  findSourceNodes={findSourceNodes}
                  isHistory={true}
                />),
              "sticky-note": (nodeData) => (
                <StickynoteNode
                  key={nodeData.id}
                  data={nodeData.data}
                  node={nodeData}
                  isHistory={true}
                />
              ),
            }}
            maxZoom={0.8}
            panOnScroll={true}
          >
            <Background />
            <MiniMap pannable nodeColor="blue" nodeStrokeWidth={8} zoomable bgColor="#e6e6e6" ariaLabel="" />
            {/* <Controls /> */}
          </ReactFlow>
        </div>
      </div>
    </div>
  );
}

export default HistoryNodeFlow;
