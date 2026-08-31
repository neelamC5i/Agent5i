'use client';

import React from 'react';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

import { Button } from "@/components/ui/button";
import { PatternType } from '../types';
import { ChevronDown } from 'lucide-react';
import { PATTERN_DEFINITIONS, PatternDefinition } from '../patternConstants';

interface PatternDropdownProps {
  onPatternSelect: (patternType: PatternType) => void;
}

export default function PatternDropdown({ onPatternSelect }: PatternDropdownProps) {
  const handlePatternSelect = (pattern: PatternDefinition) => {
    onPatternSelect(pattern.type);
  };

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="default" className="flex items-center space-x-2">
          <span>Create Pattern</span>
          <ChevronDown className="h-4 w-4" />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent className="w-56" align="end">
        {Object.values(PATTERN_DEFINITIONS).map((pattern) => {
          const IconComponent = pattern.icon;
          return (
            <DropdownMenuItem
              key={pattern.type}
              className="flex items-center justify-between p-3 cursor-pointer"
              onClick={() => handlePatternSelect(pattern)}
            >
              <div className="flex items-center space-x-2">
                <div className="p-1 bg-secondary rounded">
                  <IconComponent className="h-4 w-4" />
                </div>
                <span className="font-medium">{pattern.title}</span>
              </div>
            </DropdownMenuItem>
          );
        })}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}