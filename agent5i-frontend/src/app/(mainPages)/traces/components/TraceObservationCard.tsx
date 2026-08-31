import React from "react";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { 
  ChevronDown, 
  ChevronRight, 
  Bot,
  Copy,
  Check
} from "lucide-react";
import { 
  TraceObservation, 
  getObservationTypeInfo 
} from "@/app/services/traces";
import { formatDuration, formatCost } from "../utils";
import { useToast } from "@/hooks/use-toast";

interface TraceObservationCardProps {
  observation: TraceObservation;
  isExpanded: boolean;
  onToggleExpansion: (observationId: string) => void;
}

export const TraceObservationCard: React.FC<TraceObservationCardProps> = ({
  observation,
  isExpanded,
  onToggleExpansion
}) => {
  const typeInfo = getObservationTypeInfo(observation.type);
  const { toast } = useToast();
  const [copiedField, setCopiedField] = React.useState<string | null>(null);
  
  const getTokenInfo = () => {
    if ((observation?.total_tokens ?? 0) > 0) {
      return {
        prompt: observation.prompt_tokens || 0,
        completion: observation.completion_tokens || 0,
        total: observation.total_tokens ?? 0
      };
    }
    return null;
  };

  const handleCopy = async (text: string, fieldName: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedField(fieldName);
      setTimeout(() => setCopiedField(null), 2000);
      toast({
        title: "Copied!",
        description: `${fieldName} copied to clipboard`,
      });
    } catch (error) {
      toast({
        title: "Copy failed",
        description: "Failed to copy to clipboard",
        variant: "destructive",
      });
    }
  };

  const formatContent = (content: any): string => {
    return typeof content === 'string' ? content : JSON.stringify(content, null, 2);
  };

  const tokenInfo = getTokenInfo();

  return (
    <Card 
      className={`${typeInfo.bgColor} dark:bg-transparent border-l-4`} 
      style={{borderLeftColor: typeInfo.color.replace('bg-', '#')}}
    >
      <CardContent className="p-3 overflow-hidden">
        <div 
          className="flex items-center justify-between cursor-pointer min-w-0"
          onClick={() => onToggleExpansion(observation.id)}
        >
          <div className="flex items-center gap-2 flex-1 min-w-0">
            {isExpanded ? (
              <ChevronDown className="h-4 w-4 text-muted-foreground" />
            ) : (
              <ChevronRight className="h-4 w-4 text-muted-foreground" />
            )}
            <span className="text-sm">{typeInfo.icon}</span>
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2">
                <Badge variant="outline" className={`${typeInfo.textColor} text-xs`}>
                  {typeInfo.label}
                </Badge>
                <span className="font-medium text-sm">{observation.name}</span>
                {observation.model && (
                  <Badge variant="secondary" className="text-xs">
                    <Bot className="h-3 w-3 mr-1" />
                    {observation.model}
                  </Badge>
                )}
              </div>
              <div className="flex items-center gap-3 mt-1 text-xs text-muted-foreground">
                <span>ID: {observation.id.substring(0, 8)}...</span>
                <span>⏱️ {formatDuration(observation.start_time, observation.end_time)}</span>
                {tokenInfo && (
                  <span>🎯 {tokenInfo.total} tokens</span>
                )}
                {observation.calculated_total_cost > 0 && (
                  <span>💰 {formatCost(observation.calculated_total_cost)}</span>
                )}
              </div>
            </div>
          </div>
        </div>
        
        {isExpanded && (
          <div className="mt-3 space-y-3 border-t pt-3 overflow-hidden">
            {/* Model Parameters */}
            {observation.model_parameters && Object.keys(observation.model_parameters).length > 0 && (
              <div>
                <div className="flex items-center justify-between mb-1">
                  <Label className="text-xs font-medium">Model Parameters</Label>
                  <Button
                    variant="outline"
                    size="sm"
                    className="h-8 w-8 p-0 hover:bg-muted shrink-0"
                    onClick={() => handleCopy(JSON.stringify(observation.model_parameters, null, 2), "Model Parameters")}
                  >
                    {copiedField === "Model Parameters" ? (
                      <Check className="h-4 w-4 text-green-600" />
                    ) : (
                      <Copy className="h-4 w-4" />
                    )}
                  </Button>
                </div>
                <textarea
                  readOnly
                  value={JSON.stringify(observation.model_parameters, null, 2)}
                  className="w-full text-xs font-mono bg-muted p-2 rounded border-0 resize-none h-20 focus:outline-none"
                />
              </div>
            )}
            
            {/* Input */}
            {observation.input && (
              <div>
                <div className="flex items-center justify-between mb-1">
                  <Label className="text-xs font-medium">Input</Label>
                  <Button
                    variant="outline"
                    size="sm"
                    className="h-8 w-8 p-0 hover:bg-muted shrink-0"
                    onClick={() => handleCopy(formatContent(observation.input), "Input")}
                  >
                    {copiedField === "Input" ? (
                      <Check className="h-4 w-4 text-green-600" />
                    ) : (
                      <Copy className="h-4 w-4" />
                    )}
                  </Button>
                </div>
                <textarea
                  readOnly
                  value={formatContent(observation.input)}
                  className="w-full text-xs font-mono bg-muted p-2 rounded border-0 resize-none h-24 focus:outline-none"
                />
              </div>
            )}
            
            {/* Output */}
            {observation.output && (
              <div>
                <div className="flex items-center justify-between mb-1">
                  <Label className="text-xs font-medium">Output</Label>
                  <Button
                    variant="outline"
                    size="sm"
                    className="h-8 w-8 p-0 hover:bg-muted shrink-0"
                    onClick={() => handleCopy(formatContent(observation.output), "Output")}
                  >
                    {copiedField === "Output" ? (
                      <Check className="h-4 w-4 text-green-600" />
                    ) : (
                      <Copy className="h-4 w-4" />
                    )}
                  </Button>
                </div>
                <textarea
                  readOnly
                  value={formatContent(observation.output)}
                  className="w-full text-xs font-mono bg-muted p-2 rounded border-0 resize-none h-24 focus:outline-none"
                />
              </div>
            )}
            
            {/* Token Usage */}
            {tokenInfo && (
              <div className="grid grid-cols-3 gap-2">
                <div className="bg-blue-50 p-2 rounded text-center">
                  <p className="text-xs font-medium text-blue-700">{tokenInfo.prompt}</p>
                  <p className="text-xs text-muted-foreground">Prompt</p>
                </div>
                <div className="bg-green-50 p-2 rounded text-center">
                  <p className="text-xs font-medium text-green-700">{tokenInfo.completion}</p>
                  <p className="text-xs text-muted-foreground">Completion</p>
                </div>
                <div className="bg-gray-50 p-2 rounded text-center">
                  <p className="text-xs font-medium">{tokenInfo.total}</p>
                  <p className="text-xs text-muted-foreground">Total</p>
                </div>
              </div>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  );
};