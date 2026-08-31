"use client";

import React, { useCallback, useRef } from 'react';
import { Handle, Position } from '@xyflow/react';
import { Trash2, Edit2, Check, X } from 'lucide-react';
import { getSwimLaneColor } from '@/planner/shared/constants/swimlanes';
import { useNodeEditFormState } from '../hooks/useNodeEditFormState';
import DepartmentSelect from '../components/DepartmentSelect';
import {
  baseHandleStyle,
  EditableNodeProps,
  getOriginStyle,
  useLaneOptions,
} from './shared';

export const EditableDecisionNode: React.FC<EditableNodeProps> = ({ data }) => {
  const laneOptions = useLaneOptions(data.availableSwimlanes, data.swimlane);
  const colors = getSwimLaneColor(data.swimlane);
  const originStyle = getOriginStyle(data.origin);

  // Pull `onUpdate` through a ref so the form-state hook can fire it via a
  // stable callback identity without re-running its notifier effect.
  const onUpdateRef = useRef(data.onUpdate);
  onUpdateRef.current = data.onUpdate;
  const {
    isEditing,
    beginEdit,
    commit: handleSave,
    cancel: handleCancel,
    editLabel,
    setEditLabel,
    editSwimlaneSelect,
    setEditSwimlaneSelect,
    editSwimlaneCustom,
    setEditSwimlaneCustom,
    customError,
    clearCustomError,
  } = useNodeEditFormState({
    initialLabel: data.label,
    initialSwimlane: data.swimlane,
    onEditingStart: data.onEditingStart,
    onEditingEnd: data.onEditingEnd,
    onCommit: ({ label, swimlane }) => {
      onUpdateRef.current?.({ label, swimlane, department: swimlane });
    },
  });

  const handleDelete = useCallback((e: React.MouseEvent) => {
    e.stopPropagation();
    if (data.onDelete && window.confirm(`Delete node "${data.label}"?`)) {
      data.onDelete();
    }
  }, [data]);

  return (
    <div className="relative" style={{ width: 160, height: 160 }}>
      <div className="absolute flex items-center justify-center text-xs font-semibold text-center p-2"
        style={{
          width: 120, height: 120,
          top: '50%', left: '50%',
          transform: 'translate(-50%, -50%) rotate(45deg)',
          background: `linear-gradient(135deg, ${colors.bg} 0%, white 100%)`,
          border: `3px solid ${originStyle.borderColor}`,
          boxShadow: '0 4px 12px rgba(0, 0, 0, 0.15)',
        }}>
        {isEditing ? (
          <div style={{ transform: 'rotate(-45deg)' }} className="w-full">
            <input type="text" value={editLabel}
              onChange={(e) => setEditLabel(e.target.value)}
              onKeyDown={(e) => { if (e.key === 'Enter') handleSave(); if (e.key === 'Escape') handleCancel(); }}
              className="w-full text-xs border border-gray-300 rounded px-1 py-0.5"
              autoFocus style={{ maxWidth: 85 }} />
          </div>
        ) : (
          <span style={{
            transform: 'rotate(-45deg)',
            color: colors.text,
            maxWidth: 85,
            fontSize: 10,
            lineHeight: 1.2,
            overflow: 'hidden',
            textOverflow: 'ellipsis',
            display: '-webkit-box',
            WebkitLineClamp: 4,
            WebkitBoxOrient: 'vertical' as const,
          }}>{data.label}</span>
        )}
      </div>

      {/* Source handles. The `yes`/`no` handle ids must match the
          read-only visualizer or saved branches won't round-trip. */}
      <Handle id="top" type="source" position={Position.Top}
        isConnectableStart={true} isConnectableEnd={false}
        style={{ ...baseHandleStyle, top: -7, background: colors.border }} />
      <Handle id="left" type="source" position={Position.Left}
        isConnectableStart={true} isConnectableEnd={false}
        style={{ ...baseHandleStyle, left: -7, top: '50%', background: colors.border }} />
      <Handle id="yes" type="source" position={Position.Right}
        isConnectableStart={true} isConnectableEnd={false}
        style={{ ...baseHandleStyle, right: -7, top: '50%', background: '#16a34a' }} />
      <Handle id="no" type="source" position={Position.Bottom}
        isConnectableStart={true} isConnectableEnd={false}
        style={{ ...baseHandleStyle, bottom: -7, background: '#dc2626' }} />

      {/* Target handles. */}
      <Handle id="top" type="target" position={Position.Top}
        isConnectableStart={false} isConnectableEnd={true}
        style={{ ...baseHandleStyle, top: -7, background: colors.border, opacity: 0, zIndex: 90 }} />
      <Handle id="left" type="target" position={Position.Left}
        isConnectableStart={false} isConnectableEnd={true}
        style={{ ...baseHandleStyle, left: -7, top: '50%', background: colors.border, opacity: 0, zIndex: 90 }} />
      <Handle id="right" type="target" position={Position.Right}
        isConnectableStart={false} isConnectableEnd={true}
        style={{ ...baseHandleStyle, right: -7, top: '50%', background: '#16a34a', opacity: 0, zIndex: 90 }} />
      <Handle id="bottom" type="target" position={Position.Bottom}
        isConnectableStart={false} isConnectableEnd={true}
        style={{ ...baseHandleStyle, bottom: -7, background: '#dc2626', opacity: 0, zIndex: 90 }} />

      <span className="absolute text-xs font-bold text-green-600" style={{ right: -30, top: '45%' }}>YES</span>
      <span className="absolute text-xs font-bold text-red-600" style={{ bottom: -20, left: '42%' }}>NO</span>

      <div className="absolute top-0 left-0 text-[10px] px-2 py-0.5 rounded-full text-white font-semibold z-10"
        style={{ background: originStyle.badgeBg }}>{originStyle.badgeText}</div>

      {!isEditing && (
        <div className="absolute top-0 right-0 flex gap-1 z-10">
          <button onClick={beginEdit}
            className="bg-blue-500 text-white p-1 rounded-full hover:bg-blue-600 transition"
            style={{ width: 20, height: 20 }}><Edit2 size={12} /></button>
          <button onClick={handleDelete}
            className="bg-red-500 text-white p-1 rounded-full hover:bg-red-600 transition"
            style={{ width: 20, height: 20, zIndex: 20, pointerEvents: 'auto' }}><Trash2 size={12} /></button>
        </div>
      )}

      {isEditing && (
        <>
          <div
            className="absolute bg-white border border-gray-300 rounded-md shadow-lg p-2 z-20 flex flex-col gap-1"
            style={{ top: '100%', left: '50%', transform: 'translateX(-50%)', marginTop: 8, width: 200 }}
          >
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
          <div className="absolute bottom-0 right-0 flex gap-1 z-10">
            <button onClick={handleSave}
              className="bg-green-500 text-white p-1 rounded-full hover:bg-green-600 transition"
              style={{ width: 20, height: 20 }}><Check size={12} /></button>
            <button onClick={handleCancel}
              className="bg-gray-500 text-white p-1 rounded-full hover:bg-gray-600 transition"
              style={{ width: 20, height: 20 }}><X size={12} /></button>
          </div>
        </>
      )}
    </div>
  );
};
