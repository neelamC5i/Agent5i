"use client";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import {
  Select,
  SelectContent,
  SelectGroup,
  SelectItem,
  SelectLabel,
  SelectTrigger,
  SelectValue
} from "@/components/ui/select";
import EditableStyledInput from "./EditableStyledInput";

const RenderInputField = ({
  input,
  index,
  inputValues,
  handleInputChange,
  handleDropdownChange,
  handleSliderChange,
  isDisabled = false,
  isFileUploadEnabled = false,
  previousSteps,
  sourceNodes,
  currentStep
}: any) => {

  const steps = previousSteps || sourceNodes || [];

  const handleStyledInputChange = (value: string) => {
    const mockEvent = {
      target: {
        value
      }
    };
    handleInputChange(index, mockEvent);
  };

  switch (input.field_type) {
    case "dropdown": {
      // Radix Select throws if value is "" or not in items, or if SelectItem value is "".
      const options = (Array.isArray(input.values) ? input.values : [])
        .map((o: unknown) => String(o))
        .filter((o: string) => o.length > 0);
      const raw = inputValues[index];
      const safeValue =
        raw !== undefined && raw !== null && raw !== "" && options.includes(String(raw))
          ? String(raw)
          : undefined;

      if (options.length === 0) {
        return (
          <div
            className="flex h-9 items-center rounded-md border border-input bg-muted/30 px-3 text-sm text-muted-foreground"
            title={input.description}
          >
            {input.placeholder || "No options available"}
          </div>
        );
      }

      return (
        <Select
          disabled={isDisabled}
          onValueChange={(value) => handleDropdownChange(index, value)}
          value={safeValue}
        >
          <SelectTrigger className="h-9 text-sm">
            <SelectValue placeholder={input.placeholder || input.title || "Select"} />
          </SelectTrigger>
          <SelectContent>
            <SelectGroup>
              <SelectLabel>{input.title}</SelectLabel>
              {options.map((option: string) => (
                <SelectItem key={option} value={option}>
                  {option}
                </SelectItem>
              ))}
            </SelectGroup>
          </SelectContent>
        </Select>
      );
    }

    case "slider":
      return (
        <div className="flex items-center gap-3">
          <input
            disabled={isDisabled}
            type="range"
            min={input.min}
            max={input.max}
            step={input.step}
            value={inputValues[index]}
            onChange={(event) => handleSliderChange(index, event)}
            className="w-full accent-primary"
          />
          <span className="text-sm font-medium tabular-nums min-w-[2ch] text-right">{inputValues[index]}</span>
        </div>
      );

    case "password":
      return (
        <Input
          disabled={isDisabled}
          type="password"
          placeholder={input.placeholder}
          value={inputValues[index]}
          onChange={(event) => handleInputChange(index, event)}
          autoComplete="new-password"
          className="h-9 text-sm"
        />
      );
    case "file":
      return isFileUploadEnabled ? (
        <Input
          disabled={isDisabled}
          type="file"
          placeholder={input.placeholder}
          onChange={(event) => handleInputChange(index, event)}
          className="h-9 text-sm"
        />
      ) : (
        <Textarea
          disabled={isDisabled}
          placeholder={input.placeholder}
          value={inputValues[index]}
          onChange={(event) => handleInputChange(index, event)}
          className="text-sm min-h-[36px] resize-y"
        />
      );

    default:
      return (
        <EditableStyledInput
          disabled={isDisabled}
          placeholder={input.placeholder}
          value={inputValues[index]}
          onChange={handleStyledInputChange}
          previousSteps={steps}
          currentStep={currentStep}
        />
      );
  }
};

export default RenderInputField;
