import React from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Bot,
  Clock,
  DollarSign,
  Copy,
  Check,
  Tag,
} from "lucide-react";
import { TraceObservation, getObservationTypeInfo } from "@/app/services/traces";
import { formatDuration, formatCost, formatTimestamp } from "../utils";
import { useToast } from "@/hooks/use-toast";

interface ObservationDetailPanelProps {
  observation: TraceObservation;
}

export const ObservationDetailPanel: React.FC<ObservationDetailPanelProps> = ({
  observation,
}) => {
  const typeInfo = getObservationTypeInfo(observation.type);
  const { toast } = useToast();
  const [copiedField, setCopiedField] = React.useState<string | null>(null);

  const handleCopy = async (text: string, fieldName: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedField(fieldName);
      setTimeout(() => setCopiedField(null), 2000);
      toast({ title: "Copied!", description: `${fieldName} copied to clipboard` });
    } catch {
      toast({ title: "Copy failed", description: "Failed to copy to clipboard", variant: "destructive" });
    }
  };

  const formatContent = (content: any): string =>
    typeof content === "string" ? content : JSON.stringify(content, null, 2);

  const tokenTotal = observation.total_tokens ?? 0;
  const promptTokens = observation.prompt_tokens ?? 0;
  const completionTokens = observation.completion_tokens ?? 0;

  const CopyButton = ({ text, field }: { text: string; field: string }) => (
    <Button
      variant="outline"
      size="sm"
      className="h-7 w-7 p-0 shrink-0"
      onClick={() => handleCopy(text, field)}
    >
      {copiedField === field ? (
        <Check className="h-3.5 w-3.5 text-green-600" />
      ) : (
        <Copy className="h-3.5 w-3.5" />
      )}
    </Button>
  );

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="flex items-center gap-2 flex-wrap">
        <span className="text-lg">{typeInfo.icon}</span>
        <h3 className="font-semibold text-base">{observation.name}</h3>
        <Badge variant="outline" className={`${typeInfo.textColor} text-xs`}>
          {typeInfo.label}
        </Badge>
        {observation.model && (
          <Badge variant="secondary" className="text-xs">
            <Bot className="h-3 w-3 mr-1" />
            {observation.model}
          </Badge>
        )}
      </div>

      {/* Metadata row */}
      <div className="flex items-center gap-3 flex-wrap text-xs text-muted-foreground">
        <span className="font-mono">{observation.id}</span>
        <span>{formatTimestamp(observation.start_time)}</span>
      </div>

      {/* Metrics cards */}
      <div className="grid grid-cols-3 gap-3">
        <Card>
          <CardContent className="p-3 text-center">
            <Clock className="h-4 w-4 mx-auto mb-1 text-blue-600" />
            <p className="text-sm font-bold">
              {formatDuration(observation.start_time, observation.end_time)}
            </p>
            <p className="text-[10px] text-muted-foreground">Latency</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-3 text-center">
            <DollarSign className="h-4 w-4 mx-auto mb-1 text-green-600" />
            <p className="text-sm font-bold">
              {formatCost(observation.calculated_total_cost)}
            </p>
            <p className="text-[10px] text-muted-foreground">Cost</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-3 text-center">
            <Tag className="h-4 w-4 mx-auto mb-1 text-orange-600" />
            <p className="text-sm font-bold">{observation.level}</p>
            <p className="text-[10px] text-muted-foreground">Level</p>
          </CardContent>
        </Card>
      </div>

      {/* Token usage */}
      {tokenTotal > 0 && (
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-xs">Token Usage</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-3 gap-2">
              <div className="bg-blue-50 dark:bg-blue-950/30 p-2 rounded text-center">
                <p className="text-sm font-bold text-blue-700 dark:text-blue-400">{promptTokens}</p>
                <p className="text-[10px] text-muted-foreground">Prompt</p>
              </div>
              <div className="bg-green-50 dark:bg-green-950/30 p-2 rounded text-center">
                <p className="text-sm font-bold text-green-700 dark:text-green-400">{completionTokens}</p>
                <p className="text-[10px] text-muted-foreground">Completion</p>
              </div>
              <div className="bg-muted p-2 rounded text-center">
                <p className="text-sm font-bold">{tokenTotal}</p>
                <p className="text-[10px] text-muted-foreground">Total</p>
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Model Parameters */}
      {observation.model_parameters &&
        typeof observation.model_parameters === "object" &&
        Object.keys(observation.model_parameters).length > 0 && (
          <Card>
            <CardHeader className="pb-2">
              <div className="flex items-center justify-between">
                <CardTitle className="text-xs">Model Parameters</CardTitle>
                <CopyButton
                  text={JSON.stringify(observation.model_parameters, null, 2)}
                  field="Model Parameters"
                />
              </div>
            </CardHeader>
            <CardContent>
              <textarea
                readOnly
                value={JSON.stringify(observation.model_parameters, null, 2)}
                className="w-full text-xs font-mono bg-muted p-2 rounded border-0 resize-none h-16 focus:outline-none"
              />
            </CardContent>
          </Card>
        )}

      {/* Input */}
      {observation.input && (
        <Card>
          <CardHeader className="pb-2">
            <div className="flex items-center justify-between">
              <CardTitle className="text-xs">Input</CardTitle>
              <CopyButton text={formatContent(observation.input)} field="Input" />
            </div>
          </CardHeader>
          <CardContent>
            <textarea
              readOnly
              value={formatContent(observation.input)}
              className="w-full text-xs font-mono bg-muted p-2 rounded border-0 resize-none h-32 focus:outline-none"
            />
          </CardContent>
        </Card>
      )}

      {/* Output */}
      {observation.output && (
        <Card>
          <CardHeader className="pb-2">
            <div className="flex items-center justify-between">
              <CardTitle className="text-xs">Output</CardTitle>
              <CopyButton text={formatContent(observation.output)} field="Output" />
            </div>
          </CardHeader>
          <CardContent>
            <textarea
              readOnly
              value={formatContent(observation.output)}
              className="w-full text-xs font-mono bg-muted p-2 rounded border-0 resize-none h-32 focus:outline-none"
            />
          </CardContent>
        </Card>
      )}

      {/* Metadata */}
      {observation.metadata && Object.keys(observation.metadata).length > 0 && (
        <Card>
          <CardHeader className="pb-2">
            <div className="flex items-center justify-between">
              <CardTitle className="text-xs">Metadata</CardTitle>
              <CopyButton
                text={JSON.stringify(observation.metadata, null, 2)}
                field="Metadata"
              />
            </div>
          </CardHeader>
          <CardContent>
            <textarea
              readOnly
              value={JSON.stringify(observation.metadata, null, 2)}
              className="w-full text-xs font-mono bg-muted p-2 rounded border-0 resize-none h-32 focus:outline-none"
            />
          </CardContent>
        </Card>
      )}
    </div>
  );
};
