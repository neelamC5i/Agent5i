import React, { useState } from "react";
import { Button } from "@/components/ui/button";
import InputsSection from "./InputsSection";
import WeightageSection from "./WeightageSection";

interface ConfigurationPanelProps {
  renderData: any;
  specialInputs: any[];
  selectedSpecialInput: string | null;
  setSelectedSpecialInput: (value: string | null) => void;
  setRenderData: (callback: (prevData: any) => any) => void;
  handleApplyClick: () => void;
  isLoading: boolean;
  includeField: string[];
  handleInputChange: (nodeId: string, paramName: string, value: any) => void;
}

const ConfigurationPanel: React.FC<ConfigurationPanelProps> = ({
  renderData,
  specialInputs,
  selectedSpecialInput,
  setSelectedSpecialInput,
  setRenderData,
  handleApplyClick,
  isLoading,
  includeField,
  handleInputChange
}) => {
  const [expandedSection, setExpandedSection] = useState<string | null>("inputs");

  return (
    <div className="w-[30%] p-4 border-r h-full overflow-y-auto flex flex-col">
      {/* Inputs Section - Expandable */}
      <InputsSection
        renderData={renderData}
        specialInputs={specialInputs}
        selectedSpecialInput={selectedSpecialInput}
        setSelectedSpecialInput={setSelectedSpecialInput}
        setRenderData={setRenderData}
        includeField={includeField}
        handleInputChange={handleInputChange}
        expandedSection={expandedSection}
        setExpandedSection={setExpandedSection}
      />

      {/* Weightage Section - Expandable */}
      {renderData.nodes.some((node: any) =>
        node.data.input_params?.some((param: any) => param.field_type === "slider")
      ) && (
        <WeightageSection
          renderData={renderData}
          handleInputChange={handleInputChange}
          expandedSection={expandedSection}
          setExpandedSection={setExpandedSection}
        />
      )}

      {/* Apply Button - Push to bottom with flex-grow */}
      <div className="flex justify-end mt-auto pt-4 border-t">
        <Button
          className="rounded-lg h-8 w-24 bg-primary hover:text-secondarybackground"
          onClick={handleApplyClick}
          disabled={isLoading}
        >
          Apply
        </Button>
      </div>
    </div>
  );
};

export default ConfigurationPanel;
