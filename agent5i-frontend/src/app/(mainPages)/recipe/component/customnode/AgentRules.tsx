import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { MinusCircleIcon } from "lucide-react";

interface AgentRulesProps {
  rules: any[];
  onAddRule: () => void;
  onDeleteRule: (index: number) => void;
  onRuleChange: (index: number, field: string, value: string) => void;
  isDisabled?: boolean;
}

const AgentRules = ({ rules, onAddRule, onDeleteRule, onRuleChange, isDisabled=false }: AgentRulesProps) => {

  const handleMinusCircleClick = (index: number) => {
    if (!isDisabled) {
      onDeleteRule(index);
    }
  }
  return (
    <>
      <div>
        <Button variant="link" onClick={onAddRule}>
          Add Rules
        </Button>
      </div>
      <div className="m-2 space-y-2">
        {rules?.map((rule: any, index: number) => (
          <div key={index} className="flex space-x-2 items-center">
            <Input
              type="text"
              value={rule.rulename}
              onChange={(e) => onRuleChange(index, "rulename", e.target.value)}
              placeholder="Rule Name"
              className="text-sm p-2 rounded w-1/3"
              disabled={isDisabled}
            />
            <Input
              type="text"
              value={rule.ruleDescription}
              onChange={(e) => onRuleChange(index, "ruleDescription", e.target.value)}
              placeholder="Rule Description"
              className="text-sm p-2 rounded"
              disabled={isDisabled}
            />
            <MinusCircleIcon className="w-1/8" color="red" onClick={() => handleMinusCircleClick(index)} />
          </div>
        ))}
      </div>
    </>
  );
};

export default AgentRules;
