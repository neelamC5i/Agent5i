"use client";

import React, { useCallback, useRef } from 'react';
import { Handle, Position } from '@xyflow/react';
import { Trash2, Edit2, Check, X } from 'lucide-react';
import { useSmartTitleLayout } from '@/planner/shared/utils/SmartNodeTitle';
import { getSwimLaneColor } from '@/planner/shared/constants/swimlanes';
import { useNodeEditFormState } from '../hooks/useNodeEditFormState';
import DepartmentSelect from '../components/DepartmentSelect';
import {
  baseHandleStyle,
  EditableNodeProps,
  getOriginStyle,
  useLaneOptions,
} from './shared';

const EDITABLE_BASE_WIDTH = 260;
const EDITABLE_MAX_WIDTH = 320;
const EDITABLE_H_PADDING = 24;
const EDITABLE_TITLE_FONT = '600 14px Inter, system-ui, sans-serif';

export const EditableTaskNode: React.FC<EditableNodeProps> = ({ data }) => {
  const laneOptions = useLaneOptions(data.availableSwimlanes, data.swimlane);
  const colors = getSwimLaneColor(data.swimlane);
  const originStyle = getOriginStyle(data.origin);

  // See `EditableDecisionNode` for the rationale behind the ref.
  const onUpdateRef = useRef(data.onUpdate);
  onUpdateRef.current = data.onUpdate;
  const {
    isEditing,
    beginEdit,
    commit: handleSave,
    cancel: handleCancel,
    editLabel,
    setEditLabel,
    editDescription,
    setEditDescription,
    editSwimlaneSelect,
    setEditSwimlaneSelect,
    editSwimlaneCustom,
    setEditSwimlaneCustom,
    customError,
    clearCustomError,
  } = useNodeEditFormState({
    initialLabel: data.label,
    initialDescription: data.description,
    initialSwimlane: data.swimlane,
    onEditingStart: data.onEditingStart,
    onEditingEnd: data.onEditingEnd,
    onCommit: ({ label, description, swimlane }) => {
      onUpdateRef.current?.({
        label,
        description,
        swimlane,
        department: swimlane,
      });
    },
  });

  const titleLayout = useSmartTitleLayout(
    data.label || '',
    EDITABLE_TITLE_FONT,
    EDITABLE_BASE_WIDTH,
    EDITABLE_MAX_WIDTH,
    EDITABLE_H_PADDING,
  );

  const nodeWidth = isEditing ? EDITABLE_BASE_WIDTH : titleLayout.width;
  const titleLineHeight = 19;

  const handleDelete = useCallback((e: React.MouseEvent) => {
    e.stopPropagation();
    if (data.onDelete && window.confirm(`Delete node "${data.label}"?`)) {
      data.onDelete();
    }
  }, [data]);

  return (
    <div className="rounded-lg shadow-lg p-3 relative group"
      style={{
        width: nodeWidth, minHeight: 110,
        background: `linear-gradient(135deg, ${colors.bg} 0%, white 100%)`,
        border: `3px solid ${originStyle.borderColor}`,
        boxShadow: '0 4px 12px rgba(0, 0, 0, 0.15)',
      }}>

      <Handle id="top" type="source" position={Position.Top}
        isConnectableStart={true} isConnectableEnd={false}
        style={{ ...baseHandleStyle, top: -7, background: colors.border }} />
      <Handle id="left" type="source" position={Position.Left}
        isConnectableStart={true} isConnectableEnd={false}
        style={{ ...baseHandleStyle, left: -7, background: colors.border }} />
      <Handle id="bottom" type="source" position={Position.Bottom}
        isConnectableStart={true} isConnectableEnd={false}
        style={{ ...baseHandleStyle, bottom: -7, background: colors.border }} />
      <Handle id="right" type="source" position={Position.Right}
        isConnectableStart={true} isConnectableEnd={false}
        style={{ ...baseHandleStyle, right: -7, background: colors.border }} />

      <Handle id="top" type="target" position={Position.Top}
        isConnectableStart={false} isConnectableEnd={true}
        style={{ ...baseHandleStyle, top: -7, background: colors.border, opacity: 0, zIndex: 90 }} />
      <Handle id="left" type="target" position={Position.Left}
        isConnectableStart={false} isConnectableEnd={true}
        style={{ ...baseHandleStyle, left: -7, background: colors.border, opacity: 0, zIndex: 90 }} />
      <Handle id="bottom" type="target" position={Position.Bottom}
        isConnectableStart={false} isConnectableEnd={true}
        style={{ ...baseHandleStyle, bottom: -7, background: colors.border, opacity: 0, zIndex: 90 }} />
      <Handle id="right" type="target" position={Position.Right}
        isConnectableStart={false} isConnectableEnd={true}
        style={{ ...baseHandleStyle, right: -7, background: colors.border, opacity: 0, zIndex: 90 }} />

      <div className="flex items-center justify-between mb-2">
        <div className="text-[10px] font-medium px-2 py-0.5 rounded-full text-white"
          style={{ background: colors.border }}>{data.swimlane || 'Task'}</div>
        <div className="text-[10px] px-2 py-0.5 rounded-full text-white font-semibold"
          style={{ background: originStyle.badgeBg }}>{originStyle.badgeText}</div>
      </div>

      {isEditing ? (
        <div className="space-y-2">
          <input type="text" value={editLabel}
            onChange={(e) => setEditLabel(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) handleSave(); if (e.key === 'Escape') handleCancel(); }}
            className="w-full text-sm font-semibold border border-gray-300 rounded px-2 py-1"
            placeholder="Node label" autoFocus />
          <textarea value={editDescription}
            onChange={(e) => setEditDescription(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Escape') handleCancel(); }}
            className="w-full text-sm border border-gray-300 rounded px-2 py-1.5 resize-y"
            placeholder="Description (optional)" rows={4} />
          <div className="flex flex-col gap-1">
            <DepartmentSelect
              laneOptions={laneOptions}
              selectValue={editSwimlaneSelect}
              customValue={editSwimlaneCustom}
              customError={customError}
              onSelectChange={(v) => { setEditSwimlaneSelect(v); clearCustomError(); }}
              onCustomChange={(v) => {
                setEditSwimlaneCustom(v);
                if (v.trim() !== '') clearCustomError();
              }}
              onSubmitKey={handleSave}
              onEscapeKey={handleCancel}
            />
          </div>
        </div>
      ) : (
        <>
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
          {data.description && <div className="text-xs text-gray-600 mt-1 line-clamp-2">{data.description}</div>}
        </>
      )}

      {!isEditing && (
        <div className="absolute -top-2 -right-2 flex gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
          <button onClick={beginEdit}
            className="bg-blue-500 text-white p-1.5 rounded-full hover:bg-blue-600 transition shadow-md">
            <Edit2 size={14} />
          </button>
          <button onClick={handleDelete}
            className="bg-red-500 text-white p-1.5 rounded-full hover:bg-red-600 transition shadow-md"
            style={{ zIndex: 20, pointerEvents: 'auto' }}>
            <Trash2 size={14} />
          </button>
        </div>
      )}

      {isEditing && (
        <div className="flex gap-2 mt-2 justify-end">
          <button onClick={handleSave}
            className="bg-green-500 text-white px-3 py-1 rounded text-xs hover:bg-green-600 transition flex items-center gap-1">
            <Check size={12} /> Save
          </button>
          <button onClick={handleCancel}
            className="bg-gray-500 text-white px-3 py-1 rounded text-xs hover:bg-gray-600 transition flex items-center gap-1">
            <X size={12} /> Cancel
          </button>
        </div>
      )}
    </div>
  );
};
