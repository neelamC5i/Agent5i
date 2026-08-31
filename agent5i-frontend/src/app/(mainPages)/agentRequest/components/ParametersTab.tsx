import React from "react";
import { renderCompactParams } from "./renderParams";
import { renderTools } from "./renderTools";

interface ParametersTabProps {
  selectedAgent: any;
  refreshTrigger?: number;
}

const ParametersTab = ({ selectedAgent }: ParametersTabProps) => {
  return (
    <div className="mt-0 p-0">
      {/* Input Parameters */}
      <div className="mb-6">
        <div className="flex items-center mb-2">
          <svg
            xmlns="http://www.w3.org/2000/svg"
            width="16"
            height="16"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
            className="mr-2 text-primary"
          >
            <path d="M12 2H2v10l9.29 9.29c.94.94 2.48.94 3.42 0l6.58-6.58c.94-.94.94-2.48 0-3.42L12 2Z" />
            <path d="M7 7h.01" />
          </svg>
          <h3 className="text-lg font-semibold">Input Parameters</h3>
        </div>
        <div className="bg-white dark:bg-gray-800 p-4 rounded-xl border shadow-sm">
          {renderCompactParams(selectedAgent.input_params || [])}
        </div>
      </div>

      {/* Tools */}
      <div>
        <div className="flex items-center mb-2">
          <svg
            xmlns="http://www.w3.org/2000/svg"
            width="16"
            height="16"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
            className="mr-2 text-primary"
          >
            <path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z" />
          </svg>
          <h3 className="text-lg font-semibold">Tools</h3>
        </div>
        <div className="bg-white dark:bg-gray-800 p-4 rounded-xl border shadow-sm">
          {renderTools(selectedAgent.tools || "[]")}
        </div>
      </div>
    </div>
  );
};

export default ParametersTab;
