"use client";

import React from 'react';
import { Handle, Position } from '@xyflow/react';
import type { NodeTypes } from '@xyflow/react';
import { useSmartTitleLayout } from '@/planner/shared/utils/SmartNodeTitle';
import { getSwimLaneColor } from './SwimlaneLayout';

const StartNode = ({ data }: { data: any }) => (
  <div
    className="flex items-center justify-center font-bold text-xs"
    style={{
      width: 140,
      height: 70,
      borderRadius: '50%',
      background: 'linear-gradient(135deg, #dcfce7 0%, #bbf7d0 100%)',
      border: '3px solid #16a34a',
      color: '#166534',
      boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.1)',
      padding: '8px 16px',
      textAlign: 'center',
      lineHeight: 1.2,
    }}
  >
    <Handle type="source" position={Position.Right} id="right" style={{ background: '#16a34a', width: 8, height: 8 }} />
    <Handle type="source" position={Position.Bottom} id="bottom" style={{ background: '#16a34a', width: 8, height: 8 }} />
    <Handle type="source" position={Position.Top} id="top" style={{ background: '#16a34a', width: 8, height: 8 }} />
    <Handle type="source" position={Position.Left} id="left" style={{ background: '#16a34a', width: 8, height: 8 }} />
    {data.label || 'START'}
  </div>
);

const EndNode = ({ data }: { data: any }) => (
  <div
    className="flex items-center justify-center font-bold text-xs"
    style={{
      width: 140,
      height: 70,
      borderRadius: '50%',
      background: 'linear-gradient(135deg, #fee2e2 0%, #fecaca 100%)',
      border: '3px solid #dc2626',
      color: '#991b1b',
      boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.1)',
      padding: '8px 16px',
      textAlign: 'center',
      lineHeight: 1.2,
    }}
  >
    <Handle type="target" position={Position.Left} id="left" style={{ background: '#dc2626', width: 8, height: 8 }} />
    <Handle type="target" position={Position.Top} id="top" style={{ background: '#dc2626', width: 8, height: 8 }} />
    <Handle type="target" position={Position.Right} id="right" style={{ background: '#dc2626', width: 8, height: 8 }} />
    <Handle type="target" position={Position.Bottom} id="bottom" style={{ background: '#dc2626', width: 8, height: 8 }} />
    {data.label || 'End'}
  </div>
);

const DecisionNode = ({ data }: { data: any }) => {
  return (
    <div className="relative" style={{ width: 160, height: 160 }}>
      <div
        className="absolute flex items-center justify-center text-xs font-semibold text-center p-2"
        style={{
          width: 120,
          height: 120,
          top: '50%',
          left: '50%',
          transform: 'translate(-50%, -50%) rotate(45deg)',
          background: `linear-gradient(135deg, #fef3c7 0%, #fde68a 100%)`,
          border: `3px solid #f59e0b`,
          boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.15)',
        }}
      >
        <span style={{
          transform: 'rotate(-45deg)',
          color: '#92400e',
          maxWidth: 85,
          fontSize: 10,
          lineHeight: 1.2,
          overflow: 'hidden',
          textOverflow: 'ellipsis',
          display: '-webkit-box',
          WebkitLineClamp: 4,
          WebkitBoxOrient: 'vertical' as const,
        }}>
          {data.label}
        </span>
      </div>

      <Handle type="target" position={Position.Top} id="top" style={{ top: 0, left: '50%', transform: 'translateX(-50%)', background: '#f59e0b', width: 10, height: 10 }} />
      <Handle type="target" position={Position.Left} id="left" style={{ left: 0, top: '50%', transform: 'translateY(-50%)', background: '#f59e0b', width: 10, height: 10 }} />
      <Handle type="source" position={Position.Right} id="yes" style={{ right: 0, top: '50%', transform: 'translateY(-50%)', background: '#16a34a', width: 10, height: 10 }} />
      <Handle type="source" position={Position.Bottom} id="no" style={{ bottom: 0, left: '50%', transform: 'translateX(-50%)', background: '#dc2626', width: 10, height: 10 }} />
      <Handle type="source" position={Position.Top} id="top-out" style={{ top: 0, left: '50%', transform: 'translateX(-50%)', background: '#f59e0b', width: 10, height: 10, opacity: 0 }} />
      <Handle type="source" position={Position.Left} id="left-out" style={{ left: 0, top: '50%', transform: 'translateY(-50%)', background: '#f59e0b', width: 10, height: 10, opacity: 0 }} />

      <span className="absolute text-xs font-bold text-green-600" style={{ right: -28, top: '50%', transform: 'translateY(-50%)' }}>YES</span>
      <span className="absolute text-xs font-bold text-red-600" style={{ bottom: -18, left: '50%', transform: 'translateX(-50%)' }}>NO</span>
    </div>
  );
};

