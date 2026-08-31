'use client';

import React from 'react';
import { Button } from '@/components/ui/button';
import { Save, Trash2, ArrowLeft } from 'lucide-react';
import { AgentPattern, PatternType } from '../types';
import { useRouter } from 'next/navigation';
import PatternInfoDialog from './PatternInfoDialog';
import { getPatternDefinition } from '../patternConstants';
// import { useToast } from '@/hooks/use-toast';

interface PatternHeaderProps {
  template: AgentPattern;
  setTemplate: React.Dispatch<React.SetStateAction<AgentPattern>>;
  onSave: () => void;
  onClear: () => void;
  hasUnsavedChanges: boolean;
  patternType?: PatternType;
  isNewPattern?: boolean;
}

const PatternHeader = ({ onSave, onClear, hasUnsavedChanges, patternType, isNewPattern = false }: PatternHeaderProps) => {
  // const { toast } = useToast();
  const router = useRouter();
  const patternDefinition = patternType ? getPatternDefinition(patternType) : null;
  const IconComponent = patternDefinition?.icon;

  const handleBack = () => {
    router.push('/agentbuilder');
  };

  // const handleImport = () => {
  //   const input = document.createElement('input');
  //   input.type = 'file';
  //   input.accept = '.json';
  //   input.onchange = (e) => {
  //     const file = (e.target as HTMLInputElement).files?.[0];
  //     if (file) {
  //       const reader = new FileReader();
  //       reader.onload = (e) => {
  //         try {
  //           const template = JSON.parse(e.target?.result as string);
  //           console.log('Imported template:', template);
  //           // Handle import logic here
  //         } catch (error) {
  //           toast({
  //             title: "Error",
  //             description: "Invalid template file",
  //             variant: "destructive",
  //             duration: 3000
  //           });
  //         }
  //       };
  //       reader.readAsText(file);
  //     }
  //   };
  //   input.click();
  // };

  // const handleExport = () => {
  //   // Export current pattern
  //   const patternData = {
  //     // Add current pattern data here
  //   };
  //   const blob = new Blob([JSON.stringify(patternData, null, 2)], {
  //     type: 'application/json'
  //   });
  //   const url = URL.createObjectURL(blob);
  //   const a = document.createElement('a');
  //   a.href = url;
  //   a.download = 'pattern.json';
  //   a.click();
  //   URL.revokeObjectURL(url);
  // };


  return (
    <div className="border-b border-border bg-background p-2">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Button variant="ghost" size="sm" onClick={handleBack} className="hover:bg-muted">
            <ArrowLeft size={16} className="mr-1" />
            Back
          </Button>
          <div className="flex items-center gap-2">
            <h1 className="text-xl font-semibold text-foreground">
              Agent Pattern Builder
            </h1>
            {patternDefinition && (
              <>
                <span className="text-muted-foreground">•</span>
                <div className="flex items-center gap-1">
                  {IconComponent && <IconComponent className="h-4 w-4" />}
                  <span className="text-sm font-medium">{patternDefinition.title}</span>
                </div>
                <PatternInfoDialog 
                  patternType={patternType!} 
                  openByDefault={isNewPattern}
                />
              </>
            )}
          </div>
        </div>
        
        <div className="flex items-center gap-2">
          {/* <Button variant="outline" size="sm" onClick={handleImport}>
            <Upload size={16} className="mr-1" />
            Import
          </Button>
          
          <Button variant="outline" size="sm" onClick={handleExport}>
            <Download size={16} className="mr-1" />
            Export
          </Button> */}
          
          <Button variant="outline" size="sm" onClick={onClear}>
            <Trash2 size={16} className="mr-1" />
            Clear
          </Button>
          
          <Button 
            onClick={onSave} 
            size="sm"
            className={hasUnsavedChanges ? 'bg-blue-600 hover:bg-blue-700' : ''}
          >
            <Save size={16} className="mr-1" />
            Save Pattern
          </Button>
        </div>
      </div>
    </div>
  );
};

export default PatternHeader;