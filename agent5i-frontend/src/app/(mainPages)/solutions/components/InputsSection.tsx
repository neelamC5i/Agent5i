import React from "react";
import {
  Select,
  SelectContent,
  SelectGroup,
  SelectItem,
  SelectLabel,
  SelectTrigger,
  SelectValue
} from "@/components/ui/select";
import { Input } from "@/components/ui/input";

interface InputsSectionProps {
  renderData: any;
  specialInputs: any[];
  selectedSpecialInput: string | null;
  setSelectedSpecialInput: (value: string | null) => void;
  setRenderData: (callback: (prevData: any) => any) => void;
  includeField: string[];
  handleInputChange: (nodeId: string, paramName: string, value: any) => void;
  expandedSection: string | null;
  setExpandedSection: (value: string | null | ((prev: string | null) => string | null)) => void;
}

const InputsSection: React.FC<InputsSectionProps> = ({
  renderData,
  specialInputs,
  selectedSpecialInput,
  setSelectedSpecialInput,
  setRenderData,
  includeField,
  handleInputChange,
  expandedSection,
  setExpandedSection
}) => {
  // Render input fields based on the field type
  const renderInputField = (node: any, param: any) => {
    // Get the value from the input property
    const fieldValue = param.input || "";

    switch (param.field_type) {
      case "text":
        return (
          <Input
            id={`${node.id}-${param.name}`}
            value={fieldValue}
            placeholder={param.placeholder || ""}
            className=" text-sm p-2 rounded "
            onChange={(e) => handleInputChange(node.id, param.name, e.target.value)}
          />
        );

      case "dropdown": {
        const options = (Array.isArray(param.values) ? param.values : [])
          .map((o: unknown) => String(o))
          .filter((o: string) => o.length > 0);
        const safeValue =
          fieldValue !== undefined && fieldValue !== null && fieldValue !== "" && options.includes(String(fieldValue))
            ? String(fieldValue)
            : undefined;
        if (options.length === 0) {
          return (
            <div className="w-full rounded-md border border-input bg-muted/30 px-3 py-2 text-sm text-muted-foreground">
              {param.placeholder || "No options available"}
            </div>
          );
        }
        return (
          <div className="w-full">
            <Select
              value={safeValue}
              onValueChange={(value) => handleInputChange(node.id, param.name, value)}
            >
              <SelectTrigger className="w-full">
                <SelectValue placeholder={param.placeholder || "Select an option"} />
              </SelectTrigger>
              <SelectContent>
                {options.map((option: string) => (
                  <SelectItem key={option} value={option}>
                    {option}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        );
      }

      case "slider":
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

      default:
        return <p>Unsupported field type: {param.field_type}</p>;
    }
  };

  return (
    <div className="mb-4">
      <div
        className="flex justify-between items-center cursor-pointer"
        onClick={() => setExpandedSection((prev: any) => (prev === "inputs" ? null : "inputs"))}
      >
        <h3 className="text-lg font-semibold">Inputs</h3>
        <button className="p-1">
          {expandedSection === "inputs" ? (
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

      {expandedSection === "inputs" && (
        <div className="space-y-4 mt-3">
          {/* JD Selection */}
          <div className="space-y-1">
            <label className="text-sm text-muted-foreground font-semibold">Select JD</label>
            <Select
              value={selectedSpecialInput || ""}
              onValueChange={(value) => {
                setSelectedSpecialInput(value);

                // Find the selected job description
                const selectedJD = specialInputs.find((input) => input.job_title === value);

                if (selectedJD) {
                  // Update renderData by matching input param names with JD keys
                  setRenderData((prevData: any) => {
                    const newData = JSON.parse(JSON.stringify(prevData));

                    // Add jd property to renderData
                    newData.jd = selectedJD?.job_title || "others";

                    newData.nodes.forEach((node: any) => {
                      if (node.data.input_params) {
                        node.data.input_params.forEach((param: any) => {
                          // Special handling for SQL query parameter
                          if (selectedJD[param.name] !== undefined) {
                            param.input = selectedJD[param.name];
                          }
                        });
                      }
                    });

                    return newData;
                  });
                }
              }}
            >
              <SelectTrigger className="w-full">
                <SelectValue placeholder="Select a job title" />
              </SelectTrigger>
              <SelectContent>
                <SelectGroup>
                  <SelectLabel>Job Titles</SelectLabel>
                  {specialInputs.map((input, index) => (
                    <SelectItem key={index} value={input.job_title}>
                      {input.job_title}
                    </SelectItem>
                  ))}
                </SelectGroup>
              </SelectContent>
            </Select>
          </div>

          {/* Regular Inputs */}
          {renderData.nodes.map((node: any) =>
            node.data.input_params
              ?.filter((param: any) => param.field_type !== "slider")
              .map((param: any, index: number) =>
                includeField.includes(param.name) || !param.title
                  ? node.data.name !== "CVFilterAgent" && (
                      <div key={`${node.id}-${param.name}-${index}`} className="space-y-1">
                        <label
                          htmlFor={`${node.id}-${param.name}`}
                          className="text-sm text-muted-foreground font-semibold"
                        >
                          {param.title || param.name}
                        </label>
                        {renderInputField(node, param)}
                      </div>
                    )
                  : null
              )
          )}
        </div>
      )}
    </div>
  );
};

export default InputsSection;
