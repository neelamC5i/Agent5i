"use client";
import React from "react";
import { Label } from "@/components/ui/label";
import { GroupedMultiSelect } from "@/components/ui/GroupedMultiSelect";

interface ToolsTabProps {
  toolsList: any[];
  selectedTools: string[];
  setSelectedTools: (tools: string[]) => void;
  mcpToolsList: any[];
  selectedMcpTools: string[];
  setSelectedMcpTools: (tools: string[]) => void;
  skillsList: any[];
  selectedSkills: string[];
  setSelectedSkills: (skills: string[]) => void;
  setParsedData: (data: any) => void;
  setHasUnsavedChanges: (value: boolean) => void;
}

const ToolsTab: React.FC<ToolsTabProps> = ({
  toolsList,
  selectedTools,
  setSelectedTools,
  mcpToolsList,
  selectedMcpTools,
  setSelectedMcpTools,
  skillsList,
  selectedSkills,
  setSelectedSkills,
  setParsedData,
  setHasUnsavedChanges
}) => {
  return (
    <div className="w-full p-4 flex flex-col gap-2">
      <Label className="block text-xl font-semibold mb-2">Select Tools</Label>
      <GroupedMultiSelect
        groups={[
          {
            groupLabel: "Tools",
            items:
              toolsList?.map((item: any) => ({
                value: item.name,
                label: item.name,
                description: item.description || "No description available.",
              })) || []
          },
          {
            groupLabel: "MCP Tools", 
            items:
              mcpToolsList?.map((item: any) => ({
                value: item.name,
                label: item.name,
                description: item.description || "No description available.",
              })) || []
          },
          {
            groupLabel: "Skills",
            items:
              skillsList?.map((item: any) => ({
                value: item.name,
                label: item.name,
                description: item.description || "No description available.",
              })) || []
          }
        ]}
        selected={{
          "Tools": selectedTools || [],
          "MCP Tools": selectedMcpTools || [],
          "Skills": selectedSkills || []
        }}
        onChange={(selectedItems) => {
          const regularTools = selectedItems["Tools"] || [];
          const mcpTools = selectedItems["MCP Tools"] || [];
          const skills = selectedItems["Skills"] || [];

          setParsedData((prev: any) => ({
            ...prev,
            tools: regularTools,
            mcp_tools: mcpTools,
            skills: skills
          }));
          setSelectedTools(regularTools);
          setSelectedMcpTools(mcpTools);
          setSelectedSkills(skills);
          setHasUnsavedChanges(true);
        }}
        placeholder="select tools, MCP tools, and skills"
      />
    </div>
  );
};

export default ToolsTab;
