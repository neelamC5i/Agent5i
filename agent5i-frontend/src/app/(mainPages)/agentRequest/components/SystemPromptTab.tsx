import React from "react";

interface SystemPromptTabProps {
  selectedAgent: any;
  refreshTrigger?: number;
}

const SystemPromptTab = ({ selectedAgent }: SystemPromptTabProps) => {
  return (
    <div className="mt-0 p-0">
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
            <path d="M17 6.1H3" />
            <path d="M21 12.1H3" />
            <path d="M15.1 18H3" />
          </svg>
          <h3 className="text-lg font-semibold">System Prompt</h3>
        </div>
        <div className="bg-white dark:bg-gray-800 p-4 rounded-xl border shadow-sm">
          {selectedAgent.system_prompt ? (
            <div className="bg-muted/30 p-3 rounded-lg font-mono">
              <pre className="text-sm whitespace-pre-wrap leading-relaxed">{selectedAgent.system_prompt}</pre>
            </div>
          ) : (
            <div className="flex items-center gap-2 text-muted-foreground italic p-4 bg-muted/20 rounded-lg">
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
              >
                <circle cx="12" cy="12" r="10" />
                <line x1="12" y1="8" x2="12" y2="12" />
                <line x1="12" y1="16" x2="12.01" y2="16" />
              </svg>
              <p>No system prompt provided.</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default SystemPromptTab;
