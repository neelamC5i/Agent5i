"use client";

import * as React from "react";
import { Info, X } from "lucide-react";
import {
  Command,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
} from "@/components/ui/command";
import { Badge } from "@/components/ui/badge";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip";

type GroupedOptionItem = {
  value: string;
  label?: string;
  description?: string;
};

type GroupedOption = {
  groupLabel: string;
  items: Array<string | GroupedOptionItem>;
};

type GroupedMultiSelectProps = {
  groups: GroupedOption[];
  selected: { [groupLabel: string]: string[] };
  onChange: (selected: { [groupLabel: string]: string[] }) => void;
  placeholder?: string;
};

export function GroupedMultiSelect({
  groups,
  selected,
  onChange,
  placeholder = "Select options...",
}: GroupedMultiSelectProps) {
  const inputRef = React.useRef<HTMLInputElement>(null);
  const [open, setOpen] = React.useState(false);
  const [inputValue, setInputValue] = React.useState("");

  const handleUnselect = (groupLabel: string, option: string) => {
    const newSelected = { ...selected };
    if (newSelected[groupLabel]) {
      newSelected[groupLabel] = newSelected[groupLabel].filter((s) => s !== option);
    }
    onChange(newSelected);
  };

  const handleSelect = (groupLabel: string, option: string) => {
    const newSelected = { ...selected };
    if (!newSelected[groupLabel]) {
      newSelected[groupLabel] = [];
    }
    if (!newSelected[groupLabel].includes(option)) {
      newSelected[groupLabel] = [...newSelected[groupLabel], option];
    }
    onChange(newSelected);
  };

  const normalizeItem = React.useCallback((item: string | GroupedOptionItem): GroupedOptionItem => {
    if (typeof item === "string") {
      return { value: item, label: item };
    }

    return {
      value: item.value,
      label: item.label || item.value,
      description: item.description,
    };
  }, []);

  // Get all selected items with group info for display
  const allSelectedItems = Object.entries(selected).flatMap(([groupLabel, items]) =>
    items.map(item => ({ groupLabel, item }))
  );

  // Check if an option is already selected
  const isSelected = (groupLabel: string, option: string) => {
    return selected[groupLabel]?.includes(option) || false;
  };

  // Filter options based on search input
  const filteredGroups = groups
    .map((group) => {
      const normalizedItems = group.items.map(normalizeItem);
      const query = inputValue.toLowerCase();

      return {
        ...group,
        items: normalizedItems.filter((option) => {
          if (isSelected(group.groupLabel, option.value)) return false;
          if (!inputValue) return true;

          const label = (option.label || option.value).toLowerCase();
          const description = (option.description || "").toLowerCase();
          return label.includes(query) || description.includes(query);
        }),
      };
    })
    .filter((group) => group.items.length > 0);

  const totalSelected = allSelectedItems.length;
  const totalOptions = groups.reduce((acc, group) => acc + group.items.length, 0);

  return (
    <Command className="overflow-visible bg-transparent w-full">
      <div className="group border border-input px-3 py-2 text-sm ring-offset-background rounded-md focus-within:ring-2 focus-within:ring-ring focus-within:ring-offset-2">
        <div className="flex gap-1 flex-wrap w-full">
          {allSelectedItems.map(({ groupLabel, item }) => {
            return (
              <Badge key={`${groupLabel}-${item}`} variant="secondary">
                {item}
                <button
                  className="ml-1 ring-offset-background rounded-full outline-none focus:ring-2 focus:ring-ring focus:ring-offset-2"
                  onKeyDown={(e) => {
                    if (e.key === "Enter") {
                      handleUnselect(groupLabel, item);
                    }
                  }}
                  onMouseDown={(e) => {
                    e.preventDefault();
                    e.stopPropagation();
                  }}
                  onClick={() => handleUnselect(groupLabel, item)}
                >
                  <X className="h-3 w-3 text-muted-foreground hover:text-foreground" />
                </button>
              </Badge>
            );
          })}
        </div>
        <CommandInput
          ref={inputRef}
          value={inputValue}
          onValueChange={setInputValue}
          onBlur={() => setOpen(false)}
          onFocus={() => setOpen(true)}
          placeholder={totalSelected === totalOptions ? "All options selected" : placeholder}
          className="ml-2 bg-transparent outline-none placeholder:text-muted-foreground w-full"
        />
      </div>
      <div className="relative mt-2">
        {open && (
          <div className="absolute w-full z-10 top-0 rounded-md border bg-popover text-popover-foreground shadow-md outline-none animate-in">
            <CommandList className="max-h-60 overflow-auto">
              {filteredGroups.length === 0 ? (
                inputValue ? (
                  <CommandEmpty>No results found.</CommandEmpty>
                ) : (
                  <CommandEmpty>All options are selected.</CommandEmpty>
                )
              ) : (
                filteredGroups.map((group) => (
                  <CommandGroup key={group.groupLabel} heading={group.groupLabel}>
                    {group.items.map((option) => (
                      <CommandItem
                        key={`${group.groupLabel}-${option.value}`}
                        onMouseDown={(e) => {
                          e.preventDefault();
                          e.stopPropagation();
                        }}
                        onSelect={() => {
                          setInputValue("");
                          handleSelect(group.groupLabel, option.value);
                        }}
                        className="cursor-pointer text-foreground hover:bg-accent hover:text-accent-foreground"
                        onKeyDown={(e) => {
                          if (e.key === "Enter") {
                            handleSelect(group.groupLabel, option.value);
                            setInputValue("");
                          }
                        }}
                      >
                        <div className="inline-flex max-w-full items-center gap-1.5 align-middle">
                          <span className="truncate">{option.label || option.value}</span>
                          {option.description ? (
                            <TooltipProvider>
                              <Tooltip>
                                <TooltipTrigger asChild>
                                  <button
                                    type="button"
                                    aria-label={`More information about ${option.label || option.value}`}
                                    onMouseDown={(e) => {
                                      e.preventDefault();
                                      e.stopPropagation();
                                    }}
                                    onClick={(e) => {
                                      e.preventDefault();
                                      e.stopPropagation();
                                    }}
                                    className="inline-flex shrink-0 items-center justify-center rounded-sm p-0.5 text-muted-foreground hover:text-foreground"
                                  >
                                    <Info className="h-3.5 w-3.5" />
                                  </button>
                                </TooltipTrigger>
                                <TooltipContent side="right" className="max-w-xs text-xs leading-relaxed p-2  bg-gray-400 rounded-xl">
                                  {option.description}
                                </TooltipContent>
                              </Tooltip>
                            </TooltipProvider>
                          ) : null}
                        </div>
                      </CommandItem>
                    ))}
                  </CommandGroup>
                ))
              )}
            </CommandList>
          </div>
        )}
      </div>
    </Command>
  );
}