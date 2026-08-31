"use client";

/**
 * PreviewPanel Component
 * 
 * Right panel displaying the ProcessMap view.
 * Extracted from ChatWithAI to improve maintainability.
 */

import React from 'react';
import ProcessMapVisualization from '@/planner/features/process-map/components/ProcessMapVisualization/index';
import type { ProcessNode, ProcessEdge } from '@/planner/features/process-map/components/ProcessMapVisualization/types';
import {
  ChatProcessData,
  ViewMode,
  LayoutedPositions,
} from '@/planner/shared/types/chat';

interface PreviewPanelProps {
  currentProcess: ChatProcessData | null;
  viewMode: ViewMode;
  onLayoutComplete: (layoutedData: LayoutedPositions) => void;
}

export const PreviewPanel: React.FC<PreviewPanelProps> = ({
  currentProcess,
  viewMode,
  onLayoutComplete,
}) => {
  // Don't render if no process
  if (!currentProcess) return null;

  return (
    <div className="flex-1 overflow-hidden bg-gray-50">
      {/* Process Map View (for 'process' and 'chat' modes) */}
      {(viewMode === 'process' || viewMode === 'chat') && (
        <div className="w-full h-full">
          <ProcessMapVisualization
            nodes={currentProcess.nodes as unknown as ProcessNode[]}
            edges={currentProcess.edges as unknown as ProcessEdge[]}
            editable={false}
            showSwimlanes={true}
            onLayoutComplete={onLayoutComplete}
          />
        </div>
      )}
    </div>
  );
};

export default PreviewPanel;
