import React from 'react';
import { Badge } from "@/components/ui/badge";
import { Bot, Wrench, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import ImageWithFallback from "@/components/ImageWithFallback";

interface WorkflowHeaderProps {
  data?: any;
  currentStep: number;
  onClose?: () => void;
}

const WorkflowHeader: React.FC<WorkflowHeaderProps> = ({
  data,
  currentStep,
  onClose
}) => {
  const isAgent = data?.type === 'agents';
  
  return (
    <div className="shrink-0 px-4 pt-2.5 pb-2 flex items-center justify-between">
      <div className="flex items-center gap-2.5">
        <div className="h-9 w-9 rounded-lg flex items-center justify-center shrink-0 bg-muted/50 border border-border/50 overflow-hidden">
          {data?.image_url ? (
            <ImageWithFallback
              src={data.image_url}
              alt={data?.name}
              fallbackText={data?.name}
              className="h-full w-full object-cover"
            />
          ) : (
            isAgent ? <Bot className="h-5 w-5 text-primary" /> : <Wrench className="h-5 w-5 text-emerald-500" />
          )}
        </div>
        <div>
          <h2 className="font-semibold text-base leading-tight">{data?.name}</h2>
          <div className="flex items-center gap-1.5 mt-1">
            <Badge variant="secondary" className="text-[10px] px-1.5 py-0 h-4 font-normal">
              {isAgent ? 'Agent' : 'Tool'}
            </Badge>
            <Badge variant="outline" className="text-[10px] px-1.5 py-0 h-4 font-normal">
              Step {currentStep}
            </Badge>
          </div>
        </div>
      </div>
      {onClose && (
        <Button variant="ghost" size="icon" className="h-8 w-8 text-muted-foreground hover:text-foreground" onClick={onClose}>
          <X className="h-4 w-4" />
        </Button>
      )}
    </div>
  );
};

export default WorkflowHeader;