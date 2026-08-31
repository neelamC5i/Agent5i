import { useState, useCallback } from "react";
import { 
  getTracesList, 
  getTraceDetails, 
  TraceListItem, 
  TraceDetails,
  parseObservation,
  TraceObservation
} from "@/app/services/traces";
import { useToast } from "@/hooks/use-toast";

export const useTraces = () => {
  const [traces, setTraces] = useState<TraceListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [currentPage, setCurrentPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const { toast } = useToast();

  const fetchTraces = useCallback(async (page: number = 1, name: string = "") => {
    try {
      setLoading(true);
      setError(null);
      const response = await getTracesList(page, name);
      setTraces(response.data);
      
      // Calculate total pages based on response data length
      if (response.data.length < 20) {
        setTotalPages(page);
      }
      
    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : "Failed to fetch traces";
      setError(errorMessage);
      toast({
        title: "Error",
        description: errorMessage,
        variant: "destructive",
      });
    } finally {
      setLoading(false);
    }
  }, [toast]);

  const handleRefresh = useCallback(() => {
    fetchTraces(currentPage);
  }, [fetchTraces, currentPage]);

  return {
    traces,
    loading,
    error,
    currentPage,
    totalPages,
    setCurrentPage,
    fetchTraces,
    handleRefresh
  };
};

export const useTraceDetails = () => {
  const [selectedTrace, setSelectedTrace] = useState<TraceDetails | null>(null);
  const [parsedObservations, setParsedObservations] = useState<TraceObservation[]>([]);
  const [traceDetailsLoading, setTraceDetailsLoading] = useState(false);
  const [dialogOpen, setDialogOpen] = useState(false);
  const { toast } = useToast();

  const fetchTraceDetails = useCallback(async (traceId: string) => {
    try {
      setTraceDetailsLoading(true);
      const response = await getTraceDetails(traceId);
      setSelectedTrace(response);
      
      // Parse observations from the API response
      if (response.observations && Array.isArray(response.observations)) {
        const parsed = response.observations.map(obs => parseObservation(obs));
        setParsedObservations(parsed);
      } else {
        setParsedObservations([]);
      }
      
      setDialogOpen(true);
    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : "Failed to fetch trace details";
      toast({
        title: "Error",
        description: errorMessage,
        variant: "destructive",
      });
    } finally {
      setTraceDetailsLoading(false);
    }
  }, [toast]);

  const closeDialog = useCallback(() => {
    setDialogOpen(false);
    setSelectedTrace(null);
    setParsedObservations([]);
  }, []);

  return {
    selectedTrace,
    parsedObservations,
    traceDetailsLoading,
    dialogOpen,
    setDialogOpen,
    fetchTraceDetails,
    closeDialog
  };
};