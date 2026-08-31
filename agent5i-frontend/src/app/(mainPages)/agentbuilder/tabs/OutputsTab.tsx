"use client";
import React from "react";
import { Button } from "@/components/ui/button";
// import { Label } from "@/components/ui/label";
// import { Switch } from "@/components/ui/switch";
// import { Select, SelectTrigger, SelectValue, SelectContent, SelectItem } from "@/components/ui/select";
// import { Plus, Trash } from "lucide-react";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import AddOutputStructure from "../agentOutputStructure";

interface OutputsTabProps {
  parsedData: any;
  setParsedData: (data: any) => void;
  handleDelete: (index: number) => void;
  // outputGuardrailsEnabled: boolean;
  // outputGuardrailEntries: any[];
  // piiTypes: Array<{ value: string; label: string }>;
  // strategies: Array<{ value: string; label: string }>;
  // // handleOutputGuardrailsToggle: (enabled: boolean) => void;
  // addGuardrailEntry: (type: 'input' | 'output') => void;
  // removeGuardrailEntry: (type: 'input' | 'output', entryIndex: number) => void;
  // addPiiDetail: (type: 'input' | 'output', entryIndex: number) => void;
  // removePiiDetail: (type: 'input' | 'output', entryIndex: number, detailIndex: number) => void;
  // updatePiiDetail: (type: 'input' | 'output', entryIndex: number, detailIndex: number, field: string, value: string) => void;
}

const OutputsTab: React.FC<OutputsTabProps> = ({
  parsedData,
  setParsedData,
  handleDelete,
  // outputGuardrailsEnabled,
  // outputGuardrailEntries,
  // piiTypes,
  // strategies,
  // // handleOutputGuardrailsToggle,
  // addGuardrailEntry,
  // removeGuardrailEntry,
  // addPiiDetail,
  // removePiiDetail,
  // updatePiiDetail
}) => {
  return (
    <div>
      <AddOutputStructure setParsedData={setParsedData} />

      {parsedData?.output_params?.length === 0 ? (
        <p className="text-gray-500">No output parameters added yet.</p>
      ) : (
        <div className="border rounded-lg shadow-sm overflow-hidden">
          <Table className="w-full">
            <TableHeader className="bg-gray-100">
              <TableRow>
                <TableHead className="text-left">Output Key</TableHead>
                <TableHead className="text-left">Description</TableHead>
                <TableHead className="text-left">Type</TableHead>
                <TableHead className="text-right">Action</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {parsedData?.output_params?.map((param: any, index: number) => (
                <TableRow key={index} className="border-b">
                  <TableCell>{param.outputKey}</TableCell>
                  <TableCell>{param.outputDescription}</TableCell>
                  <TableCell>{param.outputKeyType}</TableCell>
                  <TableCell align="right">
                    <Button variant="destructive" size="sm" onClick={() => handleDelete(index)}>
                      Delete
                    </Button>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}

      {/* Output Guardrails Section */}
      {/* <div className="mt-8 space-y-6 border-t pt-6">
        <div>
          <Label className="text-lg font-semibold">Output Guardrails</Label>
          <p className="text-sm text-muted-foreground mt-1">
            Enable PII detection and protection for your agent's output responses
          </p>
        </div>
        
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <Label className="font-medium">Enable Output Protection</Label>
              <p className="text-sm text-muted-foreground">
                Protect PII in agent responses before sending to user
              </p>
            </div>
            <Switch
              checked={outputGuardrailsEnabled}
              onCheckedChange={handleOutputGuardrailsToggle}
            />
          </div>
          
          {outputGuardrailsEnabled && (
            <div className="ml-4 space-y-4 border-l-2 border-muted pl-4">
              <div className="flex justify-between items-center">
                <Label className="font-medium text-sm">Output PII Protection Rules</Label>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => addGuardrailEntry('output')}
                  className="flex items-center gap-2"
                >
                  <Plus className="h-4 w-4" />
                  Add Rule
                </Button>
              </div>
              
              {outputGuardrailEntries.map((entry: any, entryIndex: number) => (
                <div key={`output-${entryIndex}`} className="border rounded-lg p-4 space-y-4">
                  <div className="flex justify-between items-center">
                    <Label className="font-medium">Output Rule #{entryIndex + 1}</Label>
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={() => removeGuardrailEntry('output', entryIndex)}
                      className="text-red-500 hover:text-red-700"
                    >
                      <Trash className="h-4 w-4" />
                    </Button>
                  </div>
                  
                  <div className="space-y-3">
                    <div className="flex justify-between items-center">
                      <Label className="text-sm font-medium">PII Detection Types</Label>
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        onClick={() => addPiiDetail('output', entryIndex)}
                        className="flex items-center gap-1 text-xs"
                      >
                        <Plus className="h-3 w-3" />
                        Add Type
                      </Button>
                    </div>
                    
                    {entry.pii_details.map((detail: any, detailIndex: number) => (
                      <div key={`output-${entryIndex}-${detailIndex}`} className="grid grid-cols-3 gap-3 items-end">
                        <div className="space-y-1">
                          <Label className="text-xs">PII Type</Label>
                          <Select
                            value={detail.pii_type}
                            onValueChange={(value) => updatePiiDetail('output', entryIndex, detailIndex, 'pii_type', value)}
                          >
                            <SelectTrigger className="h-9">
                              <SelectValue />
                            </SelectTrigger>
                            <SelectContent>
                              {piiTypes.map((type) => (
                                <SelectItem key={type.value} value={type.value}>
                                  {type.label}
                                </SelectItem>
                              ))}
                            </SelectContent>
                          </Select>
                        </div>
                        
                        <div className="space-y-1">
                          <Label className="text-xs">Strategy</Label>
                          <Select
                            value={detail.strategy}
                            onValueChange={(value) => updatePiiDetail('output', entryIndex, detailIndex, 'strategy', value)}
                          >
                            <SelectTrigger className="h-9">
                              <SelectValue />
                            </SelectTrigger>
                            <SelectContent>
                              {strategies.map((strategy) => (
                                <SelectItem key={strategy.value} value={strategy.value}>
                                  {strategy.label}
                                </SelectItem>
                              ))}
                            </SelectContent>
                          </Select>
                        </div>
                        
                        <Button
                          type="button"
                          variant="ghost"
                          size="sm"
                          onClick={() => removePiiDetail('output', entryIndex, detailIndex)}
                          className="text-red-500 hover:text-red-700 h-9"
                          disabled={entry.pii_details.length === 1}
                        >
                          <Trash className="h-3 w-3" />
                        </Button>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div> */}
    </div>
  );
};

export default OutputsTab;