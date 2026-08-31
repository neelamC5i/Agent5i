'use client';

import React from 'react';
import { useToast } from '@/hooks/use-toast';
import { Save, Upload, Download, Play, Trash2 } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { AgentPattern } from '../types';

interface TemplateToolbarProps {
  template: AgentPattern;
  setTemplate: React.Dispatch<React.SetStateAction<AgentPattern>>;
  onSave: () => void;
  onClear: () => void;
}

const TemplateToolbar = ({ template, setTemplate, onSave, onClear }: TemplateToolbarProps) => {
  const { toast } = useToast();
  
  const handleExportTemplate = () => {
    const dataStr = JSON.stringify(template, null, 2);
    const dataUri = 'data:application/json;charset=utf-8,'+ encodeURIComponent(dataStr);
    
    const exportFileDefaultName = `${template.name || 'agent-template'}.json`;
    
    const linkElement = document.createElement('a');
    linkElement.setAttribute('href', dataUri);
    linkElement.setAttribute('download', exportFileDefaultName);
    linkElement.click();
  };

  const handleImportTemplate = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (file) {
      const reader = new FileReader();
      reader.onload = (e) => {
        try {
          const importedTemplate = JSON.parse(e.target?.result as string);
          
          // Basic validation
          if (!importedTemplate.name || !importedTemplate.supervisor_config) {
            toast({
              title: "Error",
              description: "Invalid template file: Missing required fields",
              variant: "destructive",
              duration: 3000
            });
            return;
          }
          
          setTemplate(importedTemplate);
          toast({
            title: "Success",
            description: "Template imported successfully!",
            duration: 2000
          });
        } catch (error) {
          console.error('Error parsing template:', error);
          toast({
            title: "Error",
            description: "Error parsing template file. Please check the file format.",
            variant: "destructive",
            duration: 3000
          });
        }
      };
      reader.readAsText(file);
    }
    
    // Reset input value to allow importing the same file again
    event.target.value = '';
  };

  return (
    <div className="bg-white border-b border-gray-200 p-4">
      <div className="flex items-center justify-between">
        <div className="flex items-center space-x-4">
          <div className="flex flex-col">
            <label className="text-sm font-medium text-gray-700">Template Name</label>
            <Input
              type="text"
              placeholder="Enter template name..."
              value={template.name}
              onChange={(e) => setTemplate(prev => ({ ...prev, name: e.target.value }))}
              className="w-64"
            />
          </div>
          <div className="flex flex-col">
            <label className="text-sm font-medium text-gray-700">Description</label>
            <Input
              type="text"
              placeholder="Template description..."
              value={template.description}
              onChange={(e) => setTemplate(prev => ({ ...prev, description: e.target.value }))}
              className="w-80"
            />
          </div>
        </div>
        
        <div className="flex items-center space-x-2">
          <Button variant="outline" size="sm" onClick={onClear}>
            <Trash2 size={16} className="mr-2" />
            Clear
          </Button>
          
          <label htmlFor="import-template">
            <Button variant="outline" size="sm" asChild>
              <span className="cursor-pointer">
                <Upload size={16} className="mr-2" />
                Import
              </span>
            </Button>
          </label>
          <input
            id="import-template"
            type="file"
            accept=".json"
            onChange={handleImportTemplate}
            className="hidden"
          />
          
          <Button variant="outline" size="sm" onClick={handleExportTemplate}>
            <Download size={16} className="mr-2" />
            Export
          </Button>
          
          <Button variant="outline" size="sm">
            <Play size={16} className="mr-2" />
            Test
          </Button>
          
          <Button onClick={onSave} size="sm">
            <Save size={16} className="mr-2" />
            Save Template
          </Button>
        </div>
      </div>
    </div>
  );
};

export default TemplateToolbar;