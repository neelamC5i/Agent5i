import { Handle, Position } from "@xyflow/react";
import React from "react";

const ConditionalNode = () => {
  return (
    <>
      <div className="w-32 h-20 bg-card  shadow-xl rounded-lg  border-2 border-l-[24px] p-2 text-center flex items-center justify-center ">
        {/* Node Content */}

        <span className="text-xl font-semibold ">IF </span>

        <Handle
          type="target"
          id="id"
          position={Position.Left}
          style={{ top: "50%", width: "15px", height: "15px" }}
          // onConnect={(params) => console.log("handle onConnect", params)}
        />

        <Handle
          type="source"
          id="red"
          position={Position.Right}
          style={{ top: "30%", background: "red", width: "15px", height: "15px" }}
          // onConnect={(params) => console.log("handle onConnect", params)}
        />

        <Handle
          type="source"
          position={Position.Right}
          id="blue"
          style={{ top: "70%", background: "green", width: "15px", height: "15px" }}
        />
        <span className="absolute text-[12px] right-[-48px] top-[25%]">False</span>
        <span className="absolute text-[12px] right-[-45px] top-[58%]">True</span>
      </div>
    </>
  );
};

export default ConditionalNode;
