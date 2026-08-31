"use client";
import React, { useEffect } from "react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { 
  Activity,
  RefreshCw, 
  AlertCircle,
  Database
} from "lucide-react";

// Custom hooks
import { useTraces, useTraceDetails } from "./hooks";

// Components
import { 
  TraceTable,
  TraceDetailsDialog,
  Pagination
} from "./components";

const TracesPage: React.FC = () => {
  // Use custom hooks
  const {
    traces,
    loading,
    error,
    currentPage,
    setCurrentPage,
    fetchTraces,
    handleRefresh
  } = useTraces();

  const {
    selectedTrace,
    parsedObservations,
    traceDetailsLoading,
    dialogOpen,
    setDialogOpen,
    fetchTraceDetails
  } = useTraceDetails();

  // Load traces on component mount and when page changes
  useEffect(() => {
    fetchTraces(currentPage);
  }, [currentPage, fetchTraces]);

  // Pagination
  const handleNextPage = () => {
    setCurrentPage(prev => prev + 1);
  };

  const handlePreviousPage = () => {
    setCurrentPage(prev => Math.max(1, prev - 1));
  };

  const hasNextPage = traces.length === 20; // Assuming 20 items per page

  return (
    <div className="container mx-auto p-6 space-y-6">
      {/* Header Section */}
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-3xl font-bold flex items-center gap-2">
            <Activity className="h-8 w-8 text-primary" />
            Traces
          </h1>
          <p className="text-muted-foreground mt-2">Monitor and analyze agent traces.</p>
        </div>
        <Button onClick={handleRefresh} disabled={loading} variant="outline">
          <RefreshCw className={`h-4 w-4 mr-2 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </Button>
      </div>

      {/* Error Alert */}
      {error && (
        <Card className="border-destructive bg-destructive/10">
          <CardContent className="flex items-center gap-3 pt-6">
            <AlertCircle className="h-5 w-5 text-destructive" />
            <div className="flex-1">
              <p className="font-medium text-destructive">Error loading traces</p>
              <p className="text-sm text-destructive/80">{error}</p>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Traces Table */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Database className="h-5 w-5" />
              Traces List
            </div>
            <Badge variant="secondary">{traces.length} traces</Badge>
          </CardTitle>
        </CardHeader>
        <CardContent>
          <TraceTable
            traces={traces}
            loading={loading}
            onViewDetails={fetchTraceDetails}
            traceDetailsLoading={traceDetailsLoading}
          />
        </CardContent>
      </Card>

      {/* Pagination */}
      {!loading && traces.length > 0 && (
        <Pagination
          currentPage={currentPage}
          hasNextPage={hasNextPage}
          loading={loading}
          onPreviousPage={handlePreviousPage}
          onNextPage={handleNextPage}
        />
      )}

      {/* Trace Details Dialog */}
      <TraceDetailsDialog
        open={dialogOpen}
        onOpenChange={setDialogOpen}
        trace={selectedTrace}
        observations={parsedObservations}
        loading={traceDetailsLoading}
      />
    </div>
  );
};

export default TracesPage;