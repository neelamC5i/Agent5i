'use client';

import React, { useState, useEffect } from 'react';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { PatternType } from '../types';
import { HelpCircle } from 'lucide-react';
import { getPatternDefinition } from '../patternConstants';

interface PatternInfoDialogProps {
  patternType: PatternType;
  openByDefault?: boolean;
}

const PatternInfoDialog: React.FC<PatternInfoDialogProps> = ({
  patternType,
  openByDefault = false
}) => {
  const [isOpen, setIsOpen] = useState(openByDefault);
  const pattern = getPatternDefinition(patternType);
  const IconComponent = pattern.icon;

  useEffect(() => {
    if (openByDefault) {
      setIsOpen(true);
    }
  }, [openByDefault]);

  return (
    <Dialog open={isOpen} onOpenChange={setIsOpen}>
      <DialogTrigger asChild>
        <Button variant="ghost" size="sm" className="h-8 w-8 p-0">
          <HelpCircle className="h-4 w-4" />
        </Button>
      </DialogTrigger>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <DialogTitle className="flex items-center space-x-2">
            <div className="p-1 bg-primary/10 rounded">
              <IconComponent className="h-5 w-5" />
            </div>
            <span>{pattern.title}</span>
          </DialogTitle>
          <DialogDescription>
            {pattern.restrictions.description}
          </DialogDescription>
        </DialogHeader>
        
        <div className="space-y-4">
          <div>
            <h4 className="font-semibold mb-2">Pattern Rules</h4>
            <ul className="text-sm space-y-1 text-muted-foreground">
              {pattern.restrictions.connectionRules.map((rule, index) => (
                <li key={index} className="flex items-start">
                  <span className="w-2 h-2 bg-primary rounded-full mt-1.5 mr-2 flex-shrink-0" />
                  {rule}
                </li>
              ))}
            </ul>
          </div>
          
          <div className="flex flex-wrap gap-2 pt-2 border-t">
            <Badge variant="secondary" className="text-xs">
              Max Agents: {pattern.restrictions.maxWorkers}
            </Badge>
            <Badge variant="secondary" className="text-xs">
              Supervisor: {pattern.restrictions.requiresSupervisor ? 'Required' : 'Optional'}
            </Badge>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
};

export default PatternInfoDialog;