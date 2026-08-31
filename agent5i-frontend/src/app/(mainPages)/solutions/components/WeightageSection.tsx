import React from "react";

interface WeightageSectionProps {
  renderData: any;
  handleInputChange: (nodeId: string, paramName: string, value: any) => void;
  expandedSection: string | null;
  setExpandedSection: React.Dispatch<React.SetStateAction<string | null>>;
}

const WeightageSection: React.FC<WeightageSectionProps> = ({
  renderData,
  handleInputChange,
  expandedSection,
  setExpandedSection
}) => {
  const renderInputField = (node: any, param: any) => {
    const fieldValue = param.input || "";
    return (
      <div className="flex flex-col">
        <input
          type="range"
          id={`${node.id}-${param.name}`}
          min={param.min || 0}
          max={param.max || 100}
          step={param.step || 5}
          value={fieldValue === "" ? 0 : fieldValue}
          className="w-full"
          onChange={(e) => handleInputChange(node.id, param.name, e.target.value)}
        />
      </div>
    );
  };

  return (
    <div className="mt-4 pt-4 border-t">
      <div
        className="flex justify-between items-center cursor-pointer"
        onClick={() => setExpandedSection((prev: string | null) => (prev === "weightage" ? null : "weightage"))}
      >
        <h3 className="text-lg font-semibold">Weightage</h3>
        <button className="p-1">
          {expandedSection === "weightage" ? (
            <svg
              xmlns="http://www.w3.org/2000/svg"
              width="20"
              height="20"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="4"
              strokeLinecap="round"
              strokeLinejoin="round"
              className="lucide lucide-chevron-up"
            >
              <path d="m18 15-6-6-6 6" />
            </svg>
          ) : (
            <svg
              xmlns="http://www.w3.org/2000/svg"
              width="20"
              height="20"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="4"
              strokeLinecap="round"
              strokeLinejoin="round"
              className="lucide lucide-chevron-down"
            >
              <path d="m6 9 6 6 6-6" />
            </svg>
          )}
        </button>
      </div>

      {expandedSection === "weightage" && (
        <div className="space-y-4 mt-3">
          {renderData.nodes.map((node: any) =>
            node.data.input_params
              ?.filter((param: any) => param.field_type === "slider")
              .map(
                (param: any, index: number) =>
                  param.name !== "tokens" && (
                    <div key={`${node.id}-${param.name}-${index}`} className="pb-3">
                      <div className="space-y-1">
                        <div className="flex justify-between items-center">
                          <label
                            htmlFor={`${node.id}-${param.name}`}
                            className="text-sm text-muted-foreground font-semibold"
                          >
                            {param.title || param.name}
                          </label>
                          <span className="text-sm text-gray-500">{param.input || param.defaultValue || "0"}</span>
                        </div>
                        {renderInputField(node, param)}
                      </div>
                    </div>
                  )
              )
          )}
        </div>
      )}
    </div>
  );
};

export default WeightageSection;
