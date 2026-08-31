import { useState } from "react";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { PlusIcon } from "@radix-ui/react-icons";

const AddOutputStructure = ({ setParsedData }: any) => {
  const [outputKey, setOutputKey] = useState("");
  const [outputDescription, setOutputDescription] = useState("");
  const [outputKeyType, setOutputKeyType] = useState("str");

  const handleCreate = () => {
    const newOutputParam = {
      outputKey,
      outputDescription,
      outputKeyType
    };

    setParsedData((prev: any) => ({
      ...prev,
      output_params: [...(prev.output_params || []), newOutputParam]
    }));
    setOutputKey("");
    setOutputDescription("");
    setOutputKeyType("str");
  };

  return (
    <div className="border-2 bg-popover  p-2 rounded-xl ">
      <div className="flex gap-4">
        <div className="w-[20%]">
          <Label className="text-sm font-semibold">Output Type</Label>
          <Select value={outputKeyType} onValueChange={setOutputKeyType}>
            <SelectTrigger>
              <SelectValue placeholder="Select type" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="str">Text</SelectItem>
              <SelectItem value="list">List</SelectItem>
              <SelectItem value="dict">Dict</SelectItem>
              <SelectItem value="bool">True/False</SelectItem>
              <SelectItem value="int">Number</SelectItem>
              <SelectItem value="float">Decimal</SelectItem>
            </SelectContent>
          </Select>
        </div>

        <div className="w-[30%]">
          <Label className="text-sm font-semibold">Output Key</Label>
          <Input placeholder="Enter output key" value={outputKey} onChange={(e) => setOutputKey(e.target.value)} />
        </div>

        <div className="w-[50%]">
          <Label className="text-sm font-semibold">Description</Label>
          <Input
            placeholder="Enter description"
            value={outputDescription}
            onChange={(e) => setOutputDescription(e.target.value)}
          />
        </div>
      </div>
      <div className="flex mt-2 justify-end ">
        <Button
          onClick={handleCreate}
          variant="secondary"
          size="sm"
          className={" text-1lg rounded-xl  flex-wrap gap-2 "}
        >
          <PlusIcon fontWeight="bold" width="16" height="16" />
          Add Output Fields
        </Button>
      </div>
    </div>
  );
};

export default AddOutputStructure;
