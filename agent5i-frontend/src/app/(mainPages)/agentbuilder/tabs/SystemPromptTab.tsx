"use client";
import React from "react";
import { Textarea } from "@/components/ui/textarea";

interface SystemPromptTabProps {
  formData: {
    system_prompt: string;
  };
  handleSystemPromptChange: (value: string) => void;
}

const SystemPromptTab: React.FC<SystemPromptTabProps> = ({
  formData,
  handleSystemPromptChange
}) => {
  return (
    <div>
      <Textarea
        placeholder="Enter system prompt..."
        value={formData.system_prompt}
        onChange={(e) => handleSystemPromptChange(e.target.value)}
        className="min-h-[200px]"
      />
    </div>
  );
};

export default SystemPromptTab;