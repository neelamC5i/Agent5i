import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { useState, useEffect } from "react";
import { PlusIcon } from "@radix-ui/react-icons";
import { ChevronDownCircleIcon, ChevronUpCircleIcon } from "lucide-react";
interface Variable {
  name: string;
  title: string;
  description: string;
  field_type?: string;
  placeholder?: string;
  values?: string[];
  filetype_allowed?: string[];
  input?: string | number;
  min?: number;
  max?: number;
  step?: number;
}
const NewVariableDialog = ({ setParsedData }: any) => {
  const [variableName, setVariableName] = useState("");
  const [description, setDescription] = useState("");
  const [selectedType, setSelectedType] = useState("text");
  const [dropdownValues, setDropdownValues] = useState("");
  const [allowedFileTypeValue, setAllowedFileTypeValue] = useState("");
  const [placeholder, setPlaceholder] = useState("");
  const [sliderMin, setSliderMin] = useState(0);
  const [sliderMax, setSliderMax] = useState(1);
  const [sliderStep, setSliderStep] = useState(0.1);
  const [isExpanded, setIsExpanded] = useState(true);
  // const [, setExistingNames] = useState<string[]>([]);
  const [nameError, setNameError] = useState("");

  // Update existing names whenever parsedData changes
  useEffect(() => {
    setParsedData((prev: any) => {
      if (prev?.input_params) {
        // Create normalized names list by trimming and formatting all names
         prev.input_params.map((param: Variable) => 
          param.name.trim().replaceAll(" ", "_").toLowerCase()
        );
        // setExistingNames(names);
      }
      return prev;
    });
  }, [setParsedData]);

  // Add a new useEffect to update the existingNames whenever the input_params change
  useEffect(() => {
    const intervalId = setInterval(() => {
      setParsedData((prev: any) => {
        if (prev?.input_params) {
           prev.input_params.map((param: Variable) => 
            param.name.trim().replaceAll(" ", "_").toLowerCase()
          );
          // setExistingNames(names);
        }
        return prev;
      });
    }, 500); // Check every half second

    return () => clearInterval(intervalId);
  }, [setParsedData]);

  const validateVariableName = (name: string) => {
    const formattedName = name.trim().replaceAll(" ", "_").toLowerCase();
    
    // Get fresh data directly from parsedData
    let nameExists = false;
    
    setParsedData((prev: any) => {
      if (prev?.input_params) {
        // Check against current input_params
        const currentNames = prev.input_params.map((param: Variable) => 
          param.name.trim().replaceAll(" ", "_").toLowerCase()
        );
        nameExists = currentNames.includes(formattedName);
      }
      return prev;
    });
    
    if (nameExists) {
      setNameError(`Variable name '${name.trim()}' already exists. Please use a unique name.`);
      return false;
    }
    
    setNameError("");
    return true;
  };

  const isCreateDisabled =
    !variableName.trim() ||
    !!nameError ||
    (selectedType === "list" && !dropdownValues.trim()) ||
    (selectedType === "file" && !allowedFileTypeValue.trim());

  const handleVariableNameChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const newName = e.target.value;
    setVariableName(newName);
    if (newName.trim()) {
      validateVariableName(newName);
    } else {
      setNameError("");
    }
  };

  const handleCreate = () => {
    const formattedName = variableName.trim().replaceAll(" ", "_").toLowerCase();
    
    if (!validateVariableName(variableName)) {
      return;
    }

    let newVariable: Variable = {
      name: formattedName,
      title: variableName.trim(),
      description: description
    };

    if (selectedType === "text") {
      newVariable = {
        ...newVariable,
        field_type: "text",
        placeholder: placeholder
      };
    } else if (selectedType === "list") {
      newVariable = {
        ...newVariable,
        field_type: "dropdown",
        input: dropdownValues.split(",")[0].trim(),
        values: dropdownValues.split(",").map((value) => value.trim())
      };
    } else if (selectedType === "file") {
      newVariable = {
        ...newVariable,
        field_type: "file",
        filetype_allowed: allowedFileTypeValue.split(",").map((value) => value.trim())
      };
    } else if (selectedType === "slider") {
      newVariable = {
        ...newVariable,
        field_type: "slider",
        min: sliderMin,
        max: sliderMax,
        step: sliderStep,
        input: sliderMin
      };
    } else {
      newVariable = {
        ...newVariable,
        field_type: "text",
        placeholder: placeholder
      };
    }
    
    setParsedData((prev: any) => {
      const updatedInputParams = [...(prev.input_params || []), newVariable];
      // setExistingNames(updatedInputParams.map((param: Variable) => param.name));
      return {
        ...prev,
        input_params: updatedInputParams
      };
    });
    
    // Reset form fields
    setVariableName("");
    setDescription("");
    setDropdownValues("");
    setAllowedFileTypeValue("");
    setPlaceholder("");
    setNameError("");
    setSelectedType("text");
    setSliderMin(0);
    setSliderMax(1);
    setSliderStep(0.1);
  };

  return (
    <div className="border  p-4 rounded ">
      {/* Grid layout for first three inputs */}
      <div className="flex  justify-between">
        <Label className="text-sm font-semibold text-primary">Add Inputs</Label>
        {isExpanded ? (
          <ChevronUpCircleIcon onClick={() => setIsExpanded(!isExpanded)} className="cursor-pointer" />
        ) : (
          <ChevronDownCircleIcon onClick={() => setIsExpanded(!isExpanded)} className="cursor-pointer" />
        )}
      </div>

      {isExpanded && (
        <>
          <p className="text-red-500 text-xs">Fields marked with * are mandatory</p>
          <div className="grid grid-cols-3 gap-2">
            <div>
              <Label className="text-sm font-semibold">Input Type</Label>
              <Select value={selectedType} onValueChange={setSelectedType}>
                <SelectTrigger>
                  <SelectValue placeholder="Select field type" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="text">Text</SelectItem>
                  <SelectItem value="list">List</SelectItem>
                  <SelectItem value="file">File</SelectItem>
                  <SelectItem value="textara">Text area</SelectItem>
                  <SelectItem value="url">Url</SelectItem>
                  <SelectItem value="domain">Website domain</SelectItem>
                  <SelectItem value="slider">Slider</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div>
              <Label htmlFor="variable-name" className="text-sm font-semibold">
                Variable Name <span className="text-red-500">*</span>
              </Label>
              <Input
                id="variable-name"
                placeholder="Add a name"
                value={variableName}
                onChange={handleVariableNameChange}
              />
              {nameError && <p className="text-red-500 text-xs mt-1">{nameError}</p>}
            </div>
            <div>
              <Label htmlFor="description" className="text-sm font-semibold">
                Description
              </Label>
              <Input
                id="description"
                placeholder="Describe your variable"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
              />
            </div>
          </div>

          {/* Conditional Inputs in Grid */}
          <div className="grid grid-cols-3 gap-4">
            {selectedType === "text" && (
              <div>
                <Label htmlFor="text-placeholder" className="text-sm font-semibold">
                  Placeholder (optional)
                </Label>
                <Input
                  id="text-placeholder"
                  placeholder="Enter placeholder"
                  value={placeholder}
                  onChange={(e) => setPlaceholder(e.target.value)}
                />
              </div>
            )}

            {selectedType === "list" && (
              <div>
                <Label htmlFor="dropdown-values" className="text-sm font-semibold">
                  Dropdown Values (comma-separated) <span className="text-red-500">*</span>
                </Label>
                <Input
                  id="dropdown-values"
                  placeholder="e.g., Option1, Option2, Option3"
                  value={dropdownValues}
                  onChange={(e) => setDropdownValues(e.target.value)}
                />
              </div>
            )}

            {selectedType === "file" && (
              <div>
                <Label htmlFor="allowed-file-types" className="text-sm font-semibold">
                  Allowed File Types (comma-separated) <span className="text-red-500">*</span>
                </Label>
                <Input
                  id="allowed-file-types"
                  placeholder="e.g., jpg, png, jpeg"
                  value={allowedFileTypeValue}
                  onChange={(e) => setAllowedFileTypeValue(e.target.value)}
                />
              </div>
            )}

            {selectedType === "slider" && (
              <>
                <div>
                  <Label htmlFor="slider-min" className="text-sm font-semibold">
                    Min Value <span className="text-red-500">*</span>
                  </Label>
                  <Input
                    id="slider-min"
                    type="number"
                    value={sliderMin}
                    onChange={(e) => setSliderMin(parseFloat(e.target.value))}
                  />
                </div>
                <div>
                  <Label htmlFor="slider-max" className="text-sm font-semibold">
                    Max Value <span className="text-red-500">*</span>
                  </Label>
                  <Input
                    id="slider-max"
                    type="number"
                    value={sliderMax}
                    onChange={(e) => setSliderMax(parseFloat(e.target.value))}
                  />
                </div>
                <div>
                  <Label htmlFor="slider-step" className="text-sm font-semibold">
                    Step Value <span className="text-red-500">*</span>
                  </Label>
                  <Input
                    id="slider-step"
                    type="number"
                    value={sliderStep}
                    onChange={(e) => setSliderStep(parseFloat(e.target.value))}
                  />
                </div>
              </>
            )}
          </div>
          <div className="flex mt-1 justify-end ">
            <Button
              disabled={isCreateDisabled}
              onClick={handleCreate}
              variant="secondary"
              size="sm"
              className={" text-1lg rounded-xl  flex-wrap gap-2 "}
            >
              <PlusIcon fontWeight="bold" width="16" height="16" />
              Create
            </Button>
          </div>
        </>
      )}
    </div>
  );
};

export default NewVariableDialog;
