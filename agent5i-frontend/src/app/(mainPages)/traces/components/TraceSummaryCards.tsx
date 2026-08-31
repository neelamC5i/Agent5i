import React from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Label } from "@/components/ui/label";
import { 
  FileText, 
  Zap, 
  MessageSquare, 
  Clock, 
  DollarSign 
} from "lucide-react";
import { TraceDetails } from "@/app/services/traces";
import { 
  formatLatency, 
  formatCost, 
  getLatencyColor, 
  getCostColor 
} from "../utils";

interface TraceSummaryCardsProps {
  trace: TraceDetails;
}

export const TraceSummaryCards: React.FC<TraceSummaryCardsProps> = ({ trace }) => {
  return (
    <div className="space-y-4">
      {/* Trace Summary */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-sm">
            <FileText className="h-4 w-4" />
            Trace Summary
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <Label className="text-xs font-medium text-muted-foreground">Trace ID</Label>
              <p className="font-mono text-xs bg-muted p-1 rounded mt-1 break-all">
                {trace.id}
              </p>
            </div>
            <div>
              <Label className="text-xs font-medium text-muted-foreground">Session</Label>
              <p 
                className="font-mono text-xs bg-muted p-1 rounded mt-1 break-all cursor-pointer hover:bg-muted/80 transition-colors"
                title={`Full Session ID: ${trace.session_id}`}
                onClick={() => navigator.clipboard.writeText(trace.session_id)}
              >
                {trace.session_id}
              </p>
            </div>
            <div>
              <Label className="text-xs font-medium text-muted-foreground">User</Label>
              <p className="text-xs mt-1">{trace.user_id}</p>
            </div>
            <div>
              <Label className="text-xs font-medium text-muted-foreground">Environment</Label>
              <Badge variant="secondary" className="text-xs mt-1">
                {trace.environment}
              </Badge>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Performance Metrics */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-sm">
            <Zap className="h-4 w-4" />
            Performance
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-2 gap-4">
            <div className="text-center p-3 bg-muted rounded-lg">
              <Clock className="h-6 w-6 mx-auto mb-1 text-blue-600" />
              <p className={`text-lg font-bold ${getLatencyColor(trace.latency)}`}>
                {formatLatency(trace.latency)}
              </p>
              <p className="text-xs text-muted-foreground">Latency</p>
            </div>
            <div className="text-center p-3 bg-muted rounded-lg">
              <DollarSign className="h-6 w-6 mx-auto mb-1 text-green-600" />
              <p className={`text-lg font-bold ${getCostColor(trace.total_cost)}`}>
                {formatCost(trace.total_cost)}
              </p>
              <p className="text-xs text-muted-foreground">Total Cost</p>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Input/Output Summary */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-sm">
            <MessageSquare className="h-4 w-4" />
            Input/Output
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <div>
            <Label className="text-xs font-medium text-muted-foreground">Query</Label>
            <p className="text-xs bg-muted p-2 rounded mt-1">
              {trace.input.query}
            </p>
          </div>
          <div>
            <Label className="text-xs font-medium text-muted-foreground">Response Preview</Label>
            <p className="text-xs bg-muted p-2 rounded mt-1">
              {trace.output.response}
            </p>
          </div>
        </CardContent>
      </Card>
    </div>
  );
};