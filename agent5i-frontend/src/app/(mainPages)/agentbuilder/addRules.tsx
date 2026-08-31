import { useState } from "react";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

import { Button } from "@/components/ui/button";
import { PlusIcon } from "@radix-ui/react-icons";

const AddRules = ({ setParsedData }: any) => {
  const [rulename, setRuleName] = useState("");
  const [ruleDescription, setRuleDescription] = useState("");

  const handleCreate = () => {
    const newOutputParam = {
      rulename,
      ruleDescription
    };

    setParsedData((prev: any) => ({
      ...prev,
      rules: [...(prev.rules || []), newOutputParam]
    }));
    setRuleName("");
    setRuleDescription("");
  };

  return (
    <div className="border-2 bg-popover  p-2 rounded-xl">
      <div className="flex gap-2">
        <div>
          <Label className="text-sm font-semibold">Rule Name</Label>
          <Input placeholder="Enter Rule name" value={rulename} onChange={(e) => setRuleName(e.target.value)} />
        </div>

        <div className=" w-[80%]">
          <Label className="text-sm font-semibold">Description</Label>
          <Input
            placeholder="Enter description"
            value={ruleDescription}
            onChange={(e) => setRuleDescription(e.target.value)}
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
          Add Rules
        </Button>
      </div>
    </div>
  );
};

export default AddRules;
