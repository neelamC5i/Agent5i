"use client";
import React, { useRef, useEffect } from "react";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { Select, SelectTrigger, SelectValue, SelectContent, SelectItem } from "@/components/ui/select";
import { Slider } from "@/components/ui/slider";
import { Plus, Trash } from "lucide-react";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger
} from "@/components/ui/alert-dialog";
import NewVariableDialog from "../addVariableDialog";

interface InputsTabProps {
  parsedData: any;
  setParsedData: (data: any) => void;
  setHasUnsavedChanges: (value: boolean) => void;
  handleInputChange: (paramName: string, value: any) => void;
  inputGuardrailsEnabled: boolean;
  inputGuardrailEntries: any[];
  piiTypes: Array<{ value: string; label: string }>;
  strategies: Array<{ value: string; label: string }>;
  handleInputGuardrailsToggle: (enabled: boolean) => void;
  addGuardrailEntry: (type: 'input' | 'output') => void;
  removeGuardrailEntry: (type: 'input' | 'output', entryIndex: number) => void;
  addPiiDetail: (type: 'input' | 'output', entryIndex: number) => void;
  removePiiDetail: (type: 'input' | 'output', entryIndex: number, detailIndex: number) => void;
  updatePiiDetail: (type: 'input' | 'output', entryIndex: number, detailIndex: number, field: string, value: string) => void;
  addCustomDetail: (type: 'input' | 'output', entryIndex: number) => void;
  removeCustomDetail: (type: 'input' | 'output', entryIndex: number, detailIndex: number) => void;
  updateCustomDetail: (type: 'input' | 'output', entryIndex: number, detailIndex: number, field: string, value: string) => void;
}

