// Utility functions for formatting data in traces page

export const formatTimestamp = (timestamp: string): string => {
  return new Date(timestamp).toLocaleString();
};

export const formatLatency = (latency: number): string => {
  return `${latency.toFixed(3)}s`;
};

export const formatCost = (cost: number): string => {
  return `$${cost.toFixed(6)}`;
};

export const formatDuration = (startTime: string, endTime: string): string => {
  const start = new Date(startTime).getTime();
  const end = new Date(endTime).getTime();
  const duration = (end - start) / 1000;
  return `${duration.toFixed(3)}s`;
};

export const getLatencyColor = (latency: number): string => {
  if (latency < 1) return "text-green-600";
  if (latency < 3) return "text-yellow-600";
  return "text-red-600";
};

export const getCostColor = (cost: number): string => {
  if (cost < 0.001) return "text-green-600";
  if (cost < 0.01) return "text-yellow-600";
  return "text-red-600";
};