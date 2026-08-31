"use client";

/**
 * Sticky-note annotation. No handles, no connections - annotations must
 * never appear in the validated edge graph.
 */

import React, { useState, useCallback, useEffect, useRef } from 'react';
import { Trash2, Edit2, Check, X } from 'lucide-react';
import { EditableNodeProps } from './shared';

export const EditableAnnotationNode: React.FC<EditableNodeProps> = ({ data }) => {
  const [isEditing, setIsEditing] = useState(false);
  const [editLabel, setEditLabel] = useState(data.label || 'Note');
  const [editDescription, setEditDescription] = useState(data.description || '');

  // Refs hold the latest start/end callbacks so the notifier effect below
  // can depend on `[isEditing]` alone and a re-projection won't re-fire it.
  const onEditingStartRef = useRef(data.onEditingStart);
  const onEditingEndRef = useRef(data.onEditingEnd);
  onEditingStartRef.current = data.onEditingStart;
  onEditingEndRef.current = data.onEditingEnd;

  useEffect(() => {
    if (!isEditing) {
      setEditLabel(data.label || 'Note');
      setEditDescription(data.description || '');
    }
  }, [data.label, data.description, isEditing]);

  useEffect(() => {
    if (isEditing) onEditingStartRef.current?.();
    else onEditingEndRef.current?.();
  }, [isEditing]);

  const handleSave = useCallback(() => {
    if (data.onUpdate) {
      data.onUpdate({
        label: editLabel.trim() || 'Note',
        description: editDescription.trim() || undefined,
      });
    }
    setIsEditing(false);
  }, [editLabel, editDescription, data]);

  const handleCancel = useCallback(() => {
    setEditLabel(data.label || 'Note');
    setEditDescription(data.description || '');
    setIsEditing(false);
  }, [data.label, data.description]);

  const handleDelete = useCallback((e: React.MouseEvent) => {
    e.stopPropagation();
    if (data.onDelete && window.confirm(`Delete annotation "${data.label || 'Note'}"?`)) {
      data.onDelete();
    }
  }, [data]);

  return (
    <div
      className="relative group"
      style={{
        width: 200,
        minHeight: 90,
        background: 'linear-gradient(135deg, #fef9c3 0%, #fde68a 100%)',
        border: '1px solid #f59e0b',
        borderRadius: 4,
        padding: 10,
        boxShadow: '2px 2px 6px rgba(0,0,0,0.15)',
        fontFamily: 'Georgia, serif',
      }}
    >
      <div
        aria-hidden
        style={{
          position: 'absolute',
          top: 0,
          right: 0,
          width: 0,
          height: 0,
          borderStyle: 'solid',
          borderWidth: '0 14px 14px 0',
          borderColor: 'transparent #f59e0b transparent transparent',
        }}
      />

      {isEditing ? (
        <div className="space-y-2">
          <input
            type="text"
            value={editLabel}
            onChange={(e) => setEditLabel(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) handleSave();
              if (e.key === 'Escape') handleCancel();
            }}
            className="w-full text-sm font-semibold border border-amber-400 bg-white/60 rounded px-2 py-1"
            placeholder="Title"
            autoFocus
          />
          <textarea
            value={editDescription}
            onChange={(e) => setEditDescription(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Escape') handleCancel(); }}
            className="w-full text-xs border border-amber-400 bg-white/60 rounded px-2 py-1 resize-y"
            placeholder="Note text"
            rows={3}
          />
          <div className="flex gap-2 justify-end">
            <button
              onClick={handleSave}
              className="bg-green-500 text-white px-2 py-0.5 rounded text-xs hover:bg-green-600 transition flex items-center gap-1"
            >
              <Check size={11} /> Save
            </button>
            <button
              onClick={handleCancel}
              className="bg-gray-500 text-white px-2 py-0.5 rounded text-xs hover:bg-gray-600 transition flex items-center gap-1"
            >
              <X size={11} /> Cancel
            </button>
          </div>
        </div>
      ) : (
        <>
          <div
            style={{
              fontWeight: 700,
              fontSize: 13,
              color: '#78350f',
              marginBottom: 4,
              wordBreak: 'break-word',
            }}
          >
            {data.label || 'Note'}
          </div>
          {data.description && (
            <div
              style={{
                fontSize: 12,
                color: '#92400e',
                lineHeight: 1.35,
                wordBreak: 'break-word',
                whiteSpace: 'pre-wrap',
              }}
            >
              {data.description}
            </div>
          )}
        </>
      )}

      {!isEditing && (
        <div className="absolute -top-2 -right-2 flex gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
          <button
            onClick={() => setIsEditing(true)}
            className="bg-amber-600 text-white p-1 rounded-full hover:bg-amber-700 transition shadow-md"
            style={{ width: 22, height: 22 }}
            title="Edit annotation"
          >
            <Edit2 size={11} />
          </button>
          <button
            onClick={handleDelete}
            className="bg-red-500 text-white p-1 rounded-full hover:bg-red-600 transition shadow-md"
            style={{ width: 22, height: 22, zIndex: 20, pointerEvents: 'auto' }}
            title="Delete annotation"
          >
            <Trash2 size={11} />
          </button>
        </div>
      )}
    </div>
  );
};
