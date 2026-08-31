import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { MinusCircleIcon } from "lucide-react";
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

interface OutputStructureProps {
  outputTypes: any[];
  onAddOutputType: () => void;
  onDeleteOutputType: (index: number) => void;
  onOutputTypeChange: (index: number, field: string, value: string) => void;
  isDisabled?: boolean;
}

const OutputStructure = ({
  outputTypes,
  onAddOutputType,
  onDeleteOutputType,
  onOutputTypeChange,
  isDisabled = false
}: OutputStructureProps) => {

  const handleMinusCircleClick = (index: number) => {
    if (!isDisabled) {
      onDeleteOutputType(index);
    }
  }
  return (
    <>
      <div>
        <Button variant="link" onClick={onAddOutputType} disabled={isDisabled}>
          Add Output Structure
        </Button>
      </div>
      <div className="m-2 space-y-2">
        {outputTypes?.map((output: any, index: number) => (
          <div key={index} className="flex space-x-2 items-center">
            <Input
              type="text"
              value={output.outputKey}
              onChange={(e) => onOutputTypeChange(index, "outputKey", e.target.value)}
              placeholder="Output Key"
              className="text-sm p-2 rounded w-1/3"
              disabled={isDisabled}
            />

            <Select
              onValueChange={(value) => onOutputTypeChange(index, "outputKeyType", value)}
              value={output.outputKeyType}
              disabled={isDisabled}
            >
              <SelectTrigger className="w-1/5">
                <SelectValue placeholder="Select type" />
              </SelectTrigger>
              <SelectContent>
                <SelectGroup>
                  <SelectItem value="str">Text</SelectItem>
                  <SelectItem value="list">List</SelectItem>
                  <SelectItem value="dict">Dict</SelectItem>
                  <SelectItem value="bool">True/False</SelectItem>
                  <SelectItem value="int">Number</SelectItem>
                  <SelectItem value="float">Decimal</SelectItem>
                </SelectGroup>
              </SelectContent>
            </Select>
            <Input
              type="text"
              value={output.outputDescription}
              onChange={(e) => onOutputTypeChange(index, "outputDescription", e.target.value)}
              placeholder="Output Description"
              className="text-sm p-2 rounded"
              disabled={isDisabled}
            />
            <MinusCircleIcon className="w-1/10" color="red" onClick={() => handleMinusCircleClick(index)} />
          </div>
        ))}
      </div>
    </>
  );
};

export default OutputStructure;
