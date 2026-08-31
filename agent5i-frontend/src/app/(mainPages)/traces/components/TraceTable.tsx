import React, { useState, useMemo } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { 
  Eye, 
  Clock, 
  DollarSign, 
  Database,
  Search,
  X
} from "lucide-react";
import { TraceListItem } from "@/app/services/traces";
import { 
  formatTimestamp, 
  formatLatency, 
  formatCost, 
  getLatencyColor, 
  getCostColor 
} from "../utils";

interface TraceTableProps {
  traces: TraceListItem[];
  loading: boolean;
  onViewDetails: (traceId: string) => void;
  traceDetailsLoading: boolean;
}

export const TraceTable: React.FC<TraceTableProps> = ({
  traces,
  loading,
  onViewDetails,
  traceDetailsLoading
}) => {
  const [filter, setFilter] = useState("");

  const filteredTraces = useMemo(() => {
    if (!filter.trim()) return traces;
    const q = filter.toLowerCase();
    return traces.filter(
      (t) =>
        t.name?.toLowerCase().includes(q) ||
        t.input?.query?.toLowerCase().includes(q)
    );
  }, [traces, filter]);

  if (loading) {
    return (
      <div className="flex items-center justify-center py-12">
        <div className="text-center">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary mx-auto mb-4"></div>
          <p className="text-muted-foreground">Loading traces...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {/* Inline filter */}
      <div className="relative max-w-sm">
        <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
        <Input
          placeholder="Filter by agent name or query..."
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          className="pl-9 pr-8 h-9"
        />
        {filter && (
          <button
            onClick={() => setFilter("")}
            className="absolute right-2 top-2.5 text-muted-foreground hover:text-foreground"
          >
            <X className="h-4 w-4" />
          </button>
        )}
      </div>

      <div className="rounded-md border">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead className="w-[180px]">Timestamp</TableHead>
              <TableHead className="w-[180px]">Name</TableHead>
              <TableHead>Query</TableHead>
              <TableHead className="text-right w-[100px]">Latency</TableHead>
              <TableHead className="text-right w-[100px]">Cost</TableHead>
              <TableHead className="w-[80px] text-center">Actions</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {filteredTraces.length === 0 ? (
              <TableRow>
                <TableCell colSpan={6} className="text-center py-12">
                  <div className="text-muted-foreground">
                    <Database className="h-12 w-12 mx-auto mb-4 opacity-50" />
                    <p className="text-lg font-medium">No traces found</p>
                    <p className="text-sm">
                      {filter ? "Try a different filter" : "Try adjusting your search criteria or refresh the page"}
                    </p>
                  </div>
                </TableCell>
              </TableRow>
            ) : (
              filteredTraces.map((trace) => (
                <TableRow key={trace.id} className="hover:bg-muted/50">
                  <TableCell className="font-mono text-xs">
                    {formatTimestamp(trace.timestamp)}
                  </TableCell>
                  <TableCell>
                    <Badge variant="outline" className="max-w-xs truncate">
                      {trace.name}
                    </Badge>
                  </TableCell>
                  <TableCell className="max-w-xs">
                    <div 
                      className="truncate text-sm" 
                      title={trace?.input?.query}
                    >
                      {trace?.input?.query}
                    </div>
                  </TableCell>
                  <TableCell className="text-right">
                    <div className={`flex items-center justify-end gap-1 ${getLatencyColor(trace.latency)}`}>
                      <Clock className="h-3 w-3" />
                      <span className="font-mono text-sm">{formatLatency(trace.latency)}</span>
                    </div>
                  </TableCell>
                  <TableCell className="text-right">
                    <div className={`flex items-center justify-end gap-1 ${getCostColor(trace.total_cost)}`}>
                      <DollarSign className="h-3 w-3" />
                      <span className="font-mono text-xs">{formatCost(trace.total_cost)}</span>
                    </div>
                  </TableCell>
                  <TableCell>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => onViewDetails(trace.id)}
                      disabled={traceDetailsLoading}
                    >
                      <Eye className="h-4 w-4" />
                    </Button>
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </div>
    </div>
  );
};