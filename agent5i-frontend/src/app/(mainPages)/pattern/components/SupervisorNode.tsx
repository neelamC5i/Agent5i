'use client';

import React, { memo } from 'react';
import { Handle, Position, NodeProps } from '@xyflow/react';
import { Crown, Settings } from 'lucide-react';

const SupervisorNode = ({ data, selected }: NodeProps) => {
  return (
    <div className={`px-4 py-3 shadow-lg rounded-lg border-2 w-[240px] transition-all duration-200 ${
      selected 
        ? 'border-blue-400 shadow-blue-100 scale-105 ring-2 ring-blue-200 dark:ring-blue-800' 
        : 'border-border hover:border-blue-300 hover:shadow-md'
    } bg-gradient-to-br from-background to-muted`}>
      <Handle type="target" position={Position.Top} className="w-3 h-3 border-2 border-muted-foreground" />
      
      <div className="flex items-center space-x-2">
        <div className="w-8 h-8 rounded-full bg-blue-100 dark:bg-blue-900 flex items-center justify-center flex-shrink-0">
          <Crown size={16} className="text-blue-600 dark:text-blue-400" />
        </div>
        <div className="flex-1 min-w-0">
          <div className="font-semibold text-sm text-foreground truncate">{String(data?.label)}</div>
          <div className="text-xs text-muted-foreground truncate" title="Supervisor Agent">Supervisor Agent</div>
        </div>
        <Settings size={16} className="text-muted-foreground hover:text-foreground transition-colors flex-shrink-0" />
      </div>
      
      <Handle type="source" position={Position.Bottom} className="w-3 h-3 border-2 border-muted-foreground" />
    </div>
  );
};

export default memo(SupervisorNode);