const InputsTab: React.FC<InputsTabProps> = ({
  parsedData,
  setParsedData,
  setHasUnsavedChanges,
  handleInputChange,
  inputGuardrailsEnabled,
  inputGuardrailEntries,
  piiTypes,
  strategies,
  handleInputGuardrailsToggle,
  addGuardrailEntry,
  removeGuardrailEntry,
  addPiiDetail,
  removePiiDetail,
  updatePiiDetail,
  addCustomDetail,
  removeCustomDetail,
  updateCustomDetail
}) => {
  const guardrailsSectionRef = useRef<HTMLDivElement>(null);
  const lastEntryRef = useRef<HTMLDivElement>(null);
  const previousEntriesLength = useRef(inputGuardrailEntries.length);

  // Auto-scroll when guardrails are enabled
  useEffect(() => {
    if (inputGuardrailsEnabled && guardrailsSectionRef.current) {
      setTimeout(() => {
        guardrailsSectionRef.current?.scrollIntoView({
          behavior: 'smooth',
          block: 'start'
        });
      }, 100);
    }
  }, [inputGuardrailsEnabled]);

  // Auto-scroll when new guardrail entry is added
  useEffect(() => {
    if (inputGuardrailEntries.length > previousEntriesLength.current && lastEntryRef.current) {
      setTimeout(() => {
        lastEntryRef.current?.scrollIntoView({
          behavior: 'smooth',
          block: 'center'
        });
      }, 150);
    }
    previousEntriesLength.current = inputGuardrailEntries.length;
  }, [inputGuardrailEntries.length]);

  // Enhanced guardrails toggle with scroll
  const handleGuardrailsToggleWithScroll = (enabled: boolean) => {
    handleInputGuardrailsToggle(enabled);
  };

  // Enhanced add guardrail with scroll
  const handleAddGuardrailWithScroll = () => {
    addGuardrailEntry('input');
  };

  return (
    <div>
      <NewVariableDialog setParsedData={setParsedData} />
      <div>
        <Label className="text-lg font-semibold">Inputs</Label>
        <div className="grid grid-cols-3 gap-2">
          {parsedData?.input_params.map((param: any, index: number) => (
            <div key={index} className="space-y-2 p-2 ">
              <div className="flex justify-between  items-center">
                <Label className="block text-sm font-semibold">{param.title}</Label>
                <AlertDialog>
                  <AlertDialogTrigger asChild>
                    <Trash color="red" width={16} height={20} className="cursor-pointer" />
                  </AlertDialogTrigger>
                  <AlertDialogContent>
                    <AlertDialogHeader>
                      <AlertDialogTitle>Are you absolutely sure?</AlertDialogTitle>
                      <AlertDialogDescription>
                        This action cannot be undone. This will permanently delete the input field.
                      </AlertDialogDescription>
                    </AlertDialogHeader>
                    <AlertDialogFooter>
                      <AlertDialogCancel>Cancel</AlertDialogCancel>
                      <AlertDialogAction
                        onClick={() => {
                          setParsedData((prev: any) => {
                            // Filter out the deleted input parameter
                            const updatedInputParams = (prev.input_params || []).filter((_: any, i: number) => i !== index);
                            return {
                              ...prev,
                              input_params: updatedInputParams
                            };
                          });
                          setHasUnsavedChanges(true);
                        }}
                      >
                        Delete
                      </AlertDialogAction>
                    </AlertDialogFooter>
                  </AlertDialogContent>
                </AlertDialog>
              </div>

              {param.field_type === "dropdown" && (() => {
                const options = (Array.isArray(param.values) ? param.values : [])
                  .map((o: unknown) => String(o))
                  .filter((o: string) => o.length > 0);
                const defaultOk =
                  param.input !== undefined &&
                  param.input !== null &&
                  param.input !== "" &&
                  options.includes(String(param.input))
                    ? String(param.input)
                    : undefined;
                if (options.length === 0) {
                  return (
                    <div className="w-full rounded-md border border-input bg-muted/30 px-3 py-2 text-sm text-muted-foreground">
                      {param.placeholder || "No options available"}
                    </div>
                  );
                }
                return (
                  <Select
                    onValueChange={(value) => handleInputChange(param.name, value)}
                    defaultValue={defaultOk}
                  >
                    <SelectTrigger className="w-full">
                      <SelectValue placeholder={param.placeholder || `Select ${param.title}`} />
                    </SelectTrigger>
                    <SelectContent>
                      {options.map((option: string) => (
                        <SelectItem key={option} value={option}>
                          {option}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                );
              })()}

              {param.field_type === "slider" && (
                <>
                  <Slider
                    value={[param.input]}
                    min={param.min}
                    max={param.max}
                    step={param.step}
                    onValueChange={(value) => handleInputChange(param.name, value[0])}
                  />
                  <div className="text-sm text-gray-500 mt-2">{param.input}</div>
                </>
              )}

              {param.field_type === "file" && (
                <>
                  <div className="border-2  overflow-hidden">
                    <input type="file" name={param.name} placeholder={param.placeholder} />
                  </div>
                  {param?.filetype_allowed && (
                    <p className="text-sm text-gray-600">
                      *Allowed files: {param.filetype_allowed.join(", ")}.
                    </p>
                  )}
                </>
              )}

              {param.field_type === "text" && (
                <Input
                  placeholder={param.placeholder}
                  className="w-full"
                  value={param.input}
                  onChange={(e) => handleInputChange(param.name, e.target.value)}
                />
              )}
            </div>
          ))}
        </div>
        
        {/* Input Guardrails Section */}
        <div ref={guardrailsSectionRef} className="mt-4 space-y-2 border-t py-2">
          <div>
            <Label className="text-lg font-semibold">Input Guardrails</Label>
          </div>
          
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <div>
                <Label className="font-medium">Enable Input Protection</Label>
              </div>
              <Switch
                checked={inputGuardrailsEnabled}
                onCheckedChange={handleGuardrailsToggleWithScroll}
              />
            </div>
            
            {inputGuardrailsEnabled && (
              <div className="space-y-4 border-muted p-2">
                <div className="flex justify-between items-center">
                  <Label className="font-medium text-sm">Input PII Protection Rules</Label>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={handleAddGuardrailWithScroll}
                    className="flex items-center gap-2"
                  >
                    <Plus className="h-4 w-4" />
                    Add Rule
                  </Button>
                </div>
                
                {inputGuardrailEntries.map((entry: any, entryIndex: number) => {
                  // Get all used PII types in this entry for key generation
                  const entryPiiTypes = entry.pii_details.map((d: any) => d.pii_type).join('-');
                  
                  return (
                    <>
                    
                    <div 
                      key={`input-entry-${entryIndex}-${entryPiiTypes}-${entry.pii_details.length}`}
                      ref={entryIndex === inputGuardrailEntries.length - 1 ? lastEntryRef : null}
                      className="border rounded-lg p-4 space-y-4"
                    >
                    <div className="flex justify-between items-center">
                      <Label className="font-medium">Input Rule #{entryIndex + 1}</Label>
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        onClick={() => removeGuardrailEntry('input', entryIndex)}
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
                          onClick={() => addPiiDetail('input', entryIndex)}
                          className="flex items-center gap-1 text-xs"
                          disabled={entry.pii_details.length >= piiTypes.length}
                        >
                          <Plus className="h-3 w-3" />
                          Add Type
                        </Button>
                      </div>
                      
                      {entry.pii_details.map((detail: any, detailIndex: number) => {
                        // Get already used PII types in this entry (excluding current detail)
                        const usedPiiTypes = entry.pii_details
                          .filter((_: any, idx: number) => idx !== detailIndex)
                          .map((d: any) => d.pii_type);
                        
                        // Filter available PII types (always include current selection)
                        const availablePiiTypes = piiTypes.filter(
                          (type) => type.value === detail.pii_type || !usedPiiTypes.includes(type.value)
                        );

                        return (
                          <div key={`input-${entryIndex}-${detailIndex}-${detail.pii_type}`} className="grid grid-cols-3 gap-3 items-end">
                            <div className="space-y-1">
                              <Label className="text-xs">PII Type</Label>
                              <Select
                                key={`pii-select-${entryIndex}-${detailIndex}-${usedPiiTypes.join('-')}`}
                                value={detail.pii_type}
                                onValueChange={(value) => updatePiiDetail('input', entryIndex, detailIndex, 'pii_type', value)}
                              >
                                <SelectTrigger className="h-9">
                                  <SelectValue />
                                </SelectTrigger>
                                <SelectContent>
                                  {availablePiiTypes.map((type) => (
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
                                onValueChange={(value) => updatePiiDetail('input', entryIndex, detailIndex, 'strategy', value)}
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
                              onClick={() => removePiiDetail('input', entryIndex, detailIndex)}
                              className="text-red-500 hover:text-red-700 h-9"
                              disabled={entry.pii_details.length === 1}
                            >
                              <Trash className="h-3 w-3" />
                            </Button>
                          </div>
                        );
                      })}
                    </div>
                  </div>

                  
                  <div className="border rounded-lg p-4 space-y-4">
                    <div className="flex justify-between items-center">
                      <Label className="font-medium">Custom Pattern Detection</Label>
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        onClick={() => addCustomDetail('input', entryIndex)}
                        className="flex items-center gap-2"
                      >
                        <Plus className="h-4 w-4" />
                        Add Custom Pattern
                      </Button>
                    </div>
                    
                    {entry.pii_custom_details?.length === 0 ? (
                      <p className="text-sm text-gray-500">No custom patterns added yet.</p>
                    ) : (
                      <div className="space-y-3">
                        {entry.pii_custom_details?.map((customDetail: any, customDetailIndex: number) => (
                          <div key={`custom-${entryIndex}-${customDetailIndex}`} className="grid grid-cols-4 gap-3 items-end bg-white p-3 rounded-lg border">
                            <div className="space-y-1">
                              <Label className="text-xs">Type</Label>
                              <Input
                                placeholder="e.g., employee_id"
                                value={customDetail.type}
                                onChange={(e) => updateCustomDetail('input', entryIndex, customDetailIndex, 'type', e.target.value)}
                                className="h-9 text-xs"
                              />
                            </div>
                            
                            <div className="space-y-1">
                              <Label className="text-xs">Pattern</Label>
                              <Input
                                placeholder="e.g., COURS2009"
                                value={customDetail.pattern}
                                onChange={(e) => updateCustomDetail('input', entryIndex, customDetailIndex, 'pattern', e.target.value)}
                                className="h-9 text-xs"
                              />
                            </div>
                            
                            <div className="space-y-1">
                              <Label className="text-xs">Strategy</Label>
                              <Select
                                value={customDetail.strategy}
                                onValueChange={(value) => updateCustomDetail('input', entryIndex, customDetailIndex, 'strategy', value)}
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
                              onClick={() => removeCustomDetail('input', entryIndex, customDetailIndex)}
                              className="text-red-500 hover:text-red-700 h-9"
                            >
                              <Trash className="h-3 w-3" />
                            </Button>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                  </>
                  );
                })}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default InputsTab;