const TASK_NODE_BASE_WIDTH = 220;
const TASK_NODE_MAX_WIDTH = 300;
const TASK_NODE_H_PADDING = 24;
const TASK_NODE_TITLE_FONT = '600 14px Inter, system-ui, sans-serif';

const TaskNode = ({ data }: { data: any }) => {
  const colors = getSwimLaneColor(data.swimlane || 'Default');

  const titleLayout = useSmartTitleLayout(
    data.label || '',
    TASK_NODE_TITLE_FONT,
    TASK_NODE_BASE_WIDTH,
    TASK_NODE_MAX_WIDTH,
    TASK_NODE_H_PADDING,
  );

  const nodeWidth = titleLayout.width;
  const titleLineHeight = 19;

  return (
    <div
      className="rounded-lg shadow-md p-3 relative"
      style={{
        width: nodeWidth,
        minHeight: 80,
        background: `linear-gradient(135deg, ${colors.bg} 0%, white 100%)`,
        border: `2px solid ${colors.border}`,
        boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.1)',
      }}
    >
      <Handle type="target" position={Position.Top} id="top" style={{ background: colors.border, width: 8, height: 8 }} />
      <Handle type="target" position={Position.Left} id="left" style={{ background: colors.border, width: 8, height: 8 }} />
      <Handle type="source" position={Position.Bottom} id="bottom" style={{ background: colors.border, width: 8, height: 8 }} />
      <Handle type="source" position={Position.Right} id="right" style={{ background: colors.border, width: 8, height: 8 }} />
      <Handle type="source" position={Position.Top} id="top-out" style={{ background: colors.border, width: 8, height: 8, opacity: 0 }} />
      <Handle type="source" position={Position.Left} id="left-out" style={{ background: colors.border, width: 8, height: 8, opacity: 0 }} />
      <Handle type="target" position={Position.Bottom} id="bottom-in" style={{ background: colors.border, width: 8, height: 8, opacity: 0 }} />
      <Handle type="target" position={Position.Right} id="right-in" style={{ background: colors.border, width: 8, height: 8, opacity: 0 }} />

      <div className="flex items-center justify-between mb-2">
        <div className="text-xs font-medium px-2 py-0.5 rounded-full" style={{ background: colors.border, color: 'white' }}>
          {data.swimlane || 'Task'}
        </div>
      </div>

      <div
        style={{
          color: colors.text,
          fontSize: '14px',
          fontWeight: 600,
          lineHeight: `${titleLineHeight}px`,
          overflow: 'hidden',
          wordBreak: 'break-word',
          maxHeight: `${titleLineHeight * 2}px`,
          marginBottom: '4px',
        }}
      >
        {titleLayout.lines === 1 ? (
          <span style={{ whiteSpace: 'nowrap' }}>{titleLayout.lineTexts[0]}</span>
        ) : (
          titleLayout.lineTexts.map((line, i) => (
            <div key={i} style={{ whiteSpace: 'nowrap' }}>{line}</div>
          ))
        )}
      </div>

      {data.description && (
        <div
          className="text-xs text-gray-600 mt-1 line-clamp-2 hover:line-clamp-none transition-all duration-200"
          style={{ cursor: 'default' }}
        >
          {data.description}
        </div>
      )}
    </div>
  );
};

export const nodeTypes: NodeTypes = {
  startNode: StartNode,
  endNode: EndNode,
  decisionNode: DecisionNode,
  taskNode: TaskNode,
};
