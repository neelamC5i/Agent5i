import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
// import { motion } from "framer-motion";
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion";
import { Plus, Trash2 } from "lucide-react";

interface ConditionSectionProps {
  sourceNodes?: any[];
  conditions: any;
  onConditionChange: (condition: any) => void;
  onAddCondition: () => void;
  onRemoveCondition: (index: number) => void;
  isDisabled?: boolean;
}


const ConditionSection = ({ sourceNodes, conditions, onConditionChange, onAddCondition, onRemoveCondition, isDisabled }: ConditionSectionProps) => {
  // console.log(sourceNodes);
  
  const operators = [
    { value: ">", label: "is greater than" },
    { value: "<", label: "is less than" },
    { value: ">=", label: "is greater than or equal to" },
    { value: "<=", label: "is less than or equal to" },
    { value: "==", label: "is equal to" },
    { value: "!=", label: "is not equal to" }
  ];

  return (
    <Accordion type="single" collapsible className="w-full pr-4">
      <AccordionItem value="item-1">
        <AccordionTrigger className="text-lg font-semibold">View Conditions</AccordionTrigger>
        <AccordionContent className="flex flex-col gap-4 p-2">

          {conditions.length === 0 && (
            <p className="text-sm text-muted-foreground">No conditions set. Click &quot;Add Condition&quot; to create one.</p>
          )}

          {conditions.map((condition: any, index: number) => (
            <div
              key={index}
              className="border rounded-lg p-4 space-y-3"
            >
              <div className="flex justify-between items-center">
                <h4 className="font-medium">Condition {index + 1}</h4>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => onRemoveCondition(index)}
                  disabled={isDisabled}
                  className="text-red-500 hover:text-red-700"
                >
                  <Trash2 className="h-4 w-4" />
                </Button>
              </div>

              <div className="space-y-3">
                {/* Header labels */}
                <div className="grid grid-cols-5 gap-2 text-sm font-medium text-gray-700">
                  <label>Filter Type</label>
                  <label>Source Step</label>
                  <label>Field</label>
                  <label>Operator</label>
                  <label>Value</label>
                </div>

                {/* Input fields */}
                <div className="grid grid-cols-5 gap-2">
                  {/* Filter Type */}
                  <Select
                    value={condition.filter_type}
                    onValueChange={(value) => {
                      const updatedConditions = Array.isArray(conditions) ? [...conditions] : [];
                      updatedConditions[index] = { ...updatedConditions[index], filter_type: value };
                      onConditionChange(updatedConditions);

                    }}
                    disabled={isDisabled}
                  >
                    <SelectTrigger>
                      <SelectValue placeholder="Type" />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="data">Data</SelectItem>
                    </SelectContent>
                  </Select>

                  {/* Source Step */}
                  <Select
                    value={String(condition.source_step)}
                    onValueChange={(value) => {
                      const updatedConditions = Array.isArray(conditions) ? [...conditions] : [];
                      updatedConditions[index] = { ...updatedConditions[index], source_step: parseInt(value) };
                      onConditionChange(updatedConditions);
                    }}
                    disabled={isDisabled}
                  >
                    <SelectTrigger>
                      <SelectValue placeholder="Step" />
                    </SelectTrigger>
                    <SelectContent>
                      {Array.isArray(sourceNodes) && sourceNodes.length > 0 ? (
                        sourceNodes.map((node, idx) => (
                          <SelectItem key={node.id || idx} value={String(node.id)}>
                            {node.id}
                          </SelectItem>
                        ))
                      ) : (
                        <SelectItem value={"1"}>1</SelectItem>
                      )}
                    </SelectContent>
                  </Select>

                  {/* Field */}
                  <Input
                    type="text"
                    value={condition.field}
                    onChange={(e) => {
                      const updatedConditions = Array.isArray(conditions) ? [...conditions] : [];
                      updatedConditions[index] = { ...updatedConditions[index], field: e.target.value };
                      onConditionChange(updatedConditions);
                    }}
                    placeholder="e.g., user.country"
                    disabled={isDisabled}
                  />

                  {/* Operator */}
                  <Select
                    value={condition.operator}
                    onValueChange={(value) => {
                      const updatedConditions = Array.isArray(conditions) ? [...conditions] : [];
                      updatedConditions[index] = { ...updatedConditions[index], operator: value };
                      onConditionChange(updatedConditions);
                    }}
                    disabled={isDisabled}
                  >
                    <SelectTrigger>
                      <SelectValue placeholder="Operator" />
                    </SelectTrigger>
                    <SelectContent>
                      {operators.map((op) => (
                        <SelectItem key={op.value} value={op.value}>
                          {op.label}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>

                  {/* Value */}
                  <Input
                    type="text"
                    value={condition.value}
                    onChange={(e) => {
                      const updatedConditions = Array.isArray(conditions) ? [...conditions] : [];
                      updatedConditions[index] = { ...updatedConditions[index], value: e.target.value };
                      onConditionChange(updatedConditions);
                    }}
                    placeholder="Value"
                    disabled={isDisabled}
                  />
                </div>
              </div>
            </div>
          ))}

          <Button
            variant="outline"
            onClick={onAddCondition}
            disabled={isDisabled}
            className="flex items-center gap-1"
          >
            <Plus className="h-4 w-4" />
            Add Condition
          </Button>
        </AccordionContent>
      </AccordionItem>
    </Accordion>
  );
};

export default ConditionSection;
