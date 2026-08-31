'use client';

import React, { memo } from 'react';
import { Handle, Position, NodeProps } from '@xyflow/react';
import { User, Wrench } from 'lucide-react';
import { WorkerConfig } from '../types';

const WorkerNode = ({ data, selected }: NodeProps<any>) => {
  // Handle both regular worker nodes (with config) and sequential pattern nodes (direct data)
  const isSequentialNode = data.agent_type === 'custom-sequential' || data.pattern_type === 'sequential';
  
  const workerConfig = isSequentialNode 
    ? {
        name: data.name,
        description: data.description,
        system_prompt: data.system_prompt,
        model: data.model,
        temperature: data.temperature,
        tokens: data.tokens,
        tools: data.tools,
        rules: data.rules,
        input_variables: data.input_variables,
        outputType: data.outputType
      } as WorkerConfig
    : data.config as WorkerConfig;
  
  const patternType = data.patternType || data.pattern_type || 'supervisor'; // Default to supervisor pattern
  
  return (
    <div className={`px-4 py-3 shadow-lg rounded-lg border-2 w-[220px] transition-all duration-200 ${
      selected 
        ? 'border-green-400 shadow-green-100 scale-105 ring-2 ring-green-200 dark:ring-green-800' 
        : 'border-border hover:border-green-300 hover:shadow-md'
    } bg-gradient-to-br from-background to-muted`}>
      
      {/* Conditional handles based on pattern type */}
      {patternType === 'sequential' || isSequentialNode ? (
        <>
          <Handle 
            type="target" 
            position={Position.Left} 
            className="w-3 h-3 border-2 border-muted-foreground" 
          />
          <Handle 
            type="source" 
            position={Position.Right} 
            className="w-3 h-3 border-2 border-muted-foreground" 
          />
        </>
      ) : (
        <Handle type="target" position={Position.Top} className="w-3 h-3 border-2 border-muted-foreground" />
      )}
      
      <div className="flex items-center space-x-2">
        <div className="w-7 h-7 rounded-full bg-green-100 dark:bg-green-900 flex items-center justify-center flex-shrink-0">
          <User size={14} className="text-green-600 dark:text-green-400" />
        </div>
        <div className="flex-1 min-w-0">
          <div className="font-semibold text-sm text-foreground truncate">{workerConfig.name || data.label}</div>
          <div className="text-xs text-muted-foreground truncate max-w-full" title={workerConfig.description || 'Worker Agent'}>
            {workerConfig.description || 'Worker Agent'}
          </div>
        </div>
        <Wrench size={14} className="text-muted-foreground hover:text-foreground transition-colors flex-shrink-0" />
      </div>
    </div>
  );
};

export default memo(WorkerNode);