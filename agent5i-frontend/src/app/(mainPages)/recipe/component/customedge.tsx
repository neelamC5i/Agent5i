// import { PlusIcon } from "@radix-ui/react-icons";
// import { PlusIcon } from "@radix-ui/react-icons";
import { BaseEdge, EdgeProps, getBezierPath } from "reactflow";
// & { onPlusClick: () => void}

const CustomEdge = (props: EdgeProps) => {
  const {
    sourceX,
    sourceY,
    targetX,
    targetY,
    sourcePosition,
    targetPosition,
    style = {},
    markerEnd,
    selected
    // onPlusClick
  } = props;

  // Calculate the bezier path and the middle point of the edge
  const [edgePath] = getBezierPath({
    sourceX,
    sourceY,
    sourcePosition,
    targetX,
    targetY,
    targetPosition
  });


  const edgeStyle = {
    stroke: selected ? "#3b82f6" : "#b1b1b7", // blue when selected, light gray when not
    strokeWidth: selected ? 3 : 2,            // thicker when selected
    transition: "stroke 0.2s, stroke-width 0.2s", // smooth transition
    ...style
  };
  return (
    <>
      <BaseEdge
        path={edgePath}
        markerEnd={markerEnd || "url(#react-flow__arrowhead)"} 
        style={edgeStyle}
      />

      {/* <foreignObject width={20} height={20} x={labelX - 10} y={labelY - 10} style={{ overflow: "visible" }}>
        <div
          onClick={onPlusClick}
          style={{
            display: "flex",
            justifyContent: "center",
            alignItems: "center",
            width: "24px",
            height: "24px",
            borderRadius: "50%",
            background: "white",
            color: "#4169E1",

            fontWeight: "bold",
            border: "2px solid #4169E1"
          }}
        >
          <PlusIcon className="w-5 h-5" />
        </div>
      </foreignObject> */}
    </>
  );
};

export default CustomEdge;
