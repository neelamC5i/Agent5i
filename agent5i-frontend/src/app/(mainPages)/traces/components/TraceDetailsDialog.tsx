import React, { useState, useMemo } from "react";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Badge } from "@/components/ui/badge";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Activity, Info, Clock, DollarSign, User, Globe, Hash } from "lucide-react";
import { TraceDetails, TraceObservation } from "@/app/services/traces";
import { ObservationTreeView } from "./ObservationTreeView";
import { ObservationDetailPanel } from "./ObservationDetailPanel";
import { buildObservationTree, formatLatency, formatCost, formatTimestamp } from "../utils";

interface TraceDetailsDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  trace: TraceDetails | null;
  observations: TraceObservation[];
  loading: boolean;
}

export const TraceDetailsDialog: React.FC<TraceDetailsDialogProps> = ({
  open,
  onOpenChange,
  trace,
  observations,
  loading
}) => {
  const [selectedObservation, setSelectedObservation] = useState<TraceObservation | null>(null);
  const [collapsedNodes, setCollapsedNodes] = useState<Set<string>>(new Set());

  const tree = useMemo(() => buildObservationTree(observations), [observations]);

  const toggleCollapse = (id: string) => {
    setCollapsedNodes((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  // When dialog opens with new trace, auto-select the first root
  React.useEffect(() => {
    if (open && tree.length > 0) {
      setSelectedObservation(tree[0].observation);
    }
    if (!open) {
      setSelectedObservation(null);
      setCollapsedNodes(new Set());
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, tree]);

  // Sum tokens across all observations
  const totalTokens = useMemo(() => {
    let prompt = 0, completion = 0, total = 0;
    observations.forEach((obs) => {
      prompt += obs.prompt_tokens ?? 0;
      completion += obs.completion_tokens ?? 0;
      total += obs.total_tokens ?? 0;
    });
    return { prompt, completion, total };
  }, [observations]);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-7xl max-h-[90vh] overflow-hidden p-0 mt-8">
        {/* Top header bar */}
        {trace && (
          <div className="border-b px-6 pt-6 pb-4">
            <DialogHeader>
              <DialogTitle className="flex items-center gap-2 text-lg">
                <Activity className="h-5 w-5" />
                {trace.name}
              </DialogTitle>
            </DialogHeader>
            <p className="text-xs text-muted-foreground mt-1">
              {formatTimestamp(trace.timestamp)}
            </p>
            {/* Langfuse-style badge row */}
            <div className="flex items-center gap-2 mt-3 flex-wrap">
              <Badge variant="outline" className="gap-1">
                <Clock className="h-3 w-3" />
                Latency: {formatLatency(trace.latency)}
              </Badge>
              <Badge variant="outline" className="gap-1 bg-green-50 dark:bg-green-950/30 text-green-700 dark:text-green-400 border-green-200">
                <Hash className="h-3 w-3" />
                Session: {trace.session_id}
              </Badge>
              <Badge variant="outline" className="gap-1 bg-blue-50 dark:bg-blue-950/30 text-blue-700 dark:text-blue-400 border-blue-200">
                <User className="h-3 w-3" />
                {trace.user_id}
              </Badge>
              <Badge variant="outline" className="gap-1">
                <Globe className="h-3 w-3" />
                Env: {trace.environment}
              </Badge>
              <Badge variant="outline" className="gap-1">
                <DollarSign className="h-3 w-3" />
                {formatCost(trace.total_cost)}
              </Badge>
              {totalTokens.total > 0 && (
                <Badge variant="outline" className="gap-1">
                  {totalTokens.prompt} prompt → {totalTokens.completion} completion (∑ {totalTokens.total})
                </Badge>
              )}
            </div>
          </div>
        )}

        {loading ? (
          <div className="flex items-center justify-center py-12">
            <div className="text-center">
              <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary mx-auto mb-4"></div>
              <p className="text-muted-foreground">Loading trace details...</p>
            </div>
          </div>
        ) : trace ? (
          <div className="flex h-[calc(95vh-140px)]">
            {/* Left sidebar: Call stack tree */}
            <div className="max-w-[40%] shrink-0 border-r">
              <ScrollArea className="py-2 h-full overflow-auto">
                <div className="">
                  <div className="pb-8">
                    <ObservationTreeView
                      tree={tree}
                      selectedId={selectedObservation?.id ?? null}
                      collapsedNodes={collapsedNodes}
                      onSelect={setSelectedObservation}
                      onToggleCollapse={toggleCollapse}
                    />
                  </div>
                </div>
              </ScrollArea>
            </div>

            {/* Right panel: Selected observation detail */}
            <div className="flex-1 overflow-hidden">
              <ScrollArea className="h-full">
                <div className="p-6">
                  {selectedObservation ? (
                    <ObservationDetailPanel observation={selectedObservation} />
                  ) : (
                    <div className="flex flex-col items-center justify-center py-20 text-muted-foreground">
                      <Info className="h-10 w-10 mb-3 opacity-50" />
                      <p className="text-sm">Select an observation from the call stack to view details</p>
                    </div>
                  )}
                </div>
              </ScrollArea>
            </div>
          </div>
        ) : null}
      </DialogContent>
    </Dialog>
  );
};